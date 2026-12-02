"""Experiment 4 (`exp4_prior_misspecification`):
Structural Prior Complexity Bound `(B_q, B_theta)` Sensitivity & Misspecification Sweep.

Sweeps prior multiplier `gamma in {0.25, 0.50, 0.75, 1.00, 1.50, 2.00}` scaling declared
`(B_q, B_theta) <- (gamma * B_q_base, gamma * B_theta_base)` for BOTH `regime_b2_track2a`
and `regime_b2_track2b` (`50/50` split) across BOTH `Coarse-SPQL` and `Full-Res` on:
  1. `e2_smooth_seed_5000`: Smooth structural E2 3D cave (`seed = 5000`, `24` tasks; `B_q_0 = 0.50`, `B_theta_0 = 1.30`)
  2. `adversarial_cliff_seed_9100`: Non-smooth discontinuous cost & shear-vortex cliff (`seed = 9100`, `24` tasks; `B_q_0 = 0.68`, `B_theta_0 = 1.40`)

Verifies:
  - `0` zero-slack interval oracle violations across ALL `gamma` in both smooth and misspecified regimes;
  - Safe Goodness-of-Fit (GoF) tabular fallback under severe under-specification (`gamma in {0.25, 0.50}`)
    and discontinuous cliff misspecification (`seed = 9100`);
  - Strong persistent certificate tightening (`W_ratio << 1`) under conservative over-specification (`gamma in {1.50, 2.00}`).
"""
from __future__ import annotations

import os
for _k in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "VECLIB_MAXIMUM_THREADS", "NUMEXPR_NUM_THREADS"):
    os.environ[_k] = "1"

from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
import time
from typing import Any, Dict, List, Optional, Sequence, Tuple

import numpy as np

from green_response.core import enforce_single_thread_env
from learned_portal_phase3.kriging_green_certificates import (
    KrigingGreenSPQLPlanner,
)
from learned_portal_phase3.kriging_green_certificates.basis_and_priors import (
    _collect_passive_splits,
)
from learned_portal_phase3.kriging_green_certificates.run_option_b_dev_benchmark import (
    build_adversarial_cliff_2d_env,
)
from learned_portal_phase3.spql_core import (
    build_curved_3d_cave_env,
    sample_unseen_goal_tasks,
)

from .oracle_and_utils import (
    PASS,
    UNDECIDED,
    VIOLATION,
    _fmt,
    exact_width_ratio,
    post_seal_structural_witnesses,
    sanitize_for_json,
    summarize_verified_task_records,
    verify_frozen_packages_untouched,
    verify_planner_mode_result_zero_slack,
    write_strict_json,
    write_text_atomic,
)

DEFAULT_GAMMAS: Tuple[float, ...] = (0.25, 0.50, 0.75, 1.00, 1.50, 2.00)
SMOKE_GAMMAS: Tuple[float, ...] = (0.25, 1.00, 2.00)

SMOOTH_REGIME_KEY = "e2_smooth_seed_5000"
CLIFF_REGIME_KEY = "adversarial_cliff_seed_9100"
TRACK_2A = "regime_b2_track2a"
TRACK_2B = "regime_b2_track2b"
TABULAR_KNOWN = "regime_0_tabular_multistep_known"
TABULAR_RADIUS = "regime_0_tabular_multistep_radius"


