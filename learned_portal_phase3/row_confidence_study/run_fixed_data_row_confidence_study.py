"""Fixed-Data, Fixed-Policy Row-Wise Confidence Set Study (`learned_portal_phase3.row_confidence_study.run_fixed_data_row_confidence_study`).

Executes GPT 6.2 Astra's recommended SPQL confidence-model experiment:
  "在相同数据、相同策略上比较不同置信集能把上界降多少，以及计算它要花多少时间。"

Strict Non-Destructive Guarantees:
  - Leaves `green_response/*.py` (`271ac8df...`), `quotient_phase2/*.py` (`e6ea565b...`),
    top-level `learned_portal_phase3/*.py` (`ea0a3010...`), all 47 frozen JSON/source files (`388f57c5...`),
    and `retained_evidence/green_r7a_20261128/r7a_reproduction.json` (`e83bba45...`) 100% byte-identical.
  - Evaluates fixed datasets & fixed policies across:
      1. `E1_240k_Passive` (`8` rotated 9-room 2D maps `4000..4007` x `16` tasks = `128` tasks; `PlugIn_CE`, `Full_PAC`, `Coarse_SPQL`)
      2. `E1_240k_Active`  (`8` rotated 9-room 2D maps `4000..4007` x `16` tasks = `128` tasks; `SPQL_Active`)
      3. `E2_460k_3DCave`  (`8` curved 3D cave maps `5000..5007` x `24` tasks = `192` tasks; `PlugIn_CE`, `Full_PAC`, `Coarse_SPQL`)
  - Compares 9 upper-bound evaluators at identical total failure budget `delta = 0.05`,
    recording both certificate upper-bound tightening and wall-clock offline/per-query evaluation time (ms).
"""
from __future__ import annotations

import os
for _k in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "VECLIB_MAXIMUM_THREADS", "NUMEXPR_NUM_THREADS"):
    os.environ[_k] = "1"

import argparse
import hashlib
import json
import math
from pathlib import Path
import sys
import tempfile
import time
from typing import Optional, Tuple

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

from green_response import collect_runtime_metadata, enforce_single_thread_env
from quotient_phase2.m232_final_closure import _sanitize_for_strict_json
from quotient_phase2.verify_m232_release import _strict_json_loads

from learned_portal_phase3 import (
    compute_phase3_manifest,
    verify_phase1_and_phase2_untouched,
    verify_phase3_v1_archive_untouched,
    verify_phase3_v2_archive_untouched,
    verify_phase3_v3_archive_untouched,
    verify_phase3_v4_archive_untouched,
)
from learned_portal_phase3.baselines_and_contracts import (
    PlugInCEFullGraphPlanner,
    UncompressedSpectralSchurPACPlanner,
    evaluate_posterior_pac_policy_upper_bound,
    evaluate_row_stochastic_simplex_posterior_diagnostic,
)
from learned_portal_phase3.run_phase3_r675_targeted_audit import _goal_sha1
from learned_portal_phase3.run_phase3_r7a_sidecar_audit import _verify_frozen_roster
from learned_portal_phase3.spql_core import (
    SPQLPlanner,
    build_curved_3d_cave_env,
    build_rotated_multiroom_2d_env,
    collect_exploration_trajectories,
    collect_portal_directed_active_trajectories,
    sample_unseen_goal_tasks,
)
from learned_portal_phase3.row_confidence_study.row_kl_certificates import (
    RowKLConfidenceTable,
    build_row_kl_confidence_table,
    evaluate_row_kl_policy_upper_bound,
)


EXPECTED_P3_TOPLEVEL_SHA256 = "ea0a30102cec70ee198581aed882cad634b73a12579de5a64ef73c6c03a5ec04"
EXPECTED_R7A_REPRO_SHA256 = "e83bba45fd4a86521235aaf9a33ca3f46e3f7393cce00671159ae9fd692f5bf8"

MODEL_KEYS = (
    "coord_cp_surrogate",
    "coord_cp_obs_simplex_diag",
    "row_kl_kt_dmaxN",
    "row_kl_laplace_dmax8",
    "row_kl_kt_dmax8",
    "row_kl_kt_dmax8_higham_cert",
    "row_kl_cap_cp_dmax8_higham_cert",
    "row_kl_cap_cp_dmax8_cont_kt_cost",
    "row_kl_cap_cp_dmax8_true_cost_diag",
)

ROW_UPPER_TABLES = {
    "row_kl_kt_dmax8_higham_cert": "kt8",
    "row_kl_cap_cp_dmax8_higham_cert": "hyb8",
    "row_kl_cap_cp_dmax8_cont_kt_cost": "hyb8_ck",
}


