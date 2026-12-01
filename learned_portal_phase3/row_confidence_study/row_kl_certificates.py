"""Time-Uniform Coupled Row-Wise Empirical-KL Confidence Sets, KL-cap-Clopper-Pearson Intersection,
& Weak-Duality / Outward-Rounded IEEE-754 Policy Certificate Evaluators
(`learned_portal_phase3.row_confidence_study.row_kl_certificates`).

Mathematical Summary
--------------------
1. **Unconditional Dirichlet(alpha_0) Mixture Martingale Empirical-KL Ball (`Row_KL_KT`, `Row_KL_Laplace`)**:
   Under predictable adaptive exploration on the canonical transition stack `(S_{i,m})_{m >= 1}`,
   let `S^*_i = {j : p^*_{ij} > 0}` have cardinality `K_i <= K_ub` (`K_ub = d_max` or `K_ub = N`),
   and let `O_i = {j : k_{ij} >= 1}` be the observed outgoing support after `m = n(i) >= 1` passive
   visits (`hat_p_{ij} = k_{ij} / m`). In the symmetric Dirichlet(`alpha_0`) mixture likelihood ratio
   over `Delta_{S^*_i}`, every unobserved true edge `r in S^*_i \\ O_i` has `k_{ir} = 0` and contributes
   `Gamma(alpha_0) / (Gamma(alpha_0) * (p^*_{ir})^0) == 1` identically, while
   `Gamma(K_i * alpha_0) / Gamma(m + K_i * alpha_0)` is strictly decreasing in `K_i <= K_ub`.
   By Ville's maximal inequality (`M_{i,0} = 1`, `M_{i,m} >= 0`) and union bound over `N` states,
   simultaneously for ALL `i in {1..N}` and ALL `m >= 1` with probability `>= 1 - delta_trans`:
       `sum_{j in O_i} hat_p_{ij} log(hat_p_{ij} / p^*_{ij}) <= r_i^{Dir(alpha_0)}(m; K_ub)`,
       `sum_{j in O_i} p^*_{ij} <= 1`,  `p^*_{ij} > 0` (`forall j in O_i`),
   WITHOUT assuming `known_observed_support`!

2. **Hybrid Intersection `Row_KL_KT cap Clopper-Pearson` (`delta_trans = delta/4 + delta/4`)**:
   On rare `k_{ij} = 1` edges where a goal-directed policy concentrates mass `pi_{ij} approx 1`, a pure
   empirical-KL ball allows the adversary to concentrate the entire `O(d_max log m)` row KL budget onto
   that single `1/m`-weighted edge. Intersecting `B_i^{KL}(r_i(delta/4))` with per-edge Clopper-Pearson
   lower bounds `p_j >= p_lo_{ij}(delta/4)` (`total delta_trans = delta/2`) prevents single-edge KL
   dumping while preserving coupled `O(1/m)`--`O(1/sqrt(m))` concentration on well-visited edges!

3. **Exact Weak/Strong Convex Lagrangian Dual (`with or without box lower bounds p_j >= p_lo_{ij}`)**:
   For ANY `alpha > max_{j in O_i}(pi_{ij} / hat_p_{ij}) >= 1` (`d_j := alpha * hat_p_{ij} - pi_{ij} > 0`)
   and ANY `beta > 0`, put `p^*_j(alpha, beta) := max(p_lo_{ij}, d_j / beta)`. Then for EVERY primal-feasible
   `p_{O_i}` (`sum hat_p log(hat_p/p) <= r_i`, `sum p_j <= 1`, `p_j >= p_lo_{ij}`):
       `D_KL(pi_i || p) <= H_i(alpha, beta)`
       `:= D_KL(pi_i || hat_p_i) + alpha * r_i + beta * (1 - sum_j p^*_j) + sum_j d_j * log(p^*_j / hat_p_{ij})`,
   because `-log(p_j / p^*_j) >= 1 - p_j / p^*_j` implies `d_j log(p^*_j / p_j) + beta (p_j - p^*_j) >= (beta - d_j / p^*_j)(p_j - p^*_j) >= 0`
   entrywise! When `p_lo == 0`, `beta*(alpha) = alpha - 1` and `p^*_j = d_j / (alpha - 1)` in closed form.
"""
from __future__ import annotations

import os
for _k in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "VECLIB_MAXIMUM_THREADS", "NUMEXPR_NUM_THREADS"):
    os.environ[_k] = "1"

from dataclasses import dataclass
from functools import lru_cache
import math
import time
from typing import Optional, Tuple

import numpy as np
import scipy.sparse as sp
import scipy.sparse.linalg as spla
from mpmath.ctx_iv import MPIntervalContext
from scipy.special import gammaln
from scipy.stats import beta as sp_beta

from learned_portal_phase3.spql_core import (
    ETA_SUB_F64,
    EmpiricalTrajectoryDataset,
    U_MACH_F64,
    _up1,
    _up2,
)


@dataclass
class RowKLConfidenceTable:
    """Precomputed goal-independent per-state empirical transition kernel, optional CP floor, & KL radii."""
    n_states: int
    delta: float
    alpha0: float
    max_degree_bound: Optional[int]
    known_observed_support: bool
    intersect_clopper_pearson: bool
    P_hat_csr: sp.csr_matrix            # (N, N) empirical transition probabilities on O_i
    P_lo_csr: Optional[sp.csr_matrix]   # Optional (N, N) aligned Clopper-Pearson lower bounds on O_i
    visit_counts: np.ndarray            # (N,) int64
    kl_radii: np.ndarray                # (N,) float64 non-negative KL ball radii r_i
    kl_radii_hi: np.ndarray             # (N,) float64 outward-rounded upper bound on r_i
    q_lo: np.ndarray                    # (N,) float64
    q_hi: np.ndarray                    # (N,) float64
    offline_build_ms: float


# The enclosure routines never treat a SciPy special-function approximation as
# a certified input. The interval context is private and its precision is fixed.
_IV = MPIntervalContext()
_IV.dps = 40


@lru_cache(maxsize=8192)
def _log_factorial(n: int):
    return _IV.loggamma(_IV.mpf(n + 1))


@lru_cache(maxsize=32768)
def _verified_cp_floor(n: int, k: int, states: int, degree: int, delta_cp: float, proposal: float) -> float:
    """Accept x only if the upper binomial tail Pr_x(K >= k) is <= the exact spending level."""
    alpha = _IV.mpf(delta_cp) / (states * degree * n * (n + 1))
    if not 0 < proposal < 1:
        return 0.0
    x = math.nextafter(proposal * (1 - 1e-12), 0.0)
    log_choose = _log_factorial(n) - _log_factorial(k) - _log_factorial(n-k)
    for _ in range(4):
        if x == 0.0:
            return 0.0
        p = _IV.mpf(x)
        odds = p / (1-p)
        term = _IV.exp(log_choose + k * _IV.ln(p) + (n-k) * _IV.log1p(-p))
        total = term
        for i in range(k, min(n, k + 2048) + 1):
            ratio = odds * (n-i) / (i+1)
            # Ratios of successive terms decrease. Bound all the remaining
            # terms by the geometric tail including numerical roundoff.
            if ratio.b < 1 and (total + term * ratio / (1-ratio)).b <= alpha.a:
                return x
            if total.a > alpha.b or i == n:
                break
            term *= ratio
            total += term
        x *= 0.99
    return 0.0


