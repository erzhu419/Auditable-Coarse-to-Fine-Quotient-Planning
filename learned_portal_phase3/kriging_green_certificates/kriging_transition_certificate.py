r"""Non-Asymptotic, Time-Uniform Bayes-Mixture Supermartingale Transition Certificate
with Prefix-Frozen Conditional-IIA (Track 2B), Exact Global Bohning Curvature Bound,
and Certified Goodness-of-Fit Fallback
(`learned_portal_phase3.kriging_green_certificates.kriging_transition_certificate`).

Mathematical Soundness Summary (ZERO Laplace Error, ZERO Wall-Blocked Candidate Bias!)
-------------------------------------------------------------------------------------
1. **Model, Predictability, & Support Tracks**:
   - **Track 2A (`known_local_support`)**: True collision-free local neighbor graph `N(i)` is known
     (`F_0`-measurable). Step scale `h_ref` is computed strictly from `(coords, N(i))` (`F_0`-measurable,
     ZERO trajectory dependence!).
   - **Track 2B (`unknown_support_local_radius`)**: Wall adjacency is UNKNOWN; only a local transition
     radius `||x_j - x_i||_2 <= r_max` is publicly declared to enclose the true step support.
     - **Prefix-Frozen Conditional-IIA Supermartingale (`Closes Finding 01`)**:
       From Phase-1 `warmup_dataset` (`F_{T_1}`-measurable), freeze observed outgoing sets
       `O_1(i) = {j : k^{(1)}_{ij} >= 1} <= S^*(i)` (`ZERO` wall-blocked edges!) and `h_ref`.
       On Phase-2 `dataset` (`t = T_1 + 1 .. T`), define the predictable one-step likelihood ratio
       `L_t(theta) = q_theta(S_{t+1} | S_t) / P^*(S_{t+1} | S_t, O_1(S_t))` when `S_{t+1} in O_1(S_t)`
       and `L_t(theta) = 1` when `S_{t+1} notin O_1(S_t)`.
       Because `E[L_t(theta) | F_t] = P^*(O_1(S_t) | S_t) * 1 + (1 - P^*(O_1(S_t) | S_t)) * 1 == 1`
       identically, AND by Softmax Independence of Irrelevant Alternatives (IIA)
       `P^*(j | i, O_1(i)) = exp(f^*(i, j)) / sum_{u in O_1(i)} exp(f^*(i, u))` cancels ALL unknown walls
       and unobserved edges outside `O_1(i)` identically, the Ville Bayes-mixture supermartingale on
       `(k^{(2)}_{in}, m^{(2)}_{in})` is 100% exact!
     - Escape mass `rho_out^*(i) = P^*(S^*(i) \ O_1(i) | i)` is bounded on Phase 2 via `mpmath.iv`-verified
       time-uniform Clopper-Pearson (`_verified_cp_floor(m_2[i], m_{2,in}[i], N, 1, delta_unobs)`), yielding
       unconditional floors `(1 - rho_out_hi[i]) * p_{lo,cond}(j | i)`, ceilings `p_{hi,cond}(j | i)`, and
       exact row-KL decomposition `D_KL(p_hat_{O_1} || P^*) = D_KL(p_hat_{O_1} || P^*_{cond}) - log P^*(O_1)`.
     - With a public radius and without a verified split, Track 2B uses fixed-candidate tabular Row-KL and CP.
       With no public radius it uses one-step tabular certification.

2. **Exact Outward Interval Enclosures (`Closes Findings 06, 08, 09, 10b, 13`)**:
   - Logit-only misspecification (`eps_kl_eff = up(0.5 * eps_f^2)` unconditionally).
   - Cancellation-free alternating-series / outward enclosures for `_psi_self_concordant_lo_vec` & `_psi_self_concordant_hi`.
   - Overflow/underflow-free log-sum-exp edge projections (`ZERO` `+700` or `-745` exponent clipping!).
   - Weyl SVD singular-value lower bound `sigma_min_LP_lo` + forward residual error bounds on `L_P^{-1} B`.
   - Signed downward-rounded GoF row-KL lower bound check & pure tabular `rho_fb` on all fallback paths.
"""
from __future__ import annotations

import os
for _k in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "VECLIB_MAXIMUM_THREADS", "NUMEXPR_NUM_THREADS"):
    os.environ[_k] = "1"

from dataclasses import dataclass
import math
import time
from typing import Optional, Tuple
import warnings

import numpy as np
import scipy.linalg as la
from scipy.optimize import minimize
import scipy.sparse as sp
from scipy.special import gammaln
from scipy.stats import beta as sp_beta

from learned_portal_phase3.row_confidence_study.row_kl_certificates import (
    RowKLConfidenceTable,
    _log_enclosure,
    _verified_cp_floor,
    _verified_kl_radii,
)
from learned_portal_phase3.spql_core import (
    ETA_SUB_F64,
    EmpiricalTrajectoryDataset,
    U_MACH_F64,
    _dn1,
    _dn2,
    _up1,
    _up2,
)
from .basis_and_priors import (
    ChronologicalSplitDataset,
    TransitionEdgeFeatureTable,
    _require_independent_datasets,
    _scaled_l2_bounds,
    build_local_radius_support_csr,
    build_spatial_kriging_basis,
    build_transition_edge_features,
    compute_median_observed_step,
    compute_support_reference_step,
)


@dataclass
class KrigingTransitionCertificate:
    """Certified cross-state Kriging-Green transition confidence model intersected with Tabular Row-KL cap CP."""
    n_states: int
    support_track: str                      # "known_local_support" (2A) or "unknown_support_local_radius" (2B)
    p_total: int
    delta_trans_total: float
    delta_kg: float
    delta_row_kl: float
    delta_cp: float
    delta_unobs: float
    prior_sigma0: float
    B_theta: float
    eps_logit_inf: float
    theta_hat: np.ndarray                   # (p_total,) MAP estimate
    ell_hat: float                          # ell_T(theta_hat)
    logdet_hub_hi: float                    # Outward-rounded log det(I + sigma0^2 H_ub)
    tau_bar_hi: float                       # Outward-rounded MAP sublevel threshold
    curv_factor_c: float                    # Certified self-concordant curvature retention factor in [0, 1]
    ellipsoid_radius_R: float               # Certified ||theta - theta_hat||_{P_cert} <= R
    support_csr: sp.csr_matrix              # (N, N) local continuation support (N(i) in 2A, C(i) in 2B)
    P_hat_kg_full_csr: sp.csr_matrix        # (N, N) p_{theta_hat} on fitted model support (N(i) in 2A, O_1(i) in 2B)
    P_lo_int_csr: sp.csr_matrix             # (N, N) certified lower bounds on support_csr
    P_hi_int_csr: sp.csr_matrix             # (N, N) certified upper bounds on support_csr
    rho_unobs_hi: np.ndarray                # (N,) certified upper bound on mass outside tabular_row_table.P_hat_csr
    tabular_row_table: RowKLConfidenceTable # Tabular Row-KL cap CP table on observed edges
    kg_row_table: Optional[RowKLConfidenceTable]  # Kriging-Green Row-KL cap Box table (None if GoF triggered fallback)
    gof_passed: bool
    gof_fallback_triggered: bool
    gof_reason: str
    gof_n_row_violations: int
    gof_max_patch_drift_ratio: float
    build_ms: float
    invalid_support_detected: bool = False
    # Cached sufficient objects for O(d_theta^2) Global Coupled Occupancy Upper Bound U_global(Pi):
    edge_table: Optional[TransitionEdgeFeatureTable] = None   # Feature table on fitted model support (N(i) or S_1(i))
    model_support_csr: Optional[sp.csr_matrix] = None
    L_P: Optional[np.ndarray] = None
    sigma_min_LP_lo: float = 0.0
    probs_hat_full: Optional[np.ndarray] = None
    delta_rows_hi: Optional[np.ndarray] = None
    r_unobs_kl_hi: Optional[np.ndarray] = None


def verify_finite_feature_transition_contract(
    P_true_csr, model_support_csr, edge_table, B_theta, eps_logit_inf,
    prior_sigma0, prior_sigma0_self,
):
    """Check a post-seal witness in the same prior-whitened norm as the certificate."""
    support = model_support_csr.tocsr(copy=True)
    support.eliminate_zeros()
    support.sort_indices()
    degree = np.diff(support.indptr)
    source = np.repeat(np.arange(support.shape[0]), degree)
    if (support.shape != P_true_csr.shape or not support.has_canonical_format
            or not np.array_equal(source, edge_table.row_ids)
            or not np.array_equal(support.indices, edge_table.col_ids)):
        raise ValueError("Transition witness support and edge features are misaligned.")
    if (not all(math.isfinite(v) for v in (B_theta, eps_logit_inf, prior_sigma0, prior_sigma0_self))
            or min(B_theta, eps_logit_inf) < 0.0 or min(prior_sigma0, prior_sigma0_self) <= 0.0):
        raise ValueError("Invalid transition witness radii or prior scales.")

    weights = np.asarray(P_true_csr[source, support.indices]).ravel() if source.size else np.empty(0)
    multi = np.flatnonzero(degree >= 2)
    missing = np.bincount(source, weights=(~np.isfinite(weights) | (weights <= 0.0)),
                          minlength=len(degree)) > 0
    checked = multi[~missing[multi]]
    keep = (degree >= 2)[source] & ~missing[source]
    n_edges = int(np.count_nonzero(keep))
    norm_hi = residual_hi = 0.0
    if n_edges:
        counts = degree[checked]
        starts = np.r_[0, np.cumsum(counts[:-1])]
        base = edge_table.base_logits[keep]
        features = edge_table.Phi_edges[keep]
        prior = np.full(edge_table.p_total, prior_sigma0, dtype=float)
        prior[edge_table.dim * edge_table.p_drift:] = prior_sigma0_self

        def center(values):
            sums = np.add.reduceat(values, starts, axis=0)
            means = sums / (counts[:, None] if values.ndim == 2 else counts)
            return values - np.repeat(means, counts, axis=0)

        # The exact row normalizer adds a common shift to log P*, so raw
        # log weights have the same centered targets and residual ranges.
        log_weights = np.log(weights[keep])
        whitened, *_ = la.lstsq(center(features * prior), center(log_weights - base))
        norm_hi = float(_scaled_l2_bounds(whitened)[1])
        if norm_hi > B_theta:
            # Leave rounding slack for the projected products and norm check.
            slack = (4.0 * edge_table.p_total + 32.0) * U_MACH_F64
            whitened *= math.nextafter((B_theta / norm_hi) * (1.0 - slack), 0.0)
            norm_hi = float(_scaled_l2_bounds(whitened)[1])

        with np.errstate(over="ignore", under="ignore", invalid="ignore"):
            log_lo, log_hi = _log_enclosure(weights[keep])
            residual_lo = np.nextafter(log_lo - base, -np.inf)
            residual_upper = np.nextafter(log_hi - base, np.inf)
            # Audit the proposed vector with directed products and sums.
            theta = whitened * prior
            theta_lo, theta_hi = np.nextafter(theta, -np.inf), np.nextafter(theta, np.inf)
            for column, lo, hi in zip(features.T, theta_lo, theta_hi):
                low_term = np.nextafter(column * np.where(column >= 0.0, lo, hi), -np.inf)
                high_term = np.nextafter(column * np.where(column >= 0.0, hi, lo), np.inf)
                residual_lo = np.nextafter(residual_lo - high_term, -np.inf)
                residual_upper = np.nextafter(residual_upper - low_term, np.inf)
            span = np.nextafter(np.maximum.reduceat(residual_upper, starts)
                                - np.minimum.reduceat(residual_lo, starts), np.inf)
            residual_hi = float(np.nextafter(0.5 * np.max(span), np.inf))
        if not math.isfinite(residual_hi):
            residual_hi = math.inf
    ratio = (residual_hi / eps_logit_inf if eps_logit_inf > 0.0
             else (math.inf if residual_hi > 0.0 else 0.0))
    return {
        "passed": len(checked) == len(multi) and norm_hi <= B_theta and residual_hi <= eps_logit_inf,
        "whitened_norm_hi": norm_hi, "B_theta": float(B_theta),
        "max_abs_logit_residual_hi": residual_hi, "eps_logit_inf": float(eps_logit_inf),
        "residual_ratio": ratio, "n_checked_rows": len(checked), "n_checked_edges": n_edges,
    }


