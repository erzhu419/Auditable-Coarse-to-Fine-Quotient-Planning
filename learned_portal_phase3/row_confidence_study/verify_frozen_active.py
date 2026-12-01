"""Replay the R675 active policies with the matched row-model confidence interval."""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
import time

for key in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "VECLIB_MAXIMUM_THREADS", "NUMEXPR_NUM_THREADS"):
    os.environ[key] = "1"

import numpy as np
import mpmath
import scipy

from green_response import enforce_single_thread_env
from .run_fixed_data_row_confidence_study import (
    ROOT, SPQLPlanner, _frozen_e1_active_data, _goal_sha1, _study_output_directory,
    build_rotated_multiroom_2d_env, build_row_kl_confidence_table,
    evaluate_posterior_pac_policy_upper_bound, evaluate_row_kl_policy_upper_bound,
    same_event_value_lower_bound, sample_unseen_goal_tasks, study_source_manifest,
    validate_frozen_policy, verify_all_baselines_untouched,
)


PRIOR_MATCHED_SHA256 = "1bd600c6cb9b1f18264273050843b3ebca8e80715c1d66d0c748f50b19f972b8"
MODEL = "row_kl_cap_cp_dmax8_cont_kt_cost"
MAP_SEEDS = tuple(range(4000, 4008))


def replay_map(args):
    enforce_single_thread_env(force=True)
    sd, archived = args
    env = build_rotated_multiroom_2d_env(seed=sd, grid_n=40, angle_deg=37.0, door_half_width=0.10, add_baffles=True)
    room = int(np.bincount(env.true_room_hint_for_eval).argmax())
    ds, trajectory_seed = _frozen_e1_active_data(env, np.flatnonzero(env.true_room_hint_for_eval == room), sd)
    planner = SPQLPlanner(ds, delta=0.05, eps_tol=0.18, max_rooms=10, max_degree_bound=8)
    table = build_row_kl_confidence_table(
        ds, delta=0.05, alpha0=0.5, max_degree_bound=8, intersect_clopper_pearson=True, cost_bound_mode="continuous_kt"
    )
    tasks = sample_unseen_goal_tasks(env, n_tasks=16, seed=sd + 1000, goal_radius_nodes=6, avoid_states=None)
    result = []
    for task, (s0, goal) in enumerate(tasks):
        ref = archived[task]
        solution = planner.solve_unseen_goal(s0, goal, materialize_policy=True)
        pi = solution["Pi_ext_csr"]
        j = float(env.evaluate_deployed_policy_true_cost(pi, goal, 0.0, s0))
        goal_sha = _goal_sha1(goal)
        digest = validate_frozen_policy(ref, s0, goal_sha, pi, j)
        _, values = env.true_desirability_and_value(goal, 0.0)
        optimum = float(values[s0])
        if not np.isclose(optimum, ref["true_optimal_V"], rtol=1e-10, atol=1e-9):
            raise RuntimeError(f"Frozen optimal value mismatch at {(sd, task)}")
        cp = float(evaluate_posterior_pac_policy_upper_bound(planner.pac_pair, pi, goal, 0.0, s0, ds.lam))
        upper, eval_ms = evaluate_row_kl_policy_upper_bound(table, pi, goal, 0.0, s0, ds.lam, outward_higham_certify=True)
        lower = same_event_value_lower_bound(table, goal, s0, ds.lam)
        if not all(math.isfinite(v) for v in (cp, lower, upper, optimum, j)):
            raise RuntimeError(f"Nonfinite active replay at {(sd, task)}")
        width = math.nextafter(upper - lower, math.inf)
        result.append({
            "seed": sd, "trajectory_seed": trajectory_seed, "task_index": task, "start_state": int(s0),
            "goal_sha1": goal_sha, "policy_sha256": digest, "J": j, "V_star": optimum,
            "coord_cp_U": cp, "hybrid_kt_U": upper, "same_event_L": lower, "same_event_width": width,
            "width_within_eps": width <= 0.18, "empirical_joint_coverage": lower <= optimum <= j <= upper,
            "empirical_cp_coverage": j <= cp, "upper_eval_ms": eval_ms,
        })
    print(f"Active map {sd} verified {len(result)} frozen policy identities", flush=True)
    return result