def same_event_value_lower_bound(
    table: RowKLConfidenceTable, goal_mask, s0: int, lam: float, phi_goal: float = 0.0,
) -> float:
    """Lower-bound the optimal cost using the same cost/transition event as the policy upper.

    For costs above the terminal charge, V(j) >= q_lo(j) on non-goals.
    Gibbs' variational formula and -log(1-x) >= x give the additional lower
    bound sum_j p_lo(i,j) * lam * (1-exp(-q_lo(j)/lam)). Replace each term
    by lam*q_lo(j)/(lam+q_lo(j)), using exp(x) >= 1+x. The pure row model
    only uses the immediate cost. All arithmetic following the supplied
    endpoints rounds toward a lower bound.
    """
    gm = np.asarray(goal_mask, dtype=bool)
    if gm.shape != (table.n_states,) or not 0 <= s0 < table.n_states:
        raise ValueError("Invalid goal mask shape or start state")
    if not math.isfinite(lam) or lam <= 0 or not math.isfinite(phi_goal):
        raise ValueError("Expected a positive finite lambda and finite terminal cost")
    if gm[s0]:
        return float(phi_goal)
    q_lo = table.q_lo
    if not np.all(np.isfinite(q_lo)) or np.any(q_lo < 0):
        raise ValueError("The same-event lower bound requires nonnegative finite lower costs")
    cost = float(q_lo[s0])
    floor = table.P_lo_csr
    if floor is not None:
        start, end = floor.indptr[s0:s0 + 2]
        for state, probability in zip(floor.indices[start:end], floor.data[start:end]):
            if gm[state] or probability == 0.0 or q_lo[state] == 0.0:
                continue
            q = float(q_lo[state])
            denom = math.nextafter(lam + q, math.inf)
            ratio = max(0.0, math.nextafter(q / denom, -math.inf))
            step = max(0.0, math.nextafter(lam * ratio, -math.inf))
            term = max(0.0, math.nextafter(float(probability) * step, -math.inf))
            cost = max(cost, math.nextafter(cost + term, -math.inf))
    return math.nextafter(phi_goal + cost, -math.inf)


def study_source_manifest() -> dict:
    """Bind the exact local study code even before it has a Git object ID."""
    package = Path(__file__).resolve().parent
    return {
        str(path.relative_to(ROOT)): hashlib.sha256(path.read_bytes()).hexdigest()
        for path in (package / "__init__.py", package / "row_kl_certificates.py", Path(__file__).resolve())
    }


def _study_output_directory(output_dir: Optional[Path]) -> Path:
    if output_dir is None:
        parent = ROOT / ".tmp" / "row_confidence_study"
        parent.mkdir(parents=True, exist_ok=True)
        return Path(tempfile.mkdtemp(prefix="replay_", dir=parent))
    out = output_dir.resolve()
    if out.is_relative_to(ROOT / "learned_portal_phase3") or out.is_relative_to(
        ROOT / "retained_evidence" / "green_row_confidence_20261128"
    ):
        raise ValueError("Choose a new run directory outside the source tree and retained snapshot")
    out.mkdir(parents=True, exist_ok=False)
    return out


def validate_frozen_policy(reference: dict, s0: int, goal_sha1: str, policy, deployed_cost: float) -> str:
    """Check task, deployed cost and any archived policy digest; record a fresh digest for CE."""
    key = (reference["seed"], reference["task_index"], reference["method_id"])
    if (s0, goal_sha1) != (reference["start_state"], reference["goal_sha1"]):
        raise RuntimeError(f"Frozen task mismatch at {key}")
    if not np.isclose(deployed_cost, reference["deployed_policy_J"], rtol=1e-10, atol=1e-9):
        raise RuntimeError(f"Frozen deployed cost mismatch at {key}")
    canonical = policy.tocsr(copy=True)
    canonical.sort_indices()
    digest = hashlib.sha256()
    for array, dtype in ((canonical.indptr, "<i8"), (canonical.indices, "<i8"), (canonical.data, "<f8")):
        digest.update(np.ascontiguousarray(array, dtype=dtype).tobytes())
    actual = digest.hexdigest()
    archived = reference["policy_sha256"]
    if archived != actual and (archived or not reference["method_id"].startswith("PlugIn_CE")):
        raise RuntimeError(f"Frozen policy SHA-256 mismatch at {key}")
    return actual


def _frozen_e1_active_data(env, entry_states, map_seed: int):
    seed = map_seed + 240000 + 17
    data = collect_portal_directed_active_trajectories(
        env, total_steps=240000, episode_len=110, seed=seed,
        entry_states=entry_states, ambient_reset_prob=0.10, warmup_frac=0.34,
    )
    return data, seed


def verify_all_baselines_untouched() -> dict:
    p12 = verify_phase1_and_phase2_untouched()
    m3 = compute_phase3_manifest()
    if m3["phase3_package_py_sha256"] != EXPECTED_P3_TOPLEVEL_SHA256:
        raise RuntimeError(f"Top-level Phase-III source hash changed: {m3['phase3_package_py_sha256']}")
    roster47 = _verify_frozen_roster(ROOT)
    r7a_fp = ROOT / "retained_evidence" / "green_r7a_20261128" / "r7a_reproduction.json"
    r7a_sha = hashlib.sha256(r7a_fp.read_bytes()).hexdigest()
    if r7a_sha != EXPECTED_R7A_REPRO_SHA256:
        raise RuntimeError(f"Astra r7a_reproduction.json hash changed: {r7a_sha}")
    return {
        **p12,
        "phase3_package_py_sha256": m3["phase3_package_py_sha256"],
        "frozen_47_roster_sha256": roster47["sha256"],
        "r7a_reproduction_sha256": r7a_sha,
        "p3_v1": verify_phase3_v1_archive_untouched()["sha256"],
        "p3_v2": verify_phase3_v2_archive_untouched()["sha256"],
        "p3_v3": verify_phase3_v3_archive_untouched()["sha256"],
        "p3_v4": verify_phase3_v4_archive_untouched()["sha256"],
    }


