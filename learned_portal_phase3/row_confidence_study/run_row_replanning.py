"""Paired robust replanning on the frozen eight E2 maps, using a Full-PAC anchor."""
from __future__ import annotations

import os
for key in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "NUMEXPR_NUM_THREADS"):
    os.environ[key] = "1"

import argparse
from functools import partial
import hashlib
import json
from pathlib import Path
import tempfile
import time

import numpy as np
from scipy import sparse
from scipy.stats import t

from green_response import enforce_single_thread_env, run_map_parallel
from learned_portal_phase3.baselines_and_contracts import PlugInCEFullGraphPlanner, UncompressedSpectralSchurPACPlanner
from learned_portal_phase3.run_phase3_r675_targeted_audit import _goal_sha1
from learned_portal_phase3.spql_core import (
    EmpiricalTrajectoryDataset, SPQLPlanner, build_curved_3d_cave_env,
    collect_exploration_trajectories, sample_unseen_goal_tasks,
)

ROOT = Path(__file__).resolve().parents[2]
ARCHIVE = ROOT / "learned_portal_phase3/p3_v4_r675_verified_results.json"
SEEDS = tuple(range(5000, 5008))
METHODS = {"CE": "PlugIn_CE_FullGraph", "Full_PAC": "Uncompressed_SpectralSchur_PAC", "Coarse_SPQL": "SPQL"}
DELTA = 0.05
EPS = 0.15


def _sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _policy_id(pi):
    pi = pi.tocsr(copy=True)
    pi.sort_indices()
    h = hashlib.sha256()
    for arr, dtype in ((pi.indptr, "<i8"), (pi.indices, "<i8"), (pi.data, "<f8")):
        h.update(np.ascontiguousarray(arr, dtype=dtype).tobytes())
    return h.hexdigest()


def _write(path, data):
    with tempfile.NamedTemporaryFile(mode="w", dir=path.parent, delete=False) as out:
        json.dump(data, out, indent=2, allow_nan=False)
        tmp = Path(out.name)
    tmp.replace(path)


def _timed(call):
    start = time.perf_counter()
    result = call()
    return result, (time.perf_counter() - start) * 1000


def _tasks(env, seed):
    return sample_unseen_goal_tasks(env, n_tasks=24, seed=seed + 600, goal_radius_nodes=12, avoid_states=None)


def _prepare(seed, cache):
    dest = cache / str(seed)
    dest.mkdir()
    events = json.loads(ARCHIVE.read_bytes())["block_e2_curved_3d_linear_mf_and_4level"]["task_events"]
    refs = {(r["task_index"], r["method_id"]): r for r in events if r["seed"] == seed}
    env = build_curved_3d_cave_env(seed=seed, gn=38)
    ds, sample_ms = _timed(lambda: collect_exploration_trajectories(env, total_steps=460000, episode_len=100, seed=seed+300))
    sparse.save_npz(dest / "counts.npz", ds.trans_counts)
    np.savez(dest / "dataset.npz", n_states=ds.n_states, total_steps=ds.total_steps, visit_counts=ds.visit_counts,
             cost_sums=ds.cost_sums, q_min=ds.q_min, q_max=ds.q_max, lam=ds.lam)
    factories = {"CE": lambda: PlugInCEFullGraphPlanner(ds),
                 "Full_PAC": lambda: UncompressedSpectralSchurPACPlanner(ds, delta=DELTA, max_rooms=10, max_degree_bound=8),
                 "Coarse_SPQL": lambda: SPQLPlanner(ds, delta=DELTA, eps_tol=EPS, max_rooms=10, max_degree_bound=8)}
    planners, init = {}, {}
    for name, factory in factories.items():
        planners[name], init[name] = _timed(factory)
    tasks = []
    for i, (start, goal) in enumerate(_tasks(env, seed)):
        task = {"task_index": i, "start": int(start), "goal_sha1": _goal_sha1(goal), "methods": {}}
        for name, planner in planners.items():
            ref = refs[i, METHODS[name]]
            result, query_ms = _timed(lambda: planner.solve_unseen_goal(start, goal, materialize_policy=True))
            policy = result["Pi_ext_csr"]
            j = float(env.evaluate_deployed_policy_true_cost(policy, goal, 0.0, start))
            if ((start, task["goal_sha1"]) != (ref["start_state"], ref["goal_sha1"])
                    or not np.isclose(j, ref["deployed_policy_J"], atol=1e-9, rtol=1e-10)
                    or (ref["policy_sha256"] and ref["policy_sha256"] != result.get("policy_sha256"))):
                raise ValueError(f"Frozen identity or cost mismatch: {seed}/{i}/{name}")
            file = dest / f"{i}_{name}.npz"
            sparse.save_npz(file, policy)
            task["methods"][name] = {"J": j, "query_ms": query_ms, "policy_sha256": _policy_id(policy),
                                     "archive_policy_sha256": ref["policy_sha256"], "npz_sha256": _sha(file)}
            task["V_star"] = float(ref["true_optimal_V"])
        tasks.append(task)
    _write(dest / "prepared.json", {"seed": seed, "acquisition_ms": sample_ms, "init_ms": init,
           "archive_sha256": _sha(ARCHIVE), "dataset_sha256": _sha(dest / "dataset.npz"),
           "counts_sha256": _sha(dest / "counts.npz"), "tasks": tasks})
    print(f"Prepared map {seed}, matched 72 frozen deployment costs", flush=True)
    return seed