def _verified_kl_radii(counts, visits, row_starts, degrees, alpha0, degree_bounds, delta_kl):
    """Enclose the mixture radii, including storing and normalizing the empirical row in binary64."""
    result = np.full(len(visits), np.inf)
    active = np.flatnonzero(visits > 0)
    if not len(active):
        return result
    iv = _IV
    a = iv.mpf(alpha0)
    log_a = iv.loggamma(a)
    log_threshold = iv.ln(iv.mpf(len(visits)) / delta_kl)
    # Split each edge's log(k/m) into log(k) - log(m), so all per-edge
    # interval special functions depend only on the integer multiplicity.
    unique, indices = np.unique(counts.astype(np.int64), return_inverse=True)
    lower_terms = []
    for value in unique:
        k = int(value)
        edge = iv.loggamma(k + a) - log_a - k * iv.ln(iv.mpf(k))
        lower_terms.append(math.nextafter(float(edge.a), -math.inf))
    terms = np.asarray(lower_terms)[indices]
    total_lo = np.zeros(len(visits))
    for offset in range(int(np.max(degrees))):
        rows = active[degrees[active] > offset]
        total_lo[rows] = np.nextafter(total_lo[rows] + terms[row_starts[rows] + offset], -np.inf)

    pairs, inverse = np.unique(np.column_stack([visits[active], degree_bounds]), axis=0, return_inverse=True)
    numerators_hi = []
    for visits_i, degree_i in pairs:
        n = int(visits_i)
        ka = int(degree_i) * a
        num = log_threshold + iv.loggamma(n + ka) - iv.loggamma(ka) - n * iv.ln(iv.mpf(n))
        numerators_hi.append(math.nextafter(float(num.b), math.inf))
    num_hi = np.nextafter(np.asarray(numerators_hi)[inverse] - total_lo[active], np.inf)
    radius = np.maximum(0, np.nextafter(num_hi / visits[active], np.inf))
    # Rounded division k/m, summing d positive entries and renormalization
    # (twice in the scalar fallback) change each weight by at most eps
    # relatively. For any true passive probabilities p with p_j<=1,
    # KL(h_float||p) <= (1+eps) r + 2 eps H(h_exact) + log(1+eps).
    # H(h_exact) <= log(d) <= d. A further factor covers the arithmetic here.
    d = degrees[active]
    eps = (16.0 + 8.0 * d) * U_MACH_F64
    pad = 2 * eps * (1 + 2*d + radius)
    result[active] = np.where(eps < 0.25, np.nextafter(radius + pad, np.inf), np.inf)
    return result


def _log_enclosure(x):
    """Binary64 enclosure for log of positive finite floats, including subnormals."""
    mantissa, exponent = np.frexp(np.asarray(x, dtype=np.float64))
    mantissa *= 2
    exponent -= 1
    z = (mantissa - 1) / (mantissa + 1)
    z2 = z*z
    poly = 0.
    for k in range(18, -1, -1):
        poly = 1. / (2*k+1) + z2*poly
    # |z|<=1/3. The exact log(mantissa) series tail after z^37
    # is <= 2*(1/3)^39/(39*(1-1/9)) < 2e-20. Horner has at most
    # 38 roundings on positive terms. The margin also covers z, ln(2)
    # (nearest binary64), range reconstruction and cancellation near 1.
    val = 2*z*poly + exponent*float.fromhex('0x1.62e42fefa39efp-1')
    err = 128*U_MACH_F64*(1+np.abs(val))
    return np.nextafter(val-err, -np.inf), np.nextafter(val+err, np.inf)


def _verified_step_kl(ph, pi, radii, starts, row_ids, alpha, beta, floors):
    """Upper-bound the Lagrange dual for any nonnegative multipliers.

    The fast optimization supplies only multipliers. This separate evaluation
    bounds sup_{floor<=p<=1} [(alpha*h-pi) log(p) - beta*p] on each edge.
    """
    up = lambda a: np.nextafter(a, np.inf)
    down = lambda a: np.nextafter(a, -np.inf)
    degrees = np.diff(np.append(starts, len(ph))).astype(float)

    def sum_up(values):
        raw = np.add.reduceat(values, starts)
        absolute = np.add.reduceat(np.abs(values), starts)
        return up(raw + (4*degrees+8)*(U_MACH_F64*absolute+ETA_SUB_F64))

    log_h_lo, _ = _log_enclosure(ph)
    pos = pi > 0
    _, log_pi_hi = _log_enclosure(pi[pos])
    pi_log = np.zeros_like(pi)
    pi_log[pos] = up(pi[pos] * log_pi_hi)
    if floors is None:
        floors = np.zeros_like(ph)
        cp = np.full(len(starts), np.inf)
    else:
        cp = np.full(len(starts), np.inf)
        valid = ~np.logical_or.reduceat(pos & (floors == 0), starts)
        mask = pos & (floors > 0)
        log_f_lo, _ = _log_enclosure(floors[mask])
        cap_terms = pi_log.copy()
        cap_terms[mask] = up(cap_terms[mask] - down(pi[mask]*log_f_lo))
        cp[valid] = sum_up(cap_terms)[valid]

    # A strictly positive beta is always admissible and keeps the one-edge
    # maximizer defined even when an approximate optimizer chose beta=0.
    beta = np.maximum(beta, U_MACH_F64)
    a, b = alpha[row_ids], beta[row_ids]
    ah_hi = up(a*ph)
    const = up(pi_log - down(ah_hi * np.minimum(log_h_lo, 0.)))
    # log(p)<=0, hence replacing d by its lower endpoint only increases
    # the maximand. For d>0 the maximum is attained at clip(d/b,floor,1).
    # Otherwise it is at the floor, or unbounded if d<0 there and floor=0.
    d = down(down(a*ph) - pi)
    lower = np.clip(down(np.maximum(d, 0.) / b), floors, 1.)
    upper = np.clip(up(np.maximum(d, 0.) / b), floors, 1.)
    valid = ~np.logical_or.reduceat((d < 0.) & (floors == 0.), starts)
    log_lo, _ = _log_enclosure(np.maximum(lower, ETA_SUB_F64))
    _, log_hi = _log_enclosure(np.maximum(upper, ETA_SUB_F64))
    log_term = up(d*np.where(d < 0, log_lo, np.minimum(log_hi, 0.)))
    edge = up(const + up(log_term - down(b*lower)))
    dual = up(up(up(alpha*radii) + beta) + sum_up(edge))
    dual = np.where(valid & np.isfinite(dual), dual, np.inf)
    val = np.maximum(0., np.minimum(cp, dual))
    # The deployed policy normalizes the supplied binary64 row exactly.
    # Two floating normalizations and positive row sums perturb those weights
    # relatively; the entropy argument in _verified_kl_radii applies again.
    eps = (32 + 16*degrees)*U_MACH_F64
    return np.where(eps < 0.25, up(val + 2*eps*(1+2*degrees+val)), np.inf)


def compute_peeled_hoeffding_cost_bounds(
    dataset: EmpiricalTrajectoryDataset,
    delta_cost: float = 0.025,
) -> Tuple[np.ndarray, np.ndarray]:
    """Peeled Hoeffding bounds with outward radii and a sequential-sum error budget."""
    N = int(dataset.n_states)
    v_cnt = np.asarray(dataset.visit_counts, dtype=np.int64)
    vis = v_cnt > 0
    a, b = float(dataset.q_min), float(dataset.q_max)
    if not (math.isfinite(a) and math.isfinite(b) and a <= b and 0 < delta_cost < 1):
        raise ValueError("Hoeffding bounds require finite ordered costs and 0 < delta_cost < 1.")
    q_lo, q_hi = np.full(N, a), np.full(N, b)
    if not np.any(vis) or a == b:
        return q_lo, q_hi
    width = _IV.mpf(b) - a
    counts, indices = np.unique(v_cnt[vis], return_inverse=True)
    radii = []
    for val in counts:
        m = int(val)
        nu = _IV.mpf(m) * U_MACH_F64
        if nu >= 1:
            radii.append(np.inf)
            continue
        log_budget = _IV.ln(_IV.mpf(2*N*m*(m+1)) / float(delta_cost))
        mean_error = (nu*max(abs(a), abs(b)) + ETA_SUB_F64) / (1-nu)
        radius = width * _IV.sqrt(log_budget / (2*m)) + mean_error
        radii.append(math.nextafter(float(radius.b), math.inf))
    radius = np.asarray(radii)[indices]
    mean = np.asarray(dataset.cost_sums)[vis] / v_cnt[vis]
    lo = np.nextafter(np.nextafter(mean, -np.inf) - radius, -np.inf)
    hi = np.nextafter(np.nextafter(mean, np.inf) + radius, np.inf)
    q_lo[vis] = np.where(np.isfinite(lo), np.clip(lo, a, b), a)
    q_hi[vis] = np.where(np.isfinite(hi), np.clip(hi, a, b), b)
    return q_lo, q_hi


