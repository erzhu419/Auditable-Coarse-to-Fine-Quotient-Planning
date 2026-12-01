"""Goal-specific policy improvement on the observed row-KL confidence model."""

from __future__ import annotations

import time
from warnings import catch_warnings, simplefilter

import numpy as np
from scipy import sparse
from scipy.sparse import csgraph, linalg

from .row_kl_certificates import (
    RowKLConfidenceTable,
    _vectorized_box_row_kl_step_costs,
    _vectorized_pure_row_kl_step_costs,
    evaluate_row_kl_policy_upper_bound,
)


def _greedy_rows(empirical, floors, radii, values, lam):
    """Minimize the robust one-step Bellman objective over continuous policies.

    In y = log p coordinates, the observed confidence set is convex:
    logsumexp(y) <= 0, hat_p @ (log(hat_p) - y) <= r, y >= log(floor).
    The objective KL(pi||exp(y)) + pi @ V / lambda is convex in pi
    and affine in y. Finite radii with positive empirical edge mass
    bound each y below. Minimax and the Gibbs identity therefore give
    -log min_p sum_j p_j exp(-V_j/lambda). This derivation uses the
    observed subprobability constraint; equality on the full probability
    simplex would not give that convex log-domain. Infinite-value
    successors are excluded from the control simplex but retained in
    the adversary's transition constraints.

    For weights w proportional to exp(-V/lambda), the minimizing row is
    p_j = max(floor_j, a * hat_p_j / (w_j + b)). The KL constraint fixes
    a by weighted clipping in log coordinates. Complementary slackness
    fixes b to zero or makes sum(p) = 1. The policy is proportional to
    p*w. This is a numerical proposal; deployment is checked separately.
    """
    starts = empirical.indptr[:-1]
    degree = np.diff(empirical.indptr)
    nrows = len(degree)
    if (not nrows or np.any(degree == 0) or not np.isfinite(lam) or lam <= 0
            or not np.all(np.isfinite(radii)) or np.any(radii < 0)):
        raise ValueError("Expected nonempty visited rows, finite radii and positive lambda")
    row_ids = np.repeat(np.arange(nrows), degree)
    ph = empirical.data / np.add.reduceat(empirical.data, starts)[row_ids]
    if np.any(ph <= 0) or not np.all(np.isfinite(ph)):
        raise ValueError("Empirical support must have finite positive mass")
    lo = np.zeros_like(ph) if floors is None else floors.data
    if floors is not None and (not np.array_equal(empirical.indptr, floors.indptr)
                               or not np.array_equal(empirical.indices, floors.indices)):
        raise ValueError("CP floors must be aligned to the empirical support")
    if not np.all(np.isfinite(lo)) or np.any(lo < 0) or np.any(lo > ph + 1e-12):
        raise ValueError("Expected empirical-feasible CP floors")
    log_ph = np.log(ph)
    log_lo = np.full_like(lo, -np.inf)
    np.log(lo, where=lo > 0, out=log_lo)
    edge_v = values[empirical.indices]
    minimum = np.minimum.reduceat(edge_v, starts)
    if not np.all(np.isfinite(minimum)):
        raise ValueError("Every optimized row needs a finite successor")
    log_w = -(edge_v - minimum[row_ids]) / lam
    floor_feasible = np.add.reduceat(ph * (log_ph - log_lo), starts) <= radii

    def log_reference(log_b):
        log_den = np.logaddexp(log_w, log_b[row_ids])
        target = np.add.reduceat(ph * log_den, starts) - radii
        # sum ph*max(breakpoint,log(a)) = target; clipping a new set
        # only decreases log(a), so at most the row degree steps suffice.
        breakpoint = log_lo - log_ph + log_den
        log_a = target.copy()
        for _ in range(int(degree.max())):
            pinned = breakpoint > log_a[row_ids]
            free_weight = np.add.reduceat(np.where(pinned, 0.0, ph), starts)
            fixed = np.add.reduceat(np.where(pinned, ph * breakpoint, 0.0), starts)
            next_a = np.divide(target - fixed, free_weight, out=log_a.copy(),
                               where=free_weight > 0)
            if np.array_equal(pinned, breakpoint > next_a[row_ids]):
                log_a = next_a
                break
            log_a = next_a
        raw = np.maximum(log_lo, log_ph + log_a[row_ids] - log_den)
        return np.where(floor_feasible[row_ids], log_lo, raw)

    # Use row-local scales to cover small positive mass multipliers.
    # The log bracket includes the limiting b=0 solution to machine
    # precision for finite edges; zero-weight edges remain available to p.
    finite_w = np.isfinite(log_w)
    smallest_w = np.minimum.reduceat(np.where(finite_w, log_w, 0.0), starts)
    low = smallest_w - 64.0 - (radii + 1.0) / np.minimum.reduceat(ph, starts)
    high = np.full(nrows, 40.0)
    initial = log_reference(low)

    def mass(log_p):
        # Any coordinate larger than one already fails the mass constraint.
        return np.add.reduceat(np.exp(np.minimum(log_p, 1.0)), starts)

    need_mass = (mass(initial) > 1.0 + 4e-15) & ~floor_feasible & (radii > 0)
    if np.any(need_mass):
        for _ in range(38):
            mid = 0.5 * (low + high)
            over = mass(log_reference(mid)) > 1.0
            low = np.where(need_mass & over, mid, low)
            high = np.where(need_mass & ~over, mid, high)
        log_p = np.where(need_mass[row_ids], log_reference(high), initial)
    else:
        log_p = initial
    log_p = np.where(radii[row_ids] == 0.0, log_ph, log_p)
    log_terms = log_p + log_w
    shifts = np.maximum.reduceat(log_terms, starts)
    if not np.all(np.isfinite(shifts)):
        raise ArithmeticError("Nonfinite greedy normalizer")
    pi = np.exp(log_terms - shifts[row_ids])
    pi /= np.add.reduceat(pi, starts)[row_ids]
    greedy = sparse.csr_matrix((pi, empirical.indices.copy(), empirical.indptr.copy()),
                               shape=empirical.shape)
    greedy.eliminate_zeros()
    return greedy


