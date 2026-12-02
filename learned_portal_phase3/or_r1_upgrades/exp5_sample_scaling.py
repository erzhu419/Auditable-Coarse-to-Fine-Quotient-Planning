"""Experiment 5 (`exp5_sample_scaling`, Frontier 1B):
Sample-Size Convergence `W(T) -> 0` & Irreducible Floor Attribution.

Charts finite-sample certificate convergence across trajectory budgets `T` on:
  1. `fulfillment_seed_7000`: Multi-Hub Stochastic Fulfillment & Consolidation SSP (`seed = 7000`, `N = 2,593`)
       - `--full`: `T in {100k, 240k, 500k, 1M, 2.5M, 5M}` across `16` cross-hub OD queries and a 4-rung
         structural prior / landmark ladder (`p_dr=16 eps=0.028`, `p_dr=16 eps=0.012`, `p_dr=24 eps=0.0055`,
         `p_dr=32 eps=0.0035`) plus matched `Tabular_Multistep_Known`.
  2. `bottleneck_3d_seed_5000`: Curved 3D Bottleneck Network SSP (`seed = 5000`, `N = 15,604` in `--full`)
       - `--full`: `T in {230k, 460k, 1M, 2.5M}` across `24` unseen goal queries for default (`p_dr=16 eps=0.028`),
         high-resolution (`p_dr=32 eps=0.0125`), and matched `Tabular_Multistep_Known`.

At every `(domain, config, T)`, records:
  - Certified endpoints `L`, `J`, `U`, `U_global`, `U_struct_row`, `U_tabular_row`, `W`, `W / V*`, `(U - J) / V*`;
  - Threshold crossing rates for `W / V* < {50%, 25%, 15%}` and `(U - J) / V* < {25%, 15%, 10%}`;
  - Exact additive decomposition separating `O(T^{-1/2})` statistical uncertainty from the irreducible
    logit-misspecification floor `2 * lam * eps_logit * <nu^pi, 1>` and Nystrom cost tail;
  - 100% post-seal zero-slack interval oracle checks (`0` violations, `0` undecided) and true structural witnesses;
  - Atomic per-job checkpoints under `<out_dir>/checkpoints/` for resumable 128-core cluster execution.
"""
from __future__ import annotations

import os
for _k in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "VECLIB_MAXIMUM_THREADS", "NUMEXPR_NUM_THREADS"):
    os.environ[_k] = "1"

import argparse
from concurrent.futures import ProcessPoolExecutor, as_completed
import hashlib
import json
import math
from pathlib import Path
import time
from typing import Any, Dict, List, Optional, Sequence, Tuple

import numpy as np
import scipy.linalg as la
import scipy.sparse as sp
import scipy.sparse.linalg as spla

from green_response.core import enforce_single_thread_env
from learned_portal_phase3.kriging_green_certificates import (
    KrigingGreenSPQLPlanner,
)
from learned_portal_phase3.kriging_green_certificates.basis_and_priors import (
    collect_chronological_split_passive,
)
from learned_portal_phase3.kriging_green_certificates.kriging_cost_certificate import (
    KrigingCostCertificate,
    _gram_action_error_hi,
    _leverage_hi,
    _nonnegative_dot_hi,
    _scaled_row_l2_hi,
    _weighted_l2_hi,
)
from learned_portal_phase3.kriging_green_certificates.multistep_certificates_and_spql import (
    _dataset_sha256,
    _reachable_policy_rows,
    deserialize_policy_csr,
    serialize_policy_csr,
)
from learned_portal_phase3.or_supplementary.exp2_or_fulfillment_network import (
    build_multi_hub_fulfillment_ssp,
    sample_fulfillment_od_tasks,
)
from learned_portal_phase3.or_supplementary.oracle_and_utils import (
    ROOT,
    _finite_claim,
    _fmt,
    exact_width_ratio,
    finite_or_none,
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
    ETA_SUB_F64,
    U_MACH_F64,
    UnknownDiscreteKLEnv,
    _up1,
    _up2,
    build_curved_3d_cave_env,
    sample_unseen_goal_tasks,
)

FULFILLMENT_DOMAIN = "fulfillment_seed_7000"
BOTTLENECK_3D_DOMAIN = "bottleneck_3d_seed_5000"
VALID_DOMAINS: Tuple[str, ...] = (FULFILLMENT_DOMAIN, BOTTLENECK_3D_DOMAIN)

FULL_T_FULFILLMENT: Tuple[int, ...] = (100_000, 240_000, 500_000, 1_000_000, 2_500_000, 5_000_000)
SMOKE_T_FULFILLMENT: Tuple[int, ...] = (25_000, 60_000)

FULL_T_BOTTLENECK_3D: Tuple[int, ...] = (230_000, 460_000, 1_000_000, 2_500_000)
SMOKE_T_BOTTLENECK_3D: Tuple[int, ...] = (25_000, 60_000)

FULFILLMENT_CONFIGS: Tuple[Dict[str, Any], ...] = (
    {
        "config_key": "tabular_known",
        "label": "Tabular-RDP (Known Support)",
        "regime": "regime_0_tabular_multistep_known",
        "planner_kwargs": {},
    },
    {
        "config_key": "kg2a_p16_eps028",
        "label": "KG-Known (16 lm, eps_logit=0.028 default)",
        "regime": "regime_b2_track2a",
        "planner_kwargs": {
            "n_cost_basis": 180,
            "B_q": 0.50,
            "n_drift_landmarks": 16,
            "B_theta": 1.30,
            "eps_logit_inf": 0.028,
        },
    },
    {
        "config_key": "kg2a_p16_eps012",
        "label": "KG-Known (16 lm, eps_logit=0.012 tight witness)",
        "regime": "regime_b2_track2a",
        "planner_kwargs": {
            "n_cost_basis": 180,
            "B_q": 0.50,
            "n_drift_landmarks": 16,
            "B_theta": 1.30,
            "eps_logit_inf": 0.012,
        },
    },
    {
        "config_key": "kg2a_p24_eps0055",
        "label": "KG-Known (24 lm, eps_logit=0.0055 refined)",
        "regime": "regime_b2_track2a",
        "planner_kwargs": {
            "n_cost_basis": 120,
            "B_q": 0.50,
            "n_drift_landmarks": 24,
            "B_theta": 1.30,
            "eps_logit_inf": 0.0055,
        },
    },
    {
        "config_key": "kg2a_p32_eps0035",
        "label": "KG-Known (32 lm, eps_logit=0.0035 high-res)",
        "regime": "regime_b2_track2a",
        "planner_kwargs": {
            "n_cost_basis": 120,
            "B_q": 0.50,
            "n_drift_landmarks": 32,
            "B_theta": 1.65,
            "eps_logit_inf": 0.0035,
        },
    },
)