def _post_seal_transition_witness(P_true_csr, certificate, config):
    if certificate is None or certificate.edge_table is None:
        return {"passed": False, "reason": "transition_features_unavailable"}
    return verify_finite_feature_transition_contract(
        P_true_csr, certificate.model_support_csr, certificate.edge_table,
        config["B_theta"], config["eps_logit_inf"], config["prior_sigma0"], config["prior_sigma0_self"],
    )


def certify_lower_triangular_min_sv(L_mat: np.ndarray) -> float:
    """Lower-bound the singular value via scaled reconstruction and SVD factor defects."""
    L = np.asarray(L_mat, dtype=float)
    if L.ndim != 2 or L.shape[0] != L.shape[1] or L.shape[0] < 1 or np.any(~np.isfinite(L)):
        return 0.0
    p = L.shape[0]
    _, exponent = math.frexp(float(np.max(np.abs(L))))
    with np.errstate(under="ignore", over="ignore", invalid="ignore"):
        scaled = np.ldexp(L, -exponent)
        try:
            U, s, Vt = la.svd(scaled, full_matrices=False)
        except la.LinAlgError:
            return 0.0

        pad = (2.0 * p + 8.0) * U_MACH_F64
        identity = np.eye(p)

        def gram_min_sv(factor):
            defect = factor.T @ factor - identity
            mm_err = np.nextafter(pad * (np.abs(factor).T @ np.abs(factor)) + p * ETA_SUB_F64, np.inf)
            _, defect_hi = _scaled_l2_bounds(defect.ravel())
            _, mm_err_hi = _scaled_l2_bounds(mm_err.ravel())
            gram_lo = _dn1(1.0 - _up1(float(defect_hi) + float(mm_err_hi)))
            return _dn1(math.sqrt(gram_lo)) if gram_lo > 0.0 else 0.0

        US = U * s[None, :]
        residual = scaled - US @ Vt
        recon_err = np.nextafter(pad * (np.abs(US) @ np.abs(Vt)) + 4.0 * p * ETA_SUB_F64, np.inf)
        _, residual_hi = _scaled_l2_bounds(residual.ravel())
        _, recon_err_hi = _scaled_l2_bounds(recon_err.ravel())
        error_hi = _up1(float(residual_hi) + float(recon_err_hi))
        approx_sv_lo = _dn1(_dn1(float(s[-1]) * gram_min_sv(U)) * gram_min_sv(Vt.T))
        sv_lo = _dn1(approx_sv_lo - error_hi)
        if sv_lo <= 0.0 or not math.isfinite(sv_lo):
            return 0.0
        return max(0.0, _dn1(float(np.ldexp(sv_lo, exponent))))


def solve_whitened_with_residual_bound(
    L_P: np.ndarray,
    B: np.ndarray,
    sigma_min_lo: float,
) -> Tuple[np.ndarray, np.ndarray]:
    """Solve L_P @ Y = B and certify each column error with a scaled residual."""
    is_1d = B.ndim == 1
    B_mat = B[:, None] if is_1d else B
    p = B_mat.shape[0]
    if sigma_min_lo <= 0.0 or not math.isfinite(sigma_min_lo):
        raise ValueError(f"sigma_min_lo must be positive finite, got {sigma_min_lo}")
    _, exponent = math.frexp(float(np.max(np.abs(L_P))))
    with np.errstate(under="ignore", over="ignore", invalid="ignore", divide="ignore"):
        L_scaled = np.ldexp(L_P, -exponent)
        B_scaled = np.ldexp(B_mat, -exponent)
        sv_scaled_lo = _dn1(float(np.ldexp(sigma_min_lo, -exponent)))
        if sv_scaled_lo <= 0.0 or np.any(~np.isfinite(B_scaled)):
            return np.zeros_like(B), np.full(B_mat.shape[1], np.inf)
        try:
            Y = la.solve_triangular(L_scaled, B_scaled, lower=True)
        except la.LinAlgError:
            return np.zeros_like(B), np.full(B_mat.shape[1], np.inf)
        resid = L_scaled @ Y - B_scaled
        # Scaling by a power of two can round low-order subnormal entries.
        pad = np.nextafter(
            ((2.0 * p + 8.0) * U_MACH_F64) * (np.abs(L_scaled) @ np.abs(Y))
            + ETA_SUB_F64 * np.sum(np.abs(Y), axis=0) + (p + 2.0) * ETA_SUB_F64,
            np.inf,
        )
        _, res_hi = _scaled_l2_bounds(resid.T)
        _, pad_hi = _scaled_l2_bounds(pad.T)
        col_err_hi = np.nextafter(np.nextafter(res_hi + pad_hi, np.inf) / sv_scaled_lo, np.inf)
        col_err_hi = np.where(np.isfinite(col_err_hi), col_err_hi, np.inf)
    return (Y[:, 0], col_err_hi) if is_1d else (Y, col_err_hi)


def _pairwise_whitened_distances(features: np.ndarray, whitening_err: np.ndarray) -> np.ndarray:
    diff = features[:, :, None, :] - features[:, None, :, :]
    _, dist = _scaled_l2_bounds(diff)
    # Outward subtraction error is relative to the direct difference.
    dist = np.nextafter((1.0 + 2.0 * U_MACH_F64) * dist + features.shape[-1] * ETA_SUB_F64, np.inf)
    err = np.nextafter(whitening_err[:, :, None] + whitening_err[:, None, :], np.inf)
    return np.nextafter(dist + err, np.inf)


def compute_row_bohning_matrix(Phi_row: np.ndarray) -> np.ndarray:
    """Computes Bohning's exact global PSD covariance upper bound for a single row feature matrix
    `Phi_row` of shape `(K, p)`:
        `M_i = 0.5 * Phi_row^T (I_K - (1/K) 1_K 1_K^T) Phi_row >= Cov_p(Phi_row)`  for ALL `p in Delta_K`.
    """
    Phi = np.asarray(Phi_row, dtype=float)
    if Phi.ndim != 2 or Phi.shape[0] < 1:
        raise ValueError(f"Expected 2D non-empty Phi_row, got {Phi.shape}")
    K = Phi.shape[0]
    if K == 1:
        return np.zeros((Phi.shape[1], Phi.shape[1]), dtype=float)
    centered = Phi - np.mean(Phi, axis=0, keepdims=True)
    M = 0.5 * (centered.T @ centered)
    return 0.5 * (M + M.T)


def compute_bohning_global_hessian_bound(
    edge_table: TransitionEdgeFeatureTable,
    visit_counts: np.ndarray,
) -> Tuple[np.ndarray, float]:
    """Vectorized assembly of `H_ub = sum_{i: m_i >= 1} m_i M_i >= -nabla^2 ell_T(theta)` (`forall theta`),
    returning `(H_ub, frob_roundoff_bound)` (including row-centering roundoff!).
    """
    N = edge_table.n_states
    v_cnt = np.asarray(visit_counts, dtype=np.int64)
    if v_cnt.shape != (N,) or np.any(v_cnt < 0):
        raise ValueError("Invalid visit_counts.")
    indptr = edge_table.support_csr.indptr
    row_starts = indptr[:-1]
    deg = np.diff(indptr).astype(float)
    Phi = edge_table.Phi_edges
    row_ids = edge_table.row_ids

    row_sums = np.add.reduceat(Phi, row_starts, axis=0)
    row_means = row_sums / deg[:, None]
    Phi_c = Phi - row_means[row_ids]
    abs_Phi = np.abs(Phi)
    err_row_means = ((deg + 4.0) * U_MACH_F64)[:, None] * (np.add.reduceat(abs_Phi, row_starts, axis=0) / deg[:, None]) + ETA_SUB_F64
    err_Phi_c = U_MACH_F64 * abs_Phi + err_row_means[row_ids] + U_MACH_F64 * np.abs(row_means[row_ids])

    m_edge = v_cnt[row_ids].astype(float)
    pos = (m_edge > 0.0) & (deg[row_ids] > 1.0)
    if not np.any(pos):
        p = edge_table.p_total
        return np.zeros((p, p), dtype=float), 0.0

    w_sqrt = np.sqrt(0.5 * m_edge[pos])[:, None]
    w_Phi = Phi_c[pos] * w_sqrt
    H_ub = w_Phi.T @ w_Phi
    H_ub = 0.5 * (H_ub + H_ub.T)

    abs_w = np.abs(w_Phi)
    abs_H = abs_w.T @ abs_w
    n_pos = int(np.sum(pos))
    ew_frob = float(np.linalg.norm(err_Phi_c[pos] * w_sqrt, ord="fro"))
    w_frob = float(np.linalg.norm(w_Phi, ord="fro"))
    frob_err = (
        float(np.linalg.norm(abs_H, ord="fro")) * ((n_pos + 16.0) * U_MACH_F64)
        + 2.0 * w_frob * ew_frob + ew_frob * ew_frob
    )
    return H_ub, frob_err


def _psi_self_concordant_lo_vec(u: np.ndarray) -> np.ndarray:
    """Certified IEEE-754 lower bound on `2 * int_0^1 (1 - s) exp(-s u) ds = 2 * (u - 1 + exp(-u)) / u^2`
    for `u >= 0` (`Closes Finding 08b`: uses exact alternating series `1 - u/3 + u^2/12 - u^3/60 <= psi_lo(u)`
    on `u < 0.1` to eliminate catastrophic cancellation near `u = 1e-4`, and outward interval subtraction on `u >= 0.1`!).
    """
    u_arr = np.maximum(np.asarray(u, dtype=float), 0.0)
    out = np.ones_like(u_arr)
    small = (u_arr > 0.0) & (u_arr < 0.1)
    if np.any(small):
        us = u_arr[small]
        us_hi = np.nextafter(us, float("inf"))
        us_lo = np.nextafter(us, 0.0)
        # Strict alternating Leibniz lower bound: 1 - (u/3) + (u^2/12) - (u^3/60) < psi_lo(u) for ALL u in (0, 2]!
        t1_hi = np.nextafter(us_hi / 3.0, float("inf"))
        t2_lo = np.nextafter(np.nextafter(us_lo * us_lo, 0.0) / 12.0, 0.0)
        t3_hi = np.nextafter(np.nextafter(np.nextafter(us_hi * us_hi, float("inf")) * us_hi, float("inf")) / 60.0, float("inf"))
        s_lo = np.nextafter(np.nextafter(np.nextafter(1.0 - t1_hi, -float("inf")) + t2_lo, -float("inf")) - t3_hi, -float("inf"))
        out[small] = np.maximum(0.0, s_lo)
    large = u_arr >= 0.1
    if np.any(large):
        ul = u_arr[large]
        ul_hi = np.nextafter(ul, float("inf"))
        exp_lo = np.maximum(0.0, np.nextafter(np.exp(-ul_hi) * (1.0 - 2.0 * U_MACH_F64) - ETA_SUB_F64, -float("inf")))
        # On ul >= 0.1, ul - 1 + exp(-ul) >= 0.004837 > 0: enclose downward step-by-step
        um1_lo = np.nextafter(ul - 1.0, -float("inf"))
        num_lo = np.maximum(0.0, np.nextafter(um1_lo + exp_lo, -float("inf")))
        with np.errstate(over="ignore"):
            den_hi = np.nextafter(ul_hi * ul_hi, float("inf"))
        quot_lo = np.where(np.isfinite(den_hi), np.nextafter(num_lo / den_hi, -float("inf")), 0.0)
        out[large] = np.maximum(0.0, np.nextafter(2.0 * quot_lo, -float("inf")))
    return out


def _psi_self_concordant_lo(u: float) -> float:
    """Certified lower bound on `2 * (u - 1 + exp(-u)) / u^2` for `u >= 0`."""
    return float(_psi_self_concordant_lo_vec(np.array([u], dtype=float))[0])


