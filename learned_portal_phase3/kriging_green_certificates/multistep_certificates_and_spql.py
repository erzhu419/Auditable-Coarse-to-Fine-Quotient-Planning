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
   - The cost component assumes the Finite-Feature Existence Condition: a single
     `w in R^p` with `||w||_2 <= B_q` and
     `|q*(i) - q_mid - Psi[i] @ w| <= B_q * tau_i + eps_trunc_q` for all states.
     The full RKHS norm bound suffices via Nyström Cauchy–Schwarz. Ideal real E2
     satisfies a 0.491122 RKHS norm bound, while binary64 rounding can amplify
     exact-Gram norms. The audited E2 witnesses on the stored basis have norm
     below 0.438 and use less than 8.6% of the Nyström tail.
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

from collections import deque
from dataclasses import replace
from fractions import Fraction
import base64
import hashlib
import json
import math
import time
from types import MappingProxyType
from typing import Dict, Optional, Tuple
import warnings
import zlib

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
    UnknownDiscreteKLEnv,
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
    ChronologicalSplitDataset,
    _dyadic_cumulative_weights,
    _exp_neg_bounds,
    _require_independent_datasets,
    _ratio_float_bounds,
    _scaled_l2_bounds,
    build_graph_green_basis,
    build_local_radius_support_csr,
    build_spatial_kriging_basis,
)
from .kriging_cost_certificate import (
    KrigingCostCertificate,
    _gram_action_error_hi,
    _leverage_hi,
    _nonnegative_dot_hi,
    _scaled_frob_hi,
    _scaled_row_l2_hi,
    _weighted_l2_hi,
    compute_kriging_cost_bounds,
)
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


def serialize_policy_csr(Pi_ext_csr: sp.csr_matrix) -> dict:
    """Encode the sorted CSR buffers losslessly for a post-seal verifier."""
    policy = Pi_ext_csr.tocsr(copy=True)
    policy.sort_indices()
    buffers = {
        name: base64.b64encode(zlib.compress(np.asarray(getattr(policy, name), dtype=dtype).tobytes(), 1)).decode("ascii")
        for name, dtype in (("indptr", "<i8"), ("indices", "<i8"), ("data", "<f8"))
    }
    digest = _canonical_policy_sha256(policy)
    shape = list(policy.shape)
    return {"format": "csr-le64-zlib-v1", "shape": shape, "sha256": digest,
            "seal_sha256": _json_sha256([shape, digest]), **buffers}


def deserialize_policy_csr(sealed: dict) -> sp.csr_matrix:
    """Recover the exact stored policy and check its CSR digest."""
    try:
        if sealed["format"] != "csr-le64-zlib-v1":
            raise ValueError("Unsupported sealed CSR format.")
        shape = tuple(sealed["shape"])
        if len(shape) != 2 or any(type(n) is not int or n < 0 for n in shape):
            raise ValueError("Invalid sealed CSR shape.")
        ptr, idx, data = (
            np.frombuffer(zlib.decompress(base64.b64decode(sealed[name], validate=True)), dtype=dtype).copy()
            for name, dtype in (("indptr", "<i8"), ("indices", "<i8"), ("data", "<f8"))
        )
        if (len(ptr) != shape[0] + 1 or ptr[0] != 0 or ptr[-1] != len(data) or len(idx) != len(data)
                or np.any(ptr[1:] < ptr[:-1]) or np.any(idx < 0) or np.any(idx >= shape[1])):
            raise ValueError("Invalid sealed CSR buffers.")
        policy = sp.csr_matrix((data, idx, ptr), shape=shape)
        policy.check_format(full_check=True)
    except (KeyError, TypeError, zlib.error, OverflowError) as exc:
        raise ValueError("Invalid sealed CSR policy.") from exc
    digest = _canonical_policy_sha256(policy)
    if (not policy.has_sorted_indices or digest != sealed.get("sha256")
            or _json_sha256([list(shape), digest]) != sealed.get("seal_sha256")):
        raise ValueError("Sealed CSR policy digest mismatch.")
    return policy


def _json_sha256(value) -> str:
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode("utf-8")).hexdigest()


def _dataset_sha256(dataset: Optional[EmpiricalTrajectoryDataset]) -> Optional[str]:
    if dataset is None:
        return None
    counts = dataset.trans_counts.tocsr(copy=True)
    counts.sum_duplicates()
    counts.eliminate_zeros()
    hash_obj = hashlib.sha256()
    hash_obj.update(_json_sha256([
        int(dataset.n_states), int(dataset.total_steps), float(dataset.q_min), float(dataset.q_max),
        float(dataset.lam), _canonical_policy_sha256(counts),
    ]).encode("ascii"))
    hash_obj.update(np.asarray(dataset.visit_counts, dtype="<i8").tobytes())
    hash_obj.update(np.asarray(dataset.cost_sums, dtype="<f8").tobytes())
    return hash_obj.hexdigest()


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


@np.errstate(over="ignore", under="ignore", divide="ignore", invalid="ignore")
def _coupled_cost_functional_hi(
    cost_cert: KrigingCostCertificate,
    states_r: np.ndarray,
    nu_hat: np.ndarray,
    delta_nu: float,
) -> float:
    """Bound the occupancy-weighted cost on the finite-feature event."""
    n_r = len(states_r)
    cost_abs_max = max(abs(cost_cert.q_max), abs(cost_cert.q_min),
                       float(np.max(np.abs(cost_cert.q_hi[states_r]))),
                       float(np.max(np.abs(cost_cert.q_lo[states_r]))))
    occupancy_pad = _up1(delta_nu * cost_abs_max)
    q_box = cost_cert.q_hi[states_r]
    q_hi_box = _up2(float(nu_hat @ q_box) + occupancy_pad
                    + (n_r + 4.0) * U_MACH_F64 * _nonnegative_dot_hi(nu_hat @ np.abs(q_box), n_r)
                    + n_r * ETA_SUB_F64)
    if (not cost_cert.gof_passed) or cost_cert.Psi_basis is None or cost_cert.V_hat is None:
        return q_hi_box

    Psi_all = cost_cert.Psi_basis
    p = Psi_all.shape[1]
    Psi_r = Psi_all[states_r]
    u_nu = Psi_r.T @ nu_hat
    u_err = (n_r + 4.0) * U_MACH_F64 * _nonnegative_dot_hi(np.abs(Psi_r.T) @ nu_hat, n_r) + (n_r + 1.0) * ETA_SUB_F64
    if not (np.all(np.isfinite(u_nu)) and np.all(np.isfinite(cost_cert.V_hat))):
        return q_hi_box
    try:
        factor = la.cho_factor(cost_cert.V_hat)
        z_nu = la.cho_solve(factor, u_nu)
    except la.LinAlgError:
        return q_hi_box
    if not np.all(np.isfinite(z_nu)):
        return q_hi_box

    q_sum = cost_cert.q_mid * float(np.sum(nu_hat))
    zb_raw = float(z_nu @ cost_cert.b_T)
    zb_dot_err = (p + 4.0) * U_MACH_F64 * _nonnegative_dot_hi(np.abs(z_nu) @ np.abs(cost_cert.b_T), p) + p * ETA_SUB_F64
    zb_bt_err = _nonnegative_dot_hi(np.abs(z_nu) @ cost_cert.b_T_err, p) if cost_cert.b_T_err is not None else 0.0
    mean_hi = _up2(_up2(q_sum + zb_raw) + _up2(
        zb_dot_err + zb_bt_err + (n_r + 8.0) * U_MACH_F64 * (abs(q_sum) + abs(zb_raw)) + (n_r + 2.0) * ETA_SUB_F64
    ))

    v_cnt = cost_cert.visit_counts
    vis_idx = np.flatnonzero(v_cnt > 0)
    n_vis = v_cnt[vis_idx].astype(float)
    Psi_vis = Psi_all[vis_idx]
    kz_vis = Psi_vis @ z_nu
    kz_err = (p + 4.0) * U_MACH_F64 * _nonnegative_dot_hi(np.abs(Psi_vis) @ np.abs(z_nu), p) + (p + 1.0) * ETA_SUB_F64
    abs_kz_hi = np.nextafter(np.abs(kz_vis) + kz_err, np.inf)
    sum_err_hi = _nonnegative_dot_hi(abs_kz_hi @ cost_cert.err_sum_vec[vis_idx], len(vis_idx))
    lev_nu_hi = float(_leverage_hi(_scaled_row_l2_hi(z_nu), _weighted_l2_hi(abs_kz_hi, n_vis), cost_cert.lam_reg))
    noise_hi = _up2(cost_cert.beta_noise_hi * lev_nu_hi)

    bias = u_nu - cost_cert.G_hat @ z_nu
    bias_err = np.nextafter(u_err + _gram_action_error_hi(cost_cert.abs_G, z_nu, len(vis_idx)), np.inf)
    bias_hi = _up2(cost_cert.B_q * _up2(
        float(_scaled_row_l2_hi(bias)) * (1.0 + 4.0 * U_MACH_F64) + float(_scaled_row_l2_hi(bias_err))
    ))

    eps_vec = cost_cert.eps_vec
    trunc_hi = 0.0
    if np.any(eps_vec > 0.0):
        raw_coeff = n_vis * kz_vis
        coeff_signed = np.zeros(cost_cert.n_states)
        coeff_signed[vis_idx] = -raw_coeff
        coeff_signed[states_r] += nu_hat
        coeff_pad = np.zeros(cost_cert.n_states)
        coeff_pad[vis_idx] = np.nextafter(
            np.nextafter(n_vis * kz_err, np.inf) + 4.0 * U_MACH_F64 * np.abs(raw_coeff) + 2.0 * ETA_SUB_F64, np.inf
        )
        coeff_hi = np.nextafter(
            np.abs(coeff_signed) * (1.0 + 4.0 * U_MACH_F64) + coeff_pad + ETA_SUB_F64, np.inf
        )
        trunc_l1 = _nonnegative_dot_hi(coeff_hi @ eps_vec, cost_cert.n_states)
        l2_tr_vis = float(_weighted_l2_hi(eps_vec[vis_idx], n_vis))
        trunc_cs = _up2(_nonnegative_dot_hi(nu_hat @ eps_vec[states_r], n_r) + _up1(lev_nu_hi * l2_tr_vis))
        if not (math.isfinite(trunc_l1) and math.isfinite(trunc_cs)):
            return q_hi_box
        trunc_hi = min(trunc_l1, trunc_cs)

    parts = (mean_hi, noise_hi, bias_hi, trunc_hi, sum_err_hi, occupancy_pad)
    if not all(math.isfinite(x) for x in parts):
        return q_hi_box
    try:
        q_coupled_hi = _up2(math.fsum(parts))
    except OverflowError:
        return q_hi_box
    return min(q_hi_box, q_coupled_hi) if math.isfinite(q_coupled_hi) else q_hi_box


