"""Non-Asymptotic, Time-Uniform Self-Normalized RKHS / Kriging Ridge Martingale Cost Certificate
(`learned_portal_phase3.kriging_green_certificates.kriging_cost_certificate`).

Mathematical Soundness Summary
------------------------------
Let `q^*(i) in [q_min, q_max]` be the unknown state cost field, centered around
`q_mid = 0.5 * (q_min + q_max)` as `y^*(i) = q^*(i) - q_mid in [-sigma_q, +sigma_q]`
with exact Hoeffding sub-Gaussian parameter `sigma_q = 0.5 * (q_max - q_min)`.

The Finite-Feature Existence Condition requires a single `w^* in R^p` with
`||w^*||_2 <= B_q` and `|q^*(i) - q_mid - Psi[i] @ w^*| <= B_q * tau_i + eps_trunc_q`
for every state (with a statewise truncation budget when supplied). A full RKHS
norm at most `B_q` suffices via the Nyström Cauchy–Schwarz tail. In the ideal
real E2 generator that norm is at most 0.491122. Rounding the generator output
to binary64 can amplify exact-Gram norms near singularity. On the stored E2 dev
basis the audited witnesses have norm below 0.438 and use under 8.6% of the tail.

Write `y^*(i) = psi(i)^T w^* + r_trunc(i)` with `|r_trunc(i)| <= eps_i`,
with `eps_i = B_q * tau_nys(i) + eps_trunc_vec[i]` (`tau_nys(i)` IEEE-754 certified by
`build_spatial_kriging_basis`, or `eps_trunc_vec` explicitly specified).

Using ONLY sufficient statistics `(visit_counts n_i, cost_sums S_i)`:
  1. `V_T = lam_reg * I_p + Psi^T diag(n) Psi`, `b_T = Psi^T (S - n * q_mid)` (propagating BOTH
     Higham sequential sum error on `S_j` AND `Psi^T y_sum` dot-product error `b_T_err`!).
  2. Exact forward error identity (absorbing any floating-point Cholesky residual `V_T z_i - psi(i)`):
         `z_i^T (Psi^T y_sum_exact) - y^*(i) = z_i^T E_T + ((V_T - lam_reg I_p) z_i - psi(i))^T w^*`
         `                                     + sum_j n_j (z_i^T psi(j)) r_trunc(j) - r_trunc(i)`.
  3. Goodness-of-Fit (GoF) misspecification detector. Its tests can falsify the model on logged data and cannot certify unvisited states.
     - When `intersect_tabular_kt=True`: falls back to `[q_lo_kt, q_hi_kt]` on any GoF rejection.
     - When `intersect_tabular_kt=False`: falls back to `[q_min, q_max]` on any GoF rejection
       (NEVER returning the rejected structural interval `[q_lo_kg, q_hi_kg]`!).
"""
from __future__ import annotations

import os
for _k in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "VECLIB_MAXIMUM_THREADS", "NUMEXPR_NUM_THREADS"):
    os.environ[_k] = "1"

from dataclasses import dataclass
import math
import time
import warnings
from typing import Optional

import numpy as np
from scipy.optimize import minimize
import scipy.linalg as la

from learned_portal_phase3.row_confidence_study.row_kl_certificates import (
    compute_continuous_kt_cost_bounds,
)
from learned_portal_phase3.spql_core import (
    ETA_SUB_F64,
    EmpiricalTrajectoryDataset,
    U_MACH_F64,
    _up1,
    _up2,
)


@dataclass
class KrigingCostCertificate:
    """Certified pointwise lower/upper cost bounds `[q_lo, q_hi]` with GoF diagnostic metadata."""
    n_states: int
    n_basis: int
    delta_cost_total: float
    delta_cost_kg: float
    delta_cost_kt: float
    lam_reg: float
    B_q: float
    eps_trunc_q: float
    sigma_q: float
    logdet_ratio_hi: float
    beta_noise_hi: float
    q_hat_kg: np.ndarray            # (N,) float64 Kriging ridge point estimate
    radius_kg: np.ndarray           # (N,) float64 outward-rounded Kriging half-width before clipping
    q_lo_kg: np.ndarray             # (N,) float64 Kriging lower bound clipped to [q_min, q_max]
    q_hi_kg: np.ndarray             # (N,) float64 Kriging upper bound clipped to [q_min, q_max]
    q_lo_kt: Optional[np.ndarray]   # (N,) float64 Tabular continuous-KT lower bound (if intersected)
    q_hi_kt: Optional[np.ndarray]   # (N,) float64 Tabular continuous-KT upper bound (if intersected)
    q_lo: np.ndarray                # (N,) float64 Final certified lower bound (intersection or fallback)
    q_hi: np.ndarray                # (N,) float64 Final certified upper bound (intersection or fallback)
    gof_passed: bool
    gof_fallback_triggered: bool
    gof_reason: str
    gof_n_empty_state_intersections: int
    gof_max_patch_z_ratio: float
    build_ms: float
    # Cached sufficient objects for O(p^2) global coupled occupancy functional U_global(Pi):
    Psi_basis: Optional[np.ndarray] = None
    q_mid: float = 0.0
    q_min: float = 0.0
    q_max: float = 0.0
    b_T: Optional[np.ndarray] = None
    b_T_err: Optional[np.ndarray] = None
    G_hat: Optional[np.ndarray] = None
    abs_G: Optional[np.ndarray] = None
    V_hat: Optional[np.ndarray] = None
    eps_vec: Optional[np.ndarray] = None
    err_sum_vec: Optional[np.ndarray] = None
    visit_counts: Optional[np.ndarray] = None