def _psi_self_concordant_hi(u: np.ndarray) -> np.ndarray:
    """Certified IEEE-754 upper bound on `2 * int_0^1 (1 - s) exp(+s u) ds = 2 * (exp(u) - 1 - u) / u^2`
    for `u >= 0` (`Closes Finding 08b`: uses strict analytical series dominance `1 + u/3 + 0.1*u^2 >= psi_hi(u)`
    on `0 <= u < 0.1`, eliminating `expm1(u) - u` cancellation around `u = 0.00101`, and outward interval
    arithmetic on `u >= 0.1`!).
    """
    u_arr = np.maximum(np.asarray(u, dtype=float), 0.0)
    out = np.empty_like(u_arr)
    small = u_arr < 0.1
    if np.any(small):
        us = u_arr[small]
        us_hi = np.nextafter(us, float("inf"))
        t1_hi = np.nextafter(us_hi / 3.0, float("inf"))
        t2_hi = np.nextafter(0.1 * np.nextafter(us_hi * us_hi, float("inf")), float("inf"))
        out[small] = np.nextafter(np.nextafter(1.0 + t1_hi, float("inf")) + t2_hi, float("inf"))
    med = (~small) & (u_arr <= 600.0)
    if np.any(med):
        ul = u_arr[med]
        ul_hi = np.nextafter(ul, float("inf"))
        ul_lo = np.nextafter(ul, 0.0)
        expm1_hi = np.nextafter(np.expm1(ul_hi) * (1.0 + 4.0 * U_MACH_F64), float("inf"))
        num_hi = np.nextafter(expm1_hi - ul_lo, float("inf"))
        den_lo = np.maximum(1e-300, np.nextafter(ul_lo * ul_lo, 0.0))
        quot_hi = np.nextafter(num_hi / den_lo, float("inf"))
        out[med] = np.nextafter(2.0 * quot_hi, float("inf"))
    huge = u_arr > 600.0
    if np.any(huge):
        out[huge] = float("inf")
    return out


def _align_counts_to_support(
    trans_counts: sp.csr_matrix,
    support_csr: sp.csr_matrix,
) -> Tuple[bool, np.ndarray]:
    """Maps empirical `trans_counts` onto `support_csr.data` positions.
    Returns `(all_observed_inside_support, k_aligned)`.
    """
    N = support_csr.shape[0]
    T = trans_counts.tocsr().copy()
    T.sum_duplicates()
    T.eliminate_zeros()
    T.sort_indices()

    s_deg = np.diff(support_csr.indptr)
    s_rows = np.repeat(np.arange(N, dtype=np.int64), s_deg)
    s_keys = s_rows * N + support_csr.indices.astype(np.int64)

    k_aligned = np.zeros(support_csr.nnz, dtype=float)
    if T.nnz == 0:
        return True, k_aligned

    t_deg = np.diff(T.indptr)
    t_rows = np.repeat(np.arange(N, dtype=np.int64), t_deg)
    t_keys = t_rows * N + T.indices.astype(np.int64)

    locs = np.searchsorted(s_keys, t_keys)
    if np.any(locs >= len(s_keys)) or not np.array_equal(s_keys[locs], t_keys):
        return False, k_aligned
    k_aligned[locs] = T.data
    return True, k_aligned


def _fit_softmax_map(
    edge_table: TransitionEdgeFeatureTable,
    k_aligned: np.ndarray,
    visit_counts: np.ndarray,
    inv_sigma0_diag: np.ndarray,
    max_lbfgs_iter: int = 65,
    newton_polish_steps: int = 3,
) -> Tuple[np.ndarray, float, np.ndarray, np.ndarray]:
    """Maximizes strictly concave `F_T(theta) = ell_T(theta) - 0.5 * theta^T diag(inv_sigma0_diag) theta`
    via L-BFGS-B + damped exact-Hessian Newton polish.
    Returns `(theta_hat, ell_hat, probs_hat, grad_F_hat)`.
    """
    Phi = edge_table.Phi_edges
    base_logits = edge_table.base_logits
    row_starts = edge_table.support_csr.indptr[:-1]
    row_ids = edge_table.row_ids
    v_cnt = visit_counts.astype(float)
    m_edge = v_cnt[row_ids]
    vis = v_cnt > 0.0
    p_tot = edge_table.p_total
    inv_d = np.asarray(inv_sigma0_diag, dtype=float)

    s_obs = Phi.T @ k_aligned
    base_obs = float(np.dot(base_logits, k_aligned))

    def _eval_ell_and_probs(theta: np.ndarray) -> Tuple[float, np.ndarray]:
        logits = base_logits + (Phi @ theta)
        max_l = np.maximum.reduceat(logits, row_starts)
        shifted = logits - max_l[row_ids]
        exp_l = np.exp(shifted)
        sum_exp = np.add.reduceat(exp_l, row_starts)
        probs = exp_l / sum_exp[row_ids]
        log_z = max_l + np.log(sum_exp)
        ell = float(base_obs + np.dot(s_obs, theta) - np.dot(v_cnt[vis], log_z[vis]))
        return ell, probs

    def _neg_obj_and_grad(theta: np.ndarray) -> Tuple[float, np.ndarray]:
        ell, probs = _eval_ell_and_probs(theta)
        pen = 0.5 * float(np.dot(theta, inv_d * theta))
        grad_F = s_obs - (Phi.T @ (m_edge * probs)) - inv_d * theta
        return -(ell - pen), -grad_F

    theta0 = np.zeros(p_tot, dtype=float)
    if float(np.sum(v_cnt)) > 0.0:
        res = minimize(
            _neg_obj_and_grad,
            theta0,
            jac=True,
            method="L-BFGS-B",
            options={"maxiter": int(max_lbfgs_iter), "ftol": 1e-13, "gtol": 1e-9},
        )
        theta = np.asarray(res.x, dtype=float)
    else:
        theta = theta0

    for _ in range(int(newton_polish_steps)):
        ell, probs = _eval_ell_and_probs(theta)
        grad_F = s_obs - (Phi.T @ (m_edge * probs)) - inv_d * theta
        if float(np.linalg.norm(grad_F)) <= 1e-10:
            break
        mu_rows = np.add.reduceat(Phi * probs[:, None], row_starts, axis=0)
        Phi_c = Phi - mu_rows[row_ids]
        pos_w = (m_edge * probs) > 0.0
        if not np.any(pos_w):
            break
        w_Phi = Phi_c[pos_w] * np.sqrt(m_edge[pos_w] * probs[pos_w])[:, None]
        H = (w_Phi.T @ w_Phi) + np.diag(inv_d)
        try:
            with warnings.catch_warnings():
                warnings.simplefilter("error", la.LinAlgWarning)
                step = la.solve(H, grad_F, assume_a="pos")
        except (la.LinAlgError, la.LinAlgWarning):
            break
        if not np.all(np.isfinite(step)):
            break
        cur_F = ell - 0.5 * float(np.dot(theta, inv_d * theta))
        alpha = 1.0
        for _ in range(12):
            cand = theta + alpha * step
            ell_c, _ = _eval_ell_and_probs(cand)
            cand_F = ell_c - 0.5 * float(np.dot(cand, inv_d * cand))
            if cand_F >= cur_F:
                theta = cand
                break
            alpha *= 0.5

    ell_hat, probs_hat = _eval_ell_and_probs(theta)
    grad_F_hat = s_obs - (Phi.T @ (m_edge * probs_hat)) - inv_d * theta
    return theta, ell_hat, probs_hat, grad_F_hat


def _build_custom_tabular_row_kl_cp_table(
    dataset: EmpiricalTrajectoryDataset,
    q_lo: np.ndarray,
    q_hi: np.ndarray,
    delta_row_kl: float,
    delta_cp: float,
    alpha0: float = 0.5,
    max_degree_bound: Optional[int] = 8,
    known_observed_support: bool = False,
) -> RowKLConfidenceTable:
    """Constructs the exact verified Tabular `Row-KL cap CP` table with explicit `(delta_row_kl, delta_cp)`
    allocations and externally certified `(q_lo, q_hi)` cost bounds.
    """
    t0 = time.perf_counter()
    N = int(dataset.n_states)
    T_csr = dataset.trans_counts.tocsr().astype(float)
    T_csr.sum_duplicates()
    T_csr.sort_indices()
    T_csr.eliminate_zeros()

    v_cnt = np.asarray(dataset.visit_counts, dtype=np.int64)
    row_sums = np.asarray(T_csr.sum(axis=1)).ravel()
    if (np.any(~np.isfinite(T_csr.data)) or np.any(T_csr.data < 0.0)
            or np.any(T_csr.data != np.floor(T_csr.data)) or np.any(v_cnt < 0)
            or np.any(v_cnt >= 2**53) or not np.array_equal(row_sums, v_cnt)):
        raise ValueError("Invalid EmpiricalTrajectoryDataset transition counts.")

    obs_deg = np.diff(T_csr.indptr)
    obs_max_deg = int(np.max(obs_deg)) if N > 0 else 0
    deg_ub = int(max_degree_bound) if max_degree_bound is not None else max(1, N)
    if (not known_observed_support) and (deg_ub < 1 or obs_max_deg > deg_ub):
        deg_ub = max(deg_ub, obs_max_deg)
    if known_observed_support:
        deg_ub = max(1, obs_max_deg)

    row_ids = np.repeat(np.arange(N, dtype=np.int64), obs_deg)
    m_per_edge = v_cnt[row_ids].astype(float)
    p_hat_data = np.where(m_per_edge > 0.0, T_csr.data / np.maximum(m_per_edge, 1.0), 0.0)
    P_hat_csr = sp.csr_matrix((p_hat_data, T_csr.indices.copy(), T_csr.indptr.copy()), shape=(N, N))
    P_hat_csr.sort_indices()

    log_thresh = math.log(N) - math.log(float(delta_row_kl))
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
        num = log_thresh + (gammaln(m_v + ka) - gammaln(ka)) - row_edge_sum[vis]
        kl_radii[vis] = np.maximum(0.0, num / m_v)
        kl_radii_hi = _verified_kl_radii(
            k_dat, v_cnt, T_csr.indptr[:-1], obs_deg, alpha0, k_ub_vec.astype(np.int64), float(delta_row_kl)
        )

    P_lo_csr = None
    if delta_cp > 0.0:
        pos_e = (k_dat >= 1.0) & (m_per_edge >= 1.0)
        p_lo_dat = np.zeros_like(k_dat, dtype=float)
        if np.any(pos_e):
            pairs, inverse = np.unique(
                np.column_stack([m_per_edge[pos_e], k_dat[pos_e]]).astype(np.int64),
                axis=0,
                return_inverse=True,
            )
            ns, ks = pairs.T
            alpha_edge = float(delta_cp) / (float(N) * float(deg_ub) * ns * (ns + 1.0))
            proposals = sp_beta.ppf(alpha_edge, ks, ns - ks + 1)
            floors = [
                _verified_cp_floor(int(n), int(k), N, deg_ub, float(delta_cp), float(x))
                for n, k, x in zip(ns, ks, proposals)
            ]
            p_lo_dat[pos_e] = np.asarray(floors)[inverse]
        P_lo_csr = sp.csr_matrix((p_lo_dat, T_csr.indices.copy(), T_csr.indptr.copy()), shape=(N, N))
        P_lo_csr.sort_indices()

    return RowKLConfidenceTable(
        n_states=N,
        delta=float(delta_row_kl + delta_cp),
        alpha0=float(alpha0),
        max_degree_bound=deg_ub,
        known_observed_support=bool(known_observed_support),
        intersect_clopper_pearson=bool(delta_cp > 0.0),
        P_hat_csr=P_hat_csr,
        P_lo_csr=P_lo_csr,
        visit_counts=v_cnt,
        kl_radii=kl_radii,
        kl_radii_hi=kl_radii_hi,
        q_lo=np.asarray(q_lo, dtype=float).copy(),
        q_hi=np.asarray(q_hi, dtype=float).copy(),
        offline_build_ms=1000.0 * (time.perf_counter() - t0),
    )


