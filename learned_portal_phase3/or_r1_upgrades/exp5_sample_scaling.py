"""Experiment 5 (`exp5_sample_scaling`, Frontier 1B):
Sample-Size Convergence and Certified Upper-Bound Terms.

Charts finite-sample certificate convergence across trajectory budgets `T` on:
  1. `fulfillment_seed_7000`: Multi-Hub Stochastic Fulfillment & Consolidation SSP (`seed = 7000`, `N = 2,593`)
       - `--full`: `T in {100k, 240k, 500k, 1M, 2.5M, 5M}` across `16` cross-hub OD queries and a 4-rung
         structural prior / landmark ladder (`p_dr=16 eps=0.028`, `p_dr=16 eps=0.012`, `p_dr=24 eps=0.0080`,
         `p_dr=32 eps=0.0035`) plus matched `Tabular_Multistep_Known`.
  2. `bottleneck_3d_seed_5000`: Curved 3D Bottleneck Network SSP (`seed = 5000`, `N = 15,604` in `--full`)
       - `--full`: `T in {230k, 460k, 1M, 2.5M}` across `24` unseen goal queries for default (`p_dr=16 eps=0.028`),
         high-resolution (`p_dr=32 eps=0.0125`), and matched `Tabular_Multistep_Known`.

Full mode uses two independent logging streams per domain. Each stream supplies nested
trajectory prefixes and the same query roster at every budget. At each `(domain, logging_seed, config, T)`, records:
  - Certified endpoints `L`, `J`, `U`, `U_global`, `U_struct_row`, `U_tabular_row`, `W`, `W / V*`, `(U - J) / V*`;
  - Threshold crossing rates for `W / V* < {50%, 25%, 15%}` and `(U - J) / V* < {25%, 15%, 10%}`;
  - Certified global upper-bound terms, including the direct logit-misspecification allowance `mis_kl_hi`
    and certified occupancy total `sum_nu`;
  - A matched multi-resolution ladder refining `(p_cost, p_drift, B_theta, eps_logit_inf)` jointly;
  - 100% post-seal zero-slack interval oracle checks (`0` violations, `0` undecided) and true structural witnesses;
  - Atomic per-job checkpoints under `<out_dir>/checkpoints_exp5/` for resumable 128-core cluster execution.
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
import scipy.sparse as sp

from green_response.core import enforce_single_thread_env
from learned_portal_phase3.kriging_green_certificates import (
    KrigingGreenSPQLPlanner,
)
from learned_portal_phase3.kriging_green_certificates.basis_and_priors import (
    collect_chronological_split_passive,
)
from learned_portal_phase3.kriging_green_certificates.multistep_certificates_and_spql import (
    _dataset_sha256,
)
from learned_portal_phase3.or_supplementary.exp2_or_fulfillment_network import (
    build_multi_hub_fulfillment_ssp,
    sample_fulfillment_od_tasks,
)
from learned_portal_phase3.or_supplementary.oracle_and_utils import (
    ROOT,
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
    UnknownDiscreteKLEnv,
    build_curved_3d_cave_env,
    sample_unseen_goal_tasks,
)

FULFILLMENT_DOMAIN = "fulfillment_seed_7000"
BOTTLENECK_3D_DOMAIN = "bottleneck_3d_seed_5000"
VALID_DOMAINS: Tuple[str, ...] = (FULFILLMENT_DOMAIN, BOTTLENECK_3D_DOMAIN)

FIRST_LOGGING_SEED = {FULFILLMENT_DOMAIN: 7400, BOTTLENECK_3D_DOMAIN: 5300}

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
        "config_key": "kg2a_p24_eps0080",
        "label": "KG-Known (24 lm, eps_logit=0.0080 refined)",
        "regime": "regime_b2_track2a",
        "planner_kwargs": {
            "n_cost_basis": 120,
            "B_q": 0.50,
            "n_drift_landmarks": 24,
            "B_theta": 1.30,
            "eps_logit_inf": 0.0080,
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
        episode_len = 90
    elif domain_key == BOTTLENECK_3D_DOMAIN:
        gn = 20 if smoke else 38
        env = build_curved_3d_cave_env(seed=5000, gn=gn)
        n_tasks = 2 if smoke else 24
        goal_rad = 6 if smoke else 12
        tasks = sample_unseen_goal_tasks(
            env, n_tasks=n_tasks, seed=5600, goal_radius_nodes=goal_rad, avoid_states=None
        )
        episode_len = 100
    else:
        raise ValueError(f"Unknown domain_key: {domain_key}")

    sup_true = (env.P_true > 0).astype(float).tocsr()
    sup_true.sort_indices()
    return env, sup_true, tasks, FIRST_LOGGING_SEED[domain_key], episode_len


# Fields returned by the frozen global upper-bound verifier for its selected policy.
GLOBAL_UPPER_FIELDS = (
    "q_global_hi", "nom_kl_hi", "term1_kl_hi", "term2_kl_hi", "mis_kl_hi",
    "unobs_kl_hi", "tabular_kl_hi", "occupancy_error_hi", "sum_nu",
)


def _augment_task_scaling_record(
    raw_res: Dict[str, Any],
    ver_rec: Dict[str, Any],
) -> Dict[str, Any]:
    """Attach relative widths and the verifier's certified global upper-bound terms."""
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

    return {
        **ver_rec,
        "W_over_V_star": w_over_v,
        "U_minus_J_over_V_star": uj_over_v,
        "V_star_minus_L_over_V_star": vl_over_v,
        **{key: finite_or_none(sel_info.get(key)) for key in GLOBAL_UPPER_FIELDS},
    }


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
        **{f"mean_{key}": _mean_opt(key) for key in GLOBAL_UPPER_FIELDS},
    })
    return base


