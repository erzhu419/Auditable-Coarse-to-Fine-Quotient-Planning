"""Experiment 1 (`exp1_radius_false_positives`):
50/50 Split `r_max = 1.50 * h_grid` Wall-Blocked & Diagonal False-Positive Radius Stress Test.

Compares frozen `50/50` Track 2B (`regime_b2_track2b`, Coarse-SPQL & Full-Res) against matched
`regime_0_tabular_multistep_radius` (Coarse-SPQL & Full-Res) at `r_max in {1.05 * h_grid, 1.50 * h_grid}`
across E2 3D dev maps (`5000, 5001, 5002, 5003`, 24 tasks/map = 96 tasks; smoke mode: 1 map / 2 tasks).

Verifies:
  1. At `1.50 * h_grid`, the public radius candidate graph `C(i)` contains thousands of wall-blocked
     and diagonal false-positive directed edges (`P_true[i, j] == 0`), while `100%` of true transitions
     are enclosed (`0` missed true edges) AND Track 2B's prefix-frozen `O_1(i)` contains `0` false-positive edges.
  2. Strict `50/50` prefix/suffix chronological splitting (`ChronologicalSplitDataset.verify()`, zero leakage).
  3. `0` zero-slack interval oracle violations and `0` undecided checks across all configurations.
"""
from __future__ import annotations

import os
for _k in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "VECLIB_MAXIMUM_THREADS", "NUMEXPR_NUM_THREADS"):
    os.environ[_k] = "1"

from concurrent.futures import ProcessPoolExecutor
import math
from pathlib import Path
import time
from typing import Any, Dict, List, Optional, Sequence, Tuple

import numpy as np
import scipy.sparse as sp

from green_response.core import enforce_single_thread_env
from learned_portal_phase3.kriging_green_certificates import (
    KrigingGreenSPQLPlanner,
    build_local_radius_support_csr,
)
from learned_portal_phase3.kriging_green_certificates.basis_and_priors import (
    _collect_passive_splits,
)
from learned_portal_phase3.kriging_green_certificates.multistep_certificates_and_spql import (
    _dataset_sha256,
)
from learned_portal_phase3.spql_core import (
    build_curved_3d_cave_env,
    sample_unseen_goal_tasks,
)