def _exp_nonpositive_enclosure(log_x: np.ndarray) -> Tuple[np.ndarray, np.ndarray]:
    """Enclose exp on nonpositive arguments, including IEEE underflow."""
    x = -log_x
    lo, hi = _exp_neg_bounds(np.minimum(x, 746.0))
    return np.where(x > 746.0, 0.0, lo), np.where(x > 746.0, ETA_SUB_F64, hi)


@np.errstate(over="ignore", under="ignore", divide="ignore", invalid="ignore")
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
        and np.all(np.isfinite(trans_cert.L_P))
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
        sol_vt = lu.solve(np.column_stack([c_step_int, np.ones(n_r, dtype=float), np.where(np.isfinite(c_tab), c_tab, 0.0)]))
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
    res_v = np.nextafter(np.nextafter(c_step_int + Pv_hi, np.inf) - v_hat, np.inf)
    if not np.all(np.isfinite(res_v)):
        return float("inf"), {"U_best": np.inf, "U_global": np.inf, "U_row": np.inf}
    delta_v = max(0.0, float(np.max(res_v)))
    shift_v_hi = 0.0 if delta_v == 0.0 else _up1(_up1(delta_v / kappa_lo) * float(t_hat[s0_loc]))
    u_row = _up1(float(phi_goal) + _up1(float(v_hat[s0_loc]) + shift_v_hi))
    if not np.isfinite(u_row):
        return float("inf"), {"U_best": float("inf"), "U_global": float("inf"), "U_row": float("inf"), "eval_ms": 1000.0 * (time.perf_counter() - t0)}

    tabular_costs = cost_cert.q_hi_kt if cost_cert is not None else None
    u_tab = u_row if kg_row_table is None and tabular_costs is None else float("inf")
    if (kg_row_table is not None or tabular_costs is not None) and np.all(np.isfinite(c_tab)):
        if tabular_costs is not None:
            c_tab_pure = np.nextafter(
                np.nextafter(c_tab - tabular_table.q_hi[states_r], np.inf) + tabular_costs[states_r], np.inf
            )
            v_tab = np.maximum(lu.solve(c_tab_pure), 0.0) if np.all(np.isfinite(c_tab_pure)) else np.full(n_r, np.inf)
        else:
            c_tab_pure = c_tab
            v_tab = np.maximum(sol_vt[:, 2], 0.0)
        if np.all(np.isfinite(v_tab)):
            pv_tab_hi = np.nextafter(
                np.nextafter(rel_t_up * np.asarray(Pi_rr @ v_tab).ravel(), np.inf) + sub_t, np.inf
            )
            residual = np.nextafter(np.nextafter(c_tab_pure + pv_tab_hi, np.inf) - v_tab, np.inf)
            if np.all(np.isfinite(residual)):
                shift = _up1(_up1(max(0.0, float(np.max(residual))) / kappa_lo) * float(t_hat[s0_loc]))
                u_tab = _up1(float(phi_goal) + _up1(float(v_tab[s0_loc]) + shift))

    def row_result(u_global=float("inf"), **terms):
        if not math.isfinite(u_global):
            u_global = float("inf")
        u_best = min(u_row, u_global)
        return u_best, {
            "U_best": u_best, "U_global": u_global, "U_row": u_row,
            "U_tabular_row": u_tab, "U_struct_row": u_row,
            "eval_ms": 1000.0 * (time.perf_counter() - t0), **terms,
        }

    if (not has_kg_cost) and (not has_kg_trans):
        return row_result(u_row)
    if nu_hat is None or not np.all(np.isfinite(nu_hat)) or np.any(tabular_table.q_lo[states_r] < 0.0):
        return row_result()

    # Finding 10(d): Weight each incoming edge (u -> v) in Pi_rr_T @ nu_hat by source row u's normalization error!
    deg_c = np.diff(Pi_rr_T.indptr).astype(float)
    ops_col = deg_c + 12.0
    if np.any(ops_col * U_MACH_F64 >= 0.25):
        return row_result()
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
    if not math.isfinite(delta_nu) or min(delta_nu, max_step_cost) < 0.0:
        return row_result()

    # 1) Global Coupled Cost Term
    if cost_cert is not None:
        q_global_hi = _coupled_cost_functional_hi(cost_cert, states_r, nu_hat, delta_nu)
    else:
        q_global_hi = _up2(
            _nonnegative_dot_hi(nu_hat @ tabular_table.q_hi[states_r], n_r)
            + _up1(delta_nu * float(np.max(tabular_table.q_hi[states_r])))
        )

    if not math.isfinite(q_global_hi) or q_global_hi < 0.0:
        return row_result()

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
            return row_result()
        kl_tot_hi = _up2(_nonnegative_dot_hi(nu_hat @ kl_tab_r, n_r)
                         + _up1(delta_nu * float(np.max(kl_tab_r))))
        u_glob_b1 = _up2(float(phi_goal) + _up1(q_global_hi + kl_tot_hi))
        if not math.isfinite(kl_tot_hi) or kl_tot_hi < 0.0:
            return row_result()
        return row_result(u_glob_b1, q_global_hi=q_global_hi, nom_kl_hi=0.0,
                          term1_kl_hi=0.0, term2_kl_hi=0.0, mis_kl_hi=0.0, unobs_kl_hi=0.0,
                          tabular_kl_hi=kl_tot_hi,
                          sum_nu=_up2(float(np.sum(nu_hat)) * (1.0 + (n_r + 8.0) * U_MACH_F64)))

    # Partition reachable rows using the mathematical model support.
    M_csr = trans_cert.model_support_csr
    et = trans_cert.edge_table
    sv_lo = trans_cert.sigma_min_LP_lo
    st_s = M_csr.indptr[states_r]
    deg_s = np.diff(M_csr.indptr)[states_r]
    if np.any(deg_s == 0) or not (math.isfinite(sv_lo) and math.isfinite(trans_cert.ellipsoid_radius_R)
                                  and trans_cert.ellipsoid_radius_R >= 0.0):
        return row_result()
    starts_sub = np.r_[0, np.cumsum(deg_s[:-1], dtype=np.int64)]
    tot_edges_r = int(np.sum(deg_s))
    r_ids_sub = np.repeat(np.arange(n_r, dtype=np.int64), deg_s)
    local_offsets = np.arange(tot_edges_r, dtype=np.int64) - np.repeat(starts_sub, deg_s)
    e_slice = np.repeat(st_s, deg_s) + local_offsets
    s_keys_sub = r_ids_sub * n_tot + M_csr.indices[e_slice].astype(np.int64)

    Phi_r = et.Phi_edges[e_slice]
    abs_Phi_r = np.abs(Phi_r)
    p_tot = et.p_total
    deg_s_f = deg_s.astype(float)
    base = et.base_logits[e_slice]
    l_hat_r = base + Phi_r @ trans_cert.theta_hat
    l_err = np.nextafter(
        ((2.0 * p_tot + 8.0) * U_MACH_F64) * (abs_Phi_r @ np.abs(trans_cert.theta_hat))
        + 2.0 * U_MACH_F64 * np.abs(base) + (p_tot + 2.0) * ETA_SUB_F64, np.inf,
    )
    row_l_err = np.maximum.reduceat(l_err, starts_sub)
    coupled_mask = (
        np.logical_and.reduceat(np.isfinite(l_hat_r), starts_sub)
        & np.isfinite(row_l_err) & (2.0 * row_l_err + 4.0 * U_MACH_F64 < 0.5)
    )
    if trans_cert.r_unobs_kl_hi is not None:
        unobs = trans_cert.r_unobs_kl_hi[states_r]
        coupled_mask &= np.isfinite(unobs) & (unobs >= 0.0)

    # A shared shift cancels exactly from the mathematical softmax. Enclose
    # each shifted logit before exponentiating and keep finite log probabilities
    # even when their corresponding binary64 probabilities round to zero.
    logits = np.where(coupled_mask[r_ids_sub], l_hat_r, 0.0)
    shift = logits - np.maximum.reduceat(logits, starts_sub)[r_ids_sub]
    logit_pad = np.where(coupled_mask, row_l_err, 0.0)[r_ids_sub]
    shift_lo = np.nextafter(np.nextafter(shift, -np.inf) - logit_pad, -np.inf)
    shift_hi = np.nextafter(np.nextafter(shift, np.inf) + logit_pad, np.inf)
    # exp enclosure accepts nonpositive exponents. Moving by the common
    # row error first makes all the exponent arguments nonpositive.
    shift_lo = np.nextafter(shift_lo - logit_pad, -np.inf)
    shift_hi = np.minimum(0.0, np.nextafter(shift_hi - logit_pad, np.inf))
    exp_lo, _ = _exp_nonpositive_enclosure(shift_lo)
    _, exp_hi = _exp_nonpositive_enclosure(shift_hi)
    sum_pad = (2.0 * deg_s_f + 4.0) * U_MACH_F64
    mass_lo = np.nextafter(np.add.reduceat(exp_lo, starts_sub) * (1.0 - sum_pad), 0.0)
    mass_hi = np.nextafter(np.add.reduceat(exp_hi, starts_sub) * (1.0 + sum_pad), np.inf)
    lm_lo, _ = _log_enclosure(mass_lo)
    _, lm_hi = _log_enclosure(mass_hi)
    log_p_lo = np.nextafter(shift_lo - lm_hi[r_ids_sub], -np.inf)
    p_ref_lo = np.nextafter(exp_lo / mass_hi[r_ids_sub], 0.0)
    p_ref_hi = np.minimum(1.0, np.nextafter(exp_hi / mass_lo[r_ids_sub], np.inf))
    exp_nom = np.exp(shift)
    log_p_ref = shift - np.log(np.add.reduceat(exp_nom, starts_sub))[r_ids_sub]
    p_ref_e = np.exp(log_p_ref)
    coupled_mask &= (
        np.logical_and.reduceat(np.isfinite(log_p_ref) & np.isfinite(log_p_lo) & np.isfinite(p_ref_e), starts_sub)
        & (mass_lo > 0.0) & np.isfinite(mass_hi)
        & (np.add.reduceat(p_ref_lo, starts_sub) * (1.0 - sum_pad) <= 1.0)
        & (np.add.reduceat(p_ref_hi, starts_sub) * (1.0 + sum_pad) >= 1.0)
    )
    p_ref_abs_err = np.nextafter(np.maximum(p_ref_e - p_ref_lo, p_ref_hi - p_ref_e), np.inf)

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

    p_ref_e = np.where(coupled_mask[r_ids_sub], p_ref_e, 0.0)
    p_ref_hi = np.where(coupled_mask[r_ids_sub], p_ref_hi, 0.0)
    p_ref_abs_err = np.where(coupled_mask[r_ids_sub], p_ref_abs_err, 0.0)
    pi_e = np.where(coupled_mask[r_ids_sub], pi_e, 0.0)

    tab_fb_mask = ~coupled_mask
    if np.any(tab_fb_mask):
        if not np.all(np.isfinite(kl_tab_r[tab_fb_mask]) & (kl_tab_r[tab_fb_mask] >= 0.0)):
            return row_result()
        tab_fb_kl_hi = float(_nonnegative_dot_hi(nu_hat[tab_fb_mask] @ kl_tab_r[tab_fb_mask], n_r))
    else:
        tab_fb_kl_hi = 0.0

    nu_coup = np.where(coupled_mask, nu_hat, 0.0)
    if not np.all(np.isfinite(Phi_r)):
        return row_result()

    # (2a) Outward-rounded nominal KL sum_{i in coupled} nu_hat_i D_KL(Pi_i || P_ref_i)
    act_pi = pi_e > 0.0
    kl_edge_hi = np.zeros(tot_edges_r, dtype=float)
    if np.any(act_pi):
        _, l_pi_hi = _log_enclosure(pi_e[act_pi])
        norm_pad = src_norm_rel[r_ids_sub[act_pi]]
        diff_l = np.nextafter(np.nextafter(l_pi_hi - log_p_lo[act_pi], np.inf) + 2.0 * norm_pad, np.inf)
        weight = np.where(
            diff_l >= 0.0,
            np.nextafter(pi_e[act_pi] / (1.0 - norm_pad), np.inf),
            np.nextafter(pi_e[act_pi] * (1.0 - norm_pad), 0.0),
        )
        kl_edge_hi[act_pi] = np.nextafter(weight * diff_l, np.inf)
    d_nom_r = np.maximum(
        0.0,
        np.nextafter(
            np.add.reduceat(kl_edge_hi, starts_sub)
            + (4.0 * deg_s + 8.0) * (U_MACH_F64 * np.add.reduceat(np.abs(kl_edge_hi), starts_sub) + ETA_SUB_F64),
            float("inf"),
        ),
    )
    nom_kl_hi = _up2(float(lam) * _nonnegative_dot_hi(nu_coup @ d_nom_r, n_r))

    # (2b) First-order coupled drift shift (`Closes Finding 10b & 10c`: row-sum roundoff + SVD residual whitening!)
    bar_phi_ref = np.add.reduceat(Phi_r * p_ref_e[:, None], starts_sub, axis=0)
    bar_phi_pi = np.add.reduceat(Phi_r * pi_e[:, None], starts_sub, axis=0)
    rel_mean = ((4.0 * deg_s_f + 16.0) * U_MACH_F64)[:, None]
    sub_mean = (deg_s_f[:, None] + 1.0) * ETA_SUB_F64
    err_bar_ref = np.nextafter(
        (1.0 + rel_mean) * np.add.reduceat(abs_Phi_r * p_ref_abs_err[:, None], starts_sub, axis=0)
        + rel_mean * np.add.reduceat(abs_Phi_r * p_ref_e[:, None], starts_sub, axis=0) + 2.0 * sub_mean,
        np.inf,
    )
    err_bar_pi = np.nextafter(
        (rel_mean + src_norm_rel[:, None]) * np.add.reduceat(abs_Phi_r * pi_e[:, None], starts_sub, axis=0)
        + sub_mean, np.inf,
    )

    diff_phi = bar_phi_ref - bar_phi_pi
    g_nu = nu_coup @ diff_phi
    g_nu_err = (
        ((n_r + 16.0) * U_MACH_F64) * (nu_coup @ (np.abs(bar_phi_ref) + np.abs(bar_phi_pi)))
        + (nu_coup @ (err_bar_ref + err_bar_pi)) * (1.0 + (n_r + 8.0) * U_MACH_F64)
        + (2.0 * n_r + 2.0) * ETA_SUB_F64
    )
    if not (np.all(np.isfinite(g_nu)) and np.all(np.isfinite(g_nu_err))):
        return row_result()
    v_g, vg_solve_err = solve_whitened_with_residual_bound(trans_cert.L_P, g_nu, sv_lo)
    _, vg_norm = _scaled_l2_bounds(v_g)
    _, g_err_norm = _scaled_l2_bounds(g_nu_err)
    vg_norm_hi = _up2(float(vg_norm) + float(vg_solve_err[0]) + float(g_err_norm) / sv_lo)
    term1_kl_hi = _up2(float(lam) * _up1(trans_cert.ellipsoid_radius_R * vg_norm_hi))

    # (2c) Second-order coupled curvature remainder (`Closes Finding 10b & 10c`: forward-residual Weyl enclosure!)
    nu_edge = nu_coup[r_ids_sub]
    act_sup = coupled_mask[r_ids_sub]
    psi_up_r = np.full(n_r, np.inf)
    if trans_cert.delta_rows_hi is not None:
        deltas = trans_cert.delta_rows_hi[states_r]
        if np.all(np.isfinite(deltas[coupled_mask]) & (deltas[coupled_mask] >= 0.0)):
            psi_up_r = _psi_self_concordant_hi(np.where(coupled_mask, deltas, 0.0))
    S_sc = None
    err_sc = np.inf
    if np.all(p_ref_e[act_sup] >= np.finfo(float).tiny) and np.all(np.isfinite(psi_up_r)):
        Phi_c_ref = Phi_r - bar_phi_ref[r_ids_sub]
        err_Phi_c_ref = U_MACH_F64 * (abs_Phi_r + np.abs(bar_phi_ref[r_ids_sub])) + err_bar_ref[r_ids_sub] + ETA_SUB_F64
        w_sc = np.nextafter(np.sqrt(nu_edge) * np.sqrt(psi_up_r[r_ids_sub]) * np.sqrt(p_ref_hi)
                            * (1.0 + 8.0 * U_MACH_F64), np.inf)
        W_sc = Phi_c_ref * w_sc[:, None]
        S_sc = W_sc.T @ W_sc
        abs_W_sc = np.abs(W_sc)
        ew_sc_frob = _scaled_frob_hi(np.nextafter(
            err_Phi_c_ref * w_sc[:, None] + 4.0 * U_MACH_F64 * abs_W_sc + ETA_SUB_F64, np.inf,
        ))
        w_sc_frob = _scaled_frob_hi(W_sc)
        err_sc = _up2(
            _scaled_frob_hi(abs_W_sc.T @ abs_W_sc) * ((2.0 * tot_edges_r + 24.0) * U_MACH_F64)
            + 2.0 * w_sc_frob * ew_sc_frob + ew_sc_frob * ew_sc_frob
            + p_tot * (tot_edges_r + 1.0) * ETA_SUB_F64
        )

    deg_act = deg_s_f
    mean_act = np.add.reduceat(Phi_r * act_sup[:, None], starts_sub, axis=0) / deg_act[:, None]
    err_mean_act = ((deg_act + 4.0) * U_MACH_F64)[:, None] * (np.add.reduceat(abs_Phi_r * act_sup[:, None], starts_sub, axis=0) / deg_act[:, None]) + ETA_SUB_F64
    Phi_c_bohn = np.where(act_sup[:, None], Phi_r - mean_act[r_ids_sub], 0.0)
    err_Phi_c_bohn = np.where(act_sup[:, None], U_MACH_F64 * abs_Phi_r + err_mean_act[r_ids_sub] + U_MACH_F64 * np.abs(mean_act[r_ids_sub]), 0.0)
    w_bohn = np.nextafter(np.sqrt(nu_edge) * math.sqrt(0.5) * (1.0 + 4.0 * U_MACH_F64), np.inf)
    W_bohn = Phi_c_bohn * w_bohn[:, None]
    S_bohn = W_bohn.T @ W_bohn
    abs_W_b = np.abs(W_bohn)
    ew_b_frob = _scaled_frob_hi(np.nextafter(
        err_Phi_c_bohn * w_bohn[:, None] + 4.0 * U_MACH_F64 * abs_W_b + ETA_SUB_F64, np.inf,
    ))
    w_b_frob = _scaled_frob_hi(W_bohn)
    err_bohn = (
        _scaled_frob_hi(abs_W_b.T @ abs_W_b) * ((2.0 * tot_edges_r + 24.0) * U_MACH_F64)
        + 2.0 * w_b_frob * ew_b_frob + ew_b_frob * ew_b_frob
        + p_tot * (tot_edges_r + 1.0) * ETA_SUB_F64
    )

    L_P = trans_cert.L_P

    def _whitened_lmax_hi(S_mat: np.ndarray, frob_err_S: float) -> float:
        if S_mat is None or not np.all(np.isfinite(S_mat)) or not math.isfinite(frob_err_S):
            return float("inf")
        Y1, err1 = solve_whitened_with_residual_bound(L_P, S_mat, sv_lo)
        if np.any(~np.isfinite(err1)):
            return np.inf
        Y2, err2 = solve_whitened_with_residual_bound(L_P, Y1.T, sv_lo)
        if np.any(~np.isfinite(err2)):
            return np.inf
        _, solve1_frob = _scaled_l2_bounds(err1)
        _, solve2_frob = _scaled_l2_bounds(err2)

        Y2_sym = 0.5 * Y2 + 0.5 * Y2.T
        if not np.all(np.isfinite(Y2_sym)):
            return np.inf
        asym_err = 0.5 * _scaled_frob_hi(Y2 - Y2.T)
        try:
            vals_y, Q_y = la.eigh(Y2_sym)
        except la.LinAlgError:
            return np.inf
        lmax_raw = max(0.0, float(vals_y[-1]))
        # Enclose symmetric eigensolve residual via Bauer-Fike / Weyl:
        eig_res = _scaled_frob_hi((Y2_sym @ Q_y) - (Q_y * vals_y[None, :])) + ((2.0 * p_tot + 8.0) * U_MACH_F64) * _scaled_frob_hi(Y2_sym)
        orth_res = _scaled_frob_hi((Q_y.T @ Q_y) - np.eye(p_tot))
        eig_pad = _up2((eig_res + orth_res * lmax_raw) / max(0.5, 1.0 - orth_res))

        scaled_err = _up1(_up1(frob_err_S / sv_lo) / sv_lo)
        tot_w_err = _up2(scaled_err + _up1(float(solve1_frob) / sv_lo) + float(solve2_frob) + asym_err + eig_pad)
        return _up2(lmax_raw + tot_w_err) if math.isfinite(tot_w_err) else np.inf

    lmax_nu_hi = min(_whitened_lmax_hi(S_sc, err_sc), _whitened_lmax_hi(S_bohn, err_bohn))
    radius = trans_cert.ellipsoid_radius_R
    term2_kl_hi = _up2(_up1(0.5 * float(lam)) * _up1(radius * _up1(radius * lmax_nu_hi)))

    # (2d) Logit misspecification + Track 2B unobserved-mass penalty + tabular fallback rows + Higham occupancy pad
    sum_nu_coup_hi = _up2(float(np.sum(nu_coup)) * (1.0 + (n_r + 8.0) * U_MACH_F64))
    sum_nu_hi = _up2(float(np.sum(nu_hat)) * (1.0 + (n_r + 8.0) * U_MACH_F64))
    mis_kl_hi = _up2(float(lam) * (2.0 * trans_cert.eps_logit_inf) * sum_nu_coup_hi)
    if trans_cert.r_unobs_kl_hi is not None and np.any(coupled_mask & (trans_cert.r_unobs_kl_hi[states_r] > 0.0)):
        r_un_r = np.where(coupled_mask, trans_cert.r_unobs_kl_hi[states_r], 0.0)
        unobs_kl_hi = _up2(float(lam) * _nonnegative_dot_hi(nu_coup @ r_un_r, n_r))
    else:
        unobs_kl_hi = 0.0

    nu_err_pad_hi = _up2(delta_nu * max_step_cost)
    parts = dict(q_global_hi=q_global_hi, nom_kl_hi=nom_kl_hi, term1_kl_hi=term1_kl_hi,
                 term2_kl_hi=term2_kl_hi, mis_kl_hi=mis_kl_hi, unobs_kl_hi=unobs_kl_hi,
                 tabular_kl_hi=tab_fb_kl_hi, occupancy_error_hi=nu_err_pad_hi,
                 sum_nu=sum_nu_hi, delta_nu=delta_nu)
    if any(not math.isfinite(value) or value < 0.0 for value in parts.values()):
        return row_result()
    try:
        step_upper = _up2(math.fsum((q_global_hi, nom_kl_hi, term1_kl_hi, term2_kl_hi,
                                    mis_kl_hi, unobs_kl_hi, tab_fb_kl_hi, nu_err_pad_hi)))
    except OverflowError:
        return row_result()
    return row_result(_up2(float(phi_goal) + step_upper), **parts)


