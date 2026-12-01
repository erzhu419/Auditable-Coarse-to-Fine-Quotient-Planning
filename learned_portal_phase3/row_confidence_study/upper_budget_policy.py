"""Certified moves toward CE along a start-specific line of occupation measures."""
from __future__ import annotations

import math
import time
import warnings
from fractions import Fraction

import numpy as np
from scipy import sparse
from scipy.sparse import csgraph, linalg
from scipy.special import xlogy

from .row_kl_certificates import evaluate_row_kl_policy_upper_bound


def _policy_visits(policy, goal_mask, start):
    """Return the normalized reachable policy and its expected pre-goal visit counts."""
    ext = np.flatnonzero(~goal_mask)
    s = int(np.searchsorted(ext, start))
    pi = policy.astype(float, copy=True).tocsr()
    if pi.shape != (len(ext), len(goal_mask)):
        raise ValueError("Invalid exterior policy shape")
    pi.sum_duplicates()
    pi.eliminate_zeros()
    pi.sort_indices()
    active = np.sort(csgraph.breadth_first_order(pi[:, ext].tocsr(), s, directed=True,
                                                return_predecessors=False))
    sub = pi[active].tocsr()
    totals = np.asarray(sub.sum(axis=1)).ravel()
    if (np.any(~np.isfinite(sub.data)) or np.any(sub.data < 0)
            or np.any(np.abs(totals - 1) > 1e-11)):
        raise ValueError("Invalid reachable policy row")
    sub.data /= np.repeat(totals, np.diff(sub.indptr))
    off = sub[:, ext[active]].tocsr()
    off.setdiag(0)
    off.eliminate_zeros()
    exiting = np.asarray(off.sum(axis=1)).ravel() + np.asarray(sub[:, goal_mask].sum(axis=1)).ravel()
    system = (sparse.diags(exiting) - off).T.tocsc()
    source = np.zeros(len(active))
    source[np.searchsorted(active, s)] = 1
    with warnings.catch_warnings():
        warnings.simplefilter("error", linalg.MatrixRankWarning)
        try:
            visits = linalg.spsolve(system, source)
        except (linalg.MatrixRankWarning, RuntimeError) as exc:
            raise ArithmeticError("Unable to solve occupancy system") from exc
    if not np.all(np.isfinite(visits)):
        raise ArithmeticError("Nonfinite visit counts")
    tol = 1e-10 * max(1., np.max(np.abs(visits)))
    if min(visits) < -tol:
        raise ArithmeticError("Negative visit counts")
    visits = np.maximum(0, visits)
    residual = np.sum(np.abs(system @ visits - source))
    if residual > 1e-8 or abs(np.asarray(sub[:, goal_mask].sum(axis=1)).ravel() @ visits - 1) > 1e-8:
        raise ArithmeticError("Unresolved occupancy balance")
    counts = np.zeros(len(ext))
    counts[active] = visits
    degree = np.zeros(len(ext), dtype=np.int64)
    degree[active] = np.diff(sub.indptr)
    reachable = sparse.csr_matrix((sub.data, sub.indices, np.r_[0, degree.cumsum()]), shape=pi.shape)
    return reachable, counts


class _OccupancyLine:
    """For edge flows F, conditional negative entropy is sum(F log F) - sum(x log x).

    Mixing endpoint edge flows F=(1-t)*F0+t*F1 preserves start-to-goal flow
    balance. The stationary law is F(i,j)/x(i). For a fixed passive model,
    its J equals (1-t)*J0+t*J1 minus lambda times the conditional entropy
    gain. This gain depends only on the deployed policies. Taking the worst
    model on their common confidence event gives the corresponding upper
    envelope. All flow solves/envelopes here are proposals: the materialized
    CSR must independently pass the outward upper bound before deployment.
    """

    def __init__(self, anchor, ce, goal, start):
        a, self.da = _policy_visits(anchor, goal, start)
        c, self.dc = _policy_visits(ce, goal, start)
        shape = a.shape
        support = (a+c).tocsr()
        support.sort_indices()
        self.indices = support.indices
        self.indptr = support.indptr
        self.shape = shape
        self.rows = np.repeat(np.arange(shape[0], dtype=np.int64), np.diff(support.indptr))
        keys = self.rows * shape[1] + self.indices

        def align(pi):
            r = np.repeat(np.arange(shape[0], dtype=np.int64), np.diff(pi.indptr))
            arr = np.zeros(len(keys))
            arr[np.searchsorted(keys, r * shape[1] + pi.indices)] = pi.data
            return arr

        self.a, self.c = align(a), align(c)
        self.fa = self.a * self.da[self.rows]
        self.fc = self.c * self.dc[self.rows]
        self.ha = float(np.sum(xlogy(self.fa, self.a)))
        self.hc = float(np.sum(xlogy(self.fc, self.c)))

    def entropy_gain(self, t):
        if t == 0. or t == 1.:
            return 0.
        flow = (1-t)*self.fa + t*self.fc
        mass = (1-t)*self.da + t*self.dc
        mix_entropy = np.sum(xlogy(flow, flow)) - np.sum(xlogy(mass, mass))
        return max(0., float((1-t)*self.ha + t*self.hc - mix_entropy))

    def policy(self, t):
        ce_mass = t*self.dc
        anchor_mass = (1-t)*self.da
        total = anchor_mass + ce_mass
        # For a numerically zero visit count, keep an available endpoint law.
        # Computing both shares by division preserves very small positive edges.
        a_share = np.divide(anchor_mass, total, out=(self.da > 0).astype(float), where=total > 0)
        c_share = np.divide(ce_mass, total, out=(self.da == 0).astype(float), where=total > 0)
        probs = a_share[self.rows]*self.a + c_share[self.rows]*self.c
        # The outward evaluator's normalization error bound assumes normal
        # positive inputs. Certify the actual sparse law after rounding.
        probs[probs < np.finfo(float).tiny] = 0
        pi = sparse.csr_matrix((probs, self.indices.copy(), self.indptr.copy()), shape=self.shape)
        pi.eliminate_zeros()
        totals = np.asarray(pi.sum(axis=1)).ravel()
        pi.data /= np.repeat(totals, np.diff(pi.indptr))
        return pi