def _job_spec_digest(job: Dict[str, Any]) -> str:
    payload = {
        "domain_key": job["domain_key"],
        "logging_seed": job["logging_seed"],
        "smoke": bool(job["smoke"]),
        "steps": int(job["steps"]),
        "config": job["config"],
        "delta": float(job["delta"]),
        "eps_tol": float(job["eps_tol"]),
    }
    return hashlib.sha256(json.dumps(payload, sort_keys=True, allow_nan=False).encode("utf-8")).hexdigest()


def _evaluate_exp5_job(job: Dict[str, Any]) -> Dict[str, Any]:
    """Execute or resume a single `(domain_key, logging_seed, config_key, T)` scaling slice."""
    enforce_single_thread_env(force=True)
    spec_sha = _job_spec_digest(job)
    ckpt_dir_str = job.get("checkpoint_dir")
    resume = bool(job.get("resume", True))
    logging_seed = job["logging_seed"]
    job_id = f"{job['domain_key']}__logging_{logging_seed}__{job['config']['config_key']}__T{int(job['steps'])}"
    ckpt_path = Path(ckpt_dir_str) / f"{job_id}.json" if ckpt_dir_str else None

    t_job = time.perf_counter()
    domain_key = str(job["domain_key"])
    smoke = bool(job["smoke"])
    steps = int(job["steps"])
    cfg = job["config"]
    delta = float(job["delta"])
    eps_tol = float(job["eps_tol"])

    env, sup_true, tasks, _, episode_len = _build_domain_problem(domain_key, smoke)
    split = collect_chronological_split_passive(
        env, total_steps=steps, prefix_frac=0.50, episode_len=episode_len, seed=logging_seed
    )
    ds_full = split.full_dataset
    binding = {
        "job_id": job_id,
        "logging_seed": logging_seed,
        "source_sha256": sha256_file(Path(__file__).resolve()),
        "full_dataset_sha256": _dataset_sha256(ds_full),
        "job_spec_sha256": spec_sha,
    }

    if resume and ckpt_path is not None and ckpt_path.is_file():
        try:
            cached = json.loads(ckpt_path.read_text(encoding="utf-8"))
            if (
                isinstance(cached, dict)
                and all(cached.get(key) == digest for key, digest in binding.items())
                and cached.get("zero_slack_violations") == 0
                and cached.get("undecided_checks") == 0
            ):
                cached["loaded_from_checkpoint"] = True
                return cached
        except (OSError, ValueError, KeyError):
            pass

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
        coarse_recs.append(_augment_task_scaling_record(rc, vc))
        full_recs.append(_augment_task_scaling_record(rf, vf))

    coarse_sum = _summarize_scaling_records(coarse_recs)
    full_sum = _summarize_scaling_records(full_recs)
    witnesses = None if is_tabular else post_seal_structural_witnesses(env, pl)
    cc = pl.cost_cert
    tc = pl.trans_cert

    tot_viols = int(coarse_sum["zero_slack_violations"] + full_sum["zero_slack_violations"])
    tot_undec = int(coarse_sum["undecided_checks"] + full_sum["undecided_checks"])
    tot_passes = int(coarse_sum["oracle_pass_count"] + full_sum["oracle_pass_count"])

    out = sanitize_for_json({
        **binding,
        "loaded_from_checkpoint": False,
        "domain_key": domain_key,
        "n_states": int(env.n_states),
        "n_tasks": len(tasks),
        "steps": steps,
        "config_key": cfg["config_key"],
        "label": cfg["label"],
        "regime": cfg["regime"],
        "effective_config": dict(pl.effective_config),
        "offline_init_ms": float(pl.offline_init_ms),
        "cost_gof_passed": bool(cc.gof_passed) if cc is not None else None,
        "cost_gof_fallback": bool(cc.gof_fallback_triggered) if cc is not None else False,
        "cost_gof_reason": str(cc.gof_reason) if cc is not None else "tabular_kt",
        "trans_gof_passed": bool(tc.gof_passed) if tc is not None else None,
        "trans_gof_fallback": bool(tc.gof_fallback_triggered) if tc is not None else False,
        "trans_gof_reason": str(tc.gof_reason) if tc is not None else "tabular_row_kl_cp",
        "ellipsoid_radius_R": finite_or_none(tc.ellipsoid_radius_R) if tc is not None else None,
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


def _trace_statistics(by_t: Dict[str, Any], t_grid: Sequence[int]) -> Dict[str, Any]:
    c_w_series = [by_t[str(t)]["coarse_spql"]["summary"].get("mean_W") for t in t_grid]
    f_w_series = [by_t[str(t)]["full_res"]["summary"].get("mean_W") for t in t_grid]

    def _first_crossing_t(mode_key: str, field: str, thresh: float) -> Optional[int]:
        for t in t_grid:
            val = by_t[str(t)][mode_key]["summary"].get(field)
            if val is not None and float(val) < thresh:
                return int(t)
        return None

    return {
        "empirical_slopes": {
            "coarse_W_dlog_dlogT": _fit_loglog_slope(t_grid, c_w_series),
            "full_W_dlog_dlogT": _fit_loglog_slope(t_grid, f_w_series),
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
    }


def run_exp5_sample_scaling(
    *,
    smoke: bool = False,
    max_workers: int = 4,
    output_dir: Optional[Path] = None,
    domains: Optional[Sequence[str]] = None,
    fulfillment_budgets: Optional[Sequence[int]] = None,
    bottleneck_3d_budgets: Optional[Sequence[int]] = None,
    logging_seeds_per_domain: Optional[int] = None,
    resume: bool = True,
) -> Dict[str, Any]:
    """Execute Frontier 1B Sample-Size Convergence & Certified Upper-Bound Reporting."""
    enforce_single_thread_env(force=True)
    t0 = time.perf_counter()
    pre_manifest = verify_frozen_packages_untouched()
    source_sha256 = sha256_file(Path(__file__).resolve())

    sel_domains = tuple(domains) if domains is not None else VALID_DOMAINS
    stream_count = (1 if smoke else 2) if logging_seeds_per_domain is None else logging_seeds_per_domain
    if stream_count < 1 or not sel_domains or len(sel_domains) != len(set(sel_domains)):
        raise ValueError("Choose distinct domains and at least one logging stream per domain.")
    for d_key in sel_domains:
        if d_key not in VALID_DOMAINS:
            raise ValueError(f"Unknown domain `{d_key}`; expected subset of {VALID_DOMAINS}.")

    t_fulfill = tuple(int(x) for x in (fulfillment_budgets if fulfillment_budgets is not None else (SMOKE_T_FULFILLMENT if smoke else FULL_T_FULFILLMENT)))
    t_3d = tuple(int(x) for x in (bottleneck_3d_budgets if bottleneck_3d_budgets is not None else (SMOKE_T_BOTTLENECK_3D if smoke else FULL_T_BOTTLENECK_3D)))

    ckpt_dir = (Path(output_dir).resolve() / "checkpoints_exp5") if output_dir is not None else None
    if ckpt_dir is not None:
        ckpt_dir.mkdir(parents=True, exist_ok=True)

    seeds_by_domain = {
        key: range(FIRST_LOGGING_SEED[key], FIRST_LOGGING_SEED[key] + stream_count) for key in sel_domains
    }
    jobs: List[Dict[str, Any]] = []
    for d_key in sel_domains:
        cfgs = FULFILLMENT_CONFIGS if d_key == FULFILLMENT_DOMAIN else BOTTLENECK_3D_CONFIGS
        t_grid = t_fulfill if d_key == FULFILLMENT_DOMAIN else t_3d
        for seed in seeds_by_domain[d_key]:
            for t_steps in t_grid:
                for cfg in cfgs:
                    jobs.append({
                        "domain_key": d_key,
                        "logging_seed": seed,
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

    if any(r["source_sha256"] != source_sha256 for r in raw_results):
        raise RuntimeError("Experiment 5 source digest changed during execution.")

    by_key: Dict[Tuple[str, int, str, int], Dict[str, Any]] = {
        (r["domain_key"], r["logging_seed"], r["config_key"], int(r["steps"])): r for r in raw_results
    }

    domains_out: Dict[str, Any] = {}
    total_passes = 0
    total_viols = 0
    total_undec = 0
    all_witnesses_passed = True
    resumed_count = sum(1 for r in raw_results if r.get("loaded_from_checkpoint"))

    for d_key in sel_domains:
        cfgs = FULFILLMENT_CONFIGS if d_key == FULFILLMENT_DOMAIN else BOTTLENECK_3D_CONFIGS
        t_grid = t_fulfill if d_key == FULFILLMENT_DOMAIN else t_3d
        seeds = seeds_by_domain[d_key]
        first_rec = by_key[(d_key, seeds[0], cfgs[0]["config_key"], int(t_grid[0]))]

        configs_out: Dict[str, Any] = {}
        for cfg in cfgs:
            ck = cfg["config_key"]
            traces = {}
            for seed in seeds:
                by_t: Dict[str, Any] = {}
                for t_steps in t_grid:
                    rec = by_key[(d_key, seed, ck, int(t_steps))]
                    total_passes += int(rec["oracle_pass_count"])
                    total_viols += int(rec["zero_slack_violations"])
                    total_undec += int(rec["undecided_checks"])
                    if not str(cfg["regime"]).startswith("regime_0_tabular"):
                        witnesses = rec.get("post_seal_witnesses") or {}
                        all_witnesses_passed &= all(
                            (witnesses.get(contract) or {}).get("passed") is True
                            for contract in ("cost_contract", "transition_contract")
                        )

                    if ck != "tabular_known":
                        tab_rec = by_key[(d_key, seed, "tabular_known", int(t_steps))]
                        rec["W_ratio_coarse_vs_tabular"] = exact_width_ratio(
                            [t["W"] for t in rec["coarse_spql"]["tasks"]],
                            [t["W"] for t in tab_rec["coarse_spql"]["tasks"]],
                        )
                        rec["W_ratio_full_vs_tabular"] = exact_width_ratio(
                            [t["W"] for t in rec["full_res"]["tasks"]],
                            [t["W"] for t in tab_rec["full_res"]["tasks"]],
                        )
                    else:
                        rec["W_ratio_coarse_vs_tabular"] = 1.0
                        rec["W_ratio_full_vs_tabular"] = 1.0

                    by_t[str(t_steps)] = rec

                traces[str(seed)] = {"by_T": by_t, **_trace_statistics(by_t, t_grid)}

            stream_means = {}
            for t_steps in t_grid:
                per_mode = {}
                for mode in ("coarse_spql", "full_res"):
                    summaries = [trace["by_T"][str(t_steps)][mode]["summary"] for trace in traces.values()]
                    metrics = {}
                    for key in summaries[0]:
                        if key.startswith(("mean_", "pooled_", "frac_")):
                            values = [row[key] for row in summaries]
                            metrics[key] = float(np.mean(values)) if None not in values else None
                    per_mode[mode] = {"summary": metrics}
                stream_means[str(t_steps)] = per_mode
            configs_out[ck] = {
                **cfg,
                "by_logging_seed": traces,
                "stream_means_by_T": stream_means,
                **_trace_statistics(stream_means, t_grid),
            }
            if len(seeds) == 1:
                configs_out[ck]["by_T"] = traces[str(seeds[0])]["by_T"]

        domains_out[d_key] = {
            "domain_key": d_key,
            "n_states": int(first_rec["n_states"]),
            "n_tasks": int(first_rec["n_tasks"]),
            "T_grid": list(t_grid),
            "logging_seeds": list(seeds),
            "n_logging_streams": len(seeds),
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
        "n_logging_streams": sum(map(len, seeds_by_domain.values())),
        "total_jobs": len(jobs),
        "resumed_jobs_from_checkpoint": resumed_count,
        "oracle_pass_count": total_passes,
        "zero_slack_violations": total_viols,
        "undecided_checks": total_undec,
        "all_zero_slack_verified": (total_viols == 0 and total_undec == 0),
        "all_witnesses_passed": all_witnesses_passed,
        "all_verified": bool(total_viols == 0 and total_undec == 0 and all_witnesses_passed),
        "domains": domains_out,
        "source_sha256": source_sha256,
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
        "# Experiment 5 (Frontier 1B) — Sample-Size Convergence and Certified Upper-Bound Terms",
        "",
        f"- **Mode**: `{'smoke' if summary['smoke'] else 'full'}` | **Jobs**: `{summary['total_jobs']}` (`{summary['resumed_jobs_from_checkpoint']}` resumed)",
        f"- **Zero-Slack Oracle**: **`{summary['zero_slack_violations']}`** violations, **`{summary['undecided_checks']}`** undecided (`{summary['oracle_pass_count']}` checks passed) in `{_fmt(summary['wall_clock_s'], 2, suffix='s')}`",
        f"- **All structural witnesses passed** `{summary['all_witnesses_passed']}`. **Run verified** `{summary['all_verified']}`.",
        "",
        "The global upper-bound terms come from the verifier for the deployed policy. `mis_kl_hi` is the certified direct logit-misspecification allowance. The ellipsoid terms use the full certified radius. The verifier reports `sum_nu` as its occupancy total and `occupancy_error_hi` as a separate error allowance.",
        "",
        "The witness rungs refine `(p_cost, p_drift, B_theta, eps_logit_inf)` jointly along a matched multi-resolution ladder. Differences in interval width reflect the combined changes.",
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
            f"Equal-weight means across {dom['n_logging_streams']} logging streams. Each stream uses the same queries at every budget.",
            "",
            "| Config | `T` | Mean PQ width | Mean FS width |",
            "| :--- | ---: | ---: | ---: |",
        ])
        for ck, config in dom["configs"].items():
            for t, modes in config["stream_means_by_T"].items():
                pq = modes["coarse_spql"]["summary"]["mean_W"]
                fs = modes["full_res"]["summary"]["mean_W"]
                lines.append(f"| `{ck}` | {t} | {_fmt(pq, 3)} | {_fmt(fs, 3)} |")
        for seed in dom["logging_seeds"]:
            lines.extend([
                "", f"### Logging seed {seed}", "",
                "| Config | `T` | Witness (Cost/Trans) | GoF | Mode | `L` | `J` (`Reg`) | `U_struct_row` | `U_glob` | `W` | `W / V*` | `<50%/<25%/<15%` | Viols |",
                "| :--- | ---: | :---: | :---: | :---: | ---: | ---: | ---: | ---: | ---: | ---: | :---: | ---: |",
            ])
            term_rows = []
            for ck, config in dom["configs"].items():
                c_dat = config["by_logging_seed"][str(seed)]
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
                        lines.append(
                            f"| `{ck}` | `{t_val:,}` | {wit_str} | {gof_str} | {m_lbl} | "
                            f"{_fmt(ms['mean_L'], 3)} | {_fmt(ms['mean_J'], 3)} ({_fmt(ms['mean_regret'], 3)}) | "
                            f"{_fmt(ms['mean_U_struct_row'], 3)} | {_fmt(ms['mean_U_global'], 3)} | "
                            f"**{_fmt(ms['mean_W'], 3)}** | **{_fmt(ms.get('pooled_W_over_V_star'), 2, scale=100, suffix='%')}** | "
                            f"`{cross_str}` | `{ms['zero_slack_violations']}` |"
                        )
                        terms = " | ".join(_fmt(ms.get(f"mean_{key}"), 3) for key in GLOBAL_UPPER_FIELDS)
                        term_rows.append(f"| `{ck}` | `{t_val:,}` | {m_lbl} | {terms} |")
                sl = c_dat["empirical_slopes"]
                lines.append(
                    f"| *`{ck}` slopes* | — | — | — | PQ/FS | — | — | — | — | "
                    f"`dlogW/dlogT={_fmt(sl['full_W_dlog_dlogT'], 3)}` | — | — | — |"
                )
            lines.extend([
                "",
                "### Mean certified global upper-bound terms",
                "",
                "| Config | `T` | Mode | " + " | ".join(f"`{key}`" for key in GLOBAL_UPPER_FIELDS) + " |",
                "| :--- | ---: | :---: | " + "---: | " * len(GLOBAL_UPPER_FIELDS),
                *term_rows,
                "",
            ])
    return "\n".join(lines)


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(
        description="Experiment 5 (Frontier 1B): Sample-Size Convergence and Certified Upper-Bound Terms."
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
    parser.add_argument("--logging-seeds-per-domain", type=int, help="Consecutive seeds from each domain's prespecified first seed (smoke 1, full 2).")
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
        logging_seeds_per_domain=args.logging_seeds_per_domain,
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
    return 0 if summary["all_verified"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
