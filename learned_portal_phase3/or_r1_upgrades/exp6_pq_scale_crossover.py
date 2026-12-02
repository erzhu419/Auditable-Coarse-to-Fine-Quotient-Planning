"""Experiment 6 (`learned_portal_phase3.or_r1_upgrades.exp6_pq_scale_crossover`):
Large-Scale Portal-Quotient (`PQ`) vs. Iterative Full-State (`FS-Krylov`) & Direct Sparse-LU
(`Direct-SPLU`) `(N, K)` Computational Crossover Frontier (Frontier 3).

Addresses the *Operations Research* Area Editor & referee request to map the exact computational
crossover frontier across network scale `N` and multi-query throughput
`K in {1, 5, 10, 24, 50, 100, 250, 500}` under single-threaded BLAS/OpenMP execution:
  1. **Five Matched Solver Arms on Identical `KG-Known` Ambiguity Sets**:
     - `PQ_0rd`: Matched 0-round Portal-Quotient synthesis (`polish_rounds=0`, independent cold L0 cache),
     - `FS_Krylov_0rd`: Matched 0-round Full-State iterative Krylov synthesis (`BiCGSTAB`/`GMRES` with
       Jacobi preconditioning and automatic `V`-space Newton-Krylov continuation, `0` `splu` calls in synthesis),
     - `Direct_SPLU_0rd`: Fresh per-query Full-State Direct Sparse-LU synthesis (`scipy.sparse.linalg.splu`
       factorization on unseen goal exterior `X_G = S \\ G`),
     - `PQ_1rd`: Matched 1-round Portal-Quotient synthesis + `1` row-Bellman polish round (independent cold L0 cache),
     - `FS_1rd`: Matched 1-round Full-State synthesis + `1` row-Bellman improvement round.
  2. **Setup, synthesis and certification timings**
     Fits the shared cost, drift and tabular certificates once. Each PQ arm discovers its
     own spectral decomposition and builds fresh Schur channels. Each FS arm assembles
     its sparse synthesis matrices once and has zero portal setup time. `synthesis_only_s`
     includes proposal generation in the one-round arms. `cert_eval_s` includes the
     row-certificate comparisons during polishing and the frozen global verifier's time.
     The verifier uses the same certification routine across all arms, with a sparse-direct transpose solve.
     FS-Krylov policy synthesis is LU-free.
  3. **Canonical Scales (`--full`) & Fast Multi-Scale Verification (`--smoke` `< 45s`)**:
     - `--full`: `N ~ 2,593` (6-hub fulfillment, `seeds 7000..7001`), `N ~ 15,604` (`38^3` 3D bottleneck,
       `seeds 5000..5001`), and `N ~ 29,994` (`47^3` 3D bottleneck, `seeds 5000..5001`).
     - `--smoke`: 3 increasing scales (`N ~ 620` fulfillment, `N ~ 1,650` `18^3` 3D, `N ~ 3,762` `24^3` 3D)
       completing in `< 45s` with **100% zero-slack interval oracle verification** (`0` violations).
"""
from __future__ import annotations

import argparse
import os
for _k in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "VECLIB_MAXIMUM_THREADS", "NUMEXPR_NUM_THREADS"):
    os.environ[_k] = "1"

from concurrent.futures import ProcessPoolExecutor
from copy import copy
from fractions import Fraction
import hashlib
import math
from pathlib import Path
import time
from typing import Any, Dict, List, Optional, Sequence, Tuple
import warnings

import numpy as np
import scipy.sparse as sp
from scipy.sparse.csgraph import breadth_first_order, dijkstra as cs_dijkstra
import scipy.sparse.linalg as spla

from green_response.core import enforce_single_thread_env
from learned_portal_phase3.kriging_green_certificates import (
    KrigingGreenSPQLPlanner,
    build_kriging_transition_certificate,
    build_spatial_kriging_basis,
    compute_kriging_cost_bounds,
    evaluate_global_coupled_policy_upper_bound,
    evaluate_kriging_green_policy_upper_bound,
)
from learned_portal_phase3.kriging_green_certificates.basis_and_priors import (
    collect_chronological_split_passive,
)
from learned_portal_phase3.kriging_green_certificates.multistep_certificates_and_spql import (
    _canonical_policy_sha256,
    _candidate_breakdown,
    _dataset_sha256,
    _json_sha256,
    _row_step_costs_from_table,
)
from learned_portal_phase3.row_confidence_study.row_robust_planner import _greedy_rows
from learned_portal_phase3.or_supplementary.exp2_or_fulfillment_network import (
    build_multi_hub_fulfillment_ssp,
    sample_fulfillment_od_tasks,
)
from learned_portal_phase3.or_supplementary.oracle_and_utils import (
    ROOT,
    _fmt,
    post_seal_structural_witnesses,
    sanitize_for_json,
    sha256_file,
    summarize_verified_task_records,
    verify_frozen_packages_untouched,
    verify_planner_mode_result_zero_slack,
    write_strict_json,
    write_text_atomic,
)
from learned_portal_phase3.spql_core import (
    UnknownDiscreteKLEnv,
    _SingleMMatrixPortalChannel,
    backward_reachable_mask,
    build_curved_3d_cave_env,
    build_log_scaled_policy_csr,
    discover_spectral_portals_from_trajectories,
    sample_unseen_goal_tasks,
)

THROUGHPUT_KS: Tuple[int, ...] = (1, 5, 10, 24, 50, 100, 250, 500)
KEY_SPEEDUP_KS: Tuple[int, ...] = (24, 100, 500)

ARM_PQ_0RD = "PQ_0rd"
ARM_FS_KRYLOV_0RD = "FS_Krylov_0rd"
ARM_DIRECT_SPLU_0RD = "Direct_SPLU_0rd"
ARM_PQ_1RD = "PQ_1rd"
ARM_FS_1RD = "FS_1rd"
ALL_SOLVER_ARMS: Tuple[str, ...] = (
    ARM_PQ_0RD,
    ARM_FS_KRYLOV_0RD,
    ARM_DIRECT_SPLU_0RD,
    ARM_PQ_1RD,
    ARM_FS_1RD,
)


def _superlu_factor_bytes(lu: spla.SuperLU) -> int:
    return int(
        lu.L.data.nbytes + lu.L.indices.nbytes + lu.L.indptr.nbytes
        + lu.U.data.nbytes + lu.U.indices.nbytes + lu.U.indptr.nbytes
    )


def _portal_channel_factor_bytes(chan: Optional[_SingleMMatrixPortalChannel]) -> int:
    if chan is None:
        return 0
    total = _superlu_factor_bytes(chan.lu_Agg)
    for lu_c in chan.hq_lus:
        total += _superlu_factor_bytes(lu_c)
    return int(total)