def _build_regime_instance(regime_key: str, smoke: bool):
    """Construct deterministic environment, 50/50 split dataset, tasks, and base priors."""
    if regime_key == SMOOTH_REGIME_KEY:
        gn = 20 if smoke else 38
        steps = 36000 if smoke else 460000
        n_tasks = 2 if smoke else 24
        goal_rad = 6 if smoke else 12
        env = build_curved_3d_cave_env(seed=5000, gn=gn)
        split_50 = _collect_passive_splits(
            env, total_steps=steps, prefix_fracs=(0.50,), episode_len=100, seed=5300
        )[0]
        tasks = sample_unseen_goal_tasks(
            env, n_tasks=n_tasks, seed=5600, goal_radius_nodes=goal_rad, avoid_states=None
        )
        r_max = 1.05 * (2.0 / float(gn - 1))
        base_b_q, base_b_theta = 0.50, 1.30
    elif regime_key == CLIFF_REGIME_KEY:
        grid_n = 20 if smoke else 24
        steps = 20000 if smoke else 60000
        n_tasks = 2 if smoke else 24
        goal_rad = 4 if smoke else 5
        env = build_adversarial_cliff_2d_env(seed=9100, grid_n=grid_n)
        split_50 = _collect_passive_splits(
            env, total_steps=steps, prefix_fracs=(0.50,), episode_len=80, seed=9200, ambient_reset_prob=1.0
        )[0]
        tasks = sample_unseen_goal_tasks(
            env, n_tasks=n_tasks, seed=9300, goal_radius_nodes=goal_rad, avoid_states=None
        )
        r_max = 1.05 * (2.0 / float(grid_n - 1))
        base_b_q, base_b_theta = 0.68, 1.40
    else:
        raise ValueError(f"Unknown regime_key: {regime_key}")

    split_50.verify()
    sup_true = (env.P_true > 0).astype(float).tocsr()
    sup_true.sort_indices()
    return env, split_50, tasks, sup_true, r_max, base_b_q, base_b_theta


def _run_planner_and_verify(
    env,
    sup_true,
    tasks,
    planner: KrigingGreenSPQLPlanner,
) -> Dict[str, Any]:
    coarse_recs: List[Dict[str, Any]] = []
    full_recs: List[Dict[str, Any]] = []
    v_star_cache: Dict[int, Tuple[Any, Any]] = {}
    for t_idx, (s0, gm) in enumerate(tasks):
        lo_pair = planner.certify_lower_bounds_pair(s0, gm, include_row_kl_bound=True)
        rc = planner.solve_coarse_spql_policy(
            s0, gm, precomputed_lower=lo_pair, include_row_kl_lower=True, polish_rounds=0
        )
        rf = planner.solve_full_resolution_policy(
            s0, gm, precomputed_lower=lo_pair, include_row_kl_lower=True, improvement_rounds=1
        )
        coarse_recs.append(
            verify_planner_mode_result_zero_slack(
                env, sup_true, s0, gm, rc, v_star_cache=v_star_cache, cache_key=t_idx
            )
        )
        full_recs.append(
            verify_planner_mode_result_zero_slack(
                env, sup_true, s0, gm, rf, v_star_cache=v_star_cache, cache_key=t_idx
            )
        )

    cc = planner.cost_cert
    tc = planner.trans_cert
    return {
        "offline_init_ms": float(planner.offline_init_ms),
        "B_q": planner.effective_config.get("B_q"),
        "B_theta": planner.effective_config.get("B_theta"),
        "cost_gof_passed": bool(cc.gof_passed) if cc is not None else None,
        "cost_gof_fallback": bool(cc.gof_fallback_triggered) if cc is not None else False,
        "cost_gof_reason": str(cc.gof_reason) if cc is not None else "tabular_kt",
        "cost_gof_max_patch_z_ratio": float(cc.gof_max_patch_z_ratio) if cc is not None else 0.0,
        "cost_gof_empty_intersections": int(cc.gof_n_empty_state_intersections) if cc is not None else 0,
        "trans_gof_passed": bool(tc.gof_passed) if tc is not None else None,
        "trans_gof_fallback": bool(tc.gof_fallback_triggered) if tc is not None else False,
        "trans_gof_reason": str(tc.gof_reason) if tc is not None else "tabular_row_kl_cp",
        "trans_gof_n_row_violations": int(tc.gof_n_row_violations) if tc is not None else 0,
        "trans_gof_max_patch_drift_ratio": float(tc.gof_max_patch_drift_ratio) if tc is not None else 0.0,
        "post_seal_witnesses": post_seal_structural_witnesses(env, planner) if cc is not None or tc is not None else None,
        "deployed_value_oracle": {
            mode: {
                status: sum(rec["upper_checks"]["deployed"]["U"] == status for rec in records)
                for status in (PASS, VIOLATION, UNDECIDED)
            }
            for mode, records in (("coarse_spql", coarse_recs), ("full_res", full_recs))
        },
        "coarse_spql": {
            "summary": summarize_verified_task_records(coarse_recs),
            "tasks": coarse_recs,
        },
        "full_res": {
            "summary": summarize_verified_task_records(full_recs),
            "tasks": full_recs,
        },
    }


