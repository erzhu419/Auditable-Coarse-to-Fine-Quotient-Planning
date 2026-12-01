r"""True Multi-Step Non-Teleporting Optimistic Lower Bound `L_KG` (`L_direct` & `L_row`),
Global Coupled Occupancy Upper Bound `U_global` + Intersected Row Upper Bound `U_row`,
and Full-Resolution + Spectral Portal Quotient (`Coarse-SPQL`) Planners
(`learned_portal_phase3.kriging_green_certificates.multistep_certificates_and_spql`).

Mathematical Soundness Summary
------------------------------
1. **True Multi-Step Optimistic Lower Bound `L_KG` (`Closes Findings 05, 06, 07, 09`)**:
   - Exact Rado-Edmonds polymatroid shared-capacity water-filling + closed-form LP weak-dual outward
     enclosure in `_greedy_box_row_max_weights` (`0` duality gap across arbitrarily many unobserved goal edges!).
   - Outward-rounded Cole-Hopf `z`-space supersolution using the **upper** log endpoint `log_zc_hi >= log(z_cert_s0)`
     so `-lam * log_zc_hi + phi_goal` rounds strictly **downward** (`<= V*(s0)` at `0.0` slack!).
   - Clean 1-step `same_event_value_lower_bound` fallback whenever an observed transition falsifies a declared
     local support (`invalid_support_detected == True`), plus pure tabular `rho_fb` on all GoF fallbacks.

2. **Global Coupled Occupancy-Measure Upper Bound `U_global(Pi)` (`Closes Finding 10a-d`)**:
   - Propagates `b_T` assembly roundoff in `_coupled_cost_functional_hi`, source-row degree normalization
     error in `(Pi_rr^T nu_hat)`, row-feature expectation roundoff in `bar_phi_ref / bar_phi_pi`, and
     forward-residual-certified SVD whitening `||L_P Y - B|| / sigma_min_LP_lo` (zero `diag(L_P)` heuristic!).

3. **Full-Resolution & Spectral Portal Quotient (`Coarse-SPQL`) Integration (`Closes Findings 01-03, 11, 12`)**:
   - Supports `"regime_0_tabular"` (1-step Option A baseline), `"regime_0_tabular_multistep"` (matched
     local-support multi-step tabular comparator), `"regime_b1_graph_green"` (prefix-frozen anytime-valid
     when `warmup_dataset` is provided), `"regime_b2_track2a"` (`F_0`-predictable `h_ref` + certified Nystrom tail),
     and `"regime_b2_track2b"` (prefix-frozen Conditional-IIA + certified Nystrom tail).
   - Dedicated positivity-verified Full-Resolution M-matrix solver (`_synthesize_clean_mmatrix_policy`)
     eliminating `dijkstra_equilibrated_global_subsolution` negative-entry clipping on `M_map_kg`.
"""
from __future__ import annotations

import os
for _k in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "VECLIB_MAXIMUM_THREADS", "NUMEXPR_NUM_THREADS"):
    os.environ[_k] = "1"

import hashlib
import math
import time
from typing import Dict, Optional, Tuple
import warnings

import numpy as np
import scipy.linalg as la
import scipy.sparse as sp
from scipy.sparse.csgraph import breadth_first_order, dijkstra as cs_dijkstra, shortest_path
import scipy.sparse.linalg as spla

from learned_portal_phase3.row_confidence_study.row_kl_certificates import (
    RowKLConfidenceTable,
    _log_enclosure,
    _vectorized_box_row_kl_step_costs,
    _vectorized_pure_row_kl_step_costs,
    build_row_kl_confidence_table,
)
from learned_portal_phase3.row_confidence_study.row_robust_planner import _greedy_rows
from learned_portal_phase3.spql_core import (
    ETA_SUB_F64,
    EmpiricalTrajectoryDataset,
    U_MACH_F64,
    _SingleMMatrixPortalChannel,
    _dn1,
    _dn2,
    _up1,
    _up2,
    backward_reachable_mask,
    build_log_scaled_policy_csr,
    dijkstra_equilibrated_global_subsolution,
    discover_spectral_portals_from_trajectories,
    higham_verify_upper_subsolution,
)
from .basis_and_priors import (
    build_graph_green_basis,
    build_local_radius_support_csr,
    build_spatial_kriging_basis,
    combine_chronological_datasets,
    compute_median_observed_step,
)
from .kriging_cost_certificate import KrigingCostCertificate, compute_kriging_cost_bounds
from .kriging_transition_certificate import (
    KrigingTransitionCertificate,
    _align_counts_to_support,
    _build_custom_tabular_row_kl_cp_table,
    _build_pure_tabular_fallback_on_support,
    _psi_self_concordant_hi,
    build_kriging_transition_certificate,
    solve_whitened_with_residual_bound,
)


def _canonical_policy_sha256(Pi_csr: sp.csr_matrix) -> str:
    canon = Pi_csr.tocsr(copy=True)
    canon.sort_indices()
    h = hashlib.sha256()
    for arr, dtype in ((canon.indptr, "<i8"), (canon.indices, "<i8"), (canon.data, "<f8")):
        h.update(np.ascontiguousarray(arr, dtype=dtype).tobytes())
    return h.hexdigest()


def _row_step_costs_from_table(
    table: RowKLConfidenceTable,
    states_r: np.ndarray,
    Pi_sub: sp.csr_matrix,
    lam: float,
    outward_round: bool,
) -> np.ndarray:
    """Computes per-row worst-case step costs `q_hi + lam * sup D_KL(pi_i || p_i)` on `states_r`,
    returning `+inf` ONLY on individual rows where `supp(pi_i)` is not contained in `supp(table.P_hat_csr[i])`!
    """
    n_rows = len(states_r)
    if n_rows == 0:
        return np.zeros(0, dtype=float)
    P_sub = table.P_hat_csr[states_r, :].tocsr()
    P_sub.sort_indices()
    r_sub = (table.kl_radii_hi if outward_round else table.kl_radii)[states_r]
    q_sub = table.q_hi[states_r]

    if table.intersect_clopper_pearson and table.P_lo_csr is not None:
        P_lo_sub = table.P_lo_csr[states_r, :].tocsr()
        P_lo_sub.sort_indices()
        fast = _vectorized_box_row_kl_step_costs(P_sub, P_lo_sub, Pi_sub, r_sub, q_sub, float(lam), outward_round=outward_round)
    else:
        P_lo_sub = None
        fast = _vectorized_pure_row_kl_step_costs(P_sub, Pi_sub, r_sub, q_sub, float(lam), outward_round=outward_round)

    if fast is not None:
        return fast

    n_cols = int(P_sub.shape[1])
    deg_p = np.diff(P_sub.indptr)
    row_ok = (deg_p > 0) & np.isfinite(r_sub) & (r_sub >= 0.0)
    if np.any(row_ok):
        p_rows = np.repeat(np.arange(n_rows, dtype=np.int64), deg_p)
        pos_p = P_sub.data > 0.0
        p_keys = p_rows[pos_p] * n_cols + P_sub.indices[pos_p].astype(np.int64)

        deg_pi = np.diff(Pi_sub.indptr)
        pi_rows = np.repeat(np.arange(n_rows, dtype=np.int64), deg_pi)
        pos_pi = Pi_sub.data > 0.0
        pi_r_pos = pi_rows[pos_pi]
        pi_keys = pi_r_pos * n_cols + Pi_sub.indices[pos_pi].astype(np.int64)
        if len(p_keys) == 0:
            row_ok[:] = False
        else:
            locs = np.searchsorted(p_keys, pi_keys)
            miss = (locs >= len(p_keys)) | (p_keys[np.minimum(locs, len(p_keys) - 1)] != pi_keys)
            if np.any(miss):
                row_ok[np.unique(pi_r_pos[miss])] = False

    out = np.full(n_rows, float("inf"), dtype=float)
    valid_idx = np.flatnonzero(row_ok)
    if len(valid_idx) > 0:
        P_v = P_sub[valid_idx].tocsr()
        Pi_v = Pi_sub[valid_idx].tocsr()
        r_v = r_sub[valid_idx]
        q_v = q_sub[valid_idx]
        if P_lo_sub is not None:
            c_v = _vectorized_box_row_kl_step_costs(
                P_v, P_lo_sub[valid_idx].tocsr(), Pi_v, r_v, q_v, float(lam), outward_round=outward_round
            )
        else:
            c_v = _vectorized_pure_row_kl_step_costs(P_v, Pi_v, r_v, q_v, float(lam), outward_round=outward_round)
        if c_v is not None:
            out[valid_idx] = c_v
    return out