def _values_for_policy(table, empirical, floors, active, policy, gm, lam):
    """Evaluate the robust stage bound and solve for all active continuation values."""
    radii = table.kl_radii_hi[active]
    if floors is None:
        cost = _vectorized_pure_row_kl_step_costs(
            empirical, policy, radii, table.q_hi[active], lam, outward_round=False)
    else:
        cost = _vectorized_box_row_kl_step_costs(
            empirical, floors, policy, radii, table.q_hi[active], lam, outward_round=False)
    if cost is None or not np.all(np.isfinite(cost)):
        return None
    off = policy[:, active].tocsr()
    off.setdiag(0)
    off.eliminate_zeros()
    outgoing = np.asarray(off.sum(axis=1)).ravel() + np.asarray(policy[:, gm].sum(axis=1)).ravel()
    system = sparse.diags(outgoing, format="csc") - off.tocsc()
    with catch_warnings():
        simplefilter("error", linalg.MatrixRankWarning)
        try:
            v = linalg.spsolve(system, cost)
        except (RuntimeError, linalg.MatrixRankWarning):
            return None
    if not np.all(np.isfinite(v)) or np.min(v) < -1e-9:
        return None
    values = np.full(table.n_states, np.inf)
    values[gm] = 0.0
    values[active] = np.maximum(0.0, v)
    return values