def _evaluate_exp4_job(job: Dict[str, Any]) -> Dict[str, Any]:
    """Worker job: either tabular baseline (`gamma is None`) or a `(regime_key, gamma)` slice."""
    enforce_single_thread_env(force=True)
    t_job = time.perf_counter()
    regime_key = str(job["regime_key"])
    smoke = bool(job["smoke"])
    gamma = job["gamma"]

    env, split_50, tasks, sup_true, r_max, base_b_q, base_b_theta = _build_regime_instance(regime_key, smoke)
    ds_full = split_50.full_dataset

    if gamma is None:
        pl_tk = KrigingGreenSPQLPlanner(
            ds_full, regime=TABULAR_KNOWN, coords=None, known_support_csr=sup_true, delta=0.05, eps_tol=0.15
        )
        pl_tr = KrigingGreenSPQLPlanner(
            ds_full, regime=TABULAR_RADIUS, coords=env.coords, known_support_csr=None, r_max=r_max, delta=0.05, eps_tol=0.15
        )
        return {
            "kind": "tabular_ref",
            "regime_key": regime_key,
            "n_states": int(env.n_states),
            "steps": int(ds_full.total_steps),
            "n_tasks": len(tasks),
            "base_B_q": base_b_q,
            "base_B_theta": base_b_theta,
            TABULAR_KNOWN: _run_planner_and_verify(env, sup_true, tasks, pl_tk),
            TABULAR_RADIUS: _run_planner_and_verify(env, sup_true, tasks, pl_tr),
            "wall_clock_s": float(time.perf_counter() - t_job),
        }

    g_val = float(gamma)
    bq_scaled = g_val * base_b_q
    bt_scaled = g_val * base_b_theta

    pl_2a = KrigingGreenSPQLPlanner(
        ds_full,
        regime=TRACK_2A,
        coords=env.coords,
        known_support_csr=sup_true,
        B_q=bq_scaled,
        B_theta=bt_scaled,
        delta=0.05,
        eps_tol=0.15,
    )
    pl_2b = KrigingGreenSPQLPlanner(
        split_50.inference_dataset,
        regime=TRACK_2B,
        coords=env.coords,
        known_support_csr=None,
        r_max=r_max,
        split_dataset=split_50,
        B_q=bq_scaled,
        B_theta=bt_scaled,
        delta=0.05,
        eps_tol=0.15,
    )

    return {
        "kind": "gamma_slice",
        "regime_key": regime_key,
        "gamma": g_val,
        "B_q_scaled": bq_scaled,
        "B_theta_scaled": bt_scaled,
        TRACK_2A: _run_planner_and_verify(env, sup_true, tasks, pl_2a),
        TRACK_2B: _run_planner_and_verify(env, sup_true, tasks, pl_2b),
        "wall_clock_s": float(time.perf_counter() - t_job),
    }


