"""Experiment 3 (`exp3_conservatism_and_gap`):
Price-of-Conservatism Pareto, Remaining-Gap Counterfactual Attribution & Multi-Query Amortization.

Reuses frozen Track 2A (`regime_b2_track2a`) estimators and exact outward-rounded solvers read-only across
E2 3D dev maps (`5000, 5001, 5002, 5003`, 96 tasks; smoke mode: 1 map / 2 tasks):
  - **(3A) Price-of-Conservatism Pareto**:
      Sweeps Full-Res `improvement_rounds in {0, 1, 2}` and Coarse-SPQL `polish_rounds in {0, 1}`,
      recording `(U, L, W, J, regret, MAP_selection_rate, solve_time_s)` + exact zero-slack checks.
  - **(3B) Remaining-Gap Attribution**:
      Holds each deployed Track 2A policy `pi` (Coarse-SPQL & Full-Res) fixed and computes exact
      outward-rounded counterfactual oracle bounds `(L_joint, L_cost_only, L_trans_only, V*, V^pi,
      U_cost_only, U_trans_only, U_joint)`, verifying at 0.0 slack:
          `L_joint <= min(L_cost, L_trans) <= V* <= V^pi <= min(U_cost, U_trans) <= U_joint`.
  - **(3C) Multi-Query Amortization**:
      Computes exact total and per-query wall-clock times across `K in {1, 5, 10, 24, 50, 100, 250, 500}`
      unseen goals from BOTH the sealed 8-map confirmation summary (`summary_verified.json`) AND the
      measured dev timings.
"""
from __future__ import annotations

import os
for _k in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "VECLIB_MAXIMUM_THREADS", "NUMEXPR_NUM_THREADS"):
    os.environ[_k] = "1"

from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from dataclasses import replace
import hashlib
import json
import math
from pathlib import Path
import time
from typing import Any, Dict, List, Optional, Sequence, Tuple

import numpy as np
import scipy.sparse as sp
from scipy.sparse.linalg import splu

from green_response.core import enforce_single_thread_env
from learned_portal_phase3.kriging_green_certificates import (
    KrigingGreenSPQLPlanner,
    certify_true_optimal_value_interval,
    certify_true_policy_value_interval,
    deserialize_policy_csr,
    evaluate_global_coupled_policy_upper_bound,
    serialize_policy_csr,
    solve_multistep_optimistic_lower_bound,
)
from learned_portal_phase3.kriging_green_certificates.basis_and_priors import (
    collect_chronological_split_passive,
)
from learned_portal_phase3.kriging_green_certificates.kriging_cost_certificate import (
    KrigingCostCertificate,
    _nonnegative_dot_hi,
)
from learned_portal_phase3.kriging_green_certificates.multistep_certificates_and_spql import (
    _coupled_cost_functional_hi,
    _dataset_sha256,
    _nonnegative_csr_action_bounds,
    _positive_row_mass_bounds,
    _reachable_policy_rows,
)
from learned_portal_phase3.row_confidence_study.row_kl_certificates import (
    RowKLConfidenceTable,
    _log_enclosure,
)
from learned_portal_phase3.spql_core import (
    ETA_SUB_F64,
    U_MACH_F64,
    UnknownDiscreteKLEnv,
    build_curved_3d_cave_env,
    sample_unseen_goal_tasks,
)

from .oracle_and_utils import (
    PASS,
    ROOT,
    UNDECIDED,
    VIOLATION,
    _finite_claim,
    _fmt,
    escalation_endpoints,
    finite_or_none,
    lower_interval_check,
    midpoint_float,
    post_seal_structural_witnesses,
    report_value_interval,
    sanitize_for_json,
    summarize_verified_task_records,
    upper_interval_check,
    verify_frozen_packages_untouched,
    verify_planner_mode_result_zero_slack,
    write_strict_json,
    write_text_atomic,
)

DEFAULT_SEEDS: Tuple[int, ...] = (5000, 5001, 5002, 5003)
FULL_IMPROVEMENT_SWEEP: Tuple[int, ...] = (0, 1, 2)
COARSE_POLISH_SWEEP: Tuple[int, ...] = (0, 1)
AMORTIZATION_KS: Tuple[int, ...] = (1, 5, 10, 24, 50, 100, 250, 500)

SEALED_CONFIRMATION_SUMMARY_PATH = (
    ROOT / "retained_evidence" / "green_kriging_option_b_e2_confirmation_fresh8" / "summary_verified.json"
)
SEALED_CONFIRMATION_SUMMARY_SHA256 = "d012f963a689303eac91d2dabaaeb5f88e45f18fbc9ee0c009f8c4a1f02c2bb6"


def _build_exact_true_transition_structures(
    env: UnknownDiscreteKLEnv,
) -> Tuple[sp.csr_matrix, sp.csr_matrix, sp.csr_matrix]:
    """Enclose the exact normalized passive probabilities in an outward-rounded box."""
    N = env.n_states
    P = env.P_true.tocsr(copy=True).astype(np.float64)
    P.sort_indices()
    P.eliminate_zeros()
    deg = np.diff(P.indptr)
    row_ids = np.repeat(np.arange(N, dtype=np.int64), deg)
    _, mass_lo, mass_hi = _positive_row_mass_bounds(P)
    prob_lo = np.nextafter(P.data / mass_hi[row_ids], 0.0)
    prob_hi = np.minimum(1.0, np.nextafter(P.data / mass_lo[row_ids], np.inf))

    S_true = sp.csr_matrix((np.ones_like(P.data), P.indices.copy(), P.indptr.copy()), shape=(N, N))
    P_lo_csr = sp.csr_matrix((prob_lo, P.indices.copy(), P.indptr.copy()), shape=(N, N))
    P_hi_csr = sp.csr_matrix((prob_hi, P.indices.copy(), P.indptr.copy()), shape=(N, N))
    return S_true, P_lo_csr, P_hi_csr