def compute_continuous_kt_cost_bounds(
    dataset: EmpiricalTrajectoryDataset,
    delta_cost: float = 0.025,
    n_bisect: int = 54,
    union_bound_n: Optional[int] = None,
) -> Tuple[np.ndarray, np.ndarray]:
    """Exact time-uniform continuous Beta(1/2, 1/2) Bernoulli-KL supermartingale cost bounds on `[q_min, q_max]`
    using ONLY `(visit_counts, cost_sums)` (`delta_cost = delta / 2`).
    """
    N = int(dataset.n_states)
    n_union = int(union_bound_n) if union_bound_n is not None else N
    if not (0.0 < float(delta_cost) < 1.0) or n_union < 1:
        raise ValueError(f"delta_cost must lie in (0, 1) and union_bound_n >= 1, got {delta_cost}, {n_union}")
    q_min = float(dataset.q_min)
    q_max = float(dataset.q_max)
    if not (np.isfinite(q_min) and np.isfinite(q_max) and q_min <= q_max):
        raise ValueError("Cost bounds must be ordered and finite.")
    span = q_max - q_min
    if span == 0.0:
        c_vec = np.full(N, q_min, dtype=float)
        return c_vec, c_vec.copy()

    v_cnt = np.asarray(dataset.visit_counts, dtype=np.int64)
    q_lo = np.full(N, q_min, dtype=float)
    q_hi = np.full(N, q_max, dtype=float)
    vis_idx = np.flatnonzero(v_cnt > 0)
    if len(vis_idx) == 0:
        return q_lo, q_hi

    if not np.isfinite(span):
        return q_lo, q_hi
    m = v_cnt[vis_idx].astype(float)
    s_raw = (np.asarray(dataset.cost_sums, dtype=float)[vis_idx] - m * q_min) / span
    s = np.clip(s_raw, 0.0, m)
    rem = np.maximum(m - s, 0.0)
    mu_hat = s / m
    thresh = math.log(n_union) - math.log(delta_cost)
    log_pref = gammaln(s + 0.5) + gammaln(rem + 0.5) - math.log(math.pi) - gammaln(m + 1.0)
    # This vectorized inversion only proposes endpoints. A larger threshold
    # makes those proposals wider. Only the independent interval check below
    # is used to certify exclusion.
    thresh_guarded = thresh + 64.0 * U_MACH_F64 * (1.0 + np.abs(log_pref))

    def _log_martingale(mu_vec: np.ndarray) -> np.ndarray:
        mu_c = np.clip(mu_vec, 1e-300, 1.0 - 1e-16)
        term_s = np.where(s > 0.0, -s * np.log(mu_c), 0.0)
        term_r = np.where(rem > 0.0, -rem * np.log1p(-mu_c), 0.0)
        return log_pref + term_s + term_r

    lo_u = mu_hat.copy()
    hi_u = np.ones_like(mu_hat)
    need_u = rem > 0.0
    for _ in range(n_bisect):
        mid = 0.5 * (lo_u + hi_u)
        exceed = _log_martingale(mid) > thresh_guarded
        hi_u = np.where(need_u & exceed, mid, hi_u)
        lo_u = np.where(need_u & (~exceed), mid, lo_u)
    mu_hi = np.where(need_u, hi_u, 1.0)

    lo_l = np.zeros_like(mu_hat)
    hi_l = mu_hat.copy()
    need_l = s > 0.0
    for _ in range(n_bisect):
        mid = 0.5 * (lo_l + hi_l)
        exceed = _log_martingale(mid) > thresh_guarded
        lo_l = np.where(need_l & exceed, mid, lo_l)
        hi_l = np.where(need_l & (~exceed), mid, hi_l)
    mu_lo = np.where(need_l, lo_l, 0.0)

    proposed_lo = np.clip(q_min + span * mu_lo, q_min, q_max)
    proposed_hi = np.clip(q_min + span * mu_hi, q_min, q_max)
    iv = _IV
    threshold = iv.ln(iv.mpf(n_union) / float(delta_cost))
    q0 = iv.mpf(q_min)
    width = iv.mpf(q_max) - q0
    abs_bound = max(abs(q_min), abs(q_max))
    log_pi = iv.ln(iv.pi)
    log_normalizers = {}
    sums = np.asarray(dataset.cost_sums, dtype=float)
    for j, state in enumerate(vis_idx):
        count = int(v_cnt[state])
        # Higham's sequential-sum bound, including an absolute underflow
        # term, encloses the exact sum of the observed binary64 costs.
        nu = iv.mpf(count) * U_MACH_F64
        if nu >= 1 or not math.isfinite(sums[state]):
            continue
        error = count * (nu * abs_bound + ETA_SUB_F64) / (1 - nu)
        scaled = (iv.mpf(float(sums[state])) + iv.mpf([-error.b, error.b]) - count * q0) / width
        left, right = max(iv.zero, scaled.a), min(iv.mpf(count), scaled.b)
        if left > right:
            continue
        successes = iv.mpf([left, right])
        failures = count - successes
        if count not in log_normalizers:
            log_normalizers[count] = iv.loggamma(iv.mpf(count + 1)) + log_pi
        log_beta = iv.loggamma(successes + 0.5) + iv.loggamma(failures + 0.5) - log_normalizers[count]

        def checked_endpoint(proposal: float, boundary: float, upper: bool) -> float:
            candidate = proposal
            step = 64 * U_MACH_F64 * max(abs_bound, span)
            for _ in range(55):
                if candidate == boundary:
                    break
                mu = (iv.mpf(float(candidate)) - q0) / width
                # M decreases to the empirical mean, then increases. An
                # excluded point on the correct side bounds the entire root.
                if (mu > successes.b / count if upper else mu < successes.a / count):
                    log_m = log_beta - successes * iv.ln(mu) - failures * iv.log1p(-mu)
                    if log_m.a > threshold.b:
                        return candidate
                direction = math.inf if upper else -math.inf
                candidate = math.nextafter(candidate + (step if upper else -step), direction)
                candidate = min(candidate, boundary) if upper else max(candidate, boundary)
                step *= 2
            return boundary

        q_lo[state] = checked_endpoint(proposed_lo[j], q_min, False)
        q_hi[state] = checked_endpoint(proposed_hi[j], q_max, True)
    return q_lo, q_hi