def evaluate_kriging_green_policy_upper_bound(
    tabular_table: RowKLConfidenceTable,
    kg_row_table: Optional[RowKLConfidenceTable],
    Pi_ext_csr: Optional[sp.csr_matrix],
    goal_mask: np.ndarray,
    phi_goal: float,
    s0: int,
    lam: float,
    outward_higham_certify: bool = True,
) -> Tuple[float, float]:
    """Evaluates the certified row-intersected upper bound `U_KG(Pi)` (`min(c_step_tab, c_step_kg)`
    per reachable state) with full IEEE-754 Higham Lyapunov verification.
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
    if outward_higham_certify and np.any((Pi_sub.data > 0.0) & (Pi_sub.data < np.finfo(float).tiny)):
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
    c_tab = _row_step_costs_from_table(tabular_table, states_r, Pi_sub, float(lam), outward_round=outward_higham_certify)
    if kg_row_table is not None:
        c_kg = _row_step_costs_from_table(kg_row_table, states_r, Pi_sub, float(lam), outward_round=outward_higham_certify)
        c_step = np.minimum(c_tab, c_kg)
    else:
        c_step = c_tab

    if not np.all(np.isfinite(c_step)):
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
        return float("inf"), 1000.0 * (time.perf_counter() - t0)

    if not outward_higham_certify:
        v_sol = solution
        if (not np.all(np.isfinite(v_sol))) or np.any(v_sol < -1e-9):
            return float("inf"), 1000.0 * (time.perf_counter() - t0)
        return float(phi_goal) + max(0.0, float(v_sol[s0_loc])), 1000.0 * (time.perf_counter() - t0)

    v_hat = np.maximum(solution[:, 0], 0.0)
    t_hat = np.maximum(solution[:, 1], 0.0)
    if (not np.all(np.isfinite(v_hat))) or (not np.all(np.isfinite(t_hat))):
        return float("inf"), 1000.0 * (time.perf_counter() - t0)

    deg_rr = np.diff(Pi_rr.indptr).astype(float)
    deg_full = np.diff(Pi_sub.indptr).astype(float)
    operations = deg_rr + 4.0 * deg_full + 12.0
    if np.any(operations * U_MACH_F64 >= 0.25):
        return float("inf"), 1000.0 * (time.perf_counter() - t0)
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


def _coupled_cost_functional_hi(
    cost_cert: KrigingCostCertificate,
    states_r: np.ndarray,
    nu_hat: np.ndarray,
    delta_nu: float,
) -> float:
    """Computes the exact outward-rounded global coupled cost upper bound
    `sup_{w^* in E_cost} sum_{i in states_r} nu^Pi_i q^*(i)` (including `b_T` assembly error `b_T_err`!).
    """
    q_hi_box = float(np.dot(nu_hat, cost_cert.q_hi[states_r]))
    q_hi_box = _up2(q_hi_box * (1.0 + (len(states_r) + 8.0) * U_MACH_F64) + delta_nu * cost_cert.q_max)
    if (not cost_cert.gof_passed) or cost_cert.Psi_basis is None or cost_cert.V_hat is None:
        return q_hi_box

    Psi_all = cost_cert.Psi_basis
    p = Psi_all.shape[1]
    Psi_r = Psi_all[states_r]
    u_nu = Psi_r.T @ nu_hat
    u_err = ((len(states_r) + 4.0) * U_MACH_F64) * (np.abs(Psi_r.T) @ nu_hat) + p * ETA_SUB_F64

    try:
        z_nu = la.solve(cost_cert.V_hat, u_nu, assume_a="pos")
    except la.LinAlgError:
        z_nu = la.lstsq(cost_cert.V_hat, u_nu)[0]

    sum_nu_hi = _up2(float(np.sum(nu_hat)) * (1.0 + (len(states_r) + 4.0) * U_MACH_F64))
    zb_raw = float(np.dot(z_nu, cost_cert.b_T))
    zb_dot_err = ((p + 4.0) * U_MACH_F64) * float(np.dot(np.abs(z_nu), np.abs(cost_cert.b_T))) + p * ETA_SUB_F64
    zb_bt_err = (
        _up2(float(np.dot(np.abs(z_nu), cost_cert.b_T_err)) * (1.0 + (p + 4.0) * U_MACH_F64))
        if cost_cert.b_T_err is not None
        else 0.0
    )
    zb_err = _up1(zb_dot_err + zb_bt_err)
    mean_hi = _up2(cost_cert.q_mid * sum_nu_hi + zb_raw + zb_err + 4.0 * U_MACH_F64 * abs(cost_cert.q_mid) * sum_nu_hi)

    v_cnt = cost_cert.visit_counts
    vis_idx = np.flatnonzero(v_cnt > 0)
    n_vis = v_cnt[vis_idx].astype(float)
    Psi_vis = Psi_all[vis_idx]

    lam_z2 = _up2(cost_cert.lam_reg * float(np.dot(z_nu, z_nu)) * (1.0 + (p + 4.0) * U_MACH_F64))
    if len(vis_idx) > 0:
        kz_vis = Psi_vis @ z_nu
        kz_err = ((p + 4.0) * U_MACH_F64) * (np.abs(Psi_vis) @ np.abs(z_nu)) + p * ETA_SUB_F64
        abs_kz_hi = np.nextafter(np.abs(kz_vis) + kz_err, float("inf"))
        quad_vis_hi = _up2(float(np.dot(n_vis, abs_kz_hi * abs_kz_hi)) * (1.0 + (len(vis_idx) + 4.0) * U_MACH_F64))
        sum_err_hi = _up2(float(np.dot(abs_kz_hi, cost_cert.err_sum_vec[vis_idx])) * (1.0 + (len(vis_idx) + 4.0) * U_MACH_F64))
    else:
        abs_kz_hi = np.zeros(0, dtype=float)
        quad_vis_hi = 0.0
        sum_err_hi = 0.0

    lev_nu_hi = _up2(math.sqrt(_up1(lam_z2 + quad_vis_hi)))
    noise_hi = _up2(cost_cert.beta_noise_hi * lev_nu_hi)

    Gz = cost_cert.G_hat @ z_nu
    Gz_err = ((len(vis_idx) + p + 8.0) * U_MACH_F64) * (cost_cert.abs_G @ np.abs(z_nu))
    bias_hi = _up2(cost_cert.B_q * (float(np.linalg.norm(u_nu - Gz)) + float(np.linalg.norm(u_err + Gz_err))))

    eps_vec = cost_cert.eps_vec
    if np.any(eps_vec > 0.0):
        coeff_signed = np.zeros(cost_cert.n_states, dtype=float)
        if len(vis_idx) > 0:
            coeff_signed[vis_idx] = -n_vis * kz_vis
        coeff_signed[states_r] += nu_hat
        coeff_pad = np.zeros(cost_cert.n_states, dtype=float)
        if len(vis_idx) > 0:
            coeff_pad[vis_idx] += n_vis * kz_err
        trunc_l1 = _up2(float(np.dot(np.abs(coeff_signed) + coeff_pad, eps_vec)) * (1.0 + (cost_cert.n_states + 4.0) * U_MACH_F64))
        l2_tr_vis = _up2(math.sqrt(float(np.dot(n_vis, eps_vec[vis_idx] ** 2)) * (1.0 + (len(vis_idx) + 4.0) * U_MACH_F64))) if len(vis_idx) > 0 else 0.0
        trunc_cs = _up2(float(np.dot(nu_hat, eps_vec[states_r])) * (1.0 + (len(states_r) + 4.0) * U_MACH_F64) + _up1(lev_nu_hi * l2_tr_vis))
        trunc_hi = min(trunc_l1, trunc_cs)
    else:
        trunc_hi = 0.0

    q_coupled_hi = _up2(mean_hi + noise_hi + bias_hi + trunc_hi + sum_err_hi + delta_nu * cost_cert.q_max)
    return min(q_hi_box, q_coupled_hi)


def evaluate_global_coupled_policy_upper_bound(
    tabular_table: RowKLConfidenceTable,
    cost_cert: Optional[KrigingCostCertificate],
    trans_cert: Optional[KrigingTransitionCertificate],
    Pi_ext_csr: Optional[sp.csr_matrix],
    goal_mask: np.ndarray,
    phi_goal: float,
    s0: int,
    lam: float,
    outward_higham_certify: bool = True,
) -> Tuple[float, dict]:
    """Theorem 1 — Global Coupled Occupancy-Measure Upper Bound `U_global(Pi)` with exact forward-residual
    SVD whitening, row-mean roundoff propagation, and source-row-weighted transpose occupancy verification!
    """
    t0 = time.perf_counter()
    kg_row_table = trans_cert.kg_row_table if (trans_cert is not None and trans_cert.gof_passed) else None
    gm = np.asarray(goal_mask, dtype=bool)
    if not math.isfinite(lam) or lam <= 0.0 or not math.isfinite(phi_goal):
        return float("inf"), {"U_best": float("inf"), "U_global": float("inf"), "U_row": float("inf"), "eval_ms": 1000.0 * (time.perf_counter() - t0)}
    if bool(gm[s0]):
        return float(phi_goal), {"U_best": float(phi_goal), "U_global": float(phi_goal), "U_row": float(phi_goal), "eval_ms": 1000.0 * (time.perf_counter() - t0)}
    n_tot = len(gm)
    ext = np.flatnonzero(~gm)
    if Pi_ext_csr is None or len(ext) == 0 or Pi_ext_csr.shape != (len(ext), n_tot):
        return float("inf"), {"U_best": float("inf"), "U_global": float("inf"), "U_row": float("inf"), "eval_ms": 1000.0 * (time.perf_counter() - t0)}
    r_s0 = int(np.searchsorted(ext, s0))
    if not (0 <= r_s0 < len(ext) and int(ext[r_s0]) == int(s0)):
        return float("inf"), {"U_best": float("inf"), "U_global": float("inf"), "U_row": float("inf"), "eval_ms": 1000.0 * (time.perf_counter() - t0)}

    has_kg_cost = cost_cert is not None and cost_cert.gof_passed
    has_kg_trans = (
        trans_cert is not None
        and trans_cert.gof_passed
        and trans_cert.L_P is not None
        and trans_cert.sigma_min_LP_lo > 0.0
        and trans_cert.edge_table is not None
        and trans_cert.model_support_csr is not None
        and kg_row_table is not None
    )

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
                    return float("inf"), {"U_best": float("inf"), "U_global": float("inf"), "U_row": float("inf"), "eval_ms": 1000.0 * (time.perf_counter() - t0)}
                if not vis[rn]:
                    vis[rn] = True
                    qf.append(rn)

    reach_rows = np.flatnonzero(vis)
    n_r = len(reach_rows)
    states_r = ext[reach_rows]
    Pi_sub = Pi_ext[reach_rows, :].tocsr()
    Pi_sub.sum_duplicates()
    Pi_sub.sort_indices()
    if np.any(~np.isfinite(Pi_sub.data)) or np.any(Pi_sub.data < 0.0):
        return float("inf"), {"U_best": float("inf"), "U_global": float("inf"), "U_row": float("inf"), "eval_ms": 1000.0 * (time.perf_counter() - t0)}
    if outward_higham_certify and np.any((Pi_sub.data > 0.0) & (Pi_sub.data < np.finfo(float).tiny)):
        return float("inf"), {"U_best": float("inf"), "U_global": float("inf"), "U_row": float("inf"), "eval_ms": 1000.0 * (time.perf_counter() - t0)}
    row_sums = np.asarray(Pi_sub.sum(axis=1)).ravel()
    if np.any(np.abs(row_sums - 1.0) > 1e-11):
        return float("inf"), {"U_best": float("inf"), "U_global": float("inf"), "U_row": float("inf"), "eval_ms": 1000.0 * (time.perf_counter() - t0)}
    Pi_sub.data /= np.repeat(row_sums, np.diff(Pi_sub.indptr))

    Pi_rr = Pi_sub[:, states_r].tocsr()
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
        return float("inf"), {"U_best": float("inf"), "U_global": float("inf"), "U_row": float("inf"), "eval_ms": 1000.0 * (time.perf_counter() - t0)}

    c_tab = _row_step_costs_from_table(tabular_table, states_r, Pi_sub, float(lam), outward_round=outward_higham_certify)
    if kg_row_table is not None:
        c_kg = _row_step_costs_from_table(kg_row_table, states_r, Pi_sub, float(lam), outward_round=outward_higham_certify)
        c_step_int = np.minimum(c_tab, c_kg)
    else:
        c_step_int = c_tab
    if not np.all(np.isfinite(c_step_int)):
        return float("inf"), {"U_best": float("inf"), "U_global": float("inf"), "U_row": float("inf"), "eval_ms": 1000.0 * (time.perf_counter() - t0)}

    Pi_off = Pi_rr.copy()
    Pi_off.setdiag(0.0)
    Pi_off.eliminate_zeros()
    pi_goal_mass = np.asarray(Pi_sub[:, gm].sum(axis=1)).ravel()
    diag_m = np.asarray(Pi_off.sum(axis=1)).ravel() + pi_goal_mass
    if np.any(diag_m <= 0.0):
        return float("inf"), {"U_best": float("inf"), "U_global": float("inf"), "U_row": float("inf"), "eval_ms": 1000.0 * (time.perf_counter() - t0)}

    Sys = (sp.diags(diag_m, format="csr") - Pi_off).tocsc()
    s0_loc = int(np.searchsorted(reach_rows, r_s0))
    e_s0 = np.zeros(n_r, dtype=float)
    e_s0[s0_loc] = 1.0

    try:
        lu = spla.splu(Sys)
        sol_vt = lu.solve(np.column_stack([c_step_int, np.ones(n_r, dtype=float)]))
        v_hat = np.maximum(sol_vt[:, 0], 0.0)
        t_hat = np.maximum(sol_vt[:, 1], 0.0)
        nu_hat = np.maximum(lu.solve(e_s0, trans="T"), 0.0) if (has_kg_cost or has_kg_trans) else None
    except Exception:
        return float("inf"), {"U_best": float("inf"), "U_global": float("inf"), "U_row": float("inf"), "eval_ms": 1000.0 * (time.perf_counter() - t0)}

    if (not np.all(np.isfinite(v_hat))) or (not np.all(np.isfinite(t_hat))):
        return float("inf"), {"U_best": float("inf"), "U_global": float("inf"), "U_row": float("inf"), "eval_ms": 1000.0 * (time.perf_counter() - t0)}

    deg_rr = np.diff(Pi_rr.indptr).astype(float)
    deg_full = np.diff(Pi_sub.indptr).astype(float)
    ops_t = deg_rr + 4.0 * deg_full + 12.0
    if np.any(ops_t * U_MACH_F64 >= 0.25):
        return float("inf"), {"U_best": float("inf"), "U_global": float("inf"), "U_row": float("inf"), "eval_ms": 1000.0 * (time.perf_counter() - t0)}
    rel_t_up = np.nextafter(1.0 / np.nextafter(1.0 - ops_t * U_MACH_F64, -np.inf), np.inf)
    sub_t = (deg_rr + 1.0) * ETA_SUB_F64
    Pt_hi = np.nextafter(np.nextafter(rel_t_up * np.asarray(Pi_rr @ t_hat).ravel(), float("inf")) + sub_t, float("inf"))
    kappa_lo = float(np.min(np.nextafter(t_hat - Pt_hi, -float("inf"))))
    if not np.isfinite(kappa_lo) or kappa_lo <= 0.0:
        return float("inf"), {"U_best": float("inf"), "U_global": float("inf"), "U_row": float("inf"), "eval_ms": 1000.0 * (time.perf_counter() - t0)}

    Pv_hi = np.nextafter(np.nextafter(rel_t_up * np.asarray(Pi_rr @ v_hat).ravel(), float("inf")) + sub_t, float("inf"))
    delta_v = max(0.0, float(np.max(np.nextafter(np.nextafter(c_step_int + Pv_hi, float("inf")) - v_hat, float("inf")))))
    shift_v_hi = 0.0 if delta_v == 0.0 else _up1(_up1(delta_v / kappa_lo) * float(t_hat[s0_loc]))
    u_row = _up1(float(phi_goal) + _up1(float(v_hat[s0_loc]) + shift_v_hi))
    if not np.isfinite(u_row):
        return float("inf"), {"U_best": float("inf"), "U_global": float("inf"), "U_row": float("inf"), "eval_ms": 1000.0 * (time.perf_counter() - t0)}

    if (not has_kg_cost) and (not has_kg_trans):
        return u_row, {"U_best": u_row, "U_global": u_row, "U_row": u_row, "eval_ms": 1000.0 * (time.perf_counter() - t0)}
    if nu_hat is None or (not np.all(np.isfinite(nu_hat))):
        return u_row, {"U_best": u_row, "U_global": float("inf"), "U_row": u_row, "eval_ms": 1000.0 * (time.perf_counter() - t0)}

    # Finding 10(d): Weight each incoming edge (u -> v) in Pi_rr_T @ nu_hat by source row u's normalization error!
    deg_c = np.diff(Pi_rr_T.indptr).astype(float)
    ops_col = deg_c + 12.0
    if np.any(ops_col * U_MACH_F64 >= 0.25):
        return u_row, {"U_best": u_row, "U_global": float("inf"), "U_row": u_row, "eval_ms": 1000.0 * (time.perf_counter() - t0)}
    rel_c_up = np.nextafter(1.0 / np.nextafter(1.0 - ops_col * U_MACH_F64, -np.inf), np.inf)
    rel_c_dn = np.maximum(0.0, np.nextafter(1.0 - ops_col * U_MACH_F64, -np.inf))
    src_norm_rel = (4.0 * deg_full + 8.0) * U_MACH_F64
    src_norm_pad_v = np.nextafter(rel_c_up * np.asarray(Pi_rr_T @ (src_norm_rel * nu_hat)).ravel(), float("inf"))
    sub_c = (deg_c + 1.0) * ETA_SUB_F64

    raw_PT_nu = np.asarray(Pi_rr_T @ nu_hat).ravel()
    PT_nu_hi = np.nextafter(np.nextafter(rel_c_up * raw_PT_nu, float("inf")) + src_norm_pad_v + sub_c, float("inf"))
    PT_nu_lo = np.maximum(0.0, np.nextafter(np.nextafter(rel_c_dn * raw_PT_nu, -float("inf")) - src_norm_pad_v - sub_c, -float("inf")))
    res_lo = np.nextafter(np.nextafter(nu_hat - PT_nu_hi, -float("inf")) - e_s0, -float("inf"))
    res_hi = np.nextafter(np.nextafter(nu_hat - PT_nu_lo, float("inf")) - e_s0, float("inf"))
    r_abs = np.maximum(np.abs(res_lo), np.abs(res_hi))
    dot_rt_hi = _up2(float(np.dot(r_abs, t_hat)) * (1.0 + (n_r + 8.0) * U_MACH_F64) + n_r * ETA_SUB_F64)
    delta_nu = _up2(dot_rt_hi / kappa_lo)
    max_step_cost = float(np.max(c_step_int))

    # 1) Global Coupled Cost Term
    if cost_cert is not None:
        q_global_hi = _coupled_cost_functional_hi(cost_cert, states_r, nu_hat, delta_nu)
    else:
        q_global_hi = _up2(float(np.dot(nu_hat, tabular_table.q_hi[states_r])) * (1.0 + (n_r + 8.0) * U_MACH_F64) + delta_nu * float(np.max(tabular_table.q_hi[states_r])))

    # Tabular per-state KL bound (valid on the shared delta_trans union event for B1 or any Track 2B non-O_1 rows!)
    tab_zero_q = RowKLConfidenceTable(
        n_states=tabular_table.n_states, delta=tabular_table.delta, alpha0=tabular_table.alpha0,
        max_degree_bound=tabular_table.max_degree_bound, known_observed_support=tabular_table.known_observed_support,
        intersect_clopper_pearson=tabular_table.intersect_clopper_pearson,
        P_hat_csr=tabular_table.P_hat_csr, P_lo_csr=tabular_table.P_lo_csr,
        visit_counts=tabular_table.visit_counts, kl_radii=tabular_table.kl_radii,
        kl_radii_hi=tabular_table.kl_radii_hi,
        q_lo=np.zeros(tabular_table.n_states), q_hi=np.zeros(tabular_table.n_states),
        offline_build_ms=0.0,
    )
    kl_tab_r = _row_step_costs_from_table(tab_zero_q, states_r, Pi_sub, float(lam), outward_round=outward_higham_certify)

    if not has_kg_trans:
        if not np.all(np.isfinite(kl_tab_r)):
            return u_row, {"U_best": u_row, "U_global": float("inf"), "U_row": u_row, "eval_ms": 1000.0 * (time.perf_counter() - t0)}
        kl_tot_hi = _up2(float(np.dot(nu_hat, kl_tab_r)) * (1.0 + (n_r + 8.0) * U_MACH_F64) + delta_nu * float(np.max(kl_tab_r)))
        u_glob_b1 = _up2(float(phi_goal) + _up1(q_global_hi + kl_tot_hi))
        u_best = min(u_row, u_glob_b1)
        return u_best, {"U_best": u_best, "U_global": u_glob_b1, "U_row": u_row, "eval_ms": 1000.0 * (time.perf_counter() - t0)}

    # 2) Global Coupled Transition KL Term on model_support_csr (`N(i)` in 2A, `O_1(i)` in 2B!)
    # Partition reachable rows into `coupled_mask` (where supp(Pi_r) <= supp(P_ref_sub[r]) and r_unobs_kl_hi < inf)
    # vs `~coupled_mask` (rare Track 2B rows touching Phase-2-only edges O_2 \ O_1, bounded by tabular kl_tab_r!).
    M_csr = trans_cert.model_support_csr
    et = trans_cert.edge_table
    sv_lo = trans_cert.sigma_min_LP_lo
    P_ref_sub = kg_row_table.P_hat_csr[states_r].tocsr()
    P_ref_sub.sort_indices()

    st_s = M_csr.indptr[states_r]
    deg_s = np.diff(M_csr.indptr)[states_r]
    starts_sub = np.r_[0, np.cumsum(deg_s[:-1], dtype=np.int64)] if n_r > 0 else np.zeros(0, dtype=np.int64)
    tot_edges_r = int(np.sum(deg_s))
    r_ids_sub = np.repeat(np.arange(n_r, dtype=np.int64), deg_s)
    local_offsets = np.arange(tot_edges_r, dtype=np.int64) - np.repeat(starts_sub, deg_s)
    e_slice = np.repeat(st_s, deg_s) + local_offsets

    s_cols_sub = M_csr.indices[e_slice].astype(np.int64)
    s_keys_sub = r_ids_sub * n_tot + s_cols_sub

    p_ref_e = np.zeros(tot_edges_r, dtype=float)
    ref_r = np.repeat(np.arange(n_r, dtype=np.int64), np.diff(P_ref_sub.indptr))
    ref_keys = ref_r * n_tot + P_ref_sub.indices.astype(np.int64)
    if len(ref_keys) > 0:
        locs_ref = np.searchsorted(s_keys_sub, ref_keys)
        if np.any(locs_ref >= tot_edges_r) or not np.array_equal(s_keys_sub[locs_ref], ref_keys):
            return u_row, {"U_best": u_row, "U_global": float("inf"), "U_row": u_row, "eval_ms": 1000.0 * (time.perf_counter() - t0)}
        p_ref_e[locs_ref] = P_ref_sub.data
    ref_sums = np.add.reduceat(p_ref_e, starts_sub)
    coupled_mask = ref_sums > 0.0
    if trans_cert.r_unobs_kl_hi is not None:
        coupled_mask = coupled_mask & np.isfinite(trans_cert.r_unobs_kl_hi[states_r])
    p_ref_e = np.where(coupled_mask[r_ids_sub], p_ref_e / np.maximum(ref_sums, 1e-300)[r_ids_sub], 0.0)

    pi_e = np.zeros(tot_edges_r, dtype=float)
    pi_r_idx = np.repeat(np.arange(n_r, dtype=np.int64), np.diff(Pi_sub.indptr))
    pos_pi = Pi_sub.data > 0.0
    pi_r_pos = pi_r_idx[pos_pi]
    pi_keys = pi_r_pos * n_tot + Pi_sub.indices[pos_pi].astype(np.int64)
    if len(s_keys_sub) > 0 and len(pi_keys) > 0:
        locs_pi = np.searchsorted(s_keys_sub, pi_keys)
        in_m_pi = (locs_pi < tot_edges_r) & (s_keys_sub[np.minimum(locs_pi, max(0, tot_edges_r - 1))] == pi_keys)
        if np.any(~in_m_pi):
            coupled_mask[np.unique(pi_r_pos[~in_m_pi])] = False
        valid_pi_m = in_m_pi & coupled_mask[pi_r_pos]
        if np.any(valid_pi_m):
            pi_e[locs_pi[valid_pi_m]] = Pi_sub.data[pos_pi][valid_pi_m]
    else:
        coupled_mask[:] = False

    bad_ref_zero = (pi_e > 0.0) & (p_ref_e <= 0.0)
    if np.any(bad_ref_zero):
        coupled_mask[np.unique(r_ids_sub[bad_ref_zero])] = False
    p_ref_e = np.where(coupled_mask[r_ids_sub], p_ref_e, 0.0)
    pi_e = np.where(coupled_mask[r_ids_sub], pi_e, 0.0)

    tab_fb_mask = ~coupled_mask
    if np.any(tab_fb_mask):
        if not np.all(np.isfinite(kl_tab_r[tab_fb_mask])):
            return u_row, {"U_best": u_row, "U_global": float("inf"), "U_row": u_row, "eval_ms": 1000.0 * (time.perf_counter() - t0)}
        tab_fb_kl_hi = _up2(float(np.dot(nu_hat[tab_fb_mask], kl_tab_r[tab_fb_mask])) * (1.0 + (n_r + 8.0) * U_MACH_F64))
    else:
        tab_fb_kl_hi = 0.0

    nu_coup = np.where(coupled_mask, nu_hat, 0.0)
    Phi_r = et.Phi_edges[e_slice]
    abs_Phi_r = np.abs(Phi_r)
    p_tot = et.p_total
    deg_s_f = deg_s.astype(float)

    # Exact theta_hat logit evaluation roundoff bound for p_{theta_hat}:
    l_hat_r = et.base_logits[e_slice] + (Phi_r @ trans_cert.theta_hat)
    l_err_r = ((p_tot + 4.0) * U_MACH_F64) * (abs_Phi_r @ np.abs(trans_cert.theta_hat)) + 4.0 * U_MACH_F64 * np.abs(l_hat_r) + p_tot * ETA_SUB_F64
    row_l_err = np.maximum.reduceat(l_err_r, starts_sub)

    # (2a) Outward-rounded nominal KL sum_{i in coupled} nu_hat_i D_KL(Pi_i || P_ref_i)
    act_pi = pi_e > 0.0
    kl_edge_hi = np.zeros(tot_edges_r, dtype=float)
    if np.any(act_pi):
        _, l_pi_hi = _log_enclosure(pi_e[act_pi])
        l_pr_lo, _ = _log_enclosure(p_ref_e[act_pi])
        # Include row-normalization & logit evaluation uncertainty of p_ref_e and pi_e:
        norm_pad_l = (4.0 * deg_s[r_ids_sub[act_pi]] + 12.0) * U_MACH_F64 + 2.0 * row_l_err[r_ids_sub[act_pi]]
        diff_l = np.nextafter(np.nextafter(l_pi_hi - l_pr_lo, float("inf")) + norm_pad_l, float("inf"))
        kl_edge_hi[act_pi] = np.where(
            diff_l >= 0.0,
            np.nextafter(np.nextafter(pi_e[act_pi], float("inf")) * diff_l, float("inf")),
            np.nextafter(np.nextafter(pi_e[act_pi], -float("inf")) * diff_l, float("inf")),
        )
    d_nom_r = np.maximum(
        0.0,
        np.nextafter(
            np.add.reduceat(kl_edge_hi, starts_sub)
            + (4.0 * deg_s + 8.0) * (U_MACH_F64 * np.add.reduceat(np.abs(kl_edge_hi), starts_sub) + ETA_SUB_F64),
            float("inf"),
        ),
    )
    nom_kl_hi = _up2(float(lam) * _up1(float(np.dot(nu_coup, d_nom_r)) * (1.0 + (n_r + 8.0) * U_MACH_F64)))

    # (2b) First-order coupled drift shift (`Closes Finding 10b & 10c`: row-sum roundoff + SVD residual whitening!)
    bar_phi_ref = np.add.reduceat(Phi_r * p_ref_e[:, None], starts_sub, axis=0)
    bar_phi_pi = np.add.reduceat(Phi_r * pi_e[:, None], starts_sub, axis=0)
    p_ref_rel_err = ((3.0 * deg_s_f + 12.0) * U_MACH_F64 + np.expm1(np.minimum(2.0 * row_l_err + 4.0 * U_MACH_F64, 1.0)))[:, None]
    err_bar_ref = p_ref_rel_err * np.add.reduceat(abs_Phi_r * p_ref_e[:, None], starts_sub, axis=0) + (deg_s_f[:, None] + 1.0) * ETA_SUB_F64
    err_bar_pi = ((3.0 * deg_s_f + 12.0) * U_MACH_F64)[:, None] * np.add.reduceat(abs_Phi_r * pi_e[:, None], starts_sub, axis=0) + (deg_s_f[:, None] + 1.0) * ETA_SUB_F64

    diff_phi = bar_phi_ref - bar_phi_pi
    g_nu = nu_coup @ diff_phi
    g_nu_err = (
        ((n_r + 16.0) * U_MACH_F64) * (nu_coup @ (np.abs(bar_phi_ref) + np.abs(bar_phi_pi)))
        + (nu_coup @ (err_bar_ref + err_bar_pi)) * (1.0 + (n_r + 8.0) * U_MACH_F64)
        + p_tot * ETA_SUB_F64
    )
    v_g, vg_solve_err = solve_whitened_with_residual_bound(trans_cert.L_P, g_nu, sv_lo)
    vg_norm_hi = _up2(float(np.linalg.norm(v_g)) + float(vg_solve_err[0]) + float(np.linalg.norm(g_nu_err)) / sv_lo)
    term1_kl_hi = _up2(float(lam) * _up1(trans_cert.ellipsoid_radius_R * vg_norm_hi))

    # (2c) Second-order coupled curvature remainder (`Closes Finding 10b & 10c`: forward-residual Weyl enclosure!)
    nu_edge = nu_coup[r_ids_sub]
    psi_up_r = np.ones(n_r, dtype=float)
    if trans_cert.delta_rows_hi is not None:
        psi_up_r = _psi_self_concordant_hi(trans_cert.delta_rows_hi[states_r])

    Phi_c_ref = Phi_r - bar_phi_ref[r_ids_sub]
    err_Phi_c_ref = U_MACH_F64 * abs_Phi_r + err_bar_ref[r_ids_sub] + U_MACH_F64 * np.abs(bar_phi_ref[r_ids_sub])
    p_ref_hi_e = np.minimum(1.0, p_ref_e * (1.0 + p_ref_rel_err[r_ids_sub, 0]) + ETA_SUB_F64)
    w_sc = np.sqrt(np.maximum(0.0, nu_edge * psi_up_r[r_ids_sub] * p_ref_hi_e))
    W_sc = Phi_c_ref * w_sc[:, None]
    S_sc = W_sc.T @ W_sc
    abs_W_sc = np.abs(W_sc)
    ew_sc_frob = float(np.linalg.norm(err_Phi_c_ref * w_sc[:, None], ord="fro"))
    w_sc_frob = float(np.linalg.norm(W_sc, ord="fro"))
    err_sc = (
        float(np.linalg.norm(abs_W_sc.T @ abs_W_sc, ord="fro")) * ((tot_edges_r + 24.0) * U_MACH_F64)
        + 2.0 * w_sc_frob * ew_sc_frob + ew_sc_frob * ew_sc_frob
    )

    act_sup = p_ref_e > 0.0
    deg_act = np.maximum(1.0, np.add.reduceat(act_sup.astype(float), starts_sub))
    mean_act = np.add.reduceat(Phi_r * act_sup[:, None], starts_sub, axis=0) / deg_act[:, None]
    err_mean_act = ((deg_act + 4.0) * U_MACH_F64)[:, None] * (np.add.reduceat(abs_Phi_r * act_sup[:, None], starts_sub, axis=0) / deg_act[:, None]) + ETA_SUB_F64
    Phi_c_bohn = np.where(act_sup[:, None], Phi_r - mean_act[r_ids_sub], 0.0)
    err_Phi_c_bohn = np.where(act_sup[:, None], U_MACH_F64 * abs_Phi_r + err_mean_act[r_ids_sub] + U_MACH_F64 * np.abs(mean_act[r_ids_sub]), 0.0)
    w_bohn = np.sqrt(0.5 * nu_edge)
    W_bohn = Phi_c_bohn * w_bohn[:, None]
    S_bohn = W_bohn.T @ W_bohn
    abs_W_b = np.abs(W_bohn)
    ew_b_frob = float(np.linalg.norm(err_Phi_c_bohn * w_bohn[:, None], ord="fro"))
    w_b_frob = float(np.linalg.norm(W_bohn, ord="fro"))
    err_bohn = (
        float(np.linalg.norm(abs_W_b.T @ abs_W_b, ord="fro")) * ((tot_edges_r + 24.0) * U_MACH_F64)
        + 2.0 * w_b_frob * ew_b_frob + ew_b_frob * ew_b_frob
    )

    L_P = trans_cert.L_P
    abs_LP = np.abs(L_P)

    def _whitened_lmax_hi(S_mat: np.ndarray, frob_err_S: float) -> float:
        if not np.all(np.isfinite(S_mat)):
            return float("inf")
        Y1 = la.solve_triangular(L_P, S_mat, lower=True)
        res1_pad = ((p_tot + 4.0) * U_MACH_F64) * float(la.norm(abs_LP @ np.abs(Y1), ord="fro")) + (p_tot * p_tot) * ETA_SUB_F64
        res1_frob = _up2(float(la.norm((L_P @ Y1) - S_mat, ord="fro")) + res1_pad)

        Y2 = la.solve_triangular(L_P, Y1.T, lower=True)
        res2_pad = ((p_tot + 4.0) * U_MACH_F64) * float(la.norm(abs_LP @ np.abs(Y2), ord="fro")) + (p_tot * p_tot) * ETA_SUB_F64
        res2_frob = _up2(float(la.norm((L_P @ Y2) - Y1.T, ord="fro")) + res2_pad)

        Y2_sym = 0.5 * (Y2 + Y2.T)
        asym_err = 0.5 * float(la.norm(Y2 - Y2.T, ord="fro"))
        vals_y, Q_y = la.eigh(Y2_sym)
        lmax_raw = max(0.0, float(vals_y[-1]))
        # Enclose symmetric eigensolve residual via Bauer-Fike / Weyl:
        eig_res = float(la.norm((Y2_sym @ Q_y) - (Q_y * vals_y[None, :]), ord="fro")) + ((2.0 * p_tot + 8.0) * U_MACH_F64) * float(la.norm(Y2_sym, ord="fro"))
        orth_res = float(la.norm((Q_y.T @ Q_y) - np.eye(p_tot), ord="fro"))
        eig_pad = _up2((eig_res + orth_res * lmax_raw) / max(0.5, 1.0 - orth_res))

        tot_w_err = _up2((frob_err_S + res1_frob) / (sv_lo * sv_lo) + res2_frob / sv_lo + asym_err + eig_pad)
        return _up2(lmax_raw + tot_w_err)

    lmax_nu_hi = min(_whitened_lmax_hi(S_sc, err_sc), _whitened_lmax_hi(S_bohn, err_bohn))
    term2_kl_hi = _up2(0.5 * float(lam) * _up1((trans_cert.ellipsoid_radius_R ** 2) * lmax_nu_hi))

    # (2d) Logit misspecification + Track 2B unobserved-mass penalty + tabular fallback rows + Higham occupancy pad
    sum_nu_coup_hi = _up2(float(np.sum(nu_coup)) * (1.0 + (n_r + 8.0) * U_MACH_F64))
    sum_nu_hi = _up2(float(np.sum(nu_hat)) * (1.0 + (n_r + 8.0) * U_MACH_F64))
    mis_kl_hi = _up2(float(lam) * (2.0 * trans_cert.eps_logit_inf) * sum_nu_coup_hi)
    if trans_cert.r_unobs_kl_hi is not None and np.any(coupled_mask & (trans_cert.r_unobs_kl_hi[states_r] > 0.0)):
        r_un_r = np.where(coupled_mask, trans_cert.r_unobs_kl_hi[states_r], 0.0)
        unobs_kl_hi = _up2(float(lam) * float(np.dot(nu_coup, r_un_r)) * (1.0 + (n_r + 8.0) * U_MACH_F64))
    else:
        unobs_kl_hi = 0.0

    nu_err_pad_hi = _up2(delta_nu * max_step_cost)
    u_global = _up2(
        float(phi_goal)
        + _up1(q_global_hi + _up1(nom_kl_hi + term1_kl_hi + term2_kl_hi + mis_kl_hi + unobs_kl_hi + tab_fb_kl_hi + nu_err_pad_hi))
    )
    u_best = min(u_row, u_global)
    return u_best, {
        "U_best": u_best,
        "U_global": u_global,
        "U_row": u_row,
        "q_global_hi": q_global_hi,
        "nom_kl_hi": nom_kl_hi,
        "term1_kl_hi": term1_kl_hi,
        "term2_kl_hi": term2_kl_hi,
        "mis_kl_hi": mis_kl_hi,
        "unobs_kl_hi": unobs_kl_hi,
        "sum_nu": sum_nu_hi,
        "delta_nu": delta_nu,
        "eval_ms": 1000.0 * (time.perf_counter() - t0),
    }


def _greedy_box_row_max_weights(
    deg_groups: dict,
    p_lo_data: np.ndarray,
    p_hi_data: np.ndarray,
    w_edges: np.ndarray,
    n_rows: int,
    n_edges: int,
    outward_round: bool = False,
    is_obs_edge: Optional[np.ndarray] = None,
    rho_unobs_r: Optional[np.ndarray] = None,
) -> Tuple[np.ndarray, np.ndarray]:
    """Exact Rado-Edmonds polymatroid solver & closed-form LP weak-dual outward verifier (`Closes Finding 05`!)
    for `max_{p_lo <= p <= p_hi, sum p == 1, sum_{u notin O_i} p_u <= rho_i} sum_j p_j w_j` (`w_j in [0, 1]`).
    - Primal (`outward_round=False`): fills sorted columns `c = 0 .. kd - 1` simultaneously tracking
      `rem_tot` and `rem_un` so multiple unobserved edges share `rho_i` cleanly (`0` artificial zeroing!).
    - Certified Upper Bound (`outward_round=True`): evaluates the exact non-negative LP weak dual
          `mu*(1 - sum ell) + nu*(rho - sum_U ell) + sum ell*w + sum (u - ell)*max(0, w - mu - nu*1_U)`
      with outward IEEE-754 rounding (`0` duality gap on all feasible rows, unconditionally sound for ANY `mu, nu >= 0`!).
    """
    row_sums_out = np.zeros(n_rows, dtype=float)
    p_opt_data = np.zeros(n_edges, dtype=float)
    has_unobs_cap = is_obs_edge is not None and rho_unobs_r is not None

    for kd, (r_kd, e_grid) in deg_groups.items():
        if kd == 1:
            e0 = e_grid[:, 0]
            p_opt_data[e0] = 1.0
            row_sums_out[r_kd] = np.minimum(1.0, np.nextafter(w_edges[e0], float("inf"))) if outward_round else w_edges[e0]
            continue

        lo_g = np.clip(p_lo_data[e_grid], 0.0, 1.0)
        hi_g = np.maximum(lo_g, np.clip(p_hi_data[e_grid], 0.0, 1.0))
        w_g = np.clip(w_edges[e_grid], 0.0, 1.0)

        order = np.argsort(-w_g, axis=1, kind="mergesort")
        lo_s = np.take_along_axis(lo_g, order, axis=1)
        hi_s = np.take_along_axis(hi_g, order, axis=1)
        w_s = np.take_along_axis(w_g, order, axis=1)
        cap_s = np.maximum(0.0, hi_s - lo_s)

        if has_unobs_cap:
            obs_s = np.take_along_axis(is_obs_edge[e_grid], order, axis=1)
            unobs_s = ~obs_s
            rho_vec = np.clip(rho_unobs_r[r_kd], 0.0, 1.0)
            rem_un = np.maximum(0.0, rho_vec - np.sum(np.where(unobs_s, lo_s, 0.0), axis=1))
        else:
            unobs_s = np.zeros_like(lo_s, dtype=bool)
            rho_vec = np.ones(len(r_kd), dtype=float)
            rem_un = np.ones(len(r_kd), dtype=float)

        rem_tot = np.maximum(0.0, 1.0 - np.sum(lo_s, axis=1))
        add_s = np.zeros_like(lo_s)

        for c in range(kd):
            cap_c = cap_s[:, c]
            if has_unobs_cap:
                u_c = unobs_s[:, c]
                allow_c = np.where(u_c, np.minimum(rem_tot, np.minimum(cap_c, rem_un)), np.minimum(rem_tot, cap_c))
                rem_un = np.where(u_c, np.maximum(0.0, rem_un - allow_c), rem_un)
            else:
                allow_c = np.minimum(rem_tot, cap_c)
            add_s[:, c] = allow_c
            rem_tot = np.maximum(0.0, rem_tot - allow_c)

        if not outward_round:
            p_s = lo_s + add_s
            # Off-event guard if total box+rho capacity < 1 (when GoF is manually disabled)
            p_s[:, 0] += rem_tot
            s_tot = np.sum(p_s, axis=1)
            p_s = np.where(s_tot[:, None] > 0.0, p_s / s_tot[:, None], 1.0 / kd)
            row_sums_out[r_kd] = np.sum(p_s * w_s, axis=1)
            inv_order = np.argsort(order, axis=1)
            p_opt_data[e_grid] = np.take_along_axis(p_s, inv_order, axis=1)
        else:
            # Extract optimal non-negative dual multipliers (mu >= 0, nu >= 0) from greedy polymatroid run:
            unsat = (cap_s > 0.0) & (add_s < cap_s - 1e-15)
            if has_unobs_cap:
                unobs_tight = rem_un <= 1e-14
                mu_any = np.amax(np.where(unsat, w_s, 0.0), axis=1)
                mu_obs = np.amax(np.where(unsat & (~unobs_s), w_s, 0.0), axis=1)
                mu_dual = np.where(rem_tot > 1e-14, w_s[:, 0], np.where(unobs_tight, mu_obs, mu_any))
                w_un_marg = np.amax(np.where(unsat & unobs_s, w_s, 0.0), axis=1)
                nu_dual = np.where((rem_tot <= 1e-14) & unobs_tight, np.maximum(0.0, w_un_marg - mu_dual), 0.0)
            else:
                mu_dual = np.where(rem_tot > 1e-14, w_s[:, 0], np.amax(np.where(unsat, w_s, 0.0), axis=1))
                nu_dual = np.zeros(len(r_kd), dtype=float)

            mu_dual = np.clip(mu_dual, 0.0, 1.0)
            nu_dual = np.clip(nu_dual, 0.0, 1.0)

            # Outward-rounded evaluation of LP weak dual (every term is non-negative!):
            sum_lo_dn = np.maximum(0.0, np.sum(lo_s, axis=1) * (1.0 - (kd + 4.0) * U_MACH_F64) - kd * ETA_SUB_F64)
            rem_1_hi = np.nextafter(np.maximum(0.0, 1.0 - sum_lo_dn), float("inf"))
            term_mu_hi = np.nextafter(mu_dual * rem_1_hi, float("inf"))

            if has_unobs_cap:
                sum_lo_u_dn = np.maximum(0.0, np.sum(np.where(unobs_s, lo_s, 0.0), axis=1) * (1.0 - (kd + 4.0) * U_MACH_F64) - kd * ETA_SUB_F64)
                rem_rho_hi = np.nextafter(np.maximum(0.0, rho_vec - sum_lo_u_dn), float("inf"))
                term_nu_hi = np.nextafter(nu_dual * rem_rho_hi, float("inf"))
            else:
                term_nu_hi = np.zeros(len(r_kd), dtype=float)

            base_dot_hi = np.nextafter(
                np.sum(lo_s * w_s, axis=1) * (1.0 + (2.0 * kd + 8.0) * U_MACH_F64) + kd * ETA_SUB_F64,
                float("inf"),
            )

            cap_hi = np.nextafter(np.maximum(0.0, hi_s - lo_s), float("inf"))
            thresh_lo = np.where(
                unobs_s,
                np.nextafter(mu_dual[:, None] + nu_dual[:, None], -float("inf")),
                mu_dual[:, None],
            )
            excess_w_hi = np.maximum(0.0, np.nextafter(w_s - thresh_lo, float("inf")))
            cap_dot_hi = np.nextafter(
                np.sum(cap_hi * excess_w_hi, axis=1) * (1.0 + (2.0 * kd + 8.0) * U_MACH_F64) + kd * ETA_SUB_F64,
                float("inf"),
            )

            dual_hi = np.nextafter(
                np.nextafter(term_mu_hi + term_nu_hi, float("inf")) + np.nextafter(base_dot_hi + cap_dot_hi, float("inf")),
                float("inf"),
            )
            row_sums_out[r_kd] = np.minimum(1.0, dual_hi)

    return row_sums_out, p_opt_data


def _weak_dual_row_kl_max_weights(
    obs_table: RowKLConfidenceTable,
    states_r: np.ndarray,
    rho_unobs_hi_r: np.ndarray,
    w_unobs_max_r: np.ndarray,
    V_cur: np.ndarray,
    v_min_r: np.ndarray,
    lam: float,
    outward_round: bool = False,
    n_eta_bisect: int = 16,
    n_mu_bisect: int = 16,
    return_primal_obs: bool = False,
):
    """Vectorized weak-Lagrangian-dual upper bound on `max_{p in RowKL cap CP} sum_{j in S_i} p_j w_j`
    for `w_j = exp(-(V_j - v_min_i) / lam) in [0, 1]`.
    """
    n_rows = len(states_r)
    if n_rows == 0:
        return np.zeros(0, dtype=float)
    P_sub = obs_table.P_hat_csr[states_r].tocsr()
    deg = np.diff(P_sub.indptr)
    r_vec = (obs_table.kl_radii_hi if outward_round else obs_table.kl_radii)[states_r]

    out = np.ones(n_rows, dtype=float)
    valid = (deg > 0) & np.isfinite(r_vec) & (r_vec >= 0.0)
    if not np.any(valid):
        return (out, None, None) if return_primal_obs else out

    v_idx = np.flatnonzero(valid)
    P_v = P_sub[v_idx].tocsr()
    deg_v = np.diff(P_v.indptr)
    starts = P_v.indptr[:-1]
    r_ids = np.repeat(np.arange(len(v_idx), dtype=np.int64), deg_v)
    ph = P_v.data / np.add.reduceat(P_v.data, starts)[r_ids]
    log_ph = np.log(np.maximum(ph, 1e-300))

    if obs_table.intersect_clopper_pearson and obs_table.P_lo_csr is not None:
        p_lo = np.clip(obs_table.P_lo_csr[states_r[v_idx]].tocsr().data, 0.0, 1.0)
    else:
        p_lo = np.zeros_like(ph)

    r_v = r_vec[v_idx]
    rho_hi = np.clip(rho_unobs_hi_r[v_idx], 0.0, 1.0)
    w_un = np.clip(w_unobs_max_r[v_idx], 0.0, 1.0)

    dv = V_cur[P_v.indices] - v_min_r[v_idx][r_ids]
    if outward_round:
        arg_lo = np.maximum(0.0, np.nextafter(np.nextafter(dv, -np.inf) / float(lam), -np.inf))
        w_e = np.where(np.isfinite(dv), np.minimum(1.0, np.nextafter(np.exp(-arg_lo) * (1.0 + 4.0 * U_MACH_F64), np.inf)), 0.0)
    else:
        w_e = np.where(np.isfinite(dv), np.exp(-np.maximum(dv, 0.0) / float(lam)), 0.0)

    dw = w_e - w_un[r_ids]
    max_dw = np.maximum.reduceat(dw, starts)
    min_mass_o = np.maximum(0.0, 1.0 - rho_hi)

    log_lo = np.full_like(p_lo, -np.inf)
    np.log(p_lo, where=p_lo > 0.0, out=log_lo)
    with np.errstate(invalid="ignore"):
        kl_floor = np.add.reduceat(np.where(p_lo > 0.0, ph * (log_ph - log_lo), np.inf), starts)
    floor_feas = kl_floor <= r_v
    zero_r = r_v <= 0.0
    max_deg_v = int(np.max(deg_v)) if len(deg_v) > 0 else 1

    def _solve_log_p_given_mu(mu_vec: np.ndarray) -> Tuple[np.ndarray, np.ndarray]:
        denom = np.maximum(mu_vec[r_ids] - dw, 1e-300)
        log_den = np.log(denom)
        target = np.add.reduceat(ph * log_den, starts) - r_v
        brk = log_lo - log_ph + log_den
        log_a = target.copy()
        for _ in range(max_deg_v):
            pinned = brk > log_a[r_ids]
            free_w = np.add.reduceat(np.where(pinned, 0.0, ph), starts)
            fixed = np.add.reduceat(np.where(pinned, ph * brk, 0.0), starts)
            nxt_a = np.divide(target - fixed, free_w, out=log_a.copy(), where=free_w > 0.0)
            if np.array_equal(pinned, brk > nxt_a[r_ids]):
                log_a = nxt_a
                break
            log_a = nxt_a
        log_p = np.minimum(0.0, np.where(floor_feas[r_ids], log_lo, np.maximum(log_lo, log_ph + log_a[r_ids] - log_den)))
        return log_p, np.exp(np.clip(log_a, -700.0, 50.0))

    mu_base_pos = np.maximum(max_dw, 0.0)
    d_lo = np.full(len(v_idx), 1e-13, dtype=float)
    d_hi = np.full(len(v_idx), 8.0, dtype=float)
    lp_lo, a_lo = _solve_log_p_given_mu(mu_base_pos + d_lo)
    mass_lo = np.add.reduceat(np.exp(lp_lo), starts)

    need_pos = (mass_lo > 1.0) & (~floor_feas) & (~zero_r)
    if np.any(need_pos):
        log_l = np.log(d_lo)
        log_h = np.log(d_hi)
        for _ in range(24):
            log_m = 0.5 * (log_l + log_h)
            lp_m, _ = _solve_log_p_given_mu(mu_base_pos + np.exp(log_m))
            over = np.add.reduceat(np.exp(lp_m), starts) > 1.0
            log_l = np.where(need_pos & over, log_m, log_l)
            log_h = np.where(need_pos & (~over), log_m, log_h)
        mu_pos = mu_base_pos + np.where(need_pos, np.exp(0.5 * (log_l + log_h)), d_lo)
    else:
        mu_pos = mu_base_pos + d_lo

    lp_0, a_0 = _solve_log_p_given_mu(np.zeros(len(v_idx), dtype=float))
    mass_0 = np.add.reduceat(np.exp(lp_0), starts)
    unobs_regime = (max_dw < 0.0) & (mass_0 <= 1.0) & (~floor_feas) & (~zero_r)
    need_neg = unobs_regime & (mass_0 < min_mass_o) & (min_mass_o > 0.0)
    mu_neg = np.zeros(len(v_idx), dtype=float)
    if np.any(need_neg):
        m_lo = max_dw + 1e-13
        m_hi = np.zeros(len(v_idx), dtype=float)
        for _ in range(24):
            m_mid = 0.5 * (m_lo + m_hi)
            lp_n, _ = _solve_log_p_given_mu(m_mid)
            over_n = np.add.reduceat(np.exp(lp_n), starts) > min_mass_o
            m_lo = np.where(need_neg & over_n, m_mid, m_lo)
            m_hi = np.where(need_neg & (~over_n), m_mid, m_hi)
        mu_neg = 0.5 * (m_lo + m_hi)

    mu_star = np.where(unobs_regime, np.where(need_neg, mu_neg, 0.0), mu_pos)
    _, a_star = _solve_log_p_given_mu(mu_star)
    eta_star = np.where(floor_feas | zero_r, 1e-12, np.maximum(a_star, 1e-12))
    _ = (lp_lo, a_lo, a_0, n_eta_bisect, n_mu_bisect)

    nu1 = np.maximum(mu_star, 0.0)
    nu2 = np.maximum(-mu_star, 0.0)
    eta_e = eta_star[r_ids]
    slope = w_e - w_un[r_ids] - mu_star[r_ids]
    p_opt = np.where(
        slope >= 0.0,
        1.0,
        np.clip((-eta_e * ph) / np.minimum(slope, -1e-300), np.maximum(p_lo, 1e-300), 1.0),
    )

    if not outward_round:
        edge_val = slope * p_opt - eta_e * ph * (log_ph - np.log(p_opt))
        dual_v = w_un + eta_star * r_v + nu1 - nu2 * min_mass_o + np.add.reduceat(edge_val, starts)
        out[v_idx] = np.maximum(0.0, dual_v)
    else:
        log_ph_lo, _ = _log_enclosure(ph)
        _, log_po_hi = _log_enclosure(p_opt)
        kl_diff_hi = np.nextafter(log_po_hi - log_ph_lo, np.inf)
        ep_prod = eta_e * ph
        term2_hi = np.nextafter(
            np.where(kl_diff_hi >= 0.0, np.nextafter(ep_prod, np.inf) * kl_diff_hi, np.nextafter(ep_prod, -np.inf) * kl_diff_hi),
            np.inf,
        )
        slope_hi = np.nextafter(np.nextafter(w_e - np.nextafter(w_un[r_ids], -np.inf), np.inf) - mu_star[r_ids], np.inf)
        term1_hi = np.nextafter(slope_hi * p_opt, np.inf)
        edge_hi = np.nextafter(term1_hi + term2_hi, np.inf)
        raw_sum = np.add.reduceat(edge_hi, starts)
        abs_sum = np.add.reduceat(np.abs(edge_hi), starts)
        sum_hi = np.nextafter(raw_sum + (4.0 * deg_v + 8.0) * (U_MACH_F64 * abs_sum + ETA_SUB_F64), np.inf)

        head_hi = np.nextafter(
            np.nextafter(w_un + np.nextafter(eta_star * r_v, np.inf), np.inf)
            + np.nextafter(nu1 - np.nextafter(nu2 * np.nextafter(1.0 - rho_hi, -np.inf), -np.inf), np.inf),
            np.inf,
        )
        eps_norm = (16.0 + 8.0 * deg_v) * U_MACH_F64
        dual_hi = np.nextafter(head_hi + sum_hi + 2.0 * eta_star * eps_norm * (1.0 + 2.0 * deg_v), np.inf)
        out[v_idx] = np.maximum(0.0, dual_hi)

    if return_primal_obs:
        s_po = np.add.reduceat(p_opt, starts)
        tgt_s = np.clip(s_po, min_mass_o, 1.0)
        p_norm_v = np.where(s_po[r_ids] > 0.0, p_opt * (tgt_s / np.maximum(s_po, 1e-300))[r_ids], ph * tgt_s[r_ids])
        return out, (v_idx, P_v, p_norm_v, np.maximum(0.0, 1.0 - tgt_s))
    return out


def _doob_equilibrated_policy_value_in_v_space(
    P_sel_ext: sp.csr_matrix,
    q_lo_ext: np.ndarray,
    gm: np.ndarray,
    ext_idx: np.ndarray,
    lam: float,
) -> np.ndarray:
    """Solves `(I - diag(exp(-q_lo / lam)) P_{ext, ext}) z = diag(exp(-q_lo / lam)) P_{ext, G} 1`
    directly in `V`-space (`V = lam * (ell - log u)`) via shortest-path Doob `h`-equilibration.
    """
    n_ext = len(ext_idx)
    if n_ext == 0:
        return np.zeros(0, dtype=float)
    gam_hi = np.exp(-q_lo_ext / float(lam))
    M_all = sp.diags(gam_hi) @ P_sel_ext
    M_xx = M_all[:, ext_idx].tocoo()
    b_g = np.asarray(M_all[:, gm].sum(axis=1)).ravel()

    src = np.flatnonzero(b_g > 0.0)
    if len(src) == 0:
        return np.full(n_ext, float("inf"), dtype=float)

    pos_m = M_xx.data > 0.0
    r_m = M_xx.col[pos_m].astype(np.int64)
    c_m = M_xx.row[pos_m].astype(np.int64)
    w_m = np.maximum(-np.log(M_xx.data[pos_m]), 1e-14)
    r_s = np.full(len(src), n_ext, dtype=np.int64)
    c_s = src.astype(np.int64)
    w_s = np.maximum(-np.log(b_g[src]), 1e-14)

    G_rev = sp.csr_matrix(
        (np.concatenate([w_m, w_s]), (np.concatenate([r_m, r_s]), np.concatenate([c_m, c_s]))),
        shape=(n_ext + 1, n_ext + 1),
    )
    ell = cs_dijkstra(G_rev, directed=True, indices=n_ext)[:n_ext]
    fin = np.flatnonzero(np.isfinite(ell))
    V_out = np.full(n_ext, float("inf"), dtype=float)
    if len(fin) == 0:
        return V_out

    ell_f = ell[fin]
    M_ff = M_all[fin, :][:, ext_idx[fin]].tocoo()
    pos_f = M_ff.data > 0.0
    rf = M_ff.row[pos_f]
    cf = M_ff.col[pos_f]
    log_arg = np.log(M_ff.data[pos_f]) - ell_f[cf] + ell_f[rf]
    keep = log_arg > -700.0
    M_tilde = sp.csr_matrix(
        (np.exp(np.minimum(log_arg[keep], 1.0)), (rf[keep], cf[keep])),
        shape=(len(fin), len(fin)),
    )
    b_f = b_g[fin]
    b_tilde = np.zeros(len(fin), dtype=float)
    pos_b = b_f > 0.0
    log_b = np.log(b_f[pos_b]) + ell_f[pos_b]
    b_tilde[pos_b] = np.where(log_b > -700.0, np.exp(np.minimum(log_b, 1.0)), 0.0)

    Sys = (sp.eye(len(fin), format="csr") - M_tilde).tocsc()
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            u_sol = spla.spsolve(Sys, b_tilde)
    except Exception:
        u_sol = np.ones(len(fin), dtype=float)

    if not np.all(np.isfinite(u_sol)) or np.any(u_sol <= 0.0):
        u_sol = np.maximum(b_tilde, 1e-12)
        for _ in range(40):
            u_sol = np.asarray(M_tilde @ u_sol).ravel() + b_tilde
    else:
        for _ in range(2):
            u_sol = np.asarray(M_tilde @ u_sol).ravel() + b_tilde

    V_out[fin] = np.maximum(0.0, float(lam) * (ell_f - np.log(np.maximum(u_sol, 1e-300))))
    return V_out


def solve_multistep_optimistic_lower_bound(
    support_csr: sp.csr_matrix,
    P_lo_csr: sp.csr_matrix,
    P_hi_csr: sp.csr_matrix,
    q_lo: np.ndarray,
    q_min: float,
    lam: float,
    goal_mask: np.ndarray,
    s0: int,
    phi_goal: float = 0.0,
    obs_row_kl_table: Optional[RowKLConfidenceTable] = None,
    obs_support_csr: Optional[sp.csr_matrix] = None,
    rho_unobs_hi: Optional[np.ndarray] = None,
    howard_iters: int = 20,
    bellman_polish_iters: int = 12,
) -> Tuple[float, dict]:
    """Computes & outward-Higham-certifies the true multi-step non-teleporting optimistic lower bound
    `L_KG(s0; G) <= V^*(s0; G)` (`Closes Findings 05, 07, 09`!).
    """
    t0 = time.perf_counter()
    gm = np.asarray(goal_mask, dtype=bool)
    N = len(gm)
    if not (0 <= s0 < N) or not math.isfinite(lam) or lam <= 0.0 or not math.isfinite(q_min) or q_min <= 0.0 or not math.isfinite(phi_goal):
        return -float("inf"), {"status": "invalid_inputs", "eval_ms": 1000.0 * (time.perf_counter() - t0)}
    if support_csr.shape != (N, N) or P_lo_csr.shape != (N, N) or P_hi_csr.shape != (N, N):
        raise ValueError(f"CSR shape mismatch: expected ({N}, {N}), got {support_csr.shape}, {P_lo_csr.shape}, {P_hi_csr.shape}")
    if bool(gm[s0]):
        return float(phi_goal), {"status": "goal_at_start", "eps_fl": 0.0, "eta_max": 0.0, "eval_ms": 1000.0 * (time.perf_counter() - t0)}

    S_csr = support_csr.tocsr().copy()
    S_csr.sum_duplicates()
    if np.any(~np.isfinite(S_csr.data)) or np.any(S_csr.data < 0.0):
        raise ValueError("support_csr must have finite non-negative entries.")
    S_csr.eliminate_zeros()
    S_csr.sort_indices()

    reach_mask = backward_reachable_mask(S_csr, gm)
    if not bool(reach_mask[s0]):
        lo_triv = _dn1(float(phi_goal) + float(q_lo[s0]))
        return lo_triv, {"status": "s0_unreachable_on_support", "eps_fl": 0.0, "eta_max": 0.0, "eval_ms": 1000.0 * (time.perf_counter() - t0)}

    ext_r = np.flatnonzero((~gm) & reach_mask)
    n_ext = len(ext_r)
    S_ext = S_csr[ext_r].tocsr()
    P_lo_ext = P_lo_csr[ext_r].tocsr()
    P_hi_ext = P_hi_csr[ext_r].tocsr()
    P_lo_ext.sort_indices()
    P_hi_ext.sort_indices()

    if (np.array_equal(S_ext.indptr, P_lo_ext.indptr) and np.array_equal(S_ext.indices, P_lo_ext.indices)
            and np.array_equal(S_ext.indptr, P_hi_ext.indptr) and np.array_equal(S_ext.indices, P_hi_ext.indices)):
        lo_dat = P_lo_ext.data.copy()
        hi_dat = P_hi_ext.data.copy()
    else:
        # Align P_lo_ext and P_hi_ext onto S_ext with strict subset verification (Finding 09!)
        s_deg = np.diff(S_ext.indptr)
        s_rows = np.repeat(np.arange(n_ext, dtype=np.int64), s_deg)
        s_keys = s_rows * N + S_ext.indices.astype(np.int64)

        def _align_rect(M_rect: sp.csr_matrix, label: str) -> np.ndarray:
            M_c = M_rect.tocsr().copy()
            M_c.sum_duplicates()
            if np.any(~np.isfinite(M_c.data)) or np.any(M_c.data < 0.0):
                raise ValueError(f"{label} must have finite non-negative entries.")
            M_c.eliminate_zeros()
            M_c.sort_indices()
            out_d = np.zeros(S_ext.nnz, dtype=float)
            if M_c.nnz == 0:
                return out_d
            m_deg = np.diff(M_c.indptr)
            m_rows = np.repeat(np.arange(n_ext, dtype=np.int64), m_deg)
            m_keys = m_rows * N + M_c.indices.astype(np.int64)
            locs = np.searchsorted(s_keys, m_keys)
            if np.any(locs >= len(s_keys)) or not np.array_equal(s_keys[locs], m_keys):
                raise ValueError(f"{label} contains nonzero entries outside support_csr!")
            out_d[locs] = M_c.data
            return out_d

        lo_dat = _align_rect(P_lo_ext, "P_lo_csr")
        hi_dat = _align_rect(P_hi_ext, "P_hi_csr")

    if np.any(~np.isfinite(lo_dat)) or np.any(~np.isfinite(hi_dat)) or np.any(lo_dat < 0.0) or np.any(hi_dat < 0.0) or np.any(lo_dat > hi_dat + 1e-12):
        raise ValueError("Aligned P_lo_csr / P_hi_csr entries violate 0 <= P_lo <= P_hi.")

    deg = np.diff(S_ext.indptr)
    starts = S_ext.indptr[:-1]
    row_ids = np.repeat(np.arange(n_ext, dtype=np.int64), deg)
    cols = S_ext.indices

    deg_groups = {}
    for kd in np.unique(deg):
        rk = np.flatnonzero(deg == kd)
        eg = starts[rk][:, None] + np.arange(kd, dtype=np.int64)[None, :]
        deg_groups[int(kd)] = (rk, eg)

    use_kl_dual = obs_row_kl_table is not None
    ref_obs_csr = obs_row_kl_table.P_hat_csr if use_kl_dual else obs_support_csr
    if ref_obs_csr is not None and (use_kl_dual or (rho_unobs_hi is not None and np.any(np.asarray(rho_unobs_hi)[ext_r] < 1.0))):
        T_obs_ext = ref_obs_csr[ext_r].tocsr()
        T_obs_ext.sort_indices()
        s_keys = row_ids * N + cols.astype(np.int64)
        o_r = np.repeat(np.arange(n_ext, dtype=np.int64), np.diff(T_obs_ext.indptr))
        o_keys = o_r * N + T_obs_ext.indices.astype(np.int64)
        is_obs_edge = np.zeros(len(cols), dtype=bool)
        if len(o_keys) > 0:
            locs = np.searchsorted(s_keys, o_keys)
            valid_l = (locs < len(s_keys)) & (s_keys[np.minimum(locs, len(s_keys) - 1)] == o_keys)
            is_obs_edge[locs[valid_l]] = True
        rho_r = np.zeros(n_ext, dtype=float) if rho_unobs_hi is None else np.asarray(rho_unobs_hi, dtype=float)[ext_r]
    else:
        is_obs_edge = None
        rho_r = None

    V = np.full(N, float("inf"), dtype=float)
    V[gm] = 0.0
    dists_bfs = shortest_path(S_csr.T, directed=True, unweighted=True, indices=np.flatnonzero(gm))
    min_hops = np.min(dists_bfs, axis=0) if dists_bfs.ndim == 2 else dists_bfs
    V[ext_r] = np.maximum(q_lo[ext_r], min_hops[ext_r] * float(q_min))
    q_lo_r = np.maximum(float(q_min), np.asarray(q_lo, dtype=float)[ext_r])

    s0_loc = int(np.searchsorted(ext_r, s0))
    gam_r = np.exp(-q_lo_r / float(lam))
    z_full = np.zeros(N, dtype=float)
    z_full[gm] = 1.0
    z_full[ext_r] = np.exp(-np.minimum(V[ext_r] / float(lam), 700.0))

    n_howard = min(int(howard_iters), 5) if n_ext >= 2500 else min(int(howard_iters), 12)
    for _ in range(n_howard):
        V[ext_r] = np.where(z_full[ext_r] > 1e-300, -float(lam) * np.log(np.minimum(z_full[ext_r], 1.0)), V[ext_r])
        v_nb = V[cols]
        v_min = np.minimum.reduceat(v_nb, starts)
        w_e = np.where(np.isfinite(v_nb), np.exp(-np.maximum(0.0, v_nb - v_min[row_ids]) / float(lam)), 0.0)
        s_box, p_opt_dat = _greedy_box_row_max_weights(
            deg_groups, lo_dat, hi_dat, w_e, n_ext, len(cols),
            outward_round=False, is_obs_edge=is_obs_edge, rho_unobs_r=rho_r,
        )
        if use_kl_dual:
            w_unobs_e = np.where(~is_obs_edge, w_e, -1.0)
            w_un_max = np.maximum(0.0, np.maximum.reduceat(w_unobs_e, starts))
            s_kl, prim_info = _weak_dual_row_kl_max_weights(
                obs_row_kl_table, ext_r, rho_r, w_un_max, V, v_min, float(lam),
                outward_round=False, return_primal_obs=True,
            )
            if prim_info is not None:
                v_idx, P_v, p_norm_v, rem_unobs_v = prim_info
                use_kl_r = np.zeros(n_ext, dtype=bool)
                use_kl_r[v_idx] = s_kl[v_idx] < s_box[v_idx]
                if np.any(use_kl_r):
                    p_kl_dat = p_opt_dat.copy()
                    p_kl_dat[use_kl_r[row_ids]] = 0.0
                    v_r_ids = v_idx[np.repeat(np.arange(len(v_idx), dtype=np.int64), np.diff(P_v.indptr))]
                    keep_o = use_kl_r[v_r_ids]
                    if np.any(keep_o):
                        keys_kl = v_r_ids[keep_o] * N + P_v.indices[keep_o].astype(np.int64)
                        locs_kl = np.searchsorted(s_keys, keys_kl)
                        p_kl_dat[locs_kl] = p_norm_v[keep_o]
                    for rv_local, r_glob in enumerate(v_idx):
                        if use_kl_r[r_glob] and rem_unobs_v[rv_local] > 0.0:
                            st_i, en_i = S_ext.indptr[r_glob], S_ext.indptr[r_glob + 1]
                            un_sub = np.flatnonzero(~is_obs_edge[st_i:en_i])
                            if len(un_sub) > 0:
                                best_u = st_i + int(un_sub[int(np.argmax(w_e[st_i + un_sub]))])
                                p_kl_dat[best_u] += float(rem_unobs_v[rv_local])
                            else:
                                p_kl_dat[st_i:en_i] /= max(float(np.sum(p_kl_dat[st_i:en_i])), 1e-300)
                    p_opt_dat = p_kl_dat

        P_sel = sp.csr_matrix((p_opt_dat, cols.copy(), S_ext.indptr.copy()), shape=(n_ext, N))
        M_all = sp.diags(gam_r) @ P_sel
        M_xx = M_all[:, ext_r]
        b_g = np.asarray(M_all[:, gm].sum(axis=1)).ravel()
        Sys_z = (sp.eye(n_ext, format="csr") - M_xx).tocsc()
        try:
            z_nxt = np.clip(spla.spsolve(Sys_z, b_g), 0.0, 1.0)
        except Exception:
            z_nxt = None

        if z_nxt is not None and float(z_nxt[s0_loc]) > 1e-200:
            chg_z = float(np.max(np.abs(z_nxt - z_full[ext_r])))
            z_full[ext_r] = z_nxt
            V[ext_r] = np.where(z_nxt > 1e-300, -float(lam) * np.log(np.maximum(z_nxt, 1e-300)), float("inf"))
            if chg_z < 1e-11:
                break
        else:
            V_nxt_r = _doob_equilibrated_policy_value_in_v_space(P_sel, q_lo_r, gm, ext_r, float(lam))
            chg = float(np.max(np.abs(V_nxt_r - V[ext_r])))
            V[ext_r] = V_nxt_r
            z_full[ext_r] = np.exp(-np.minimum(V_nxt_r / float(lam), 700.0))
            if chg < 1e-10:
                break

    for _ in range(int(min(bellman_polish_iters, 4))):
        z_nb = z_full[cols]
        s_box_z, _ = _greedy_box_row_max_weights(
            deg_groups, lo_dat, hi_dat, z_nb, n_ext, len(cols),
            outward_round=False, is_obs_edge=is_obs_edge, rho_unobs_r=rho_r,
        )
        if use_kl_dual:
            V_z = np.where(z_full > 0.0, -float(lam) * np.log(np.maximum(z_full, 1e-300)), float("inf"))
            V_z[gm] = 0.0
            z_un_e = np.where(~is_obs_edge, z_nb, 0.0)
            z_un_max = np.maximum.reduceat(z_un_e, starts)
            s_kl_z = _weak_dual_row_kl_max_weights(
                obs_row_kl_table, ext_r, rho_r, z_un_max, V_z, np.zeros(n_ext, dtype=float), float(lam), outward_round=False
            )
            s_z = np.minimum(s_box_z, s_kl_z)
        else:
            s_z = s_box_z
        z_cand = np.clip(gam_r * s_z, 0.0, 1.0)
        chg_p = float(np.max(np.abs(z_cand - z_full[ext_r])))
        z_full[ext_r] = z_cand
        if chg_p < 1e-14:
            break

    # Phase C1: Primary Outward-Rounded IEEE-754 z-Space Cole-Hopf Supersolution Certification (`Closes Finding 07`!)
    lo_z_cert = -float("inf")
    delta_z = float("inf")
    if float(z_full[ext_r[s0_loc]]) > 1e-200:
        arg_q_dn = np.maximum(0.0, np.nextafter(q_lo_r / float(lam), -float("inf")))
        gam_hi_cert = np.minimum(1.0, np.nextafter(np.exp(-arg_q_dn) * (1.0 + 4.0 * U_MACH_F64), float("inf")))
        x_min_dn = _dn1(float(q_min) / float(lam))
        margin_lo = _dn2((-math.expm1(-x_min_dn)) * (1.0 - 4.0 * U_MACH_F64)) if x_min_dn > 0.0 else 0.0

        if margin_lo > 0.0:
            z_nb = z_full[cols]
            sz_box_hi, _ = _greedy_box_row_max_weights(
                deg_groups, lo_dat, hi_dat, z_nb, n_ext, len(cols),
                outward_round=True, is_obs_edge=is_obs_edge, rho_unobs_r=rho_r,
            )
            if use_kl_dual:
                _, log_z_hi = _log_enclosure(np.maximum(z_full, ETA_SUB_F64))
                V_z_lo = np.where(z_full > 0.0, np.maximum(0.0, np.nextafter(-float(lam) * log_z_hi, -float("inf"))), float("inf"))
                V_z_lo[gm] = 0.0
                z_un_hi = np.maximum.reduceat(np.where(~is_obs_edge, z_nb, 0.0), starts)
                sz_kl_hi = _weak_dual_row_kl_max_weights(
                    obs_row_kl_table, ext_r, rho_r, z_un_hi, V_z_lo, np.zeros(n_ext, dtype=float), float(lam), outward_round=True
                )
                sz_tot_hi = np.minimum(sz_box_hi, sz_kl_hi)
            else:
                sz_tot_hi = sz_box_hi

            Tz_hi = np.nextafter(gam_hi_cert * sz_tot_hi, float("inf"))
            delta_z = max(0.0, float(np.max(np.nextafter(Tz_hi - z_full[ext_r], float("inf")))))
            shift_z_hi = 0.0 if delta_z == 0.0 else _up2(delta_z / margin_lo)
            z_cert_s0 = min(1.0, float(z_full[ext_r[s0_loc]]) if shift_z_hi == 0.0 else _up1(float(z_full[ext_r[s0_loc]]) + shift_z_hi))
            if z_cert_s0 >= 1.0:
                lo_z_cert = float(phi_goal)
            elif z_cert_s0 > 0.0:
                # Finding 07 Fix: use UPPER log endpoint log_zc_hi >= log(z_cert_s0) so -log_zc_hi <= -log(z_cert_s0)!
                _, log_zc_hi = _log_enclosure(np.array([z_cert_s0], dtype=float))
                neg_log_dn = max(0.0, -float(log_zc_hi[0]))
                v_z_lo = 0.0 if neg_log_dn == 0.0 else _dn1(float(lam) * neg_log_dn)
                lo_z_cert = float(phi_goal) if v_z_lo == 0.0 else _dn1(float(phi_goal) + v_z_lo)

    if math.isfinite(lo_z_cert) and lo_z_cert > -float("inf"):
        return lo_z_cert, {
            "status": "certified_multistep_z_supersolution",
            "delta_z": delta_z,
            "eps_fl": 0.0,
            "eta_max": delta_z,
            "n_active_states": n_ext,
            "eval_ms": 1000.0 * (time.perf_counter() - t0),
        }

    # Phase C2: Fallback V-Space Jensen/Holder Verification (if z[s0] <= 1e-200 under extreme horizon)
    V[ext_r] = np.where(z_full[ext_r] > 1e-300, -float(lam) * np.log(np.maximum(z_full[ext_r], 1e-300)), V[ext_r])
    v_nb = V[cols]
    v_min = np.minimum.reduceat(v_nb, starts)
    dv_dn = np.maximum(0.0, np.nextafter(v_nb - v_min[row_ids], -np.inf))
    arg_dn = np.where(np.isfinite(dv_dn), np.maximum(0.0, np.nextafter(dv_dn / float(lam), -np.inf)), float("inf"))
    w_hi = np.where(np.isfinite(arg_dn), np.minimum(1.0, np.nextafter(np.exp(-arg_dn) * (1.0 + 4.0 * U_MACH_F64), np.inf)), 0.0)

    s_box_hi, _ = _greedy_box_row_max_weights(
        deg_groups, lo_dat, hi_dat, w_hi, n_ext, len(cols),
        outward_round=True, is_obs_edge=is_obs_edge, rho_unobs_r=rho_r,
    )
    if use_kl_dual:
        w_unobs_hi = np.where(~is_obs_edge, w_hi, 0.0)
        w_un_max_hi = np.maximum.reduceat(w_unobs_hi, starts)
        s_kl_hi = _weak_dual_row_kl_max_weights(
            obs_row_kl_table, ext_r, rho_r, w_un_max_hi, V, v_min, float(lam), outward_round=True
        )
        s_tot_hi = np.minimum(s_box_hi, s_kl_hi)
    else:
        s_tot_hi = s_box_hi

    if np.any(s_tot_hi <= 0.0) or np.any(~np.isfinite(s_tot_hi)):
        return -float("inf"), {"status": "nonpositive_optimistic_weight", "eval_ms": 1000.0 * (time.perf_counter() - t0)}

    _, log_s_hi = _log_enclosure(s_tot_hi)
    lam_log_hi = np.nextafter(float(lam) * log_s_hi, np.inf)
    B_opt_lo = np.nextafter(q_lo_r + np.nextafter(v_min - lam_log_hi, -np.inf), -np.inf)
    defects_hi = np.nextafter(V[ext_r] - B_opt_lo, np.inf)
    eta_max = max(0.0, float(np.max(defects_hi)))
    eps_fl = 0.0 if eta_max == 0.0 else _up2(eta_max / float(q_min))

    if not math.isfinite(eps_fl) or eps_fl >= 0.5:
        return -float("inf"), {
            "status": "jensen_contraction_margin_exceeded",
            "eta_max": eta_max,
            "eps_fl": eps_fl,
            "eval_ms": 1000.0 * (time.perf_counter() - t0),
        }

    scale_lo = 1.0 if eps_fl == 0.0 else _dn1(1.0 - eps_fl)
    v_cert_s0 = _dn1(scale_lo * float(V[ext_r[s0_loc]]))
    lo_cert = _dn1(float(phi_goal) + v_cert_s0)

    return lo_cert, {
        "status": "certified_multistep_v_space",
        "eta_max": eta_max,
        "eps_fl": eps_fl,
        "n_active_states": n_ext,
        "eval_ms": 1000.0 * (time.perf_counter() - t0),
    }


def _synthesize_clean_mmatrix_policy(
    P_policy_csr: sp.csr_matrix,
    q_vec: np.ndarray,
    lam: float,
    goal_mask: np.ndarray,
    s0: int,
) -> Tuple[Optional[sp.csr_matrix], Optional[np.ndarray], sp.csr_matrix]:
    """Synthesizes a proper full-resolution Cole-Hopf policy from `M = diag(exp(-q / lam)) @ P_policy`
    without negative-entry clipping (`Closes Finding 11`!):
      1. Solves `(I - M_{rr}) z_r = b_g` directly on backward-reachable exterior states `ext_r`;
      2. If `z_r` is strictly positive (`> 1e-250`) and finite everywhere, applies 2 monotone Bellman
         refinement sweeps `z_r = M_{rr} z_r + b_g` and constructs `Pi_csr`;
      3. Otherwise solves in `V`-space via Doob `h`-equilibration (`V_r >= 0` everywhere) and forms
         `pi_{ij} propto P_{ij} exp(-(q_i + V_j) / lam)` directly in log-space (`ZERO` zero-clipping!).
    """
    gm = np.asarray(goal_mask, dtype=bool)
    N = len(gm)
    q_arr = np.asarray(q_vec, dtype=float)
    gam = np.exp(-q_arr / float(lam))
    M_mat = (sp.diags(gam) @ P_policy_csr).tocsr()
    M_mat.sum_duplicates()
    M_mat.sort_indices()
    if bool(gm[s0]):
        return None, None, M_mat
    reach_all = backward_reachable_mask(M_mat, gm)
    if not bool(reach_all[s0]):
        return None, None, M_mat

    ext = np.flatnonzero(~gm)
    ext_r = np.flatnonzero((~gm) & reach_all)
    M_sub = M_mat[ext_r]
    M_rr = M_sub[:, ext_r].tocsr()
    b_g = np.asarray(M_sub[:, gm].sum(axis=1)).ravel()
    Sys = (sp.eye(len(ext_r), format="csr") - M_rr).tocsc()

    z_ok = False
    z_r = None
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            z_sol = spla.spsolve(Sys, b_g)
        if np.all(np.isfinite(z_sol)) and np.all(z_sol > 1e-200):
            z_r = np.minimum(1.0, z_sol)
            for _ in range(3):
                z_r = np.minimum(1.0, np.asarray(M_rr @ z_r).ravel() + b_g)
            rhs_chk = np.asarray(M_rr @ z_r).ravel() + b_g
            rel_res = float(np.max(np.abs(rhs_chk - z_r) / np.maximum(z_r, 1e-300)))
            z_ok = bool(np.all(z_r > 0.0) and math.isfinite(rel_res) and rel_res <= 1e-6)
    except Exception:
        z_ok = False

    if z_ok and z_r is not None:
        z_sub = np.zeros(N, dtype=float)
        z_sub[gm] = 1.0
        z_sub[ext_r] = z_r
        Pi_csr = build_log_scaled_policy_csr(M_mat, z_sub, gm)
        return Pi_csr, z_sub, M_mat

    # Underflow-free & path-multiplicity-free V-space Cole-Hopf Newton/Howard Policy Iteration fallback!
    P_sub_r = P_policy_csr[ext_r].tocsr()
    P_sub_r.sum_duplicates()
    P_sub_r.eliminate_zeros()
    P_sub_r.sort_indices()
    s_p = np.asarray(P_sub_r.sum(axis=1)).ravel()
    V_r = _doob_equilibrated_policy_value_in_v_space(P_sub_r, q_arr[ext_r], gm, ext_r, float(lam))
    V_full = np.full(N, float("inf"), dtype=float)
    V_full[gm] = 0.0
    V_full[ext_r] = V_r

    if np.all(s_p > 0.0) and np.all(np.isfinite(V_r)):
        P_bar_r = (sp.diags(1.0 / s_p) @ P_sub_r).tocsr()
        q_eff_r = np.maximum(0.0, q_arr[ext_r] - float(lam) * np.log(s_p))
        starts_p = P_bar_r.indptr[:-1]
        r_ids_p = np.repeat(np.arange(len(ext_r), dtype=np.int64), np.diff(P_bar_r.indptr))
        log_p_bar = np.log(np.maximum(P_bar_r.data, 1e-300))
        for _ in range(10):
            v_nb_p = V_full[P_bar_r.indices]
            lw = np.where(np.isfinite(v_nb_p), log_p_bar - (v_nb_p / float(lam)), -float("inf"))
            mx_lw = np.maximum.reduceat(lw, starts_p)
            ew = np.where(np.isfinite(lw) & np.isfinite(mx_lw[r_ids_p]), np.exp(np.maximum(-745.0, lw - mx_lw[r_ids_p])), 0.0)
            sum_ew = np.add.reduceat(ew, starts_p)
            if np.any(sum_ew <= 0.0):
                break
            pi_r_dat = ew / sum_ew[r_ids_p]
            kl_r_e = np.where(pi_r_dat > 0.0, pi_r_dat * (np.log(np.maximum(pi_r_dat, 1e-300)) - log_p_bar), 0.0)
            c_r_vec = q_eff_r + float(lam) * np.maximum(0.0, np.add.reduceat(kl_r_e, starts_p))
            Pi_iter = sp.csr_matrix((pi_r_dat, P_bar_r.indices.copy(), P_bar_r.indptr.copy()), shape=P_bar_r.shape)
            Pi_iter_rr = Pi_iter[:, ext_r].tocsr()
            Sys_v = (sp.eye(len(ext_r), format="csr") - Pi_iter_rr).tocsc()
            try:
                with warnings.catch_warnings():
                    warnings.simplefilter("ignore")
                    v_sol = spla.spsolve(Sys_v, c_r_vec)
            except Exception:
                break
            if (not np.all(np.isfinite(v_sol))) or np.any(v_sol < -1e-7):
                break
            v_nxt = np.maximum(0.0, v_sol)
            chg_v = float(np.max(np.abs(v_nxt - V_r)))
            V_r = v_nxt
            V_full[ext_r] = V_r
            if chg_v <= 1e-11 * (1.0 + float(np.max(V_r))):
                break

    M_ext = M_mat[ext].tocsr()
    row_ids = np.repeat(np.arange(len(ext), dtype=np.int64), np.diff(M_ext.indptr))
    m_dat = M_ext.data
    v_nb = V_full[M_ext.indices]
    pos_e = (m_dat > 0.0) & np.isfinite(v_nb)
    has_pos = np.zeros(len(ext), dtype=bool)
    np.logical_or.at(has_pos, row_ids, pos_e)

    use_v = has_pos[row_ids]
    log_w = np.full(len(m_dat), -float("inf"), dtype=float)
    idx_v = np.flatnonzero(use_v & pos_e)
    if len(idx_v) > 0:
        log_w[idx_v] = np.log(m_dat[idx_v]) - (v_nb[idx_v] / float(lam))
    idx_fb = np.flatnonzero((~use_v) & (m_dat > 0.0))
    if len(idx_fb) > 0:
        log_w[idx_fb] = np.log(m_dat[idx_fb])

    rmax = np.full(len(ext), -float("inf"), dtype=float)
    np.maximum.at(rmax, row_ids, log_w)
    rel_w = np.zeros(len(m_dat), dtype=float)
    act = np.flatnonzero(np.isfinite(log_w) & np.isfinite(rmax[row_ids]))
    if len(act) > 0:
        diff_l = log_w[act] - rmax[row_ids[act]]
        rel_w[act] = np.where(diff_l > -745.0, np.exp(np.minimum(diff_l, 0.0)), 0.0)
    W_mat = sp.csr_matrix((rel_w, M_ext.indices.copy(), M_ext.indptr.copy()), shape=M_ext.shape)
    w_sum = np.asarray(W_mat.sum(axis=1)).ravel()
    pi_dat = np.where((w_sum > 0.0)[row_ids], rel_w / np.where(w_sum > 0.0, w_sum, 1.0)[row_ids], 0.0)
    Pi_csr = sp.csr_matrix((pi_dat, M_ext.indices.copy(), M_ext.indptr.copy()), shape=M_ext.shape)
    Pi_csr.sort_indices()
    z_sub = np.where(np.isfinite(V_full), np.exp(-np.minimum(V_full / float(lam), 700.0)), 0.0)
    z_sub[gm] = 1.0
    return Pi_csr, z_sub, M_mat


def solve_kriging_green_robust_policy(
    tabular_table: RowKLConfidenceTable,
    kg_row_table: Optional[RowKLConfidenceTable],
    anchor_policy: Optional[sp.csr_matrix],
    goal_mask: np.ndarray,
    s0: int,
    lam: float,
    phi_goal: float = 0.0,
    improvement_rounds: int = 2,
) -> dict:
    """Runs robust Bellman policy improvement on the active confidence table (`kg_row_table` when
    GoF passed and `s0` is backward-reachable on `kg_row_table`, else `tabular_table`), certifying
    every candidate via `evaluate_kriging_green_policy_upper_bound`.
    """
    t0 = time.perf_counter()
    gm = np.asarray(goal_mask, dtype=bool)
    N = tabular_table.n_states
    res = {
        "Pi_ext_csr": None,
        "hi": float("inf"),
        "anchor_hi": float("inf"),
        "iterations": 0,
        "accepted_iterations": 0,
        "solver_status": "no_anchor",
        "query_ms": 0.0,
    }
    if bool(gm[s0]):
        res.update(hi=float(phi_goal), anchor_hi=float(phi_goal), solver_status="goal_at_start", query_ms=1000.0 * (time.perf_counter() - t0))
        return res
    if anchor_policy is None:
        res["query_ms"] = 1000.0 * (time.perf_counter() - t0)
        return res

    u_anc, _ = evaluate_kriging_green_policy_upper_bound(
        tabular_table, kg_row_table, anchor_policy, gm, phi_goal, s0, lam, outward_higham_certify=True
    )
    res["anchor_hi"] = u_anc
    res["hi"] = u_anc
    if not np.isfinite(u_anc):
        res["solver_status"] = "anchor_certificate_unavailable"
        res["query_ms"] = 1000.0 * (time.perf_counter() - t0)
        return res

    anchor = anchor_policy.tocsr(copy=True)
    anchor.sum_duplicates()
    anchor.sort_indices()
    anchor.eliminate_zeros()
    res["Pi_ext_csr"] = anchor
    res["solver_status"] = "retained_anchor"

    cand_tables = [kg_row_table, tabular_table] if kg_row_table is not None else [tabular_table]
    ext = np.flatnonzero(~gm)

    for opt_table in cand_tables:
        if opt_table is None:
            continue
        base_pi = res["Pi_ext_csr"]
        deg_a = np.zeros(N, dtype=np.int64)
        deg_a[ext] = np.diff(base_pi.indptr)
        anchor_graph = sp.csr_matrix((base_pi.data, base_pi.indices, np.r_[0, deg_a.cumsum()]), shape=(N, N))
        reached = breadth_first_order(anchor_graph, s0, directed=True, return_predecessors=False)
        active = np.sort(reached[~gm[reached]])
        if len(active) == 0:
            continue

        reach_opt = backward_reachable_mask(opt_table.P_hat_csr, gm)
        opt_valid_rows = (~gm) & reach_opt & np.isfinite(opt_table.kl_radii_hi) & (np.diff(opt_table.P_hat_csr.indptr) > 0)
        if not bool(opt_valid_rows[s0]):
            continue
        if np.all(opt_valid_rows[active]):
            active = np.flatnonzero(opt_valid_rows)
        else:
            active = active[opt_valid_rows[active]]
            if len(active) == 0:
                continue

        rows = np.searchsorted(ext, active)
        empirical = opt_table.P_hat_csr[active].tocsr()
        floors = opt_table.P_lo_csr[active].tocsr() if opt_table.intersect_clopper_pearson else None

        untouched = base_pi.copy()
        row_mask = np.zeros(len(ext), dtype=bool)
        row_mask[rows] = True
        untouched.data[np.repeat(row_mask, np.diff(base_pi.indptr))] = 0.0
        untouched.eliminate_zeros()

        cur_sub = base_pi[rows].tocsr()
        for _ in range(int(improvement_rounds)):
            c_tab_a = _row_step_costs_from_table(tabular_table, active, cur_sub, float(lam), outward_round=False)
            if kg_row_table is not None:
                c_kg_a = _row_step_costs_from_table(kg_row_table, active, cur_sub, float(lam), outward_round=False)
                c_eval = np.minimum(c_tab_a, c_kg_a)
            else:
                c_eval = c_tab_a
            if not np.all(np.isfinite(c_eval)):
                break
            off = cur_sub[:, active].tocsr()
            off.setdiag(0.0)
            off.eliminate_zeros()
            outgoing = np.asarray(off.sum(axis=1)).ravel() + np.asarray(cur_sub[:, gm].sum(axis=1)).ravel()
            if np.any(outgoing <= 0.0):
                break
            Sys = (sp.diags(outgoing, format="csr") - off).tocsc()
            try:
                with warnings.catch_warnings():
                    warnings.simplefilter("error")
                    v_act = spla.spsolve(Sys, c_eval)
            except Exception:
                break
            if not np.all(np.isfinite(v_act)) or float(np.min(v_act)) < -1e-9:
                break
            V_full = np.full(N, float("inf"), dtype=float)
            V_full[gm] = 0.0
            V_full[active] = np.maximum(0.0, v_act)

            try:
                improved = _greedy_rows(empirical, floors, opt_table.kl_radii_hi[active], V_full, float(lam))
            except Exception:
                break

            degrees = np.zeros(len(ext), dtype=np.int64)
            degrees[rows] = np.diff(improved.indptr)
            proposal = sp.csr_matrix((improved.data, improved.indices, np.r_[0, degrees.cumsum()]), shape=base_pi.shape) + untouched
            proposal.sum_duplicates()
            proposal.sort_indices()
            res["iterations"] += 1

            u_prop, _ = evaluate_kriging_green_policy_upper_bound(
                tabular_table, kg_row_table, proposal, gm, phi_goal, s0, lam, outward_higham_certify=True
            )
            if not np.isfinite(u_prop) or u_prop >= res["hi"]:
                break
            res["Pi_ext_csr"] = proposal
            res["hi"] = u_prop
            res["accepted_iterations"] += 1
            res["solver_status"] = "kriging_green_robust_policy"
            cur_sub = improved
        if res["accepted_iterations"] > 0:
            break

    res["query_ms"] = 1000.0 * (time.perf_counter() - t0)
    return res


class KrigingGreenSPQLPlanner:
    """Unified Option B Planner supporting ALL 5 transparent regimes across BOTH Full-Resolution
    and Spectral Portal Quotient (`Coarse-SPQL`) planning at identical failure budget `delta = 0.05`:
      - `"regime_0_tabular"`: 1-step Option A Tabular `Row-KL cap CP + KT-Cost` baseline.
      - `"regime_0_tabular_multistep"`: Matched local-support multi-step Tabular `Row-KL cap CP + KT-Cost`.
      - `"regime_b1_graph_green"`: Coordinate-Free Screened-Poisson Graph-Green Cost + Tabular `Row-KL cap CP`
        (anytime-valid adaptive when `warmup_dataset` freezes `GraphGreenBasis` before Phase-2 `dataset`!).
      - `"regime_b2_track2a"`: Spatial Kriging-Green Joint Cost & Drift under `known_local_support`
        (`F_0`-predictable `h_ref` + IEEE-754 certified Nystrom cost tail).
      - `"regime_b2_track2b"`: Spatial Kriging-Green Joint Cost & Drift under `unknown_support_local_radius`
        (Prefix-Frozen Conditional-IIA supermartingale on `warmup_dataset` + certified Nystrom cost tail).
    """

    def __init__(
        self,
        dataset: EmpiricalTrajectoryDataset,
        regime: str = "regime_b2_track2b",
        coords: Optional[np.ndarray] = None,
        known_support_csr: Optional[sp.csr_matrix] = None,
        r_max: Optional[float] = None,
        warmup_dataset: Optional[EmpiricalTrajectoryDataset] = None,
        full_dataset: Optional[EmpiricalTrajectoryDataset] = None,
        delta: float = 0.05,
        eps_tol: float = 0.15,
        max_rooms: int = 10,
        max_degree_bound: int = 8,
        # Cost hyperparameters
        n_cost_basis: Optional[int] = None,
        B_q: Optional[float] = None,
        eps_trunc_q: Optional[float] = None,
        cost_kernel_kind: Optional[str] = None,
        cost_lengthscale: Optional[float] = None,
        # Transition hyperparameters
        n_drift_landmarks: Optional[int] = None,
        n_self_landmarks: int = 0,
        self_base_logit: float = -1.75,
        trans_kernel_kind: Optional[str] = None,
        trans_lengthscale: Optional[float] = None,
        B_theta: float = 2.0,
        eps_logit_inf: Optional[float] = None,
        prior_sigma0: float = 0.40,
        prior_sigma0_self: float = 0.50,
        enable_gof_gate: bool = True,
    ) -> None:
        t0 = time.perf_counter()
        self.dataset = dataset
        self.warmup_dataset = warmup_dataset
        if full_dataset is not None:
            self.full_dataset = full_dataset
        elif warmup_dataset is not None:
            self.full_dataset = combine_chronological_datasets(warmup_dataset, dataset)
        else:
            self.full_dataset = dataset
        self.regime = regime
        self.delta = float(delta)
        self.eps_tol = float(eps_tol)
        self.lam = float(dataset.lam)
        self.q_min = float(dataset.q_min)
        self.N = int(dataset.n_states)

        delta_cost = 0.5 * self.delta
        delta_trans = 0.5 * self.delta

        self.cost_cert: Optional[KrigingCostCertificate] = None
        self.trans_cert: Optional[KrigingTransitionCertificate] = None
        self.graph_basis = None
        self.spatial_cost_basis = None

        if regime == "regime_0_tabular":
            self.tabular_table = build_row_kl_confidence_table(
                self.full_dataset, delta=self.delta, alpha0=0.5, max_degree_bound=max_degree_bound,
                intersect_clopper_pearson=True, cost_bound_mode="continuous_kt",
            )
            self.kg_row_table = None
            self.q_lo = self.tabular_table.q_lo
            self.q_hi = self.tabular_table.q_hi
            self.lower_support_csr = None
            self.lower_P_lo_csr = None
            self.lower_P_hi_csr = None
            self.lower_rho_unobs = None

        elif regime == "regime_0_tabular_multistep":
            # Matched multi-step tabular comparator (`Closes Finding 12`):
            # If local radius support without known_support_csr is used, reserve 5% of delta_trans for zero-count martingale!
            use_radius_only = (known_support_csr is None) and (coords is not None) and (r_max is not None or warmup_dataset is not None)
            if use_radius_only:
                from learned_portal_phase3.row_confidence_study.row_kl_certificates import compute_continuous_kt_cost_bounds
                q_lo_tab, q_hi_tab = compute_continuous_kt_cost_bounds(self.full_dataset, delta_cost=delta_cost)
                delta_u_tab = 0.10 * delta_trans
                self.tabular_table = _build_custom_tabular_row_kl_cp_table(
                    self.full_dataset, q_lo=q_lo_tab, q_hi=q_hi_tab,
                    delta_row_kl=0.45 * delta_trans, delta_cp=0.45 * delta_trans,
                    alpha0=0.5, max_degree_bound=max_degree_bound,
                )
            else:
                delta_u_tab = 0.0
                self.tabular_table = build_row_kl_confidence_table(
                    self.full_dataset, delta=self.delta, alpha0=0.5, max_degree_bound=max_degree_bound,
                    intersect_clopper_pearson=True, cost_bound_mode="continuous_kt",
                )
            self.kg_row_table = None
            self.q_lo = self.tabular_table.q_lo
            self.q_hi = self.tabular_table.q_hi
            self._setup_tabular_lower_support(coords, known_support_csr, r_max, warmup_dataset=warmup_dataset, delta_unobs=delta_u_tab)

        elif regime == "regime_b1_graph_green":
            # Coordinate-Free Screened-Poisson Graph-Green Cost (`ZERO coordinates!`)
            # Finding 02: Freeze GraphGreenBasis strictly on warmup_dataset when provided (`F_{T_1}`-measurable!)
            basis_ds = warmup_dataset if warmup_dataset is not None else dataset
            p_b1 = int(n_cost_basis) if n_cost_basis is not None else min(96, max(24, self.N // 8))
            bq_b1 = float(B_q) if B_q is not None else 0.45
            et_b1 = float(eps_trunc_q) if eps_trunc_q is not None else 0.032
            self.graph_basis = build_graph_green_basis(
                basis_ds.trans_counts, n_basis=p_b1, kappa=0.15, power_s=1.5, laplacian_mode="combinatorial_obs"
            )
            # On states unvisited during basis construction (`~active_mask`), Psi[i] == 0 -> exact range budget sigma_q!
            sigma_q_b1 = _up1(0.5 * (float(dataset.q_max) - float(dataset.q_min)))
            eps_vec_b1 = np.where(self.graph_basis.active_mask, et_b1, sigma_q_b1)
            self.cost_cert = compute_kriging_cost_bounds(
                dataset, self.graph_basis.Psi, B_q=bq_b1, eps_trunc_q=0.0, eps_trunc_vec=eps_vec_b1,
                nystrom_tail_sd=None, lam_reg=1.0, delta_cost=delta_cost, intersect_tabular_kt=True,
                enable_gof_gate=enable_gof_gate, full_dataset_for_kt=self.full_dataset,
            )
            self.q_lo = self.cost_cert.q_lo
            self.q_hi = self.cost_cert.q_hi
            self.tabular_table = _build_custom_tabular_row_kl_cp_table(
                self.full_dataset, q_lo=self.q_lo, q_hi=self.q_hi,
                delta_row_kl=0.5 * delta_trans, delta_cp=0.5 * delta_trans,
                alpha0=0.5, max_degree_bound=max_degree_bound,
            )
            self.kg_row_table = None
            self._setup_tabular_lower_support(None, known_support_csr, None, warmup_dataset=warmup_dataset, delta_unobs=0.0)

        elif regime in ("regime_b2_track2a", "regime_b2_track2b"):
            if coords is None:
                raise ValueError(f"{regime} requires observed state coordinates `coords`.")
            X = np.asarray(coords, dtype=float)
            dim = X.shape[1]
            # Finding 03: Use IEEE-754 certified Nystrom Cauchy-Schwarz tail (`eps_trunc_q = 0.0` default!)
            if dim == 2:
                p_cost = int(n_cost_basis) if n_cost_basis is not None else 96
                k_cost = cost_kernel_kind if cost_kernel_kind is not None else "rbf"
                ell_cost = float(cost_lengthscale) if cost_lengthscale is not None else 0.28
                bq_b2 = float(B_q) if B_q is not None else 0.68
                et_b2 = float(eps_trunc_q) if eps_trunc_q is not None else 0.0
            else:
                p_cost = int(n_cost_basis) if n_cost_basis is not None else 180
                k_cost = cost_kernel_kind if cost_kernel_kind is not None else "rbf"
                ell_cost = float(cost_lengthscale) if cost_lengthscale is not None else 0.40
                bq_b2 = float(B_q) if B_q is not None else 0.50
                et_b2 = float(eps_trunc_q) if eps_trunc_q is not None else 0.0

            # Spatial cost basis depends ONLY on F_0-measurable `coords` -> uses 100% of self.full_dataset!
            cost_ds = self.full_dataset
            self.spatial_cost_basis = build_spatial_kriging_basis(
                X, n_landmarks=p_cost, kernel_kind=k_cost, lengthscale=ell_cost, c0_sq=0.25
            )
            self.cost_cert = compute_kriging_cost_bounds(
                cost_ds, self.spatial_cost_basis.Psi, B_q=bq_b2, eps_trunc_q=et_b2,
                nystrom_tail_sd=self.spatial_cost_basis.nystrom_tail_sd,
                lam_reg=1.0, delta_cost=delta_cost, intersect_tabular_kt=True,
                enable_gof_gate=enable_gof_gate, coords_for_audit_patches=X,
                full_dataset_for_kt=self.full_dataset,
            )
            self.q_lo = self.cost_cert.q_lo
            self.q_hi = self.cost_cert.q_hi

            if dim == 2:
                p_dr = int(n_drift_landmarks) if n_drift_landmarks is not None else 16
                k_tr = trans_kernel_kind if trans_kernel_kind is not None else "rbf"
                ell_tr = float(trans_lengthscale) if trans_lengthscale is not None else 0.42
                eps_l = float(eps_logit_inf) if eps_logit_inf is not None else 0.015
                b_th_eff = 1.4 if B_theta == 2.0 else float(B_theta)
            else:
                p_dr = int(n_drift_landmarks) if n_drift_landmarks is not None else 16
                k_tr = trans_kernel_kind if trans_kernel_kind is not None else "rbf"
                ell_tr = float(trans_lengthscale) if trans_lengthscale is not None else 0.48
                eps_l = float(eps_logit_inf) if eps_logit_inf is not None else 0.028
                b_th_eff = 1.3 if B_theta == 2.0 else float(B_theta)

            track_name = "known_local_support" if regime == "regime_b2_track2a" else "unknown_support_local_radius"
            trans_inf_ds = self.full_dataset if regime == "regime_b2_track2a" else dataset
            self.trans_cert = build_kriging_transition_certificate(
                trans_inf_ds, X, q_lo=self.q_lo, q_hi=self.q_hi,
                support_track=track_name, known_support_csr=known_support_csr, r_max=r_max,
                warmup_dataset=(warmup_dataset if regime == "regime_b2_track2b" else None),
                full_dataset_for_tabular=self.full_dataset,
                n_landmarks_drift=p_dr, n_landmarks_self=int(n_self_landmarks),
                self_base_logit=float(self_base_logit),
                kernel_kind=k_tr, lengthscale=ell_tr, c0_sq=0.25,
                prior_sigma0=float(prior_sigma0), prior_sigma0_self=float(prior_sigma0_self),
                B_theta=b_th_eff, eps_logit_inf=eps_l,
                delta_trans=delta_trans, max_degree_bound=max_degree_bound, enable_gof_gate=enable_gof_gate,
            )
            self.tabular_table = self.trans_cert.tabular_row_table
            self.kg_row_table = self.trans_cert.kg_row_table
            # Finding 09: Discard falsified local support cleanly -> 1-step tabular lower bound!
            if self.trans_cert.invalid_support_detected:
                self.lower_support_csr = None
                self.lower_P_lo_csr = None
                self.lower_P_hi_csr = None
                self.lower_rho_unobs = None
            else:
                self.lower_support_csr = self.trans_cert.support_csr
                self.lower_P_lo_csr = self.trans_cert.P_lo_int_csr
                self.lower_P_hi_csr = self.trans_cert.P_hi_int_csr
                self.lower_rho_unobs = self.trans_cert.rho_unobs_hi
        else:
            raise ValueError(f"Unknown regime: {regime}")

        # Build Spectral Portal Decomposition (`full_dataset.trans_counts` ONLY — ZERO coordinates!)
        if self.trans_cert is not None and not self.trans_cert.invalid_support_detected:
            P_lo_pol = self.trans_cert.P_lo_int_csr.copy()
            P_lo_pol.eliminate_zeros()
        else:
            P_lo_pol = self.tabular_table.P_lo_csr.copy() if self.tabular_table.P_lo_csr is not None else sp.csr_matrix((self.N, self.N))
            P_lo_pol.eliminate_zeros()

        self.P_lo_policy_csr = P_lo_pol
        gam_lo = np.exp(-self.q_hi / self.lam)
        self.M_pes_kg = (sp.diags(gam_lo) @ P_lo_pol).tocsr()
        self.M_pes_kg.sort_indices()
        self.A_pes_kg = (sp.eye(self.N, format="csr") - self.M_pes_kg).tocsr()
        self.A_pes_kg.sort_indices()

        self.dec = discover_spectral_portals_from_trajectories(
            self.full_dataset.trans_counts, max_rooms=max_rooms, min_room_size=max(20, self.N // 35)
        )
        self.pes_portal_chan = _SingleMMatrixPortalChannel(
            self.A_pes_kg, self.dec, b_source=None, enable_pou_conservation=True
        )

        # Build Kriging Point-Estimate (`Pi_KG_MAP`) safe M-matrix & Coarse-SPQL portal channel
        # when GoF passed (`supp == N(i)` in 2A, `supp == O_1(i)` in 2B — zero wall tunneling!)
        self.has_map_channel = (
            self.trans_cert is not None
            and self.trans_cert.gof_passed
            and self.kg_row_table is not None
            and self.cost_cert is not None
            and self.cost_cert.gof_passed
        )
        if self.has_map_channel:
            self.q_map_safe = np.clip(self.cost_cert.q_hat_kg, self.q_lo, self.q_hi)
            P_map_raw = self.kg_row_table.P_hat_csr.copy()
            P_map_raw.eliminate_zeros()
            P_map_raw.sort_indices()
            # On rare states unvisited during Phase-1 warmup (`deg == 0` in O_1), inherit empirical full_dataset row:
            empty_m_rows = np.diff(P_map_raw.indptr) == 0
            if np.any(empty_m_rows):
                P_fb_rows = self.tabular_table.P_hat_csr.multiply(empty_m_rows[:, None]).tocsr()
                P_map_raw = (P_map_raw + P_fb_rows).tocsr()
                P_map_raw.sum_duplicates()
                P_map_raw.eliminate_zeros()
                P_map_raw.sort_indices()
            self.P_map_safe_csr = P_map_raw
            gam_map = np.exp(-self.q_map_safe / self.lam)
            self.M_map_kg = (sp.diags(gam_map) @ self.P_map_safe_csr).tocsr()
            self.M_map_kg.sort_indices()
            self.A_map_kg = (sp.eye(self.N, format="csr") - self.M_map_kg).tocsr()
            self.A_map_kg.sort_indices()
            self.map_portal_chan = _SingleMMatrixPortalChannel(
                self.A_map_kg, self.dec, b_source=None, enable_pou_conservation=True
            )
        else:
            self.q_map_safe = None
            self.P_map_safe_csr = None
            self.M_map_kg = None
            self.A_map_kg = None
            self.map_portal_chan = None

        self.offline_init_ms = 1000.0 * (time.perf_counter() - t0)

    def _setup_tabular_lower_support(
        self,
        coords: Optional[np.ndarray],
        known_support_csr: Optional[sp.csr_matrix],
        r_max: Optional[float],
        warmup_dataset: Optional[EmpiricalTrajectoryDataset] = None,
        delta_unobs: float = 0.0,
    ) -> None:
        """Sets up predictable local support for multi-step non-teleporting lower bound in
        `regime_0_tabular_multistep` / `regime_b1_graph_green` (NEVER estimating `r_max` from inference log!).
        """
        S_cand = None
        if known_support_csr is not None:
            S_cand = known_support_csr
        elif coords is not None and r_max is not None:
            S_cand = build_local_radius_support_csr(np.asarray(coords, dtype=float), float(r_max))
        elif coords is not None and warmup_dataset is not None:
            r_pred = 1.06 * compute_median_observed_step(np.asarray(coords, dtype=float), warmup_dataset.trans_counts)
            S_cand = build_local_radius_support_csr(np.asarray(coords, dtype=float), r_pred)

        if S_cand is not None:
            S_csr = S_cand.tocsr().copy()
            S_csr.sum_duplicates()
            S_csr.eliminate_zeros()
            S_csr.sort_indices()
            S_csr.data[:] = 1.0
            ok_obs, k_al = _align_counts_to_support(self.full_dataset.trans_counts, S_csr)
            if ok_obs:
                _, cp_al = _align_counts_to_support(
                    self.tabular_table.P_lo_csr if self.tabular_table.P_lo_csr is not None else sp.csr_matrix((self.N, self.N)),
                    S_csr,
                )
                P_lo_s, P_hi_s, rho_s = _build_pure_tabular_fallback_on_support(
                    S_csr, self.tabular_table, k_al, cp_al, delta_unobs=delta_unobs
                )
                self.lower_support_csr = S_csr
                self.lower_P_lo_csr = P_lo_s
                self.lower_P_hi_csr = P_hi_s
                self.lower_rho_unobs = rho_s
                return

        self.lower_support_csr = None
        self.lower_P_lo_csr = None
        self.lower_P_hi_csr = None
        self.lower_rho_unobs = None

    def certify_lower_bounds_pair(
        self,
        s0: int,
        goal_mask: np.ndarray,
        phi_goal: float = 0.0,
        include_row_kl_bound: bool = False,
    ) -> dict:
        """Computes `L_direct` (polymatroid box+simplex water-filling) and optionally `L_row`
        (multi-step Row-KL weak-dual lower bound), returning `L = max(L_direct, L_row)` on the shared event.
        """
        gm = np.asarray(goal_mask, dtype=bool)
        if bool(gm[s0]):
            return {"L": float(phi_goal), "L_direct": float(phi_goal), "L_row": float(phi_goal), "status": "goal_at_start"}

        if self.lower_support_csr is None:
            from learned_portal_phase3.row_confidence_study.run_fixed_data_row_confidence_study import same_event_value_lower_bound
            lo_1 = same_event_value_lower_bound(self.tabular_table, gm, s0, self.lam, phi_goal=phi_goal)
            return {"L": lo_1, "L_direct": lo_1, "L_row": lo_1, "status": "same_event_1step_fallback"}

        # Finding 06: Only omit unobserved subset cap when kg_row_table is active on Track 2A (`rho == 0` everywhere)!
        has_pos_rho = self.lower_rho_unobs is not None and bool(np.any(self.lower_rho_unobs > 0.0))
        use_obs_sup_for_box = self.tabular_table.P_hat_csr if has_pos_rho else None

        lo_direct, diag_d = solve_multistep_optimistic_lower_bound(
            self.lower_support_csr,
            self.lower_P_lo_csr,
            self.lower_P_hi_csr,
            self.q_lo,
            self.q_min,
            self.lam,
            gm,
            s0,
            phi_goal=phi_goal,
            obs_row_kl_table=None,
            obs_support_csr=use_obs_sup_for_box,
            rho_unobs_hi=(self.lower_rho_unobs if use_obs_sup_for_box is not None else None),
        )

        need_row = bool(include_row_kl_bound) or (self.kg_row_table is None)
        if need_row:
            s_starts = self.lower_support_csr.indptr[:-1]
            s_deg = np.diff(self.lower_support_csr.indptr)
            s_rids = np.repeat(np.arange(self.N, dtype=np.int64), s_deg)
            lo_d = self.lower_P_lo_csr.data
            raw_sum_lo = np.add.reduceat(lo_d, s_starts)
            other_dn = np.maximum(0.0, (raw_sum_lo[s_rids] - lo_d) * (1.0 - (s_deg[s_rids] + 4.0) * U_MACH_F64) - s_deg[s_rids] * ETA_SUB_F64)
            ceil_row = np.minimum(1.0, np.nextafter(np.maximum(0.0, 1.0 - other_dn), float("inf")))
            P_hi_row_only = sp.csr_matrix(
                (ceil_row, self.lower_support_csr.indices.copy(), self.lower_support_csr.indptr.copy()),
                shape=(self.N, self.N),
            )

            if self.kg_row_table is not None:
                row_tbl = self.kg_row_table
                if self.regime == "regime_b2_track2a":
                    rho_row = np.zeros(self.N, dtype=float)
                else:
                    # In Track 2B, kg_row_table.P_hat_csr is supported on O_1(i), whose escape mass is 1 - exp(-r_unobs_kl_hi)!
                    r_un = self.trans_cert.r_unobs_kl_hi
                    rho_row = np.where(
                        np.isfinite(r_un),
                        np.minimum(1.0, np.nextafter(-np.expm1(-r_un), float("inf"))),
                        1.0,
                    )
            else:
                row_tbl = self.tabular_table
                rho_row = self.lower_rho_unobs

            lo_row, _ = solve_multistep_optimistic_lower_bound(
                self.lower_support_csr,
                self.lower_P_lo_csr,
                P_hi_row_only,
                self.q_lo,
                self.q_min,
                self.lam,
                gm,
                s0,
                phi_goal=phi_goal,
                obs_row_kl_table=row_tbl,
                obs_support_csr=row_tbl.P_hat_csr,
                rho_unobs_hi=rho_row,
            )
        else:
            lo_row = lo_direct

        lo_best = max(lo_direct, lo_row)
        return {"L": lo_best, "L_direct": lo_direct, "L_row": lo_row, "status": diag_d["status"]}

    def certify_lower_bound(self, s0: int, goal_mask: np.ndarray, phi_goal: float = 0.0) -> Tuple[float, dict]:
        pair = self.certify_lower_bounds_pair(s0, goal_mask, phi_goal=phi_goal, include_row_kl_bound=False)
        return pair["L"], pair

    def _synthesize_coarse_on_channel(
        self,
        chan: _SingleMMatrixPortalChannel,
        M_mat: sp.csr_matrix,
        s0: int,
        gm: np.ndarray,
        phi_goal: float,
        max_rounds: int,
        m_cap: int,
    ) -> Tuple[Optional[sp.csr_matrix], int, int]:
        """Runs adaptive Fiedler-PoU portal Schur-complement synthesis on `chan` (`M_pes` or `M_map`)."""
        rhs0 = chan.local_lu_rhs_solves
        reach_all = backward_reachable_mask(M_mat, gm)
        if not bool(reach_all[s0]):
            return None, 0, int(chan.local_lu_rhs_solves - rhs0)

        ctx = chan.prepare_goal_context(s0, gm)
        ctx["reach_all"] = reach_all
        ctx["reach_gam_mask"] = reach_all[self.dec.gamma_nodes]
        active_keys = chan.build_initial_exterior_cut(ctx)

        w_s = np.zeros(chan.n_g, dtype=float)
        w_s[ctx["tl_s"]] = ctx["h_s_tl"]
        W_lo = None
        W_hi = None

        for rd in range(int(max_rounds)):
            K_p, _, W_lo, _ = chan.solve_howard_bound(ctx, active_keys, mode="lo", warm_W=W_lo, certify_lyapunov=False)
            _, _, W_hi, _ = chan.solve_howard_bound(ctx, active_keys, mode="hi", warm_W=W_hi, certify_lyapunov=False)
            z_lo_s = ctx["z_dir"] + float(ctx["h_s_tl"] @ W_lo[ctx["tl_s"]])
            z_hi_s = ctx["z_dir"] + float(ctx["h_s_tl"] @ W_hi[ctx["tl_s"]])
            hi_cur = (float(phi_goal) - self.lam * math.log(z_lo_s)) if z_lo_s > 0.0 else float("inf")
            hi_best = (float(phi_goal) - self.lam * math.log(z_hi_s)) if z_hi_s > 0.0 else float("inf")
            plan_gap = max(0.0, hi_cur - hi_best) if (np.isfinite(hi_cur) and np.isfinite(hi_best)) else float("inf")

            if len(active_keys) == 0 or plan_gap <= max(0.02 * self.lam, 0.25 * self.eps_tol) or len(active_keys) >= m_cap or rd == max_rounds - 1:
                break

            m_cur = len(active_keys)
            blks = [self.dec.qt_blocks[ck] for ck in active_keys]
            x_p = np.array([bl[int(np.argmax(W_hi[bl]))] for bl in blks], dtype=np.int64)
            from learned_portal_phase3.spql_core import equilibrated_dense_m_solve
            psi_p = equilibrated_dense_m_solve((np.eye(m_cur) - K_p[x_p, :]).T, np.maximum(w_s @ K_p, 0.0))

            cands = []
            for j, ck in enumerate(active_keys):
                chs = self.dec.qt_children.get(ck, [])
                bl = blks[j]
                if chs and len(bl) >= 2:
                    osc = 0.5 * (float(np.max(W_hi[bl]) - np.min(W_hi[bl])) + float(np.max(W_lo[bl]) - np.min(W_lo[bl])))
                    sc = float(psi_p[j]) * osc
                    if (not np.isfinite(hi_cur)) and float(psi_p[j]) > 0.0 and float(np.max(W_hi[bl])) > 0.0:
                        sc = max(sc, float(psi_p[j]) * float(np.max(W_hi[bl])))
                    if sc > 0.0:
                        cands.append((sc, j, ck))
            if not cands:
                break
            cands.sort(reverse=True)
            repl: Dict[int, list] = {}
            parents = []
            added = 0
            for _, j, ck in cands[:14]:
                chs = self.dec.qt_children[ck]
                if len(active_keys) + added + len(chs) - 1 <= m_cap:
                    repl[j] = chs
                    parents.append(ck)
                    added += len(chs) - 1
            if not repl:
                break
            chan.split_parents_pou(parents)
            nxt = []
            for j, ck in enumerate(active_keys):
                nxt.extend(repl[j] if j in repl else [ck])
            active_keys = nxt

        _, _, W_lo, _ = chan.solve_howard_bound(ctx, active_keys, mode="lo", warm_W=W_lo, certify_lyapunov=True)
        z_sub, _ = chan.materialize_full_extension(ctx, W_lo, M_global=M_mat, reach_all=reach_all)
        ok_m, _, _, _ = higham_verify_upper_subsolution(M_mat, z_sub, gm, s0, float(phi_goal), self.lam, self.q_min)
        if not ok_m:
            z_sub, _ = dijkstra_equilibrated_global_subsolution(M_mat, gm, reach_all, s0, damp=1e-11)
        Pi_c = build_log_scaled_policy_csr(M_mat, z_sub, gm)
        return Pi_c, len(active_keys), int(chan.local_lu_rhs_solves - rhs0)

    def solve_coarse_spql_policy(
        self,
        s0: int,
        goal_mask: np.ndarray,
        phi_goal: float = 0.0,
        max_rounds: int = 8,
        m_cap: int = 256,
        polish_rounds: int = 0,
        precomputed_lower: Optional[dict] = None,
        include_row_kl_lower: bool = False,
    ) -> dict:
        """Synthesizes certified Spectral Portal Quotient (`Coarse-SPQL`) policies on both `A_pes_KG`
        and `A_map_KG` (`Pi_KG_MAP`), certifying both via `U_global` and `U_row` and selecting the
        tightest certified candidate purely by observable upper bound `U`!
        """
        t0 = time.perf_counter()
        gm = np.asarray(goal_mask, dtype=bool)
        if bool(gm[s0]):
            return {
                "Pi_ext_csr": None, "Pi_row_csr": None, "Pi_row_cand_csr": None, "Pi_map_csr": None,
                "policy_sha256": "", "row_policy_sha256": "", "row_cand_policy_sha256": "", "map_policy_sha256": "",
                "selected_candidate": "goal_at_start", "row_cand_available": False, "map_available": False,
                "U": float(phi_goal), "U_global": float(phi_goal), "U_row": float(phi_goal),
                "U_row_cand": float(phi_goal), "U_map_cand": float(phi_goal), "U_map_global": float(phi_goal),
                "L": float(phi_goal), "L_direct": float(phi_goal), "L_row": float(phi_goal),
                "width": 0.0, "width_row": 0.0, "within_eps_tol": True,
                "active_portal_dofs": 0, "full_portal_dofs": self.pes_portal_chan.n_g,
                "query_lu_rhs": 0, "solver_status": "goal_at_start",
                "query_ms": 1000.0 * (time.perf_counter() - t0),
            }

        lo_info = precomputed_lower if precomputed_lower is not None else self.certify_lower_bounds_pair(
            s0, gm, phi_goal=phi_goal, include_row_kl_bound=include_row_kl_lower
        )
        lo_cert = lo_info["L"]
        lo_direct = lo_info["L_direct"]
        lo_row = lo_info["L_row"]

        Pi_pes, act_dofs, lu_rhs = self._synthesize_coarse_on_channel(
            self.pes_portal_chan, self.M_pes_kg, s0, gm, phi_goal, max_rounds, m_cap
        )
        if Pi_pes is not None and polish_rounds > 0:
            pol_r = solve_kriging_green_robust_policy(
                self.tabular_table, self.kg_row_table, Pi_pes, gm, s0, self.lam, phi_goal=phi_goal, improvement_rounds=polish_rounds
            )
            Pi_pes = pol_r["Pi_ext_csr"]

        u_pes_best, info_pes = (
            evaluate_global_coupled_policy_upper_bound(
                self.tabular_table, self.cost_cert, self.trans_cert, Pi_pes, gm, float(phi_goal), s0, self.lam
            )
            if Pi_pes is not None else (float("inf"), {"U_global": float("inf"), "U_row": float("inf")})
        )

        Pi_map = None
        u_map_best = float("inf")
        info_map = {"U_global": float("inf"), "U_row": float("inf")}
        if self.has_map_channel and self.map_portal_chan is not None and self.M_map_kg is not None:
            Pi_map, dofs_m, rhs_m = self._synthesize_coarse_on_channel(
                self.map_portal_chan, self.M_map_kg, s0, gm, phi_goal, max_rounds, m_cap
            )
            lu_rhs += rhs_m
            act_dofs = max(act_dofs, dofs_m)
            if Pi_map is not None:
                u_map_best, info_map = evaluate_global_coupled_policy_upper_bound(
                    self.tabular_table, self.cost_cert, self.trans_cert, Pi_map, gm, float(phi_goal), s0, self.lam
                )

        if u_map_best < u_pes_best:
            Pi_out = Pi_map
            u_cert = u_map_best
            u_glob = info_map["U_global"]
            u_status = "certified_coarse_spql_kg_map"
            sel_cand = "map"
        else:
            Pi_out = Pi_pes
            u_cert = u_pes_best
            u_glob = info_pes["U_global"]
            u_status = "certified_coarse_spql_kg" if np.isfinite(u_cert) else "certificate_unavailable"
            sel_cand = "row_robust"

        u_row_best = min(info_pes["U_row"], info_map["U_row"])
        Pi_row_best = Pi_pes if info_pes["U_row"] <= info_map["U_row"] else Pi_map

        width = float(np.nextafter(u_cert - lo_cert, np.inf)) if (np.isfinite(u_cert) and np.isfinite(lo_cert) and u_cert > lo_cert) else (0.0 if u_cert == lo_cert else float("inf"))
        width_row = float(np.nextafter(u_row_best - lo_row, np.inf)) if (np.isfinite(u_row_best) and np.isfinite(lo_row) and u_row_best > lo_row) else float("inf")

        return {
            "Pi_ext_csr": Pi_out,
            "Pi_row_csr": Pi_row_best,
            "Pi_row_cand_csr": Pi_pes,
            "Pi_map_csr": Pi_map,
            "policy_sha256": _canonical_policy_sha256(Pi_out) if Pi_out is not None else "",
            "row_policy_sha256": _canonical_policy_sha256(Pi_row_best) if Pi_row_best is not None else "",
            "row_cand_policy_sha256": _canonical_policy_sha256(Pi_pes) if Pi_pes is not None else "",
            "map_policy_sha256": _canonical_policy_sha256(Pi_map) if Pi_map is not None else "",
            "selected_candidate": sel_cand,
            "row_cand_available": bool(Pi_pes is not None and np.isfinite(u_pes_best)),
            "map_available": bool(Pi_map is not None and np.isfinite(u_map_best)),
            "U": u_cert,
            "U_global": u_glob,
            "U_row": u_row_best,
            "U_row_cand": u_pes_best,
            "U_map_cand": u_map_best,
            "U_map_global": info_map["U_global"],
            "L": lo_cert,
            "L_direct": lo_direct,
            "L_row": lo_row,
            "width": width,
            "width_row": width_row,
            "within_eps_tol": bool(width <= self.eps_tol),
            "active_portal_dofs": act_dofs,
            "full_portal_dofs": self.pes_portal_chan.n_g,
            "query_lu_rhs": lu_rhs,
            "solver_status": u_status,
            "query_ms": 1000.0 * (time.perf_counter() - t0),
        }

    def solve_full_resolution_policy(
        self,
        s0: int,
        goal_mask: np.ndarray,
        phi_goal: float = 0.0,
        improvement_rounds: int = 2,
        precomputed_lower: Optional[dict] = None,
        include_row_kl_lower: bool = False,
    ) -> dict:
        """Synthesizes BOTH the row-robust Full-Resolution policy (`Pi_row`) AND the clean Kriging
        point-estimate Cole-Hopf policy (`Pi_KG_MAP`, via `_synthesize_clean_mmatrix_policy`!),
        certifying both via `U_global` and `U_row` and selecting purely by observable `U`!
        """
        t0 = time.perf_counter()
        gm = np.asarray(goal_mask, dtype=bool)
        if bool(gm[s0]):
            return {
                "Pi_ext_csr": None, "Pi_row_csr": None, "Pi_row_cand_csr": None, "Pi_map_csr": None,
                "policy_sha256": "", "row_policy_sha256": "", "row_cand_policy_sha256": "", "map_policy_sha256": "",
                "selected_candidate": "goal_at_start", "row_cand_available": False, "map_available": False,
                "U": float(phi_goal), "U_global": float(phi_goal), "U_row": float(phi_goal),
                "U_row_cand": float(phi_goal), "U_map_cand": float(phi_goal), "U_map_global": float(phi_goal),
                "L": float(phi_goal), "L_direct": float(phi_goal), "L_row": float(phi_goal),
                "width": 0.0, "width_row": 0.0, "within_eps_tol": True,
                "solver_status": "goal_at_start",
                "query_ms": 1000.0 * (time.perf_counter() - t0),
            }

        lo_info = precomputed_lower if precomputed_lower is not None else self.certify_lower_bounds_pair(
            s0, gm, phi_goal=phi_goal, include_row_kl_bound=include_row_kl_lower
        )
        lo_cert = lo_info["L"]
        lo_direct = lo_info["L_direct"]
        lo_row = lo_info["L_row"]

        eff_imp_rounds = 1 if self.N >= 5000 and improvement_rounds == 2 else int(improvement_rounds)
        Pi_anc, _, _ = _synthesize_clean_mmatrix_policy(self.P_lo_policy_csr, self.q_hi, self.lam, gm, s0)
        rob = solve_kriging_green_robust_policy(
            self.tabular_table, self.kg_row_table, Pi_anc, gm, s0, self.lam,
            phi_goal=phi_goal, improvement_rounds=eff_imp_rounds,
        )
        Pi_row = rob["Pi_ext_csr"]
        if Pi_row is not None and (self.cost_cert is not None or self.trans_cert is not None):
            u_row_best, info_row = evaluate_global_coupled_policy_upper_bound(
                self.tabular_table, self.cost_cert, self.trans_cert, Pi_row, gm, float(phi_goal), s0, self.lam
            )
        else:
            u_row_best = rob["hi"]
            info_row = {"U_global": rob["hi"], "U_row": rob["hi"]}

        Pi_map = None
        u_map_best = float("inf")
        info_map = {"U_global": float("inf"), "U_row": float("inf")}
        if self.has_map_channel and self.P_map_safe_csr is not None and self.q_map_safe is not None:
            Pi_map, _, _ = _synthesize_clean_mmatrix_policy(self.P_map_safe_csr, self.q_map_safe, self.lam, gm, s0)
            if Pi_map is not None:
                u_map_best, info_map = evaluate_global_coupled_policy_upper_bound(
                    self.tabular_table, self.cost_cert, self.trans_cert, Pi_map, gm, float(phi_goal), s0, self.lam
                )

        if u_map_best < u_row_best:
            Pi_out = Pi_map
            u_cert = u_map_best
            u_glob = info_map["U_global"]
            u_status = "kriging_green_map_coupled_policy"
            sel_cand = "map"
        else:
            Pi_out = Pi_row
            u_cert = u_row_best
            u_glob = info_row["U_global"]
            u_status = rob["solver_status"]
            sel_cand = "row_robust"

        u_row_only = min(info_row["U_row"], info_map["U_row"])
        Pi_row_only = Pi_row if info_row["U_row"] <= info_map["U_row"] else Pi_map

        width = float(np.nextafter(u_cert - lo_cert, np.inf)) if (np.isfinite(u_cert) and np.isfinite(lo_cert) and u_cert > lo_cert) else (0.0 if u_cert == lo_cert else float("inf"))
        width_row = float(np.nextafter(u_row_only - lo_row, np.inf)) if (np.isfinite(u_row_only) and np.isfinite(lo_row) and u_row_only > lo_row) else float("inf")

        return {
            "Pi_ext_csr": Pi_out,
            "Pi_row_csr": Pi_row_only,
            "Pi_row_cand_csr": Pi_row,
            "Pi_map_csr": Pi_map,
            "policy_sha256": _canonical_policy_sha256(Pi_out) if Pi_out is not None else "",
            "row_policy_sha256": _canonical_policy_sha256(Pi_row_only) if Pi_row_only is not None else "",
            "row_cand_policy_sha256": _canonical_policy_sha256(Pi_row) if Pi_row is not None else "",
            "map_policy_sha256": _canonical_policy_sha256(Pi_map) if Pi_map is not None else "",
            "selected_candidate": sel_cand,
            "row_cand_available": bool(Pi_row is not None and np.isfinite(u_row_best)),
            "map_available": bool(Pi_map is not None and np.isfinite(u_map_best)),
            "U": u_cert,
            "U_global": u_glob,
            "U_row": u_row_only,
            "U_row_cand": u_row_best,
            "U_map_cand": u_map_best,
            "U_map_global": info_map["U_global"],
            "L": lo_cert,
            "L_direct": lo_direct,
            "L_row": lo_row,
            "width": width,
            "width_row": width_row,
            "within_eps_tol": bool(width <= self.eps_tol),
            "solver_status": u_status,
            "query_ms": 1000.0 * (time.perf_counter() - t0),
        }