@np.errstate(over="ignore", under="ignore", divide="ignore", invalid="ignore")
def _cost_only_policy_upper_bound(
    states: np.ndarray,
    rows: sp.csr_matrix,
    passive_lo: sp.csr_matrix,
    cost_cert: Optional[KrigingCostCertificate],
    q_hi: np.ndarray,
    s0: int,
    lam: float,
) -> float:
    """Bound the coupled cost and exact true-kernel KL penalty for a proper policy."""
    n = len(states)
    if n == 0:
        return 0.0
    degree = np.diff(rows.indptr)
    row_ids = np.repeat(np.arange(n), degree)
    mass, mass_lo, mass_hi = _positive_row_mass_bounds(rows)
    ref_lo = np.asarray(passive_lo[states[row_ids], rows.indices]).ravel()
    if np.any(ref_lo <= 0.0) or np.any(mass_lo <= 0.0) or np.any(~np.isfinite(mass_hi)):
        return math.inf
    prob_lo = np.nextafter(rows.data / mass_hi[row_ids], 0.0)
    prob_hi = np.minimum(1.0, np.nextafter(rows.data / mass_lo[row_ids], np.inf))

    # Signed log-ratio terms use the probability endpoint that maximizes each product.
    log_ratio_hi = np.nextafter(_log_enclosure(prob_hi)[1] - _log_enclosure(ref_lo)[0], np.inf)
    term_hi = np.nextafter(np.where(log_ratio_hi >= 0.0, prob_hi, prob_lo) * log_ratio_hi, np.inf)
    starts = rows.indptr[:-1]
    abs_sum_hi = _nonnegative_dot_hi(np.add.reduceat(np.abs(term_hi), starts), degree)
    pad = np.nextafter((2.0 * degree + 4.0) * U_MACH_F64 * abs_sum_hi + degree * ETA_SUB_F64, np.inf)
    kl_hi = np.maximum(0.0, np.nextafter(np.add.reduceat(term_hi, starts) + pad, np.inf))

    def transient(probabilities):
        return sp.csr_matrix((probabilities, rows.indices, rows.indptr), shape=rows.shape)[:, states].tocsr()

    matrix = transient(rows.data / mass[row_ids])
    matrix_lo = transient(prob_lo)
    matrix_hi = transient(prob_hi)
    off_diag = matrix.copy()
    off_diag.setdiag(0.0)
    off_diag.eliminate_zeros()
    # Sum exit mass directly to avoid cancellation when the self-loop is near one.
    off_self = rows.indices != states[row_ids]
    exit_mass = np.add.reduceat(np.where(off_self, rows.data, 0.0), starts) / mass
    e_start = np.zeros(n)
    e_start[np.searchsorted(states, s0)] = 1.0
    try:
        lu = splu((sp.diags(exit_mass, format="csr") - off_diag).tocsc())
        time_hat = lu.solve(np.ones(n))
        nu_hat = np.maximum(0.0, lu.solve(e_start, trans="T"))
    except (RuntimeError, ValueError):
        return math.inf
    if not np.all(np.isfinite(time_hat) & (time_hat > 0.0)) or not np.all(np.isfinite(nu_hat)):
        return math.inf

    # (I-Pi_rr)^(-1) is nonnegative. The verified time supersolution
    # bounds the row sums of this inverse, hence the L1 occupancy error.
    _, pt_hi = _nonnegative_csr_action_bounds(matrix, matrix_lo.data, matrix_hi.data, time_hat)
    kappa_lo = float(np.min(np.nextafter(time_hat - pt_hi, -np.inf)))
    if not math.isfinite(kappa_lo) or kappa_lo <= 0.0:
        return math.inf
    matrix_t = matrix.T.tocsr()
    pt_nu_lo, pt_nu_hi = _nonnegative_csr_action_bounds(
        matrix_t, matrix_lo.T.tocsr().data, matrix_hi.T.tocsr().data, nu_hat
    )
    res_lo = np.nextafter(np.nextafter(e_start + pt_nu_lo, -np.inf) - nu_hat, -np.inf)
    res_hi = np.nextafter(np.nextafter(e_start + pt_nu_hi, np.inf) - nu_hat, np.inf)
    res_abs = np.maximum(np.abs(res_lo), np.abs(res_hi))
    delta_nu = np.nextafter(_nonnegative_dot_hi(res_abs @ time_hat, n) / kappa_lo, np.inf)
    if not math.isfinite(delta_nu) or not np.all(np.isfinite(kl_hi)):
        return math.inf

    if cost_cert is not None:
        cost_hi = _coupled_cost_functional_hi(cost_cert, states, nu_hat, delta_nu)
    else:
        q_box = q_hi[states]
        dot_pad = _nonnegative_dot_hi(nu_hat @ np.abs(q_box), n)
        cost_hi = np.nextafter(
            nu_hat @ q_box + np.nextafter(
                (2.0 * n + 4.0) * U_MACH_F64 * dot_pad
                + np.nextafter(delta_nu * np.max(np.abs(q_box)), np.inf)
                + n * ETA_SUB_F64, np.inf
            ), np.inf
        )
    kl_pad = np.nextafter(delta_nu * np.max(kl_hi), np.inf)
    kl_total_hi = np.nextafter(_nonnegative_dot_hi(nu_hat @ kl_hi, n) + kl_pad, np.inf)
    upper = np.nextafter(cost_hi + np.nextafter(lam * kl_total_hi, np.inf), np.inf)
    return float(upper) if math.isfinite(upper) else math.inf


