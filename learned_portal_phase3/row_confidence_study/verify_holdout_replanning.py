"""Independently verify the frozen 8-map E2 holdout ledger and paired confirmation."""
from __future__ import annotations

import argparse
from functools import partial
import hashlib
import json
import math
from pathlib import Path
from statistics import mean, stdev
import tempfile

import numpy as np
from scipy import sparse
from scipy.stats import t

from green_response import run_map_parallel
from learned_portal_phase3.spql_core import (
    build_curved_3d_cave_env, collect_exploration_trajectories, sample_unseen_goal_tasks,
)

ROOT = Path(__file__).resolve().parents[2]
DEVELOPMENT = ROOT / "retained_evidence/green_row_replan_e2_20261128/summary.json"
DEVELOPMENT_SHA = "54f09f263853508aea822fe5a020da6d31361cc438827d913af71734391f02a5"
DEVELOPMENT_PROTOCOL_SHA = "19d5ccbc0085316abd0ae2509f720fec004faa0013999214b9f83668cd9df6f9"
N_TASKS = 24
N_STEPS = 460_000
METHODS = ("CE", "Full_PAC", "Coarse_SPQL", "Row_replan")


def _require(condition, message):
    if not condition:
        raise ValueError(message)


def _hash(data):
    return hashlib.sha256(data).hexdigest()


def _array_bytes(array, dtype):
    return np.ascontiguousarray(array, dtype=dtype).tobytes()


def _csr_hash(csr):
    matrix = csr.tocsr(copy=True)
    matrix.sort_indices()
    return _hash(_array_bytes(matrix.indptr, "<i8") + _array_bytes(matrix.indices, "<i8")
                 + _array_bytes(matrix.data, "<f8"))


def _read(path):
    def reject(token):
        raise ValueError(f"{path.name} contains {token}")
    return json.loads(path.read_bytes(), parse_constant=reject)


def _finite(x):
    return isinstance(x, (float, int)) and not isinstance(x, bool) and math.isfinite(x)


def _same(x, y, label):
    if x is None or y is None or isinstance(y, (bool, str, int)):
        _require(x == y, f"{label}: {x!r} != {y!r}")
    else:
        _require(_finite(x) and math.isclose(x, y, abs_tol=1e-10, rel_tol=1e-10),
                 f"{label}: {x!r} != {y!r}")