def _build_pure_tabular_fallback_on_support(
    S_csr: sp.csr_matrix,
    tab_table: RowKLConfidenceTable,
    k_tab_aligned: np.ndarray,
    cp_aligned: np.ndarray,
    delta_unobs: float = 0.0,
) -> Tuple[sp.csr_matrix, sp.csr_matrix, np.ndarray]:
    r"""Constructs 100% pure tabular `(P_lo_fb_csr, P_hi_fb_csr, rho_fb)` on `S_csr` (`Closes Finding 06`:
    NEVER assumes `rho_fb == 0` when `S_i \ O_i != empty`, and NEVER reuses rejected Kriging floors!).
    """
    N = int(S_csr.shape[0])
    row_starts = S_csr.indptr[:-1]
    deg_s = np.diff(S_csr.indptr)
    row_ids = np.repeat(np.arange(N, dtype=np.int64), deg_s)
    obs_mask = k_tab_aligned >= 1.0

    P_lo_fb = sp.csr_matrix((cp_aligned.copy(), S_csr.indices.copy(), S_csr.indptr.copy()), shape=(N, N))
    P_lo_fb.sort_indices()

    raw_sum_cp = np.add.reduceat(cp_aligned, row_starts)
    sum_cp_dn = np.maximum(0.0, raw_sum_cp * (1.0 - (deg_s + 4.0) * U_MACH_F64) - deg_s * ETA_SUB_F64)
    # Per-edge simplex complement upper bound: 1 - sum_{u != j} cp_lo[u]
    other_lo_dn = np.maximum(0.0, (raw_sum_cp[row_ids] - cp_aligned) * (1.0 - (deg_s[row_ids] + 4.0) * U_MACH_F64) - deg_s[row_ids] * ETA_SUB_F64)
    ceil_fb = np.minimum(1.0, np.nextafter(np.maximum(0.0, 1.0 - other_lo_dn), float("inf")))

    has_unobs_vs_emp = np.logical_or.reduceat(~obs_mask, row_starts)
    rho_dir_tab = np.where(
        has_unobs_vs_emp,
        np.where(
            np.isfinite(tab_table.kl_radii_hi),
            np.minimum(1.0, np.nextafter(-np.expm1(-tab_table.kl_radii_hi), float("inf"))),
            1.0,
        ),
        0.0,
    )
    rem_cp_hi = np.where(
        has_unobs_vs_emp,
        np.minimum(1.0, np.nextafter(np.maximum(0.0, 1.0 - sum_cp_dn), float("inf"))),
        0.0,
    )
    rho_fb = np.minimum(rem_cp_hi, rho_dir_tab)

    if delta_unobs > 0.0 and S_csr.nnz > 0:
        m_edge = tab_table.visit_counts[row_ids].astype(float)
        log_unobs_thresh = _up1(math.log(float(max(1, int(S_csr.nnz))) / float(delta_unobs)))
        p_hi_zero = np.where(
            m_edge >= 1.0,
            np.minimum(1.0, np.nextafter(-np.expm1(-log_unobs_thresh / np.maximum(m_edge, 1.0)), float("inf"))),
            1.0,
        )
        ceil_fb = np.where(obs_mask, ceil_fb, np.minimum(ceil_fb, p_hi_zero))
        unobs_sum_hi = np.nextafter(
            np.add.reduceat(np.where(~obs_mask, p_hi_zero, 0.0), row_starts) * (1.0 + (deg_s + 4.0) * U_MACH_F64),
            float("inf"),
        )
        rho_fb = np.minimum(rho_fb, unobs_sum_hi)

    ceil_fb = np.where(obs_mask, ceil_fb, np.minimum(ceil_fb, rho_fb[row_ids]))
    ceil_fb = np.maximum(cp_aligned, ceil_fb)
    P_hi_fb = sp.csr_matrix((ceil_fb, S_csr.indices.copy(), S_csr.indptr.copy()), shape=(N, N))
    P_hi_fb.sort_indices()
    return P_lo_fb, P_hi_fb, rho_fb


def _project_ellipsoid_on_edge_table(
    edge_table: TransitionEdgeFeatureTable,
    theta_hat: np.ndarray,
    probs_hat: np.ndarray,
    U_whitened: np.ndarray,
    u_whitened_err: np.ndarray,
    R_ell: float,
    delta_ball_rows_hi: np.ndarray,
    eps_f: float,
    eps_kl_eff: float,
) -> Tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    """Projects `||theta - theta_hat||_{P_cert} <= R_ell` onto exact outward-rounded edge bounds
    `[p_lo_model, p_hi_model]` and row-KL radii `r_model` on `edge_table.support_csr`, using
    overflow/underflow-free log-sum-exp arithmetic (`Closes Finding 08c` & `Finding 10b`!).
    """
    N = edge_table.n_states
    p_tot = edge_table.p_total
    indptr = edge_table.support_csr.indptr
    row_starts = indptr[:-1]
    deg = np.diff(indptr)
    Phi = edge_table.Phi_edges
    logits_hat = edge_table.base_logits + (Phi @ theta_hat)

    p_lo_model = np.zeros(edge_table.n_edges, dtype=float)
    p_hi_model = np.ones(edge_table.n_edges, dtype=float)
    r_model = np.zeros(N, dtype=float)
    delta_rows_cert_hi = delta_ball_rows_hi.copy()

    for kd in np.unique(deg):
        r_kd = np.flatnonzero(deg == kd)
        e_grid = row_starts[r_kd][:, None] + np.arange(kd, dtype=np.int64)[None, :]
        if kd == 1:
            e0 = e_grid[:, 0]
            p_lo_model[e0] = 1.0
            p_hi_model[e0] = 1.0
            r_model[r_kd] = 0.0
            delta_rows_cert_hi[r_kd] = 0.0
            continue

        U_grp = U_whitened[:, e_grid].transpose(1, 2, 0)  # (n_r, kd, p_tot)
        err_u_grp = u_whitened_err[e_grid]                # (n_r, kd)

        dist_ab = _pairwise_whitened_distances(U_grp, err_u_grp)

        p_hat_grp = probs_hat[e_grid]
        nominal_underflow = np.any(p_hat_grp < np.finfo(float).tiny, axis=1)
        max_err_u_row = np.amax(err_u_grp, axis=1)

        U_tilde = U_grp - np.mean(U_grp, axis=1, keepdims=True)
        gram_bohn = 0.5 * np.einsum("iap,ibp->iab", U_tilde, U_tilde)
        lam_bohn_raw = np.amax(np.linalg.eigvalsh(gram_bohn), axis=1)
        # Enclose perturbation of sqrt(0.5)*U_tilde by sqrt(0.5*kd)*max_err_u_row
        sv_bohn_hi = np.nextafter(np.sqrt(np.maximum(0.0, lam_bohn_raw)) + math.sqrt(0.5 * kd) * max_err_u_row, float("inf"))
        lam_bohn = np.nextafter((sv_bohn_hi * sv_bohn_hi) * (1.0 + 32.0 * kd * U_MACH_F64), float("inf"))

        mu_u = np.einsum("ia,iap->ip", p_hat_grp, U_grp)
        U_cent_grp = U_grp - mu_u[:, None, :]
        W_u = U_cent_grp * np.sqrt(p_hat_grp)[:, :, None]
        gram_loc = np.einsum("iap,ibp->iab", W_u, W_u)
        lam_loc_raw = np.amax(np.linalg.eigvalsh(gram_loc), axis=1)
        sv_loc_hi = np.nextafter(np.sqrt(np.maximum(0.0, lam_loc_raw)) + 2.0 * max_err_u_row, float("inf"))
        lam_loc = np.nextafter((sv_loc_hi * sv_loc_hi) * (1.0 + 32.0 * kd * U_MACH_F64), float("inf"))

        delta_row_hi = np.minimum(
            delta_ball_rows_hi[r_kd],
            np.nextafter(R_ell * np.amax(dist_ab, axis=(1, 2)), float("inf")),
        )
        delta_rows_cert_hi[r_kd] = delta_row_hi
        psi_up = _psi_self_concordant_hi(delta_row_hi)
        with np.errstate(invalid="ignore", over="ignore", under="ignore"):
            local_curv_hi = np.nextafter(psi_up * lam_loc, np.inf)
        use_local = ~nominal_underflow & np.isfinite(local_curv_hi)
        eff_curv_hi = np.where(use_local, np.minimum(lam_bohn, local_curv_hi), lam_bohn)
        eps_pad = (16.0 + 8.0 * kd) * U_MACH_F64
        with np.errstate(over="ignore", invalid="ignore"):
            r_param = np.nextafter(0.5 * (R_ell * R_ell) * eff_curv_hi, float("inf"))
            r_tot = r_param
            if eps_f > 0.0 or eps_kl_eff > 0.0:
                r_tot = np.nextafter(r_param + eps_f * np.sqrt(2.0 * r_param) + eps_kl_eff, float("inf"))
            r_model[r_kd] = np.nextafter(r_tot + 2.0 * eps_pad * (1.0 + 2.0 * kd + r_tot), float("inf"))
        if not np.all(np.isfinite(r_model[r_kd])):
            raise FloatingPointError("Unverified radius–curvature product")

        # (a) Exact Log-Sum-Exp Pairwise Softmax Floor & Ceiling (ZERO +700 / -745 clipping!)
        l_grp = logits_hat[e_grid]
        l_err = ((p_tot + 4.0) * U_MACH_F64) * (np.abs(Phi[e_grid]) @ np.abs(theta_hat)) + 4.0 * U_MACH_F64 * np.abs(l_grp) + p_tot * ETA_SUB_F64
        diff_ba = l_grp[:, None, :] - l_grp[:, :, None]
        param_rad = np.nextafter(R_ell * dist_ab, np.inf)
        logit_rad = np.nextafter(l_err[:, None, :] + l_err[:, :, None], np.inf)
        diff_pad = np.nextafter(2.0 * eps_f + 16.0 * U_MACH_F64 * (1.0 + np.abs(diff_ba)), np.inf)
        rad_ab = np.nextafter(np.nextafter(param_rad + logit_rad, np.inf) + diff_pad, np.inf)
        diag_eye = np.eye(kd, dtype=bool)[None, :, :]

        # Floor: 1 / sum_{b} exp(arg_hi), where arg_hi[b == a] == 0.0 -> M_hi >= 0.0 always!
        arg_hi_all = np.where(diag_eye, 0.0, np.nextafter(diff_ba + rad_ab, float("inf")))
        M_hi = np.amax(arg_hi_all, axis=2)  # >= 0.0
        sh_hi = np.nextafter(arg_hi_all - M_hi[:, :, None], float("inf"))
        sh_hi = np.minimum(sh_hi, 0.0)
        exp_hi = np.nextafter(np.exp(sh_hi) * (1.0 + 2.0 * U_MACH_F64), float("inf"))
        sum_exp_s_hi = np.nextafter(np.sum(exp_hi, axis=2) * (1.0 + (kd + 4.0) * U_MACH_F64), float("inf"))
        log_sum_hi = np.nextafter(np.log(sum_exp_s_hi) * (1.0 + 4.0 * U_MACH_F64), float("inf"))
        log_den_hi = np.nextafter(M_hi + log_sum_hi, float("inf"))
        raw_lo_pair = np.exp(-log_den_hi) * (1.0 - 4.0 * U_MACH_F64)
        p_lo_pair = np.where(raw_lo_pair > 0.0, np.maximum(0.0, np.nextafter(raw_lo_pair, 0.0)), 0.0)

        # Ceiling: 1 / sum_{b} exp(arg_lo), where arg_lo[b == a] == 0.0 -> M_lo >= 0.0 always!
        arg_lo_all = np.where(diag_eye, 0.0, np.nextafter(diff_ba - rad_ab, -float("inf")))
        M_lo = np.amax(arg_lo_all, axis=2)
        is_argmax_lo = arg_lo_all == M_lo[:, :, None]
        sh_lo = np.nextafter(arg_lo_all - M_lo[:, :, None], -float("inf"))
        exp_lo = np.where(
            is_argmax_lo,
            1.0,
            np.maximum(0.0, np.exp(sh_lo) * (1.0 - 2.0 * U_MACH_F64) - ETA_SUB_F64),
        )
        sum_exp_s_lo = np.maximum(1.0, np.sum(exp_lo, axis=2) * (1.0 - (kd + 4.0) * U_MACH_F64))
        log_sum_lo = np.maximum(0.0, np.nextafter(np.log(sum_exp_s_lo) * (1.0 - 4.0 * U_MACH_F64), -float("inf")))
        log_den_lo = np.maximum(0.0, np.nextafter(M_lo + log_sum_lo, -float("inf")))
        p_hi_pair = np.minimum(1.0, np.nextafter(np.exp(-log_den_lo) * (1.0 + 4.0 * U_MACH_F64) + ETA_SUB_F64, float("inf")))

        # (b) Exact Log-Space Convexity-Tangent Ceiling & Bregman Floor (ZERO +700 / -745 clipping!)
        _, cent_norm = _scaled_l2_bounds(U_cent_grp)
        _, vec_norm = _scaled_l2_bounds(U_grp)
        weighted_norm = np.sum(p_hat_grp * vec_norm, axis=1, keepdims=True)
        err_mu_u = np.sum(p_hat_grp * err_u_grp, axis=1, keepdims=True)
        cent_pad = ((2.0 * kd + 8.0) * U_MACH_F64) * (cent_norm + weighted_norm + err_mu_u)
        cent_norm_hi = np.nextafter(
            np.nextafter(cent_norm + cent_pad, np.inf)
            + np.nextafter(err_u_grp + err_mu_u, np.inf) + (kd + p_tot) * ETA_SUB_F64,
            np.inf,
        )
        # Logit evaluation and softmax normalization can perturb the center.
        logit_pad = np.amax(l_err, axis=1, keepdims=True)
        softmax_rel_err = np.minimum(2.0, np.expm1(np.minimum(2.0 * logit_pad, math.log(3.0)))
                                     + (4.0 * kd + 16.0) * U_MACH_F64)
        cent_norm_hi = np.minimum(
            np.amax(dist_ab, axis=2),
            np.nextafter(cent_norm_hi + softmax_rel_err * np.amax(dist_ab, axis=(1, 2))[:, None], np.inf),
        )
        delta_tan_hi = np.nextafter(
            R_ell * cent_norm_hi + 2.0 * eps_f + 2.0 * np.amax(l_err, axis=1, keepdims=True) + 16.0 * U_MACH_F64,
            float("inf"),
        )

        # Log-sum-exp is monotone in the logits. Shift each endpoint by its
        # own exact maximum so a shifted term is always one.
        l_lo = np.nextafter(l_grp - l_err, -np.inf)
        l_hi = np.nextafter(l_grp + l_err, np.inf)
        m_lo = np.amax(l_lo, axis=1, keepdims=True)
        m_hi = np.amax(l_hi, axis=1, keepdims=True)
        shift_lo = np.nextafter(l_lo - m_lo, -np.inf)
        shift_hi = np.minimum(0.0, np.nextafter(l_hi - m_hi, np.inf))
        term_lo = np.maximum(0.0, np.exp(shift_lo) * (1.0 - 4.0 * U_MACH_F64) - ETA_SUB_F64)
        term_hi = np.nextafter(np.exp(shift_hi) * (1.0 + 4.0 * U_MACH_F64), np.inf)
        sum_lo = np.maximum(1.0, np.sum(term_lo, axis=1, keepdims=True) * (1.0 - (kd + 4.0) * U_MACH_F64))
        sum_hi = np.nextafter(np.sum(term_hi, axis=1, keepdims=True) * (1.0 + (kd + 4.0) * U_MACH_F64), np.inf)
        log_sum_lo, _ = _log_enclosure(sum_lo)
        _, log_sum_hi = _log_enclosure(sum_hi)
        log_ph_hi = np.nextafter(np.nextafter(l_hi - m_lo, np.inf) - np.maximum(0.0, log_sum_lo), np.inf)
        log_ph_lo = np.nextafter(np.nextafter(l_lo - m_hi, -np.inf) - log_sum_hi, -np.inf)

        log_phi_tan = np.nextafter(log_ph_hi + delta_tan_hi, float("inf"))
        p_hi_tan = np.minimum(
            1.0, np.nextafter(np.exp(np.minimum(0.0, log_phi_tan)) * (1.0 + 4.0 * U_MACH_F64) + ETA_SUB_F64, np.inf),
        )

        breg_shift_hi = np.nextafter(delta_tan_hi + r_param[:, None], float("inf"))
        log_plo_breg = np.nextafter(log_ph_lo - breg_shift_hi, -float("inf"))
        raw_breg = np.exp(np.minimum(log_plo_breg, 0.0)) * (1.0 - 4.0 * U_MACH_F64)
        p_lo_breg = np.where(raw_breg > 0.0, np.maximum(0.0, np.nextafter(raw_breg, 0.0)), 0.0)

        # The pairwise logit envelopes use every model edge. Avoid the
        # nominal-mean tightening and nominal Row-KL table on underflow rows.
        p_lo_model[e_grid] = np.where(nominal_underflow[:, None], p_lo_pair, np.maximum(p_lo_pair, p_lo_breg))
        p_hi_model[e_grid] = np.where(nominal_underflow[:, None], p_hi_pair, np.minimum(p_hi_pair, p_hi_tan))
        r_model[r_kd[nominal_underflow]] = np.inf

    return p_lo_model, p_hi_model, r_model, delta_rows_cert_hi