def _simplex_row_caps(p_lo: np.ndarray, indptr: np.ndarray) -> np.ndarray:
    """Enclose each simplex coordinate from above using the other lower bounds."""
    degree = np.diff(indptr)
    prefix = np.zeros_like(p_lo)
    suffix = np.zeros_like(p_lo)
    # Round each nonnegative addition downward to keep both partial sums
    # below their exact values, including when an operand is subnormal.
    for offset in range(1, int(degree.max(initial=0))):
        active = degree > offset
        head = indptr[:-1][active] + offset
        tail = indptr[1:][active] - 1 - offset
        prefix[head] = np.maximum(0.0, np.nextafter(prefix[head - 1] + p_lo[head - 1], -np.inf))
        suffix[tail] = np.maximum(0.0, np.nextafter(suffix[tail + 1] + p_lo[tail + 1], -np.inf))
    other_lo_dn = np.maximum(0.0, np.nextafter(prefix + suffix, -np.inf))
    return np.minimum(1.0, np.nextafter(np.maximum(0.0, 1.0 - other_lo_dn), np.inf))


def _compute_counterfactual_lower_trans_only(
    pl: KrigingGreenSPQLPlanner,
    q_true: np.ndarray,
    q_min_true: float,
    gm: np.ndarray,
    s0: int,
    phi_goal: float = 0.0,
) -> float:
    """Compute counterfactual `L_trans_only` under exact true `q*` and learned `E_P` via frozen solver."""
    if bool(gm[s0]):
        return float(phi_goal)
    if pl.lower_support_csr is None:
        from learned_portal_phase3.row_confidence_study.run_fixed_data_row_confidence_study import (
            same_event_value_lower_bound,
        )
        tbl = replace(pl.tabular_table, q_lo=q_true, q_hi=q_true)
        return float(same_event_value_lower_bound(tbl, gm, s0, pl.lam, phi_goal=phi_goal))

    has_pos_rho = pl.lower_rho_unobs is not None and bool(np.any(pl.lower_rho_unobs > 0.0))
    use_obs_sup = pl.tabular_table.P_hat_csr if has_pos_rho else None
    lo_dir, _ = solve_multistep_optimistic_lower_bound(
        pl.lower_support_csr,
        pl.lower_P_lo_csr,
        pl.lower_P_hi_csr,
        q_true,
        q_min_true,
        pl.lam,
        gm,
        s0,
        phi_goal=phi_goal,
        obs_row_kl_table=None,
        obs_support_csr=use_obs_sup,
        rho_unobs_hi=(pl.lower_rho_unobs if use_obs_sup is not None else None),
    )

    ceil_row = _simplex_row_caps(pl.lower_P_lo_csr.data, pl.lower_support_csr.indptr)
    P_hi_row_only = sp.csr_matrix(
        (ceil_row, pl.lower_support_csr.indices.copy(), pl.lower_support_csr.indptr.copy()),
        shape=(pl.N, pl.N),
    )

    if pl.kg_row_table is not None:
        row_tbl = replace(pl.kg_row_table, q_lo=q_true, q_hi=q_true)
        rho_row = np.zeros(pl.N, dtype=float)
    else:
        row_tbl = replace(pl.tabular_table, q_lo=q_true, q_hi=q_true)
        rho_row = pl.lower_rho_unobs

    lo_row, _ = solve_multistep_optimistic_lower_bound(
        pl.lower_support_csr,
        pl.lower_P_lo_csr,
        P_hi_row_only,
        q_true,
        q_min_true,
        pl.lam,
        gm,
        s0,
        phi_goal=phi_goal,
        obs_row_kl_table=row_tbl,
        obs_support_csr=row_tbl.P_hat_csr,
        rho_unobs_hi=rho_row,
    )
    return float(max(lo_dir, lo_row))