def build_row_kl_confidence_table(
    dataset: EmpiricalTrajectoryDataset,
    delta: float = 0.05,
    alpha0: float = 0.5,
    max_degree_bound: Optional[int] = 8,
    known_observed_support: bool = False,
    intersect_clopper_pearson: bool = False,
    cost_bound_mode: str = "peeled_hoeffding",
    q_hi_override: Optional[np.ndarray] = None,
) -> RowKLConfidenceTable:
    """Constructs the anytime-valid Dirichlet(`alpha0`) empirical-KL confidence table at total budget `delta`:
      - If `intersect_clopper_pearson=False`: `delta_kl = delta / 2`, `delta_cost = delta / 2`;
      - If `intersect_clopper_pearson=True`:  `delta_kl = delta / 4`, `delta_cp = delta / 4`, `delta_cost = delta / 2`
        (preserving exact total failure probability `<= delta` via union bound!).
    """
    t0 = time.perf_counter()
    N = int(dataset.n_states)
    if not (0.0 < float(delta) < 1.0):
        raise ValueError(f"Confidence delta must lie in (0, 1), got {delta}")
    if not (np.isfinite(alpha0) and float(alpha0) > 0.0):
        raise ValueError(f"Dirichlet prior alpha0 must be positive, got {alpha0}")

    T_csr = dataset.trans_counts.tocsr().astype(float)
    T_csr.sum_duplicates()
    T_csr.sort_indices()
    T_csr.eliminate_zeros()

    v_cnt = np.asarray(dataset.visit_counts, dtype=np.int64)
    row_sums = np.asarray(T_csr.sum(axis=1)).ravel()
    if (np.any(~np.isfinite(T_csr.data)) or np.any(T_csr.data < 0.0)
            or np.any(T_csr.data != np.floor(T_csr.data)) or np.any(v_cnt < 0)
            or np.any(v_cnt >= 2**53) or not np.array_equal(row_sums, v_cnt)):
        raise ValueError("Transition counts must be nonnegative integers with exact row sums equal to visit_counts (< 2**53).")

    obs_deg = np.diff(T_csr.indptr)
    obs_max_deg = int(np.max(obs_deg)) if N > 0 else 0
    deg_ub = int(max_degree_bound) if max_degree_bound is not None else max(1, N)
    if (not known_observed_support) and (deg_ub < 1 or obs_max_deg > deg_ub):
        raise ValueError(f"Observed row out-degree {obs_max_deg} exceeds max_degree_bound={deg_ub}")
    if known_observed_support:
        deg_ub = max(1, obs_max_deg)

    row_ids = np.repeat(np.arange(N, dtype=np.int64), obs_deg)
    m_per_edge = v_cnt[row_ids].astype(float)
    p_hat_data = np.where(m_per_edge > 0.0, T_csr.data / np.maximum(m_per_edge, 1.0), 0.0)
    P_hat_csr = sp.csr_matrix((p_hat_data, T_csr.indices.copy(), T_csr.indptr.copy()), shape=(N, N))
    P_hat_csr.sort_indices()

    delta_kl = (0.25 if intersect_clopper_pearson else 0.50) * float(delta)
    if delta_kl == 0.0:
        raise ValueError("Confidence allocation underflows binary64.")
    log_thresh = math.log(N) - math.log(delta_kl)
    lgamma_a0 = float(gammaln(alpha0))

    k_dat = T_csr.data
    edge_contrib = gammaln(k_dat + alpha0) - lgamma_a0 - k_dat * np.log(np.maximum(p_hat_data, 1e-300))
    row_edge_sum = np.zeros(N, dtype=float)
    np.add.at(row_edge_sum, row_ids, edge_contrib)

    kl_radii = np.full(N, float("inf"), dtype=float)
    kl_radii_hi = np.full(N, float("inf"), dtype=float)
    vis = v_cnt > 0
    if np.any(vis):
        m_v = v_cnt[vis].astype(float)
        if known_observed_support:
            k_ub_vec = np.maximum(obs_deg[vis].astype(float), 1.0)
        else:
            k_ub_vec = np.full(len(m_v), float(deg_ub), dtype=float)
        ka = k_ub_vec * float(alpha0)
        log_norm_ratio = gammaln(m_v + ka) - gammaln(ka)
        num = log_thresh + log_norm_ratio - row_edge_sum[vis]
        r_raw = np.maximum(0.0, num / m_v)
        kl_radii[vis] = r_raw
        kl_radii_hi = _verified_kl_radii(k_dat, v_cnt, T_csr.indptr[:-1], obs_deg,
                                         alpha0, k_ub_vec.astype(np.int64), delta_kl)

    P_lo_csr = None
    if intersect_clopper_pearson:
        delta_cp = 0.25 * float(delta)
        pos_e = (k_dat >= 1.0) & (m_per_edge >= 1.0)
        p_lo_dat = np.zeros_like(k_dat, dtype=float)
        if np.any(pos_e):
            pairs, inverse = np.unique(np.column_stack([m_per_edge[pos_e], k_dat[pos_e]]).astype(np.int64),
                                       axis=0, return_inverse=True)
            ns, ks = pairs.T
            alpha_edge = delta_cp / (float(N) * float(deg_ub) * ns * (ns + 1.0))
            proposals = sp_beta.ppf(alpha_edge, ks, ns - ks + 1)
            floors = [_verified_cp_floor(int(n), int(k), N, deg_ub, delta_cp, float(x))
                      for n, k, x in zip(ns, ks, proposals)]
            p_lo_dat[pos_e] = np.asarray(floors)[inverse]
        P_lo_csr = sp.csr_matrix((p_lo_dat, T_csr.indices.copy(), T_csr.indptr.copy()), shape=(N, N))
        P_lo_csr.sort_indices()

    if cost_bound_mode == "peeled_hoeffding":
        q_lo, q_hi = compute_peeled_hoeffding_cost_bounds(dataset, delta_cost=0.5 * float(delta))
    elif cost_bound_mode == "continuous_kt":
        q_lo, q_hi = compute_continuous_kt_cost_bounds(dataset, delta_cost=0.5 * float(delta))
    else:
        raise ValueError(f"Unknown cost_bound_mode: {cost_bound_mode}")

    if q_hi_override is not None:
        q_hi = np.asarray(q_hi_override, dtype=float).copy()

    build_ms = 1000.0 * (time.perf_counter() - t0)
    return RowKLConfidenceTable(
        n_states=N,
        delta=float(delta),
        alpha0=float(alpha0),
        max_degree_bound=max_degree_bound,
        known_observed_support=bool(known_observed_support),
        intersect_clopper_pearson=bool(intersect_clopper_pearson),
        P_hat_csr=P_hat_csr,
        P_lo_csr=P_lo_csr,
        visit_counts=v_cnt,
        kl_radii=kl_radii,
        kl_radii_hi=kl_radii_hi,
        q_lo=q_lo,
        q_hi=q_hi,
        offline_build_ms=build_ms,
    )


def _waterfill_beta_single_row(d: np.ndarray, p_lo: np.ndarray) -> Tuple[float, np.ndarray]:
    """Exact O(k log k) water-filling solver for `sum_j max(p_lo[j], max(d[j], 0) / beta) == 1` (`sum p_lo <= 1`).
    Allows `d[j] <= 0` when `p_lo[j] > 0` (`so worst-case edges can sit on their Clopper-Pearson floor while
    well-sampled edges share the remaining KL budget!`).
    """
    d_pos = np.maximum(d, 0.0)
    sum_lo = float(np.sum(p_lo))
    if float(np.max(d_pos)) <= 0.0:
        return 0.0, p_lo.copy()
    if sum_lo >= 1.0 and np.all(p_lo > 0.0):
        pos_lo = p_lo > 0.0
        beta = float(np.max(d_pos[pos_lo] / p_lo[pos_lo])) if np.any(pos_lo) else 1.0
        return max(beta, 1e-300), np.maximum(p_lo, d_pos / beta)

    with np.errstate(divide="ignore", invalid="ignore"):
        brk = np.where(d_pos <= 0.0, 0.0, np.where(p_lo > 0.0, d_pos / p_lo, float("inf")))
    order = np.argsort(brk)[::-1]
    d_s = d_pos[order]
    lo_s = p_lo[order]
    b_s = brk[order]

    cum_d = np.cumsum(d_s)
    rem_lo = sum_lo - np.cumsum(lo_s)
    beta_star = float(np.sum(d_pos)) / max(1.0 - sum_lo, 1e-300)
    for m_idx in range(len(d)):
        if d_s[m_idx] <= 0.0:
            break
        denom = 1.0 - rem_lo[m_idx]
        if denom <= 0.0:
            continue
        cand_beta = cum_d[m_idx] / denom
        lo_bound = b_s[m_idx + 1] if (m_idx + 1 < len(d)) else 0.0
        if lo_bound - 1e-14 * max(1.0, cand_beta) <= cand_beta <= b_s[m_idx] + 1e-14 * max(1.0, cand_beta):
            beta_star = max(cand_beta, 1e-300)
            break
    p_star = np.maximum(p_lo, d_pos / beta_star)
    return beta_star, p_star