from .oracle_and_utils import (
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

DEFAULT_SEEDS: Tuple[int, ...] = (5000, 5001, 5002, 5003)
RADIUS_MULTS: Tuple[float, ...] = (1.05, 1.50)
TABULAR_RADIUS = "regime_0_tabular_multistep_radius"
TRACK_2B = "regime_b2_track2b"
TRACK_2B_ESCAPE_PROTOCOL = (
    "Track 2B runs the frozen 7a103e9 build_kriging_transition_certificate, which intersects "
    "suffix Clopper–Pearson (delta_unobs/2) with full-log Row-KL/Clopper–Pearson "
    "(delta_row_kl and delta_cp). Each uses its own time-uniform budget. "
    "suffix_escape_rate reports the raw suffix escape rate against the prefix support."
)


def _escape_bound_stats(trans_cert) -> Dict[str, Any]:
    """Summarize statewise escape-probability upper bounds on Track 2B."""
    if trans_cert is None:
        return {}
    rho_tab = np.asarray(trans_cert.rho_unobs_hi, dtype=float)
    stats = {
        "rho_unobs_full_mean": float(np.mean(rho_tab)),
        "rho_unobs_full_median": float(np.median(rho_tab)),
        "rho_unobs_full_p90": float(np.percentile(rho_tab, 90.0)),
        "rho_unobs_full_max": float(np.max(rho_tab)),
        "r_unobs_kl_available": trans_cert.r_unobs_kl_hi is not None,
    }
    if trans_cert.r_unobs_kl_hi is None:
        return {
            **stats,
            "rho_escape_o1_mean": None,
            "rho_escape_o1_median": None,
            "rho_escape_o1_p90": None,
            "rho_escape_o1_max": None,
            "r_unobs_kl_finite_states": None,
            "r_unobs_kl_median_finite": None,
            "r_unobs_kl_p90_finite": None,
        }
    r_kl_un = np.asarray(trans_cert.r_unobs_kl_hi, dtype=float)
    fin_r = r_kl_un[np.isfinite(r_kl_un)]
    rho_o1 = np.where(np.isfinite(r_kl_un), -np.expm1(-np.minimum(r_kl_un, 700.0)), 1.0)
    return {
        **stats,
        "rho_escape_o1_mean": float(np.mean(rho_o1)),
        "rho_escape_o1_median": float(np.median(rho_o1)),
        "rho_escape_o1_p90": float(np.percentile(rho_o1, 90.0)),
        "rho_escape_o1_max": float(np.max(rho_o1)),
        "r_unobs_kl_finite_states": int(len(fin_r)),
        "r_unobs_kl_median_finite": float(np.median(fin_r)) if len(fin_r) > 0 else None,
        "r_unobs_kl_p90_finite": float(np.percentile(fin_r, 90.0)) if len(fin_r) > 0 else None,
    }


def _evaluate_exp1_seed(job: Dict[str, Any]) -> Dict[str, Any]:
    enforce_single_thread_env(force=True)
    t_seed = time.perf_counter()
    seed = int(job["seed"])
    gn = int(job["gn"])
    steps = int(job["steps"])
    n_tasks = int(job["n_tasks"])
    goal_radius_nodes = int(job["goal_radius_nodes"])
    delta = float(job["delta"])
    eps_tol = float(job["eps_tol"])
    radius_mults = tuple(float(m) for m in job["radius_mults"])

    env = build_curved_3d_cave_env(seed=seed, gn=gn)
    split_50 = _collect_passive_splits(
        env, total_steps=steps, prefix_fracs=(0.50,), episode_len=100, seed=seed + 300
    )[0]
    split_50.verify()

    tasks = sample_unseen_goal_tasks(
        env, n_tasks=n_tasks, seed=seed + 600, goal_radius_nodes=goal_radius_nodes, avoid_states=None
    )
    sup_true = (env.P_true > 0).astype(float).tocsr()
    sup_true.sort_indices()

    o1_csr = (split_50.warmup_dataset.trans_counts > 0).astype(float).tocsr()
    o1_csr.sort_indices()
    o1_false_pos = int((o1_csr - o1_csr.multiply(sup_true)).nnz)
    if o1_false_pos != 0:
        raise AssertionError(f"Prefix O_1 contained {o1_false_pos} impossible edges!")

    row_deg_warm = np.diff(o1_csr.indptr)
    hits_csr = split_50.inference_dataset.trans_counts.multiply(o1_csr).tocsr()
    raw_o1_hits = int(hits_csr.sum())
    suffix_steps = int(split_50.inference_dataset.total_steps)
    suffix_escape_rate = (suffix_steps - raw_o1_hits) / suffix_steps if suffix_steps > 0 else 0.0

    h_grid = 2.0 / float(gn - 1)
    v_star_cache: Dict[int, Tuple[Any, Any]] = {}
    radii_out: Dict[str, Any] = {}

    for mult in radius_mults:
        r_key = f"r_{mult:.2f}h"
        r_max = float(mult) * h_grid
        cand_csr = build_local_radius_support_csr(env.coords, r_max)
        covered_true = int(sup_true.multiply(cand_csr).nnz)
        true_edges = int(sup_true.nnz)
        cand_edges = int(cand_csr.nnz)
        fp_edges = int(cand_edges - covered_true)
        missed_true_edges = int(true_edges - covered_true)

        pl_tab = KrigingGreenSPQLPlanner(
            split_50.full_dataset,
            regime=TABULAR_RADIUS,
            coords=env.coords,
            known_support_csr=None,
            r_max=r_max,
            split_dataset=None,
            delta=delta,
            eps_tol=eps_tol,
            max_degree_bound=8,
        )
        pl_2b = KrigingGreenSPQLPlanner(
            split_50.inference_dataset,
            regime=TRACK_2B,
            coords=env.coords,
            known_support_csr=None,
            r_max=r_max,
            split_dataset=split_50,
            delta=delta,
            eps_tol=eps_tol,
            max_degree_bound=8,
        )

        methods_out: Dict[str, Any] = {}
        for m_name, pl in ((TABULAR_RADIUS, pl_tab), (TRACK_2B, pl_2b)):
            coarse_recs: List[Dict[str, Any]] = []
            full_recs: List[Dict[str, Any]] = []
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
                vc["one_step_lower_fallback"] = bool(lo_pair["status"] == "same_event_1step_fallback")
                vf["one_step_lower_fallback"] = bool(lo_pair["status"] == "same_event_1step_fallback")
                coarse_recs.append(vc)
                full_recs.append(vf)

            cost_gof_fb = bool(pl.cost_cert.gof_fallback_triggered) if pl.cost_cert is not None else False
            trans_gof_fb = bool(pl.trans_cert.gof_fallback_triggered) if pl.trans_cert is not None else False
            gof_fb_cnt = int(cost_gof_fb) + int(trans_gof_fb)
            c_sum = summarize_verified_task_records(coarse_recs)
            f_sum = summarize_verified_task_records(full_recs)

            methods_out[m_name] = {
                "offline_init_ms": float(pl.offline_init_ms),
                "effective_max_degree_bound": int(pl.tabular_table.max_degree_bound),
                "cost_gof_fallback": cost_gof_fb,
                "trans_gof_fallback": trans_gof_fb,
                "gof_fallback_count": gof_fb_cnt,
                "invalid_support_detected": bool(pl.invalid_support_detected),
                "post_seal_witnesses": post_seal_structural_witnesses(env, pl) if m_name == TRACK_2B else None,
                "escape_bound_stats": _escape_bound_stats(pl.trans_cert) if m_name == TRACK_2B else None,
                "coarse_spql": {
                    "summary": c_sum,
                    "fallback_count": int(gof_fb_cnt + c_sum["task_fallback_count"]),
                    "tasks": coarse_recs,
                },
                "full_res": {
                    "summary": f_sum,
                    "fallback_count": int(gof_fb_cnt + f_sum["task_fallback_count"]),
                    "tasks": full_recs,
                },
            }

        w_ratio_coarse = exact_width_ratio(
            [r["W"] for r in methods_out[TRACK_2B]["coarse_spql"]["tasks"]],
            [r["W"] for r in methods_out[TABULAR_RADIUS]["coarse_spql"]["tasks"]],
        )
        w_ratio_full = exact_width_ratio(
            [r["W"] for r in methods_out[TRACK_2B]["full_res"]["tasks"]],
            [r["W"] for r in methods_out[TABULAR_RADIUS]["full_res"]["tasks"]],
        )

        radii_out[r_key] = {
            "r_max_mult": mult,
            "r_max": r_max,
            "h_grid": h_grid,
            "true_directed_edges": true_edges,
            "radius_candidate_edges": cand_edges,
            "true_edges_covered": covered_true,
            "missed_true_edges": missed_true_edges,
            "false_positive_edges": fp_edges,
            "false_positive_fraction": float(fp_edges / max(1, cand_edges)),
            "o1_prefix_directed_edges": int(o1_csr.nnz),
            "o1_false_positive_edges": o1_false_pos,
            "max_candidate_out_degree": int(np.max(np.diff(cand_csr.indptr))),
            "W_ratio_coarse_track2b_over_tabular_radius": w_ratio_coarse,
            "W_ratio_full_track2b_over_tabular_radius": w_ratio_full,
            "methods": methods_out,
        }

    return {
        "seed": seed,
        "n_states": int(env.n_states),
        "gn": gn,
        "steps": steps,
        "n_tasks": len(tasks),
        "prefix_steps": int(split_50.warmup_budget_steps),
        "suffix_steps": int(split_50.inference_budget_steps),
        "prefix_dataset_sha256": _dataset_sha256(split_50.warmup_dataset),
        "suffix_dataset_sha256": _dataset_sha256(split_50.inference_dataset),
        "full_dataset_sha256": _dataset_sha256(split_50.full_dataset),
        "median_prefix_visits": float(np.median(split_50.warmup_dataset.visit_counts)),
        "median_prefix_degree": float(np.median(row_deg_warm)),
        "suffix_escape_rate": float(suffix_escape_rate),
        "radii": radii_out,
        "wall_clock_s": float(time.perf_counter() - t_seed),
    }


def run_exp1_radius_false_positives(
    *,
    smoke: bool = False,
    max_workers: int = 4,
    output_dir: Optional[Path] = None,
    seeds: Optional[Sequence[int]] = None,
) -> Dict[str, Any]:
    """Execute Experiment 1 (50/50 split r_max in {1.05, 1.50}*h_grid stress test)."""
    t0 = time.perf_counter()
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
            "radius_mults": RADIUS_MULTS,
        }
        for sd in eff_seeds
    ]

    workers = max(1, min(int(max_workers), len(jobs)))
    if workers == 1:
        seed_results = [_evaluate_exp1_seed(j) for j in jobs]
    else:
        with ProcessPoolExecutor(max_workers=workers) as ex:
            seed_results = list(ex.map(_evaluate_exp1_seed, jobs))
    seed_results.sort(key=lambda d: d["seed"])

    pooled_by_radius: Dict[str, Any] = {}
    total_viols = 0
    total_undecided = 0
    total_passes = 0

    for mult in RADIUS_MULTS:
        r_key = f"r_{mult:.2f}h"
        r_slices = [sr["radii"][r_key] for sr in seed_results]
        methods_pooled: Dict[str, Any] = {}
        for m_name in (TABULAR_RADIUS, TRACK_2B):
            all_c = [t for rs in r_slices for t in rs["methods"][m_name]["coarse_spql"]["tasks"]]
            all_f = [t for rs in r_slices for t in rs["methods"][m_name]["full_res"]["tasks"]]
            cs = summarize_verified_task_records(all_c)
            fs = summarize_verified_task_records(all_f)
            total_viols += cs["zero_slack_violations"] + fs["zero_slack_violations"]
            total_undecided += cs["undecided_checks"] + fs["undecided_checks"]
            total_passes += cs["oracle_pass_count"] + fs["oracle_pass_count"]
            gof_cnt = sum(int(rs["methods"][m_name]["gof_fallback_count"]) for rs in r_slices)
            methods_pooled[m_name] = {
                "mean_offline_init_ms": float(np.mean([rs["methods"][m_name]["offline_init_ms"] for rs in r_slices])),
                "gof_fallback_count": gof_cnt,
                "coarse_spql": cs,
                "full_res": fs,
            }

        all_c_2b = [t["W"] for rs in r_slices for t in rs["methods"][TRACK_2B]["coarse_spql"]["tasks"]]
        all_c_tb = [t["W"] for rs in r_slices for t in rs["methods"][TABULAR_RADIUS]["coarse_spql"]["tasks"]]
        all_f_2b = [t["W"] for rs in r_slices for t in rs["methods"][TRACK_2B]["full_res"]["tasks"]]
        all_f_tb = [t["W"] for rs in r_slices for t in rs["methods"][TABULAR_RADIUS]["full_res"]["tasks"]]
        map_ratios_c = [rs["W_ratio_coarse_track2b_over_tabular_radius"] for rs in r_slices]
        map_ratios_f = [rs["W_ratio_full_track2b_over_tabular_radius"] for rs in r_slices]

        pooled_by_radius[r_key] = {
            "r_max_mult": mult,
            "mean_true_directed_edges": float(np.mean([rs["true_directed_edges"] for rs in r_slices])),
            "mean_radius_candidate_edges": float(np.mean([rs["radius_candidate_edges"] for rs in r_slices])),
            "mean_false_positive_edges": float(np.mean([rs["false_positive_edges"] for rs in r_slices])),
            "mean_false_positive_fraction": float(np.mean([rs["false_positive_fraction"] for rs in r_slices])),
            "total_missed_true_edges": int(sum(rs["missed_true_edges"] for rs in r_slices)),
            "total_o1_false_positive_edges": int(sum(rs["o1_false_positive_edges"] for rs in r_slices)),
            "pooled_W_ratio_coarse": exact_width_ratio(all_c_2b, all_c_tb),
            "pooled_W_ratio_full": exact_width_ratio(all_f_2b, all_f_tb),
            "mean_map_W_ratio_coarse": float(np.mean(map_ratios_c)) if None not in map_ratios_c else None,
            "mean_map_W_ratio_full": float(np.mean(map_ratios_f)) if None not in map_ratios_f else None,
            "methods": methods_pooled,
        }

    post_manifest = verify_frozen_packages_untouched()
    if pre_manifest["option_b_source_sha256"] != post_manifest["option_b_source_sha256"]:
        raise RuntimeError("Frozen Option B source digests changed during Experiment 1!")

    summary = sanitize_for_json({
        "experiment": "exp1_radius_false_positives",
        "smoke": bool(smoke),
        "seeds": list(eff_seeds),
        "gn": gn,
        "steps_per_map": steps,
        "prefix_split": "50/50",
        "track_2b_escape_protocol": TRACK_2B_ESCAPE_PROTOCOL,
        "tasks_per_map": n_tasks,
        "total_tasks": len(eff_seeds) * n_tasks,
        "oracle_pass_count": total_passes,
        "zero_slack_violations": total_viols,
        "undecided_checks": total_undecided,
        "pooled_by_radius": pooled_by_radius,
        "per_map": seed_results,
        "frozen_immutability_check": post_manifest,
        "wall_clock_s": float(time.perf_counter() - t0),
    })

    if output_dir is not None:
        output_dir = Path(output_dir)
        write_strict_json(output_dir / "exp1_radius_false_positives.json", summary)
        write_text_atomic(output_dir / "exp1_radius_false_positives.md", format_exp1_markdown(summary))
    return summary