BOTTLENECK_3D_CONFIGS: Tuple[Dict[str, Any], ...] = (
    {
        "config_key": "tabular_known",
        "label": "Tabular-RDP (Known Support)",
        "regime": "regime_0_tabular_multistep_known",
        "planner_kwargs": {},
    },
    {
        "config_key": "kg2a_p16_eps028",
        "label": "KG-Known (16 lm, eps_logit=0.028 default)",
        "regime": "regime_b2_track2a",
        "planner_kwargs": {
            "n_cost_basis": 180,
            "B_q": 0.50,
            "n_drift_landmarks": 16,
            "B_theta": 1.30,
            "eps_logit_inf": 0.028,
        },
    },
    {
        "config_key": "kg2a_p32_eps0125",
        "label": "KG-Known (32 lm, eps_logit=0.0125 high-res)",
        "regime": "regime_b2_track2a",
        "planner_kwargs": {
            "n_cost_basis": 180,
            "B_q": 0.50,
            "n_drift_landmarks": 32,
            "B_theta": 1.30,
            "eps_logit_inf": 0.0125,
        },
    },
)


def _build_domain_problem(
    domain_key: str,
    smoke: bool,
) -> Tuple[UnknownDiscreteKLEnv, sp.csr_matrix, List[Tuple[int, np.ndarray]], int, int]:
    """Build deterministic environment, true support CSR, query roster, trajectory seed, and episode length."""
    if domain_key == FULFILLMENT_DOMAIN:
        # Keep exact N=2,593 seed-7000 topology in both smoke and full so all witness contracts match identically.
        spec = build_multi_hub_fulfillment_ssp(seed=7000, small_smoke=False)
        env = spec.env
        n_tasks = 2 if smoke else 16
        goal_rad = 8
        tasks = sample_fulfillment_od_tasks(spec, n_tasks=n_tasks, seed=7800, goal_radius_nodes=goal_rad)
        traj_seed = 7400
        episode_len = 90
    elif domain_key == BOTTLENECK_3D_DOMAIN:
        gn = 20 if smoke else 38
        env = build_curved_3d_cave_env(seed=5000, gn=gn)
        n_tasks = 2 if smoke else 24
        goal_rad = 6 if smoke else 12
        tasks = sample_unseen_goal_tasks(
            env, n_tasks=n_tasks, seed=5600, goal_radius_nodes=goal_rad, avoid_states=None
        )
        traj_seed = 5300
        episode_len = 100
    else:
        raise ValueError(f"Unknown domain_key: {domain_key}")

    sup_true = (env.P_true > 0).astype(float).tocsr()
    sup_true.sort_indices()
    return env, sup_true, tasks, traj_seed, episode_len


def _compute_exact_policy_expected_steps(
    true_support_csr: sp.csr_matrix,
    pi_ext_csr: Optional[sp.csr_matrix],
    gm: np.ndarray,
    s0: int,
) -> Optional[float]:
    """Compute `<nu^pi, 1>` (expected transient steps to absorption under `pi`) directly from `(Pi_ext_csr, gm)`."""
    if bool(gm[s0]):
        return 0.0
    if pi_ext_csr is None:
        return None
    sealed = serialize_policy_csr(pi_ext_csr)
    pi_chk = deserialize_policy_csr(sealed)
    reached = _reachable_policy_rows(pi_chk, true_support_csr, gm, s0)
    if reached is None:
        return None
    states, rows = reached
    if len(states) == 0:
        return 0.0
    row_sums = np.asarray(rows.sum(axis=1)).ravel()
    if np.any(row_sums <= 0.0) or np.any(~np.isfinite(row_sums)):
        return None
    rows_norm = (sp.diags(1.0 / row_sums) @ rows).tocsr()
    pi_rr = rows_norm[:, states].tocsr()
    sys_mat = (sp.eye(len(states), format="csc") - pi_rr.tocsc()).tocsc()
    try:
        lu = spla.splu(sys_mat)
        t_vec = lu.solve(np.ones(len(states), dtype=float))
    except (RuntimeError, ValueError, np.linalg.LinAlgError):
        return None
    if not np.all(np.isfinite(t_vec)):
        return None
    loc = int(np.searchsorted(states, s0))
    return max(0.0, float(t_vec[loc]))