def prepare(cache, workers):
    cache.mkdir(parents=True, exist_ok=False)
    run_map_parallel(partial(_prepare, cache=cache), SEEDS, max_workers=workers)


def _load_dataset(dest, info):
    for file, field in (("counts.npz", "counts_sha256"), ("dataset.npz", "dataset_sha256")):
        if _sha(dest / file) != info[field]:
            raise ValueError(f"Changed acquisition cache: {dest / file}")
    with np.load(dest / "dataset.npz") as data:
        return EmpiricalTrajectoryDataset(
            n_states=int(data["n_states"]), total_steps=int(data["total_steps"]),
            visit_counts=data["visit_counts"], cost_sums=data["cost_sums"],
            q_min=float(data["q_min"]), q_max=float(data["q_max"]), lam=float(data["lam"]),
            trans_counts=sparse.load_npz(dest / "counts.npz"),
        )


def _evaluate(seed, cache, output):
    from .row_kl_certificates import build_row_kl_confidence_table, evaluate_row_kl_policy_upper_bound
    from .row_robust_planner import solve_row_robust_policy
    from .run_fixed_data_row_confidence_study import same_event_value_lower_bound, validate_frozen_policy

    dest = cache / str(seed)
    info = json.loads((dest / "prepared.json").read_bytes())
    if seed != info["seed"] or info["archive_sha256"] != _sha(ARCHIVE):
        raise ValueError(f"Map {seed} provenance mismatch")
    events = json.loads(ARCHIVE.read_bytes())["block_e2_curved_3d_linear_mf_and_4level"]["task_events"]
    refs = {(r["task_index"], r["method_id"]): r for r in events if r["seed"] == seed}
    dataset = _load_dataset(dest, info)
    env = build_curved_3d_cave_env(seed=seed, gn=38)
    table, build_ms = _timed(lambda: build_row_kl_confidence_table(
        dataset, delta=DELTA, alpha0=0.5, max_degree_bound=8,
        intersect_clopper_pearson=True, cost_bound_mode="continuous_kt"))
    tasks = _tasks(env, seed)
    if len(info["tasks"]) != len(tasks) or len(tasks) != 24 or dataset.total_steps != 460000:
        raise ValueError("Incomplete frozen panel")
    for i, ((start, goal), task) in enumerate(zip(tasks, info["tasks"])):
        if (i, start, _goal_sha1(goal)) != (task["task_index"], task["start"], task["goal_sha1"]):
            raise ValueError(f"Task identity mismatch: {seed}/{i}")
        if task["V_star"] != refs[i, METHODS["Full_PAC"]]["true_optimal_V"]:
            raise ValueError(f"Frozen optimum mismatch: {seed}/{i}")
        low = same_event_value_lower_bound(table, goal, start, dataset.lam)
        task["L"] = low
        policies = {}
        for name in METHODS:
            entry = task["methods"][name]
            file = dest / f"{i}_{name}.npz"
            if _sha(file) != entry.pop("npz_sha256"):
                raise ValueError(f"Changed baseline policy: {file}")
            pi = sparse.load_npz(file)
            digest = validate_frozen_policy(refs[i, METHODS[name]], start, task["goal_sha1"], pi, entry["J"])
            entry["policy_sha256"] = digest
            policies[name] = pi

        # Only sampled counts/costs, the frozen anchor and the task enter policy synthesis.
        res, solve_ms = _timed(lambda: solve_row_robust_policy(
            table, policies["Full_PAC"], goal, start, dataset.lam))
        candidate = res["Pi_ext_csr"]
        j = float(env.evaluate_deployed_policy_true_cost(candidate, goal, 0.0, start))
        task["methods"]["Row_replan"] = {"J": j, "query_ms": solve_ms,
            "policy_sha256": _policy_id(candidate), "anchor_hi": float(res["anchor_hi"]),
            "selected_hi": float(res["hi"]), "fallback_used": bool(res["fallback_used"]),
            "iterations": int(res["iterations"]), "accepted_iterations": int(res["accepted_iterations"]),
            "solver_status": res["solver_status"], "active_rows": int(res["active_rows"]),
            "candidate_uppers": [float(u) if np.isfinite(u) else None for u in res["candidate_uppers"]],
            "certificate_evaluations": int(res["certificate_evaluations"]),
            "certificate_ms": res["certificate_ms"], "policy_evaluation_ms": res["policy_evaluation_ms"],
            "greedy_ms": res["greedy_ms"]}
        policies["Row_replan"] = candidate
        for name, pi in policies.items():
            entry = task["methods"][name]
            u, cert_ms = evaluate_row_kl_policy_upper_bound(table, pi, goal, 0.0, start, dataset.lam,
                                                          outward_higham_certify=True)
            if not (np.isfinite(u) and low <= task["V_star"] <= entry["J"] + 1e-10 and entry["J"] <= u):
                raise ValueError(f"Value or coverage check failed: {seed}/{i}/{name}")
            width = float(np.nextafter(u-low, np.inf)) if u > low else 0.0
            entry.update(U=float(u), post_eval_ms=float(cert_ms), regret=entry["J"] - task["V_star"],
                         upper_excess=u-entry["J"], width=width)
        if (task["methods"]["Row_replan"]["U"] != res["hi"]
                or task["methods"]["Full_PAC"]["U"] != res["anchor_hi"]
                or res["hi"] > res["anchor_hi"]):
            raise ValueError(f"Independent selected/anchor certificate mismatch: {seed}/{i}")
        if (i + 1) % 6 == 0:
            print(f"Map {seed}: {i + 1}/24", flush=True)
    info["table_build_ms"] = build_ms
    _write(output / f"map_{seed}.json", info)
    return info