def compute_task_gap_attribution(
    env: UnknownDiscreteKLEnv,
    pl: KrigingGreenSPQLPlanner,
    exact_p_bundle: Tuple[sp.csr_matrix, sp.csr_matrix, sp.csr_matrix],
    tab_qstar: RowKLConfidenceTable,
    trans_qstar,
    s0: int,
    gm: np.ndarray,
    lo_joint_val: float,
    lo_cost_only: float,
    lo_trans_only: float,
    deployed_res: Dict[str, Any],
) -> Dict[str, Any]:
    """Compute and zero-slack-verify counterfactual gap attribution for a deployed policy `pi`."""
    S_true, P_star_lo, _ = exact_p_bundle
    pi = deployed_res.get("Pi_ext_csr")
    pi_chk = deserialize_policy_csr(serialize_policy_csr(pi)) if pi is not None else None
    u_joint = _finite_claim(deployed_res.get("U"))
    reached = _reachable_policy_rows(pi_chk, S_true, gm, s0) if pi_chk is not None else None
    adm = reached is not None
    u_cost_only = (
        _cost_only_policy_upper_bound(*reached, P_star_lo, pl.cost_cert, pl.q_hi, s0, env.lam)
        if adm else math.inf
    )
    u_trans_only, info_ut = (
        evaluate_global_coupled_policy_upper_bound(tab_qstar, None, trans_qstar, pi_chk, gm, 0.0, s0, env.lam)
        if adm else (math.inf, {})
    )
    u_trans_only = float(u_trans_only)

    esc_lo = escalation_endpoints([lo_joint_val, lo_cost_only, lo_trans_only], -math.inf)
    v_star_iv = certify_true_optimal_value_interval(env, gm, 0.0, s0, endpoints=esc_lo)

    esc_hi = escalation_endpoints([u_cost_only, u_trans_only, u_joint], math.inf)
    v_pi_iv = (
        certify_true_policy_value_interval(env, pi_chk, gm, 0.0, s0, endpoints=esc_hi)
        if adm else (math.inf, math.inf)
    )

    oracle_checks = Counter(
        lower_interval_check(lower, v_star_iv) for lower in (lo_joint_val, lo_cost_only, lo_trans_only)
    )
    if adm:
        oracle_checks.update(
            upper_interval_check(v_pi_iv, upper) if upper is not None else VIOLATION
            for upper in (u_cost_only, u_trans_only, u_joint)
        )

    counts = oracle_checks.copy()
    counts[PASS if adm else VIOLATION] += 1
    if adm:
        if not all(math.isfinite(endpoint) for endpoint in v_pi_iv):
            counts[UNDECIDED] += 1
        else:
            counts[PASS if v_star_iv[0] <= v_pi_iv[1] else VIOLATION] += 1
    ordering = {
        "lower_order_holds": lo_joint_val <= min(lo_cost_only, lo_trans_only),
        "upper_order_holds": u_joint is not None and max(u_cost_only, u_trans_only) <= u_joint,
    }

    def difference(left, right):
        if finite_or_none(left) is None or finite_or_none(right) is None:
            return None
        return left - right

    v_star_mid = finite_or_none(midpoint_float(v_star_iv))
    v_pi_mid = finite_or_none(midpoint_float(v_pi_iv))
    upper_gap = difference(u_joint, v_pi_mid)
    u_cost_excess = difference(u_cost_only, v_pi_mid)
    u_trans_excess = difference(u_trans_only, v_pi_mid)
    u_interaction = difference(difference(upper_gap, u_cost_excess), u_trans_excess)

    lower_gap = difference(v_star_mid, lo_joint_val)
    l_cost_gap = difference(v_star_mid, lo_cost_only)
    l_trans_gap = difference(v_star_mid, lo_trans_only)
    l_interaction = difference(difference(lower_gap, l_cost_gap), l_trans_gap)

    return {
        "s0": int(s0),
        "L_joint": lo_joint_val,
        "L_cost_only": lo_cost_only,
        "L_trans_only": lo_trans_only,
        "V_star": v_star_mid,
        "V_star_interval": report_value_interval(v_star_iv),
        "V_pi": v_pi_mid,
        "V_pi_interval": report_value_interval(v_pi_iv),
        "U_cost_only": u_cost_only,
        "U_cost_only_global": u_cost_only if math.isfinite(u_cost_only) else None,
        "U_trans_only": u_trans_only,
        "U_trans_only_global": finite_or_none(info_ut.get("U_global")),
        "U_joint": u_joint,
        "W_joint": difference(u_joint, lo_joint_val),
        "regret_V_pi_minus_V_star": difference(v_pi_mid, v_star_mid),
        "upper_excess_U_joint_minus_V_pi": upper_gap,
        "upper_cost_only_excess": u_cost_excess,
        "upper_trans_only_excess": u_trans_excess,
        "upper_joint_interaction": u_interaction,
        "lower_gap_V_star_minus_L_joint": lower_gap,
        "lower_cost_only_gap": l_cost_gap,
        "lower_trans_only_gap": l_trans_gap,
        "lower_joint_interaction": l_interaction,
        "chain_inequality_holds": counts[VIOLATION] == 0 and counts[UNDECIDED] == 0 and all(ordering.values()),
        "relaxation_ordering_diagnostics": ordering,
        "oracle_soundness_violations": int(oracle_checks[VIOLATION]),
        "oracle_pass_count": int(counts[PASS]),
        "zero_slack_violations": int(counts[VIOLATION]),
        "undecided_checks": int(counts[UNDECIDED]),
    }