def _build_map_tables(ds, env, delta: float = 0.05) -> Tuple[dict, dict]:
    tbl_lap8 = build_row_kl_confidence_table(ds, delta=delta, alpha0=1.0, max_degree_bound=8, intersect_clopper_pearson=False, cost_bound_mode="peeled_hoeffding")
    tbl_kt8 = build_row_kl_confidence_table(ds, delta=delta, alpha0=0.5, max_degree_bound=8, intersect_clopper_pearson=False, cost_bound_mode="peeled_hoeffding")
    tbl_ktN = build_row_kl_confidence_table(ds, delta=delta, alpha0=0.5, max_degree_bound=None, intersect_clopper_pearson=False, cost_bound_mode="peeled_hoeffding")
    tbl_hyb8 = build_row_kl_confidence_table(ds, delta=delta, alpha0=0.5, max_degree_bound=8, intersect_clopper_pearson=True, cost_bound_mode="peeled_hoeffding")
    tbl_hyb8_ck = build_row_kl_confidence_table(ds, delta=delta, alpha0=0.5, max_degree_bound=8, intersect_clopper_pearson=True, cost_bound_mode="continuous_kt")
    tbl_hyb8_tc = build_row_kl_confidence_table(
        ds, delta=delta, alpha0=0.5, max_degree_bound=8, intersect_clopper_pearson=True, cost_bound_mode="peeled_hoeffding", q_hi_override=env.q_true
    )
    tables = {
        "lap8": tbl_lap8,
        "kt8": tbl_kt8,
        "ktN": tbl_ktN,
        "hyb8": tbl_hyb8,
        "hyb8_ck": tbl_hyb8_ck,
        "hyb8_tc": tbl_hyb8_tc,
    }
    vis = ds.visit_counts > 0
    T_csr = ds.trans_counts.tocsr()
    T_csr.sum_duplicates()
    T_csr.eliminate_zeros()
    single_visit_edge_frac = float(np.mean(T_csr.data == 1.0)) if len(T_csr.data) > 0 else 0.0
    offline_ms = {
        "row_kl_laplace_dmax8_build_ms": tbl_lap8.offline_build_ms,
        "row_kl_kt_dmax8_build_ms": tbl_kt8.offline_build_ms,
        "row_kl_kt_dmaxN_build_ms": tbl_ktN.offline_build_ms,
        "row_kl_cap_cp_dmax8_build_ms": tbl_hyb8.offline_build_ms,
        "row_kl_cap_cp_dmax8_cont_kt_cost_build_ms": tbl_hyb8_ck.offline_build_ms,
        "visited_state_fraction": float(np.mean(vis)),
        "single_visit_observed_edge_fraction": single_visit_edge_frac,
        "median_visit_count_visited": float(np.median(ds.visit_counts[vis])) if np.any(vis) else 0.0,
        "p10_visit_count_visited": float(np.percentile(ds.visit_counts[vis], 10)) if np.any(vis) else 0.0,
        "median_kl_radius_kt_dmax8": float(np.median(tbl_kt8.kl_radii[vis])) if np.any(vis) else float("inf"),
        "median_kl_radius_kt_dmaxN": float(np.median(tbl_ktN.kl_radii[vis])) if np.any(vis) else float("inf"),
        "mean_q_hi_minus_q_true_hoeffding": float(np.mean(tbl_kt8.q_hi[vis] - env.q_true[vis])) if np.any(vis) else 0.0,
        "mean_q_hi_minus_q_true_cont_kt": float(np.mean(tbl_hyb8_ck.q_hi[vis] - env.q_true[vis])) if np.any(vis) else 0.0,
    }
    return tables, offline_ms