def _paired(maps, comparator, field):
    differences = [[task["methods"]["Row_replan"][field] - task["methods"][comparator][field]
                    for task in m["tasks"]] for m in maps]
    averages = np.mean(differences, axis=1)
    mean = float(averages.mean())
    half = float(t.ppf(0.975, len(maps)-1) * averages.std(ddof=1) / np.sqrt(len(maps)))
    return {"mean_difference": mean, "map_means": averages.tolist(), "paired_map_t95": [mean-half, mean+half],
            "maps_lower": int(sum(averages < 0)), "tasks_lower": int(np.count_nonzero(np.array(differences)<0))}


def summarize(maps):
    tasks = [task for m in maps for task in m["tasks"]]
    result = {}
    for name in (*METHODS, "Row_replan"):
        entries = [task["methods"][name] for task in tasks]
        avg = {key: float(np.mean([r[key] for r in entries]))
               for key in ("J", "U", "regret", "upper_excess", "width", "query_ms", "post_eval_ms")}
        # The deployed replan includes its anchor's initialization/materialization and the
        # row table. Its in-solver checks already certify it. All methods also get the
        # same independent post-evaluation in this experiment, reported separately.
        base = "Full_PAC" if name == "Row_replan" else name
        charged, native = [], []
        for m in maps:
            for task in m["tasks"]:
                cost = m["init_ms"][base]/len(m["tasks"]) + task["methods"][base]["query_ms"]
                native_cost = cost
                cost += m["table_build_ms"]/len(m["tasks"])
                if name == "Row_replan":
                    cost += task["methods"][name]["query_ms"]
                    native_cost = cost
                else:
                    cost += task["methods"][name]["post_eval_ms"]
                native.append(native_cost)
                charged.append(cost)
        avg["amortized_native_plan_ms"] = float(np.mean(native))
        avg["amortized_init_plan_cert_ms"] = float(np.mean(charged))
        avg["including_amortized_trajectory_collection_ms"] = float(np.mean(charged) + np.mean(
            [m["acquisition_ms"]/len(m["tasks"]) for m in maps]))
        avg["count_width_le_eps"] = int(sum(r["width"] <= EPS for r in entries))
        avg["count_U_below_J"] = int(sum(r["U"] < r["J"] for r in entries))
        result[name] = avg
    return {"methods": result, "mean_V_star": float(np.mean([r["V_star"] for r in tasks])),
            "mean_L": float(np.mean([r["L"] for r in tasks])),
            "fallback_tasks": sum(task["methods"]["Row_replan"]["fallback_used"] for task in tasks),
            "paired_row_minus_comparator": {m: {field: _paired(maps, m, field) for field in ("J","U")}
                                            for m in METHODS}}