def _scaled_row_l2_hi(values):
    scaled = np.abs(values)
    scale = np.max(scaled, axis=-1)
    np.divide(scaled, np.where(scale > 0.0, scale, 1.0)[..., None], out=scaled)
    np.square(scaled, out=scaled)
    unit_norm = np.sqrt(np.sum(scaled, axis=-1))
    pad = (2.0 * values.shape[-1] + 8.0) * U_MACH_F64
    hi = np.nextafter(scale * (unit_norm * (1.0 + pad)), np.inf)
    return np.where(scale == 0.0, 0.0, hi)


def _scaled_col_l2_hi(values):
    return _scaled_row_l2_hi(values.T)


def _scaled_frob_hi(values):
    return float(_scaled_row_l2_hi(np.ravel(values)))


def _weighted_l2_hi(values, weights):
    """Bound ||diag(sqrt(weights)) values|| along the last axis."""
    if not len(weights):
        return np.zeros(values.shape[:-1], dtype=float)
    weighted_hi = np.nextafter(
        np.abs(values) * np.nextafter(np.sqrt(weights), np.inf), np.inf
    )
    return _scaled_row_l2_hi(weighted_hi)


def _leverage_hi(z_norm_hi, data_norm_hi, lam_reg):
    ridge_norm_hi = np.nextafter(_up1(math.sqrt(lam_reg)) * z_norm_hi, np.inf)
    return _scaled_row_l2_hi(np.stack([ridge_norm_hi, data_norm_hi], axis=-1))


def _nonnegative_dot_hi(raw, n_terms):
    return np.nextafter(raw * (1.0 + (2.0 * n_terms + 4.0) * U_MACH_F64)
                        + (n_terms + 1.0) * ETA_SUB_F64, np.inf)


def _gram_action_error_hi(abs_G, Z, n_vis):
    """Enclose the Gram assembly and action errors, including lost subnormals."""
    p = abs_G.shape[0]
    abs_Z = np.abs(Z)
    mag = _nonnegative_dot_hi(abs_G @ abs_Z, p)
    z_l1 = _nonnegative_dot_hi(np.sum(abs_Z, axis=0), p)
    return np.nextafter(
        (2.0 * n_vis + 2.0 * p + 16.0) * U_MACH_F64 * mag
        + (2.0 * n_vis + 4.0) * ETA_SUB_F64 * z_l1 + (p + 2.0) * ETA_SUB_F64,
        np.inf,
    )


def verify_finite_feature_cost_contract(q_true, q_mid, Psi, nystrom_tail_sd, B_q, eps_trunc_q=0.0):
    """Post-seal only. Check an explicit witness against the stored finite basis."""
    q = np.asarray(q_true, dtype=float)
    basis = np.asarray(Psi, dtype=float)
    tail = np.asarray(nystrom_tail_sd, dtype=float)
    if (q.ndim != 1 or not len(q) or basis.ndim != 2 or basis.shape[0] != len(q)
            or basis.shape[1] == 0 or tail.shape != q.shape or np.any(tail < 0.0)
            or not np.all(np.isfinite(q)) or not np.all(np.isfinite(basis))
            or not np.all(np.isfinite(tail)) or not math.isfinite(q_mid)
            or not math.isfinite(B_q) or B_q < 0.0
            or not math.isfinite(eps_trunc_q) or eps_trunc_q < 0.0):
        raise ValueError("Invalid finite-feature cost contract inputs.")
    with np.errstate(over="ignore", under="ignore", invalid="ignore", divide="ignore"):
        centered = q - q_mid
        scale = float(np.max(np.abs(basis)))
        allowance_lo = np.nextafter(np.nextafter(B_q * tail, 0.0) + eps_trunc_q, 0.0)

        def assess(w):
            norm_hi = float(_scaled_row_l2_hi(w))
            if norm_hi > B_q and math.isfinite(norm_hi):
                w *= np.nextafter(B_q / norm_hi, 0.0) * (1.0 - 8.0 * U_MACH_F64)
                norm_hi = float(_scaled_row_l2_hi(w))
            pred = basis @ w
            p = len(w)
            abs_dot = _nonnegative_dot_hi(np.abs(basis) @ np.abs(w), p)
            dot_err = (p + 4.0) * U_MACH_F64 * abs_dot + (p + 1.0) * ETA_SUB_F64
            residual = centered - pred
            rounding = 2.0 * U_MACH_F64 * (np.abs(centered) + np.abs(residual))
            residual_hi = np.nextafter(np.abs(residual) + dot_err + rounding + 2.0 * ETA_SUB_F64, np.inf)
            residual_hi = np.where((q == q_mid) & np.all((basis == 0.0) | (w == 0.0), axis=1), 0.0, residual_hi)
            ratio = np.where(residual_hi == 0.0, 0.0,
                             np.where(allowance_lo > 0.0, np.nextafter(residual_hi / allowance_lo, np.inf), np.inf))
            ratio = np.where(np.isfinite(residual_hi), ratio, np.inf)
            return norm_hi, residual_hi, ratio

        w_norm_hi, residual_hi, ratio = assess(np.zeros(basis.shape[1]))
        if scale > 0.0 and B_q > 0.0:
            # The smallest tails include the tight Nyström landmark equations
            # on the dev maps. Certify on all states regardless of fit subset.
            tight_rows = np.argsort(allowance_lo, kind="stable")[:basis.shape[1]]
            rhs = centered / scale
            if np.all(np.isfinite(rhs)):
                for idx in (tight_rows, slice(None)):
                    try:
                        w = la.lstsq(basis[idx] / scale, rhs[idx], lapack_driver="gelsd")[0]
                    except la.LinAlgError:
                        continue
                    norm_try, residual_try, ratio_try = assess(w)
                    if norm_try <= B_q and np.max(ratio_try) <= np.max(ratio):
                        w_norm_hi, residual_hi, ratio = norm_try, residual_try, ratio_try
                    if np.all(residual_hi <= allowance_lo):
                        break

    return {
        "passed": bool(w_norm_hi <= B_q and np.all(np.isfinite(residual_hi)) and np.all(residual_hi <= allowance_lo)),
        "w_norm_hi": w_norm_hi,
        "B_q": float(B_q),
        "max_abs_residual_hi": float(np.max(residual_hi)),
        "max_tail_ratio": float(np.max(ratio)),
        "worst_state": int(np.argmax(ratio)),
    }