def _decompose_cost_terms_for_policy(
    cost_cert: Optional[KrigingCostCertificate],
    pi_ext_csr: Optional[sp.csr_matrix],
    true_support_csr: sp.csr_matrix,
    gm: np.ndarray,
    s0: int,
) -> Dict[str, Optional[float]]:
    """Decompose `_coupled_cost_functional_hi` into nominal cost, O(T^{-1/2}) statistical+ridge uncertainty,
    and the irreducible Nystrom basis tail `<nu^pi, B_q * tau_nys>` read-only.
    """
    empty = {
        "cost_nominal_mean_hi": None,
        "cost_stat_noise_hi": None,
        "cost_ridge_bias_hi": None,
        "cost_stat_total_hi": None,
        "cost_nystrom_floor_hi": None,
    }
    if bool(gm[s0]):
        return {k: 0.0 for k in empty}
    if (
        cost_cert is None
        or (not cost_cert.gof_passed)
        or cost_cert.Psi_basis is None
        or cost_cert.V_hat is None
        or pi_ext_csr is None
    ):
        return empty

    reached = _reachable_policy_rows(deserialize_policy_csr(serialize_policy_csr(pi_ext_csr)), true_support_csr, gm, s0)
    if reached is None:
        return empty
    states_r, rows = reached
    n_r = len(states_r)
    if n_r == 0:
        return {k: 0.0 for k in empty}

    row_sums = np.asarray(rows.sum(axis=1)).ravel()
    rows_norm = (sp.diags(1.0 / row_sums) @ rows).tocsr()
    pi_rr = rows_norm[:, states_r].tocsr()
    e_s0 = np.zeros(n_r, dtype=float)
    e_s0[int(np.searchsorted(states_r, s0))] = 1.0
    try:
        lu = spla.splu((sp.eye(n_r, format="csc") - pi_rr.tocsc()).tocsc())
        nu_hat = np.maximum(0.0, lu.solve(e_s0, trans="T"))
    except (RuntimeError, ValueError, np.linalg.LinAlgError):
        return empty
    if not np.all(np.isfinite(nu_hat)):
        return empty

    Psi_all = cost_cert.Psi_basis
    p = Psi_all.shape[1]
    Psi_r = Psi_all[states_r]
    u_nu = Psi_r.T @ nu_hat
    u_err = (n_r + 4.0) * U_MACH_F64 * _nonnegative_dot_hi(np.abs(Psi_r.T) @ nu_hat, n_r) + (n_r + 1.0) * ETA_SUB_F64
    try:
        factor = la.cho_factor(cost_cert.V_hat)
        z_nu = la.cho_solve(factor, u_nu)
    except la.LinAlgError:
        return empty
    if not np.all(np.isfinite(z_nu)):
        return empty

    q_sum = cost_cert.q_mid * float(np.sum(nu_hat))
    zb_raw = float(z_nu @ cost_cert.b_T)
    mean_nom = q_sum + zb_raw

    v_cnt = cost_cert.visit_counts
    vis_idx = np.flatnonzero(v_cnt > 0)
    n_vis = v_cnt[vis_idx].astype(float)
    Psi_vis = Psi_all[vis_idx]
    kz_vis = Psi_vis @ z_nu
    kz_err = (p + 4.0) * U_MACH_F64 * _nonnegative_dot_hi(np.abs(Psi_vis) @ np.abs(z_nu), p) + (p + 1.0) * ETA_SUB_F64
    abs_kz_hi = np.nextafter(np.abs(kz_vis) + kz_err, np.inf)
    lev_nu_hi = float(_leverage_hi(_scaled_row_l2_hi(z_nu), _weighted_l2_hi(abs_kz_hi, n_vis), cost_cert.lam_reg))
    noise_hi = _up2(cost_cert.beta_noise_hi * lev_nu_hi)

    bias = u_nu - cost_cert.G_hat @ z_nu
    bias_err = np.nextafter(u_err + _gram_action_error_hi(cost_cert.abs_G, z_nu, len(vis_idx)), np.inf)
    bias_hi = _up2(
        cost_cert.B_q
        * _up2(float(_scaled_row_l2_hi(bias)) * (1.0 + 4.0 * U_MACH_F64) + float(_scaled_row_l2_hi(bias_err)))
    )

    eps_vec = cost_cert.eps_vec
    trunc_hi = 0.0
    if eps_vec is not None and np.any(eps_vec > 0.0):
        raw_coeff = n_vis * kz_vis
        coeff_signed = np.zeros(cost_cert.n_states, dtype=float)
        coeff_signed[vis_idx] = -raw_coeff
        coeff_signed[states_r] += nu_hat
        coeff_pad = np.zeros(cost_cert.n_states, dtype=float)
        coeff_pad[vis_idx] = np.nextafter(
            np.nextafter(n_vis * kz_err, np.inf) + 4.0 * U_MACH_F64 * np.abs(raw_coeff) + 2.0 * ETA_SUB_F64, np.inf
        )
        coeff_hi = np.nextafter(np.abs(coeff_signed) * (1.0 + 4.0 * U_MACH_F64) + coeff_pad + ETA_SUB_F64, np.inf)
        trunc_l1 = float(_nonnegative_dot_hi(coeff_hi @ eps_vec, cost_cert.n_states))
        l2_tr_vis = float(_weighted_l2_hi(eps_vec[vis_idx], n_vis))
        trunc_cs = float(_up2(_nonnegative_dot_hi(nu_hat @ eps_vec[states_r], n_r) + _up1(lev_nu_hi * l2_tr_vis)))
        trunc_hi = min(trunc_l1, trunc_cs)

    return {
        "cost_nominal_mean_hi": finite_or_none(mean_nom),
        "cost_stat_noise_hi": finite_or_none(noise_hi),
        "cost_ridge_bias_hi": finite_or_none(bias_hi),
        "cost_stat_total_hi": finite_or_none(noise_hi + bias_hi),
        "cost_nystrom_floor_hi": finite_or_none(trunc_hi),
    }


def _transition_stat_radius_fraction(planner: KrigingGreenSPQLPlanner) -> float:
    """Compute `R_stat / R_total in [0, 1]`, separating pure zero-misspecification Ville radius
    `tau_stat = log(1/delta_b) + 0.5 * logdet_hub + 0.5 * B_theta^2` from Robbins misspecification drift.
    """
    tc = planner.trans_cert
    if tc is None or (not tc.gof_passed) or not math.isfinite(tc.ellipsoid_radius_R) or tc.ellipsoid_radius_R <= 0.0:
        return 1.0
    delta_b = (0.80 * tc.delta_kg) if tc.eps_logit_inf > 0.0 else tc.delta_kg
    tau_stat = math.log(1.0 / delta_b) + 0.5 * tc.logdet_hub_hi + 0.5 * (tc.B_theta ** 2)
    if not math.isfinite(tau_stat) or not math.isfinite(tc.tau_bar_hi) or tc.tau_bar_hi <= 0.0:
        return 1.0
    return float(min(1.0, max(0.0, math.sqrt(max(0.0, tau_stat) / tc.tau_bar_hi))))


