"""Freeze and run the first new-map confirmation of the two-step E2 planner."""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
import fcntl
from functools import partial
import hashlib
import json
import math
import os
from pathlib import Path
import time

import mpmath
from green_response import collect_runtime_metadata, enforce_single_thread_env, run_map_parallel
from .run_fixed_data_row_confidence_study import verify_all_baselines_untouched
from .run_row_replanning import ROOT, _sha, _write, summarize

DEVELOPMENT = ROOT / "retained_evidence/green_row_replan_e2_20261128"
DEV_PROTOCOL_SHA = "19d5ccbc0085316abd0ae2509f720fec004faa0013999214b9f83668cd9df6f9"
DEV_SUMMARY_SHA = "54f09f263853508aea822fe5a020da6d31361cc438827d913af71734391f02a5"
SEED_DOMAIN = "ACFQP/E2/row-replan/fresh-confirmation/v1/"
SEEDS = tuple(int.from_bytes(hashlib.sha256(f"{SEED_DOMAIN}{i}".encode("ascii")).digest()[:4], "big")
              for i in range(8))
METHOD_NAMES = {"CE", "Full_PAC", "Coarse_SPQL", "Row_replan"}


def _configuration(workers):
    if _sha(DEVELOPMENT / "protocol.json") != DEV_PROTOCOL_SHA or _sha(DEVELOPMENT / "summary.json") != DEV_SUMMARY_SHA:
        raise ValueError("Development reference changed")
    parent = json.loads((DEVELOPMENT / "protocol.json").read_bytes())
    for name, expected in parent["source_sha256"].items():
        if _sha(ROOT / name) != expected:
            raise ValueError(f"Frozen algorithm or evaluator changed: {name}")
    baseline = verify_all_baselines_untouched()
    if parent["frozen_inputs"] != baseline:
        raise ValueError("A frozen baseline changed")
    historical = {seed + offset for start in (2000, 5000) for seed in range(start, start+8)
                  for offset in (0, 300, 600)}
    streams = {seed + offset for seed in SEEDS for offset in (0, 300, 600)}
    if len(streams) != 24 or streams & historical:
        raise ValueError("Random stream overlap")
    source = dict(parent["source_sha256"])
    for path in (Path(__file__), Path(__file__).with_name("holdout_map.py")):
        source[str(path.relative_to(ROOT))] = _sha(path)
    return {
        "study": "E2 fixed two-step row-robust planner, first independent-map confirmation",
        "panel": "same curved eight-chamber cave generator, new maps, samplings and goals",
        "seed_rule": f"first 4 bytes of SHA256(ASCII('{SEED_DOMAIN}' + str(i))), big endian, i=0..7",
        "seeds": list(SEEDS), "acquisition_seed_offset": 300, "task_seed_offset": 600,
        "historical_map_seed_ranges": [[2000, 2007], [5000, 5007]], "gn": 38,
        "episode_len": 100, "goal_radius_nodes": 12, "avoid_states": None,
        **{k: parent[k] for k in ("tasks_per_seed", "steps_per_map", "delta_per_map", "eps",
                                  "max_degree_bound", "alpha0", "transition", "cost", "anchor", "improvement_steps")},
        "methods": sorted(METHOD_NAMES), "workers": workers, "mpmath_version": mpmath.__version__,
        "primary": "Mean Row_replan J minus Full_PAC J within each map, then equal weight over 8 maps.",
        "decision": "PASS if the full roster is valid and the upper endpoint of the two-sided 95% "
                    "paired t interval across 8 map means (df=7) is strictly below zero.",
        "validity": "24 tasks and all four policies per map, finite observations with L <= V_star <= J "
                    "(allow 1e-10 for the optimal solve) and J <= U; selected and anchor upper bounds "
                    "independently match the solver and selected U <= anchor U. Retain fallbacks and failures. "
                    "No seed replacements or complete-case averages.",
        "relative_saving": "1 - mean(Row_replan J)/mean(Full_PAC J). Retention divides that saving by the "
                           "observed development saving under the same formula. No minimum retention threshold.",
        "secondary": ["CE and Coarse_SPQL comparisons", "upper bound, same-event width and epsilon successes",
                      "fallbacks, paired task counts, construction, anchor, planning, certification and acquisition times"],
        "source_sha256": source, "frozen_inputs": baseline,
        "development_protocol_sha256": DEV_PROTOCOL_SHA, "development_summary_sha256": DEV_SUMMARY_SHA,
    }