def _true_value_inputs(env, goal_mask, phi_goal, s0):
    gm = np.asarray(goal_mask, dtype=bool)
    if gm.shape != (env.n_states,) or not 0 <= s0 < env.n_states or not math.isfinite(phi_goal):
        raise ValueError("Invalid truth-verifier query.")
    q = np.asarray(env.q_true, dtype=float)
    P = env.P_true.tocsr(copy=True).astype(np.float64, copy=False)
    P.sort_indices()
    P.eliminate_zeros()
    if (P.shape != (env.n_states, env.n_states) or not P.has_canonical_format
            or np.any(~np.isfinite(P.data)) or np.any(P.data < 0.0)
            or q.shape != gm.shape or np.any(~np.isfinite(q)) or not 0.0 < env.lam < np.inf):
        raise ValueError("Invalid true KL-LMDP.")
    return gm, P, q


def _reachable_policy_rows(pi, support, gm, s0):
    """Return sorted reachable non-goal states and their positive policy rows."""
    ext = np.flatnonzero(~gm)
    if pi is None or pi.shape != (len(ext), len(gm)):
        return None
    policy = pi.tocsr(copy=True).astype(np.float64, copy=False)
    policy.sort_indices()
    if (not policy.has_canonical_format or np.any(~np.isfinite(policy.data))
            or np.any(policy.data < 0.0)):
        return None
    policy.eliminate_zeros()
    if gm[s0]:
        return ext[:0], policy[:0]

    row_ids = np.repeat(ext, np.diff(policy.indptr))
    # Goal states have no outgoing edges, so BFS stops at their first visit.
    graph = sp.csr_matrix((np.ones(policy.nnz, dtype=bool), (row_ids, policy.indices)),
                          shape=support.shape)
    reached = breadth_first_order(graph, s0, directed=True, return_predecessors=False)
    states = np.sort(reached[~gm[reached]])
    rows = policy[np.searchsorted(ext, states)].tocsr()
    if np.any(np.diff(rows.indptr) == 0):
        return None
    source = np.repeat(states, np.diff(rows.indptr))
    if not np.all(np.asarray(support[source, rows.indices]).ravel() > 0):
        return None
    if not np.all(backward_reachable_mask(graph, gm)[states]):
        return None
    return states, rows