class _KnownSupportCertificateFit(KrigingGreenSPQLPlanner):
    """Exp6's frozen Track 2A statistical recipe, without solver-specific setup."""

    def __init__(self, dataset, coords, support, delta, eps_tol):
        self.dataset = self.full_dataset = dataset
        self.regime = "regime_b2_track2a"
        self.N = int(dataset.n_states)
        self.lam = float(dataset.lam)
        self.q_min = float(dataset.q_min)
        self.delta = float(delta)
        self.eps_tol = float(eps_tol)
        self._lower_cache = {}
        self.dataset_sha256 = _json_sha256([_dataset_sha256(dataset), _dataset_sha256(None), _dataset_sha256(dataset)])

        X = np.asarray(coords, dtype="<f8")
        dim = X.shape[1]
        p_cost, ell_cost, b_q = (96, 0.28, 0.68) if dim == 2 else (180, 0.40, 0.50)
        ell_trans, b_theta, eps_logit = (0.42, 1.4, 0.015) if dim == 2 else (0.48, 1.3, 0.028)
        self.spatial_cost_basis = build_spatial_kriging_basis(
            X, n_landmarks=p_cost, kernel_kind="rbf", lengthscale=ell_cost, c0_sq=0.25
        )
        self.cost_cert = compute_kriging_cost_bounds(
            dataset, self.spatial_cost_basis.Psi, B_q=b_q, eps_trunc_q=0.0,
            nystrom_tail_sd=self.spatial_cost_basis.nystrom_tail_sd,
            lam_reg=1.0, delta_cost=0.5 * delta, intersect_tabular_kt=True,
            enable_gof_gate=True, coords_for_audit_patches=X, full_dataset_for_kt=dataset,
        )
        self.q_lo, self.q_hi = self.cost_cert.q_lo, self.cost_cert.q_hi
        self.trans_cert = build_kriging_transition_certificate(
            dataset, X, q_lo=self.q_lo, q_hi=self.q_hi, support_track="known_local_support",
            known_support_csr=support, full_dataset_for_tabular=dataset,
            n_landmarks_drift=16, n_landmarks_self=0, self_base_logit=-1.75,
            kernel_kind="rbf", lengthscale=ell_trans, c0_sq=0.25,
            prior_sigma0=0.40, prior_sigma0_self=0.50, B_theta=b_theta, eps_logit_inf=eps_logit,
            delta_trans=0.5 * delta, max_degree_bound=8, enable_gof_gate=True,
        )
        self.tabular_table = self.trans_cert.tabular_row_table
        self.kg_row_table = self.trans_cert.kg_row_table
        self.invalid_support_detected = self.trans_cert.invalid_support_detected
        if self.invalid_support_detected:
            self.lower_support_csr = self.lower_P_lo_csr = self.lower_P_hi_csr = self.lower_rho_unobs = None
        else:
            self.lower_support_csr = self.trans_cert.support_csr
            self.lower_P_lo_csr = self.trans_cert.P_lo_int_csr
            self.lower_P_hi_csr = self.trans_cert.P_hi_int_csr
            self.lower_rho_unobs = self.trans_cert.rho_unobs_hi
        self.effective_config = {
            "regime": self.regime, "dim": dim, "B_q": b_q, "eps_trunc_q": 0.0,
            "cost_kernel_kind": "rbf", "cost_lengthscale": ell_cost, "n_cost_basis": p_cost,
            "n_cost_basis_realized": int(self.spatial_cost_basis.Psi.shape[1]), "cost_lam_reg": 1.0,
            "B_theta": b_theta, "eps_logit_inf": eps_logit, "trans_kernel_kind": "rbf",
            "trans_lengthscale": ell_trans, "n_drift_landmarks": 16, "n_self_landmarks": 0,
            "self_base_logit": -1.75, "prior_sigma0": 0.40, "prior_sigma0_self": 0.50,
            "kernel_c0_sq": 0.25, "r_max": None, "delta": self.delta, "eps_tol": self.eps_tol,
            "max_rooms": 10, "max_degree_bound": 8, "enable_gof_gate": True,
            "effective_max_degree_bound": int(self.tabular_table.max_degree_bound),
            "coords_sha256": _json_sha256([list(X.shape), hashlib.sha256(X.tobytes()).hexdigest()]),
            "known_support_sha256": _json_sha256([list(support.shape), _canonical_policy_sha256(support)]),
        }
        self.config_sha256 = _json_sha256(self.effective_config)


def _synthesis_matrix(P_csr, q, lam):
    matrix = (sp.diags(np.exp(-q / lam)) @ P_csr).tocsr()
    matrix.sum_duplicates()
    matrix.sort_indices()
    return matrix


def _prepare_synthesis_inputs(fit):
    """Prepare passive kernels, costs and M matrices once for a single arm."""
    if fit.invalid_support_detected:
        P_lo = fit.tabular_table.P_lo_csr
        P_lo = P_lo.copy() if P_lo is not None else sp.csr_matrix((fit.N, fit.N))
    else:
        P_lo = fit.lower_P_lo_csr.copy()
    P_lo.eliminate_zeros()
    pes = (P_lo, fit.q_hi, _synthesis_matrix(P_lo, fit.q_hi, fit.lam))

    if not (fit.trans_cert.gof_passed and fit.kg_row_table is not None and fit.cost_cert.gof_passed):
        return pes, None
    q_map = np.clip(fit.cost_cert.q_hat_kg, fit.q_lo, fit.q_hi)
    P_map = fit.kg_row_table.P_hat_csr.copy()
    P_map.eliminate_zeros()
    empty = np.diff(P_map.indptr) == 0
    if np.any(empty):
        P_map = (P_map + fit.tabular_table.P_hat_csr.multiply(empty[:, None])).tocsr()
        P_map.eliminate_zeros()
    P_map.sort_indices()
    return pes, (P_map, q_map, _synthesis_matrix(P_map, q_map, fit.lam))


