"""Non-Asymptotic, Time-Uniform Self-Normalized RKHS / Kriging Ridge Martingale Cost Certificate
(`learned_portal_phase3.kriging_green_certificates.kriging_cost_certificate`).

Mathematical Soundness Summary
------------------------------
Let `q^*(i) in [q_min, q_max]` be the unknown state cost field, centered around
`q_mid = 0.5 * (q_min + q_max)` as `y^*(i) = q^*(i) - q_mid in [-sigma_q, +sigma_q]`
with exact Hoeffding sub-Gaussian parameter `sigma_q = 0.5 * (q_max - q_min)`.

Suppose `y^*(i) = psi(i)^T w^* + r_trunc(i)` where `||w^*||_2 <= B_q` and `|r_trunc(i)| <= eps_i`,
with `eps_i = B_q * tau_nys(i) + eps_trunc_vec[i]` (`tau_nys(i)` IEEE-754 certified by
`build_spatial_kriging_basis`, or `eps_trunc_vec` explicitly specified).

Using ONLY sufficient statistics `(visit_counts n_i, cost_sums S_i)`:
  1. `V_T = lam_reg * I_p + Psi^T diag(n) Psi`, `b_T = Psi^T (S - n * q_mid)` (propagating BOTH
     Higham sequential sum error on `S_j` AND `Psi^T y_sum` dot-product error `b_T_err`!).
  2. Exact forward error identity (absorbing any floating-point Cholesky residual `V_T z_i - psi(i)`):
         `z_i^T (Psi^T y_sum_exact) - y^*(i) = z_i^T E_T + ((V_T - lam_reg I_p) z_i - psi(i))^T w^*`
         `                                     + sum_j n_j (z_i^T psi(j)) r_trunc(j) - r_trunc(i)`.
  3. Goodness-of-Fit (GoF) safety gate:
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
        q_lo_kt, q_hi_kt = compute_continuous_kt_cost_bounds(kt_ds, delta_cost=delta_kt)
    else:
        delta_kt = 0.0
        delta_kg = float(delta_cost)
        q_lo_kt, q_hi_kt = None, None

    span = q_max - q_min
    sigma_q = _up1(0.5 * span)
    q_mid = 0.5 * (q_min + q_max)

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
        )

    if eps_trunc_vec is not None:
        base_eps = np.asarray(eps_trunc_vec, dtype=float)
        if base_eps.shape != (N,) or np.any(~np.isfinite(base_eps)) or np.any(base_eps < 0.0):
            raise ValueError("eps_trunc_vec must be a non-negative finite array of shape (N,).")
        base_eps = np.nextafter(base_eps + float(eps_trunc_q), float("inf")) if eps_trunc_q > 0.0 else base_eps.copy()
    else:
        base_eps = np.full(N, float(eps_trunc_q), dtype=float)

    if nystrom_tail_sd is not None:
        tau_arr = np.asarray(nystrom_tail_sd, dtype=float)
        if tau_arr.shape != (N,) or np.any(np.isnan(tau_arr)) or np.any(tau_arr < 0.0):
            raise ValueError("nystrom_tail_sd must be a non-negative array of shape (N,).")
        if np.any(np.isposinf(tau_arr)):
            q_lo = q_lo_kt if intersect_tabular_kt else np.full(N, q_min)
            q_hi = q_hi_kt if intersect_tabular_kt else np.full(N, q_max)
            return KrigingCostCertificate(
                n_states=N, n_basis=p, delta_cost_total=float(delta_cost),
                delta_cost_kg=delta_kg, delta_cost_kt=delta_kt, lam_reg=float(lam_reg),
                B_q=float(B_q), eps_trunc_q=float(eps_trunc_q), sigma_q=sigma_q,
                logdet_ratio_hi=np.inf, beta_noise_hi=np.inf,
                q_hat_kg=np.full(N, q_mid), radius_kg=np.full(N, np.inf),
                q_lo_kg=np.full(N, q_min), q_hi_kg=np.full(N, q_max),
                q_lo_kt=q_lo_kt, q_hi_kt=q_hi_kt, q_lo=q_lo.copy(), q_hi=q_hi.copy(),
                gof_passed=False, gof_fallback_triggered=True, gof_reason="unverified_nystrom_basis",
                gof_n_empty_state_intersections=0, gof_max_patch_z_ratio=0.0,
                build_ms=1000.0 * (time.perf_counter() - t0),
            )
        eps_vec = np.nextafter(np.nextafter(float(B_q) * tau_arr, float("inf")) + base_eps, float("inf"))
    else:
        eps_vec = base_eps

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
        G_hat = 0.5 * (G_hat + G_hat.T)
        y_sum_vis = c_sums[vis_idx] - n_vis * q_mid
        b_T = Psi_vis.T @ y_sum_vis
        b_T_err = np.nextafter(
            ((len(vis_idx) + 4.0) * U_MACH_F64) * (np.abs(Psi_vis.T) @ np.abs(y_sum_vis)) + p * ETA_SUB_F64,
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
        frob_err_G = float(np.linalg.norm(abs_G, ord="fro")) * ((len(vis_idx) + 4.0) * U_MACH_F64)
    else:
        abs_G = np.zeros((p, p), dtype=float)
        frob_err_G = 0.0

    eig_G = np.maximum(la.eigvalsh(G_hat), 0.0)
    eig_G_hi = np.nextafter(eig_G + frob_err_G + 64.0 * p * U_MACH_F64 * (1.0 + float(np.max(eig_G))), float("inf"))
    logdet_terms_hi = np.nextafter(np.log1p(np.nextafter(eig_G_hi / float(lam_reg), float("inf"))), float("inf"))
    logdet_ratio_hi = _up2(float(np.sum(logdet_terms_hi)) * (1.0 + (p + 4.0) * U_MACH_F64))

    two_log_inv_delta = _up2(2.0 * math.log(1.0 / delta_kg))
    rad_arg_hi = _up1(logdet_ratio_hi + two_log_inv_delta)
    beta_noise_hi = _up2(sigma_q * math.sqrt(rad_arg_hi))

    V_hat = float(lam_reg) * np.eye(p, dtype=float) + G_hat
    try:
        c_fac, low = la.cho_factor(V_hat, lower=True)
        Z = la.cho_solve((c_fac, low), Psi_arr.T)
        w_hat = la.cho_solve((c_fac, low), b_T)
    except la.LinAlgError:
        Z = la.lstsq(V_hat, Psi_arr.T)[0]
        w_hat = la.lstsq(V_hat, b_T)[0]

    # Point estimate q_hat_kg[i] = q_mid + z_i^T b_T, enclosing BOTH z_i^T b_T dot-product error AND b_T assembly error!
    zb_raw = Z.T @ b_T
    abs_ZT = np.abs(Z.T)
    zb_dot_err = ((p + 4.0) * U_MACH_F64) * (abs_ZT @ np.abs(b_T)) + p * ETA_SUB_F64
    zb_bt_err = np.nextafter((abs_ZT @ b_T_err) * (1.0 + (p + 4.0) * U_MACH_F64), float("inf"))
    zb_err = np.nextafter(zb_dot_err + zb_bt_err, float("inf"))
    q_hat_kg = q_mid + zb_raw
    q_hat_round_err = np.nextafter(zb_err + 2.0 * U_MACH_F64 * (abs(q_mid) + np.abs(zb_raw)), float("inf"))

    # Term 2: Exact RKHS norm bias ||G z_i - psi(i)||_2 * B_q
    GZ = G_hat @ Z
    GZ_err_mat = ((len(vis_idx) + p + 8.0) * U_MACH_F64) * (abs_G @ np.abs(Z))
    bias_vec = GZ - Psi_arr.T
    bias_norm_hi = np.nextafter(
        np.linalg.norm(bias_vec, axis=0) + np.linalg.norm(GZ_err_mat, axis=0) + p * ETA_SUB_F64,
        float("inf"),
    )
    term_rkhs_hi = np.nextafter(float(B_q) * bias_norm_hi, float("inf"))

    term_noise_hi = np.zeros(N, dtype=float)
    term_trunc_hi = np.zeros(N, dtype=float)
    term_sum_err_hi = np.zeros(N, dtype=float)

    z_sq_hi = np.nextafter(np.sum(Z * Z, axis=0) * (1.0 + (p + 4.0) * U_MACH_F64), float("inf"))
    lam_z_sq_hi = np.nextafter(float(lam_reg) * z_sq_hi, float("inf"))

    eps_vis = eps_vec[vis_idx]
    err_sum_vis = err_sum_vec[vis_idx]
    l2_trunc_vis_hi = (
        _up2(math.sqrt(float(np.sum(n_vis * (eps_vis * eps_vis))) * (1.0 + (len(vis_idx) + 4.0) * U_MACH_F64)))
        if len(vis_idx) > 0
        else 0.0
    )

    for s0 in range(0, N, chunk_size):
        s1 = min(N, s0 + chunk_size)
        Z_blk = Z[:, s0:s1]
        if len(vis_idx) == 0:
            quad_v_hi = lam_z_sq_hi[s0:s1]
            term_noise_hi[s0:s1] = np.nextafter(np.sqrt(quad_v_hi) * beta_noise_hi, float("inf"))
            term_trunc_hi[s0:s1] = eps_vec[s0:s1]
            continue

        K_blk = Z_blk.T @ Psi_vis.T
        K_err = ((p + 4.0) * U_MACH_F64) * (np.abs(Z_blk.T) @ np.abs(Psi_vis.T)) + p * ETA_SUB_F64
        abs_K_hi = np.nextafter(np.abs(K_blk) + K_err, float("inf"))

        quad_data_hi = np.nextafter(
            ((abs_K_hi * abs_K_hi) @ n_vis) * (1.0 + (len(vis_idx) + 4.0) * U_MACH_F64),
            float("inf"),
        )
        quad_tot_hi = np.nextafter(lam_z_sq_hi[s0:s1] + quad_data_hi, float("inf"))
        lev_hi = np.nextafter(np.sqrt(quad_tot_hi), float("inf"))
        term_noise_hi[s0:s1] = np.nextafter(lev_hi * beta_noise_hi, float("inf"))

        term_sum_err_hi[s0:s1] = np.nextafter(
            (abs_K_hi @ err_sum_vis) * (1.0 + (len(vis_idx) + 4.0) * U_MACH_F64),
            float("inf"),
        )

        if np.any(eps_vec > 0.0):
            weighted_eps_vis = n_vis * eps_vis
            tot_l1 = (abs_K_hi @ weighted_eps_vis) * (1.0 + (len(vis_idx) + 4.0) * U_MACH_F64)
            blk_states = np.arange(s0, s1, dtype=np.int64)
            blk_vis_mask = vis[blk_states]
            diag_corr = eps_vec[s0:s1].copy()
            if np.any(blk_vis_mask):
                vis_locs = np.searchsorted(vis_idx, blk_states[blk_vis_mask])
                rows_b = np.flatnonzero(blk_vis_mask)
                k_diag = K_blk[rows_b, vis_locs]
                k_diag_err = K_err[rows_b, vis_locs]
                n_d = n_vis[vis_locs]
                e_d = eps_vis[vis_locs]
                old_term = n_d * abs_K_hi[rows_b, vis_locs] * e_d * (1.0 - (len(vis_idx) + 4.0) * U_MACH_F64)
                new_term = (np.abs(n_d * k_diag - 1.0) + n_d * k_diag_err) * e_d
                diag_corr[rows_b] = new_term - np.minimum(old_term, tot_l1[rows_b])
            trunc_l1_hi = np.nextafter(np.maximum(0.0, tot_l1 + diag_corr), float("inf"))
            trunc_cs_hi = np.nextafter(eps_vec[s0:s1] + np.nextafter(lev_hi * l2_trunc_vis_hi, float("inf")), float("inf"))
            term_trunc_hi[s0:s1] = np.minimum(trunc_l1_hi, trunc_cs_hi)

    radius_kg = np.nextafter(
        np.nextafter(np.nextafter(term_noise_hi + term_rkhs_hi, float("inf")) + term_trunc_hi, float("inf"))
        + np.nextafter(term_sum_err_hi + q_hat_round_err, float("inf")),
        float("inf"),
    )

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
    if len(vis_idx) > 0 and float(np.linalg.norm(w_hat)) > float(B_q) + 1e-12:
        eig_V, Q_V = la.eigh(V_hat)
        eig_V = np.maximum(eig_V, float(lam_reg))
        wh_q = Q_V.T @ w_hat
        d_wh = eig_V * wh_q
        if float(B_q) <= 0.0:
            dist_vt = float(np.sqrt(np.sum(eig_V * (wh_q * wh_q))))
        else:
            mu_lo_b, mu_hi_b = 0.0, max(1.0, float(np.max(eig_V)) * (float(np.linalg.norm(w_hat)) / float(B_q)))
            while float(np.linalg.norm(d_wh / (eig_V + mu_hi_b))) > float(B_q):
                mu_hi_b *= 2.0
            for _ in range(36):
                mu_m = 0.5 * (mu_lo_b + mu_hi_b)
                if float(np.linalg.norm(d_wh / (eig_V + mu_m))) > float(B_q):
                    mu_lo_b = mu_m
                else:
                    mu_hi_b = mu_m
            w_proj_q = d_wh / (eig_V + mu_hi_b)
            diff_q = wh_q - w_proj_q
            dist_vt = float(np.sqrt(max(0.0, float(np.sum(eig_V * (diff_q * diff_q))))))
        err_b_norm = (
            float(np.sum(err_sum_vis)) * float(np.max(np.linalg.norm(Psi_vis, axis=1))) + float(np.linalg.norm(b_T_err))
        ) / math.sqrt(float(lam_reg))
        allow_vt = (
            math.sqrt(float(lam_reg)) * float(B_q)
            + l2_trunc_vis_hi
            + beta_noise_hi
            + err_b_norm
            + 1e-9 * (1.0 + dist_vt)
        )
        w_ball_ratio = dist_vt / max(allow_vt, 1e-300)
        max_patch_ratio = max(max_patch_ratio, w_ball_ratio)

    # (GoF Check 2) Patch-aggregated sub-Gaussian mean residual audit (active whether or not KT is intersected!)
    patch_ids = _deterministic_audit_patches(Psi_arr, coords_for_audit_patches, n_patches=32)
    uniq_p = np.unique(patch_ids)
    n_p_tot = max(1, len(uniq_p))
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
        try:
            z_pm = la.cho_solve((c_fac, low), u_pm) if len(vis_idx) > 0 else (u_pm / float(lam_reg))
        except Exception:
            z_pm = la.lstsq(V_hat, u_pm)[0]
        allowed_bias = (
            math.sqrt(max(0.0, float(u_pm @ z_pm))) * beta_noise_hi
            + float(np.linalg.norm(G_hat @ z_pm - u_pm)) * float(B_q)
            + float(np.sum(n_float[pm] * eps_vec[pm]))
            + math.sqrt(max(0.0, float(u_pm @ z_pm))) * l2_trunc_vis_hi
            + float(np.sum(err_sum_vec[pm]))
            + float(np.dot(np.abs(z_pm), b_T_err))
        )
        log_b = math.log(2.0 * n_p_tot * m_patch * (m_patch + 1.0) / float(delta_gof_audit))
        noise_allow = span * math.sqrt(0.5 * m_patch * log_b)
        thresh_tot = allowed_bias + noise_allow
        ratio = abs(s_obs - s_pred) / max(thresh_tot, 1e-300)
        if ratio > max_patch_ratio:
            max_patch_ratio = float(ratio)

    if intersect_tabular_kt and q_lo_kt is not None and q_hi_kt is not None:
        empty_mask = (q_lo_kg > q_hi_kt) | (q_hi_kg < q_lo_kt)
        n_empty = int(np.sum(empty_mask))

        # (GoF Check 3) Exact zero-extra-delta convex KT-tube feasibility dual certificate
        ell_tube = (q_lo_kt - q_mid) - eps_vec - 1e-9
        u_tube = (q_hi_kt - q_mid) + eps_vec + 1e-9
        w_c = w_hat.copy()
        nw_c = float(np.linalg.norm(w_c))
        if nw_c > float(B_q) and nw_c > 0.0:
            w_c *= float(B_q) / nw_c
        tube_infeasible = False
        pred_0 = Psi_arr @ w_c
        res_0 = np.minimum(0.0, pred_0 - ell_tube) + np.maximum(0.0, pred_0 - u_tube)
        if 0.5 * float(np.dot(res_0, res_0)) > 1e-14:
            w_iter = w_c.copy()
            for mu_pen in (1e-3, 5e-2, 0.5, 5.0, 50.0):
                def _pen_tube(wv: np.ndarray, _mu: float = mu_pen):
                    pr = Psi_arr @ wv
                    rv = np.minimum(0.0, pr - ell_tube) + np.maximum(0.0, pr - u_tube)
                    return 0.5 * float(np.dot(rv, rv)) + 0.5 * _mu * float(np.dot(wv, wv)), (Psi_arr.T @ rv) + _mu * wv
                opt_t = minimize(_pen_tube, w_iter, jac=True, method="L-BFGS-B", options={"maxiter": 35, "gtol": 1e-8})
                w_iter = np.asarray(opt_t.x, dtype=float)
                pr_i = Psi_arr @ w_iter
                rv_i = np.minimum(0.0, pr_i - ell_tube) + np.maximum(0.0, pr_i - u_tube)
                j_val = 0.5 * float(np.dot(rv_i, rv_i))
                if j_val <= 1e-15:
                    break
                grad_i = Psi_arr.T @ rv_i
                dual_lb = j_val - float(np.dot(grad_i, w_iter)) - float(B_q) * float(np.linalg.norm(grad_i))
                if dual_lb > 1e-10:
                    tube_infeasible = True
                    max_patch_ratio = max(max_patch_ratio, 1.0 + math.sqrt(2.0 * dual_lb))
                    break

        if enable_gof_gate and (n_empty > 0 or tube_infeasible or max_patch_ratio > 1.0):
            gof_passed = False
            gof_fallback = True
            reasons = []
            if n_empty > 0:
                reasons.append(f"empty_state_intersections={n_empty}")
            if tube_infeasible:
                reasons.append("kt_tube_rkhs_ball_infeasible")
            if w_ball_ratio > 1.0:
                reasons.append(f"rkhs_ball_vt_ratio={w_ball_ratio:.3f}>1")
            if max_patch_ratio > 1.0 and not tube_infeasible and w_ball_ratio <= 1.0:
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
        if enable_gof_gate and max_patch_ratio > 1.0:
            gof_passed = False
            gof_fallback = True
            reasons = []
            if w_ball_ratio > 1.0:
                reasons.append(f"rkhs_ball_vt_ratio={w_ball_ratio:.3f}>1")
            if max_patch_ratio > 1.0 and w_ball_ratio <= 1.0:
                reasons.append(f"patch_residual_ratio={max_patch_ratio:.3f}>1")
            gof_reason = ";".join(reasons)
            # Fail closed to bounded cost range [q_min, q_max] when tabular KT intersection was disabled!
            q_lo_final = np.full(N, q_min, dtype=float)
            q_hi_final = np.full(N, q_max, dtype=float)
        else:
            q_lo_final = q_lo_kg.copy()
            q_hi_final = q_hi_kg.copy()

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