def _positive_row_mass_bounds(rows):
    degree = np.diff(rows.indptr)
    mass = np.add.reduceat(rows.data, rows.indptr[:-1])
    margin = (2.0 * degree + 4.0) * U_MACH_F64
    return (mass, np.nextafter(mass * (1.0 - margin), 0.0),
            np.nextafter(mass * (1.0 + margin), np.inf))


def _exact_step_interval(cost, phi):
    value = Fraction(float(cost)) + Fraction(float(phi))
    try:
        return _ratio_float_bounds(value.numerator, value.denominator)
    except OverflowError:
        limit = float(np.finfo(np.float64).max)
        return (limit, np.inf) if value > 0 else (-np.inf, -limit)


def _nonnegative_csr_action_bounds(matrix, matrix_lo, matrix_hi, vector):
    degree = np.diff(matrix.indptr)
    lo = sp.csr_matrix((matrix_lo, matrix.indices, matrix.indptr), shape=matrix.shape) @ vector
    hi = sp.csr_matrix((matrix_hi, matrix.indices, matrix.indptr), shape=matrix.shape) @ vector
    margin = (2.0 * degree + 4.0) * U_MACH_F64
    sub = (degree + 1.0) * ETA_SUB_F64
    return (np.maximum(0.0, np.nextafter(lo * (1.0 - margin) - sub, 0.0)),
            np.nextafter(hi * (1.0 + margin) + sub, np.inf))


def _signed_csr_action_bounds(matrix, matrix_lo, matrix_hi, vector):
    positive = _nonnegative_csr_action_bounds(matrix, matrix_lo, matrix_hi, np.maximum(vector, 0.0))
    negative = _nonnegative_csr_action_bounds(matrix, matrix_lo, matrix_hi, np.maximum(-vector, 0.0))
    return np.nextafter(positive[0] - negative[1], -np.inf), np.nextafter(positive[1] - negative[0], np.inf)


def _linear_value_enclosure(matrix, matrix_lo, matrix_hi, b_lo, b_hi, b_hat, start, contraction_hi=None):
    """Verify a sparse solve with a positive supersolution for the inverse."""
    try:
        lu = spla.splu((sp.eye(matrix.shape[0], format="csc") - matrix).tocsc())
        value, time_hat = lu.solve(np.column_stack([b_hat, np.ones(len(b_hat))])).T
    except (RuntimeError, ValueError):
        return -np.inf, np.inf
    if not np.all(np.isfinite(value)) or not np.all(np.isfinite(time_hat) & (time_hat > 0.0)):
        return -np.inf, np.inf
    _, mt_hi = _nonnegative_csr_action_bounds(matrix, matrix_lo, matrix_hi, time_hat)
    kappa_lo = float(np.min(np.nextafter(time_hat - mt_hi, -np.inf)))
    if not math.isfinite(kappa_lo) or kappa_lo <= 0.0:
        return -np.inf, np.inf
    mv_lo, mv_hi = _signed_csr_action_bounds(matrix, matrix_lo, matrix_hi, value)
    res_lo = np.nextafter(np.nextafter(b_lo + mv_lo, -np.inf) - value, -np.inf)
    res_hi = np.nextafter(np.nextafter(b_hi + mv_hi, np.inf) - value, np.inf)
    residual = np.maximum(np.abs(res_lo), np.abs(res_hi))
    if not np.all(np.isfinite(residual)):
        return -np.inf, np.inf
    err_global = _up1(_up1(float(np.max(residual)) / kappa_lo) * float(time_hat[start]))
    if contraction_hi is not None:
        gap_lo = _dn1(1.0 - contraction_hi)
        if gap_lo > 0.0:
            err_global = min(err_global, _up1(float(np.max(residual)) / gap_lo))
        # One additional sparse solve keeps a near-goal residual from
        # overwhelming a small desirability far from the goal.
        correction_vec = np.maximum(0.0, lu.solve(residual))
        if not np.all(np.isfinite(correction_vec)):
            return -np.inf, np.inf
        _, mc_hi = _nonnegative_csr_action_bounds(matrix, matrix_lo, matrix_hi, correction_vec)
        residual = np.maximum(0.0, np.nextafter(np.nextafter(residual + mc_hi, np.inf) - correction_vec, np.inf))
        err_component = _up1(float(correction_vec[start])
                             + _up1(_up1(float(np.max(residual)) / kappa_lo) * float(time_hat[start])))
        err_global = min(err_global, err_component)
    err = err_global
    return _dn1(float(value[start]) - err), _up1(float(value[start]) + err)


def _needs_precision(interval, endpoints):
    lo, hi = interval
    return (not math.isfinite(lo) or not math.isfinite(hi)
            or hi - lo > 1e-7 * max(1.0, abs(lo), abs(hi))
            or (lo < hi and any(lo <= endpoint <= hi for endpoint in endpoints)))


def _outward_float_interval(interval):
    """Enclose binary64 or higher-precision endpoints in binary64 for reporting."""
    lo, hi = interval
    flo, fhi = float(lo), float(hi)
    return (math.nextafter(flo, -math.inf) if flo > lo else flo,
            math.nextafter(fhi, math.inf) if fhi < hi else fhi)


def _intersect_true_value_interval(interval, refined, endpoints):
    precise = max(interval[0], refined[0]), min(interval[1], refined[1])
    rounded = _outward_float_interval(precise)
    # Keep sub-ULP endpoints when converting to binary64 would lose a decision.
    for endpoint in endpoints:
        if isinstance(endpoint, (int, float, np.integer, np.floating)):
            claim = endpoint.item() if isinstance(endpoint, np.generic) else endpoint
            if rounded[0] <= claim < precise[0] or precise[1] < claim <= rounded[1]:
                return precise
    return rounded