def _prepare_portal_arm(fit):
    t_init = time.perf_counter()
    pes, map_inputs = _prepare_synthesis_inputs(fit)
    t_portal = time.perf_counter()
    planner = copy(fit)
    planner.dec = discover_spectral_portals_from_trajectories(
        fit.full_dataset.trans_counts, max_rooms=10, min_room_size=max(20, fit.N // 35)
    )
    eye = sp.eye(fit.N, format="csr")

    def channel(M):
        A = (eye - M).tocsr()
        A.sort_indices()
        return _SingleMMatrixPortalChannel(A, planner.dec, b_source=None, enable_pou_conservation=True)

    planner.M_pes_kg = pes[2]
    planner.M_map_kg = map_inputs[2] if map_inputs is not None else None
    planner.pes_portal_chan = channel(planner.M_pes_kg)
    planner.map_portal_chan = channel(planner.M_map_kg) if planner.M_map_kg is not None else None
    t_done = time.perf_counter()
    return planner, 1000.0 * (t_done - t_init), 1000.0 * (t_done - t_portal)


def synthesize_full_state_cole_hopf_policy(
    P_policy_csr: sp.csr_matrix,
    q_vec: np.ndarray,
    lam: float,
    goal_mask: np.ndarray,
    s0: int,
    *,
    linear_solver: str = "krylov",
    M_mat: Optional[sp.csr_matrix] = None,
) -> Tuple[Optional[sp.csr_matrix], Dict[str, Any]]:
    """Synthesizes a proper full-state Cole-Hopf policy on `X_G = S \\ G` using either:
      - `linear_solver == "krylov"`: Iterative `BiCGSTAB` (with `GMRES(callback_type='pr_norm')`
        fallback) + Jacobi diagonal preconditioning (`0` `splu` factorizations), or
      - `linear_solver == "splu"`: Fresh per-query `scipy.sparse.linalg.splu` sparse LU factorization.

    Follows the exact positivity & relative-residual contract of `_synthesize_clean_mmatrix_policy`:
    solves `(I - M_{rr}) z_r = b_g` first; if binary64 dynamic range causes `min(z_r) <= 1e-200` or
    componentwise relative residual `> 1e-6`, continues in `O(1)` `V`-space (`V = -lam * log z >= 0`)
    via warm-started Howard/Newton linear solves `(I - Pi_{rr}) V_r = step_cost`.
    """
    if linear_solver not in ("krylov", "splu"):
        raise ValueError(f"Unsupported linear_solver={linear_solver!r}; expected 'krylov' or 'splu'.")
    t0 = time.perf_counter()
    gm = np.asarray(goal_mask, dtype=bool)
    N = len(gm)
    q_arr = np.asarray(q_vec, dtype=float)
    if M_mat is None:
        M_mat = _synthesis_matrix(P_policy_csr, q_arr, float(lam))

    stats: Dict[str, Any] = {
        "linear_solver": linear_solver,
        "synth_ms": 0.0,
        "splu_factor_ms": 0.0,
        "synthesis_splu_calls": 0,
        "linear_solve_ms": 0.0,
        "n_linear_solves": 0,
        "krylov_iters": 0,
        "max_splu_factor_bytes": 0,
        "used_v_space_continuation": False,
    }
    if bool(gm[s0]):
        stats["synth_ms"] = 1000.0 * (time.perf_counter() - t0)
        return None, stats
    reach_all = backward_reachable_mask(P_policy_csr, gm)
    if not bool(reach_all[s0]):
        stats["synth_ms"] = 1000.0 * (time.perf_counter() - t0)
        return None, stats

    def _solve_linear(Sys_csr: sp.csr_matrix, rhs: np.ndarray, x0: Optional[np.ndarray], rtol: float) -> np.ndarray:
        stats["n_linear_solves"] += 1
        if linear_solver == "splu":
            Sys_csc = Sys_csr.tocsc()
            tf = time.perf_counter()
            lu = spla.splu(Sys_csc)
            stats["synthesis_splu_calls"] += 1
            stats["splu_factor_ms"] += 1000.0 * (time.perf_counter() - tf)
            stats["max_splu_factor_bytes"] = max(stats["max_splu_factor_bytes"], _superlu_factor_bytes(lu))
            ts = time.perf_counter()
            sol = lu.solve(rhs)
            stats["linear_solve_ms"] += 1000.0 * (time.perf_counter() - ts)
            return sol

        ts = time.perf_counter()
        d_inv = 1.0 / np.maximum(Sys_csr.diagonal(), 1e-12)
        M_prec = spla.LinearOperator(Sys_csr.shape, matvec=lambda v: d_inv * v, dtype=float)
        it_cnt = [0]
        sol, info = spla.bicgstab(
            Sys_csr,
            rhs,
            x0=x0,
            rtol=rtol,
            atol=1e-14,
            maxiter=800,
            M=M_prec,
            callback=lambda _xk: it_cnt.__setitem__(0, it_cnt[0] + 1),
        )
        if info != 0 or not np.all(np.isfinite(sol)):
            sol, info = spla.gmres(
                Sys_csr,
                rhs,
                x0=x0,
                rtol=rtol,
                atol=1e-14,
                restart=30,
                maxiter=15,
                M=M_prec,
                callback=lambda _xk: it_cnt.__setitem__(0, it_cnt[0] + 1),
                callback_type="pr_norm",
            )
        stats["krylov_iters"] += int(it_cnt[0])
        stats["linear_solve_ms"] += 1000.0 * (time.perf_counter() - ts)
        return sol

    ext = np.flatnonzero(~gm)
    ext_r = np.flatnonzero((~gm) & reach_all)
    n_r = len(ext_r)
    P_ext = P_policy_csr[ext].tocsr()
    P_ext.sum_duplicates()
    P_ext.eliminate_zeros()
    active = reach_all[ext]
    P_active = P_ext[active].tocsr()
    P_active.data[P_active.data <= 0.0] = 0.0
    P_active.eliminate_zeros()

    P_coo = P_active.tocoo()
    log_m = np.log(P_coo.data) - (q_arr[ext_r] / float(lam))[P_coo.row]
    to_g = gm[P_coo.col]
    log_b = np.full(n_r, -np.inf)
    np.logaddexp.at(log_b, P_coo.row[to_g], log_m[to_g])
    src = np.flatnonzero(np.isfinite(log_b))
    if len(src) == 0:
        stats["synth_ms"] = 1000.0 * (time.perf_counter() - t0)
        return None, stats

    ext_loc = np.full(N, -1, dtype=np.int64)
    ext_loc[ext_r] = np.arange(n_r, dtype=np.int64)
    on_e = ext_loc[P_coo.col] >= 0
    G_rev = sp.csr_matrix(
        (
            np.concatenate([np.maximum(-log_m[on_e], 1e-14), np.maximum(-log_b[src], 1e-14)]),
            (
                np.concatenate([ext_loc[P_coo.col[on_e]], np.full(len(src), n_r, dtype=np.int64)]),
                np.concatenate([P_coo.row[on_e], src]),
            ),
        ),
        shape=(n_r + 1, n_r + 1),
    )
    ell_dijk = cs_dijkstra(G_rev, directed=True, indices=n_r)[:n_r]
    if not np.all(np.isfinite(ell_dijk)):
        stats["synth_ms"] = 1000.0 * (time.perf_counter() - t0)
        return None, stats

    # Only attempt single-shot z-space solve when dynamic range fits inside binary64 relative tolerance
    # (for splu up to ~400 nepers; for unscaled Krylov up to ~22 nepers so ||r||_2 never swamps min(z_r)).
    z_range_limit = 420.0 if linear_solver == "splu" else 22.0
    z_ok = False
    z_r: Optional[np.ndarray] = None
    if float(np.max(ell_dijk)) <= z_range_limit:
        M_sub = M_mat[ext_r]
        M_rr = M_sub[:, ext_r].tocsr()
        b_g = np.asarray(M_sub[:, gm].sum(axis=1)).ravel()
        Sys_z = sp.eye(n_r, format="csr") - M_rr
        try:
            z_sol = _solve_linear(Sys_z, b_g, x0=np.exp(-np.minimum(ell_dijk, 700.0)), rtol=1e-11)
            if np.all(np.isfinite(z_sol)) and np.all(z_sol > 1e-200):
                z_r = np.minimum(1.0, z_sol)
                for _ in range(3):
                    z_r = np.minimum(1.0, np.asarray(M_rr @ z_r).ravel() + b_g)
                rhs_chk = np.asarray(M_rr @ z_r).ravel() + b_g
                rel_res = float(np.max(np.abs(rhs_chk - z_r) / np.maximum(z_r, 1e-300)))
                z_ok = bool(np.all(z_r > 0.0) and math.isfinite(rel_res) and rel_res <= 1e-6)
        except (RuntimeError, np.linalg.LinAlgError):
            z_ok = False

    if z_ok and z_r is not None:
        z_sub = np.zeros(N, dtype=float)
        z_sub[gm] = 1.0
        z_sub[ext_r] = z_r
        Pi_csr = build_log_scaled_policy_csr(M_mat, z_sub, gm)
        stats["synth_ms"] = 1000.0 * (time.perf_counter() - t0)
        return Pi_csr, stats

    # O(1)-scaled V-space Howard/Newton continuation (`V_r >= 0`, Eisenstat-Walker forcing for Krylov)
    stats["used_v_space_continuation"] = True
    V_r = np.maximum(0.0, float(lam) * ell_dijk)
    V_full = np.full(N, np.inf)
    V_full[gm] = 0.0
    V_full[ext_r] = V_r
    starts = P_active.indptr[:-1]
    row_ids = np.repeat(np.arange(n_r, dtype=np.int64), np.diff(P_active.indptr))
    log_p = np.log(P_active.data)
    q_scaled = q_arr[ext_r] / float(lam)
    pi_data: Optional[np.ndarray] = None

    for iteration in range(12):
        log_w = log_p - V_full[P_active.indices] / float(lam)
        max_log_w = np.maximum.reduceat(log_w, starts)
        if np.any(~np.isfinite(max_log_w)):
            stats["synth_ms"] = 1000.0 * (time.perf_counter() - t0)
            return None, stats
        rel_w = np.exp(log_w - max_log_w[row_ids])
        sum_w = np.add.reduceat(rel_w, starts)
        pi_data = rel_w / sum_w[row_ids]
        bellman_v = float(lam) * (q_scaled - (max_log_w + np.log(sum_w)))
        residual = float(np.max(np.abs(bellman_v - V_r))) / float(lam)
        if math.isfinite(residual) and residual <= 1e-6:
            break
        if iteration == 11:
            stats["synth_ms"] = 1000.0 * (time.perf_counter() - t0)
            return None, stats
        pos_pi = pi_data > 0.0
        kl_terms = np.zeros_like(pi_data)
        kl_terms[pos_pi] = pi_data[pos_pi] * (np.log(pi_data[pos_pi]) - log_p[pos_pi])
        step_cost = q_arr[ext_r] + float(lam) * np.add.reduceat(kl_terms, starts)
        Pi_active = sp.csr_matrix((pi_data, P_active.indices, P_active.indptr), shape=P_active.shape)
        Sys_v = sp.eye(n_r, format="csr") - Pi_active[:, ext_r]
        try:
            V_nxt = _solve_linear(Sys_v, step_cost, x0=V_r, rtol=1e-9)
        except (RuntimeError, np.linalg.LinAlgError):
            stats["synth_ms"] = 1000.0 * (time.perf_counter() - t0)
            return None, stats
        if np.any(~np.isfinite(V_nxt)) or np.any(V_nxt < -1e-7):
            stats["synth_ms"] = 1000.0 * (time.perf_counter() - t0)
            return None, stats
        V_r = np.maximum(0.0, V_nxt)
        V_full[ext_r] = V_r

    assert pi_data is not None
    active_deg = np.zeros(len(ext), dtype=np.int64)
    active_deg[active] = np.diff(P_active.indptr)
    Pi_csr = sp.csr_matrix((pi_data, P_active.indices.copy(), np.r_[0, active_deg.cumsum()]), shape=P_ext.shape)
    if not np.all(active):
        P_other = P_ext.multiply((~active)[:, None]).tocsr()
        row_mass = np.asarray(P_other.sum(axis=1)).ravel()
        Pi_csr = (Pi_csr + sp.diags(1.0 / np.where(row_mass > 0.0, row_mass, 1.0)) @ P_other).tocsr()
    Pi_csr.eliminate_zeros()
    Pi_csr.sort_indices()
    stats["synth_ms"] = 1000.0 * (time.perf_counter() - t0)
    return Pi_csr, stats


def _propose_one_row_bellman_step(fit, opt_table, base_pi, gm, s0):
    """Generate the frozen polishing algorithm's one-step proposal on one table."""
    ext = np.flatnonzero(~gm)
    degrees = np.zeros(fit.N, dtype=np.int64)
    degrees[ext] = np.diff(base_pi.indptr)
    anchor_graph = sp.csr_matrix(
        (base_pi.data, base_pi.indices, np.r_[0, degrees.cumsum()]), shape=(fit.N, fit.N)
    )
    reached = breadth_first_order(anchor_graph, s0, directed=True, return_predecessors=False)
    active = np.sort(reached[~gm[reached]])
    if len(active) == 0:
        return None
    reach_opt = backward_reachable_mask(opt_table.P_hat_csr, gm)
    opt_valid = (~gm) & reach_opt & np.isfinite(opt_table.kl_radii_hi) & (np.diff(opt_table.P_hat_csr.indptr) > 0)
    if not opt_valid[s0]:
        return None
    active = np.flatnonzero(opt_valid) if np.all(opt_valid[active]) else active[opt_valid[active]]
    rows = np.searchsorted(ext, active)
    cur_sub = base_pi[rows].tocsr()
    c_eval = _row_step_costs_from_table(fit.tabular_table, active, cur_sub, fit.lam, outward_round=False)
    if fit.kg_row_table is not None:
        c_kg = _row_step_costs_from_table(fit.kg_row_table, active, cur_sub, fit.lam, outward_round=False)
        c_eval = np.minimum(c_eval, c_kg)
    if not np.all(np.isfinite(c_eval)):
        return None
    off = cur_sub[:, active].tocsr()
    off.setdiag(0.0)
    off.eliminate_zeros()
    outgoing = np.asarray(off.sum(axis=1)).ravel() + np.asarray(cur_sub[:, gm].sum(axis=1)).ravel()
    if np.any(outgoing <= 0.0):
        return None
    system = (sp.diags(outgoing, format="csr") - off).tocsc()
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("error")
            v_active = spla.spsolve(system, c_eval)
    except (RuntimeError, ValueError, spla.MatrixRankWarning):
        return None
    if not np.all(np.isfinite(v_active)) or float(np.min(v_active)) < -1e-9:
        return None
    values = np.full(fit.N, math.inf)
    values[gm] = 0.0
    values[active] = np.maximum(0.0, v_active)
    empirical = opt_table.P_hat_csr[active].tocsr()
    floors = opt_table.P_lo_csr[active].tocsr() if opt_table.intersect_clopper_pearson else None
    try:
        improved = _greedy_rows(empirical, floors, opt_table.kl_radii_hi[active], values, fit.lam)
    except (ArithmeticError, RuntimeError, ValueError):
        return None
    untouched = base_pi.copy()
    row_mask = np.zeros(len(ext), dtype=bool)
    row_mask[rows] = True
    untouched.data[np.repeat(row_mask, np.diff(base_pi.indptr))] = 0.0
    untouched.eliminate_zeros()
    degrees = np.zeros(len(ext), dtype=np.int64)
    degrees[rows] = np.diff(improved.indptr)
    proposal = sp.csr_matrix((improved.data, improved.indices, np.r_[0, degrees.cumsum()]), shape=base_pi.shape)
    proposal = proposal + untouched
    proposal.sum_duplicates()
    proposal.sort_indices()
    return proposal


def _polish_one_round(fit, anchor, gm, s0):
    """Apply the frozen one-proposal budget with independently timed synthesis and evaluation."""
    if anchor is None or gm[s0]:
        return None, 0, 0.0, 0.0

    def certify(policy):
        return evaluate_kriging_green_policy_upper_bound(
            fit.tabular_table, fit.kg_row_table, policy, gm, 0.0, s0, fit.lam, outward_higham_certify=True
        )[0]

    t0 = time.perf_counter()
    u_anchor = certify(anchor)
    cert_ms = 1000.0 * (time.perf_counter() - t0)
    if not math.isfinite(u_anchor):
        return None, 0, 0.0, cert_ms

    t0 = time.perf_counter()
    base_pi = anchor.tocsr(copy=True)
    base_pi.sum_duplicates()
    base_pi.sort_indices()
    base_pi.eliminate_zeros()
    proposal = None
    for table in (fit.kg_row_table, fit.tabular_table):
        if table is not None:
            proposal = _propose_one_row_bellman_step(fit, table, base_pi, gm, s0)
            if proposal is not None:
                break
    synth_ms = 1000.0 * (time.perf_counter() - t0)
    if proposal is None:
        return base_pi, 0, synth_ms, cert_ms

    t0 = time.perf_counter()
    u_proposal = certify(proposal)
    cert_ms += 1000.0 * (time.perf_counter() - t0)
    return (proposal if math.isfinite(u_proposal) and u_proposal < u_anchor else base_pi), 1, synth_ms, cert_ms


def _certify_and_package_candidates(
    pl: KrigingGreenSPQLPlanner,
    *,
    Pi_pes: Optional[sp.csr_matrix],
    Pi_map: Optional[sp.csr_matrix],
    s0: int,
    gm: np.ndarray,
    phi_goal: float,
    lo_info: Dict[str, Any],
    synth_ms: float,
    extra: Dict[str, Any],
    polish_cert_ms: float = 0.0,
) -> Dict[str, Any]:
    """Certify `(Pi_pes, Pi_map)` via `evaluate_global_coupled_policy_upper_bound` and emit oracle-ready dict."""
    t_cert0 = time.perf_counter()
    u_pes_best, info_row = (
        evaluate_global_coupled_policy_upper_bound(
            pl.tabular_table, pl.cost_cert, pl.trans_cert, Pi_pes, gm, float(phi_goal), s0, pl.lam
        )
        if Pi_pes is not None
        else (math.inf, {"U_global": math.inf, "U_row": math.inf})
    )
    u_map_best, info_map = (
        evaluate_global_coupled_policy_upper_bound(
            pl.tabular_table, pl.cost_cert, pl.trans_cert, Pi_map, gm, float(phi_goal), s0, pl.lam
        )
        if Pi_map is not None
        else (math.inf, {"U_global": math.inf, "U_row": math.inf})
    )
    global_cert_ms = 1000.0 * (time.perf_counter() - t_cert0)
    upper_cert_ms = global_cert_ms + polish_cert_ms
    policy_solve_ms = float(synth_ms + upper_cert_ms)
    lower_ms = float(lo_info["lower_bound_ms"])

    lo_cert = float(lo_info["L"])
    lo_direct = float(lo_info["L_direct"])
    lo_row = float(lo_info["L_row"])

    if u_map_best < u_pes_best:
        Pi_out = Pi_map
        u_cert = float(u_map_best)
        u_glob = float(info_map["U_global"])
        sel_cand = "map"
        u_status = "certified_map_coupled"
    else:
        Pi_out = Pi_pes
        u_cert = float(u_pes_best)
        u_glob = float(info_row["U_global"])
        sel_cand = "row_robust"
        u_status = "certified_row_robust" if math.isfinite(u_cert) else "certificate_unavailable"

    u_row_only = min(float(info_row["U_row"]), float(info_map["U_row"]))
    Pi_row_only = Pi_pes if float(info_row["U_row"]) <= float(info_map["U_row"]) else Pi_map

    info_row_b = _candidate_breakdown(info_row)
    info_map_b = _candidate_breakdown(info_map)
    selected_info = info_map_b if sel_cand == "map" else info_row_b

    width = (
        float(np.nextafter(u_cert - lo_cert, np.inf))
        if (math.isfinite(u_cert) and math.isfinite(lo_cert) and u_cert > lo_cert)
        else (0.0 if u_cert == lo_cert else math.inf)
    )
    width_row = (
        float(np.nextafter(u_row_only - lo_row, np.inf))
        if (math.isfinite(u_row_only) and math.isfinite(lo_row) and u_row_only > lo_row)
        else math.inf
    )

    return {
        "Pi_ext_csr": Pi_out,
        "Pi_row_csr": Pi_row_only,
        "Pi_row_cand_csr": Pi_pes,
        "Pi_map_csr": Pi_map,
        "policy_sha256": _canonical_policy_sha256(Pi_out) if Pi_out is not None else "",
        "row_policy_sha256": _canonical_policy_sha256(Pi_row_only) if Pi_row_only is not None else "",
        "row_cand_policy_sha256": _canonical_policy_sha256(Pi_pes) if Pi_pes is not None else "",
        "map_policy_sha256": _canonical_policy_sha256(Pi_map) if Pi_map is not None else "",
        "selected_candidate": sel_cand,
        "row_cand_available": bool(Pi_pes is not None and math.isfinite(u_pes_best)),
        "map_available": bool(Pi_map is not None and math.isfinite(u_map_best)),
        "U": u_cert,
        "U_global": u_glob,
        "U_row": u_row_only,
        "U_row_cand": float(u_pes_best),
        "U_map_cand": float(u_map_best),
        "U_map_global": float(info_map_b["U_global"]),
        "L": lo_cert,
        "L_direct": lo_direct,
        "L_row": lo_row,
        "width": width,
        "width_row": width_row,
        "within_eps_tol": bool(width <= pl.eps_tol),
        "solver_status": u_status,
        "U_tabular_row": float(selected_info["U_tabular_row"]),
        "U_struct_row": float(selected_info["U_struct_row"]),
        "info_row": info_row_b,
        "info_map": info_map_b,
        "cache_key_sha256": lo_info["cache_key_sha256"],
        "lower_bound_ms": lower_ms,
        "policy_synth_ms": float(synth_ms),
        "upper_cert_ms": float(upper_cert_ms),
        "synthesis_only_s": synth_ms / 1000.0,
        "cert_eval_s": upper_cert_ms / 1000.0,
        "global_cert_eval_s": global_cert_ms / 1000.0,
        "polish_cert_eval_s": polish_cert_ms / 1000.0,
        "policy_solve_ms": policy_solve_ms,
        "single_query_ms": lower_ms + policy_solve_ms,
        "amortized_query_ms": policy_solve_ms + 0.5 * lower_ms,
        "query_ms": policy_solve_ms,
        **extra,
    }


def compute_crossover_k_star(
    pq_init_s: float,
    pq_per_query_s: float,
    comp_init_s: float,
    comp_per_query_s: float,
) -> Dict[str, Any]:
    """Exact inclusive break-even crossover regime for the represented timing inputs.

    `K_star` is the smallest integer `K >= 1` such that `PQ_total(K) <= Comp_total(K)`
    when `PQ` is faster per query (or equal per query with equal or lower setup). `K_max` is the
    inclusive upper endpoint of a finite window in which `PQ` is at least as fast.
    """
    pq_setup, pq_query, comp_setup, comp_query = map(
        Fraction, (pq_init_s, pq_per_query_s, comp_init_s, comp_per_query_s)
    )
    init_excess = pq_setup - comp_setup
    per_query_saving = comp_query - pq_query

    exact_k = exact_k_max = None
    if per_query_saving > 0:
        exact_k = max(1, int(math.ceil(init_excess / per_query_saving)))
        regime = "always_faster" if exact_k == 1 else "overtakes_at_K_star"
    elif per_query_saving == 0 and init_excess <= 0:
        exact_k = 1
        regime = "identical_costs" if init_excess == 0 else "always_faster"
    elif per_query_saving < 0 and init_excess <= per_query_saving:
        exact_k_max = int(init_excess // per_query_saving)
        regime = "wins_up_to_K_max"
    else:
        regime = "never_faster"

    grid_first_k: Optional[int] = None
    speedup_by_k: Dict[str, float] = {}
    for k in THROUGHPUT_KS:
        pq_tot = pq_setup + k * pq_query
        comp_tot = comp_setup + k * comp_query
        ratio = (comp_tot / pq_tot) if pq_tot > 0 else math.inf
        speedup_by_k[str(k)] = float(ratio)
        if grid_first_k is None and (pq_tot <= comp_tot) and regime != "never_faster":
            grid_first_k = int(k)

    return {
        "crossover_regime": regime,
        "exact_K_star": exact_k,
        "exact_K_max": exact_k_max,
        "grid_first_K_star": grid_first_k,
        "pq_init_excess_s": float(init_excess),
        "pq_per_query_saving_s": float(per_query_saving),
        "asymptotic_speedup_ratio": (
            float(comp_per_query_s / pq_per_query_s) if pq_per_query_s > 0.0 else None
        ),
        "speedup_at_K24": speedup_by_k["24"],
        "speedup_at_K100": speedup_by_k["100"],
        "speedup_at_K500": speedup_by_k["500"],
        "speedup_by_K": speedup_by_k,
    }


compute_exact_crossover_k = compute_crossover_k_star


def _build_amortization_curve(init_s: float, query_s: float) -> Dict[str, Any]:
    by_k: Dict[str, Any] = {}
    for k in THROUGHPUT_KS:
        tot = float(init_s) + k * float(query_s)
        by_k[str(k)] = {
            "K": int(k),
            "total_s": float(tot),
            "amortized_per_query_s": float(tot / k),
        }
    return {"init_s": float(init_s), "per_query_s": float(query_s), "by_K": by_k}


def _evaluate_exp6_instance(job: Dict[str, Any]) -> Dict[str, Any]:
    enforce_single_thread_env(force=True)
    t_inst = time.perf_counter()
    scale_key = str(job["scale_key"])
    domain = str(job["domain"])
    seed = int(job["seed"])
    steps = int(job["steps"])
    n_tasks = int(job["n_tasks"])
    goal_radius_nodes = int(job["goal_radius_nodes"])
    delta = float(job["delta"])
    eps_tol = float(job["eps_tol"])

    if domain == "fulfillment":
        spec = build_multi_hub_fulfillment_ssp(seed=seed, small_smoke=bool(job.get("small_smoke", False)))
        env: UnknownDiscreteKLEnv = spec.env
        split = collect_chronological_split_passive(
            env, total_steps=steps, prefix_frac=0.50, episode_len=90, seed=seed + 400
        )
        ds_full = split.full_dataset
        tasks = sample_fulfillment_od_tasks(
            spec, n_tasks=n_tasks, seed=seed + 800, goal_radius_nodes=goal_radius_nodes
        )
    elif domain == "cave3d":
        gn = int(job["gn"])
        env = build_curved_3d_cave_env(seed=seed, gn=gn)
        split = collect_chronological_split_passive(
            env, total_steps=steps, prefix_frac=0.20, episode_len=100, seed=seed + 300
        )
        ds_full = split.full_dataset
        tasks = sample_unseen_goal_tasks(
            env, n_tasks=n_tasks, seed=seed + 600, goal_radius_nodes=goal_radius_nodes, avoid_states=None
        )
    else:
        raise ValueError(f"Unsupported domain={domain!r}.")

    sup_true = (env.P_true > 0).astype(float).tocsr()
    sup_true.sort_indices()

    t_stat = time.perf_counter()
    pl = _KnownSupportCertificateFit(ds_full, env.coords, sup_true, delta, eps_tol)
    stat_init_ms = 1000.0 * (time.perf_counter() - t_stat)

    pq_arms = {}
    fs_arms = {}
    solver_init_ms = {}
    portal_setup_ms = {}
    for arm in ALL_SOLVER_ARMS:
        if arm in (ARM_PQ_0RD, ARM_PQ_1RD):
            pq_arms[arm], solver_init_ms[arm], portal_setup_ms[arm] = _prepare_portal_arm(pl)
        else:
            t_fs_init = time.perf_counter()
            fs_arms[arm] = _prepare_synthesis_inputs(pl)
            solver_init_ms[arm] = 1000.0 * (time.perf_counter() - t_fs_init)
            portal_setup_ms[arm] = 0.0
    pq0 = pq_arms[ARM_PQ_0RD]
    dec_0 = pq0.dec
    pq_factor_bytes = _portal_channel_factor_bytes(pq0.pes_portal_chan) + _portal_channel_factor_bytes(pq0.map_portal_chan)

    verified_by_arm: Dict[str, List[Dict[str, Any]]] = {arm: [] for arm in ALL_SOLVER_ARMS}
    max_direct_splu_bytes = 0
    v_star_cache: Dict[int, Tuple[Any, Any]] = {}

    def synthesize_fs(inputs, gm, s0, solver):
        if inputs is None:
            return None, {"splu_factor_ms": 0.0, "synthesis_splu_calls": 0, "krylov_iters": 0,
                          "n_linear_solves": 0, "max_splu_factor_bytes": 0}
        passive, q, operator = inputs
        return synthesize_full_state_cole_hopf_policy(passive, q, pl.lam, gm, s0, linear_solver=solver, M_mat=operator)

    for t_idx, (s0, gm) in enumerate(tasks):
        lo_pair = pl.certify_lower_bounds_pair(s0, gm, include_row_kl_bound=True)
        for arm in ALL_SOLVER_ARMS:
            t_synth = time.perf_counter()
            if arm in pq_arms:
                pq = pq_arms[arm]
                pi_pes, dofs, lu_rhs = pq._synthesize_coarse_on_channel(pq.pes_portal_chan, pq.M_pes_kg, s0, gm, 0.0, 8, 256)
                pi_map = None
                if pq.map_portal_chan is not None:
                    pi_map, map_dofs, map_rhs = pq._synthesize_coarse_on_channel(
                        pq.map_portal_chan, pq.M_map_kg, s0, gm, 0.0, 8, 256
                    )
                    dofs = max(dofs, map_dofs)
                    lu_rhs += map_rhs
                extra = {"active_portal_dofs": int(dofs), "query_lu_rhs": int(lu_rhs)}
            else:
                pes, map_inputs = fs_arms[arm]
                solver = "krylov" if arm == ARM_FS_KRYLOV_0RD else "splu"
                pi_pes, st_pes = synthesize_fs(pes, gm, s0, solver)
                pi_map, st_map = synthesize_fs(map_inputs, gm, s0, solver)
                extra = {key: st_pes[key] + st_map[key] for key in (
                    "synthesis_splu_calls", "splu_factor_ms", "krylov_iters", "n_linear_solves",
                )}
                if arm == ARM_DIRECT_SPLU_0RD:
                    max_direct_splu_bytes = max(
                        max_direct_splu_bytes, st_pes["max_splu_factor_bytes"] + st_map["max_splu_factor_bytes"]
                    )
            synth_ms = 1000.0 * (time.perf_counter() - t_synth)
            polish_cert_ms = 0.0
            if arm in (ARM_PQ_1RD, ARM_FS_1RD):
                pi_pes, proposals, polish_synth_ms, polish_cert_ms = _polish_one_round(pl, pi_pes, gm, s0)
                synth_ms += polish_synth_ms
                extra["improvement_proposals_evaluated"] = proposals

            raw = _certify_and_package_candidates(
                pl, Pi_pes=pi_pes, Pi_map=pi_map, s0=s0, gm=gm, phi_goal=0.0, lo_info=lo_pair,
                synth_ms=synth_ms, polish_cert_ms=polish_cert_ms, extra=extra,
            )
            ver = verify_planner_mode_result_zero_slack(
                env, sup_true, s0, gm, raw, v_star_cache=v_star_cache, cache_key=t_idx
            )
            ver.update({key: raw[key] for key in (
                "policy_synth_ms", "upper_cert_ms", "synthesis_only_s", "cert_eval_s",
                "global_cert_eval_s", "polish_cert_eval_s",
            )})
            ver.update(extra)
            verified_by_arm[arm].append(ver)

    arms_out: Dict[str, Any] = {}
    for arm_key in ALL_SOLVER_ARMS:
        setup_ms = solver_init_ms[arm_key]
        total_init_ms = stat_init_ms + setup_ms
        records = verified_by_arm[arm_key]
        s_ver = summarize_verified_task_records(records)
        mean_synth_ms = float(np.mean([r["policy_synth_ms"] for r in records]))
        mean_ucert_ms = float(np.mean([r["upper_cert_ms"] for r in records]))
        mean_psolve_ms = float(s_ver["mean_policy_solve_ms"])
        mean_squery_ms = float(s_ver["mean_single_query_ms"])

        arms_out[arm_key] = {
            "solver_init_ms": setup_ms,
            "portal_setup_s": portal_setup_ms[arm_key] / 1000.0,
            "total_init_ms": float(total_init_ms),
            "mean_policy_synth_ms": mean_synth_ms,
            "mean_upper_cert_ms": mean_ucert_ms,
            "synthesis_only_s": mean_synth_ms / 1000.0,
            "cert_eval_s": mean_ucert_ms / 1000.0,
            "mean_policy_solve_ms": mean_psolve_ms,
            "mean_single_query_ms": mean_squery_ms,
            "amortization_synth_only": _build_amortization_curve(setup_ms / 1000.0, mean_synth_ms / 1000.0),
            "amortization_certified_policy": _build_amortization_curve(total_init_ms / 1000.0, mean_psolve_ms / 1000.0),
            "amortization_full_query": _build_amortization_curve(total_init_ms / 1000.0, mean_squery_ms / 1000.0),
            "summary": s_ver,
            "tasks": verified_by_arm[arm_key],
        }

    return {
        "scale_key": scale_key,
        "domain": domain,
        "seed": seed,
        "gn": job.get("gn"),
        "n_states": int(env.n_states),
        "n_directed_edges": int(sup_true.nnz),
        "n_rooms": len(dec_0.room_nodes),
        "n_portals": len(dec_0.portal_nodes_loc),
        "n_separator_nodes": int(len(dec_0.gamma_nodes)),
        "separator_fraction": float(len(dec_0.gamma_nodes) / env.n_states),
        "pq_factor_mib": float(pq_factor_bytes / (1024.0 * 1024.0)),
        "direct_splu_two_channel_mib": float(max_direct_splu_bytes / (1024.0 * 1024.0)),
        "stat_init_ms": float(stat_init_ms),
        "pq_solver_init_ms": solver_init_ms[ARM_PQ_0RD],
        "fs_solver_init_ms": solver_init_ms[ARM_FS_KRYLOV_0RD],
        "steps": steps,
        "n_tasks": len(tasks),
        "full_dataset_sha256": _dataset_sha256(ds_full),
        "post_seal_witnesses": post_seal_structural_witnesses(env, pl),
        "arms": arms_out,
        "wall_clock_s": float(time.perf_counter() - t_inst),
    }


def _aggregate_scale(scale_key: str, inst_list: Sequence[Dict[str, Any]]) -> Dict[str, Any]:
    pooled_arms: Dict[str, Any] = {}
    viols = 0
    undec = 0
    passes = 0

    mean_stat_init_s = float(np.mean([r["stat_init_ms"] for r in inst_list])) / 1000.0
    mean_pq_init_s = float(np.mean([r["pq_solver_init_ms"] for r in inst_list])) / 1000.0
    mean_fs_init_s = float(np.mean([r["fs_solver_init_ms"] for r in inst_list])) / 1000.0

    for arm_key in ALL_SOLVER_ARMS:
        all_tasks = [t for r in inst_list for t in r["arms"][arm_key]["tasks"]]
        s_arm = summarize_verified_task_records(all_tasks)
        viols += int(s_arm["zero_slack_violations"])
        undec += int(s_arm["undecided_checks"])
        passes += int(s_arm["oracle_pass_count"])

        arm_instances = [r["arms"][arm_key] for r in inst_list]
        sol_init_s = float(np.mean([a["solver_init_ms"] for a in arm_instances])) / 1000.0
        portal_setup_s = float(np.mean([a["portal_setup_s"] for a in arm_instances]))
        tot_init_s = mean_stat_init_s + sol_init_s
        synth_s = float(np.mean([float(t["policy_synth_ms"]) for t in all_tasks])) / 1000.0
        ucert_s = float(np.mean([float(t["upper_cert_ms"]) for t in all_tasks])) / 1000.0
        psolve_s = float(s_arm["mean_policy_solve_ms"]) / 1000.0
        squery_s = float(s_arm["mean_single_query_ms"]) / 1000.0

        pooled_arms[arm_key] = {
            "solver_init_s": sol_init_s,
            "portal_setup_s": portal_setup_s,
            "total_init_s": tot_init_s,
            "mean_policy_synth_s": synth_s,
            "mean_upper_cert_s": ucert_s,
            "synthesis_only_s": synth_s,
            "cert_eval_s": ucert_s,
            "synthesis_splu_calls": sum(int(t["synthesis_splu_calls"]) for t in all_tasks) if arm_key in (ARM_FS_KRYLOV_0RD, ARM_DIRECT_SPLU_0RD) else None,
            "mean_policy_solve_s": psolve_s,
            "mean_single_query_s": squery_s,
            "amortization_synth_only": _build_amortization_curve(sol_init_s, synth_s),
            "amortization_certified_policy": _build_amortization_curve(tot_init_s, psolve_s),
            "amortization_full_query": _build_amortization_curve(tot_init_s, squery_s),
            "summary": s_arm,
        }

    pq0 = pooled_arms[ARM_PQ_0RD]
    kr0 = pooled_arms[ARM_FS_KRYLOV_0RD]
    lu0 = pooled_arms[ARM_DIRECT_SPLU_0RD]
    pq1 = pooled_arms[ARM_PQ_1RD]
    fs1 = pooled_arms[ARM_FS_1RD]

    crossovers = {
        "pq0_vs_fs_krylov0_synth_only": compute_crossover_k_star(
            pq0["solver_init_s"], pq0["mean_policy_synth_s"], kr0["solver_init_s"], kr0["mean_policy_synth_s"]
        ),
        "pq0_vs_direct_splu0_synth_only": compute_crossover_k_star(
            pq0["solver_init_s"], pq0["mean_policy_synth_s"], lu0["solver_init_s"], lu0["mean_policy_synth_s"]
        ),
        "pq1_vs_fs1_synth_only": compute_crossover_k_star(
            pq1["solver_init_s"], pq1["mean_policy_synth_s"], fs1["solver_init_s"], fs1["mean_policy_synth_s"]
        ),
        "pq0_vs_fs_krylov0_certified_policy": compute_crossover_k_star(
            pq0["total_init_s"], pq0["mean_policy_solve_s"], kr0["total_init_s"], kr0["mean_policy_solve_s"]
        ),
        "pq0_vs_direct_splu0_certified_policy": compute_crossover_k_star(
            pq0["total_init_s"], pq0["mean_policy_solve_s"], lu0["total_init_s"], lu0["mean_policy_solve_s"]
        ),
        "pq1_vs_fs1_certified_policy": compute_crossover_k_star(
            pq1["total_init_s"], pq1["mean_policy_solve_s"], fs1["total_init_s"], fs1["mean_policy_solve_s"]
        ),
        "pq0_vs_fs1_confirmation_pairing_full_query": compute_crossover_k_star(
            pq0["total_init_s"], pq0["mean_single_query_s"], fs1["total_init_s"], fs1["mean_single_query_s"]
        ),
    }

    return {
        "scale_key": scale_key,
        "domain": str(inst_list[0]["domain"]),
        "gn": inst_list[0]["gn"],
        "seeds": [int(r["seed"]) for r in inst_list],
        "mean_n_states": float(np.mean([r["n_states"] for r in inst_list])),
        "mean_directed_edges": float(np.mean([r["n_directed_edges"] for r in inst_list])),
        "mean_separator_nodes": float(np.mean([r["n_separator_nodes"] for r in inst_list])),
        "mean_separator_fraction": float(np.mean([r["separator_fraction"] for r in inst_list])),
        "mean_pq_factor_mib": float(np.mean([r["pq_factor_mib"] for r in inst_list])),
        "mean_direct_splu_mib": float(np.mean([r["direct_splu_two_channel_mib"] for r in inst_list])),
        "mean_stat_init_s": mean_stat_init_s,
        "mean_pq_solver_init_s": mean_pq_init_s,
        "mean_fs_solver_init_s": mean_fs_init_s,
        "total_tasks": int(sum(r["n_tasks"] for r in inst_list)),
        "oracle_pass_count": passes,
        "zero_slack_violations": viols,
        "undecided_checks": undec,
        "pooled_arms": pooled_arms,
        "crossovers": crossovers,
        "per_instance": list(inst_list),
    }


def build_exp6_scale_jobs(*, smoke: bool, seeds_per_scale: Optional[int] = None) -> List[Dict[str, Any]]:
    """Construct canonical scale specifications (`--smoke` `< 45s` vs `--full` up to `47^3` `N ~ 30,000`)."""
    if smoke:
        return [
            {
                "scale_key": "scale1_fulfillment_smoke",
                "domain": "fulfillment",
                "small_smoke": True,
                "seed": 7000,
                "steps": 15000,
                "n_tasks": 2,
                "goal_radius_nodes": 4,
                "delta": 0.05,
                "eps_tol": 0.15,
            },
            {
                "scale_key": "scale2_cave3d_18cubed_smoke",
                "domain": "cave3d",
                "gn": 18,
                "seed": 5000,
                "steps": 22000,
                "n_tasks": 2,
                "goal_radius_nodes": 5,
                "delta": 0.05,
                "eps_tol": 0.15,
            },
            {
                "scale_key": "scale3_cave3d_24cubed_smoke",
                "domain": "cave3d",
                "gn": 24,
                "seed": 5000,
                "steps": 40000,
                "n_tasks": 2,
                "goal_radius_nodes": 6,
                "delta": 0.05,
                "eps_tol": 0.15,
            },
        ]

    n_sd = 2 if seeds_per_scale is None else max(1, int(seeds_per_scale))
    f_seeds = (7000, 7001, 7002, 7003)[:n_sd]
    c_seeds = (5000, 5001, 5002, 5003)[:n_sd]

    jobs: List[Dict[str, Any]] = []
    for sd in f_seeds:
        jobs.append({
            "scale_key": "scale1_fulfillment_n2600",
            "domain": "fulfillment",
            "small_smoke": False,
            "seed": int(sd),
            "steps": 240000,
            "n_tasks": 16,
            "goal_radius_nodes": 8,
            "delta": 0.05,
            "eps_tol": 0.15,
        })
    for sd in c_seeds:
        jobs.append({
            "scale_key": "scale2_cave3d_38cubed_n15600",
            "domain": "cave3d",
            "gn": 38,
            "seed": int(sd),
            "steps": 460000,
            "n_tasks": 24,
            "goal_radius_nodes": 12,
            "delta": 0.05,
            "eps_tol": 0.15,
        })
    for sd in c_seeds:
        jobs.append({
            "scale_key": "scale3_cave3d_47cubed_n30000",
            "domain": "cave3d",
            "gn": 47,
            "seed": int(sd),
            "steps": 900000,
            "n_tasks": 24,
            "goal_radius_nodes": 16,
            "delta": 0.05,
            "eps_tol": 0.15,
        })
    return jobs


def run_exp6_pq_scale_crossover(
    *,
    smoke: bool = False,
    max_workers: int = 1,
    seeds_per_scale: Optional[int] = None,
    output_dir: Optional[Path] = None,
) -> Dict[str, Any]:
    """Execute Experiment 6 (`(N, K)` Computational Crossover Frontier)."""
    enforce_single_thread_env(force=True)
    t0 = time.perf_counter()
    pre_manifest = verify_frozen_packages_untouched()

    jobs = build_exp6_scale_jobs(smoke=smoke, seeds_per_scale=seeds_per_scale)
    workers = max(1, min(int(max_workers), len(jobs)))
    if workers == 1:
        raw_insts = [_evaluate_exp6_instance(j) for j in jobs]
    else:
        with ProcessPoolExecutor(max_workers=workers) as ex:
            raw_insts = list(ex.map(_evaluate_exp6_instance, jobs))

    scale_order: List[str] = []
    for j in jobs:
        if j["scale_key"] not in scale_order:
            scale_order.append(j["scale_key"])

    scales_out: Dict[str, Any] = {}
    for sk in scale_order:
        grp = sorted([r for r in raw_insts if r["scale_key"] == sk], key=lambda d: d["seed"])
        scales_out[sk] = _aggregate_scale(sk, grp)

    tot_passes = sum(int(s["oracle_pass_count"]) for s in scales_out.values())
    tot_viols = sum(int(s["zero_slack_violations"]) for s in scales_out.values())
    tot_undec = sum(int(s["undecided_checks"]) for s in scales_out.values())
    witness_passes = sum(
        all((r["post_seal_witnesses"].get(key) or {}).get("passed") is True
            for key in ("cost_contract", "transition_contract"))
        for r in raw_insts
    )
    all_witnesses_passed = bool(raw_insts) and witness_passes == len(raw_insts)
    all_zero_slack_verified = tot_viols == 0 and tot_undec == 0

    post_manifest = verify_frozen_packages_untouched()
    if pre_manifest["option_b_source_sha256"] != post_manifest["option_b_source_sha256"]:
        raise RuntimeError("Frozen Option B source digests changed during Experiment 6!")

    summary = sanitize_for_json({
        "experiment": "exp6_pq_scale_crossover",
        "smoke": bool(smoke),
        "K_grid": list(THROUGHPUT_KS),
        "key_speedup_Ks": list(KEY_SPEEDUP_KS),
        "max_workers": int(workers),
        "oracle_pass_count": tot_passes,
        "zero_slack_violations": tot_viols,
        "undecided_checks": tot_undec,
        "all_zero_slack_verified": all_zero_slack_verified,
        "all_witnesses_passed": all_witnesses_passed,
        "witness_passed_instances": witness_passes,
        "n_instances": len(raw_insts),
        "all_verified": all_zero_slack_verified and all_witnesses_passed,
        "scales": scales_out,
        "frozen_immutability_check": post_manifest,
        "wall_clock_s": float(time.perf_counter() - t0),
    })

    if output_dir is not None:
        out_p = Path(output_dir)
        json_sha = write_strict_json(out_p / "exp6_pq_scale_crossover.json", summary)
        md_sha = write_text_atomic(out_p / "exp6_pq_scale_crossover.md", format_exp6_markdown(summary))
        write_strict_json(
            out_p / "exp6_sha256_manifest.json",
            {
                "experiment": "exp6_pq_scale_crossover",
                "status": "PASS" if summary["all_verified"] else "FAIL_OR_UNDECIDED",
                "smoke": bool(smoke),
                "files_sha256": {
                    "exp6_pq_scale_crossover.json": json_sha,
                    "exp6_pq_scale_crossover.md": md_sha,
                },
                "source_sha256": sha256_file(Path(__file__).resolve()),
            },
        )
    return summary


def format_exp6_markdown(summary: Dict[str, Any]) -> str:
    lines = [
        "# Experiment 6 — Large-Scale `PQ` vs. `FS-Krylov` & `Direct-SPLU` `(N, K)` Crossover Frontier (Frontier 3)",
        "",
        f"- **Mode**: `{'smoke' if summary['smoke'] else 'full'}` | **Workers**: `{summary['max_workers']}` | **Elapsed**: `{_fmt(summary['wall_clock_s'], 2, suffix='s')}`",
        f"- **Zero-Slack Interval Oracle**: **`{summary['zero_slack_violations']}`** violations, **`{summary['undecided_checks']}`** undecided (`{summary['oracle_pass_count']}` checks passed)",
        f"- **Structural witnesses** passed on `{summary['witness_passed_instances']}/{summary['n_instances']}` instances.",
        "",
        "The shared statistical fit is timed once per instance. Solver setup includes sparse matrix assembly and, for each PQ arm, independent spectral decomposition and Schur setup. FS arms have zero portal setup time.",
        "",
        "FS-Krylov policy synthesis is LU-free. The frozen verifier uses the same certification routine across all arms, with a shared sparse-direct backend. Certification time includes its transpose solve and any acceptance checks for one-round row-Bellman proposals.",
        "",
    ]

    for sk, sd in summary["scales"].items():
        lines.extend([
            f"## Scale `{sk}` (`mean N = {_fmt(sd['mean_n_states'], 1)}`, `|Gamma|/N = {_fmt(sd['mean_separator_fraction'], 2, scale=100.0, suffix='%')}`, `PQ LUs = {_fmt(sd['mean_pq_factor_mib'], 2, suffix=' MiB')}` vs `Direct-SPLU = {_fmt(sd['mean_direct_splu_mib'], 2, suffix=' MiB')}`)",
            "",
            f"Mean shared statistical fit `{_fmt(sd['mean_stat_init_s'], 4, suffix=' s')}`.",
            "",
            "| Solver Arm | Solver Setup (s) | Portal Setup (s) | Synthesis Only (s) | Certification Evaluation (s) | Certified Policy (s) | Full Query (s) | Mean `J` | Mean `U` | Mean `W` | Viols |",
            "| :--- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |",
        ])
        for arm_key in ALL_SOLVER_ARMS:
            ad = sd["pooled_arms"][arm_key]
            ms = ad["summary"]
            lines.append(
                f"| `{arm_key}` | {_fmt(ad['solver_init_s'], 3)} | {_fmt(ad['portal_setup_s'], 3)} | "
                f"**{_fmt(ad['synthesis_only_s'], 4)}** | {_fmt(ad['cert_eval_s'], 4)} | "
                f"{_fmt(ad['mean_policy_solve_s'], 4)} | {_fmt(ad['mean_single_query_s'], 4)} | "
                f"{_fmt(ms['mean_J'], 3)} | {_fmt(ms['mean_U'], 3)} | {_fmt(ms['mean_W'], 3)} | {ms['zero_slack_violations']} |"
            )

        lines.extend([
            "",
            "### Crossover Query Count `K*(N)` & Multi-Query Speedup Ratios",
            "",
            "`K*` marks the smallest inclusive break-even count for persistent overtake (`PQ` at least as fast per query); `K_max` marks the inclusive upper endpoint of a finite winning window (`K = 1 .. K_max`).",
            "",
            "| Pairing | Regime | Exact `K*` | Exact `K_max` | Speedup `K=24` | Speedup `K=100` | Speedup `K=500` | Asymptotic |",
            "| :--- | :--- | ---: | ---: | ---: | ---: | ---: | ---: |",
        ])
        for c_key, c_lbl in (
            ("pq0_vs_fs_krylov0_synth_only", "PQ (0-rd) vs FS-Krylov (0-rd) [Synth]"),
            ("pq0_vs_direct_splu0_synth_only", "PQ (0-rd) vs Direct-SPLU (0-rd) [Synth]"),
            ("pq1_vs_fs1_synth_only", "PQ (1-rd) vs FS (1-rd) [Synth]"),
            ("pq0_vs_fs_krylov0_certified_policy", "PQ (0-rd) vs FS-Krylov (0-rd) [Cert]"),
            ("pq0_vs_direct_splu0_certified_policy", "PQ (0-rd) vs Direct-SPLU (0-rd) [Cert]"),
            ("pq1_vs_fs1_certified_policy", "PQ (1-rd) vs FS (1-rd) [Cert]"),
            ("pq0_vs_fs1_confirmation_pairing_full_query", "PQ (0-rd) vs FS (1-rd) [Full Query]"),
        ):
            cr = sd["crossovers"][c_key]
            k_str = str(cr["exact_K_star"]) if cr["exact_K_star"] is not None else "—"
            k_max_str = str(cr["exact_K_max"]) if cr["exact_K_max"] is not None else "—"
            lines.append(
                f"| {c_lbl} | `{cr['crossover_regime']}` | **{k_str}** | **{k_max_str}** | "
                f"{_fmt(cr['speedup_at_K24'], 3, suffix='x')} | "
                f"{_fmt(cr['speedup_at_K100'], 3, suffix='x')} | "
                f"**{_fmt(cr['speedup_at_K500'], 3, suffix='x')}** | "
                f"{_fmt(cr['asymptotic_speedup_ratio'], 3, suffix='x')} |"
            )
        lines.append("")
    return "\n".join(lines)


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(
        description="Experiment 6: Large-Scale PQ vs. FS-Krylov & Direct Sparse-LU (N, K) Crossover Frontier."
    )
    mode_grp = parser.add_mutually_exclusive_group()
    mode_grp.add_argument("--smoke", action="store_true", help="Run fast multi-scale smoke benchmark (<45s).")
    mode_grp.add_argument("--full", action="store_true", help="Run full multi-scale benchmark up to 47^3 (N~30,000).")
    parser.add_argument(
        "--out-dir",
        "--output-dir",
        dest="out_dir",
        type=str,
        default=None,
        help="Output directory for JSON, Markdown, and SHA-256 manifest.",
    )
    parser.add_argument(
        "--workers",
        "--max-workers",
        dest="workers",
        type=int,
        default=1,
        help="Max worker processes (default 1 for uncontended single-threaded timing fidelity).",
    )
    parser.add_argument(
        "--seeds-per-scale",
        type=int,
        default=None,
        help="Optional override for number of network seeds per scale in --full mode (default 2).",
    )
    args = parser.parse_args(argv)

    smoke = True if (args.smoke or not args.full) else False
    out_dir = (
        Path(args.out_dir)
        if args.out_dir is not None
        else ROOT / ".tmp" / f"exp6_pq_crossover_{'smoke' if smoke else 'full'}"
    )
    res = run_exp6_pq_scale_crossover(
        smoke=smoke,
        max_workers=int(args.workers),
        seeds_per_scale=args.seeds_per_scale,
        output_dir=out_dir,
    )
    print(
        f"[EXP6-PQ-CROSSOVER] mode={'smoke' if smoke else 'full'} "
        f"passes={res['oracle_pass_count']} "
        f"violations={res['zero_slack_violations']} "
        f"undecided={res['undecided_checks']} "
        f"witnesses={res['witness_passed_instances']}/{res['n_instances']} "
        f"elapsed={_fmt(res['wall_clock_s'], 2, suffix='s')} "
        f"out={out_dir}",
        flush=True,
    )
    return 0 if res["all_verified"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