def _deterministic_audit_patches(Psi: np.ndarray, coords: Optional[np.ndarray], n_patches: int = 32) -> np.ndarray:
    """Assigns each state `0..N-1` deterministically (`F_0` / basis-measurable, ZERO cost access!)
    to one of `<= n_patches` contiguous spatial or spectral bins for multi-state cliff detection.
    """
    N = Psi.shape[0]
    m_eff = max(1, min(int(n_patches), max(1, N // 8)))
    if m_eff == 1:
        return np.zeros(N, dtype=np.int64)
    if coords is not None:
        X = np.asarray(coords, dtype=float)
        labels = np.zeros(N, dtype=np.int64)
        n_levels = max(1, int(math.floor(math.log2(m_eff))))
        for lv in range(n_levels):
            axis = lv % X.shape[1]
            nxt_labels = np.empty_like(labels)
            for c_id in range(1 << lv):
                mask = labels == c_id
                idx = np.flatnonzero(mask)
                if len(idx) <= 1:
                    nxt_labels[idx] = 2 * c_id
                    continue
                order = idx[np.argsort(X[idx, axis], kind="mergesort")]
                half = len(order) // 2
                nxt_labels[order[:half]] = 2 * c_id
                nxt_labels[order[half:]] = 2 * c_id + 1
            labels = nxt_labels
        return labels
    n_levels = max(1, int(math.floor(math.log2(m_eff))))
    labels = np.zeros(N, dtype=np.int64)
    for lv in range(n_levels):
        col_idx = min(lv + 1, Psi.shape[1] - 1)
        nxt_labels = np.empty_like(labels)
        for c_id in range(1 << lv):
            idx = np.flatnonzero(labels == c_id)
            if len(idx) <= 1:
                nxt_labels[idx] = 2 * c_id
                continue
            order = idx[np.argsort(Psi[idx, col_idx], kind="mergesort")]
            half = len(order) // 2
            nxt_labels[order[:half]] = 2 * c_id
            nxt_labels[order[half:]] = 2 * c_id + 1
        labels = nxt_labels
    return labels


def compute_kriging_cost_bounds(
    dataset: EmpiricalTrajectoryDataset,
    Psi: np.ndarray,
    B_q: float = 0.68,
    eps_trunc_q: float = 0.0,
    eps_trunc_vec: Optional[np.ndarray] = None,
    nystrom_tail_sd: Optional[np.ndarray] = None,
    lam_reg: float = 1.0,
    delta_cost: float = 0.025,
    intersect_tabular_kt: bool = True,
    enable_gof_gate: bool = True,
    coords_for_audit_patches: Optional[np.ndarray] = None,
    delta_gof_audit: float = 1e-3,
    chunk_size: int = 512,
    full_dataset_for_kt: Optional[EmpiricalTrajectoryDataset] = None,
) -> KrigingCostCertificate:
    """Computes the exact non-asymptotic self-normalized RKHS / ridge martingale cost confidence band
    using ONLY `(dataset.visit_counts, dataset.cost_sums)`, optionally intersected with tabular
    continuous-KT at shared failure budget `delta_cost` (`delta_kg + delta_kt == delta_cost`).
    """
    t0 = time.perf_counter()
    N = int(dataset.n_states)
    Psi_arr = np.asarray(Psi, dtype=float)
    if Psi_arr.ndim != 2 or Psi_arr.shape[0] != N or Psi_arr.shape[1] < 1 or np.any(~np.isfinite(Psi_arr)):
        raise ValueError(f"Psi must be finite 2D array of shape ({N}, p), got {Psi_arr.shape}")
    p = int(Psi_arr.shape[1])

    q_min = float(dataset.q_min)
    q_max = float(dataset.q_max)
    if not (math.isfinite(q_min) and math.isfinite(q_max) and q_min <= q_max):
        raise ValueError(f"Invalid cost range [{q_min}, {q_max}]")
    if not (0.0 < float(delta_cost) < 1.0):
        raise ValueError(f"delta_cost must lie in (0, 1), got {delta_cost}")
    if not (math.isfinite(lam_reg) and lam_reg > 0.0 and math.isfinite(B_q) and B_q >= 0.0 and math.isfinite(eps_trunc_q) and eps_trunc_q >= 0.0):
        raise ValueError("Expected lam_reg > 0, B_q >= 0, eps_trunc_q >= 0.")

    v_cnt = np.asarray(dataset.visit_counts, dtype=np.int64)
    c_sums = np.asarray(dataset.cost_sums, dtype=float)
    if v_cnt.shape != (N,) or c_sums.shape != (N,) or np.any(v_cnt < 0) or np.any(v_cnt >= 2**53) or np.any(~np.isfinite(c_sums)):
        raise ValueError("Invalid visit_counts or cost_sums in dataset.")

    kt_ds = full_dataset_for_kt if full_dataset_for_kt is not None else dataset
    if intersect_tabular_kt:
        delta_kt = 0.5 * float(delta_cost)
        delta_kg = 0.5 * float(delta_cost)
        with np.errstate(over="ignore", under="ignore", invalid="ignore", divide="ignore"):
            q_lo_kt, q_hi_kt = compute_continuous_kt_cost_bounds(kt_ds, delta_cost=delta_kt)
        if not (np.all(np.isfinite(q_lo_kt)) and np.all(np.isfinite(q_hi_kt))):
            q_lo_kt, q_hi_kt = np.full(N, q_min), np.full(N, q_max)
    else:
        delta_kt = 0.0
        delta_kg = float(delta_cost)
        q_lo_kt, q_hi_kt = None, None

    with np.errstate(over="ignore", under="ignore", invalid="ignore"):
        span = q_max - q_min
        sigma_q = _up1(0.5 * span)
        q_mid = 0.5 * q_min + 0.5 * q_max

    def fallback(reason):
        range_lo, range_hi = np.full(N, q_min), np.full(N, q_max)
        return KrigingCostCertificate(
            n_states=N, n_basis=p, delta_cost_total=float(delta_cost),
            delta_cost_kg=delta_kg, delta_cost_kt=delta_kt, lam_reg=float(lam_reg),
            B_q=float(B_q), eps_trunc_q=float(eps_trunc_q), sigma_q=sigma_q,
            logdet_ratio_hi=np.inf, beta_noise_hi=np.inf,
            q_hat_kg=np.full(N, q_mid), radius_kg=np.full(N, np.inf),
            q_lo_kg=range_lo, q_hi_kg=range_hi, q_lo_kt=q_lo_kt, q_hi_kt=q_hi_kt,
            q_lo=q_lo_kt.copy() if q_lo_kt is not None else range_lo.copy(),
            q_hi=q_hi_kt.copy() if q_hi_kt is not None else range_hi.copy(),
            gof_passed=False, gof_fallback_triggered=True, gof_reason=reason,
            gof_n_empty_state_intersections=0, gof_max_patch_z_ratio=0.0,
            build_ms=1000.0 * (time.perf_counter() - t0),
            q_mid=q_mid, q_min=q_min, q_max=q_max,
        )

    if span == 0.0:
        c_vec = np.full(N, q_min, dtype=float)
        return KrigingCostCertificate(
            n_states=N, n_basis=p, delta_cost_total=float(delta_cost),
            delta_cost_kg=delta_kg, delta_cost_kt=delta_kt, lam_reg=float(lam_reg),
            B_q=float(B_q), eps_trunc_q=float(eps_trunc_q), sigma_q=0.0,
            logdet_ratio_hi=0.0, beta_noise_hi=0.0,
            q_hat_kg=c_vec.copy(), radius_kg=np.zeros(N, dtype=float),
            q_lo_kg=c_vec.copy(), q_hi_kg=c_vec.copy(),
            q_lo_kt=q_lo_kt, q_hi_kt=q_hi_kt,
            q_lo=c_vec.copy(), q_hi=c_vec.copy(),
            gof_passed=True, gof_fallback_triggered=False, gof_reason="zero_span",
            gof_n_empty_state_intersections=0, gof_max_patch_z_ratio=0.0,
            build_ms=1000.0 * (time.perf_counter() - t0),
            q_mid=q_mid, q_min=q_min, q_max=q_max,
        )

    if eps_trunc_vec is not None:
        base_eps = np.asarray(eps_trunc_vec, dtype=float)
        if base_eps.shape != (N,) or np.any(~np.isfinite(base_eps)) or np.any(base_eps < 0.0):
            raise ValueError("eps_trunc_vec must be a non-negative finite array of shape (N,).")
        with np.errstate(over="ignore", under="ignore"):
            base_eps = np.nextafter(base_eps + float(eps_trunc_q), np.inf) if eps_trunc_q > 0.0 else base_eps.copy()
    else:
        base_eps = np.full(N, float(eps_trunc_q), dtype=float)

    if nystrom_tail_sd is not None:
        tau_arr = np.asarray(nystrom_tail_sd, dtype=float)
        if tau_arr.shape != (N,) or np.any(np.isnan(tau_arr)) or np.any(tau_arr < 0.0):
            raise ValueError("nystrom_tail_sd must be a non-negative array of shape (N,).")
        if np.any(np.isposinf(tau_arr)):
            return fallback("unverified_nystrom_basis")
        with np.errstate(over="ignore", under="ignore"):
            eps_vec = np.nextafter(np.nextafter(float(B_q) * tau_arr, np.inf) + base_eps, np.inf)
    else:
        eps_vec = base_eps

    if not (math.isfinite(span) and math.isfinite(sigma_q) and np.all(np.isfinite(eps_vec))):
        return fallback("unverified_cost_arithmetic")
    try:
        with np.errstate(over="raise", invalid="raise", divide="raise", under="ignore"):
            with warnings.catch_warnings():
                warnings.simplefilter("error", la.LinAlgWarning)
                return _compute_kriging_cost_band(
                    Psi_arr, v_cnt, c_sums, q_min, q_max, q_mid, sigma_q, span, eps_vec,
                    q_lo_kt, q_hi_kt, B_q, eps_trunc_q, lam_reg, delta_cost, delta_kg, delta_kt,
                    enable_gof_gate, coords_for_audit_patches, delta_gof_audit, chunk_size, t0,
                )
    except (FloatingPointError, OverflowError, la.LinAlgError, la.LinAlgWarning):
        return fallback("unverified_cost_arithmetic")


def _gof_ratio(residual: float, threshold: float) -> float:
    if not (math.isfinite(residual) and math.isfinite(threshold)):
        raise FloatingPointError("Nonfinite GoF residual or threshold")
    if threshold == 0.0:
        return math.inf if residual > 0.0 else 0.0
    scale = max(residual, threshold)
    denominator = threshold / scale
    return (residual / scale) / denominator if denominator > 0.0 else math.inf


def _compute_kriging_cost_band(
    Psi_arr, v_cnt, c_sums, q_min, q_max, q_mid, sigma_q, span, eps_vec,
    q_lo_kt, q_hi_kt, B_q, eps_trunc_q, lam_reg, delta_cost, delta_kg, delta_kt,
    enable_gof_gate, coords_for_audit_patches, delta_gof_audit, chunk_size, t0,
):
    N, p = Psi_arr.shape
    intersect_tabular_kt = q_lo_kt is not None
    n_float = v_cnt.astype(float)
    vis = v_cnt > 0
    vis_idx = np.flatnonzero(vis)

    # Higham sequential sum error bound on cost_sums[j] + centering S_j - n_j * q_mid
    abs_q_max = max(abs(q_min), abs(q_max))
    nu_vec = n_float * U_MACH_F64
    if np.any(nu_vec >= 0.25):
        raise ValueError("Visit count approaches float64 mantissa limit.")
    err_sum_vec = np.where(
        vis,
        np.nextafter(
            (n_float * (nu_vec * abs_q_max + ETA_SUB_F64) / np.maximum(1.0 - nu_vec, 0.5))
            + 2.0 * U_MACH_F64 * (np.abs(c_sums) + n_float * abs(q_mid)),
            float("inf"),
        ),
        0.0,
    )

    # Gram matrix G = Psi^T diag(n) Psi and b_T = Psi^T y_sum (including b_T dot-product error!)
    if len(vis_idx) > 0:
        Psi_vis = Psi_arr[vis_idx]
        n_vis = n_float[vis_idx]
        w_Psi_vis = Psi_vis * np.sqrt(n_vis)[:, None]
        G_hat = w_Psi_vis.T @ w_Psi_vis
        G_hat = 0.5 * G_hat + 0.5 * G_hat.T
        y_sum_vis = c_sums[vis_idx] - n_vis * q_mid
        b_T = Psi_vis.T @ y_sum_vis
        b_T_err = np.nextafter(
            ((len(vis_idx) + 4.0) * U_MACH_F64) * _nonnegative_dot_hi(np.abs(Psi_vis.T) @ np.abs(y_sum_vis), len(vis_idx)) + (len(vis_idx) + 1.0) * ETA_SUB_F64,
            float("inf"),
        )
    else:
        Psi_vis = np.zeros((0, p), dtype=float)
        n_vis = np.zeros(0, dtype=float)
        G_hat = np.zeros((p, p), dtype=float)
        b_T = np.zeros(p, dtype=float)
        b_T_err = np.zeros(p, dtype=float)

    if len(vis_idx) > 0:
        abs_w = np.abs(w_Psi_vis)
        abs_G = abs_w.T @ abs_w
        frob_err_G = _up2(
            _scaled_frob_hi(abs_G) * ((2.0 * len(vis_idx) + 8.0) * U_MACH_F64)
            + p * (2.0 * len(vis_idx) + 4.0) * ETA_SUB_F64
        )
    else:
        abs_G = np.zeros((p, p), dtype=float)
        frob_err_G = 0.0

    if not (np.all(np.isfinite(G_hat)) and np.all(np.isfinite(b_T)) and math.isfinite(frob_err_G)):
        raise FloatingPointError("Nonfinite cost sufficient statistics")
    eig_G = np.maximum(la.eigvalsh(G_hat), 0.0)
    eig_G_hi = np.nextafter(eig_G + frob_err_G + 64.0 * p * U_MACH_F64 * (1.0 + float(np.max(eig_G))), float("inf"))
    logdet_terms_hi = np.nextafter(np.log1p(np.nextafter(eig_G_hi / float(lam_reg), float("inf"))), float("inf"))
    logdet_ratio_hi = _up2(float(np.sum(logdet_terms_hi)) * (1.0 + (p + 4.0) * U_MACH_F64))

    two_log_inv_delta = _up2(2.0 * math.log(1.0 / delta_kg))
    rad_arg_hi = _up1(logdet_ratio_hi + two_log_inv_delta)
    beta_noise_hi = _up2(sigma_q * math.sqrt(rad_arg_hi))

    V_hat = float(lam_reg) * np.eye(p, dtype=float) + G_hat
    if not np.all(np.isfinite(V_hat)):
        raise FloatingPointError("Nonfinite cost system")
    c_fac, low = la.cho_factor(V_hat, lower=True)
    Z = la.cho_solve((c_fac, low), Psi_arr.T)
    w_hat = la.cho_solve((c_fac, low), b_T)
    if not (np.all(np.isfinite(Z)) and np.all(np.isfinite(w_hat))):
        raise FloatingPointError("Nonfinite cost solve")

    # Point estimate q_hat_kg[i] = q_mid + z_i^T b_T, enclosing BOTH z_i^T b_T dot-product error AND b_T assembly error!
    zb_raw = Z.T @ b_T
    abs_ZT = np.abs(Z.T)
    zb_dot_err = ((p + 4.0) * U_MACH_F64) * _nonnegative_dot_hi(abs_ZT @ np.abs(b_T), p) + (p + 1.0) * ETA_SUB_F64
    zb_bt_err = _nonnegative_dot_hi(abs_ZT @ b_T_err, p)
    zb_err = np.nextafter(zb_dot_err + zb_bt_err, float("inf"))
    q_hat_kg = q_mid + zb_raw
    q_hat_round_err = np.nextafter(zb_err + 2.0 * U_MACH_F64 * (abs(q_mid) + np.abs(zb_raw)), float("inf"))

    # Term 2: Exact RKHS norm bias ||G z_i - psi(i)||_2 * B_q
    GZ = G_hat @ Z
    GZ_err_mat = _gram_action_error_hi(abs_G, Z, len(vis_idx))
    bias_vec = GZ - Psi_arr.T
    bias_norm_hi = np.nextafter(
        _scaled_col_l2_hi(bias_vec) * (1.0 + 4.0 * U_MACH_F64)
        + _scaled_col_l2_hi(GZ_err_mat) + p * ETA_SUB_F64,
        float("inf"),
    )
    term_rkhs_hi = np.nextafter(float(B_q) * bias_norm_hi, float("inf"))

    term_noise_hi = np.zeros(N, dtype=float)
    term_trunc_hi = np.zeros(N, dtype=float)
    term_sum_err_hi = np.zeros(N, dtype=float)

    z_norm_hi = _scaled_col_l2_hi(Z)
    eps_vis = eps_vec[vis_idx]
    err_sum_vis = err_sum_vec[vis_idx]
    l2_trunc_vis_hi = float(_weighted_l2_hi(eps_vis, n_vis))

    for s0 in range(0, N, chunk_size):
        s1 = min(N, s0 + chunk_size)
        Z_blk = Z[:, s0:s1]
        if len(vis_idx) == 0:
            lev_hi = _leverage_hi(z_norm_hi[s0:s1], np.zeros(s1-s0), lam_reg)
            term_noise_hi[s0:s1] = np.nextafter(lev_hi * beta_noise_hi, np.inf)
            term_trunc_hi[s0:s1] = eps_vec[s0:s1]
            continue

        K_blk = Z_blk.T @ Psi_vis.T
        K_err = np.nextafter(
            (p + 4.0) * U_MACH_F64 * _nonnegative_dot_hi(np.abs(Z_blk.T) @ np.abs(Psi_vis.T), p)
            + (p + 1.0) * ETA_SUB_F64, np.inf,
        )
        abs_K_hi = np.nextafter(np.abs(K_blk) + K_err, float("inf"))

        data_norm_hi = _weighted_l2_hi(abs_K_hi, n_vis)
        lev_hi = _leverage_hi(z_norm_hi[s0:s1], data_norm_hi, lam_reg)
        term_noise_hi[s0:s1] = np.nextafter(lev_hi * beta_noise_hi, np.inf)
        term_sum_err_hi[s0:s1] = _nonnegative_dot_hi(abs_K_hi @ err_sum_vis, len(vis_idx))

        if np.any(eps_vec > 0.0):
            coeff_hi = np.nextafter(abs_K_hi * n_vis, np.inf)
            rows_b = np.flatnonzero(vis[s0:s1])
            if len(rows_b):
                vis_locs = np.searchsorted(vis_idx, s0 + rows_b)
                n_d = n_vis[vis_locs]
                raw_diag = n_d * K_blk[rows_b, vis_locs]
                diag_pad = 4.0 * U_MACH_F64 * (np.abs(raw_diag) + 1.0) + 2.0 * ETA_SUB_F64
                coeff_hi[rows_b, vis_locs] = np.nextafter(
                    np.abs(raw_diag - 1.0) + np.nextafter(n_d * K_err[rows_b, vis_locs], np.inf) + diag_pad,
                    np.inf,
                )
            trunc_l1_hi = np.nextafter(
                _nonnegative_dot_hi(coeff_hi @ eps_vis, len(vis_idx))
                + np.where(vis[s0:s1], 0.0, eps_vec[s0:s1]), np.inf,
            )
            trunc_cs_hi = np.nextafter(eps_vec[s0:s1] + np.nextafter(lev_hi * l2_trunc_vis_hi, np.inf), np.inf)
            term_trunc_hi[s0:s1] = np.minimum(trunc_l1_hi, trunc_cs_hi)

    radius_kg = np.nextafter(
        np.nextafter(np.nextafter(term_noise_hi + term_rkhs_hi, float("inf")) + term_trunc_hi, float("inf"))
        + np.nextafter(term_sum_err_hi + q_hat_round_err, float("inf")),
        float("inf"),
    )

    if not (np.all(np.isfinite(radius_kg)) and np.all(np.isfinite(q_hat_kg))):
        raise FloatingPointError("Nonfinite cost bounds")
    q_lo_kg = np.clip(np.nextafter(q_hat_kg - radius_kg, -float("inf")), q_min, q_max)
    q_hi_kg = np.clip(np.nextafter(q_hat_kg + radius_kg, float("inf")), q_min, q_max)

    # Goodness-of-Fit (GoF) Audit & Intersection
    gof_passed = True
    gof_fallback = False
    gof_reason = "ok"
    n_empty = 0
    max_patch_ratio = 0.0

    # (GoF Check 1) Self-normalized V_T-ellipsoid distance from w_hat to declared RKHS ball {||w||_2 <= B_q}
    w_ball_ratio = 0.0
    w_ball_exceeded = False
    if len(vis_idx) > 0 and float(_scaled_row_l2_hi(w_hat)) > float(B_q) + 1e-12:
        eig_V, Q_V = la.eigh(V_hat)
        eig_V = np.maximum(eig_V, float(lam_reg))
        wh_q = Q_V.T @ w_hat
        d_wh = eig_V * wh_q
        if float(B_q) <= 0.0:
            dist_vt = float(_weighted_l2_hi(wh_q, eig_V))
        else:
            mu_lo_b, mu_hi_b = 0.0, max(1.0, float(np.max(eig_V)) * (float(_scaled_row_l2_hi(w_hat)) / float(B_q)))
            while float(_scaled_row_l2_hi(d_wh / (eig_V + mu_hi_b))) > float(B_q):
                if not math.isfinite(mu_hi_b):
                    raise FloatingPointError("Nonfinite GoF projection")
                mu_hi_b *= 2.0
            for _ in range(36):
                mu_m = 0.5 * (mu_lo_b + mu_hi_b)
                if float(_scaled_row_l2_hi(d_wh / (eig_V + mu_m))) > float(B_q):
                    mu_lo_b = mu_m
                else:
                    mu_hi_b = mu_m
            w_proj_q = d_wh / (eig_V + mu_hi_b)
            diff_q = wh_q - w_proj_q
            dist_vt = float(_weighted_l2_hi(diff_q, eig_V))
        err_b_norm = (
            float(np.sum(err_sum_vis)) * float(np.max(_scaled_row_l2_hi(Psi_vis))) + float(_scaled_row_l2_hi(b_T_err))
        ) / math.sqrt(float(lam_reg))
        allow_vt = (
            math.sqrt(float(lam_reg)) * float(B_q)
            + l2_trunc_vis_hi
            + beta_noise_hi
            + err_b_norm
            + 1e-9 * (1.0 + dist_vt)
        )
        w_ball_exceeded = dist_vt > allow_vt
        w_ball_ratio = _gof_ratio(dist_vt, allow_vt)
        max_patch_ratio = max(max_patch_ratio, w_ball_ratio)

    # (GoF Check 2) Patch-aggregated sub-Gaussian mean residual audit (active whether or not KT is intersected!)
    patch_ids = _deterministic_audit_patches(Psi_arr, coords_for_audit_patches, n_patches=32)
    uniq_p = np.unique(patch_ids)
    n_p_tot = max(1, len(uniq_p))
    patch_exceeded = False
    for pid in uniq_p:
        pm = (patch_ids == pid) & vis
        if not np.any(pm):
            continue
        m_patch = int(np.sum(v_cnt[pm]))
        if m_patch < 4:
            continue
        s_obs = float(np.sum(c_sums[pm]))
        s_pred = float(np.sum(n_float[pm] * q_hat_kg[pm]))
        u_pm = Psi_arr[pm].T @ n_float[pm]
        z_pm = la.cho_solve((c_fac, low), u_pm)
        kz_pm = Psi_vis @ z_pm
        kz_pad = (p + 4.0) * U_MACH_F64 * _nonnegative_dot_hi(np.abs(Psi_vis) @ np.abs(z_pm), p) + p * ETA_SUB_F64
        lev_pm = float(_leverage_hi(_scaled_row_l2_hi(z_pm),
                                   _weighted_l2_hi(np.nextafter(np.abs(kz_pm) + kz_pad, np.inf), n_vis), lam_reg))
        u_pm_err = (np.count_nonzero(pm) + 4.0) * U_MACH_F64 * _nonnegative_dot_hi(
            np.abs(Psi_arr[pm].T) @ n_float[pm], np.count_nonzero(pm)
        ) + np.count_nonzero(pm) * ETA_SUB_F64
        bias_pm = G_hat @ z_pm - u_pm
        allowed_bias = (
            lev_pm * beta_noise_hi
            + (float(_scaled_row_l2_hi(bias_pm)) * (1.0 + 4.0 * U_MACH_F64)
               + float(_scaled_row_l2_hi(_gram_action_error_hi(abs_G, z_pm, len(vis_idx)) + u_pm_err))) * float(B_q)
            + float(np.sum(n_float[pm] * eps_vec[pm]))
            + lev_pm * l2_trunc_vis_hi
            + float(np.sum(err_sum_vec[pm]))
            + float(np.dot(np.abs(z_pm), b_T_err))
        )
        log_b = math.log(2.0 * n_p_tot * m_patch * (m_patch + 1.0) / float(delta_gof_audit))
        noise_allow = span * math.sqrt(0.5 * m_patch * log_b)
        thresh_tot = allowed_bias + noise_allow
        residual = abs(s_obs - s_pred)
        patch_exceeded |= residual > thresh_tot
        max_patch_ratio = max(max_patch_ratio, _gof_ratio(residual, thresh_tot))

    if intersect_tabular_kt and q_lo_kt is not None and q_hi_kt is not None:
        empty_mask = (q_lo_kg > q_hi_kt) | (q_hi_kg < q_lo_kt)
        n_empty = int(np.sum(empty_mask))

        # (GoF Check 3) Exact zero-extra-delta convex KT-tube feasibility dual certificate
        ell_tube = (q_lo_kt - q_mid) - eps_vec - 1e-9
        u_tube = (q_hi_kt - q_mid) + eps_vec + 1e-9
        w_c = w_hat.copy()
        nw_c = float(_scaled_row_l2_hi(w_c))
        if nw_c > float(B_q) and nw_c > 0.0:
            w_c *= float(B_q) / nw_c
        tube_infeasible = False
        pred_0 = Psi_arr @ w_c
        res_0 = np.minimum(0.0, pred_0 - ell_tube) + np.maximum(0.0, pred_0 - u_tube)
        if float(_scaled_row_l2_hi(res_0)) > math.sqrt(2e-14):
            w_iter = w_c.copy()
            for mu_pen in (1e-3, 5e-2, 0.5, 5.0, 50.0):
                def _pen_tube(wv: np.ndarray, _mu: float = mu_pen):
                    pr = Psi_arr @ wv
                    rv = np.minimum(0.0, pr - ell_tube) + np.maximum(0.0, pr - u_tube)
                    return 0.5 * float(_scaled_row_l2_hi(rv)) ** 2 + 0.5 * _mu * float(_scaled_row_l2_hi(wv)) ** 2, (Psi_arr.T @ rv) + _mu * wv
                opt_t = minimize(_pen_tube, w_iter, jac=True, method="L-BFGS-B", options={"maxiter": 35, "gtol": 1e-8})
                w_iter = np.asarray(opt_t.x, dtype=float)
                pr_i = Psi_arr @ w_iter
                rv_i = np.minimum(0.0, pr_i - ell_tube) + np.maximum(0.0, pr_i - u_tube)
                j_val = 0.5 * float(_scaled_row_l2_hi(rv_i)) ** 2
                if j_val <= 1e-15:
                    break
                grad_i = Psi_arr.T @ rv_i
                dual_lb = j_val - float(np.dot(grad_i, w_iter)) - float(B_q) * float(_scaled_row_l2_hi(grad_i))
                if dual_lb > 1e-10:
                    tube_infeasible = True
                    max_patch_ratio = max(max_patch_ratio, 1.0 + math.sqrt(2.0 * dual_lb))
                    break

        if enable_gof_gate and (n_empty > 0 or tube_infeasible or w_ball_exceeded or patch_exceeded):
            gof_passed = False
            gof_fallback = True
            reasons = []
            if n_empty > 0:
                reasons.append(f"empty_state_intersections={n_empty}")
            if tube_infeasible:
                reasons.append("kt_tube_rkhs_ball_infeasible")
            if w_ball_exceeded:
                reasons.append(f"rkhs_ball_vt_ratio={w_ball_ratio:.3f}>1")
            if patch_exceeded and not tube_infeasible and not w_ball_exceeded:
                reasons.append(f"patch_residual_ratio={max_patch_ratio:.3f}>1")
            gof_reason = ";".join(reasons)
            q_lo_final = q_lo_kt.copy()
            q_hi_final = q_hi_kt.copy()
        else:
            q_lo_final = np.maximum(q_lo_kg, q_lo_kt)
            q_hi_final = np.minimum(q_hi_kg, q_hi_kt)
            bad = q_lo_final > q_hi_final
            if np.any(bad):
                q_lo_final = np.where(bad, q_lo_kt, q_lo_final)
                q_hi_final = np.where(bad, q_hi_kt, q_hi_final)
    else:
        if enable_gof_gate and (w_ball_exceeded or patch_exceeded):
            gof_passed = False
            gof_fallback = True
            reasons = []
            if w_ball_exceeded:
                reasons.append(f"rkhs_ball_vt_ratio={w_ball_ratio:.3f}>1")
            if patch_exceeded and not w_ball_exceeded:
                reasons.append(f"patch_residual_ratio={max_patch_ratio:.3f}>1")
            gof_reason = ";".join(reasons)
            # Fail closed to bounded cost range [q_min, q_max] when tabular KT intersection was disabled!
            q_lo_final = np.full(N, q_min, dtype=float)
            q_hi_final = np.full(N, q_max, dtype=float)
        else:
            q_lo_final = q_lo_kg.copy()
            q_hi_final = q_hi_kg.copy()

    if not (math.isfinite(logdet_ratio_hi) and math.isfinite(beta_noise_hi)):
        raise FloatingPointError("Nonfinite cost diagnostic")
    return KrigingCostCertificate(
        n_states=N,
        n_basis=p,
        delta_cost_total=float(delta_cost),
        delta_cost_kg=delta_kg,
        delta_cost_kt=delta_kt,
        lam_reg=float(lam_reg),
        B_q=float(B_q),
        eps_trunc_q=float(eps_trunc_q),
        sigma_q=sigma_q,
        logdet_ratio_hi=logdet_ratio_hi,
        beta_noise_hi=beta_noise_hi,
        q_hat_kg=q_hat_kg,
        radius_kg=radius_kg,
        q_lo_kg=q_lo_kg,
        q_hi_kg=q_hi_kg,
        q_lo_kt=q_lo_kt,
        q_hi_kt=q_hi_kt,
        q_lo=q_lo_final,
        q_hi=q_hi_final,
        gof_passed=gof_passed,
        gof_fallback_triggered=gof_fallback,
        gof_reason=gof_reason,
        gof_n_empty_state_intersections=n_empty,
        gof_max_patch_z_ratio=max_patch_ratio,
        build_ms=1000.0 * (time.perf_counter() - t0),
        Psi_basis=Psi_arr,
        q_mid=q_mid,
        q_min=q_min,
        q_max=q_max,
        b_T=b_T,
        b_T_err=b_T_err,
        G_hat=G_hat,
        abs_G=abs_G,
        V_hat=V_hat,
        eps_vec=eps_vec,
        err_sum_vec=err_sum_vec,
        visit_counts=v_cnt,
    )