def solve_single_row_kl_worst_case_dual(
    pi_row: np.ndarray,
    p_hat_row: np.ndarray,
    r_kl: float,
    p_lo_row: Optional[np.ndarray] = None,
    outward_round: bool = False,
    n_bisect: int = 50,
) -> Tuple[float, float]:
    """Exact 1D convex dual solver for a single row (`with optional Clopper-Pearson lower bounds p >= p_lo`):
        `sup_{p >= p_lo, sum p <= 1, sum p_hat log(p_hat / p) <= r_kl} sum_j pi_j log(pi_j / p_j)`.
    Returns `(worst_kl_bound, alpha_star)`.
    """
    pi = np.asarray(pi_row, dtype=float)
    ph = np.asarray(p_hat_row, dtype=float)
    if pi.shape != ph.shape or len(pi) == 0:
        return float("inf"), float("inf")
    if np.any(~np.isfinite(pi)) or np.any(pi < 0.0) or abs(float(np.sum(pi)) - 1.0) > 1e-11:
        return float("inf"), float("inf")
    if np.any(~np.isfinite(ph)) or np.any(ph < 0.0) or abs(float(np.sum(ph)) - 1.0) > 1e-9:
        return float("inf"), float("inf")
    if not np.isfinite(r_kl) or r_kl < 0.0:
        return float("inf"), float("inf")

    pos_pi = pi > 0.0
    if np.any(ph[pos_pi] <= 0.0):
        return float("inf"), float("inf")
    obs = ph > 0.0
    pi = pi[obs] / float(np.sum(pi[obs]))
    ph = ph[obs] / float(np.sum(ph[obs]))
    p_lo = np.zeros_like(ph) if p_lo_row is None else np.clip(np.asarray(p_lo_row, dtype=float)[obs], 0.0, 1.0)
    has_box = bool(np.any(p_lo > 0.0))

    if outward_round and r_kl > 0.0:
        _, alpha = solve_single_row_kl_worst_case_dual(pi, ph, r_kl, p_lo, False, n_bisect)
        if not np.isfinite(alpha):
            return float("inf"), alpha
        if has_box:
            beta, _ = _waterfill_beta_single_row(alpha*ph - pi, p_lo)
        else:
            beta = max(alpha - 1, U_MACH_F64)
        upper = _verified_step_kl(ph, pi, np.array([r_kl]), np.array([0]), np.zeros(len(ph), dtype=int),
                                  np.array([alpha]), np.array([beta]), p_lo if has_box else None)
        return float(upper[0]), alpha

    pos = pi > 0.0
    base_kl = max(0.0, float(np.sum(pi[pos] * (np.log(pi[pos]) - np.log(ph[pos])))))
    if r_kl == 0.0:
        if outward_round:
            # Zero KL pins the unknown row to the normalized empirical row.
            # Use an outward coordinate floor to cover its binary64 normalization.
            floors = np.nextafter(ph * (1 - (16 + 8*len(ph))*U_MACH_F64), 0.)
            bound = _verified_step_kl(ph, pi, np.array([0.]), np.array([0]), np.zeros(len(ph), dtype=int),
                                      np.array([0.]), np.array([0.]), floors)
            return float(bound[0]), 1.0
        return base_kl, 1.0

    cp_cap = float("inf")
    if has_box and np.all(p_lo[pos] > 0.0):
        cp_raw = float(np.sum(pi[pos] * (np.log(pi[pos]) - np.log(p_lo[pos]))))
        cp_cap = max(0.0, cp_raw)
        # If `p_lo > 0` everywhere on `O_i` and `D_KL(ph || p_lo) <= r_kl`, `p = p_lo` is inside the KL ball!
        if np.all(p_lo > 0.0) and float(np.sum(ph * (np.log(ph) - np.log(p_lo)))) <= r_kl:
            return cp_cap, 0.0

    if not has_box:
        alpha_min = max(1.0, float(np.max(pi / ph)))
    else:
        # Only edges with `p_lo_j == 0` require `d_j = alpha * ph_j - pi_j > 0` (`alpha > pi_j / ph_j`);
        # edges with `p_lo_j > 0` allow any `alpha >= 0` (`d_j <= 0` simply pins `p^*_j = p_lo_j`!).
        unbounded_mask = (p_lo <= 0.0) & (pi > 0.0)
        req_unb = float(np.max(pi[unbounded_mask] / ph[unbounded_mask])) if np.any(unbounded_mask) else 0.0
        alpha_min = max(float(np.min(pi / ph)), req_unb)

    def _eval_at_alpha(alpha: float) -> Tuple[float, float]:
        d = alpha * ph - pi
        if not has_box:
            if np.any(d <= 0.0) or alpha <= 1.0:
                return float("inf"), -float("inf")
            beta = alpha - 1.0
            p_star = d / beta
        else:
            if np.any((p_lo <= 0.0) & (d <= 0.0)):
                return float("inf"), -float("inf")
            beta, p_star = _waterfill_beta_single_row(d, p_lo)
        if np.any(p_star <= 0.0) or np.any(~np.isfinite(p_star)):
            return float("inf"), -float("inf")
        log_ps = np.log(p_star)
        log_ph = np.log(ph)
        sum_ps = float(np.sum(p_star))
        val = base_kl + alpha * r_kl + beta * (1.0 - sum_ps) + float(np.sum(d * (log_ps - log_ph)))
        kl_ph_ps = max(0.0, float(np.sum(ph * (log_ph - log_ps))))
        grad = float(r_kl - kl_ph_ps)
        return val, grad

    delta_lo = 1e-11 * max(1.0, alpha_min)
    v_lo, g_lo = _eval_at_alpha(alpha_min + delta_lo)
    if (not has_box and alpha_min <= 1.0 + 1e-13) or g_lo >= 0.0:
        return min(v_lo, cp_cap), alpha_min + delta_lo

    delta_hi = max(1e-3, 0.5 * max(1.0, alpha_min))
    for _ in range(28):
        _, g_hi = _eval_at_alpha(alpha_min + delta_hi)
        if g_hi >= 0.0 or delta_hi >= 1e14:
            break
        delta_hi *= 4.0

    log_lo = math.log(delta_lo)
    log_hi = math.log(delta_hi)
    for _ in range(n_bisect):
        log_mid = 0.5 * (log_lo + log_hi)
        _, gm = _eval_at_alpha(alpha_min + math.exp(log_mid))
        if gm >= 0.0:
            log_hi = log_mid
        else:
            log_lo = log_mid
    a_opt = max(alpha_min + math.exp(0.5 * (log_lo + log_hi)), _up2(alpha_min))
    v_opt, _ = _eval_at_alpha(a_opt)
    return min(v_opt, cp_cap), a_opt