def _envelope_share(line, anchor_u, ce_u, cap, lam):
    """Largest share on the numerical Jensen envelope, to 32 bisections."""
    if ce_u <= cap:
        return 1.
    lo, hi = 0., 1.
    for _ in range(32):
        t = (lo+hi)*.5
        envelope = (1-t)*anchor_u + t*ce_u - lam*line.entropy_gain(t)
        if envelope <= cap:
            lo = t
        else:
            hi = t
    return lo


def solve_upper_budget_policies(table, row_policy, ce_policy, goal_mask, s0, lam, *,
                                row_u, ce_u, full_u, row2_u, phi_goal=0.):
    """Select one stationary policy under each of two fixed upper budgets.

    row_policy is the four-step robust endpoint. Callers bind all supplied
    endpoint upper bounds to the same table, start, goal and actual policies.
    Strict retains the two-step upper. Half retains half its gain over Full-PAC.
    """
    started = time.perf_counter()
    goal = np.asarray(goal_mask, dtype=bool)
    if (goal.shape != (table.n_states,) or not 0 <= s0 < len(goal)
            or not np.isfinite(lam) or lam <= 0 or not np.isfinite(phi_goal)):
        raise ValueError("Invalid goal, start, temperature or terminal cost")
    if not (math.isfinite(row_u) and row_u <= row2_u <= full_u < math.inf):
        raise ValueError("Expected finite ordered robust endpoint uppers")
    exact_midpoint = (Fraction(float(row2_u)) + Fraction(float(full_u)))/2
    half_cap = float(exact_midpoint)
    if Fraction(half_cap) > exact_midpoint:
        half_cap = math.nextafter(half_cap, -math.inf)
    budgets = {"strict": row2_u, "half": half_cap}
    line = None
    reason = "unavailable_ce"
    if goal[s0]:
        reason = "terminal_start"
    elif ce_policy is not None and math.isfinite(ce_u) and ce_u > row2_u:
        try:
            line = _OccupancyLine(row_policy, ce_policy, goal, s0)
        except (ArithmeticError, ValueError):
            reason = "occupancy_failure"
    out = {"shared_ms": (time.perf_counter()-started)*1000}
    for name, budget in budgets.items():
        begin = time.perf_counter()
        arm = dict(Pi_ext_csr=row_policy, budget=float(budget), selected_u=float(row_u), ce_share=0.,
                   proposed_ce_share=0., candidate_u=None, fallback_used=True, solver_status=reason,
                   certificate_evaluations=0, certificate_ms=0., envelope_u_at_proposal=None,
                   occupancy_js_bonus=0., attempts=[])
        if not goal[s0] and ce_policy is not None and math.isfinite(ce_u) and ce_u <= budget:
            arm.update(Pi_ext_csr=ce_policy, selected_u=float(ce_u), ce_share=1., proposed_ce_share=1.,
                       candidate_u=float(ce_u), fallback_used=False, solver_status="ce_endpoint",
                       envelope_u_at_proposal=float(ce_u))
        elif line is not None:
            t = _envelope_share(line, row_u, ce_u, budget, lam)
            if name == "strict" and t == 0.:
                t = 1/32
            arm["solver_status"] = "retained_row4"
            for _ in range(2):
                if t <= arm["ce_share"]:
                    break
                policy = line.policy(t)
                u, ms = evaluate_row_kl_policy_upper_bound(table, policy, goal, phi_goal, s0, lam,
                                                           outward_higham_certify=True)
                bonus = float(lam*line.entropy_gain(t))
                envelope = float((1-t)*row_u + t*ce_u - bonus)
                arm["attempts"].append({"ce_share": t, "upper": u, "envelope": envelope, "js_bonus": bonus})
                arm.update(proposed_ce_share=t, candidate_u=u, envelope_u_at_proposal=envelope,
                           occupancy_js_bonus=bonus, certificate_evaluations=len(arm["attempts"]),
                           certificate_ms=arm["certificate_ms"]+ms)
                if not math.isfinite(u) or u > budget:
                    break
                arm.update(Pi_ext_csr=policy, selected_u=float(u), ce_share=t,
                           fallback_used=False, solver_status="accepted_mix")
                # The secant from this newly certified share to the CE endpoint
                # can exploit slack in the original envelope without a sweep.
                next_t = t + (1-t)*(budget-u)/(ce_u-u)
                if next_t-t <= 1e-6:
                    break
                t = min(1., next_t)
        arm["arm_ms"] = (time.perf_counter()-begin)*1000
        out[name] = arm
    return out
