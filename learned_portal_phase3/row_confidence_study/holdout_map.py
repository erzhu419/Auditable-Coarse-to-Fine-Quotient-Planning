"""Execute one untouched E2-generator map using the frozen two-improvement method."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
import time

import numpy as np
from scipy import sparse

from learned_portal_phase3.baselines_and_contracts import (
    PlugInCEFullGraphPlanner, UncompressedSpectralSchurPACPlanner,
)
from learned_portal_phase3.run_phase3_r675_targeted_audit import _goal_sha1
from learned_portal_phase3.spql_core import (
    SPQLPlanner, build_curved_3d_cave_env, collect_exploration_trajectories,
)

from .row_kl_certificates import build_row_kl_confidence_table, evaluate_row_kl_policy_upper_bound
from .row_robust_planner import solve_row_robust_policy
from .run_fixed_data_row_confidence_study import same_event_value_lower_bound
from .run_row_replanning import DELTA, EPS, METHODS, _policy_id, _tasks, _timed, _write


def _data_digests(dataset):
    counts = _policy_id(dataset.trans_counts)
    h = hashlib.sha256(bytes.fromhex(counts))
    for data, dtype in (([dataset.n_states, dataset.total_steps], "<i8"),
                        (dataset.visit_counts, "<i8"), (dataset.cost_sums, "<f8"),
                        ([dataset.q_min, dataset.q_max, dataset.lam], "<f8")):
        h.update(np.ascontiguousarray(data, dtype=dtype).tobytes())
    return counts, h.hexdigest()


def _attempt(fn, label, errors):
    """Keep method and oracle numerical failures in their original paired slot."""
    begin = time.perf_counter()
    try:
        value = fn()
    except (ArithmeticError, ValueError, RuntimeError, np.linalg.LinAlgError) as exc:
        errors.append(f"{label}: {type(exc).__name__}: {exc}")
        value = None
    return value, 1000 * (time.perf_counter() - begin)


def _finite(value):
    return float(value) if value is not None and np.isfinite(value) else None


def _evaluate_task(env, dataset, table, planners, start, goal, index, cache):
    errors = []
    methods = {}
    policies = {}
    for name in METHODS:
        planner = planners[name]
        result, elapsed = _attempt(
            lambda: planner.solve_unseen_goal(start, goal, materialize_policy=True), name, errors)
        policies[name] = result["Pi_ext_csr"] if result is not None else None
        methods[name] = {"query_ms": elapsed, "solver_status": result["solver_status"] if result else "failed"}

    row, elapsed = _attempt(
        lambda: solve_row_robust_policy(table, policies["Full_PAC"], goal, start, dataset.lam),
        "Row_replan", errors)
    policies["Row_replan"] = row["Pi_ext_csr"] if row else None
    replanned = {"query_ms": elapsed, "solver_status": row["solver_status"] if row else "failed"}
    for key in ("fallback_used", "iterations", "accepted_iterations", "active_rows", "certificate_ms",
                "policy_evaluation_ms", "greedy_ms", "certificate_evaluations"):
        replanned[key] = row[key] if row else None
    replanned["candidate_uppers"] = [_finite(v) for v in row["candidate_uppers"]] if row else []
    replanned["anchor_hi"] = _finite(row["anchor_hi"]) if row else None
    replanned["selected_hi"] = _finite(row["hi"]) if row else None
    methods["Row_replan"] = replanned

    # All policy choices are final before the environment is used as an oracle.
    v, _ = _attempt(lambda: env.true_desirability_and_value(goal, 0.)[1][start], "V_star", errors)
    low, _ = _attempt(lambda: same_event_value_lower_bound(table, goal, start, dataset.lam), "L", errors)
    v, low = _finite(v), _finite(low)
    if v is None or low is None or low > v:
        errors.append("L and V_star must be finite and ordered")
    for name, pi in policies.items():
        entry = methods[name]
        digest = _policy_id(pi) if pi is not None else None
        entry["policy_sha256"] = digest
        if pi is None:
            errors.append(f"{name}: no deployed policy")
        elif cache is not None:
            sparse.save_npz(cache / f"{index}_{name}.npz", pi)
        j, _ = _attempt(lambda: env.evaluate_deployed_policy_true_cost(pi, goal, 0., start),
                        f"{name}/true_cost", errors)
        bound, cert_ms = _attempt(lambda: evaluate_row_kl_policy_upper_bound(
            table, pi, goal, 0., start, dataset.lam, outward_higham_certify=True), f"{name}/upper", errors)
        u = _finite(bound[0]) if bound is not None else None
        j = _finite(j)
        if j is None or u is None:
            errors.append(f"{name}: nonfinite or unavailable J or U")
        elif (v is not None and v > j + 1e-10) or j > u:
            errors.append(f"{name}: cost or certificate ordering failed")
        width = None
        if u is not None and low is not None:
            width = float(np.nextafter(u - low, np.inf)) if u > low else 0.0
        entry.update(J=j, U=u, post_eval_ms=cert_ms, width=width,
                     regret=j-v if j is not None and v is not None else None,
                     upper_excess=u-j if u is not None and j is not None else None)

    if (replanned["selected_hi"] != replanned["U"] or replanned["anchor_hi"] != methods["Full_PAC"]["U"]
            or (replanned["U"] is not None and replanned["anchor_hi"] is not None
                and replanned["U"] > replanned["anchor_hi"])):
        errors.append("Row_replan: selected policy or anchor upper failed independent reevaluation")
    return {"task_index": index, "start": int(start), "goal_sha1": _goal_sha1(goal),
            "goal_sha256": hashlib.sha256(np.ascontiguousarray(goal, dtype="u1").tobytes()).hexdigest(),
            "V_star": v, "L": low, "methods": methods, "errors": errors}


def evaluate_map(seed, output, policy_cache=None):
    """Write one atomic map receipt; the optional cache retains the actual four policy matrices."""
    dest = Path(output) / f"map_{seed}.json"
    if dest.exists():
        raise FileExistsError(dest)
    cache = None if policy_cache is None else Path(policy_cache) / str(seed)
    if cache is not None:
        cache.mkdir(parents=True, exist_ok=True)
    env = build_curved_3d_cave_env(seed=seed, gn=38)
    ds, acquisition_ms = _timed(lambda: collect_exploration_trajectories(
        env, total_steps=460000, episode_len=100, seed=seed+300))
    visits = int(np.sum(ds.visit_counts))
    transitions = int(ds.trans_counts.sum())
    if not (ds.total_steps == visits == transitions == 460000):
        raise RuntimeError(f"Invalid E2 observation budget for map {seed}")
    table, table_build_ms = _timed(lambda: build_row_kl_confidence_table(
        ds, delta=DELTA, alpha0=0.5, max_degree_bound=8, intersect_clopper_pearson=True,
        cost_bound_mode="continuous_kt"))
    planners, init_ms = {}, {}
    planners["CE"], init_ms["CE"] = _timed(lambda: PlugInCEFullGraphPlanner(ds))
    planners["Full_PAC"], init_ms["Full_PAC"] = _timed(lambda: UncompressedSpectralSchurPACPlanner(
        ds, delta=DELTA, max_rooms=10, max_degree_bound=8))
    planners["Coarse_SPQL"], init_ms["Coarse_SPQL"] = _timed(lambda: SPQLPlanner(
        ds, delta=DELTA, eps_tol=EPS, max_rooms=10, max_degree_bound=8))

    tasks = _tasks(env, seed)
    if len(tasks) != 24:
        raise RuntimeError(f"Incomplete goal roster for map {seed}")
    records = []
    for index, (start, goal) in enumerate(tasks):
        records.append(_evaluate_task(env, ds, table, planners, start, goal, index, cache))
        if len(records) % 6 == 0:
            print(f"Holdout {seed}: {len(records)}/24", flush=True)
    counts_hash, data_hash = _data_digests(ds)
    roster = [[r["start"], r["goal_sha256"]] for r in records]
    result = {
        "seed": int(seed), "acquisition_seed": int(seed)+300, "task_seed": int(seed)+600,
        "n_states": int(env.n_states), "total_steps": int(ds.total_steps),
        "observed_transitions": transitions, "observed_visits": visits,
        "geometry_sha256": hashlib.sha256(np.ascontiguousarray(env.coords, dtype="<f8").tobytes()).hexdigest(),
        "counts_sha256": counts_hash, "dataset_sha256": data_hash,
        "task_roster_sha256": hashlib.sha256(json.dumps(roster, separators=(",", ":")).encode()).hexdigest(),
        "acquisition_ms": acquisition_ms, "init_ms": init_ms, "table_build_ms": table_build_ms,
        "tasks": records, "complete": True,
    }
    _write(dest, result)
    return result