def _eval_all_models_on_policy(
    pac_pair, tables: dict, pi_csr, gm, s0: int, lam: float, v_opt: float, j_true: float, lo_cp: Optional[float], eps_req: float
) -> dict:
    t0 = time.perf_counter()
    u_coord = evaluate_posterior_pac_policy_upper_bound(pac_pair, pi_csr, gm, 0.0, s0, lam)
    ms_coord = 1000.0 * (time.perf_counter() - t0)

    t0 = time.perf_counter()
    u_simp = evaluate_row_stochastic_simplex_posterior_diagnostic(
        pac_pair, pi_csr, gm, 0.0, s0, lam, known_observed_support=True, max_degree_bound=8
    )
    ms_simp = 1000.0 * (time.perf_counter() - t0)

    u_ktN, ms_ktN = evaluate_row_kl_policy_upper_bound(tables["ktN"], pi_csr, gm, 0.0, s0, lam, outward_higham_certify=False)
    u_lap8, ms_lap8 = evaluate_row_kl_policy_upper_bound(tables["lap8"], pi_csr, gm, 0.0, s0, lam, outward_higham_certify=False)
    u_kt8, ms_kt8 = evaluate_row_kl_policy_upper_bound(tables["kt8"], pi_csr, gm, 0.0, s0, lam, outward_higham_certify=False)
    u_kt8_hi, ms_kt8_hi = evaluate_row_kl_policy_upper_bound(tables["kt8"], pi_csr, gm, 0.0, s0, lam, outward_higham_certify=True)
    u_hyb8_hi, ms_hyb8_hi = evaluate_row_kl_policy_upper_bound(tables["hyb8"], pi_csr, gm, 0.0, s0, lam, outward_higham_certify=True)
    u_hyb8_ck_hi, ms_hyb8_ck_hi = evaluate_row_kl_policy_upper_bound(tables["hyb8_ck"], pi_csr, gm, 0.0, s0, lam, outward_higham_certify=True)
    u_hyb8_tc, ms_hyb8_tc = evaluate_row_kl_policy_upper_bound(tables["hyb8_tc"], pi_csr, gm, 0.0, s0, lam, outward_higham_certify=False)

    vals = {
        "coord_cp_surrogate": u_coord,
        "coord_cp_obs_simplex_diag": u_simp,
        "row_kl_kt_dmaxN": u_ktN,
        "row_kl_laplace_dmax8": u_lap8,
        "row_kl_kt_dmax8": u_kt8,
        "row_kl_kt_dmax8_higham_cert": u_kt8_hi,
        "row_kl_cap_cp_dmax8_higham_cert": u_hyb8_hi,
        "row_kl_cap_cp_dmax8_cont_kt_cost": u_hyb8_ck_hi,
        "row_kl_cap_cp_dmax8_true_cost_diag": u_hyb8_tc,
    }
    times_ms = {
        "coord_cp_surrogate": ms_coord,
        "coord_cp_obs_simplex_diag": ms_simp,
        "row_kl_kt_dmaxN": ms_ktN,
        "row_kl_laplace_dmax8": ms_lap8,
        "row_kl_kt_dmax8": ms_kt8,
        "row_kl_kt_dmax8_higham_cert": ms_kt8_hi,
        "row_kl_cap_cp_dmax8_higham_cert": ms_hyb8_hi,
        "row_kl_cap_cp_dmax8_cont_kt_cost": ms_hyb8_ck_hi,
        "row_kl_cap_cp_dmax8_true_cost_diag": ms_hyb8_tc,
    }

    if not (v_opt <= j_true + 1e-11):
        raise RuntimeError(f"True policy cost below optimal value: {j_true} < {v_opt}")
    for k_cert in ("row_kl_kt_dmax8_higham_cert", "row_kl_cap_cp_dmax8_higham_cert", "row_kl_cap_cp_dmax8_cont_kt_cost"):
        if vals[k_cert] < j_true:
            raise RuntimeError(f"Zero-slack upper-bound violation on {k_cert}: {vals[k_cert]} < {j_true}")
    if u_kt8_hi < u_kt8 - 1e-12:
        raise RuntimeError(f"Higham outward bound below float64 bound: {u_kt8_hi} < {u_kt8}")

    same_event = {}
    for model, table_key in ROW_UPPER_TABLES.items():
        lo = same_event_value_lower_bound(tables[table_key], gm, s0, lam)
        if lo > v_opt:
            raise RuntimeError(f"Same-event lower bound exceeds V* on {model}: {lo} > {v_opt}")
        # For a finite interval, round the reported width outward before testing epsilon.
        width = 0.0 if vals[model] == lo else math.nextafter(vals[model] - lo, math.inf)
        same_event[model] = {"lower": lo, "width": width, "within_eps": width <= eps_req}
    return {
        "true_optimal_V": v_opt,
        "deployed_policy_J": j_true,
        "true_regret": j_true - v_opt,
        "lo_cp": lo_cp,
        "same_event_intervals": same_event,
        "upper_bounds": vals,
        "eval_ms": times_ms,
        "within_eps_vs_lo_cp": {
            k: bool(lo_cp is not None and np.isfinite(lo_cp) and (vals[k] - lo_cp <= eps_req))
            for k in MODEL_KEYS
        },
        "within_eps_upper_excess_J": {
            k: bool((vals[k] - j_true) <= eps_req) for k in MODEL_KEYS
        },
    }


def _summarize_policy_group(events: list[dict], policy_key: str, eps_req: float) -> dict:
    n = len(events)
    j_arr = np.array([e[policy_key]["deployed_policy_J"] for e in events], dtype=float)
    v_arr = np.array([e[policy_key]["true_optimal_V"] for e in events], dtype=float)
    lo_arr = np.array([float(e[policy_key]["lo_cp"]) for e in events], dtype=float)
    base_u = np.array([e[policy_key]["upper_bounds"]["coord_cp_surrogate"] for e in events], dtype=float)
    base_excess = base_u - j_arr

    models_out = {}
    for mk in MODEL_KEYS:
        u_arr = np.array([e[policy_key]["upper_bounds"][mk] for e in events], dtype=float)
        ms_arr = np.array([e[policy_key]["eval_ms"][mk] for e in events], dtype=float)
        excess = u_arr - j_arr
        drop_u = base_u - u_arr
        models_out[mk] = {
            "mean_U": float(np.mean(u_arr)),
            "median_U": float(np.median(u_arr)),
            "mean_excess_U_minus_J": float(np.mean(excess)),
            "median_excess_U_minus_J": float(np.median(excess)),
            "mean_drop_vs_coord_cp": float(np.mean(drop_u)),
            "pct_drop_in_U_vs_coord_cp": float(100.0 * (1.0 - np.mean(u_arr) / np.mean(base_u))),
            "pct_drop_in_excess_U_minus_J_vs_coord_cp": float(100.0 * (1.0 - np.mean(excess) / np.mean(base_excess))),
            "tasks_tighter_than_coord_cp": int(np.sum(u_arr < base_u - 1e-9)),
            "zero_slack_violations_U_lt_J": int(np.sum(u_arr < j_arr)),
            "count_excess_U_minus_J_le_eps": int(np.sum(excess <= eps_req)),
            "count_total_width_vs_lo_cp_le_eps": int(
                sum(1 for e in events if e[policy_key]["within_eps_vs_lo_cp"][mk])
            ),
            "mean_eval_ms_per_query": float(np.mean(ms_arr)),
            "median_eval_ms_per_query": float(np.median(ms_arr)),
        }
        if mk in ROW_UPPER_TABLES:
            intervals = [e[policy_key]["same_event_intervals"][mk] for e in events]
            models_out[mk]["mean_same_event_lower"] = float(np.mean([x["lower"] for x in intervals]))
            models_out[mk]["mean_same_event_width"] = float(np.mean([x["width"] for x in intervals]))
            models_out[mk]["count_same_event_width_le_eps"] = sum(x["within_eps"] for x in intervals)

    seeds = sorted({int(e["seed"]) for e in events})
    per_map_kt8_pct_u_drop = []
    per_map_hyb8_pct_u_drop = []
    per_map_hyb8_ck_pct_u_drop = []
    for sd in seeds:
        sub = [e[policy_key] for e in events if int(e["seed"]) == sd]
        bu_m = float(np.mean([x["upper_bounds"]["coord_cp_surrogate"] for x in sub]))
        kt8_m = float(np.mean([x["upper_bounds"]["row_kl_kt_dmax8_higham_cert"] for x in sub]))
        hyb8_m = float(np.mean([x["upper_bounds"]["row_kl_cap_cp_dmax8_higham_cert"] for x in sub]))
        hyb8_ck_m = float(np.mean([x["upper_bounds"]["row_kl_cap_cp_dmax8_cont_kt_cost"] for x in sub]))
        per_map_kt8_pct_u_drop.append(100.0 * (1.0 - kt8_m / bu_m))
        per_map_hyb8_pct_u_drop.append(100.0 * (1.0 - hyb8_m / bu_m))
        per_map_hyb8_ck_pct_u_drop.append(100.0 * (1.0 - hyb8_ck_m / bu_m))

    return {
        "n_tasks": n,
        "requested_eps_tol": eps_req,
        "mean_lo_cp": float(np.mean(lo_arr)),
        "mean_true_optimal_V": float(np.mean(v_arr)),
        "mean_lower_gap_V_minus_lo_cp": float(np.mean(v_arr - lo_arr)),
        "mean_deployed_policy_J": float(np.mean(j_arr)),
        "mean_true_regret_J_minus_V": float(np.mean(j_arr - v_arr)),
        "per_map_pct_U_drop_kt8_higham": per_map_kt8_pct_u_drop,
        "per_map_pct_U_drop_hyb8_higham": per_map_hyb8_pct_u_drop,
        "per_map_pct_U_drop_hyb8_cont_kt_cost": per_map_hyb8_ck_pct_u_drop,
        "models": models_out,
    }