def _vectorized_pure_row_kl_step_costs(
    P_sub: sp.csr_matrix,
    Pi_sub: sp.csr_matrix,
    r_vec: np.ndarray,
    q_hi_sub: np.ndarray,
    lam: float,
    outward_round: bool = False,
    n_bisect: int = 44,
) -> Optional[np.ndarray]:
    """Vectorized C-speed CSR solver across ALL reachable exterior rows when `intersect_clopper_pearson=False`."""
    P_sub = P_sub.astype(np.float64, copy=False)
    Pi_sub = Pi_sub.astype(np.float64, copy=False)
    r_vec = np.asarray(r_vec, dtype=np.float64)
    q_hi_sub = np.asarray(q_hi_sub, dtype=np.float64)
    n_rows = P_sub.shape[0]
    if n_rows == 0:
        return np.zeros(0, dtype=float)
    deg_p = np.diff(P_sub.indptr)
    if np.any(deg_p <= 0) or np.any(~np.isfinite(r_vec)) or np.any(r_vec < 0.0):
        return None

    pi_aligned = np.zeros(len(P_sub.data), dtype=float)
    p_indptr = P_sub.indptr
    n_cols = int(P_sub.shape[1])
    p_rows = np.repeat(np.arange(n_rows, dtype=np.int64), deg_p)
    p_keys = p_rows * n_cols + P_sub.indices.astype(np.int64)

    deg_pi = np.diff(Pi_sub.indptr)
    pi_rows = np.repeat(np.arange(n_rows, dtype=np.int64), deg_pi)
    pos_pi_mask = Pi_sub.data > 0.0
    pi_rows_pos = pi_rows[pos_pi_mask]
    pi_cols_pos = Pi_sub.indices[pos_pi_mask].astype(np.int64)
    pi_vals_pos = Pi_sub.data[pos_pi_mask]
    pi_keys = pi_rows_pos * n_cols + pi_cols_pos

    locs = np.searchsorted(p_keys, pi_keys)
    if np.any(locs >= len(p_keys)) or not np.array_equal(p_keys[locs], pi_keys):
        return None
    if np.any(P_sub.data[locs] <= 0.0):
        return None
    pi_aligned[locs] = pi_vals_pos

    row_starts = p_indptr[:-1]
    ph_sums = np.add.reduceat(P_sub.data, row_starts)
    pi_sums = np.add.reduceat(pi_aligned, row_starts)
    if np.any(np.abs(ph_sums - 1.0) > 1e-8) or np.any(np.abs(pi_sums - 1.0) > 1e-10):
        return None
    ph = P_sub.data / ph_sums[p_rows]
    pi = pi_aligned / pi_sums[p_rows]
    log_ph = np.log(ph)

    pos_e = pi > 0.0
    kl_base_edges = np.zeros_like(pi)
    log_pi_pos = np.log(pi[pos_e])
    kl_base_edges[pos_e] = pi[pos_e] * (log_pi_pos - log_ph[pos_e])
    base_kl = np.maximum(0.0, np.add.reduceat(kl_base_edges, row_starts))

    ratios = pi / ph
    alpha_min = np.maximum(1.0, np.maximum.reduceat(ratios, row_starts))
    delta_lo = 1e-11 * np.maximum(1.0, alpha_min)

    def _grad_at_delta(delta_vec: np.ndarray) -> np.ndarray:
        alpha_r = alpha_min + delta_vec
        a_edge = alpha_r[p_rows]
        d = np.maximum(a_edge * ph - pi, 1e-300)
        q = d / np.maximum((alpha_r - 1.0)[p_rows], 1e-300)
        kl_pq_edges = ph * (log_ph - np.log(np.maximum(q, 1e-300)))
        kl_pq = np.maximum(0.0, np.add.reduceat(kl_pq_edges, row_starts))
        return r_vec - kl_pq

    g_lo = _grad_at_delta(delta_lo)
    active = (r_vec > 0.0) & (alpha_min > 1.0 + 1e-13) & (g_lo < 0.0)

    delta_opt = delta_lo.copy()
    if np.any(active):
        delta_hi = np.maximum(1e-3, 0.5 * alpha_min)
        for _ in range(24):
            still_neg = active & (_grad_at_delta(delta_hi) < 0.0) & (delta_hi < 1e13)
            if not np.any(still_neg):
                break
            delta_hi = np.where(still_neg, delta_hi * 8.0, delta_hi)

        log_l = np.log(delta_lo)
        log_h = np.log(delta_hi)
        for _ in range(n_bisect):
            log_m = 0.5 * (log_l + log_h)
            gm_val = _grad_at_delta(np.exp(log_m))
            ge_zero = gm_val >= 0.0
            log_h = np.where(active & ge_zero, log_m, log_h)
            log_l = np.where(active & (~ge_zero), log_m, log_l)
        delta_opt = np.where(active, np.exp(0.5 * (log_l + log_h)), delta_lo)

    alpha_star = np.maximum(alpha_min + delta_opt, np.nextafter(alpha_min, float("inf")))
    if outward_round:
        bound = _verified_step_kl(ph, pi, r_vec, row_starts, p_rows, alpha_star, alpha_star-1, None)
        return np.nextafter(q_hi_sub + np.nextafter(lam*bound, np.inf), np.inf)
    a_e = alpha_star[p_rows]
    d_e = a_e * ph - pi
    if np.any(d_e <= 0.0) or np.any(alpha_star <= 1.0):
        worst_kl = np.empty(n_rows, dtype=float)
        for r in range(n_rows):
            s_i, e_i = p_indptr[r], p_indptr[r + 1]
            wk, _ = solve_single_row_kl_worst_case_dual(
                pi[s_i:e_i], ph[s_i:e_i], float(r_vec[r]), outward_round=outward_round
            )
            worst_kl[r] = wk
    else:
        q_e = d_e / (alpha_star - 1.0)[p_rows]
        log_q_e = np.log(q_e)
        kl_q_p = np.maximum(0.0, np.add.reduceat(q_e * (log_q_e - log_ph), row_starts))
        worst_kl = np.where(
            r_vec == 0.0,
            base_kl,
            base_kl + alpha_star * r_vec + (alpha_star - 1.0) * kl_q_p,
        )

    return q_hi_sub + float(lam) * worst_kl