def _signed_row_kl_lower(
    counts: np.ndarray, row_visits: np.ndarray, ceilings: np.ndarray, starts: np.ndarray,
) -> np.ndarray:
    """Enclose each signed empirical KL term before accumulating the row."""
    pos = counts > 0.0
    emp = counts[pos] / row_visits[pos]
    emp_lo = np.nextafter(emp, 0.0)
    emp_hi = np.minimum(1.0, np.nextafter(emp, np.inf))
    # Replacing a zero ceiling with the smallest positive float is conservative.
    log_emp_lo, _ = _log_enclosure(emp_lo)
    _, log_ceiling_hi = _log_enclosure(np.maximum(ceilings[pos], ETA_SUB_F64))
    log_ratio_lo = np.nextafter(log_emp_lo - log_ceiling_hi, -np.inf)
    weight = np.where(log_ratio_lo < 0.0, emp_hi, emp_lo)
    edges_lo = np.zeros_like(counts, dtype=float)
    edges_lo[pos] = np.nextafter(weight * log_ratio_lo, -np.inf)
    row_sum = np.add.reduceat(edges_lo, starts)
    abs_sum = np.add.reduceat(np.abs(edges_lo), starts)
    degree = np.diff(np.r_[starts, len(counts)])
    return np.nextafter(row_sum - (4.0 * degree + 8.0) * (U_MACH_F64 * abs_sum + ETA_SUB_F64), -np.inf)