def _mp_true_value_interval(rows, states, gm, q, lam, phi, start, optimal, passive_rows=None):
    """Verify a high-precision proposal using directed interval residuals."""
    from mpmath import mp
    from mpmath.ctx_iv import MPIntervalContext

    n = len(states)
    # Use sparse refinement for larger systems. The float64 factorization is
    # only a preconditioner and contributes nothing to the proof.
    local = np.full(len(gm), -1, dtype=int)
    local[states] = np.arange(n)
    iv = MPIntervalContext()
    iv.dps = 100
    iv_lam = iv.mpf(float(lam))
    matrix_rows = []
    b = []
    exit_mass = []

    def normalized_weights(weights):
        # Binary64 weights have exact integer representations on a common
        # dyadic denominator, which cancels in the normalized probabilities.
        cumulative = _dyadic_cumulative_weights(weights)
        total = iv.mpf(cumulative[-1])
        return [iv.mpf(hi - lo) / total for lo, hi in zip((0, *cumulative), cumulative)]

    for i, state in enumerate(states):
        a, e = rows.indptr[i:i+2]
        cols = rows.indices[a:e]
        probabilities = normalized_weights(rows.data[a:e])
        if optimal:
            gamma = iv.exp(-iv.mpf(float(q[state])) / iv_lam)
            coefficients = [gamma * p for p in probabilities]
            b.append(sum((p for p, j in zip(coefficients, cols) if gm[j]), iv.mpf(0)))
        else:
            coefficients = probabilities
            p_a, p_e = passive_rows.indptr[i:i+2]
            passive_prob = normalized_weights(passive_rows.data[p_a:p_e])
            positions = np.searchsorted(passive_rows.indices[p_a:p_e], cols)
            kl = sum((p * iv.ln(p / passive_prob[j]) for p, j in zip(coefficients, positions)), iv.mpf(0))
            kl = iv.mpf([max(iv.mpf(0), kl.a), max(iv.mpf(0), kl.b)])
            b.append(iv.mpf(float(q[state])) + iv_lam * kl)
            if n > 64:
                exit_mass.append(sum((p for p, j in zip(probabilities, cols) if j != state), iv.mpf(0)))
        matrix_rows.append([(int(local[j]), p) for j, p in zip(cols, coefficients) if local[j] >= 0])

    with mp.workdps(100):
        def midpoint(x):
            return mp.mpf(x.mid._mpi_[0])

        def action(values, i):
            return sum((coeff * values[j] for j, coeff in matrix_rows[i]), iv.mpf(0))

        try:
            if n <= 64:
                system = mp.eye(n)
                for i, edges in enumerate(matrix_rows):
                    for j, p in edges:
                        system[i, j] -= midpoint(p)
                proposal = list(mp.lu_solve(system, [midpoint(x) for x in b]))
                t = list(mp.lu_solve(system, [1] * n))
            else:
                ri, ci, data = [], [], []
                for i, edges in enumerate(matrix_rows):
                    diagonal = mp.mpf(1) if optimal else midpoint(exit_mass[i])
                    for j, p in edges:
                        if j != i:
                            ri.append(i)
                            ci.append(j)
                            data.append(-float(midpoint(p)))
                        elif optimal:
                            diagonal -= midpoint(p)
                    ri.append(i)
                    ci.append(i)
                    data.append(float(diagonal))
                system = sp.csc_matrix((data, (ri, ci)), shape=(n, n))
                lu = spla.splu(system)
                t = [mp.mpf(float(x)) for x in lu.solve(np.ones(n))]
                proposal = [mp.mpf(float(x)) for x in lu.solve(np.array([float(midpoint(x)) for x in b]))]
                for _ in range(2):
                    iv_proposal = [iv.make_mpf((x._mpf_, x._mpf_)) for x in proposal]
                    residual = np.array([float(midpoint(b[i] + action(iv_proposal, i) - iv_proposal[i])) for i in range(n)])
                    proposal = [x + mp.mpf(float(d)) for x, d in zip(proposal, lu.solve(residual))]
        except (ZeroDivisionError, RuntimeError, ValueError):
            return -np.inf, np.inf

        if any(not mp.isfinite(ti) or ti <= 0 for ti in t) or any(not mp.isfinite(x) for x in proposal):
            return -np.inf, np.inf
        iv_time = [iv.make_mpf((x._mpf_, x._mpf_)) for x in t]
        iv_val = [iv.make_mpf((x._mpf_, x._mpf_)) for x in proposal]
        kappa = min((iv_time[i] - action(iv_time, i)).a for i in range(n))
        if kappa <= 0:
            return -np.inf, np.inf
        residual = max(abs(b[i] + action(iv_val, i) - iv_val[i]).b for i in range(n))
        err = (residual * iv_time[start] / kappa).b
        bound = iv_val[start] + iv.mpf([-1, 1]) * err
        if optimal:
            if bound.a <= 0:
                return -np.inf, np.inf
            bound = -iv_lam * iv.ln(bound)
        bound += iv.mpf(float(phi))
        return tuple(mp.make_mpf(raw) for raw in bound._mpi_)


@np.errstate(over="ignore", under="ignore", divide="ignore", invalid="ignore")
def certify_true_policy_value_interval(
    env: UnknownDiscreteKLEnv, Pi_ext_csr, goal_mask, phi_goal, s0, *, endpoints=(),
) -> Tuple[float, float]:
    """Post-seal interval for the deployed policy, with exact row normalization."""
    gm, P, q = _true_value_inputs(env, goal_mask, phi_goal, s0)
    reached = _reachable_policy_rows(Pi_ext_csr, P, gm, s0)
    if reached is None:
        return np.inf, np.inf
    if gm[s0]:
        return float(phi_goal), float(phi_goal)
    states, rows = reached
    passive_rows = P[states].tocsr()
    if len(states) == 1 and np.all(gm[rows.indices]) and rows.nnz == passive_rows.nnz:
        pi_weights = _dyadic_cumulative_weights(rows.data)
        p_weights = _dyadic_cumulative_weights(passive_rows.data)
        if all(a * p_weights[-1] == b * pi_weights[-1] for a, b in zip(pi_weights, p_weights)):
            return _exact_step_interval(q[s0], phi_goal)
    row_r = np.repeat(np.arange(len(states)), np.diff(rows.indptr))
    reference = np.asarray(passive_rows[row_r, rows.indices]).ravel()
    start = int(np.searchsorted(states, s0))
    degree = np.diff(rows.indptr)
    starts = rows.indptr[:-1]
    margin = (2.0 * degree + 4.0) * U_MACH_F64
    row_mass, mass_lo, mass_hi = _positive_row_mass_bounds(rows)
    _, ref_mass_lo, ref_mass_hi = _positive_row_mass_bounds(passive_rows)
    if (np.any(mass_lo <= 0.0) or np.any(ref_mass_lo <= 0.0)
            or np.any(~np.isfinite(mass_hi)) or np.any(~np.isfinite(ref_mass_hi))):
        refined = _mp_true_value_interval(rows, states, gm, q, env.lam, phi_goal, start, False, passive_rows)
        return _intersect_true_value_interval((-np.inf, np.inf), refined, endpoints)
    prob_lo = np.nextafter(rows.data / mass_hi[row_r], 0.0)
    prob_hi = np.minimum(1.0, np.nextafter(rows.data / mass_lo[row_r], np.inf))
    prob = rows.data / row_mass[row_r]
    raw_log_lo, raw_log_hi = _log_enclosure(rows.data)
    mass_log_lo, mass_log_hi = _log_enclosure(mass_lo)[0], _log_enclosure(mass_hi)[1]
    ref_raw_lo, ref_raw_hi = _log_enclosure(reference)
    ref_log_lo = np.nextafter(ref_raw_lo - _log_enclosure(ref_mass_hi)[1][row_r], -np.inf)
    ref_log_hi = np.minimum(0.0, np.nextafter(ref_raw_hi - _log_enclosure(ref_mass_lo)[0][row_r], np.inf))
    d_lo = np.nextafter(np.nextafter(raw_log_lo - mass_log_hi[row_r], -np.inf) - ref_log_hi, -np.inf)
    d_hi = np.nextafter(np.nextafter(raw_log_hi - mass_log_lo[row_r], np.inf) - ref_log_lo, np.inf)
    kl_lo = np.nextafter(np.where(d_lo < 0.0, prob_hi, prob_lo) * d_lo, -np.inf)
    kl_hi = np.nextafter(np.where(d_hi >= 0.0, prob_hi, prob_lo) * d_hi, np.inf)
    lo_pad = margin * np.add.reduceat(np.abs(kl_lo), starts) + degree * ETA_SUB_F64
    hi_pad = margin * np.add.reduceat(np.abs(kl_hi), starts) + degree * ETA_SUB_F64
    kl_sum_lo = np.maximum(0.0, np.nextafter(np.add.reduceat(kl_lo, starts) - lo_pad, -np.inf))
    kl_sum_hi = np.maximum(0.0, np.nextafter(np.add.reduceat(kl_hi, starts) + hi_pad, np.inf))
    b_lo = np.nextafter(q[states] + np.nextafter(env.lam * kl_sum_lo, -np.inf), -np.inf)
    b_hi = np.nextafter(q[states] + np.nextafter(env.lam * kl_sum_hi, np.inf), np.inf)
    def transient(values):
        return sp.csr_matrix((values, rows.indices, rows.indptr), shape=rows.shape)[:, states].tocsr()

    matrix = transient(prob)
    lo, hi = _linear_value_enclosure(matrix, transient(prob_lo).data, transient(prob_hi).data,
                                      b_lo, b_hi, 0.5 * b_lo + 0.5 * b_hi, start)
    interval = _dn1(phi_goal + lo), _up1(phi_goal + hi)
    if _needs_precision(interval, endpoints):
        refined = _mp_true_value_interval(rows, states, gm, q, env.lam, phi_goal, start, False, passive_rows)
        interval = _intersect_true_value_interval(interval, refined, endpoints)
    return interval