def _audit_map(seed, folder, cache):
    entry = _read(folder / f"map_{seed}.json")
    _require(entry["seed"] == seed, "Map seed mismatch")
    _require((entry["acquisition_seed"], entry["task_seed"]) == (seed+300, seed+600), "Map stream mismatch")
    _require(entry["total_steps"] == entry["observed_transitions"] == entry["observed_visits"] == N_STEPS,
             f"Map {seed} acquisition budget mismatch")
    _require(len(entry["tasks"]) == N_TASKS, f"Map {seed} missing tasks")
    _require(all(_finite(ms) and ms >= 0 for ms in (entry["acquisition_ms"], entry["table_build_ms"],
             *entry["init_ms"].values())), f"Map {seed} invalid setup time")
    env = build_curved_3d_cave_env(seed=seed, gn=38)
    _require(entry["n_states"] == env.n_states and entry["geometry_sha256"] == _hash(_array_bytes(env.coords, "<f8")),
             f"Map {seed} geometry mismatch")
    tasks = sample_unseen_goal_tasks(env, n_tasks=N_TASKS, seed=seed+600, goal_radius_nodes=12, avoid_states=None)
    _require(len(tasks) == N_TASKS, f"Map {seed} generated incomplete roster")
    if cache is not None:
        ds = collect_exploration_trajectories(env, total_steps=N_STEPS, episode_len=100, seed=seed+300)
        counts_sha = _csr_hash(ds.trans_counts)
        payload = (bytes.fromhex(counts_sha) + _array_bytes([ds.n_states, ds.total_steps], "<i8")
                   + _array_bytes(ds.visit_counts, "<i8") + _array_bytes(ds.cost_sums, "<f8")
                   + _array_bytes([ds.q_min, ds.q_max, ds.lam], "<f8"))
        _require(counts_sha == entry["counts_sha256"] and _hash(payload) == entry["dataset_sha256"],
                 f"Map {seed} replayed dataset mismatch")
    roster = []
    scientific_issues = []
    replayed_costs = verified_hashes = 0
    for i, ((start, goal), task) in enumerate(zip(tasks, entry["tasks"])):
        goal_sha = _hash(_array_bytes(goal, "u1"))
        roster.append([int(start), goal_sha])
        _require((task["task_index"], task["start"], task["goal_sha256"]) == (i, start, goal_sha),
                 f"Map {seed}, task {i} roster mismatch")
        legacy_goal_digest = hashlib.sha1(_array_bytes(np.flatnonzero(goal), "<i8")).hexdigest()[:12]
        _require(task["goal_sha1"] == legacy_goal_digest, f"Map {seed}, task {i} legacy goal mismatch")
        _require(set(task["methods"]) == set(METHODS), f"Map {seed}, task {i} missing method")
        _require(isinstance(task["errors"], list), f"Map {seed}, task {i} lacks error ledger")
        reasons = list(task["errors"])
        low, optimum = task["L"], task["V_star"]
        if cache is not None and _finite(optimum):
            _, values = env.true_desirability_and_value(goal)
            _same(optimum, float(values[start]), f"{seed}/{i} exact V*")
        if not (_finite(low) and _finite(optimum) and low <= optimum):
            reasons.append("unavailable lower or optimum, or lower exceeds optimum")
        for name in METHODS:
            method = task["methods"][name]
            j, u = method["J"], method["U"]
            _require(all(_finite(method[k]) and method[k]>=0 for k in ("query_ms","post_eval_ms")),
                     f"{seed}/{i}/{name} invalid query/evaluation time")
            if _finite(j) and _finite(u) and _finite(optimum) and _finite(low):
                if not (optimum <= j + 1e-10 and j <= u):
                    reasons.append(f"{name} deployment outside interval")
                _same(method["regret"], j-optimum, "Regret")
                _same(method["upper_excess"], u-j, "Upper excess")
                width = np.nextafter(u-low, np.inf) if u > low else 0.
                _require(method["width"] == width, f"{seed}/{i}/{name} width mismatch")
            else:
                reasons.append(f"{name} lacks a finite deployment value or certificate")
            if cache is not None and method.get("policy_sha256"):
                pi = sparse.load_npz(cache / str(seed) / f"{i}_{name}.npz")
                _require(_csr_hash(pi) == method["policy_sha256"], f"{seed}/{i}/{name} policy hash mismatch")
                verified_hashes += 1
                if _finite(j):
                    _same(j, env.evaluate_deployed_policy_true_cost(pi, goal, 0., start), f"{seed}/{i}/{name} exact J")
                    replayed_costs += 1
            elif not method.get("policy_sha256"):
                reasons.append(f"{name} lacks a policy hash")
        row = task["methods"]["Row_replan"]
        anchor = task["methods"]["Full_PAC"]
        if not (_finite(row["U"]) and _finite(anchor["U"]) and row["U"] <= anchor["U"]
                and row["anchor_hi"] == anchor["U"] and row["selected_hi"] == row["U"]):
            reasons.append("anchor/selected certificate not bound")
        if _finite(row["selected_hi"]) and _finite(row["anchor_hi"]):
            running, accepted = row["anchor_hi"], 0
            for u in row["candidate_uppers"]:
                if _finite(u) and u < running:
                    accepted += 1
                    running = u
            _require(running == row["selected_hi"] and accepted == row["accepted_iterations"] and
                     len(row["candidate_uppers"]) == row["iterations"] <= 2 and
                     row["certificate_evaluations"] == row["iterations"]+1,
                     f"{seed}/{i} inconsistent two-step acceptance history")
            _require(row["fallback_used"] == (accepted == 0), f"{seed}/{i} fallback flag mismatch")
            if not accepted:
                _require(row["policy_sha256"] == anchor["policy_sha256"], f"{seed}/{i} fallback hash mismatch")
        if reasons:
            scientific_issues.append({"seed": seed, "task_index": i, "reasons": sorted(set(reasons))})
    _require(entry["task_roster_sha256"] == _hash(json.dumps(roster, separators=(",", ":")).encode()),
             f"Map {seed} roster digest mismatch")
    return entry, scientific_issues, verified_hashes, replayed_costs


def _paired(maps, method, field):
    differences = [[a["methods"]["Row_replan"][field] - a["methods"][method][field] for a in m["tasks"]] for m in maps]
    centers = list(map(mean, differences))
    center = mean(centers)
    half = t.ppf(.975, len(maps)-1) * stdev(centers) / math.sqrt(len(maps))
    return {"mean_difference": center, "map_means": centers, "paired_map_t95": [center-half, center+half],
            "maps_lower": sum(x < 0 for x in centers), "tasks_lower": sum(x < 0 for ds in differences for x in ds)}