def run(cache, output, workers):
    from .run_fixed_data_row_confidence_study import verify_all_baselines_untouched
    from green_response import collect_runtime_metadata
    import mpmath
    if workers < 1:
        raise ValueError("workers must be positive")
    enforce_single_thread_env(force=True)
    output.mkdir(parents=True, exist_ok=False)
    frozen = verify_all_baselines_untouched()
    sources = (Path(__file__), Path(__file__).with_name("row_robust_planner.py"),
               Path(__file__).with_name("row_kl_certificates.py"), Path(__file__).with_name("run_fixed_data_row_confidence_study.py"))
    manifest = {str(p.relative_to(ROOT)): _sha(p) for p in sources}
    protocol = {"seeds": SEEDS, "tasks_per_seed": 24, "steps_per_map": 460000, "delta_per_map": DELTA,
                "eps": EPS, "max_degree_bound": 8, "alpha0": 0.5, "transition": "row_KT_intersect_CP",
                "cost": "continuous_KT", "anchor": "Full_PAC", "improvement_steps": 2,
                "estimand": "within-map mean deployment J difference, equal weight per map",
                "panel": "previously observed E2 development panel", "workers": workers,
                "mpmath_version": mpmath.__version__,
                "source_sha256": manifest, "frozen_inputs": frozen, "runtime": collect_runtime_metadata()}
    _write(output / "protocol.json", protocol)
    start = time.perf_counter()
    maps = run_map_parallel(partial(_evaluate, cache=cache, output=output), SEEDS, max_workers=workers)
    if frozen != verify_all_baselines_untouched() or manifest != {str(p.relative_to(ROOT)): _sha(p) for p in sources}:
        raise RuntimeError("Source or baseline changed during evaluation")
    summary = summarize(maps)
    summary["evaluation_wall_s"] = time.perf_counter() - start
    summary["map_file_sha256"] = {f"map_{sd}.json": _sha(output / f"map_{sd}.json") for sd in SEEDS}
    _write(output / "summary.json", summary)
    return summary


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--cache", type=Path, required=True, help="Local intermediate trajectory and policy directory")
    cli.add_argument("--reuse-cache", action="store_true", help="Reuse prepared maps with frozen comparator checks")
    cli.add_argument("--output-dir", type=Path, required=True, help="A new directory for the paired evidence")
    cli.add_argument("--workers", type=int, default=1)
    args = cli.parse_args()
    if not args.reuse_cache:
        prepare(args.cache, args.workers)
    run(args.cache, args.output_dir, args.workers)