def _evaluate_exp3_seed(job: Dict[str, Any]) -> Dict[str, Any]:
    enforce_single_thread_env(force=True)
    t_seed = time.perf_counter()
    seed = int(job["seed"])
    gn = int(job["gn"])
    steps = int(job["steps"])
    n_tasks = int(job["n_tasks"])
    goal_radius_nodes = int(job["goal_radius_nodes"])
    delta = float(job["delta"])
    eps_tol = float(job["eps_tol"])

    env = build_curved_3d_cave_env(seed=seed, gn=gn)
    split = collect_chronological_split_passive(
        env, total_steps=steps, prefix_frac=0.20, episode_len=100, seed=seed + 300
    )
    ds_full = split.full_dataset
    tasks = sample_unseen_goal_tasks(
        env, n_tasks=n_tasks, seed=seed + 600, goal_radius_nodes=goal_radius_nodes, avoid_states=None
    )
    sup_true = (env.P_true > 0).astype(float).tocsr()
    sup_true.sort_indices()

    pl = KrigingGreenSPQLPlanner(
        ds_full,
        regime="regime_b2_track2a",
        coords=env.coords,
        known_support_csr=sup_true,
        delta=delta,
        eps_tol=eps_tol,
        max_degree_bound=8,
    )

    # Prebuild counterfactual structures once per map for Part 3B
    exact_p_bundle = _build_exact_true_transition_structures(env)
    S_true, P_star_lo_csr, P_star_hi_csr = exact_p_bundle
    q_true_arr = np.asarray(env.q_true, dtype=float).copy()
    q_min_true = min(float(env.q_min), float(np.min(q_true_arr)))
    tab_qstar = replace(pl.tabular_table, q_lo=q_true_arr, q_hi=q_true_arr)
    kg_row_qstar = (
        replace(pl.kg_row_table, q_lo=q_true_arr, q_hi=q_true_arr)
        if pl.kg_row_table is not None else None
    )
    trans_qstar = replace(pl.trans_cert, tabular_row_table=tab_qstar, kg_row_table=kg_row_qstar)

    pareto_tasks: Dict[str, List[Dict[str, Any]]] = {
        f"full_res_imp_{r}": [] for r in FULL_IMPROVEMENT_SWEEP
    }
    for r in COARSE_POLISH_SWEEP:
        pareto_tasks[f"coarse_spql_polish_{r}"] = []

    gap_coarse_tasks: List[Dict[str, Any]] = []
    gap_full_tasks: List[Dict[str, Any]] = []
    v_star_cache: Dict[int, Tuple[Any, Any]] = {}

    for t_idx, (s0, gm) in enumerate(tasks):
        lo_pair = pl.certify_lower_bounds_pair(s0, gm, include_row_kl_bound=True)

        # (3A) Sweep Full-Res improvement_rounds in {0, 1, 2}
        full_by_r: Dict[int, Dict[str, Any]] = {}
        for imp_r in FULL_IMPROVEMENT_SWEEP:
            rf = pl.solve_full_resolution_policy(
                s0, gm, precomputed_lower=lo_pair, include_row_kl_lower=True, improvement_rounds=imp_r
            )
            vf = verify_planner_mode_result_zero_slack(
                env, sup_true, s0, gm, rf, v_star_cache=v_star_cache, cache_key=t_idx
            )
            vf["solve_time_s"] = float(rf["policy_solve_ms"]) / 1000.0
            vf["single_query_time_s"] = float(rf["single_query_ms"]) / 1000.0
            pareto_tasks[f"full_res_imp_{imp_r}"].append(vf)
            full_by_r[imp_r] = rf

        # (3A) Sweep Coarse-SPQL polish_rounds in {0, 1}
        coarse_by_r: Dict[int, Dict[str, Any]] = {}
        for pol_r in COARSE_POLISH_SWEEP:
            rc = pl.solve_coarse_spql_policy(
                s0, gm, precomputed_lower=lo_pair, include_row_kl_lower=True, polish_rounds=pol_r
            )
            vc = verify_planner_mode_result_zero_slack(
                env, sup_true, s0, gm, rc, v_star_cache=v_star_cache, cache_key=t_idx
            )
            vc["solve_time_s"] = float(rc["policy_solve_ms"]) / 1000.0
            vc["single_query_time_s"] = float(rc["single_query_ms"]) / 1000.0
            pareto_tasks[f"coarse_spql_polish_{pol_r}"].append(vc)
            coarse_by_r[pol_r] = rc

        # (3B) Counterfactual Remaining-Gap Attribution on deployed Track 2A policies
        lo_cost_only, _ = solve_multistep_optimistic_lower_bound(
            S_true, P_star_lo_csr, P_star_hi_csr, pl.q_lo, env.q_min, env.lam, gm, s0
        )
        lo_trans_only = _compute_counterfactual_lower_trans_only(
            pl, q_true_arr, q_min_true, gm, s0
        )
        gap_coarse_tasks.append(
            compute_task_gap_attribution(
                env, pl, exact_p_bundle, tab_qstar, trans_qstar, s0, gm,
                float(lo_pair["L"]), float(lo_cost_only), float(lo_trans_only), coarse_by_r[0],
            )
        )
        gap_full_tasks.append(
            compute_task_gap_attribution(
                env, pl, exact_p_bundle, tab_qstar, trans_qstar, s0, gm,
                float(lo_pair["L"]), float(lo_cost_only), float(lo_trans_only), full_by_r[1],
            )
        )

    return {
        "seed": seed,
        "n_states": int(env.n_states),
        "gn": gn,
        "steps": steps,
        "n_tasks": len(tasks),
        "offline_init_ms": float(pl.offline_init_ms),
        "full_dataset_sha256": _dataset_sha256(ds_full),
        "post_seal_witnesses": post_seal_structural_witnesses(env, pl),
        "pareto_tasks": pareto_tasks,
        "gap_attribution_coarse_tasks": gap_coarse_tasks,
        "gap_attribution_full_tasks": gap_full_tasks,
        "wall_clock_s": float(time.perf_counter() - t_seed),
    }