def _augment_task_scaling_record(
    env: UnknownDiscreteKLEnv,
    true_support_csr: sp.csr_matrix,
    planner: KrigingGreenSPQLPlanner,
    r_stat_frac: float,
    s0: int,
    gm: np.ndarray,
    raw_res: Dict[str, Any],
    ver_rec: Dict[str, Any],
) -> Dict[str, Any]:
    """Attach relative width ratios and exact statistical vs. irreducible floor attribution to a verified task."""
    v_star = ver_rec.get("V_star")
    w_val = ver_rec.get("W")
    u_minus_j = ver_rec.get("U_minus_J")
    l_val = ver_rec.get("L")

    w_over_v = (float(w_val) / float(v_star)) if (v_star and v_star > 0.0 and finite_or_none(w_val) is not None) else None
    uj_over_v = (
        (float(u_minus_j) / float(v_star))
        if (v_star and v_star > 0.0 and finite_or_none(u_minus_j) is not None)
        else None
    )
    vl_over_v = (
        ((float(v_star) - float(l_val)) / float(v_star))
        if (v_star and v_star > 0.0 and finite_or_none(l_val) is not None)
        else None
    )

    sel_cand = str(raw_res.get("selected_candidate", ""))
    sel_info = raw_res.get("info_map", {}) if sel_cand == "map" else raw_res.get("info_row", {})

    eps_logit = float(planner.trans_cert.eps_logit_inf) if planner.trans_cert is not None else 0.0
    exp_steps = _compute_exact_policy_expected_steps(true_support_csr, raw_res.get("Pi_ext_csr"), gm, s0)
    exact_logit_floor = (
        2.0 * float(env.lam) * eps_logit * exp_steps if exp_steps is not None else None
    )

    q_glob = finite_or_none(sel_info.get("q_global_hi"))
    nom_kl = finite_or_none(sel_info.get("nom_kl_hi"))
    t1_kl = finite_or_none(sel_info.get("term1_kl_hi"))
    t2_kl = finite_or_none(sel_info.get("term2_kl_hi"))
    mis_kl = finite_or_none(sel_info.get("mis_kl_hi"))
    sum_nu_cert = finite_or_none(sel_info.get("sum_nu"))

    cost_parts = _decompose_cost_terms_for_policy(
        planner.cost_cert, raw_res.get("Pi_ext_csr"), true_support_csr, gm, s0
    )

    if t1_kl is not None and t2_kl is not None:
        trans_stat_hi = r_stat_frac * t1_kl + (r_stat_frac ** 2) * t2_kl
        trans_indirect_mis_hi = max(0.0, (t1_kl + t2_kl) - trans_stat_hi)
    else:
        trans_stat_hi = None
        trans_indirect_mis_hi = None

    c_stat = cost_parts["cost_stat_total_hi"]
    c_floor = cost_parts["cost_nystrom_floor_hi"]
    tot_stat_unc = (c_stat + trans_stat_hi) if (c_stat is not None and trans_stat_hi is not None) else None
    tot_irred_floor = (
        c_floor + (mis_kl or 0.0) + (trans_indirect_mis_hi or 0.0)
        if (c_floor is not None and mis_kl is not None and trans_indirect_mis_hi is not None)
        else None
    )

    out = dict(ver_rec)
    out.update({
        "W_over_V_star": w_over_v,
        "U_minus_J_over_V_star": uj_over_v,
        "V_star_minus_L_over_V_star": vl_over_v,
        "expected_hitting_steps_pi": exp_steps,
        "certified_sum_nu": sum_nu_cert,
        "eps_logit_declared": eps_logit,
        "exact_irreducible_logit_floor": exact_logit_floor,
        "certified_direct_logit_floor_hi": mis_kl,
        "q_global_hi": q_glob,
        "nom_kl_hi": nom_kl,
        "term1_kl_hi": t1_kl,
        "term2_kl_hi": t2_kl,
        "trans_stat_uncertainty_hi": trans_stat_hi,
        "trans_indirect_mis_ellipsoid_hi": trans_indirect_mis_hi,
        **cost_parts,
        "total_statistical_uncertainty_hi": tot_stat_unc,
        "total_irreducible_floor_hi": tot_irred_floor,
    })
    return out


def _summarize_scaling_records(records: Sequence[Dict[str, Any]]) -> Dict[str, Any]:
    base = summarize_verified_task_records(records)
    n = len(records)
    if n == 0:
        return base

    def _mean_opt(key: str) -> Optional[float]:
        vals = [finite_or_none(r.get(key)) for r in records]
        if any(v is None for v in vals):
            return None
        return float(np.mean(vals))

    w_ratios = [r["W_over_V_star"] for r in records if r.get("W_over_V_star") is not None]
    uj_ratios = [r["U_minus_J_over_V_star"] for r in records if r.get("U_minus_J_over_V_star") is not None]

    pooled_w_over_v = (
        float(base["mean_W"] / base["mean_V_star"])
        if (base.get("mean_W") is not None and base.get("mean_V_star") and base["mean_V_star"] > 0.0)
        else None
    )
    pooled_uj_over_v = (
        float(base["mean_U_minus_J"] / base["mean_V_star"])
        if (base.get("mean_U_minus_J") is not None and base.get("mean_V_star") and base["mean_V_star"] > 0.0)
        else None
    )

    base.update({
        "mean_W_over_V_star": _mean_opt("W_over_V_star"),
        "pooled_W_over_V_star": pooled_w_over_v,
        "mean_U_minus_J_over_V_star": _mean_opt("U_minus_J_over_V_star"),
        "pooled_U_minus_J_over_V_star": pooled_uj_over_v,
        "mean_V_star_minus_L_over_V_star": _mean_opt("V_star_minus_L_over_V_star"),
        "count_W_over_V_star_lt_50pct": sum(1 for x in w_ratios if x < 0.50),
        "count_W_over_V_star_lt_25pct": sum(1 for x in w_ratios if x < 0.25),
        "count_W_over_V_star_lt_15pct": sum(1 for x in w_ratios if x < 0.15),
        "frac_W_over_V_star_lt_50pct": float(sum(1 for x in w_ratios if x < 0.50) / n) if len(w_ratios) == n else None,
        "frac_W_over_V_star_lt_25pct": float(sum(1 for x in w_ratios if x < 0.25) / n) if len(w_ratios) == n else None,
        "frac_W_over_V_star_lt_15pct": float(sum(1 for x in w_ratios if x < 0.15) / n) if len(w_ratios) == n else None,
        "frac_U_minus_J_over_V_star_lt_25pct": float(sum(1 for x in uj_ratios if x < 0.25) / n) if len(uj_ratios) == n else None,
        "frac_U_minus_J_over_V_star_lt_15pct": float(sum(1 for x in uj_ratios if x < 0.15) / n) if len(uj_ratios) == n else None,
        "frac_U_minus_J_over_V_star_lt_10pct": float(sum(1 for x in uj_ratios if x < 0.10) / n) if len(uj_ratios) == n else None,
        "mean_expected_hitting_steps_pi": _mean_opt("expected_hitting_steps_pi"),
        "mean_certified_sum_nu": _mean_opt("certified_sum_nu"),
        "mean_exact_irreducible_logit_floor": _mean_opt("exact_irreducible_logit_floor"),
        "mean_certified_direct_logit_floor_hi": _mean_opt("certified_direct_logit_floor_hi"),
        "mean_cost_stat_total_hi": _mean_opt("cost_stat_total_hi"),
        "mean_cost_nystrom_floor_hi": _mean_opt("cost_nystrom_floor_hi"),
        "mean_term1_kl_hi": _mean_opt("term1_kl_hi"),
        "mean_term2_kl_hi": _mean_opt("term2_kl_hi"),
        "mean_trans_stat_uncertainty_hi": _mean_opt("trans_stat_uncertainty_hi"),
        "mean_trans_indirect_mis_ellipsoid_hi": _mean_opt("trans_indirect_mis_ellipsoid_hi"),
        "mean_total_statistical_uncertainty_hi": _mean_opt("total_statistical_uncertainty_hi"),
        "mean_total_irreducible_floor_hi": _mean_opt("total_irreducible_floor_hi"),
    })
    return base