@np.errstate(over="ignore", under="ignore", divide="ignore", invalid="ignore")
def certify_true_optimal_value_interval(
    env: UnknownDiscreteKLEnv, goal_mask, phi_goal, s0, *, endpoints=(),
) -> Tuple[float, float]:
    """Post-seal Cole–Hopf interval from a certified true Bellman residual."""
    gm, P, q = _true_value_inputs(env, goal_mask, phi_goal, s0)
    if gm[s0]:
        return float(phi_goal), float(phi_goal)
    begin, end = P.indptr[s0:s0 + 2]
    if end > begin and np.all(gm[P.indices[begin:end]]):
        return _exact_step_interval(q[s0], phi_goal)
    reachable = backward_reachable_mask(P, gm)
    if not reachable[s0]:
        return np.inf, np.inf
    states = np.flatnonzero(reachable & ~gm)
    rows = P[states].tocsr()
    start = int(np.searchsorted(states, s0))
    if np.any(q[states] <= 0.0):
        raise ValueError("The true optimal interval requires positive transient costs.")
    exp_arg = -q[states] / env.lam
    gam_lo = _exp_nonpositive_enclosure(np.nextafter(exp_arg, -np.inf))[0]
    gam_hi = _exp_nonpositive_enclosure(np.minimum(0.0, np.nextafter(exp_arg, np.inf)))[1]
    row_ids = np.repeat(np.arange(len(states)), np.diff(rows.indptr))
    mass, mass_lo, mass_hi = _positive_row_mass_bounds(rows)
    if np.any(mass_lo <= 0.0) or np.any(~np.isfinite(mass_hi)):
        refined = _mp_true_value_interval(rows, states, gm, q, env.lam, phi_goal, start, True)
        return _intersect_true_value_interval((-np.inf, np.inf), refined, endpoints)
    prob_lo = np.nextafter(rows.data / mass_hi[row_ids], 0.0)
    prob_hi = np.minimum(1.0, np.nextafter(rows.data / mass_lo[row_ids], np.inf))
    m_lo = np.nextafter(gam_lo[row_ids] * prob_lo, 0.0)
    m_hi = np.nextafter(gam_hi[row_ids] * prob_hi, np.inf)
    b_lo, b_hi = _nonnegative_csr_action_bounds(rows, m_lo, m_hi, gm.astype(float))
    contraction_hi = float(np.max(gam_hi))
    def transient(values):
        return sp.csr_matrix((values, rows.indices, rows.indptr), shape=rows.shape)[:, states].tocsr()

    matrix = transient(np.exp(exp_arg[row_ids]) * (rows.data / mass[row_ids]))
    z_lo, z_hi = _linear_value_enclosure(matrix, transient(m_lo).data, transient(m_hi).data,
                                          b_lo, b_hi, 0.5 * b_lo + 0.5 * b_hi, start, contraction_hi=contraction_hi)
    interval = -np.inf, np.inf
    if 0.0 < z_lo <= z_hi < np.inf:
        log_lo = float(_log_enclosure(z_lo)[0])
        log_hi = float(_log_enclosure(z_hi)[1])
        interval = _dn1(phi_goal + _dn1(-env.lam * log_hi)), _up1(phi_goal + _up1(-env.lam * log_lo))
    if _needs_precision(interval, endpoints):
        refined = _mp_true_value_interval(rows, states, gm, q, env.lam, phi_goal, start, True)
        interval = _intersect_true_value_interval(interval, refined, endpoints)
    return interval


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
    out = np.ones(n_rows, dtype=float)
    P_sub = obs_table.P_hat_csr[states_r].tocsr()
    deg = np.diff(P_sub.indptr)
    r_vec = (obs_table.kl_radii_hi if outward_round else obs_table.kl_radii)[states_r]
    valid = (deg > 0) & np.isfinite(r_vec) & (r_vec >= 0.0)
    if not np.any(valid):
        return (out, None) if return_primal_obs else out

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
    P = P_sel_ext.tocoo()
    pos = P.data > 0.0
    rows, cols = P.row[pos], P.col[pos]
    log_m = np.log(P.data[pos]) - (q_lo_ext / float(lam))[rows]
    finite = np.isfinite(log_m)
    rows, cols, log_m = rows[finite], cols[finite], log_m[finite]
    to_goal = gm[cols]
    log_b = np.full(n_ext, -np.inf)
    np.logaddexp.at(log_b, rows[to_goal], log_m[to_goal])

    src = np.flatnonzero(np.isfinite(log_b))
    if len(src) == 0:
        return np.full(n_ext, np.inf)

    ext_loc = np.full(len(gm), -1, dtype=np.int64)
    ext_loc[ext_idx] = np.arange(n_ext)
    on_ext = ext_loc[cols] >= 0
    r_m = ext_loc[cols[on_ext]]
    c_m = rows[on_ext]
    log_m_ext = log_m[on_ext]
    w_m = np.maximum(-log_m_ext, 1e-14)
    r_s = np.full(len(src), n_ext, dtype=np.int64)
    c_s = src
    w_s = np.maximum(-log_b[src], 1e-14)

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
    fin_loc = np.full(n_ext, -1, dtype=np.int64)
    fin_loc[fin] = np.arange(len(fin))
    on_fin = (fin_loc[c_m] >= 0) & (fin_loc[r_m] >= 0)
    rf, cf = fin_loc[c_m[on_fin]], fin_loc[r_m[on_fin]]
    log_arg = log_m_ext[on_fin] - ell_f[cf] + ell_f[rf]
    keep = log_arg > -700.0
    M_tilde = sp.csr_matrix(
        (np.exp(np.minimum(log_arg[keep], 1.0)), (rf[keep], cf[keep])),
        shape=(len(fin), len(fin)),
    )
    log_b_scaled = log_b[fin] + ell_f
    b_tilde = np.exp(np.minimum(log_b_scaled, 1.0))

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
    if rho_unobs_hi is not None:
        rho_unobs_hi = np.asarray(rho_unobs_hi, dtype=float)
        if (rho_unobs_hi.shape != (N,) or np.any(~np.isfinite(rho_unobs_hi))
                or np.any((rho_unobs_hi < 0.0) | (rho_unobs_hi > 1.0))):
            raise ValueError("rho_unobs_hi must be finite, in [0, 1], and of shape (N,).")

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
        T_obs_ext.eliminate_zeros()
        T_obs_ext.sort_indices()
        s_keys = row_ids * N + cols.astype(np.int64)
        o_r = np.repeat(np.arange(n_ext, dtype=np.int64), np.diff(T_obs_ext.indptr))
        o_keys = o_r * N + T_obs_ext.indices.astype(np.int64)
        is_obs_edge = np.zeros(len(cols), dtype=bool)
        if len(o_keys) > 0:
            locs = np.searchsorted(s_keys, o_keys)
            valid_l = (locs < len(s_keys)) & (s_keys[np.minimum(locs, len(s_keys) - 1)] == o_keys)
            if not np.all(valid_l):
                return _dn1(float(phi_goal) + float(q_lo[s0])), {
                    "status": "observed_transition_outside_declared_support",
                    "eval_ms": 1000.0 * (time.perf_counter() - t0),
                }
            is_obs_edge[locs] = True
        if rho_unobs_hi is not None:
            rho_r = rho_unobs_hi[ext_r]
        elif getattr(obs_row_kl_table, "known_observed_support", False):
            rho_r = np.logical_or.reduceat(~is_obs_edge, starts).astype(float)
        else:
            rho_r = np.ones(n_ext, dtype=float)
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
        z_transient = z_full[ext_r]
        pos = z_transient > 1e-300
        V[ext_r[pos]] = -float(lam) * np.log(np.minimum(z_transient[pos], 1.0))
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
    reach_all = backward_reachable_mask(P_policy_csr, gm)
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

    # Compute the V-space solution on positive passive support.
    P_ext = P_policy_csr[ext].tocsr()
    P_ext.sum_duplicates()
    P_ext.eliminate_zeros()
    active = reach_all[ext]
    P_active = P_ext[active].tocsr()
    P_active.data[P_active.data <= 0.0] = 0.0
    P_active.eliminate_zeros()
    V_r = _doob_equilibrated_policy_value_in_v_space(P_active, q_arr[ext_r], gm, ext_r, float(lam))
    if not np.all(np.isfinite(V_r)):
        return None, None, M_mat

    V_full = np.full(N, np.inf)
    V_full[gm] = 0.0
    V_full[ext_r] = V_r
    starts = P_active.indptr[:-1]
    row_ids = np.repeat(np.arange(len(ext_r)), np.diff(P_active.indptr))
    log_p = np.log(P_active.data)
    q_scaled = q_arr[ext_r] / float(lam)
    for iteration in range(11):
        # The row-constant -q/lam cancels from the normalized policy.
        log_w = log_p - V_full[P_active.indices] / float(lam)
        max_log_w = np.maximum.reduceat(log_w, starts)
        if np.any(~np.isfinite(max_log_w)):
            return None, None, M_mat
        rel_w = np.exp(log_w - max_log_w[row_ids])
        sum_w = np.add.reduceat(rel_w, starts)
        pi_data = rel_w / sum_w[row_ids]
        bellman_v = float(lam) * (q_scaled - (max_log_w + np.log(sum_w)))
        residual = np.max(np.abs(bellman_v - V_r)) / float(lam)
        if math.isfinite(residual) and residual <= 1e-6:
            break
        if iteration == 10:
            return None, None, M_mat

        pos_pi = pi_data > 0.0
        kl_terms = np.zeros_like(pi_data)
        kl_terms[pos_pi] = pi_data[pos_pi] * (np.log(pi_data[pos_pi]) - log_p[pos_pi])
        step_cost = q_arr[ext_r] + float(lam) * np.add.reduceat(kl_terms, starts)
        Pi_active = sp.csr_matrix((pi_data, P_active.indices, P_active.indptr), shape=P_active.shape)
        system = (sp.eye(len(ext_r), format="csr") - Pi_active[:, ext_r]).tocsc()
        try:
            with warnings.catch_warnings():
                warnings.simplefilter("error")
                V_r = spla.spsolve(system, step_cost)
        except (RuntimeError, spla.MatrixRankWarning):
            return None, None, M_mat
        if np.any(~np.isfinite(V_r)) or np.any(V_r < -1e-7):
            return None, None, M_mat
        V_r = np.maximum(0.0, V_r)
        V_full[ext_r] = V_r

    # Keep passive rows for states outside the goal's backward-reachable set.
    active_deg = np.zeros(len(ext), dtype=np.int64)
    active_deg[active] = np.diff(P_active.indptr)
    Pi_csr = sp.csr_matrix(
        (pi_data, P_active.indices.copy(), np.r_[0, active_deg.cumsum()]), shape=P_ext.shape,
    )
    P_other = P_ext.multiply((~active)[:, None]).tocsr()
    row_mass = np.asarray(P_other.sum(axis=1)).ravel()
    Pi_csr += sp.diags(1.0 / np.where(row_mass > 0.0, row_mass, 1.0)) @ P_other
    Pi_csr.eliminate_zeros()
    Pi_csr.sort_indices()
    z_sub = np.exp(-V_full / float(lam))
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
    *,
    stop_on_stall: bool = True,
) -> dict:
    """Shares the robust Bellman proposal budget across eligible confidence tables,
    certifying every candidate via `evaluate_kriging_green_policy_upper_bound`.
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

    ext = np.flatnonzero(~gm)

    def improve_on_table(opt_table):
        base_pi = res["Pi_ext_csr"]
        deg_a = np.zeros(N, dtype=np.int64)
        deg_a[ext] = np.diff(base_pi.indptr)
        anchor_graph = sp.csr_matrix((base_pi.data, base_pi.indices, np.r_[0, deg_a.cumsum()]), shape=(N, N))
        reached = breadth_first_order(anchor_graph, s0, directed=True, return_predecessors=False)
        active = np.sort(reached[~gm[reached]])
        if len(active) == 0:
            return False

        reach_opt = backward_reachable_mask(opt_table.P_hat_csr, gm)
        opt_valid_rows = (~gm) & reach_opt & np.isfinite(opt_table.kl_radii_hi) & (np.diff(opt_table.P_hat_csr.indptr) > 0)
        if not bool(opt_valid_rows[s0]):
            return False
        if np.all(opt_valid_rows[active]):
            active = np.flatnonzero(opt_valid_rows)
        else:
            active = active[opt_valid_rows[active]]
            if len(active) == 0:
                return False

        rows = np.searchsorted(ext, active)
        empirical = opt_table.P_hat_csr[active].tocsr()
        floors = opt_table.P_lo_csr[active].tocsr() if opt_table.intersect_clopper_pearson else None

        untouched = base_pi.copy()
        row_mask = np.zeros(len(ext), dtype=bool)
        row_mask[rows] = True
        untouched.data[np.repeat(row_mask, np.diff(base_pi.indptr))] = 0.0
        untouched.eliminate_zeros()

        cur_sub = base_pi[rows].tocsr()
        c_tab_a = _row_step_costs_from_table(tabular_table, active, cur_sub, float(lam), outward_round=False)
        if kg_row_table is not None:
            c_kg_a = _row_step_costs_from_table(kg_row_table, active, cur_sub, float(lam), outward_round=False)
            c_eval = np.minimum(c_tab_a, c_kg_a)
        else:
            c_eval = c_tab_a
        if not np.all(np.isfinite(c_eval)):
            return False
        off = cur_sub[:, active].tocsr()
        off.setdiag(0.0)
        off.eliminate_zeros()
        outgoing = np.asarray(off.sum(axis=1)).ravel() + np.asarray(cur_sub[:, gm].sum(axis=1)).ravel()
        if np.any(outgoing <= 0.0):
            return False
        Sys = (sp.diags(outgoing, format="csr") - off).tocsc()
        try:
            with warnings.catch_warnings():
                warnings.simplefilter("error")
                v_act = spla.spsolve(Sys, c_eval)
        except Exception:
            return False
        if not np.all(np.isfinite(v_act)) or float(np.min(v_act)) < -1e-9:
            return False
        V_full = np.full(N, float("inf"), dtype=float)
        V_full[gm] = 0.0
        V_full[active] = np.maximum(0.0, v_act)

        try:
            improved = _greedy_rows(empirical, floors, opt_table.kl_radii_hi[active], V_full, float(lam))
        except Exception:
            return False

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
            return not stop_on_stall
        res["Pi_ext_csr"] = proposal
        res["hi"] = u_prop
        res["accepted_iterations"] += 1
        res["solver_status"] = "kriging_green_robust_policy"
        return True

    cand_tables = deque(table for table in (kg_row_table, tabular_table) if table is not None)
    budget = int(improvement_rounds)
    while cand_tables and res["iterations"] < budget:
        opt_table = cand_tables.popleft()
        if improve_on_table(opt_table):
            cand_tables.append(opt_table)

    res["query_ms"] = 1000.0 * (time.perf_counter() - t0)
    return res


def _candidate_breakdown(info):
    return {
        "q_global_hi": None, "nom_kl_hi": None, "term1_kl_hi": None, "term2_kl_hi": None,
        "mis_kl_hi": None, "unobs_kl_hi": None, "sum_nu": None,
        "U_tabular_row": info.get("U_row", np.inf),
        "U_struct_row": info.get("U_row", np.inf), **info,
    }


def _query_timing(t0, lo_info, reused_lower):
    policy_ms = 1000.0 * (time.perf_counter() - t0)
    lower_ms = lo_info["lower_bound_ms"]
    return {
        "cache_key_sha256": lo_info["cache_key_sha256"],
        "lower_bound_ms": lower_ms,
        "policy_solve_ms": policy_ms,
        "single_query_ms": lower_ms + policy_ms,
        "amortized_query_ms": policy_ms + 0.5 * lower_ms,
        "query_ms": policy_ms if reused_lower else lower_ms + policy_ms,
    }


class KrigingGreenSPQLPlanner:
    """Unified Option B Planner supporting ALL 5 transparent regimes across BOTH Full-Resolution
    and Spectral Portal Quotient (`Coarse-SPQL`) planning at identical failure budget `delta = 0.05`:
      - `"regime_0_tabular"`: 1-step Option A Tabular `Row-KL cap CP + KT-Cost` baseline.
      - `"regime_0_tabular_multistep"`: Matched local-support multi-step Tabular `Row-KL cap CP + KT-Cost`.
      - `"regime_b1_graph_green"`: Coordinate-Free Screened-Poisson Graph-Green Cost + Tabular `Row-KL cap CP`
        (anytime-valid adaptive when a verified split freezes `GraphGreenBasis` before Phase-2 `dataset`).
        The default active-row cost residual allowance is 0.032.
      - `"regime_b2_track2a"`: Spatial Kriging-Green Joint Cost & Drift under `known_local_support`
        (`F_0`-predictable `h_ref` + IEEE-754 certified Nystrom cost tail).
      - `"regime_b2_track2b"`: Spatial Kriging-Green Joint Cost & Drift under `unknown_support_local_radius`
        (Prefix-Frozen Conditional-IIA on a verified split and a publicly declared support radius).

    GoF can falsify the structural model using logged data. It cannot certify
    structural assumptions on unvisited states.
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
        B_theta: Optional[float] = None,
        eps_logit_inf: Optional[float] = None,
        prior_sigma0: float = 0.40,
        prior_sigma0_self: float = 0.50,
        enable_gof_gate: bool = True,
        split_dataset: Optional[ChronologicalSplitDataset] = None,
    ) -> None:
        t0 = time.perf_counter()
        self.dataset = dataset
        if split_dataset is not None:
            warmup_dataset, self.full_dataset = split_dataset.resolve(dataset, warmup_dataset, full_dataset)
        else:
            if warmup_dataset is not None:
                _require_independent_datasets(warmup_dataset, dataset)
            warmup_dataset = None
            self.full_dataset = full_dataset if full_dataset is not None else dataset
        self.warmup_dataset = warmup_dataset
        self.regime = regime
        self.delta = float(delta)
        self.eps_tol = float(eps_tol)
        self.lam = float(dataset.lam)
        self.q_min = float(dataset.q_min)
        self.N = int(dataset.n_states)
        self.invalid_support_detected = False
        coords_array = np.asarray(coords, dtype="<f8") if coords is not None else None
        if coords_array is not None and coords_array.ndim != 2:
            raise ValueError("coords must have shape (N, dim).")
        self.effective_config = {
            "regime": regime, "dim": int(coords_array.shape[1]) if coords_array is not None else None,
            "B_q": None, "eps_trunc_q": None, "cost_kernel_kind": None, "cost_lengthscale": None,
            "n_cost_basis": None, "B_theta": None, "eps_logit_inf": None, "trans_kernel_kind": None,
            "trans_lengthscale": None, "n_drift_landmarks": None, "n_self_landmarks": None,
            "self_base_logit": None, "prior_sigma0": None, "prior_sigma0_self": None,
            "r_max": float(r_max) if r_max is not None else None, "delta": self.delta,
            "eps_tol": self.eps_tol, "max_rooms": int(max_rooms), "max_degree_bound": int(max_degree_bound),
            "enable_gof_gate": bool(enable_gof_gate),
        }
        if split_dataset is not None:
            self.effective_config["prefix_frac"] = split_dataset.warmup_budget_steps / self.full_dataset.total_steps
        self.dataset_sha256 = _json_sha256([
            _dataset_sha256(self.dataset), _dataset_sha256(self.warmup_dataset), _dataset_sha256(self.full_dataset),
        ])
        known_tabular_alias = regime == "regime_0_tabular_multistep_known"
        radius_tabular_alias = regime == "regime_0_tabular_multistep_radius"
        if known_tabular_alias and known_support_csr is None:
            raise ValueError("The known-support comparator requires known_support_csr.")
        if radius_tabular_alias and (coords is None or r_max is None or known_support_csr is not None):
            raise ValueError("The radius comparator requires coords and r_max without known_support_csr.")

        delta_cost = 0.5 * self.delta
        delta_trans = 0.5 * self.delta

        self.cost_cert: Optional[KrigingCostCertificate] = None
        self.trans_cert: Optional[KrigingTransitionCertificate] = None
        self.graph_basis = None
        self.spatial_cost_basis = None

        if regime == "regime_0_tabular" or (regime == "regime_b1_graph_green" and warmup_dataset is None):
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
            if regime == "regime_b1_graph_green":
                self._setup_tabular_lower_support(None, known_support_csr, None)

        elif regime == "regime_0_tabular_multistep" or known_tabular_alias or radius_tabular_alias:
            # Matched multi-step tabular comparator (`Closes Finding 12`):
            # If local radius support without known_support_csr is used, reserve 5% of delta_trans for zero-count martingale!
            use_radius_only = (known_support_csr is None) and (coords is not None) and (r_max is not None)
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
            self._setup_tabular_lower_support(coords, known_support_csr, r_max, delta_unobs=delta_u_tab)

        elif regime == "regime_b1_graph_green":
            # Coordinate-Free Screened-Poisson Graph-Green Cost (`ZERO coordinates!`)
            # Finding 02: Freeze GraphGreenBasis strictly on warmup_dataset when provided (`F_{T_1}`-measurable!)
            p_b1 = int(n_cost_basis) if n_cost_basis is not None else min(96, max(24, self.N // 8))
            bq_b1 = float(B_q) if B_q is not None else 0.45
            et_b1 = float(eps_trunc_q) if eps_trunc_q is not None else 0.032
            self.graph_basis = build_graph_green_basis(
                warmup_dataset.trans_counts, n_basis=p_b1, kappa=0.15, power_s=1.5, laplacian_mode="combinatorial_obs"
            )
            self.effective_config.update(
                n_cost_basis=p_b1, n_cost_basis_realized=int(self.graph_basis.Psi.shape[1]),
                B_q=bq_b1, eps_trunc_q=et_b1, cost_kernel_kind="graph_green",
                b1_active_row_eps_trunc_q=et_b1, b1_graph_kappa=0.15, b1_graph_power_s=1.5,
                cost_lam_reg=1.0,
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
            self._setup_tabular_lower_support(None, known_support_csr, None)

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
                b_th_eff = 1.4 if B_theta is None else float(B_theta)
            else:
                p_dr = int(n_drift_landmarks) if n_drift_landmarks is not None else 16
                k_tr = trans_kernel_kind if trans_kernel_kind is not None else "rbf"
                ell_tr = float(trans_lengthscale) if trans_lengthscale is not None else 0.48
                eps_l = float(eps_logit_inf) if eps_logit_inf is not None else 0.028
                b_th_eff = 1.3 if B_theta is None else float(B_theta)

            track_name = "known_local_support" if regime == "regime_b2_track2a" else "unknown_support_local_radius"
            trans_inf_ds = self.full_dataset if regime == "regime_b2_track2a" else dataset
            self.trans_cert = build_kriging_transition_certificate(
                trans_inf_ds, X, q_lo=self.q_lo, q_hi=self.q_hi,
                support_track=track_name, known_support_csr=known_support_csr, r_max=r_max,
                split_dataset=(split_dataset if regime == "regime_b2_track2b" else None),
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
            self.effective_config.update(
                B_q=bq_b2, eps_trunc_q=et_b2, cost_kernel_kind=k_cost, cost_lengthscale=ell_cost,
                n_cost_basis=p_cost, n_cost_basis_realized=int(self.spatial_cost_basis.Psi.shape[1]),
                B_theta=b_th_eff, eps_logit_inf=eps_l, trans_kernel_kind=k_tr, trans_lengthscale=ell_tr,
                n_drift_landmarks=p_dr, n_self_landmarks=int(n_self_landmarks),
                self_base_logit=float(self_base_logit), prior_sigma0=float(prior_sigma0),
                prior_sigma0_self=float(prior_sigma0_self), cost_lam_reg=1.0, kernel_c0_sq=0.25,
                effective_max_degree_bound=int(self.tabular_table.max_degree_bound),
            )
            self.invalid_support_detected = self.trans_cert.invalid_support_detected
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

        coords_hash = None
        if coords_array is not None:
            coords_hash = _json_sha256([
                list(coords_array.shape), hashlib.sha256(coords_array.tobytes()).hexdigest(),
            ])
        support_hash = None
        if known_support_csr is not None:
            support = known_support_csr.tocsr(copy=True)
            support.sum_duplicates()
            support.eliminate_zeros()
            support.data[:] = 1.0
            support_hash = _json_sha256([list(support.shape), _canonical_policy_sha256(support)])
        self.effective_config.update(coords_sha256=coords_hash, known_support_sha256=support_hash)
        self.config_sha256 = _json_sha256(self.effective_config)
        self._lower_cache = {}
        self.offline_init_ms = 1000.0 * (time.perf_counter() - t0)

    def _setup_tabular_lower_support(
        self,
        coords: Optional[np.ndarray],
        known_support_csr: Optional[sp.csr_matrix],
        r_max: Optional[float],
        delta_unobs: float = 0.0,
    ) -> None:
        """Set up multi-step tabular continuation on declared support."""
        S_cand = None
        if known_support_csr is not None:
            S_cand = known_support_csr
        elif coords is not None and r_max is not None:
            try:
                S_cand = build_local_radius_support_csr(np.asarray(coords, dtype=float), float(r_max))
            except ArithmeticError:
                self.invalid_support_detected = True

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

        if S_cand is not None:
            self.invalid_support_detected = True
        self.lower_support_csr = None
        self.lower_P_lo_csr = None
        self.lower_P_hi_csr = None
        self.lower_rho_unobs = None

    def _lower_cache_key(self, s0, goal_mask, phi_goal, include_row_kl_bound):
        if goal_mask.shape != (self.N,):
            raise ValueError("Invalid goal_mask shape.")
        goal_hash = hashlib.sha256(goal_mask.tobytes()).hexdigest()
        return _json_sha256([
            self.config_sha256, self.dataset_sha256, int(s0), goal_hash,
            repr(float(phi_goal)), bool(include_row_kl_bound),
        ])

    def _resolve_lower_cache(self, precomputed_lower, s0, goal_mask, phi_goal, include_row_kl_bound):
        if precomputed_lower is None:
            mode = bool(include_row_kl_bound)
            key = self._lower_cache_key(s0, goal_mask, phi_goal, mode)
            return self._compute_lower_bounds_pair(s0, goal_mask, phi_goal, mode, key)
        if include_row_kl_bound is None:
            # Historically a supplied result selected its own lower-bound
            # mode. An explicit mode still has to match the sealed result.
            include_row_kl_bound = precomputed_lower.get("include_row_kl_bound", False)
        expected = self._lower_cache_key(s0, goal_mask, phi_goal, include_row_kl_bound)
        issued = self._lower_cache.get(expected)
        if precomputed_lower.get("cache_key_sha256") != expected or issued is None or any(
            type(precomputed_lower.get(field)) is not type(value) or precomputed_lower[field] != value
            for field, value in issued.items()
        ):
            raise ValueError("precomputed_lower cache key mismatch for this planner and query.")
        return issued

    def certify_lower_bounds_pair(
        self,
        s0: int,
        goal_mask: np.ndarray,
        phi_goal: float = 0.0,
        include_row_kl_bound: bool = False,
    ) -> dict:
        """Computes `L_direct` (polymatroid box+simplex water-filling) and optionally `L_row`
        (multi-step Row-KL weak-dual lower bound), returning `L = max(L_direct, L_row)` on the shared event.
        Repeated issuance for the same query returns a copy of the original result and timing.
        """
        gm = np.asarray(goal_mask, dtype=bool)
        cache_key = self._lower_cache_key(s0, gm, phi_goal, include_row_kl_bound)
        issued = self._lower_cache.get(cache_key)
        if issued is None:
            result = self._compute_lower_bounds_pair(s0, gm, phi_goal, include_row_kl_bound, cache_key)
            issued = self._lower_cache.setdefault(cache_key, MappingProxyType(result))
        return dict(issued)

    def _compute_lower_bounds_pair(self, s0, gm, phi_goal, include_row_kl_bound, cache_key):
        t0 = time.perf_counter()

        def result(L, direct, row, status):
            return {"L": L, "L_direct": direct, "L_row": row, "status": status,
                    "cache_key_sha256": cache_key, "include_row_kl_bound": bool(include_row_kl_bound),
                    "lower_bound_ms": 1000.0 * (time.perf_counter() - t0)}

        if bool(gm[s0]):
            return result(float(phi_goal), float(phi_goal), float(phi_goal), "goal_at_start")

        if self.lower_support_csr is None:
            from learned_portal_phase3.row_confidence_study.run_fixed_data_row_confidence_study import same_event_value_lower_bound
            table = self.tabular_table
            if self.regime == "regime_b2_track2b" and self.trans_cert.invalid_support_detected:
                table = replace(table, q_lo=self.cost_cert.q_lo_kt)
            lo_1 = same_event_value_lower_bound(table, gm, s0, self.lam, phi_goal=phi_goal)
            return result(lo_1, lo_1, lo_1, "same_event_1step_fallback")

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
        return result(lo_best, lo_direct, lo_row, diag_d["status"])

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
        include_row_kl_lower: Optional[bool] = None,
    ) -> dict:
        """Synthesizes certified Spectral Portal Quotient (`Coarse-SPQL`) policies on both `A_pes_KG`
        and `A_map_KG` (`Pi_KG_MAP`), certifying both via `U_global` and `U_row` and selecting the
        tightest certified candidate purely by observable upper bound `U`!
        """
        gm = np.asarray(goal_mask, dtype=bool)
        lo_info = self._resolve_lower_cache(precomputed_lower, s0, gm, phi_goal, include_row_kl_lower)
        t0 = time.perf_counter()
        eff_imp_rounds = int(polish_rounds)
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
                "U_tabular_row": float(phi_goal), "U_struct_row": float(phi_goal),
                "info_row": {}, "info_map": {},
                "effective_polish_rounds": 0,
                **_query_timing(t0, lo_info, precomputed_lower is not None),
            }

        lo_cert = lo_info["L"]
        lo_direct = lo_info["L_direct"]
        lo_row = lo_info["L_row"]

        Pi_pes, act_dofs, lu_rhs = self._synthesize_coarse_on_channel(
            self.pes_portal_chan, self.M_pes_kg, s0, gm, phi_goal, max_rounds, m_cap
        )
        if Pi_pes is not None and eff_imp_rounds > 0:
            pol_r = solve_kriging_green_robust_policy(
                self.tabular_table, self.kg_row_table, Pi_pes, gm, s0, self.lam, phi_goal=phi_goal, improvement_rounds=eff_imp_rounds
            )
            Pi_pes = pol_r["Pi_ext_csr"]

        u_pes_best, info_row = (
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
            u_glob = info_row["U_global"]
            u_status = "certified_coarse_spql_kg" if np.isfinite(u_cert) else "certificate_unavailable"
            sel_cand = "row_robust"

        u_row_best = min(info_row["U_row"], info_map["U_row"])
        Pi_row_best = Pi_pes if info_row["U_row"] <= info_map["U_row"] else Pi_map

        info_row = _candidate_breakdown(info_row)
        info_map = _candidate_breakdown(info_map)
        selected_info = info_map if sel_cand == "map" else info_row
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
            "U_tabular_row": selected_info["U_tabular_row"],
            "U_struct_row": selected_info["U_struct_row"],
            "info_row": info_row,
            "info_map": info_map,
            "effective_polish_rounds": eff_imp_rounds,
            **_query_timing(t0, lo_info, precomputed_lower is not None),
        }

    def solve_full_resolution_policy(
        self,
        s0: int,
        goal_mask: np.ndarray,
        phi_goal: float = 0.0,
        improvement_rounds: Optional[int] = None,
        precomputed_lower: Optional[dict] = None,
        include_row_kl_lower: Optional[bool] = None,
    ) -> dict:
        """Synthesizes BOTH the row-robust Full-Resolution policy (`Pi_row`) AND the clean Kriging
        point-estimate Cole-Hopf policy (`Pi_KG_MAP`, via `_synthesize_clean_mmatrix_policy`!),
        certifying both via `U_global` and `U_row` and selecting purely by observable `U`!
        """
        gm = np.asarray(goal_mask, dtype=bool)
        lo_info = self._resolve_lower_cache(precomputed_lower, s0, gm, phi_goal, include_row_kl_lower)
        t0 = time.perf_counter()
        eff_imp_rounds = (1 if self.N >= 5000 else 2) if improvement_rounds is None else int(improvement_rounds)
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
                "U_tabular_row": float(phi_goal), "U_struct_row": float(phi_goal),
                "info_row": {}, "info_map": {},
                "effective_improvement_rounds": 0,
                "improvement_proposals_evaluated": 0,
                **_query_timing(t0, lo_info, precomputed_lower is not None),
            }

        lo_cert = lo_info["L"]
        lo_direct = lo_info["L_direct"]
        lo_row = lo_info["L_row"]

        Pi_anc, _, _ = _synthesize_clean_mmatrix_policy(self.P_lo_policy_csr, self.q_hi, self.lam, gm, s0)
        rob = solve_kriging_green_robust_policy(
            self.tabular_table, self.kg_row_table, Pi_anc, gm, s0, self.lam,
            phi_goal=phi_goal, improvement_rounds=eff_imp_rounds, stop_on_stall=improvement_rounds is None,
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

        info_row = _candidate_breakdown(info_row)
        info_map = _candidate_breakdown(info_map)
        selected_info = info_map if sel_cand == "map" else info_row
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
            "U_tabular_row": selected_info["U_tabular_row"],
            "U_struct_row": selected_info["U_struct_row"],
            "info_row": info_row,
            "info_map": info_map,
            "effective_improvement_rounds": eff_imp_rounds,
            "improvement_proposals_evaluated": rob["iterations"],
            **_query_timing(t0, lo_info, precomputed_lower is not None),
        }