def _summarize_gap_attribution(records: Sequence[Dict[str, Any]]) -> Dict[str, Any]:
    n = len(records)
    if n == 0:
        return {"n_tasks": 0, "zero_slack_violations": 0, "undecided_checks": 0}
    fields = (
        "L_joint", "L_cost_only", "L_trans_only", "V_star", "V_pi",
        "U_cost_only", "U_trans_only", "U_joint", "W_joint",
        "regret_V_pi_minus_V_star",
        "upper_excess_U_joint_minus_V_pi", "upper_cost_only_excess",
        "upper_trans_only_excess", "upper_joint_interaction",
        "lower_gap_V_star_minus_L_joint", "lower_cost_only_gap",
        "lower_trans_only_gap", "lower_joint_interaction",
    )
    means = {}
    for key in fields:
        values = [finite_or_none(r[key]) for r in records]
        means[f"mean_{key}"] = float(np.mean(values)) if None not in values else None
    u_gap = means["mean_upper_excess_U_joint_minus_V_pi"]
    l_gap = means["mean_lower_gap_V_star_minus_L_joint"]

    def share(component, gap):
        value = means[component]
        if value is None or gap is None:
            return None
        return value / gap if gap > 0 else 0.0

    return {
        "n_tasks": n,
        "all_chain_inequalities_hold": all(bool(r["chain_inequality_holds"]) for r in records),
        "chain_satisfied_count": int(sum(1 for r in records if r["chain_inequality_holds"])),
        "relaxation_ordering_diagnostics": {
            "lower_order_violations": sum(not r["relaxation_ordering_diagnostics"]["lower_order_holds"] for r in records),
            "upper_order_violations": sum(not r["relaxation_ordering_diagnostics"]["upper_order_holds"] for r in records),
        },
        "oracle_soundness_violations": sum(r["oracle_soundness_violations"] for r in records),
        "oracle_pass_count": int(sum(int(r["oracle_pass_count"]) for r in records)),
        "zero_slack_violations": int(sum(int(r["zero_slack_violations"]) for r in records)),
        "undecided_checks": int(sum(int(r["undecided_checks"]) for r in records)),
        **means,
        "upper_cost_share_of_excess": share("mean_upper_cost_only_excess", u_gap),
        "upper_trans_share_of_excess": share("mean_upper_trans_only_excess", u_gap),
        "lower_cost_share_of_gap": share("mean_lower_cost_only_gap", l_gap),
        "lower_trans_share_of_gap": share("mean_lower_trans_only_gap", l_gap),
    }


def _amortization_curve(init_s: float, single_query_s: float, policy_solve_s: float) -> Dict[str, Any]:
    by_k: Dict[str, Any] = {}
    for k in AMORTIZATION_KS:
        tot_s = init_s + k * single_query_s
        pol_tot_s = init_s + k * policy_solve_s
        by_k[str(k)] = {
            "K": int(k),
            "total_wall_clock_s": float(tot_s),
            "per_query_wall_clock_s": float(tot_s / k),
            "policy_only_total_s": float(pol_tot_s),
            "policy_only_per_query_s": float(pol_tot_s / k),
        }
    return {
        "offline_init_s": float(init_s),
        "single_query_s": float(single_query_s),
        "policy_solve_s": float(policy_solve_s),
        "by_K": by_k,
    }


def compute_multi_query_amortization_tables(
    dev_pareto_summary: Dict[str, Any],
    dev_mean_init_s: float,
    confirmation_path: Optional[Path] = None,
    *,
    allow_missing_fresh8: bool = False,
) -> Dict[str, Any]:
    """Compute Part 3C multi-query amortization across K in {1, 5, 10, 24, 50, 100, 250, 500}
    from BOTH sealed fresh-8 confirmation (`summary_verified.json`) AND measured dev timings.
    """
    confirmation_path = SEALED_CONFIRMATION_SUMMARY_PATH if confirmation_path is None else confirmation_path
    try:
        conf_raw = confirmation_path.read_bytes()
    except FileNotFoundError:
        if not allow_missing_fresh8:
            raise
        conf_raw = None

    sealed_out: Dict[str, Any] = {}
    if conf_raw is not None:
        conf_sha = hashlib.sha256(conf_raw).hexdigest()
        if conf_sha != SEALED_CONFIRMATION_SUMMARY_SHA256:
            raise ValueError(f"Fresh-8 summary SHA-256 mismatch for {confirmation_path}: {conf_sha}")
        conf_data = json.loads(conf_raw)
        init_map = conf_data["pooled_map_diagnostics"]["methods"]
        pooled = conf_data["pooled"]
        curves: Dict[str, Any] = {}
        for m_name, modes_dict in pooled.items():
            init_s = float(init_map[m_name]["mean_offline_init_ms"]) / 1000.0
            for mode_key, m_stats in modes_dict.items():
                sq_s = float(m_stats["single_query_ms"]) / 1000.0
                ps_s = float(m_stats["policy_solve_ms"]) / 1000.0
                label = f"{m_name}:{mode_key}"
                curves[label] = _amortization_curve(init_s, sq_s, ps_s)

        # Speedup of Coarse-SPQL vs Full-Res on Track 2A & Track 2B across K
        speedups: Dict[str, Any] = {}
        for reg in ("regime_b2_track2a", "regime_b2_track2b", "regime_0_tabular_multistep_known"):
            c_curve = curves[f"{reg}:coarse_spql_tasks"]["by_K"]
            f_curve = curves[f"{reg}:full_res_tasks"]["by_K"]
            speedups[reg] = {
                str(k): {
                    "total_wall_clock_speedup": float(
                        f_curve[str(k)]["total_wall_clock_s"] / c_curve[str(k)]["total_wall_clock_s"]
                    ),
                    "policy_only_speedup": float(
                        f_curve[str(k)]["policy_only_total_s"] / c_curve[str(k)]["policy_only_total_s"]
                    ),
                    "time_saved_s": float(
                        f_curve[str(k)]["total_wall_clock_s"] - c_curve[str(k)]["total_wall_clock_s"]
                    ),
                }
                for k in AMORTIZATION_KS
            }
        sealed_out = {
            "source_file": (
                confirmation_path.relative_to(ROOT) if confirmation_path.is_relative_to(ROOT) else confirmation_path
            ).as_posix(),
            "source_sha256": conf_sha,
            "n_maps": int(conf_data["primary_endpoint"]["n_maps"]),
            "curves": curves,
            "coarse_vs_full_speedups": speedups,
        }

    return {
        "K_grid": list(AMORTIZATION_KS),
        "sealed_fresh8_confirmation": sealed_out,
        "measured_dev_track2a": _measured_dev_amortization(dev_pareto_summary, dev_mean_init_s),
    }