def _job_spec_digest(job: Dict[str, Any]) -> str:
    payload = {
        "domain_key": job["domain_key"],
        "smoke": bool(job["smoke"]),
        "steps": int(job["steps"]),
        "config_key": job["config"]["config_key"],
        "regime": job["config"]["regime"],
        "planner_kwargs": job["config"]["planner_kwargs"],
        "delta": float(job["delta"]),
        "eps_tol": float(job["eps_tol"]),
    }
    return hashlib.sha256(json.dumps(payload, sort_keys=True).encode("utf-8")).hexdigest()


def _evaluate_exp5_job(job: Dict[str, Any]) -> Dict[str, Any]:
    """Execute or resume a single `(domain_key, config_key, T)` scaling slice."""
    enforce_single_thread_env(force=True)
    spec_sha = _job_spec_digest(job)
    ckpt_dir_str = job.get("checkpoint_dir")
    resume = bool(job.get("resume", True))
    job_id = f"{job['domain_key']}__{job['config']['config_key']}__T{int(job['steps'])}"
    ckpt_path = Path(ckpt_dir_str) / f"{job_id}.json" if ckpt_dir_str else None

    if resume and ckpt_path is not None and ckpt_path.is_file():
        try:
            cached = json.loads(ckpt_path.read_text(encoding="utf-8"))
            if (
                cached.get("job_spec_sha256") == spec_sha
                and cached.get("zero_slack_violations") == 0
                and cached.get("undecided_checks") == 0
            ):
                cached["loaded_from_checkpoint"] = True
                return cached
        except (OSError, ValueError, KeyError):
            pass

    t_job = time.perf_counter()
    domain_key = str(job["domain_key"])
    smoke = bool(job["smoke"])
    steps = int(job["steps"])
    cfg = job["config"]
    delta = float(job["delta"])
    eps_tol = float(job["eps_tol"])

    env, sup_true, tasks, traj_seed, episode_len = _build_domain_problem(domain_key, smoke)
    split = collect_chronological_split_passive(
        env, total_steps=steps, prefix_frac=0.50, episode_len=episode_len, seed=traj_seed
    )
    ds_full = split.full_dataset

    is_tabular = str(cfg["regime"]).startswith("regime_0_tabular")
    pl = KrigingGreenSPQLPlanner(
        ds_full,
        regime=str(cfg["regime"]),
        coords=None if is_tabular else env.coords,
        known_support_csr=sup_true,
        delta=delta,
        eps_tol=eps_tol,
        max_degree_bound=8,
        **cfg["planner_kwargs"],
    )

    r_stat_frac = _transition_stat_radius_fraction(pl)
    coarse_recs: List[Dict[str, Any]] = []
    full_recs: List[Dict[str, Any]] = []
    v_star_cache: Dict[int, Tuple[Any, Any]] = {}

    for t_idx, (s0, gm) in enumerate(tasks):
        lo_pair = pl.certify_lower_bounds_pair(s0, gm, include_row_kl_bound=True)
        rc = pl.solve_coarse_spql_policy(
            s0, gm, precomputed_lower=lo_pair, include_row_kl_lower=True, polish_rounds=0
        )
        rf = pl.solve_full_resolution_policy(
            s0, gm, precomputed_lower=lo_pair, include_row_kl_lower=True, improvement_rounds=1
        )
        vc = verify_planner_mode_result_zero_slack(
            env, sup_true, s0, gm, rc, v_star_cache=v_star_cache, cache_key=t_idx
        )
        vf = verify_planner_mode_result_zero_slack(
            env, sup_true, s0, gm, rf, v_star_cache=v_star_cache, cache_key=t_idx
        )
        coarse_recs.append(_augment_task_scaling_record(env, sup_true, pl, r_stat_frac, s0, gm, rc, vc))
        full_recs.append(_augment_task_scaling_record(env, sup_true, pl, r_stat_frac, s0, gm, rf, vf))

    coarse_sum = _summarize_scaling_records(coarse_recs)
    full_sum = _summarize_scaling_records(full_recs)
    witnesses = None if is_tabular else post_seal_structural_witnesses(env, pl)
    cc = pl.cost_cert
    tc = pl.trans_cert

    tot_viols = int(coarse_sum["zero_slack_violations"] + full_sum["zero_slack_violations"])
    tot_undec = int(coarse_sum["undecided_checks"] + full_sum["undecided_checks"])
    tot_passes = int(coarse_sum["oracle_pass_count"] + full_sum["oracle_pass_count"])

    out = sanitize_for_json({
        "job_id": job_id,
        "job_spec_sha256": spec_sha,
        "loaded_from_checkpoint": False,
        "domain_key": domain_key,
        "n_states": int(env.n_states),
        "n_tasks": len(tasks),
        "steps": steps,
        "config_key": cfg["config_key"],
        "label": cfg["label"],
        "regime": cfg["regime"],
        "effective_config": dict(pl.effective_config),
        "full_dataset_sha256": _dataset_sha256(ds_full),
        "offline_init_ms": float(pl.offline_init_ms),
        "cost_gof_passed": bool(cc.gof_passed) if cc is not None else None,
        "cost_gof_fallback": bool(cc.gof_fallback_triggered) if cc is not None else False,
        "cost_gof_reason": str(cc.gof_reason) if cc is not None else "tabular_kt",
        "trans_gof_passed": bool(tc.gof_passed) if tc is not None else None,
        "trans_gof_fallback": bool(tc.gof_fallback_triggered) if tc is not None else False,
        "trans_gof_reason": str(tc.gof_reason) if tc is not None else "tabular_row_kl_cp",
        "ellipsoid_radius_R": finite_or_none(tc.ellipsoid_radius_R) if tc is not None else None,
        "transition_stat_radius_fraction": r_stat_frac if tc is not None else None,
        "post_seal_witnesses": witnesses,
        "oracle_pass_count": tot_passes,
        "zero_slack_violations": tot_viols,
        "undecided_checks": tot_undec,
        "coarse_spql": {
            "summary": coarse_sum,
            "tasks": coarse_recs,
        },
        "full_res": {
            "summary": full_sum,
            "tasks": full_recs,
        },
        "wall_clock_s": float(time.perf_counter() - t_job),
    })

    if ckpt_path is not None:
        write_strict_json(ckpt_path, out)
    return out