def _compare(actual, expected, label):
    if isinstance(expected, dict):
        for k, v in expected.items():
            _compare(actual[k], v, f"{label}.{k}")
    elif isinstance(expected, list):
        _require(len(actual) == len(expected), f"Wrong {label} length")
        for i, value in enumerate(expected):
            _compare(actual[i], value, f"{label}[{i}]")
    else:
        _same(actual, expected, label)


def _verify_summary(maps, summary, eps):
    tasks = [a for m in maps for a in m["tasks"]]
    for name in METHODS:
        rows = [a["methods"][name] for a in tasks]
        means = {k: mean(r[k] for r in rows) for k in ("J", "U", "regret", "width", "upper_excess", "query_ms", "post_eval_ms")}
        native, charged, collected = [], [], []
        for m in maps:
            base = "Full_PAC" if name == "Row_replan" else name
            for a in m["tasks"]:
                r = a["methods"][name]
                cost = m["init_ms"][base]/N_TASKS + a["methods"][base]["query_ms"]
                table = m["table_build_ms"]/N_TASKS
                if name == "Row_replan":
                    cost += table + r["query_ms"]
                    certified = cost
                else:
                    certified = cost + table + r["post_eval_ms"]
                native.append(cost)
                charged.append(certified)
                collected.append(certified + m["acquisition_ms"]/N_TASKS)
        means.update(amortized_native_plan_ms=mean(native), amortized_init_plan_cert_ms=mean(charged),
                     including_amortized_trajectory_collection_ms=mean(collected),
                     count_width_le_eps=sum(r["width"] <= eps for r in rows), count_U_below_J=sum(r["U"] < r["J"] for r in rows))
        _compare(summary["methods"][name], means, name)
    for name in METHODS[:-1]:
        for field in ("J", "U"):
            _compare(summary["paired_row_minus_comparator"][name][field], _paired(maps, name, field), f"{name}.{field}")
    for field in ("V_star", "L"):
        _same(summary["mean_"+field], mean(task[field] for task in tasks), field)
    _same(summary["fallback_tasks"], sum(x["methods"]["Row_replan"]["fallback_used"] for x in tasks), "Fallback count")


def _historical_geometry(seed):
    env = build_curved_3d_cave_env(seed=seed, gn=38)
    return _hash(_array_bytes(env.coords, "<f8"))