def _measured_dev_amortization(pareto_summary: Dict[str, Any], mean_init_s: float) -> Dict[str, Any]:
    return {
        arm: _amortization_curve(
            mean_init_s,
            float(stats["mean_single_query_ms"]) / 1000.0,
            float(stats["mean_policy_solve_ms"]) / 1000.0,
        )
        for arm, stats in pareto_summary.items()
    }


def run_exp3_conservatism_and_gap(
    *,
    smoke: bool = False,
    max_workers: int = 4,
    output_dir: Optional[Path] = None,
    seeds: Optional[Sequence[int]] = None,
    allow_missing_fresh8: bool = False,
) -> Dict[str, Any]:
    """Execute Experiment 3 (3A Pareto, 3B Remaining-Gap Attribution, 3C Multi-Query Amortization)."""
    t0 = time.perf_counter()
    amortization = compute_multi_query_amortization_tables({}, 0.0, allow_missing_fresh8=allow_missing_fresh8)
    pre_manifest = verify_frozen_packages_untouched()

    eff_seeds = tuple(seeds) if seeds is not None else ((5000,) if smoke else DEFAULT_SEEDS)
    gn = 20 if smoke else 38
    steps = 30000 if smoke else 460000
    n_tasks = 2 if smoke else 24
    goal_radius_nodes = 6 if smoke else 12

    jobs = [
        {
            "seed": int(sd),
            "gn": gn,
            "steps": steps,
            "n_tasks": n_tasks,
            "goal_radius_nodes": goal_radius_nodes,
            "delta": 0.05,
            "eps_tol": 0.15,
        }
        for sd in eff_seeds
    ]

    workers = max(1, min(int(max_workers), len(jobs)))
    if workers == 1:
        seed_results = [_evaluate_exp3_seed(j) for j in jobs]
    else:
        with ProcessPoolExecutor(max_workers=workers) as ex:
            seed_results = list(ex.map(_evaluate_exp3_seed, jobs))
    seed_results.sort(key=lambda d: d["seed"])

    arm_keys = (
        *[f"coarse_spql_polish_{r}" for r in COARSE_POLISH_SWEEP],
        *[f"full_res_imp_{r}" for r in FULL_IMPROVEMENT_SWEEP],
    )
    pareto_summary: Dict[str, Any] = {}
    total_viols = 0
    total_undecided = 0
    total_passes = 0

    for ak in arm_keys:
        recs = [r for sr in seed_results for r in sr["pareto_tasks"][ak]]
        s_arm = summarize_verified_task_records(recs)
        s_arm["mean_solve_time_s"] = float(s_arm["mean_policy_solve_ms"]) / 1000.0
        s_arm["mean_single_query_time_s"] = float(s_arm["mean_single_query_ms"]) / 1000.0
        # Pure candidate comparison on default arms
        rc_j = [float(r["J_row_cand"]) for r in recs if r.get("J_row_cand") is not None]
        mp_j = [float(r["J_map_cand"]) for r in recs if r.get("J_map_cand") is not None]
        s_arm["mean_J_row_cand_only"] = float(np.mean(rc_j)) if len(rc_j) == len(recs) else None
        s_arm["mean_J_map_cand_only"] = float(np.mean(mp_j)) if len(mp_j) == len(recs) else None
        pareto_summary[ak] = s_arm
        total_viols += s_arm["zero_slack_violations"]
        total_undecided += s_arm["undecided_checks"]
        total_passes += s_arm["oracle_pass_count"]

    gap_coarse_all = [r for sr in seed_results for r in sr["gap_attribution_coarse_tasks"]]
    gap_full_all = [r for sr in seed_results for r in sr["gap_attribution_full_tasks"]]
    gap_coarse_sum = _summarize_gap_attribution(gap_coarse_all)
    gap_full_sum = _summarize_gap_attribution(gap_full_all)
    total_viols += gap_coarse_sum["zero_slack_violations"] + gap_full_sum["zero_slack_violations"]
    total_undecided += gap_coarse_sum["undecided_checks"] + gap_full_sum["undecided_checks"]
    total_passes += gap_coarse_sum["oracle_pass_count"] + gap_full_sum["oracle_pass_count"]

    mean_init_s = float(np.mean([sr["offline_init_ms"] for sr in seed_results])) / 1000.0
    amortization["measured_dev_track2a"] = _measured_dev_amortization(pareto_summary, mean_init_s)

    post_manifest = verify_frozen_packages_untouched()
    if pre_manifest["option_b_source_sha256"] != post_manifest["option_b_source_sha256"]:
        raise RuntimeError("Frozen Option B source digests changed during Experiment 3!")

    summary = sanitize_for_json({
        "experiment": "exp3_conservatism_and_gap",
        "smoke": bool(smoke),
        "seeds": list(eff_seeds),
        "gn": gn,
        "steps_per_map": steps,
        "tasks_per_map": n_tasks,
        "total_tasks": len(eff_seeds) * n_tasks,
        "oracle_pass_count": total_passes,
        "zero_slack_violations": total_viols,
        "undecided_checks": total_undecided,
        "part_3a_pareto": pareto_summary,
        "part_3b_gap_attribution": {
            "coarse_spql": gap_coarse_sum,
            "full_res": gap_full_sum,
        },
        "part_3c_multi_query_amortization": amortization,
        "per_map": seed_results,
        "frozen_immutability_check": post_manifest,
        "wall_clock_s": float(time.perf_counter() - t0),
    })

    if output_dir is not None:
        output_dir = Path(output_dir)
        write_strict_json(output_dir / "exp3_conservatism_and_gap.json", summary)
        write_text_atomic(output_dir / "exp3_conservatism_and_gap.md", format_exp3_markdown(summary))
    return summary