def run_exp4_prior_misspecification(
    *,
    smoke: bool = False,
    max_workers: int = 4,
    output_dir: Optional[Path] = None,
    gammas: Optional[Sequence[float]] = None,
) -> Dict[str, Any]:
    """Execute Experiment 4 (`(B_q, B_theta)` sensitivity & misspecification sweep)."""
    t0 = time.perf_counter()
    pre_manifest = verify_frozen_packages_untouched()

    eff_gammas = tuple(float(g) for g in (gammas if gammas is not None else (SMOKE_GAMMAS if smoke else DEFAULT_GAMMAS)))
    regime_keys = (SMOOTH_REGIME_KEY, CLIFF_REGIME_KEY)

    jobs: List[Dict[str, Any]] = []
    for rk in regime_keys:
        jobs.append({"regime_key": rk, "smoke": bool(smoke), "gamma": None})
        for g in eff_gammas:
            jobs.append({"regime_key": rk, "smoke": bool(smoke), "gamma": float(g)})

    workers = max(1, min(int(max_workers), len(jobs)))
    if workers == 1:
        raw_results = [_evaluate_exp4_job(j) for j in jobs]
    else:
        with ProcessPoolExecutor(max_workers=workers) as ex:
            raw_results = list(ex.map(_evaluate_exp4_job, jobs))

    tab_refs = {r["regime_key"]: r for r in raw_results if r["kind"] == "tabular_ref"}
    slices_by_reg: Dict[str, List[Dict[str, Any]]] = {rk: [] for rk in regime_keys}
    for r in raw_results:
        if r["kind"] == "gamma_slice":
            slices_by_reg[r["regime_key"]].append(r)

    regimes_out: Dict[str, Any] = {}
    total_viols = 0
    total_undecided = 0
    total_passes = 0

    for rk in regime_keys:
        tref = tab_refs[rk]
        for tk_name in (TABULAR_KNOWN, TABULAR_RADIUS):
            for mk in ("coarse_spql", "full_res"):
                ms = tref[tk_name][mk]["summary"]
                total_viols += ms["zero_slack_violations"]
                total_undecided += ms["undecided_checks"]
                total_passes += ms["oracle_pass_count"]

        w_tk_c = [t["W"] for t in tref[TABULAR_KNOWN]["coarse_spql"]["tasks"]]
        w_tk_f = [t["W"] for t in tref[TABULAR_KNOWN]["full_res"]["tasks"]]
        w_tr_c = [t["W"] for t in tref[TABULAR_RADIUS]["coarse_spql"]["tasks"]]
        w_tr_f = [t["W"] for t in tref[TABULAR_RADIUS]["full_res"]["tasks"]]

        sorted_slices = sorted(slices_by_reg[rk], key=lambda d: d["gamma"])
        sweep_entries: Dict[str, Any] = {}
        for sl in sorted_slices:
            g_str = f"{sl['gamma']:.2f}"
            for tr_name, w_ref_c, w_ref_f in (
                (TRACK_2A, w_tk_c, w_tk_f),
                (TRACK_2B, w_tr_c, w_tr_f),
            ):
                tr_dat = sl[tr_name]
                cs = tr_dat["coarse_spql"]["summary"]
                fs = tr_dat["full_res"]["summary"]
                total_viols += cs["zero_slack_violations"] + fs["zero_slack_violations"]
                total_undecided += cs["undecided_checks"] + fs["undecided_checks"]
                total_passes += cs["oracle_pass_count"] + fs["oracle_pass_count"]
                tr_dat["W_ratio_coarse_vs_matched_tabular"] = exact_width_ratio(
                    [t["W"] for t in tr_dat["coarse_spql"]["tasks"]], w_ref_c
                )
                tr_dat["W_ratio_full_vs_matched_tabular"] = exact_width_ratio(
                    [t["W"] for t in tr_dat["full_res"]["tasks"]], w_ref_f
                )
            sweep_entries[g_str] = {
                "gamma": sl["gamma"],
                "B_q_scaled": sl["B_q_scaled"],
                "B_theta_scaled": sl["B_theta_scaled"],
                TRACK_2A: sl[TRACK_2A],
                TRACK_2B: sl[TRACK_2B],
            }

        regimes_out[rk] = {
            "n_states": tref["n_states"],
            "steps": tref["steps"],
            "n_tasks": tref["n_tasks"],
            "base_B_q": tref["base_B_q"],
            "base_B_theta": tref["base_B_theta"],
            "tabular_reference": {
                TABULAR_KNOWN: tref[TABULAR_KNOWN],
                TABULAR_RADIUS: tref[TABULAR_RADIUS],
            },
            "gamma_sweep": sweep_entries,
        }

    post_manifest = verify_frozen_packages_untouched()
    if pre_manifest["option_b_source_sha256"] != post_manifest["option_b_source_sha256"]:
        raise RuntimeError("Frozen Option B source digests changed during Experiment 4!")

    summary = sanitize_for_json({
        "experiment": "exp4_prior_misspecification",
        "smoke": bool(smoke),
        "gammas": list(eff_gammas),
        "oracle_pass_count": total_passes,
        "zero_slack_violations": total_viols,
        "undecided_checks": total_undecided,
        "regimes": regimes_out,
        "frozen_immutability_check": post_manifest,
        "wall_clock_s": float(time.perf_counter() - t0),
    })

    if output_dir is not None:
        output_dir = Path(output_dir)
        write_strict_json(output_dir / "exp4_prior_misspecification.json", summary)
        write_text_atomic(output_dir / "exp4_prior_misspecification.md", format_exp4_markdown(summary))
    return summary