def _fit_loglog_slope(t_vals: Sequence[int], y_vals: Sequence[Optional[float]]) -> Optional[float]:
    """OLS slope of `log(y)` vs `log(T)` across positive finite pairs (theoretical O(T^{-1/2}) -> -0.5)."""
    pairs = [
        (math.log(float(t)), math.log(float(y)))
        for t, y in zip(t_vals, y_vals)
        if t > 0 and y is not None and math.isfinite(float(y)) and float(y) > 0.0
    ]
    if len(pairs) < 2:
        return None
    xs = np.array([p[0] for p in pairs], dtype=float)
    ys = np.array([p[1] for p in pairs], dtype=float)
    x_c = xs - float(np.mean(xs))
    denom = float(np.dot(x_c, x_c))
    if denom <= 0.0:
        return None
    return float(np.dot(x_c, ys - float(np.mean(ys))) / denom)


def run_exp5_sample_scaling(
    *,
    smoke: bool = False,
    max_workers: int = 4,
    output_dir: Optional[Path] = None,
    domains: Optional[Sequence[str]] = None,
    fulfillment_budgets: Optional[Sequence[int]] = None,
    bottleneck_3d_budgets: Optional[Sequence[int]] = None,
    resume: bool = True,
) -> Dict[str, Any]:
    """Execute Frontier 1B Sample-Size Convergence & Irreducible Floor Attribution (`exp5_sample_scaling`)."""
    enforce_single_thread_env(force=True)
    t0 = time.perf_counter()
    pre_manifest = verify_frozen_packages_untouched()

    sel_domains = tuple(domains) if domains is not None else VALID_DOMAINS
    for d_key in sel_domains:
        if d_key not in VALID_DOMAINS:
            raise ValueError(f"Unknown domain `{d_key}`; expected subset of {VALID_DOMAINS}.")

    t_fulfill = tuple(int(x) for x in (fulfillment_budgets if fulfillment_budgets is not None else (SMOKE_T_FULFILLMENT if smoke else FULL_T_FULFILLMENT)))
    t_3d = tuple(int(x) for x in (bottleneck_3d_budgets if bottleneck_3d_budgets is not None else (SMOKE_T_BOTTLENECK_3D if smoke else FULL_T_BOTTLENECK_3D)))

    ckpt_dir = (Path(output_dir).resolve() / "checkpoints_exp5") if output_dir is not None else None
    if ckpt_dir is not None:
        ckpt_dir.mkdir(parents=True, exist_ok=True)

    jobs: List[Dict[str, Any]] = []
    for d_key in sel_domains:
        cfgs = FULFILLMENT_CONFIGS if d_key == FULFILLMENT_DOMAIN else BOTTLENECK_3D_CONFIGS
        t_grid = t_fulfill if d_key == FULFILLMENT_DOMAIN else t_3d
        for t_steps in t_grid:
            for cfg in cfgs:
                jobs.append({
                    "domain_key": d_key,
                    "smoke": bool(smoke),
                    "steps": int(t_steps),
                    "config": cfg,
                    "delta": 0.05,
                    "eps_tol": 0.15,
                    "checkpoint_dir": str(ckpt_dir) if ckpt_dir is not None else None,
                    "resume": bool(resume),
                })

    # Launch largest-T jobs first to minimize tail latency on multi-core nodes.
    jobs_sorted = sorted(jobs, key=lambda j: (-int(j["steps"]), j["domain_key"], j["config"]["config_key"]))
    workers = max(1, min(int(max_workers), len(jobs_sorted)))
    raw_results: List[Dict[str, Any]] = []
    if workers == 1:
        for jb in jobs_sorted:
            raw_results.append(_evaluate_exp5_job(jb))
    else:
        with ProcessPoolExecutor(max_workers=workers) as ex:
            futs = [ex.submit(_evaluate_exp5_job, jb) for jb in jobs_sorted]
            for fut in as_completed(futs):
                raw_results.append(fut.result())

    by_key: Dict[Tuple[str, str, int], Dict[str, Any]] = {
        (r["domain_key"], r["config_key"], int(r["steps"])): r for r in raw_results
    }

    domains_out: Dict[str, Any] = {}
    total_passes = 0
    total_viols = 0
    total_undec = 0
    resumed_count = sum(1 for r in raw_results if r.get("loaded_from_checkpoint"))

    for d_key in sel_domains:
        cfgs = FULFILLMENT_CONFIGS if d_key == FULFILLMENT_DOMAIN else BOTTLENECK_3D_CONFIGS
        t_grid = t_fulfill if d_key == FULFILLMENT_DOMAIN else t_3d
        first_rec = by_key[(d_key, cfgs[0]["config_key"], int(t_grid[0]))]

        configs_out: Dict[str, Any] = {}
        for cfg in cfgs:
            ck = cfg["config_key"]
            by_t: Dict[str, Any] = {}
            for t_steps in t_grid:
                rec = by_key[(d_key, ck, int(t_steps))]
                total_passes += int(rec["oracle_pass_count"])
                total_viols += int(rec["zero_slack_violations"])
                total_undec += int(rec["undecided_checks"])

                if ck != "tabular_known" and (d_key, "tabular_known", int(t_steps)) in by_key:
                    tab_rec = by_key[(d_key, "tabular_known", int(t_steps))]
                    rec["W_ratio_coarse_vs_tabular"] = exact_width_ratio(
                        [t["W"] for t in rec["coarse_spql"]["tasks"]],
                        [t["W"] for t in tab_rec["coarse_spql"]["tasks"]],
                    )
                    rec["W_ratio_full_vs_tabular"] = exact_width_ratio(
                        [t["W"] for t in rec["full_res"]["tasks"]],
                        [t["W"] for t in tab_rec["full_res"]["tasks"]],
                    )
                else:
                    rec["W_ratio_coarse_vs_tabular"] = 1.0 if ck == "tabular_known" else None
                    rec["W_ratio_full_vs_tabular"] = 1.0 if ck == "tabular_known" else None

                by_t[str(t_steps)] = rec

            # Compute empirical convergence slopes across T
            t_list = list(t_grid)
            c_stat_series = [by_t[str(t)]["coarse_spql"]["summary"].get("mean_total_statistical_uncertainty_hi") for t in t_list]
            f_stat_series = [by_t[str(t)]["full_res"]["summary"].get("mean_total_statistical_uncertainty_hi") for t in t_list]
            c_w_series = [by_t[str(t)]["coarse_spql"]["summary"].get("mean_W") for t in t_list]
            f_w_series = [by_t[str(t)]["full_res"]["summary"].get("mean_W") for t in t_list]

            def _first_crossing_t(mode_key: str, field: str, thresh: float) -> Optional[int]:
                for t in t_list:
                    val = by_t[str(t)][mode_key]["summary"].get(field)
                    if val is not None and float(val) < thresh:
                        return int(t)
                return None

            configs_out[ck] = {
                "config_key": ck,
                "label": cfg["label"],
                "regime": cfg["regime"],
                "planner_kwargs": cfg["planner_kwargs"],
                "empirical_slopes": {
                    "coarse_stat_unc_dlog_dlogT": _fit_loglog_slope(t_list, c_stat_series),
                    "full_stat_unc_dlog_dlogT": _fit_loglog_slope(t_list, f_stat_series),
                    "coarse_W_dlog_dlogT": _fit_loglog_slope(t_list, c_w_series),
                    "full_W_dlog_dlogT": _fit_loglog_slope(t_list, f_w_series),
                },
                "milestone_crossings_T": {
                    "coarse_pooled_W_over_V_lt_50pct": _first_crossing_t("coarse_spql", "pooled_W_over_V_star", 0.50),
                    "coarse_pooled_W_over_V_lt_25pct": _first_crossing_t("coarse_spql", "pooled_W_over_V_star", 0.25),
                    "coarse_pooled_W_over_V_lt_15pct": _first_crossing_t("coarse_spql", "pooled_W_over_V_star", 0.15),
                    "full_pooled_W_over_V_lt_50pct": _first_crossing_t("full_res", "pooled_W_over_V_star", 0.50),
                    "full_pooled_W_over_V_lt_25pct": _first_crossing_t("full_res", "pooled_W_over_V_star", 0.25),
                    "full_pooled_W_over_V_lt_15pct": _first_crossing_t("full_res", "pooled_W_over_V_star", 0.15),
                    "full_pooled_U_minus_J_over_V_lt_15pct": _first_crossing_t("full_res", "pooled_U_minus_J_over_V_star", 0.15),
                },
                "by_T": by_t,
            }

        domains_out[d_key] = {
            "domain_key": d_key,
            "n_states": int(first_rec["n_states"]),
            "n_tasks": int(first_rec["n_tasks"]),
            "T_grid": list(t_grid),
            "configs": configs_out,
        }

    post_manifest = verify_frozen_packages_untouched()
    if pre_manifest["option_b_source_sha256"] != post_manifest["option_b_source_sha256"]:
        raise RuntimeError("Frozen Option B source digests changed during Experiment 5!")

    summary = sanitize_for_json({
        "experiment": "exp5_sample_scaling",
        "frontier": "1B_sample_size_convergence_and_irreducible_floor",
        "smoke": bool(smoke),
        "domains_executed": list(sel_domains),
        "total_jobs": len(jobs),
        "resumed_jobs_from_checkpoint": resumed_count,
        "oracle_pass_count": total_passes,
        "zero_slack_violations": total_viols,
        "undecided_checks": total_undec,
        "all_zero_slack_verified": (total_viols == 0 and total_undec == 0),
        "domains": domains_out,
        "source_sha256": sha256_file(Path(__file__).resolve()),
        "frozen_immutability_check": post_manifest,
        "wall_clock_s": float(time.perf_counter() - t0),
    })

    if output_dir is not None:
        out_path = Path(output_dir).resolve()
        out_path.mkdir(parents=True, exist_ok=True)
        write_strict_json(out_path / "exp5_sample_scaling.json", summary)
        write_text_atomic(out_path / "exp5_sample_scaling.md", format_exp5_markdown(summary))
    return summary