def verify(folder: Path, cache: Path | None = None, workers: int = 1):
    protocol = _read(folder / "protocol.json")
    summary = _read(folder / "summary.json")
    seeds = [int.from_bytes(hashlib.sha256(f"ACFQP/E2/row-replan/fresh-confirmation/v1/{i}".encode()).digest()[:4], "big")
             for i in range(8)]
    _require(protocol["seeds"] == seeds and protocol["tasks_per_seed"] == N_TASKS and
             protocol["steps_per_map"] == N_STEPS, "Frozen seed rule or panel population mismatch")
    _compare(protocol, {"gn": 38, "episode_len": 100, "goal_radius_nodes": 12, "avoid_states": None,
                        "acquisition_seed_offset": 300, "task_seed_offset": 600, "methods": sorted(METHODS)},
             "Stream configuration")
    parent = _read(DEVELOPMENT.with_name("protocol.json"))
    for field in ("delta_per_map", "eps", "max_degree_bound", "alpha0", "transition", "cost", "anchor", "improvement_steps"):
        _same(protocol[field], parent[field], field)
    _require(protocol["source_sha256"].items() >= parent["source_sha256"].items(), "Development source lock mismatch")
    _require(protocol["frozen_inputs"] == parent["frozen_inputs"], "Frozen input lock mismatch")
    phase3 = ROOT/"learned_portal_phase3"
    package_sha = _hash("".join(f"{p.name}:{_hash(p.read_bytes())}\n"
                                 for p in sorted(phase3.glob("*.py"))).encode())
    _require(package_sha == protocol["frozen_inputs"]["phase3_package_py_sha256"], "Environment source lock mismatch")
    for name, expected in protocol["source_sha256"].items():
        _require(_hash((ROOT/name).read_bytes()) == expected, f"Changed source: {name}")
    _require(_hash(DEVELOPMENT.read_bytes()) == protocol["development_summary_sha256"] == DEVELOPMENT_SHA,
             "Development comparison digest mismatch")
    _require(_hash(DEVELOPMENT.with_name("protocol.json").read_bytes()) == protocol["development_protocol_sha256"]
             == DEVELOPMENT_PROTOCOL_SHA,
             "Development protocol digest mismatch")
    psha, ssha = (_hash((folder/name).read_bytes()) for name in ("protocol.json", "summary.json"))
    _require(summary["protocol_sha256"] == psha, "Summary is bound to a different protocol")
    expected_files = {f"map_{s}.json" for s in seeds}
    _require(set(summary["map_file_sha256"]) == {f.name for f in folder.glob("map_*.json")} == expected_files,
             "Unexpected map or missing map file")
    for name, sha in summary["map_file_sha256"].items():
        _require(_hash((folder/name).read_bytes()) == sha, f"Map digest mismatch: {name}")
    results = run_map_parallel(partial(_audit_map, folder=folder, cache=cache), seeds, max_workers=workers)
    maps = [m for m, _, _, _ in results]
    absent = [m["seed"] for m in maps if not m["complete"]]
    issues = [issue for _, issues, _, _ in results for issue in issues]
    unique = all(len({m[k] for m in maps}) == 8 for k in (
        "geometry_sha256", "counts_sha256", "dataset_sha256", "task_roster_sha256"))
    historical = list(range(2000,2008)) + list(range(5000,5008))
    geometry_sha = run_map_parallel(_historical_geometry, historical, max_workers=workers)
    _require(not {m["geometry_sha256"] for m in maps}.intersection(geometry_sha), "Historical geometry repeated")
    valid = not issues and not absent and unique
    development = _read(DEVELOPMENT)["methods"]
    dev_fraction = 1 - development["Row_replan"]["J"]/development["Full_PAC"]["J"]
    positive = False
    saving = retention = paired = None
    if valid:
        _verify_summary(maps, summary, protocol["eps"])
        paired = _paired(maps, "Full_PAC", "J")
        positive = bool(paired["paired_map_t95"][1] < 0)
        tasks = [r for m in maps for r in m["tasks"]]
        saving = 1 - mean(r["methods"]["Row_replan"]["J"] for r in tasks)/mean(r["methods"]["Full_PAC"]["J"] for r in tasks)
        retention = saving/dev_fraction
    else:
        _require("methods" not in summary and "paired_row_minus_comparator" not in summary,
                 "Reported complete-case effect on a failed full roster")
    gate = {"status": "PASS" if valid and positive else "FAIL", "full_roster_valid": valid,
            "upper_ci_below_zero": positive, "development_relative_saving": dev_fraction,
            "holdout_relative_saving": saving, "fraction_of_development_saving": retention}
    _compare(summary["confirmation"], gate, "Confirmation gate")
    return {"valid": True, "scientific_gate": gate, "protocol_sha256": psha, "summary_sha256": ssha,
            "verifier_sha256": _hash(Path(__file__).read_bytes()), "maps_checked": len(maps),
            "tasks_checked": sum(len(m["tasks"]) for m in maps), "complete_task_failures": issues,
            "incomplete_maps": absent, "distinct_streams": unique, "primary_paired_J": paired,
            "historical_geometry_hashes_compared": len(geometry_sha), "historical_geometries_repeated": 0,
            "oracle_replay": cache is not None, "trajectories_rebuilt": len(maps) if cache else 0,
            "policy_hashes_replayed": sum(r[2] for r in results), "true_costs_replayed": sum(r[3] for r in results)}


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--output-dir", type=Path, required=True, help="Existing confirmation evidence directory")
    cli.add_argument("--policy-cache", type=Path, help="Replay datasets and true costs of all cached policies")
    cli.add_argument("--workers", type=int, choices=range(1,9), default=1)
    args = cli.parse_args()
    if not args.output_dir.is_dir():
        cli.error("The evidence directory must exist")
    try:
        receipt = verify(args.output_dir, args.policy_cache, args.workers)
    except (KeyError, OSError, TypeError, ValueError, ArithmeticError, RuntimeError) as error:
        receipt = {"valid": False, "scientific_gate": None, "error": str(error),
                   "verifier_sha256": _hash(Path(__file__).read_bytes())}
    with tempfile.NamedTemporaryFile(dir=args.output_dir, mode="w", delete=False) as stream:
        json.dump(receipt, stream, indent=2, allow_nan=False)
        tmp = Path(stream.name)
    tmp.replace(args.output_dir / "validation.json")
    print(json.dumps(receipt, allow_nan=False))
    raise SystemExit(0 if receipt["valid"] else 1)