def format_exp1_markdown(summary: Dict[str, Any]) -> str:
    lines = [
        "# Experiment 1 — 50/50 Split Radius False-Positive Stress Test (`1.05 h_grid` vs `1.50 h_grid`)",
        "",
        f"- **Mode**: `{'smoke' if summary['smoke'] else 'full'}` | **Maps**: `{summary['seeds']}` | **Tasks**: `{summary['total_tasks']}`",
        f"- **Zero-Slack Oracle**: **`{summary['zero_slack_violations']}`** violations, **`{summary['undecided_checks']}`** undecided (`{summary['oracle_pass_count']}` checks passed)",
        "",
        "| Radius | Mean True Edges | Mean Candidate Edges | False-Positive Edges (%) | Method | Mode | Mean `L` | Mean `J` (`Regret`) | Mean `U` | Mean `W` | `W_ratio` (2B / Tab) | GoF FB | Viols |",
        "| :--- | ---: | ---: | ---: | :--- | :---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |",
    ]
    for r_key, rp in summary["pooled_by_radius"].items():
        fp_str = (
            f"{_fmt(rp['mean_false_positive_edges'], 0, grouping=True)} "
            f"({_fmt(rp['mean_false_positive_fraction'], 1, scale=100, suffix='%')})"
        )
        for m_name in (TABULAR_RADIUS, TRACK_2B):
            mp = rp["methods"][m_name]
            for mode_lbl, mk, wr_key in (
                ("Coarse-SPQL", "coarse_spql", "pooled_W_ratio_coarse"),
                ("Full-Res", "full_res", "pooled_W_ratio_full"),
            ):
                ms = mp[mk]
                wr_str = _fmt(rp[wr_key]) if m_name == TRACK_2B else "1.0000"
                lines.append(
                    f"| `{r_key}` | {_fmt(rp['mean_true_directed_edges'], 0, grouping=True)} | "
                    f"{_fmt(rp['mean_radius_candidate_edges'], 0, grouping=True)} | "
                    f"{fp_str} | `{m_name}` | {mode_lbl} | {_fmt(ms['mean_L'], 3)} | "
                    f"{_fmt(ms['mean_J'], 3)} ({_fmt(ms['mean_regret'], 3)}) | {_fmt(ms['mean_U'], 3)} | "
                    f"{_fmt(ms['mean_W'], 3)} | **{wr_str}** | {mp['gof_fallback_count']} | {ms['zero_slack_violations']} |"
                )
    lines.append("")
    return "\n".join(lines)