def freeze(output, workers):
    if not 1 <= workers <= len(SEEDS):
        raise ValueError("workers must be in 1..8")
    enforce_single_thread_env(force=True)
    protocol = _configuration(workers)
    output.mkdir(parents=True, exist_ok=False)
    protocol.update(frozen_at_utc=datetime.now(timezone.utc).isoformat(), runtime=collect_runtime_metadata())
    _write(output / "protocol.json", protocol)
    print(f"Protocol frozen: {_sha(output / 'protocol.json')}.", flush=True)


def _valid_task(task):
    if task["errors"] or set(task["methods"]) != METHOD_NAMES:
        return False
    low, optimum = task["L"], task["V_star"]
    for record in task["methods"].values():
        cost, upper = record["J"], record["U"]
        if any(x is None or not math.isfinite(x) for x in (low, optimum, cost, upper)):
            return False
        if low > optimum or optimum > cost + 1e-10 or cost > upper:
            return False
    row = task["methods"]["Row_replan"]
    return row["selected_hi"] == row["U"] <= row["anchor_hi"] == task["methods"]["Full_PAC"]["U"]


def _finalize(output, protocol, maps, elapsed):
    valid = (set(m["seed"] for m in maps) == set(SEEDS) and len(maps) == len(SEEDS)
             and all(len({m[k] for m in maps}) == 8 for k in ("geometry_sha256", "dataset_sha256", "task_roster_sha256")))
    for m in maps:
        valid = valid and (m["complete"] and m["total_steps"] == protocol["steps_per_map"]
                           and m["acquisition_seed"] == m["seed"] + 300 and m["task_seed"] == m["seed"] + 600
                           and [r["task_index"] for r in m["tasks"]] == list(range(24))
                           and all(_valid_task(task) for task in m["tasks"]))
    reference = json.loads((DEVELOPMENT / "summary.json").read_bytes())["methods"]
    dev = 1 - reference["Row_replan"]["J"] / reference["Full_PAC"]["J"]
    summary = summarize(maps) if valid else {}
    holdout, positive = None, False
    if valid:
        methods = summary["methods"]
        holdout = 1 - methods["Row_replan"]["J"] / methods["Full_PAC"]["J"]
        positive = summary["paired_row_minus_comparator"]["Full_PAC"]["J"]["paired_map_t95"][1] < 0
    summary["confirmation"] = {
        "status": "PASS" if valid and positive else "FAIL", "full_roster_valid": bool(valid),
        "upper_ci_below_zero": bool(positive), "development_relative_saving": dev,
        "holdout_relative_saving": holdout, "fraction_of_development_saving": holdout/dev if valid else None,
    }
    summary["evaluation_wall_s"] = elapsed
    summary["map_file_sha256"] = {f"map_{seed}.json": _sha(output / f"map_{seed}.json") for seed in SEEDS}
    summary["protocol_sha256"] = _sha(output / "protocol.json")
    _write(output / "summary.json", summary)
    print(json.dumps(summary["confirmation"]), flush=True)
    return summary


def execute(output, cache):
    from .holdout_map import evaluate_map

    # The directory lock covers all map receipts and the terminal summary on retries.
    desc = os.open(output, os.O_RDONLY | os.O_DIRECTORY)
    try:
        fcntl.flock(desc, fcntl.LOCK_EX | fcntl.LOCK_NB)
        if (output / "summary.json").exists():
            raise FileExistsError("Completed holdout already exists")
        path = output / "protocol.json"
        digest = _sha(path)
        protocol = json.loads(path.read_bytes())
        expected = _configuration(protocol["workers"])
        if any(protocol.get(k) != v for k,v in expected.items()):
            raise ValueError("Frozen protocol does not match this execution")
        cache.mkdir(parents=True, exist_ok=True)
        missing = [seed for seed in SEEDS if not (output / f"map_{seed}.json").exists()]
        started = time.perf_counter()
        run_map_parallel(partial(evaluate_map, output=output, policy_cache=cache),
                         missing, max_workers=protocol["workers"])
        if _sha(path) != digest or expected != _configuration(protocol["workers"]):
            raise RuntimeError("Source, protocol or frozen baseline changed during execution")
        maps = [json.loads((output / f"map_{seed}.json").read_bytes()) for seed in SEEDS]
        return _finalize(output, protocol, maps, time.perf_counter()-started)
    finally:
        os.close(desc)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("action", choices=("freeze", "run"))
    cli.add_argument("--output-dir", type=Path, required=True)
    cli.add_argument("--workers", type=int, default=8, help="Map processes at freeze time")
    cli.add_argument("--policy-cache", type=Path, help="Intermediate CSR files for independent oracle replay")
    args = cli.parse_args()
    if args.action == "freeze":
        freeze(args.output_dir, args.workers)
    elif args.policy_cache is None:
        cli.error("run requires --policy-cache")
    else:
        execute(args.output_dir, args.policy_cache)