def _render_study_figure(summary: dict, out_dir: Path) -> Path:
    fig, axes = plt.subplots(1, 3, figsize=(16.5, 4.9), dpi=180)

    model_order = [
        ("coord_cp_surrogate", "Coord CP\n(Baseline)", "#7f8c8d"),
        ("coord_cp_obs_simplex_diag", "CP + Obs\nSimplex", "#95a5a6"),
        ("row_kl_kt_dmax8_higham_cert", "Row-KL KT\n(dmax=8)", "#2980b9"),
        ("row_kl_cap_cp_dmax8_higham_cert", "Row-KL ∩ CP\n(dmax=8)", "#16a085"),
        ("row_kl_cap_cp_dmax8_cont_kt_cost", "Row-KL ∩ CP\n+ KT-Cost", "#27ae60"),
        ("row_kl_cap_cp_dmax8_true_cost_diag", "Row-KL ∩ CP\n(True q Diag)", "#f39c12"),
    ]

    ax = axes[0]
    e1_sp = summary["e1_240k_passive"]["policies"]["Coarse_SPQL"]
    ys_e1 = [e1_sp["models"][k]["mean_U"] for k, _, _ in model_order]
    cols = [c for _, _, c in model_order]
    lbls = [l for _, l, _ in model_order]
    bars = ax.bar(range(len(model_order)), ys_e1, color=cols, width=0.58)
    j_e1 = e1_sp["mean_deployed_policy_J"]
    ax.axhline(j_e1, color="#c0392b", linestyle="--", linewidth=1.8, label=f"True $J(\\hat{{\\pi}}_{{SPQL}}) = {j_e1:.2f}$")
    for b, y in zip(bars, ys_e1):
        ax.text(b.get_x() + b.get_width() / 2, y + 0.6, f"{y:.2f}", ha="center", va="bottom", fontsize=7.0, fontweight="bold")
    ax.set_xticks(range(len(model_order)))
    ax.set_xticklabels(lbls, fontsize=6.9)
    ax.set_ylabel("Mean Upper Bound $U(\\hat{\\pi})$ (128 Tasks)")
    ax.set_ylim(0, max(ys_e1) * 1.18)
    ax.set_title("A. E1 2D (240k Passive): Fixed SPQL Policy $U$", fontsize=9.1, fontweight="bold")
    ax.grid(True, axis="y", alpha=0.3)
    ax.legend(fontsize=7.5, loc="upper right")

    ax = axes[1]
    e2_sp = summary["e2_460k_3d_cave"]["policies"]["Coarse_SPQL"]
    ys_e2 = [e2_sp["models"][k]["mean_U"] for k, _, _ in model_order]
    bars2 = ax.bar(range(len(model_order)), ys_e2, color=cols, width=0.58)
    j_e2 = e2_sp["mean_deployed_policy_J"]
    ax.axhline(j_e2, color="#c0392b", linestyle="--", linewidth=1.8, label=f"True $J(\\hat{{\\pi}}_{{SPQL}}) = {j_e2:.2f}$")
    for b, y in zip(bars2, ys_e2):
        ax.text(b.get_x() + b.get_width() / 2, y + 2.0, f"{y:.1f}", ha="center", va="bottom", fontsize=7.0, fontweight="bold")
    ax.set_xticks(range(len(model_order)))
    ax.set_xticklabels(lbls, fontsize=6.9)
    ax.set_ylabel("Mean Upper Bound $U(\\hat{\\pi})$ (192 Tasks)")
    ax.set_ylim(0, max(ys_e2) * 1.18)
    ax.set_title("B. E2 3D Cave (460k): Fixed SPQL Policy $U$", fontsize=9.1, fontweight="bold")
    ax.grid(True, axis="y", alpha=0.3)
    ax.legend(fontsize=7.5, loc="upper right")

    ax = axes[2]
    x = np.arange(len(model_order))
    ms_e1 = [e1_sp["models"][k]["mean_eval_ms_per_query"] for k, _, _ in model_order]
    ms_e2 = [e2_sp["models"][k]["mean_eval_ms_per_query"] for k, _, _ in model_order]
    for xpos, timing, key, name, color in (
        (x - 0.17, ms_e1, "e1_240k_passive", "E1 2D", "#2980b9"),
        (x + 0.17, ms_e2, "e2_460k_3d_cave", "E2 3D", "#16a085"),
    ):
        sizes = [m["n_states"] for m in summary[key]["map_diagnostics"]]
        ax.bar(xpos, timing, width=0.33, color=color, label=f"{name} (N={min(sizes):,}–{max(sizes):,})")
    for xi, m2 in enumerate(ms_e2):
        ax.text(xi + 0.17, m2 + 0.18, f"{m2:.1f}", ha="center", va="bottom", fontsize=6.8, fontweight="bold")
    ax.set_xticks(x)
    ax.set_xticklabels(lbls, fontsize=6.9)
    ax.set_ylabel("Mean Post-Policy Cert. Time (ms / query)")
    ax.set_ylim(0, max(ms_e2) * 1.25)
    ax.set_title("C. Certificate Evaluation Wall-Clock Cost", fontsize=9.1, fontweight="bold")
    ax.grid(True, axis="y", alpha=0.3)
    ax.legend(fontsize=7.5, loc="upper left")

    plt.tight_layout()
    fig_path = out_dir / "row_confidence_fixed_data_summary.png"
    fig.savefig(fig_path, bbox_inches="tight")
    plt.close(fig)
    return fig_path