def solve_row_robust_policy(table: RowKLConfidenceTable, anchor_policy, goal_mask,
                            s0: int, lam: float, phi_goal: float = 0.0):
    """Run two robust Bellman policy improvements, using the Full-PAC policy as anchor.

    No environment, true cost, or ground-truth transition can enter this API.
    Rows reachable before the goal under the anchor form the improvement
    domain. The proposal may choose any distribution on observed edges
    leading inside this domain or to a goal. Each deployment decision
    compares independent evaluations on the same confidence table. The
    retained policy has the smallest certified starting-state upper bound
    encountered. This bounded run does not claim convergence to optimality.
    Timings exclude offline table and caller-supplied anchor construction.
    """
    started = time.perf_counter()
    gm = np.asarray(goal_mask, dtype=bool)
    if gm.shape != (table.n_states,) or not (0 <= s0 < table.n_states):
        raise ValueError("Invalid goal mask or initial state")
    if not np.isfinite(phi_goal) or not np.isfinite(lam) or lam <= 0:
        raise ValueError("Expected finite terminal value and positive temperature")
    result = dict(Pi_ext_csr=None, hi=float("inf"), anchor_hi=float("inf"),
                  iterations=0, accepted_iterations=0, fallback_used=False,
                  certificate_evaluations=0, certificate_ms=0.0, policy_evaluation_ms=0.0,
                  greedy_ms=0.0, active_rows=0, candidate_uppers=[], solver_status="no_anchor")

    def finish():
        result["query_ms"] = 1000 * (time.perf_counter() - started)
        return result

    def certify(pi):
        upper, elapsed = evaluate_row_kl_policy_upper_bound(
            table, pi, gm, phi_goal, s0, lam, outward_higham_certify=True)
        result["certificate_ms"] += elapsed
        result["certificate_evaluations"] += 1
        return upper

    if gm[s0]:
        result.update(hi=float(phi_goal), anchor_hi=float(phi_goal), solver_status="goal_at_start")
        return finish()
    if anchor_policy is None:
        return finish()
    anchor_upper = certify(anchor_policy)
    result.update(anchor_hi=anchor_upper, hi=anchor_upper)
    if not np.isfinite(anchor_upper):
        result["solver_status"] = "anchor_certificate_unavailable"
        return finish()
    anchor = anchor_policy.tocsr(copy=True)
    anchor.sum_duplicates()
    anchor.sort_indices()
    anchor.eliminate_zeros()
    ext = np.flatnonzero(~gm)
    degree = np.zeros(table.n_states, dtype=np.int64)
    degree[ext] = np.diff(anchor.indptr)
    anchor_graph = sparse.csr_matrix((anchor.data, anchor.indices, np.r_[0, degree.cumsum()]),
                                     shape=(table.n_states, table.n_states))
    reached = csgraph.breadth_first_order(anchor_graph, s0, directed=True, return_predecessors=False)
    active = np.sort(reached[~gm[reached]])
    rows = np.searchsorted(ext, active)
    empirical = table.P_hat_csr[active].tocsr()
    floors = table.P_lo_csr[active].tocsr() if table.intersect_clopper_pearson else None
    untouched = anchor.copy()
    row_mask = np.zeros(len(ext), dtype=bool)
    row_mask[rows] = True
    untouched.data[np.repeat(row_mask, np.diff(anchor.indptr))] = 0
    untouched.eliminate_zeros()
    current = anchor[rows]
    result.update(Pi_ext_csr=anchor, active_rows=len(active), fallback_used=True,
                  solver_status="retained_anchor")

    for _ in range(2):
        t = time.perf_counter()
        values = _values_for_policy(table, empirical, floors, active, current, gm, lam)
        result["policy_evaluation_ms"] += 1000 * (time.perf_counter() - t)
        if values is None:
            break
        t = time.perf_counter()
        improved = _greedy_rows(empirical, floors, table.kl_radii_hi[active], values, lam)
        degrees = np.zeros(len(ext), dtype=np.int64)
        degrees[rows] = np.diff(improved.indptr)
        proposal = sparse.csr_matrix((improved.data, improved.indices, np.r_[0, degrees.cumsum()]),
                                     shape=anchor.shape) + untouched
        result["greedy_ms"] += 1000 * (time.perf_counter() - t)
        result["iterations"] += 1
        upper = certify(proposal)
        result["candidate_uppers"].append(float(upper))
        if upper >= result["hi"] or not np.isfinite(upper):
            break
        result.update(Pi_ext_csr=proposal, hi=upper, fallback_used=False, solver_status="row_robust_policy")
        result["accepted_iterations"] += 1
        current = improved
    return finish()