def format_exp4_markdown(summary: Dict[str, Any]) -> str:
    def witness_status(witness):
        if witness.get("passed") is None:
            return "N/A"
        return "PASS" if witness["passed"] else "FAIL"

    def oracle_counts(counts):
        return " / ".join(str(counts[status]) for status in (PASS, VIOLATION, UNDECIDED))

    lines = [
        "# Experiment 4 — Structural Prior Complexity Bound `(B_q, B_theta)` Sensitivity & Misspecification Sweep",
        "",
        f"- **Mode**: `{'smoke' if summary['smoke'] else 'full'}` | **Multipliers `gamma`**: `{summary['gammas']}`",
        f"- **Zero-Slack Oracle**: **`{summary['zero_slack_violations']}`** violations, **`{summary['undecided_checks']}`** undecided (`{summary['oracle_pass_count']}` checks passed)",
        "",
    ]
    titles = {
        SMOOTH_REGIME_KEY: "1. Smooth Structural Regime — E2 3D Cave (`seed = 5000`)",
        CLIFF_REGIME_KEY: "2. Adversarial Non-Smooth Cliff & Shear-Vortex Regime (`seed = 9100`)",
    }
    for rk in (SMOOTH_REGIME_KEY, CLIFF_REGIME_KEY):
        ro = summary["regimes"][rk]
        lines.extend([
            f"## {titles[rk]} (`N = {ro['n_states']}`, `steps = {ro['steps']:,}`, `tasks = {ro['n_tasks']}`)",
            "",
            "| `gamma` | `(B_q, B_theta)` | Track | Cost GoF Fallback | Transition GoF Fallback | Cost Witness | Transition Witness | Coarse Deployed `U` Oracle (Pass / Violation / Undecided) | Full Deployed `U` Oracle (Pass / Violation / Undecided) | Coarse `L` | Coarse `J` (`Reg`) | Coarse `U` | Coarse `W` (`W_ratio`) | Full `W` (`W_ratio`) | All Violations |",
            "| ---: | :---: | :--- | :---: | :---: | :--- | :--- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |",
        ])
        for g_str, ge in ro["gamma_sweep"].items():
            bq_s = ge["B_q_scaled"]
            bt_s = ge["B_theta_scaled"]
            for tr_name in (TRACK_2A, TRACK_2B):
                td = ge[tr_name]
                cs = td["coarse_spql"]["summary"]
                fs = td["full_res"]["summary"]
                pw = td["post_seal_witnesses"] or {}
                cw = pw.get("cost_contract") or {}
                tw = pw.get("transition_contract") or {}
                cost_witness = f"{witness_status(cw)} (residual / allowance {_fmt(cw.get('max_tail_ratio'))})"
                trans_witness = (
                    f"{witness_status(tw)} (norm {_fmt(tw.get('whitened_norm_hi'))} / {_fmt(tw.get('B_theta'))}, "
                    f"residual / allowance {_fmt(tw.get('residual_ratio'))})"
                )
                deployed = td["deployed_value_oracle"]
                wrc = td["W_ratio_coarse_vs_matched_tabular"]
                wrf = td["W_ratio_full_vs_matched_tabular"]
                viols = cs["zero_slack_violations"] + fs["zero_slack_violations"]
                lines.append(
                    f"| `{g_str}` | `({_fmt(bq_s, 3)}, {_fmt(bt_s, 3)})` | `{tr_name}` | "
                    f"{td['cost_gof_fallback']} | {td['trans_gof_fallback']} | {cost_witness} | {trans_witness} | "
                    f"{oracle_counts(deployed['coarse_spql'])} | {oracle_counts(deployed['full_res'])} | "
                    f"{_fmt(cs['mean_L'], 3)} | {_fmt(cs['mean_J'], 3)} ({_fmt(cs['mean_regret'], 3)}) | "
                    f"{_fmt(cs['mean_U'], 3)} | **{_fmt(cs['mean_W'], 3)}** (`{_fmt(wrc)}`) | "
                    f"{_fmt(fs['mean_W'], 3)} (`{_fmt(wrf)}`) | `{viols}` |"
                )
        lines.append("")
    return "\n".join(lines)