def format_exp3_markdown(summary: Dict[str, Any]) -> str:
    p3a = summary["part_3a_pareto"]
    p3b = summary["part_3b_gap_attribution"]
    p3c = summary["part_3c_multi_query_amortization"]
    lines = [
        "# Experiment 3 — Price-of-Conservatism Pareto, Remaining-Gap Attribution & Multi-Query Amortization",
        "",
        f"- **Mode**: `{'smoke' if summary['smoke'] else 'full'}` | **Maps**: `{summary['seeds']}` | **Tasks**: `{summary['total_tasks']}`",
        f"- **Zero-Slack Oracle (3A + 3B)**: **`{summary['zero_slack_violations']}`** violations, **`{summary['undecided_checks']}`** undecided (`{summary['oracle_pass_count']}` checks passed)",
        "",
        "## 3A. Price-of-Conservatism & Candidate Selection Pareto (`Track 2A`)",
        "",
        "| Solver Configuration | Mean `L` | Mean `J` | Mean `Regret` | Mean `U` | Mean `W` | `MAP` Sel. Rate | Policy Solve (s) | Viols |",
        "| :--- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |",
    ]
    for ak, st in p3a.items():
        lines.append(
            f"| `{ak}` | {_fmt(st['mean_L'], 3)} | **{_fmt(st['mean_J'], 3)}** | **{_fmt(st['mean_regret'], 3)}** | "
            f"{_fmt(st['mean_U'], 3)} | **{_fmt(st['mean_W'], 3)}** | {_fmt(st['map_selection_rate'], 1, scale=100, suffix='%')} | "
            f"{_fmt(st['mean_solve_time_s'], 3)} | {st['zero_slack_violations']} |"
        )

    lines.extend([
        "",
        "## 3B. Counterfactual Remaining-Gap Attribution",
        "",
        "| Mode | `L_joint` | `L_cost` | `L_trans` | `V*` | `V^pi` | `U_cost` | `U_trans` | `U_joint` | Upper Cost / Trans Share | Oracle Soundness Violations | Lower / Upper Ordering Violations |",
        "| :--- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | :---: | ---: | :---: |",
    ])
    for m_lbl, mk in (("Coarse-SPQL", "coarse_spql"), ("Full-Res", "full_res")):
        gb = p3b[mk]
        ordering = gb["relaxation_ordering_diagnostics"]
        share_str = (
            f"{_fmt(gb['upper_cost_share_of_excess'], 1, scale=100, suffix='%')} / "
            f"{_fmt(gb['upper_trans_share_of_excess'], 1, scale=100, suffix='%')}"
        )
        lines.append(
            f"| {m_lbl} | {_fmt(gb['mean_L_joint'], 3)} | {_fmt(gb['mean_L_cost_only'], 3)} | {_fmt(gb['mean_L_trans_only'], 3)} | "
            f"{_fmt(gb['mean_V_star'], 3)} | {_fmt(gb['mean_V_pi'], 3)} | {_fmt(gb['mean_U_cost_only'], 3)} | "
            f"{_fmt(gb['mean_U_trans_only'], 3)} | {_fmt(gb['mean_U_joint'], 3)} | {share_str} | "
            f"{gb['oracle_soundness_violations']} | {ordering['lower_order_violations']} / {ordering['upper_order_violations']} |"
        )

    sealed = p3c.get("sealed_fresh8_confirmation", {})
    if sealed:
        lines.extend([
            "",
            "## 3C. Multi-Query Amortization (`Sealed Fresh-8 E2 Confirmation`)",
            "",
            "| Goals `K` | Track 2A Coarse Total (s) | Track 2A Coarse / Query (s) | Track 2A Full Total (s) | Track 2A Full / Query (s) | Coarse Total Speedup | Policy-Only Speedup |",
            "| ---: | ---: | ---: | ---: | ---: | ---: | ---: |",
        ])
        c2a = sealed["curves"]["regime_b2_track2a:coarse_spql_tasks"]["by_K"]
        f2a = sealed["curves"]["regime_b2_track2a:full_res_tasks"]["by_K"]
        sp2a = sealed["coarse_vs_full_speedups"]["regime_b2_track2a"]
        for k in AMORTIZATION_KS:
            ks = str(k)
            lines.append(
                f"| `{k}` | {_fmt(c2a[ks]['total_wall_clock_s'], 2)} | **{_fmt(c2a[ks]['per_query_wall_clock_s'], 2)}** | "
                f"{_fmt(f2a[ks]['total_wall_clock_s'], 2)} | {_fmt(f2a[ks]['per_query_wall_clock_s'], 2)} | "
                f"`{_fmt(sp2a[ks]['total_wall_clock_speedup'], 2, suffix='x')}` | `{_fmt(sp2a[ks]['policy_only_speedup'], 2, suffix='x')}` |"
            )
    lines.append("")
    return "\n".join(lines)