def _vectorized_box_row_kl_step_costs(
    P_sub: sp.csr_matrix,
    P_lo_sub: sp.csr_matrix,
    Pi_sub: sp.csr_matrix,
    r_vec: np.ndarray,
    q_hi_sub: np.ndarray,
    lam: float,
    outward_round: bool = False,
    n_alpha_bisect: int = 38,
    n_beta_bisect: int = 34,
) -> Optional[np.ndarray]:
    """Vectorized C-speed CSR weak-dual solver across ALL reachable exterior rows for `Row_KL cap Clopper-Pearson`!
    Uses nested vectorized bisection on `beta*(alpha)` (`sum_j max(p_lo_j, d_j / beta) == 1`) and `alpha*`,
    then evaluates the exact weak-dual bound `H_i(alpha*, beta*)` with optional outward IEEE-754 rounding.
    """
    P_sub = P_sub.astype(np.float64, copy=False)
    Pi_sub = Pi_sub.astype(np.float64, copy=False)
    r_vec = np.asarray(r_vec, dtype=np.float64)
    q_hi_sub = np.asarray(q_hi_sub, dtype=np.float64)
    P_lo_sub = P_lo_sub.astype(np.float64, copy=False)
    n_rows = P_sub.shape[0]
    if n_rows == 0:
        return np.zeros(0, dtype=float)
    deg_p = np.diff(P_sub.indptr)
    if np.any(deg_p <= 0) or np.any(~np.isfinite(r_vec)) or np.any(r_vec < 0.0):
        return None
    if not np.array_equal(P_sub.indptr, P_lo_sub.indptr) or not np.array_equal(P_sub.indices, P_lo_sub.indices):
        return None

    pi_aligned = np.zeros(len(P_sub.data), dtype=float)
    p_indptr = P_sub.indptr
    n_cols = int(P_sub.shape[1])
    p_rows = np.repeat(np.arange(n_rows, dtype=np.int64), deg_p)
    p_keys = p_rows * n_cols + P_sub.indices.astype(np.int64)

    deg_pi = np.diff(Pi_sub.indptr)
    pi_rows = np.repeat(np.arange(n_rows, dtype=np.int64), deg_pi)
    pos_pi_mask = Pi_sub.data > 0.0
    pi_rows_pos = pi_rows[pos_pi_mask]
    pi_cols_pos = Pi_sub.indices[pos_pi_mask].astype(np.int64)
    pi_vals_pos = Pi_sub.data[pos_pi_mask]
    pi_keys = pi_rows_pos * n_cols + pi_cols_pos

    locs = np.searchsorted(p_keys, pi_keys)
    if np.any(locs >= len(p_keys)) or not np.array_equal(p_keys[locs], pi_keys):
        return None
    if np.any(P_sub.data[locs] <= 0.0):
        return None
    pi_aligned[locs] = pi_vals_pos

    row_starts = p_indptr[:-1]
    ph_sums = np.add.reduceat(P_sub.data, row_starts)
    pi_sums = np.add.reduceat(pi_aligned, row_starts)
    if np.any(np.abs(ph_sums - 1.0) > 1e-8) or np.any(np.abs(pi_sums - 1.0) > 1e-10):
        return None
    ph = P_sub.data / ph_sums[p_rows]
    pi = pi_aligned / pi_sums[p_rows]
    p_lo = np.clip(P_lo_sub.data, 0.0, 1.0)
    log_ph = np.log(ph)

    pos_e = pi > 0.0
    log_pi_pos = np.log(pi[pos_e])
    kl_base_edges = np.zeros_like(pi)
    kl_base_edges[pos_e] = pi[pos_e] * (log_pi_pos - log_ph[pos_e])
    base_kl = np.maximum(0.0, np.add.reduceat(kl_base_edges, row_starts))

    # Standalone Clopper-Pearson coordinatewise cap per row (`guaranteed valid on P_lo_sub`)
    cp_edges = np.zeros_like(pi)
    pos_lo_ok = pos_e & (p_lo > 0.0)
    cp_edges[pos_lo_ok] = pi[pos_lo_ok] * (np.log(pi[pos_lo_ok]) - np.log(p_lo[pos_lo_ok]))
    cp_cap = np.maximum(0.0, np.add.reduceat(cp_edges, row_starts))
    cp_cap[np.logical_or.reduceat(pos_e & (p_lo == 0.0), row_starts)] = np.inf

    sum_p_lo = np.clip(np.add.reduceat(p_lo, row_starts), 0.0, 1.0)
    slack_lo = np.maximum(1.0 - sum_p_lo, 1e-300)

    ratios = pi / ph
    # Edges with `p_lo > 0` allow `d_j <= 0` (`p^*_j = p_lo_j`), so `alpha` only needs to exceed `min_j(pi_j / ph_j)`
    # (and `pi_j / ph_j` on any edge where `p_lo_j == 0` & `pi_j > 0`)!
    min_ratios = np.minimum.reduceat(ratios, row_starts)
    unb_req_e = np.where((p_lo <= 0.0) & (pi > 0.0), ratios, 0.0)
    alpha_min = np.maximum(min_ratios, np.maximum.reduceat(unb_req_e, row_starts))
    delta_lo = 1e-11 * np.maximum(1.0, alpha_min)

    # Rows where `p_lo > 0` everywhere AND `D_KL(ph || p_lo) <= r_vec` already achieve exact optimum at `p = p_lo` (`alpha = 0`)!
    all_lo_pos = np.minimum.reduceat(p_lo, row_starts) > 0.0
    kl_ph_plo_e = np.where(p_lo > 0.0, ph * (log_ph - np.log(np.maximum(p_lo, 1e-300))), 1e300)
    kl_ph_plo = np.add.reduceat(kl_ph_plo_e, row_starts)
    box_inside_kl = all_lo_pos & (kl_ph_plo <= r_vec)

    def _solve_beta_and_pstar(alpha_r: np.ndarray) -> Tuple[np.ndarray, np.ndarray, np.ndarray]:
        d = alpha_r[p_rows] * ph - pi
        d_pos = np.maximum(d, 0.0)
        max_dp = np.maximum(np.maximum.reduceat(d_pos, row_starts), 1e-300)
        sum_dp = np.maximum(np.add.reduceat(d_pos, row_starts), 1e-300)
        # Guaranteed bracket: at `0.5 * max_dp`, `max_j(d_pos_j / beta) == 2 > 1`; at `2 * sum_dp / slack_lo`, sum `< 1`!
        b_lo = np.maximum(0.5 * max_dp, 1e-300)
        b_hi = np.maximum(2.0 * sum_dp / slack_lo, b_lo * (1.0 + 1e-12))
        lb = np.log(b_lo)
        hb = np.log(b_hi)
        for _ in range(n_beta_bisect):
            mb = 0.5 * (lb + hb)
            beta_m = np.exp(mb)
            ps_m = np.maximum(p_lo, d_pos / beta_m[p_rows])
            s_ps = np.add.reduceat(ps_m, row_starts)
            too_big = s_ps > 1.0
            lb = np.where(too_big, mb, lb)
            hb = np.where(too_big, hb, mb)
        beta_out = np.exp(0.5 * (lb + hb))
        p_star = np.maximum(p_lo, d_pos / beta_out[p_rows])
        return d, beta_out, p_star

    def _grad_at_delta(delta_vec: np.ndarray) -> np.ndarray:
        _, _, ps = _solve_beta_and_pstar(alpha_min + delta_vec)
        kl_pq = np.maximum(0.0, np.add.reduceat(ph * (log_ph - np.log(np.maximum(ps, 1e-300))), row_starts))
        return r_vec - kl_pq

    g_lo = _grad_at_delta(delta_lo)
    active = (r_vec > 0.0) & (~box_inside_kl) & (g_lo < 0.0)

    delta_opt = delta_lo.copy()
    if np.any(active):
        delta_hi = np.maximum(1e-2, 0.5 * np.maximum(1.0, alpha_min))
        for _ in range(22):
            still_neg = active & (_grad_at_delta(delta_hi) < 0.0) & (delta_hi < 1e13)
            if not np.any(still_neg):
                break
            delta_hi = np.where(still_neg, delta_hi * 8.0, delta_hi)
        log_l = np.log(delta_lo)
        log_h = np.log(delta_hi)
        for _ in range(n_alpha_bisect):
            log_m = 0.5 * (log_l + log_h)
            ge_z = _grad_at_delta(np.exp(log_m)) >= 0.0
            log_h = np.where(active & ge_z, log_m, log_h)
            log_l = np.where(active & (~ge_z), log_m, log_l)
        delta_opt = np.where(active, np.exp(0.5 * (log_l + log_h)), delta_lo)

    alpha_star = np.maximum(alpha_min + delta_opt, np.nextafter(alpha_min, float("inf")))
    d_e, beta_star, p_star = _solve_beta_and_pstar(alpha_star)
    if outward_round:
        bound = _verified_step_kl(ph, pi, r_vec, row_starts, p_rows, alpha_star, beta_star, p_lo)
        return np.nextafter(q_hi_sub + np.nextafter(lam*bound, np.inf), np.inf)
    bad_unb = np.any((p_lo <= 0.0) & (d_e <= 0.0))
    if bad_unb or np.any(beta_star <= 0.0):
        worst_kl = np.empty(n_rows, dtype=float)
        for r in range(n_rows):
            s_i, e_i = p_indptr[r], p_indptr[r + 1]
            wk, _ = solve_single_row_kl_worst_case_dual(
                pi[s_i:e_i], ph[s_i:e_i], float(r_vec[r]), p_lo_row=p_lo[s_i:e_i], outward_round=outward_round
            )
            worst_kl[r] = wk
    else:
        if np.any(p_star <= 0.0) or np.any(~np.isfinite(p_star)):
            return None
        log_ps = np.log(p_star)
        sum_ps = np.add.reduceat(p_star, row_starts)
        d_log_term = np.add.reduceat(d_e * (log_ps - log_ph), row_starts)
        dual_val = np.maximum(0.0, base_kl + alpha_star * r_vec + beta_star * (1.0 - sum_ps) + d_log_term)
        worst_kl = np.where(box_inside_kl, cp_cap, np.minimum(dual_val, cp_cap))
        worst_kl = np.where(r_vec == 0.0, base_kl, worst_kl)

    return q_hi_sub + float(lam) * worst_kl