def format_exp5_markdown(summary: Dict[str, Any]) -> str:
    lines = [
        "# Experiment 5 (Frontier 1B) — Sample-Size Convergence `W(T) -> 0` & Irreducible Floor Attribution",
        "",
        f"- **Mode**: `{'smoke' if summary['smoke'] else 'full'}` | **Jobs**: `{summary['total_jobs']}` (`{summary['resumed_jobs_from_checkpoint']}` resumed)",
        f"- **Zero-Slack Oracle**: **`{summary['zero_slack_violations']}`** violations, **`{summary['undecided_checks']}`** undecided (`{summary['oracle_pass_count']}` checks passed) in `{_fmt(summary['wall_clock_s'], 2, suffix='s')}`",
        "",
    ]
    domain_titles = {
        FULFILLMENT_DOMAIN: "1. Multi-Hub Fulfillment Network (`seed = 7000`)",
        BOTTLENECK_3D_DOMAIN: "2. 3D Bottleneck Cave Network (`seed = 5000`)",
    }
    for d_key in summary["domains_executed"]:
        dom = summary["domains"][d_key]
        lines.extend([
            f"## {domain_titles.get(d_key, d_key)} (`N = {dom['n_states']}`, `tasks = {dom['n_tasks']}`, `T in {dom['T_grid']}`)",
            "",
            "| Config | `T` | Witness (Cost/Trans) | GoF | Mode | `L` | `J` (`Reg`) | `U_struct_row` | `U_glob` | `W` | `W / V*` | `<50%/<25%/<15%` | Stat Unc | Direct Logit Floor (`Exact`) | Viols |",
            "| :--- | ---: | :---: | :---: | :---: | ---: | ---: | ---: | ---: | ---: | ---: | :---: | ---: | ---: | ---: |",
        ])
        for ck, c_dat in dom["configs"].items():
            for t_val in dom["T_grid"]:
                rec = c_dat["by_T"][str(t_val)]
                pw = rec.get("post_seal_witnesses") or {}
                cw_p = (pw.get("cost_contract") or {}).get("passed")
                tw_p = (pw.get("transition_contract") or {}).get("passed")
                wit_str = "—" if pw == {} else f"{'P' if cw_p else 'F'}/{'P' if tw_p else 'F'}"
                gof_str = "—" if rec["cost_gof_passed"] is None else f"{'P' if rec['cost_gof_passed'] else 'F'}/{'P' if rec['trans_gof_passed'] else 'F'}"
                for m_lbl, m_key in (("PQ", "coarse_spql"), ("FS", "full_res")):
                    ms = rec[m_key]["summary"]
                    cross_str = (
                        f"{ms['count_W_over_V_star_lt_50pct']}/{ms['count_W_over_V_star_lt_25pct']}/{ms['count_W_over_V_star_lt_15pct']}"
                    )
                    fl_str = (
                        f"{_fmt(ms.get('mean_certified_direct_logit_floor_hi'), 3)} "
                        f"({_fmt(ms.get('mean_exact_irreducible_logit_floor'), 3)})"
                    )
                    lines.append(
                        f"| `{ck}` | `{t_val:,}` | {wit_str} | {gof_str} | {m_lbl} | "
                        f"{_fmt(ms['mean_L'], 3)} | {_fmt(ms['mean_J'], 3)} ({_fmt(ms['mean_regret'], 3)}) | "
                        f"{_fmt(ms['mean_U_struct_row'], 3)} | {_fmt(ms['mean_U_global'], 3)} | "
                        f"**{_fmt(ms['mean_W'], 3)}** | **{_fmt(ms.get('pooled_W_over_V_star'), 2, scale=100, suffix='%')}** | "
                        f"`{cross_str}` | {_fmt(ms.get('mean_total_statistical_uncertainty_hi'), 3)} | {fl_str} | `{ms['zero_slack_violations']}` |"
                    )
            sl = c_dat["empirical_slopes"]
            lines.append(
                f"| *`{ck}` slopes* | — | — | — | PQ/FS | — | — | — | — | "
                f"`dlogW/dlogT={_fmt(sl['full_W_dlog_dlogT'], 3)}` | — | — | "
                f"`dlogStat/dlogT={_fmt(sl['full_stat_unc_dlog_dlogT'], 3)}` | — | — |"
            )
        lines.append("")
    return "\n".join(lines)


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(
        description="Experiment 5 (Frontier 1B): Sample-Size Convergence W(T)->0 & Irreducible Floor Attribution."
    )
    mode_grp = parser.add_mutually_exclusive_group()
    mode_grp.add_argument("--smoke", action="store_true", help="Fast local verification sweep (< 45s).")
    mode_grp.add_argument("--full", action="store_true", help="Full high-T convergence sweep for cluster execution.")
    parser.add_argument("--out-dir", "--output-dir", dest="out_dir", type=str, default=None, help="Output directory.")
    parser.add_argument(
        "--workers", "--max-workers", dest="workers", type=int, default=min(8, os.cpu_count() or 4),
        help="Max worker processes.",
    )
    parser.add_argument(
        "--domains",
        type=str,
        default=",".join(VALID_DOMAINS),
        help=f"Comma-separated subset of {VALID_DOMAINS}.",
    )
    parser.add_argument("--no-resume", "--force-recompute", dest="no_resume", action="store_true", help="Ignore checkpoints.")
    args = parser.parse_args(argv)

    smoke = not bool(args.full)
    if args.out_dir is None:
        out_dir = ROOT / ".tmp" / f"or_r1_exp5_{'smoke' if smoke else 'full'}"
    else:
        out_dir = Path(args.out_dir).resolve()
    doms = [d.strip() for d in str(args.domains).split(",") if d.strip()]

    summary = run_exp5_sample_scaling(
        smoke=smoke,
        max_workers=int(args.workers),
        output_dir=out_dir,
        domains=doms,
        resume=not bool(args.no_resume),
    )
    print(
        f"[EXP5-SCALING] mode={'smoke' if smoke else 'full'} "
        f"jobs={summary['total_jobs']} resumed={summary['resumed_jobs_from_checkpoint']} "
        f"passes={summary['oracle_pass_count']} violations={summary['zero_slack_violations']} "
        f"undecided={summary['undecided_checks']} elapsed={_fmt(summary['wall_clock_s'], 2, suffix='s')} "
        f"out={out_dir}",
        flush=True,
    )
    return 0 if summary["all_zero_slack_verified"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