def run_study(output_dir: Optional[Path] = None) -> dict:
    t_start = time.perf_counter()
    enforce_single_thread_env()
    out_dir = _study_output_directory(output_dir)

    pre_hashes = verify_all_baselines_untouched()
    source_before = study_source_manifest()
    v4_data = json.loads((ROOT / "learned_portal_phase3" / "p3_v4_r675_verified_results.json").read_text(encoding="utf-8"))
    v4_e1 = v4_data["block_e1_240k_full_ledger_and_v2_reanalysis"]["v4_240k_full_repair_ledger"]["task_events"]
    v4_e2 = v4_data["block_e2_curved_3d_linear_mf_and_4level"]["task_events"]

    e1_ref = {(int(r["seed"]), int(r["task_index"]), r["method_id"]): r for r in v4_e1}
    e2_ref = {(int(r["seed"]), int(r["task_index"]), r["method_id"]): r for r in v4_e2}

    e1_pas_events: list[dict] = []
    e1_act_events: list[dict] = []
    e1_map_meta: list[dict] = []

    print("[RowConfidenceStudy] Running E1 240k Passive + Active (8 maps x 16 tasks)...", flush=True)
    for sd in range(4000, 4008):
        env = build_rotated_multiroom_2d_env(seed=sd, grid_n=40, angle_deg=37.0, door_half_width=0.10, add_baffles=True)
        entry_room = int(np.bincount(env.true_room_hint_for_eval).argmax())
        entry_states = np.flatnonzero(env.true_room_hint_for_eval == entry_room)
        tasks = sample_unseen_goal_tasks(env, n_tasks=16, seed=sd + 1000, goal_radius_nodes=6, avoid_states=None)

        ds_pas = collect_exploration_trajectories(
            env, total_steps=240000, episode_len=110, seed=sd + 240000, entry_states=entry_states, ambient_reset_prob=0.10
        )
        ds_act, active_seed = _frozen_e1_active_data(env, entry_states, sd)

        pl_ce = PlugInCEFullGraphPlanner(ds_pas)
        pl_uc = UncompressedSpectralSchurPACPlanner(ds_pas, delta=0.05, max_rooms=10, max_degree_bound=8)
        pl_sp_pas = SPQLPlanner(ds_pas, delta=0.05, eps_tol=0.18, max_rooms=10, max_degree_bound=8)
        pl_sp_act = SPQLPlanner(ds_act, delta=0.05, eps_tol=0.18, max_rooms=10, max_degree_bound=8)

        tbls_pas, meta_pas = _build_map_tables(ds_pas, env, delta=0.05)
        tbls_act, meta_act = _build_map_tables(ds_act, env, delta=0.05)
        e1_map_meta.append({"seed": sd, "n_states": env.n_states, "passive": meta_pas, "active": meta_act,
                            "passive_trajectory_seed": sd + 240000, "active_trajectory_seed": active_seed})

        for t_i, (s0, gm) in enumerate(tasks):
            g_sha = _goal_sha1(gm)
            ref_sp = e1_ref[(sd, t_i, "SPQL_Passive")]
            if (s0, g_sha) != (int(ref_sp["start_state"]), ref_sp["goal_sha1"]):
                raise RuntimeError(f"E1 task mismatch at {(sd, t_i)}")
            v_opt = float(ref_sp["true_optimal_V"])

            rc = pl_ce.solve_unseen_goal(s0, gm)
            ru = pl_uc.solve_unseen_goal(s0, gm, materialize_policy=True)
            rs_p = pl_sp_pas.solve_unseen_goal(s0, gm, materialize_policy=True)
            rs_a = pl_sp_act.solve_unseen_goal(s0, gm, materialize_policy=True)

            j_ce = float(env.evaluate_deployed_policy_true_cost(rc["Pi_ext_csr"], gm, 0.0, s0))
            j_uc = float(env.evaluate_deployed_policy_true_cost(ru["Pi_ext_csr"], gm, 0.0, s0))
            j_sp_p = float(env.evaluate_deployed_policy_true_cost(rs_p["Pi_ext_csr"], gm, 0.0, s0))
            j_sp_a = float(env.evaluate_deployed_policy_true_cost(rs_a["Pi_ext_csr"], gm, 0.0, s0))

            methods = (
                ("PlugIn_CE", "PlugIn_CE_Passive", rc, j_ce),
                ("Full_PAC", "Uncompressed_PAC_Passive", ru, j_uc),
                ("Coarse_SPQL", "SPQL_Passive", rs_p, j_sp_p),
                ("SPQL_Active", "SPQL_Active", rs_a, j_sp_a),
            )
            digests = {
                arm: validate_frozen_policy(e1_ref[sd, t_i, method], s0, g_sha, sol["Pi_ext_csr"], j)
                for arm, method, sol, j in methods
            }

            e1_pas_events.append({
                "seed": sd,
                "task_index": t_i,
                "start_state": s0,
                "goal_sha1": g_sha,
                "policy_sha256": {k: digests[k] for k in ("PlugIn_CE", "Full_PAC", "Coarse_SPQL")},
                "PlugIn_CE": _eval_all_models_on_policy(pl_uc.pac_pair, tbls_pas, rc["Pi_ext_csr"], gm, s0, env.lam, v_opt, j_ce, ru["lo"], 0.18),
                "Full_PAC": _eval_all_models_on_policy(pl_uc.pac_pair, tbls_pas, ru["Pi_ext_csr"], gm, s0, env.lam, v_opt, j_uc, ru["lo"], 0.18),
                "Coarse_SPQL": _eval_all_models_on_policy(pl_sp_pas.pac_pair, tbls_pas, rs_p["Pi_ext_csr"], gm, s0, env.lam, v_opt, j_sp_p, rs_p["lo"], 0.18),
            })
            e1_act_events.append({
                "seed": sd,
                "task_index": t_i,
                "start_state": s0,
                "goal_sha1": g_sha,
                "policy_sha256": {"SPQL_Active": digests["SPQL_Active"]},
                "SPQL_Active": _eval_all_models_on_policy(pl_sp_act.pac_pair, tbls_act, rs_a["Pi_ext_csr"], gm, s0, env.lam, v_opt, j_sp_a, rs_a["lo"], 0.18),
            })
        print(f"  -> finished E1 seed {sd}", flush=True)

    e2_events: list[dict] = []
    e2_map_meta: list[dict] = []
    print("[RowConfidenceStudy] Running E2 460k Curved 3D Cave (8 maps x 24 tasks)...", flush=True)
    for sd in range(5000, 5008):
        env = build_curved_3d_cave_env(seed=sd, gn=38)
        ds = collect_exploration_trajectories(env, total_steps=460000, episode_len=100, seed=sd + 300)
        tasks = sample_unseen_goal_tasks(env, n_tasks=24, seed=sd + 600, goal_radius_nodes=12, avoid_states=None)

        pl_ce = PlugInCEFullGraphPlanner(ds)
        pl_uc = UncompressedSpectralSchurPACPlanner(ds, delta=0.05, max_rooms=10, max_degree_bound=8)
        pl_sp = SPQLPlanner(ds, delta=0.05, eps_tol=0.15, max_rooms=10, max_degree_bound=8)

        tbls, meta = _build_map_tables(ds, env, delta=0.05)
        e2_map_meta.append({"seed": sd, "n_states": env.n_states, "passive_460k": meta})

        for t_i, (s0, gm) in enumerate(tasks):
            g_sha = _goal_sha1(gm)
            ref_sp = e2_ref[(sd, t_i, "SPQL")]
            if (s0, g_sha) != (int(ref_sp["start_state"]), ref_sp["goal_sha1"]):
                raise RuntimeError(f"E2 task mismatch at {(sd, t_i)}")
            v_opt = float(ref_sp["true_optimal_V"])

            rc = pl_ce.solve_unseen_goal(s0, gm)
            ru = pl_uc.solve_unseen_goal(s0, gm, materialize_policy=True)
            rs = pl_sp.solve_unseen_goal(s0, gm, materialize_policy=True)

            j_ce = float(env.evaluate_deployed_policy_true_cost(rc["Pi_ext_csr"], gm, 0.0, s0))
            j_uc = float(env.evaluate_deployed_policy_true_cost(ru["Pi_ext_csr"], gm, 0.0, s0))
            j_sp = float(env.evaluate_deployed_policy_true_cost(rs["Pi_ext_csr"], gm, 0.0, s0))

            methods = (
                ("PlugIn_CE", "PlugIn_CE_FullGraph", rc, j_ce),
                ("Full_PAC", "Uncompressed_SpectralSchur_PAC", ru, j_uc),
                ("Coarse_SPQL", "SPQL", rs, j_sp),
            )
            digests = {
                arm: validate_frozen_policy(e2_ref[sd, t_i, method], s0, g_sha, sol["Pi_ext_csr"], j)
                for arm, method, sol, j in methods
            }

            e2_events.append({
                "seed": sd,
                "task_index": t_i,
                "start_state": s0,
                "goal_sha1": g_sha,
                "policy_sha256": digests,
                "PlugIn_CE": _eval_all_models_on_policy(pl_uc.pac_pair, tbls, rc["Pi_ext_csr"], gm, s0, env.lam, v_opt, j_ce, ru["lo"], 0.15),
                "Full_PAC": _eval_all_models_on_policy(pl_uc.pac_pair, tbls, ru["Pi_ext_csr"], gm, s0, env.lam, v_opt, j_uc, ru["lo"], 0.15),
                "Coarse_SPQL": _eval_all_models_on_policy(pl_sp.pac_pair, tbls, rs["Pi_ext_csr"], gm, s0, env.lam, v_opt, j_sp, rs["lo"], 0.15),
            })
        print(f"  -> finished E2 seed {sd}", flush=True)

    summary = {
        "e1_240k_passive": {
            "n_maps": 8,
            "n_tasks_total": len(e1_pas_events),
            "mean_offline_kt8_table_build_ms": float(np.mean([m["passive"]["row_kl_kt_dmax8_build_ms"] for m in e1_map_meta])),
            "mean_offline_hyb8_table_build_ms": float(np.mean([m["passive"]["row_kl_cap_cp_dmax8_build_ms"] for m in e1_map_meta])),
            "mean_offline_hyb8_cont_kt_cost_build_ms": float(np.mean([m["passive"]["row_kl_cap_cp_dmax8_cont_kt_cost_build_ms"] for m in e1_map_meta])),
            "map_diagnostics": e1_map_meta,
            "policies": {
                pk: _summarize_policy_group(e1_pas_events, pk, 0.18)
                for pk in ("PlugIn_CE", "Full_PAC", "Coarse_SPQL")
            },
        },
        "e1_240k_active": {
            "n_maps": 8,
            "n_tasks_total": len(e1_act_events),
            "mean_offline_hyb8_table_build_ms": float(np.mean([m["active"]["row_kl_cap_cp_dmax8_build_ms"] for m in e1_map_meta])),
            "policies": {
                "SPQL_Active": _summarize_policy_group(e1_act_events, "SPQL_Active", 0.18),
            },
        },
        "e2_460k_3d_cave": {
            "n_maps": 8,
            "n_tasks_total": len(e2_events),
            "mean_offline_kt8_table_build_ms": float(np.mean([m["passive_460k"]["row_kl_kt_dmax8_build_ms"] for m in e2_map_meta])),
            "mean_offline_hyb8_table_build_ms": float(np.mean([m["passive_460k"]["row_kl_cap_cp_dmax8_build_ms"] for m in e2_map_meta])),
            "mean_offline_hyb8_cont_kt_cost_build_ms": float(np.mean([m["passive_460k"]["row_kl_cap_cp_dmax8_cont_kt_cost_build_ms"] for m in e2_map_meta])),
            "map_diagnostics": e2_map_meta,
            "policies": {
                pk: _summarize_policy_group(e2_events, pk, 0.15)
                for pk in ("PlugIn_CE", "Full_PAC", "Coarse_SPQL")
            },
        },
    }

    post_hashes = verify_all_baselines_untouched()
    if pre_hashes != post_hashes:
        raise RuntimeError("Baseline hashes mutated during study!")
    if source_before != study_source_manifest():
        raise RuntimeError("Row-confidence source changed during the run")

    fig_fp = _render_study_figure(summary, out_dir)
    rt_meta = collect_runtime_metadata()
    rt_meta["actual_parallel_workers"] = 1

    payload = _sanitize_for_strict_json({
        "study": "SPQL_FixedData_FixedPolicy_RowConfidenceSet_Tightening_and_Runtime_Study",
        "delta_total": 0.05,
        "delta_transitions": 0.025,
        "delta_costs": 0.025,
        "row_confidence_source_sha256": source_before,
        "confidence_scope": {
            "same_event_intervals": "Each named preselected row model has its own 0.05 failure budget per dataset shared by its L and U and all policies and tasks on that dataset.",
            "within_eps_vs_lo_cp": "Diagnostic width against the frozen coordinatewise lower. A row U and this lower use different events.",
            "cross_model_or_cross_dataset": "No simultaneous 95% claim across alternative models, independent maps or sampling streams.",
            "diagnostics": ["coord_cp_obs_simplex_diag", "row_kl_cap_cp_dmax8_true_cost_diag"],
        },
        "elapsed_wall_s": float(time.perf_counter() - t_start),
        "runtime_metadata": rt_meta,
        "immutable_baseline_verification": post_hashes,
        "summary": summary,
        "figure_file": fig_fp.name,
        "task_events": {
            "e1_240k_passive": e1_pas_events,
            "e1_240k_active": e1_act_events,
            "e2_460k_3d_cave": e2_events,
        },
    })

    out_json = out_dir / "row_confidence_fixed_data_results.json"
    txt = json.dumps(payload, indent=2, allow_nan=False)
    _ = _strict_json_loads(txt)
    out_json.write_text(txt, encoding="utf-8")
    print(f"[RowConfidenceStudy DONE] Wrote {out_json} in {payload['elapsed_wall_s']:.1f}s", flush=True)
    return payload


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--output-dir", type=Path, default=None)
    args = ap.parse_args()
    run_study(output_dir=args.output_dir)