def evaluate_row_kl_policy_upper_bound(
    kl_table: RowKLConfidenceTable,
    Pi_ext_csr: Optional[sp.csr_matrix],
    goal_mask: np.ndarray,
    phi_goal: float,
    s0: int,
    lam: float,
    outward_higham_certify: bool = False,
) -> Tuple[float, float]:
    """Evaluates the coupled row-KL (or `Row_KL cap Clopper-Pearson`) upper bound for a fixed policy `Pi_ext_csr`.
    Returns `(upper_bound, eval_ms)`.
    """
    t0 = time.perf_counter()
    gm = np.asarray(goal_mask, dtype=bool)
    if not math.isfinite(lam) or lam <= 0.0 or not math.isfinite(phi_goal):
        return float("inf"), 1000.0 * (time.perf_counter() - t0)
    n_tot = len(gm)
    if bool(gm[s0]):
        return float(phi_goal), 1000.0 * (time.perf_counter() - t0)
    ext = np.flatnonzero(~gm)
    if Pi_ext_csr is None or len(ext) == 0 or Pi_ext_csr.shape != (len(ext), n_tot):
        return float("inf"), 1000.0 * (time.perf_counter() - t0)
    r_s0 = int(np.searchsorted(ext, s0))
    if not (0 <= r_s0 < len(ext) and int(ext[r_s0]) == int(s0)):
        return float("inf"), 1000.0 * (time.perf_counter() - t0)

    Pi_ext = Pi_ext_csr.astype(float, copy=True)
    Pi_ext.sum_duplicates()
    ext_lookup = np.full(n_tot, -1, dtype=np.int64)
    ext_lookup[ext] = np.arange(len(ext), dtype=np.int64)

    vis = np.zeros(len(ext), dtype=bool)
    vis[r_s0] = True
    qf = [r_s0]
    head = 0
    hits_goal = np.zeros(len(ext), dtype=bool)
    while head < len(qf):
        r = qf[head]
        head += 1
        for p_idx in range(Pi_ext.indptr[r], Pi_ext.indptr[r + 1]):
            pv = float(Pi_ext.data[p_idx])
            if pv <= 0.0:
                continue
            j_st = int(Pi_ext.indices[p_idx])
            if gm[j_st]:
                hits_goal[r] = True
            else:
                rn = int(ext_lookup[j_st])
                if rn < 0:
                    return float("inf"), 1000.0 * (time.perf_counter() - t0)
                if not vis[rn]:
                    vis[rn] = True
                    qf.append(rn)

    reach_rows = np.flatnonzero(vis)
    Pi_sub = Pi_ext[reach_rows, :].tocsr()
    Pi_sub.sum_duplicates()
    Pi_sub.sort_indices()
    if np.any(~np.isfinite(Pi_sub.data)) or np.any(Pi_sub.data < 0.0):
        return float("inf"), 1000.0 * (time.perf_counter() - t0)
    if outward_higham_certify and np.any((Pi_sub.data > 0) & (Pi_sub.data < np.finfo(float).tiny)):
        # Our policy-normalization proof uses a relative error for each
        # positive probability. A subnormal coefficient lacks that bound.
        return float("inf"), 1000.0 * (time.perf_counter() - t0)
    row_sums = np.asarray(Pi_sub.sum(axis=1)).ravel()
    if np.any(np.abs(row_sums - 1.0) > 1e-11):
        return float("inf"), 1000.0 * (time.perf_counter() - t0)
    Pi_sub.data /= np.repeat(row_sums, np.diff(Pi_sub.indptr))

    Pi_rr = Pi_sub[:, ext[reach_rows]].tocsr()
    Pi_rr_T = Pi_rr.T.tocsr()
    can_hit = hits_goal[reach_rows].copy()
    qb = [int(i) for i in np.flatnonzero(can_hit)]
    hb = 0
    while hb < len(qb):
        u = qb[hb]
        hb += 1
        for idx in range(Pi_rr_T.indptr[u], Pi_rr_T.indptr[u + 1]):
            if Pi_rr_T.data[idx] > 0.0:
                v = int(Pi_rr_T.indices[idx])
                if not can_hit[v]:
                    can_hit[v] = True
                    qb.append(v)
    if not np.all(can_hit):
        return float("inf"), 1000.0 * (time.perf_counter() - t0)

    states_r = ext[reach_rows]
    P_sub = kl_table.P_hat_csr[states_r, :].tocsr()
    P_sub.sort_indices()
    r_sub = (kl_table.kl_radii_hi if outward_higham_certify else kl_table.kl_radii)[states_r]
    q_sub = kl_table.q_hi[states_r]

    if kl_table.intersect_clopper_pearson and kl_table.P_lo_csr is not None:
        P_lo_sub = kl_table.P_lo_csr[states_r, :].tocsr()
        P_lo_sub.sort_indices()
        c_step = _vectorized_box_row_kl_step_costs(
            P_sub, P_lo_sub, Pi_sub, r_sub, q_sub, float(lam), outward_round=outward_higham_certify
        )
    else:
        c_step = _vectorized_pure_row_kl_step_costs(
            P_sub, Pi_sub, r_sub, q_sub, float(lam), outward_round=outward_higham_certify
        )

    if c_step is None or not np.all(np.isfinite(c_step)):
        return float("inf"), 1000.0 * (time.perf_counter() - t0)

    Pi_off = Pi_rr.copy()
    Pi_off.setdiag(0.0)
    Pi_off.eliminate_zeros()
    pi_goal_mass = np.asarray(Pi_sub[:, gm].sum(axis=1)).ravel()
    diag_m = np.asarray(Pi_off.sum(axis=1)).ravel() + pi_goal_mass
    if np.any(diag_m <= 0.0):
        return float("inf"), 1000.0 * (time.perf_counter() - t0)

    Sys = (sp.diags(diag_m, format="csr") - Pi_off).tocsc()
    s0_loc = int(np.searchsorted(reach_rows, r_s0))

    try:
        lu = spla.splu(Sys)
        rhs = np.column_stack([c_step, np.ones(len(reach_rows))]) if outward_higham_certify else c_step
        solution = lu.solve(rhs)
    except (RuntimeError, np.linalg.LinAlgError):
        # The exact substochastic system can be proper while its rounded
        # diagonal is singular. No finite verified upper bound is available.
        return float("inf"), 1000.0 * (time.perf_counter() - t0)

    if not outward_higham_certify:
        v_sol = solution
        if (not np.all(np.isfinite(v_sol))) or np.any(v_sol < -1e-9):
            return float("inf"), 1000.0 * (time.perf_counter() - t0)
        ub = float(phi_goal) + max(0.0, float(v_sol[s0_loc]))
        return ub, 1000.0 * (time.perf_counter() - t0)

    v_hat = np.maximum(solution[:, 0], 0.0)
    t_hat = np.maximum(solution[:, 1], 0.0)
    if (not np.all(np.isfinite(v_hat))) or (not np.all(np.isfinite(t_hat))):
        return float("inf"), 1000.0 * (time.perf_counter() - t0)

    deg_rr = np.diff(Pi_rr.indptr).astype(float)
    deg_full = np.diff(Pi_sub.indptr).astype(float)
    operations = deg_rr + 4.0 * deg_full + 12.0
    if np.any(operations * U_MACH_F64 >= 0.25):
        return float("inf"), 1000.0 * (time.perf_counter() - t0)
    # Include normalization by the stored full row sum before the sparse
    # transient-row dot product. The exact policy uses the exact row sum.
    rel_up = np.nextafter(1.0 / np.nextafter(1.0 - operations * U_MACH_F64, -np.inf), np.inf)
    sub_up = (deg_rr + 1.0) * ETA_SUB_F64

    Pt_hi = np.nextafter(np.nextafter(rel_up * np.asarray(Pi_rr @ t_hat).ravel(), float("inf")) + sub_up, float("inf"))
    lhs_t_lo = np.nextafter(t_hat - Pt_hi, -float("inf"))
    kappa_lo = float(np.min(lhs_t_lo))
    if not np.isfinite(kappa_lo) or kappa_lo <= 0.0:
        return float("inf"), 1000.0 * (time.perf_counter() - t0)

    Pv_hi = np.nextafter(np.nextafter(rel_up * np.asarray(Pi_rr @ v_hat).ravel(), float("inf")) + sub_up, float("inf"))
    rhs_v_hi = np.nextafter(c_step + Pv_hi, float("inf"))
    defect_hi = np.nextafter(rhs_v_hi - v_hat, float("inf"))
    delta_v = max(0.0, float(np.max(defect_hi)))

    shift_hi = 0.0 if delta_v == 0.0 else _up1(_up1(delta_v / kappa_lo) * float(t_hat[s0_loc]))
    v_cert_s0 = _up1(float(v_hat[s0_loc]) + shift_hi)
    ub_cert = _up1(float(phi_goal) + v_cert_s0)
    if not np.isfinite(ub_cert):
        return float("inf"), 1000.0 * (time.perf_counter() - t0)
    return ub_cert, 1000.0 * (time.perf_counter() - t0)