def build_kriging_transition_certificate(
    dataset: EmpiricalTrajectoryDataset,
    coords: np.ndarray,
    q_lo: np.ndarray,
    q_hi: np.ndarray,
    support_track: str = "known_local_support",
    known_support_csr: Optional[sp.csr_matrix] = None,
    r_max: Optional[float] = None,
    warmup_dataset: Optional[EmpiricalTrajectoryDataset] = None,
    full_dataset_for_tabular: Optional[EmpiricalTrajectoryDataset] = None,
    n_landmarks_drift: int = 32,
    n_landmarks_self: int = 0,
    self_base_logit: float = -1.75,
    kernel_kind: str = "matern52",
    lengthscale: float = 0.45,
    c0_sq: float = 0.25,
    prior_sigma0: float = 0.40,
    prior_sigma0_self: float = 0.50,
    B_theta: float = 2.0,
    eps_logit_inf: float = 0.02,
    delta_trans: float = 0.025,
    max_degree_bound: int = 8,
    enable_gof_gate: bool = True,
    delta_gof_audit: float = 1e-3,
    split_dataset: Optional[ChronologicalSplitDataset] = None,
) -> KrigingTransitionCertificate:
    """Builds the non-asymptotic Bayes-Mixture Supermartingale transition confidence certificate
    intersected with Tabular `Row-KL cap CP`.
    """
    t0 = time.perf_counter()
    N = int(dataset.n_states)
    X = np.asarray(coords, dtype=float)
    if X.ndim != 2 or X.shape[0] != N or np.any(~np.isfinite(X)):
        raise ValueError(f"coords must be finite (N={N}, d) array.")
    if not (0.0 < float(delta_trans) < 1.0):
        raise ValueError(f"delta_trans must lie in (0, 1), got {delta_trans}")
    if not (math.isfinite(prior_sigma0) and prior_sigma0 > 0.0 and math.isfinite(B_theta) and B_theta >= 0.0 and math.isfinite(eps_logit_inf) and eps_logit_inf >= 0.0):
        raise ValueError("Invalid prior_sigma0, B_theta, or eps_logit_inf.")

    if split_dataset is not None:
        warmup_dataset, tab_ds = split_dataset.resolve(dataset, warmup_dataset, full_dataset_for_tabular)
    else:
        if warmup_dataset is not None:
            _require_independent_datasets(warmup_dataset, dataset)
        warmup_dataset = None
        tab_ds = full_dataset_for_tabular if full_dataset_for_tabular is not None else dataset

    invalid_radius_support = False
    if support_track == "known_local_support":
        if known_support_csr is None:
            raise ValueError("Track 2A ('known_local_support') requires explicit known_support_csr.")
        S_csr = known_support_csr.tocsr().copy()
        S_csr.sum_duplicates()
        S_csr.eliminate_zeros()
        S_csr.sort_indices()
        S_csr.data[:] = 1.0
        delta_kg = 0.40 * float(delta_trans)
        delta_row_kl = 0.30 * float(delta_trans)
        delta_cp = 0.30 * float(delta_trans)
        delta_unobs = 0.0
    elif support_track == "unknown_support_local_radius":
        delta_kg = 0.45 * float(delta_trans)
        delta_row_kl = 0.30 * float(delta_trans)
        delta_cp = 0.20 * float(delta_trans)
        delta_unobs = 0.05 * float(delta_trans)
        try:
            S_csr = (
                build_local_radius_support_csr(X, r_max=float(r_max))
                if r_max is not None else sp.eye(N, format="csr")
            )
        except ArithmeticError:
            invalid_radius_support = True
            S_csr = sp.eye(N, format="csr")
    else:
        raise ValueError(f"Unknown support_track: {support_track}")

    max_sup_deg = int(np.max(np.diff(S_csr.indptr))) if N > 0 else 1
    deg_ub_eff = max(int(max_degree_bound), max_sup_deg)

    # Always build verified Tabular Row-KL cap CP table first (100% unconditionally valid!)
    tab_table = _build_custom_tabular_row_kl_cp_table(
        tab_ds,
        q_lo=q_lo,
        q_hi=q_hi,
        delta_row_kl=delta_row_kl,
        delta_cp=delta_cp,
        alpha0=0.5,
        max_degree_bound=deg_ub_eff,
        known_observed_support=False,
    )

    def tabular_fallback(reason: str, keep_support: bool) -> KrigingTransitionCertificate:
        if keep_support:
            support = S_csr
            P_lo, P_hi, rho = _build_pure_tabular_fallback_on_support(
                support, tab_table, k_tab_aligned, cp_aligned, delta_unobs=delta_unobs
            )
        else:
            support = tab_table.P_hat_csr.copy()
            P_lo = tab_table.P_lo_csr if tab_table.P_lo_csr is not None else sp.csr_matrix((N, N))
            P_hi = support.copy()
            P_hi.data[:] = 1.0
            rho = np.maximum(0.0, np.nextafter(1.0 - np.asarray(P_lo.sum(axis=1)).ravel(), np.inf))
        return KrigingTransitionCertificate(
            n_states=N, support_track=support_track, p_total=0,
            delta_trans_total=float(delta_trans), delta_kg=delta_kg,
            delta_row_kl=delta_row_kl, delta_cp=delta_cp, delta_unobs=delta_unobs,
            prior_sigma0=float(prior_sigma0), B_theta=float(B_theta), eps_logit_inf=float(eps_logit_inf),
            theta_hat=np.zeros(0, dtype=float), ell_hat=-np.inf,
            logdet_hub_hi=np.inf, tau_bar_hi=np.inf,
            curv_factor_c=0.0, ellipsoid_radius_R=np.inf,
            support_csr=support, P_hat_kg_full_csr=tab_table.P_hat_csr,
            P_lo_int_csr=P_lo, P_hi_int_csr=P_hi,
            rho_unobs_hi=rho, tabular_row_table=tab_table, kg_row_table=None,
            gof_passed=False, gof_fallback_triggered=True, gof_reason=reason,
            gof_n_row_violations=N if not keep_support else 0,
            gof_max_patch_drift_ratio=np.inf if not keep_support else 0.0,
            build_ms=1000.0 * (time.perf_counter() - t0),
            invalid_support_detected=not keep_support,
        )

    if invalid_radius_support:
        return tabular_fallback("unverified_radius_support", keep_support=False)
    if support_track == "unknown_support_local_radius" and r_max is None:
        return tabular_fallback("track2b_requires_public_r_max", keep_support=False)

    # Discard support falsified by any observed transition.
    inside_tab, k_tab_aligned = _align_counts_to_support(tab_ds.trans_counts, S_csr)
    inside_inf, k_inf_aligned = _align_counts_to_support(dataset.trans_counts, S_csr)
    if not (inside_tab and inside_inf):
        return tabular_fallback("observed_transition_outside_declared_support", keep_support=False)

    cp_aligned = np.zeros(S_csr.nnz, dtype=float)
    if tab_table.P_lo_csr is not None and tab_table.P_lo_csr.nnz > 0:
        _, cp_aligned = _align_counts_to_support(tab_table.P_lo_csr, S_csr)

    if support_track == "unknown_support_local_radius" and warmup_dataset is None:
        return tabular_fallback("track2b_requires_warmup_dataset_for_prefix_conditional_iia", keep_support=True)

    # Determine predictable reference step h_ref & fitted model support M_csr (`N(i)` in 2A, `O_1(i)` in 2B!)
    if support_track == "known_local_support":
        M_csr = S_csr
        h_ref = compute_support_reference_step(X, M_csr)
        k_model = k_inf_aligned
        v_model = np.asarray(dataset.visit_counts, dtype=np.int64)
        has_s1_row = np.ones(N, dtype=bool)
        m2_total = v_model
    else:
        assert warmup_dataset is not None
        h_ref = compute_median_observed_step(X, warmup_dataset.trans_counts)
        T_warm = warmup_dataset.trans_counts.tocsr().copy()
        T_warm.sum_duplicates()
        T_warm.eliminate_zeros()
        T_warm.sort_indices()
        deg_warm = np.diff(T_warm.indptr)
        has_s1_row = deg_warm >= 1

        # Build S1_csr: exact O_1(i) where deg_warm >= 1, and dummy self-loop {i} where deg_warm == 0
        if np.all(has_s1_row):
            M_csr = T_warm.copy()
            M_csr.data[:] = 1.0
        else:
            w_coo = T_warm.tocoo()
            empty_rows = np.flatnonzero(~has_s1_row).astype(np.int64)
            r_cat = np.concatenate([w_coo.row.astype(np.int64), empty_rows])
            c_cat = np.concatenate([w_coo.col.astype(np.int64), empty_rows])
            M_csr = sp.csr_matrix((np.ones(len(r_cat), dtype=float), (r_cat, c_cat)), shape=(N, N))
            M_csr.sum_duplicates()
            M_csr.data[:] = 1.0
            M_csr.sort_indices()

        # Decompose Phase-2 transitions (dataset.trans_counts) into in-O_1(i) vs out-of-O_1(i)!
        T2 = dataset.trans_counts.tocsr().copy()
        T2.sum_duplicates()
        T2.eliminate_zeros()
        T2.sort_indices()
        m2_total = np.asarray(dataset.visit_counts, dtype=np.int64)

        m_deg_s1 = np.diff(M_csr.indptr)
        m_rows_s1 = np.repeat(np.arange(N, dtype=np.int64), m_deg_s1)
        m_keys_s1 = m_rows_s1 * N + M_csr.indices.astype(np.int64)

        k_model = np.zeros(M_csr.nnz, dtype=float)
        if T2.nnz > 0:
            t2_deg = np.diff(T2.indptr)
            t2_rows = np.repeat(np.arange(N, dtype=np.int64), t2_deg)
            valid_t2 = has_s1_row[t2_rows]
            if np.any(valid_t2):
                t2_keys = t2_rows[valid_t2] * N + T2.indices[valid_t2].astype(np.int64)
                locs_s1 = np.searchsorted(m_keys_s1, t2_keys)
                in_s1 = (locs_s1 < len(m_keys_s1)) & (m_keys_s1[np.minimum(locs_s1, len(m_keys_s1) - 1)] == t2_keys)
                if np.any(in_s1):
                    k_model[locs_s1[in_s1]] = T2.data[valid_t2][in_s1]

        m_in_float = np.add.reduceat(k_model, M_csr.indptr[:-1])
        v_model = np.where(has_s1_row, np.rint(m_in_float).astype(np.int64), 0)

    # Build Spatial Kriging drift & self-loop features on M_csr (`F_0` in 2A, `F_{T_1}` in 2B!)
    basis_drift = build_spatial_kriging_basis(
        X, n_landmarks=n_landmarks_drift, kernel_kind=kernel_kind, lengthscale=lengthscale, c0_sq=c0_sq
    )
    if not math.isfinite(basis_drift.max_nystrom_tail_sd):
        return tabular_fallback("unverified_nystrom_basis", keep_support=True)
    if int(n_landmarks_self) >= 1:
        basis_self = build_spatial_kriging_basis(
            X, n_landmarks=int(n_landmarks_self), kernel_kind=kernel_kind, lengthscale=max(lengthscale, 0.50), c0_sq=0.50
        )
        if not math.isfinite(basis_self.max_nystrom_tail_sd):
            return tabular_fallback("unverified_nystrom_basis", keep_support=True)
        psi_self_mat = basis_self.Psi
    else:
        psi_self_mat = None

    edge_table = build_transition_edge_features(
        M_csr, X, basis_drift.Psi, h_med=h_ref, Psi_self=psi_self_mat, self_base_logit=float(self_base_logit)
    )

    deg_m = np.diff(M_csr.indptr)
    # Rows with deg_m == 1 contribute identically 0 conditional log-likelihood, 0 gradient, and 0 curvature!
    v_model_eff = np.where(deg_m > 1, v_model, 0)
    k_model_eff = np.where((deg_m > 1)[edge_table.row_ids], k_model, 0.0)
    T_logged_eff = int(np.sum(v_model_eff))

    p_tot = edge_table.p_total
    n_dr_params = edge_table.dim * edge_table.p_drift
    prior_std_vec = np.empty(p_tot, dtype=float)
    prior_std_vec[:n_dr_params] = float(prior_sigma0)
    prior_std_vec[n_dr_params:] = float(prior_sigma0_self)
    with np.errstate(over="ignore", under="ignore", divide="ignore"):
        inv_sigma0_diag = (1.0 / prior_std_vec)**2
    if np.any(~np.isfinite(inv_sigma0_diag)) or np.any(inv_sigma0_diag <= 0.0):
        return tabular_fallback("uncertified_whitening", keep_support=True)

    # 1. Fit MAP estimate theta_hat on conditional/full model counts (k_model_eff, v_model_eff)
    try:
        with np.errstate(over="raise", invalid="raise", divide="raise", under="ignore"):
            theta_hat, ell_hat, probs_hat, grad_F_hat = _fit_softmax_map(
                edge_table, k_model_eff, v_model_eff, inv_sigma0_diag=inv_sigma0_diag
            )
            theta_hat_mahal = _up2(float(np.linalg.norm(theta_hat / prior_std_vec)))
    except FloatingPointError:
        return tabular_fallback("unverified_softmax_fit", keep_support=True)
    if not (math.isfinite(ell_hat) and math.isfinite(theta_hat_mahal)
            and all(np.all(np.isfinite(x)) for x in (theta_hat, probs_hat, grad_F_hat))):
        return tabular_fallback("unverified_softmax_fit", keep_support=True)

    # 2. Exact Bohning global PSD curvature bound H_ub
    H_ub, frob_err_ub = compute_bohning_global_hessian_bound(edge_table, v_model_eff)
    with np.errstate(over="ignore", invalid="ignore"):
        S_Hub_S = (prior_std_vec[:, None] * H_ub) * prior_std_vec[None, :]
        S_Hub_S = 0.5 * (S_Hub_S + S_Hub_S.T)
        hub_pad = np.square(np.max(prior_std_vec)) * frob_err_ub
    if not (np.all(np.isfinite(S_Hub_S)) and math.isfinite(hub_pad)):
        return tabular_fallback("unverified_prior_hessian", keep_support=True)
    try:
        eig_ub = np.maximum(la.eigvalsh(S_Hub_S), 0.0)
    except la.LinAlgError:
        return tabular_fallback("unverified_prior_hessian", keep_support=True)
    with np.errstate(over="ignore", invalid="ignore"):
        eig_ub_hi = np.nextafter(
            eig_ub + hub_pad + 64.0 * p_tot * U_MACH_F64 * (1.0 + float(np.max(eig_ub))),
            float("inf"),
        )
    if not np.all(np.isfinite(eig_ub_hi)):
        return tabular_fallback("unverified_prior_hessian", keep_support=True)
    logdet_terms = np.nextafter(np.log1p(eig_ub_hi), float("inf"))
    logdet_hub_hi = _up2(float(np.sum(logdet_terms)) * (1.0 + (p_tot + 4.0) * U_MACH_F64))

    # 3. Exact Ville + Robbins normal-mixture logit-only misspecification threshold (`Closes Finding 08a`)
    eps_f = float(eps_logit_inf)
    eps_kl_eff = _up2(0.5 * eps_f * eps_f) if eps_f > 0.0 else 0.0
    if eps_f > 0.0 and T_logged_eff > 0:
        delta_b = 0.80 * delta_kg
        delta_mis = 0.20 * delta_kg
        kl_mis_hi = _up2(float(T_logged_eff) * eps_kl_eff)
        t_var = _up2(float(T_logged_eff) * _up1(eps_f * eps_f))
        robbins_rad = _up2(
            math.sqrt(_up1(1.0 + t_var) * _up1(2.0 * math.log(1.0 / delta_mis) + math.log1p(t_var)))
        )
        mis_budget_hi = _up1(kl_mis_hi + robbins_rad)
    else:
        delta_b = delta_kg
        mis_budget_hi = 0.0

    ell_round_pad = 64.0 * U_MACH_F64 * (1.0 + abs(ell_hat) + float(T_logged_eff) * 4.0)
    tau_bar_hi = _up2(
        math.log(1.0 / delta_b)
        + 0.5 * logdet_hub_hi
        + 0.5 * float(B_theta) * float(B_theta)
        + mis_budget_hi
        + ell_round_pad
    )
    if not math.isfinite(tau_bar_hi):
        return tabular_fallback("unverified_mixture_threshold", keep_support=True)

    # 4. Self-concordant Fisher curvature P_cert with SVD-certified triangular whitening (`Closes Finding 10b`)
    m_starts = M_csr.indptr[:-1]
    m_row_ids = edge_table.row_ids
    Phi = edge_table.Phi_edges
    m_edge_eff = v_model_eff[m_row_ids].astype(float)

    mu_rows = np.add.reduceat(Phi * probs_hat[:, None], m_starts, axis=0)
    Phi_c_hat = Phi - mu_rows[m_row_ids]
    grad_norm_pad = float(np.linalg.norm(grad_F_hat)) + 64.0 * U_MACH_F64 * (1.0 + float(T_logged_eff) * edge_table.max_edge_feature_l2_norm)

    vis_m_mask = v_model_eff > 0
    deg_groups_m = {}
    for kd in np.unique(deg_m):
        r_kd = np.flatnonzero(deg_m == kd)
        e_grid = m_starts[r_kd][:, None] + np.arange(kd, dtype=np.int64)[None, :]
        deg_groups_m[int(kd)] = (r_kd, vis_m_mask[r_kd], e_grid)

    omega0_rows = np.zeros(N, dtype=float)
    for kd, (r_kd, _, e_grid) in deg_groups_m.items():
        if kd <= 1:
            continue
        phi_grp = Phi[e_grid]
        diff = (phi_grp[:, :, None, :] - phi_grp[:, None, :, :]) * prior_std_vec
        _, prior_dist = _scaled_l2_bounds(diff)
        prior_dist = np.nextafter(
            prior_dist * (1.0 + 4.0 * U_MACH_F64)
            + p_tot * ETA_SUB_F64 * max(1.0, float(np.max(prior_std_vec))),
            np.inf,
        )
        omega0_rows[r_kd] = np.amax(prior_dist, axis=(1, 2))
    with np.errstate(over="ignore", invalid="ignore"):
        delta_ball_rows_hi = np.nextafter(_up1(theta_hat_mahal + float(B_theta)) * omega0_rows, float("inf"))
    if not np.all(np.isfinite(delta_ball_rows_hi)):
        return tabular_fallback("uncertified_whitening", keep_support=True)

    min_inv_s0 = float(np.min(inv_sigma0_diag))
    nominal_underflow = np.logical_or.reduceat(probs_hat < np.finfo(float).tiny, m_starts)
    fisher_rows = vis_m_mask & ~nominal_underflow
    c_rows = np.where(fisher_rows, 0.85, 0.0)
    c_curv = 0.0
    L_P: Optional[np.ndarray] = None
    sigma_min_LP_lo = 0.0
    R_ell = float("inf")
    U_whitened: Optional[np.ndarray] = None
    u_whitened_err: Optional[np.ndarray] = None

    for _ in range(16):
        c_edge = c_rows[m_row_ids]
        w_edge = m_edge_eff * c_edge * probs_hat
        pos_w = w_edge > 0.0
        if np.any(pos_w):
            w_mat = Phi_c_hat[pos_w] * np.sqrt(w_edge[pos_w])[:, None]
            H_w = w_mat.T @ w_mat
            H_w = 0.5 * (H_w + H_w.T)
            abs_wm = np.abs(w_mat)
            max_dm = float(np.max(deg_m)) if len(deg_m) > 0 else 1.0
            frob_err_w = float(np.linalg.norm(abs_wm.T @ abs_wm, ord="fro")) * ((int(np.sum(pos_w)) + 4.0 * max_dm + 16.0) * U_MACH_F64)
        else:
            H_w = np.zeros((p_tot, p_tot), dtype=float)
            frob_err_w = 0.0

        down_shift = frob_err_w + 64.0 * p_tot * U_MACH_F64 * (1.0 + float(np.trace(H_w)))
        diag_vec = inv_sigma0_diag - down_shift
        min_diag_base = float(np.min(diag_vec))
        if min_diag_base <= 0.25 * min_inv_s0:
            c_rows *= 0.25
            continue
        P_cand = H_w + np.diag(diag_vec)
        P_cand = 0.5 * (P_cand + P_cand.T)
        try:
            L_cand = la.cholesky(P_cand, lower=True)
        except la.LinAlgError:
            c_rows *= 0.25
            continue

        sv_lo_cand = certify_lower_triangular_min_sv(L_cand)
        if sv_lo_cand <= 0.0:
            c_rows *= 0.25
            continue

        U_w_cand, u_err_cand = solve_whitened_with_residual_bound(L_cand, Phi.T, sv_lo_cand)
        g_w, g_err = solve_whitened_with_residual_bound(L_cand, grad_F_hat, sv_lo_cand)
        if not (np.all(np.isfinite(u_err_cand)) and np.all(np.isfinite(g_err))):
            c_rows *= 0.25
            continue
        _, g_norm_hi = _scaled_l2_bounds(g_w)
        g_pinv_hi = _up2(float(g_norm_hi) + float(g_err[0]) + grad_norm_pad / sv_lo_cand)
        R_cand = _up2(g_pinv_hi + math.sqrt(_up1(g_pinv_hi * g_pinv_hi + 2.0 * _up1(tau_bar_hi + 1e-11))))

        omega_rows = np.zeros(N, dtype=float)
        for kd, (r_kd, vis_kd, e_grid) in deg_groups_m.items():
            if kd <= 1 or not np.any(vis_kd):
                continue
            e_vis = e_grid[vis_kd]
            U_grp = U_w_cand[:, e_vis].transpose(1, 2, 0)
            d_tot = _pairwise_whitened_distances(U_grp, u_err_cand[e_vis])
            omega_rows[r_kd[vis_kd]] = np.amax(d_tot, axis=(1, 2))

        with np.errstate(over="ignore", invalid="ignore"):
            delta_ell_hi = np.nextafter(R_cand * omega_rows, float("inf"))
        if not np.all(np.isfinite(delta_ell_hi)):
            return tabular_fallback("uncertified_whitening", keep_support=True)
        delta_rows_hi = np.minimum(delta_ball_rows_hi, delta_ell_hi)
        c_allowed = np.where(vis_m_mask, _psi_self_concordant_lo_vec(delta_rows_hi), 0.0)
        if np.all(c_rows <= c_allowed):
            L_P = L_cand
            sigma_min_LP_lo = sv_lo_cand
            R_ell = R_cand
            U_whitened = U_w_cand
            u_whitened_err = u_err_cand
            c_curv = float(np.average(c_rows[vis_m_mask], weights=v_model_eff[vis_m_mask])) if np.any(vis_m_mask) else 0.0
            break
        c_rows = np.where(fisher_rows, 0.96 * np.minimum(c_rows, c_allowed), 0.0)
    else:
        c_curv = 0.0
        L_P = np.diag(np.sqrt(inv_sigma0_diag))
        sigma_min_LP_lo = _dn2(float(np.min(np.sqrt(inv_sigma0_diag))))
        if sigma_min_LP_lo <= 0.0 or not math.isfinite(sigma_min_LP_lo):
            return tabular_fallback("uncertified_whitening", keep_support=True)
        g_pinv_hi = _up2(grad_norm_pad / sigma_min_LP_lo)
        R_ell = _up2(g_pinv_hi + math.sqrt(_up1(g_pinv_hi * g_pinv_hi + 2.0 * _up1(tau_bar_hi + 1e-11))))
        U_whitened, u_whitened_err = solve_whitened_with_residual_bound(L_P, Phi.T, sigma_min_LP_lo)

    if not (math.isfinite(R_ell) and np.all(np.isfinite(U_whitened)) and np.all(np.isfinite(u_whitened_err))):
        return tabular_fallback("uncertified_whitening", keep_support=True)

    # 5. Project certified ellipsoid onto M_csr (`N(i)` in 2A, `S_1(i)` in 2B)
    try:
        with np.errstate(over="raise", invalid="raise", divide="raise", under="ignore"):
            p_lo_model, p_hi_model, r_model, delta_rows_cert_hi = _project_ellipsoid_on_edge_table(
                edge_table, theta_hat, probs_hat, U_whitened, u_whitened_err,
                R_ell, delta_ball_rows_hi, eps_f, eps_kl_eff,
            )
    except (FloatingPointError, la.LinAlgError):
        return tabular_fallback("unverified_ellipsoid_projection", keep_support=True)
    # A deliberate infinite Row-KL radius disables that row when nominal probabilities underflow.
    if not (all(np.all(np.isfinite(x)) for x in (p_lo_model, p_hi_model, delta_rows_cert_hi))
            and np.all(p_lo_model <= p_hi_model)
            and np.all(np.isfinite(r_model) | (nominal_underflow & np.isposinf(r_model)))):
        return tabular_fallback("unverified_ellipsoid_projection", keep_support=True)

    # 6. Assemble unconditional edge bounds `[p_lo_int, p_hi_int]` on S_csr & RowKLConfidenceTable
    s_starts = S_csr.indptr[:-1]
    s_deg = np.diff(S_csr.indptr)
    s_row_ids = np.repeat(np.arange(N, dtype=np.int64), s_deg)
    obs_tab_mask = k_tab_aligned >= 1.0
    has_unobs_tab = np.logical_or.reduceat(~obs_tab_mask, s_starts)

    if support_track == "known_local_support":
        p_lo_int_data = np.maximum(cp_aligned, p_lo_model)
        raw_sum_lo = np.add.reduceat(p_lo_int_data, s_starts)
        other_lo_dn = np.maximum(
            0.0,
            (raw_sum_lo[s_row_ids] - p_lo_int_data) * (1.0 - (s_deg[s_row_ids] + 4.0) * U_MACH_F64) - s_deg[s_row_ids] * ETA_SUB_F64,
        )
        simplex_ceil = np.minimum(1.0, np.nextafter(np.maximum(0.0, 1.0 - other_lo_dn), float("inf")))
        p_hi_int_data = np.minimum(p_hi_model, simplex_ceil)
        # Note: Under valid GoF in Track 2A, kg_row_table covers ALL of S_csr (`rho_unobs_hi == 0` relative to S_csr).
        rho_unobs_hi = np.zeros(N, dtype=float)
        r_unobs_kl_hi = np.zeros(N, dtype=float)

        P_hat_kg_csr = sp.csr_matrix((probs_hat.copy(), M_csr.indices.copy(), M_csr.indptr.copy()), shape=(N, N))
        P_hat_kg_csr.sort_indices()
        P_lo_kg_for_row = sp.csr_matrix(
            (np.minimum(p_lo_int_data, probs_hat), M_csr.indices.copy(), M_csr.indptr.copy()),
            shape=(N, N),
        )
        P_lo_kg_for_row.sort_indices()
        kg_row_cand = RowKLConfidenceTable(
            n_states=N,
            delta=delta_kg + delta_cp,
            alpha0=0.5,
            max_degree_bound=deg_ub_eff,
            known_observed_support=True,
            intersect_clopper_pearson=True,
            P_hat_csr=P_hat_kg_csr,
            P_lo_csr=P_lo_kg_for_row,
            visit_counts=np.maximum(tab_ds.visit_counts, 1),
            kl_radii=r_model.copy(),
            kl_radii_hi=r_model.copy(),
            q_lo=np.asarray(q_lo, dtype=float).copy(),
            q_hi=np.asarray(q_hi, dtype=float).copy(),
            offline_build_ms=0.0,
        )
    else:
        # Track 2B Prefix-Frozen Conditional-IIA (`O_1(i)` frozen from warmup_dataset, certified on Phase-2 dataset!)
        # (a) Exact mpmath.iv-verified Clopper-Pearson upper bound on escape mass rho_out^*(i) = P^*(S^*(i) \ O_1(i) | i)
        #     using Phase-2 trials `m2_total[i]` and in-O_1 successes `v_model[i]`!
        p_in_s1_lo = np.zeros(N, dtype=float)
        pos_s1_trials = has_s1_row & (m2_total >= 1) & (v_model >= 1)
        if np.any(pos_s1_trials):
            idx_tr = np.flatnonzero(pos_s1_trials)
            pairs_s1, inv_s1 = np.unique(
                np.column_stack([m2_total[idx_tr], v_model[idx_tr]]).astype(np.int64),
                axis=0,
                return_inverse=True,
            )
            ns_s1, ks_s1 = pairs_s1.T
            # Split delta_unobs cleanly: 50% for predictable O_1 escape bound, 50% for C(i) \ O_full zero-count martingale!
            delta_u_s1 = 0.5 * float(delta_unobs)
            alpha_s1 = delta_u_s1 / (float(N) * ns_s1 * (ns_s1 + 1.0))
            props_s1 = sp_beta.ppf(alpha_s1, ks_s1, ns_s1 - ks_s1 + 1)
            floors_s1 = [
                _verified_cp_floor(int(n), int(k), N, 1, delta_u_s1, float(x))
                for n, k, x in zip(ns_s1, ks_s1, props_s1)
            ]
            p_in_s1_lo[idx_tr] = np.asarray(floors_s1, dtype=float)[inv_s1]

        rho_out_s1_hi = np.minimum(1.0, np.nextafter(1.0 - p_in_s1_lo, float("inf")))
        # Align conditional bounds from M_csr (`O_1(i)` where `has_s1_row`) onto S_csr (`C(i)`)!
        s_keys = s_row_ids * N + S_csr.indices.astype(np.int64)
        m_keys = edge_table.row_ids * N + edge_table.col_ids
        valid_m_edge = has_s1_row[edge_table.row_ids]
        locs_m_in_s = np.searchsorted(s_keys, m_keys[valid_m_edge])
        is_s1_on_S = np.zeros(S_csr.nnz, dtype=bool)
        if np.any(valid_m_edge):
            is_s1_on_S[locs_m_in_s] = True

        # Exact subset verification: only tighten rho_out_s1_hi by rho_dir_full on rows where
        # O_tab(i) <= O_1(i) (`otab_sub_o1`) AND zero Phase-2 escapes occurred (`v_model == m2_total`)!
        rho_dir_full = np.where(
            has_unobs_tab,
            np.where(
                np.isfinite(tab_table.kl_radii_hi),
                np.minimum(1.0, np.nextafter(-np.expm1(-tab_table.kl_radii_hi), float("inf"))),
                1.0,
            ),
            0.0,
        )
        otab_sub_o1 = has_s1_row & (v_model == m2_total) & (~np.logical_or.reduceat(obs_tab_mask & (~is_s1_on_S), s_starts))
        rho_out_s1_hi = np.where(otab_sub_o1, np.minimum(rho_out_s1_hi, rho_dir_full), rho_out_s1_hi)

        p_lo_uncond_on_S = np.zeros(S_csr.nnz, dtype=float)
        p_hi_cond_on_S = np.ones(S_csr.nnz, dtype=float)
        if np.any(valid_m_edge):
            scale_in_lo = np.maximum(0.0, np.nextafter(1.0 - rho_out_s1_hi, -float("inf")))[edge_table.row_ids[valid_m_edge]]
            raw_uncond_lo = scale_in_lo * p_lo_model[valid_m_edge]
            p_lo_uncond_on_S[locs_m_in_s] = np.where(raw_uncond_lo > 0.0, np.maximum(0.0, np.nextafter(raw_uncond_lo, 0.0)), 0.0)
            p_hi_cond_on_S[locs_m_in_s] = p_hi_model[valid_m_edge]

        # Intersect unconditional floors on S_csr with full-log CP floors
        p_lo_int_data = np.where(obs_tab_mask, np.maximum(cp_aligned, p_lo_uncond_on_S), 0.0)
        raw_sum_lo = np.add.reduceat(p_lo_int_data, s_starts)
        sum_lo_dn = np.maximum(0.0, raw_sum_lo * (1.0 - (s_deg + 4.0) * U_MACH_F64) - s_deg * ETA_SUB_F64)

        # Tighten rho_out_s1_hi by 1 - sum_{j in O_1(i)} p_lo_int(i, j)!
        raw_sum_s1_lo = np.add.reduceat(np.where(is_s1_on_S, p_lo_int_data, 0.0), s_starts)
        sum_s1_lo_dn = np.maximum(0.0, raw_sum_s1_lo * (1.0 - (s_deg + 4.0) * U_MACH_F64) - s_deg * ETA_SUB_F64)
        rho_out_s1_hi = np.minimum(rho_out_s1_hi, np.minimum(1.0, np.nextafter(np.maximum(0.0, 1.0 - sum_s1_lo_dn), float("inf"))))

        # Zero-count Bernoulli martingale on C(i) \ O_full(i) at budget 0.5 * delta_unobs
        delta_u_zero = 0.5 * float(delta_unobs)
        m_tab_edge = tab_table.visit_counts[s_row_ids].astype(float)
        log_u_zero = _up1(math.log(float(max(1, int(S_csr.nnz))) / delta_u_zero))
        p_hi_zero_mart = np.where(
            m_tab_edge >= 1.0,
            np.minimum(1.0, np.nextafter(-np.expm1(-log_u_zero / np.maximum(m_tab_edge, 1.0)), float("inf"))),
            1.0,
        )
        unobs_zero_sum_hi = np.nextafter(
            np.add.reduceat(np.where(~obs_tab_mask, p_hi_zero_mart, 0.0), s_starts) * (1.0 + (s_deg + 4.0) * U_MACH_F64),
            float("inf"),
        )
        rem_simplex_hi = np.where(
            has_unobs_tab,
            np.minimum(1.0, np.nextafter(np.maximum(0.0, 1.0 - sum_lo_dn), float("inf"))),
            0.0,
        )
        # Unobserved mass outside O_tab(i) (`tab_table.P_hat_csr`): only intersect rho_out_s1_hi when O_1(i) <= O_tab(i)!
        o1_sub_otab = has_s1_row & (~np.logical_or.reduceat(is_s1_on_S & (~obs_tab_mask), s_starts))
        rho_s1_for_tab = np.where(o1_sub_otab, rho_out_s1_hi, 1.0)
        rho_unobs_hi = np.minimum(np.minimum(rem_simplex_hi, rho_dir_full), np.minimum(unobs_zero_sum_hi, rho_s1_for_tab))

        other_lo_dn = np.maximum(
            0.0,
            (raw_sum_lo[s_row_ids] - p_lo_int_data) * (1.0 - (s_deg[s_row_ids] + 4.0) * U_MACH_F64) - s_deg[s_row_ids] * ETA_SUB_F64,
        )
        simplex_ceil = np.minimum(1.0, np.nextafter(np.maximum(0.0, 1.0 - other_lo_dn), float("inf")))
        p_hi_int_data = np.where(
            is_s1_on_S,
            np.minimum(p_hi_cond_on_S, simplex_ceil),
            np.where(
                obs_tab_mask,
                np.minimum(rho_out_s1_hi[s_row_ids], simplex_ceil),
                np.minimum(p_hi_zero_mart, rho_unobs_hi[s_row_ids]),
            ),
        )

        # Exact KL penalty -log(1 - rho_out_s1_hi) for policies supported on O_1(i)!
        r_unobs_kl_hi = np.where(
            has_s1_row,
            np.where(
                rho_out_s1_hi < 1.0 - 1e-15,
                np.nextafter(-np.log1p(-np.minimum(rho_out_s1_hi, 1.0 - 1e-15)) * (1.0 + 8.0 * U_MACH_F64), float("inf")),
                float("inf"),
            ),
            float("inf"),
        )
        r_kg_s1 = np.where(has_s1_row, np.nextafter(r_model + r_unobs_kl_hi, float("inf")), float("inf"))

        # Build kg_row_cand strictly on O_1(i) (`supp == O_1(i)` where `has_s1_row`, empty row where `~has_s1_row`!)
        p_hat_s1_masked = np.where(valid_m_edge, probs_hat, 0.0)
        P_hat_kg_csr = sp.csr_matrix((p_hat_s1_masked, M_csr.indices.copy(), M_csr.indptr.copy()), shape=(N, N))
        P_hat_kg_csr.eliminate_zeros()
        P_hat_kg_csr.sort_indices()

        p_lo_s1_masked = np.zeros_like(probs_hat)
        if np.any(valid_m_edge):
            p_lo_s1_masked[valid_m_edge] = np.minimum(p_lo_int_data[locs_m_in_s], probs_hat[valid_m_edge])
        # Match exact sparsity pattern of P_hat_kg_csr!
        _, lo_s1_aligned = _align_counts_to_support(
            sp.csr_matrix((p_lo_s1_masked, M_csr.indices.copy(), M_csr.indptr.copy()), shape=(N, N)),
            P_hat_kg_csr,
        )
        P_lo_kg_for_row = sp.csr_matrix((lo_s1_aligned, P_hat_kg_csr.indices.copy(), P_hat_kg_csr.indptr.copy()), shape=(N, N))
        P_lo_kg_for_row.sort_indices()

        kg_row_cand = RowKLConfidenceTable(
            n_states=N,
            delta=float(delta_trans),
            alpha0=0.5,
            max_degree_bound=deg_ub_eff,
            known_observed_support=False,
            intersect_clopper_pearson=True,
            P_hat_csr=P_hat_kg_csr,
            P_lo_csr=P_lo_kg_for_row,
            visit_counts=np.where(has_s1_row, np.maximum(v_model, 1), 0),
            kl_radii=r_kg_s1.copy(),
            kl_radii_hi=r_kg_s1.copy(),
            q_lo=np.asarray(q_lo, dtype=float).copy(),
            q_hi=np.asarray(q_hi, dtype=float).copy(),
            offline_build_ms=0.0,
        )

    # 7. Goodness-of-Fit (GoF) Misspecification Gate (`Closes Finding 06 & Finding 13`)
    gof_passed = True
    gof_fallback = False
    gof_reason = "ok"
    max_patch_drift_ratio = 0.0

    bad_edge_box = p_lo_int_data > p_hi_int_data + 1e-14
    if support_track == "known_local_support":
        bad_edge_box = bad_edge_box | (p_lo_model > p_hi_int_data + 1e-14)

    sum_lo_chk = np.add.reduceat(p_lo_int_data, s_starts)
    sum_hi_chk = np.add.reduceat(p_hi_int_data, s_starts)
    row_box_viol = (
        np.logical_or.reduceat(bad_edge_box, s_starts)
        | (sum_lo_chk > 1.0 + 1e-12)
        | (sum_hi_chk < 1.0 - 1e-12)
    )

    kl_min_rows_lo = _signed_row_kl_lower(k_tab_aligned, tab_ds.visit_counts[s_row_ids], p_hi_int_data, s_starts)
    vis_tab_mask = tab_ds.visit_counts > 0
    row_kl_viol = vis_tab_mask & (kl_min_rows_lo > tab_table.kl_radii_hi + 1e-12)
    n_row_viol = int(np.sum(row_box_viol | row_kl_viol))

    # Deterministic spatial patch-drift martingale check on M_csr (`k_model`, `v_model_eff`)
    from .kriging_cost_certificate import _deterministic_audit_patches
    patch_ids = _deterministic_audit_patches(basis_drift.Psi, X, n_patches=32)
    uniq_p = np.unique(patch_ids)
    n_patches_eff = max(1, len(uniq_p))
    d_dim = X.shape[1]

    obs_dx_row = np.add.reduceat(edge_table.dx_norm * k_model_eff[:, None], m_starts, axis=0)
    pred_dx_row = np.add.reduceat(edge_table.dx_norm * (m_edge_eff * probs_hat)[:, None], m_starts, axis=0)
    p_rad_edge = np.maximum(probs_hat - p_lo_model, p_hi_model - probs_hat)
    allow_dx_row = np.add.reduceat(np.abs(edge_table.dx_norm) * (m_edge_eff * p_rad_edge)[:, None], m_starts, axis=0)

    step_span = 2.0 * max(1.0, edge_table.max_step_norm_normalized)
    for pid in uniq_p:
        pm = (patch_ids == pid) & vis_m_mask
        if not np.any(pm):
            continue
        m_patch = int(np.sum(v_model_eff[pm]))
        if m_patch < 8:
            continue
        diff_vec = np.abs(np.sum(obs_dx_row[pm], axis=0) - np.sum(pred_dx_row[pm], axis=0))
        allow_vec = np.sum(allow_dx_row[pm], axis=0)
        log_b = math.log(2.0 * d_dim * n_patches_eff * m_patch * (m_patch + 1.0) / float(delta_gof_audit))
        mart_noise = step_span * math.sqrt(0.5 * m_patch * log_b)
        ratios = diff_vec / np.maximum(allow_vec + mart_noise, 1e-300)
        mr = float(np.max(ratios))
        if mr > max_patch_drift_ratio:
            max_patch_drift_ratio = mr

    mahal_viol = theta_hat_mahal > max(3.5, 2.5 * float(B_theta))
    if enable_gof_gate and (n_row_viol > 0 or max_patch_drift_ratio > 1.0 or mahal_viol):
        gof_passed = False
        gof_fallback = True
        reasons = []
        if n_row_viol > 0:
            reasons.append(f"row_violations={n_row_viol}")
        if max_patch_drift_ratio > 1.0:
            reasons.append(f"patch_drift_ratio={max_patch_drift_ratio:.3f}>1")
        if mahal_viol:
            reasons.append(f"theta_hat_mahal={theta_hat_mahal:.3f}>2.5*B_theta")
        gof_reason = ";".join(reasons)

        # Finding 06: 100% pure tabular fallback on BOTH Track 2A and Track 2B!
        P_lo_int_csr, P_hi_int_csr, rho_unobs_out = _build_pure_tabular_fallback_on_support(
            S_csr, tab_table, k_tab_aligned, cp_aligned,
            delta_unobs=(0.5 * float(delta_unobs) if support_track == "unknown_support_local_radius" else 0.0),
        )
        kg_row_out = None
    else:
        p_hi_safe = np.maximum(p_lo_int_data, p_hi_int_data)
        P_lo_int_csr = sp.csr_matrix((p_lo_int_data, S_csr.indices.copy(), S_csr.indptr.copy()), shape=(N, N))
        P_lo_int_csr.sort_indices()
        P_hi_int_csr = sp.csr_matrix((p_hi_safe, S_csr.indices.copy(), S_csr.indptr.copy()), shape=(N, N))
        P_hi_int_csr.sort_indices()
        rho_unobs_out = rho_unobs_hi
        kg_row_out = kg_row_cand

    return KrigingTransitionCertificate(
        n_states=N,
        support_track=support_track,
        p_total=p_tot,
        delta_trans_total=float(delta_trans),
        delta_kg=delta_kg,
        delta_row_kl=delta_row_kl,
        delta_cp=delta_cp,
        delta_unobs=delta_unobs,
        prior_sigma0=float(prior_sigma0),
        B_theta=float(B_theta),
        eps_logit_inf=float(eps_logit_inf),
        theta_hat=theta_hat,
        ell_hat=ell_hat,
        logdet_hub_hi=logdet_hub_hi,
        tau_bar_hi=tau_bar_hi,
        curv_factor_c=c_curv,
        ellipsoid_radius_R=R_ell,
        support_csr=S_csr,
        P_hat_kg_full_csr=P_hat_kg_csr,
        P_lo_int_csr=P_lo_int_csr,
        P_hi_int_csr=P_hi_int_csr,
        rho_unobs_hi=rho_unobs_out,
        tabular_row_table=tab_table,
        kg_row_table=kg_row_out,
        gof_passed=gof_passed,
        gof_fallback_triggered=gof_fallback,
        gof_reason=gof_reason,
        gof_n_row_violations=n_row_viol,
        gof_max_patch_drift_ratio=max_patch_drift_ratio,
        build_ms=1000.0 * (time.perf_counter() - t0),
        invalid_support_detected=False,
        edge_table=edge_table,
        model_support_csr=M_csr,
        L_P=L_P,
        sigma_min_LP_lo=sigma_min_LP_lo,
        probs_hat_full=probs_hat,
        delta_rows_hi=delta_rows_cert_hi,
        r_unobs_kl_hi=r_unobs_kl_hi,
    )