def run_verification(output_dir: Path | None = None, prior_matched: Path | None = None) -> dict:
    started = time.perf_counter()
    out = _study_output_directory(output_dir)
    frozen = verify_all_baselines_untouched()
    current_file = Path(__file__).resolve()

    def source_files():
        return {**study_source_manifest(),
                str(current_file.relative_to(ROOT)): hashlib.sha256(current_file.read_bytes()).hexdigest()}

    source_before = source_files()
    v4 = json.loads((ROOT / "learned_portal_phase3/p3_v4_r675_verified_results.json").read_bytes())
    archive = v4["block_e1_240k_full_ledger_and_v2_reanalysis"]["v4_240k_full_repair_ledger"]["task_events"]
    by_map = {sd: {} for sd in MAP_SEEDS}
    for ref in archive:
        if ref["method_id"] == "SPQL_Active":
            sd, task = ref["seed"], ref["task_index"]
            if task in by_map[sd]:
                raise ValueError("Duplicate archived active task")
            by_map[sd][task] = ref
    if any(set(rows) != set(range(16)) for rows in by_map.values()):
        raise ValueError("Incomplete archived active task roster")

    prior = None
    if prior_matched is not None:
        raw = prior_matched.read_bytes()
        if hashlib.sha256(raw).hexdigest() != PRIOR_MATCHED_SHA256:
            raise ValueError("Prior file must match the retained pre-repair active replay")
        prior = {(item["seed"], item["task"]): item for item in json.loads(raw)}

    with ProcessPoolExecutor(max_workers=2) as pool:
        records = [r for group in pool.map(replay_map, by_map.items()) for r in group]

    def average(key):
        return float(np.mean([r[key] for r in records]))

    cp, upper, j_mean = average("coord_cp_U"), average("hybrid_kt_U"), average("J")
    summary = {
        "n_maps": len(MAP_SEEDS), "n_records": len(records), "policy_hashes_matched": len(records),
        "mean_J": j_mean, "mean_V_star": average("V_star"), "mean_coord_cp_U": cp,
        "mean_hybrid_kt_U": upper, "mean_same_event_L": average("same_event_L"),
        "mean_same_event_width": average("same_event_width"),
        "pct_drop_U_vs_coord_cp": 100 * (1 - upper / cp),
        "pct_drop_excess_U_minus_J_vs_coord_cp": 100 * (1 - (upper - j_mean) / (cp - j_mean)),
        "empirical_joint_coverage_count": sum(r["empirical_joint_coverage"] for r in records),
        "empirical_cp_coverage_count": sum(r["empirical_cp_coverage"] for r in records),
        "n_same_event_within_eps": sum(r["width_within_eps"] for r in records),
    }
    if prior is not None:
        for r in records:
            old = prior[r["seed"], r["task_index"]]
            if old["policy_sha256"] != r["policy_sha256"] or not math.isclose(old["J"], r["J"], abs_tol=1e-9):
                raise RuntimeError("Pre-repair replay does not bind the same policy and cost")
            if not math.isclose(old["upper"]["coord_cp_surrogate"], r["coord_cp_U"], rel_tol=1e-10, abs_tol=1e-9):
                raise RuntimeError("The unchanged CP baseline no longer matches the pre-repair replay")
            r["pre_repair_hybrid_kt_U"] = old["upper"][MODEL]
        old_u = average("pre_repair_hybrid_kt_U")
        old_drop = 100 * (1 - old_u / cp)
        summary["pre_repair_comparison"] = {
            "source_sha256": PRIOR_MATCHED_SHA256, "mean_pre_repair_hybrid_kt_U": old_u,
            "pre_repair_pct_drop_U_vs_coord_cp": old_drop,
            "change_percentage_points": summary["pct_drop_U_vs_coord_cp"] - old_drop,
            "max_absolute_U_change": max(abs(r["hybrid_kt_U"] - r["pre_repair_hybrid_kt_U"]) for r in records),
        }
    if source_before != source_files() or frozen != verify_all_baselines_untouched():
        raise RuntimeError("Source or frozen baseline changed during replay")
    result = {
        "study": "matched_r675_active_confidence_repair_replay", "model": MODEL,
        "library_versions": {"numpy": np.__version__, "scipy": scipy.__version__, "mpmath": mpmath.__version__},
        "delta_per_map": 0.05, "eps": 0.18, "workers": 2, "trajectory_steps_per_map": 240000,
        "source_sha256": source_before, "frozen_archives": frozen, "summary": summary, "records": records,
        "elapsed_wall_s": time.perf_counter() - started,
    }
    with (out / "verification.json").open("x", encoding="utf-8") as stream:
        json.dump(result, stream, indent=2, allow_nan=False)
    print(json.dumps(summary, indent=2), flush=True)
    print(out / "verification.json", flush=True)
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", type=Path)
    parser.add_argument("--prior-matched", type=Path, help="Optional independent pre-repair +17 replay for paired comparison")
    args = parser.parse_args()
    run_verification(args.output_dir, args.prior_matched)
