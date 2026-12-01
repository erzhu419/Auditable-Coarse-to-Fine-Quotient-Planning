"""Bounded development experiment on the cost-versus-certificate tradeoff."""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
from fractions import Fraction
from functools import partial
import json
import math
from pathlib import Path
from statistics import mean, stdev
import time

from scipy.stats import t
from green_response import collect_runtime_metadata, enforce_single_thread_env, run_map_parallel
from .run_fixed_data_row_confidence_study import verify_all_baselines_untouched
from .run_row_replanning import ROOT, SEEDS, _sha, _write, prepare

DEVELOPMENT = ROOT / "retained_evidence/green_row_replan_e2_20261128"
DEV_SUMMARY_SHA = "54f09f263853508aea822fe5a020da6d31361cc438827d913af71734391f02a5"
DEV_PROTOCOL_SHA = "19d5ccbc0085316abd0ae2509f720fec004faa0013999214b9f83668cd9df6f9"
METHODS = ("CE", "Full_PAC", "Coarse_SPQL", "Row_replan", "Row4", "KeepAll", "KeepHalf")


def configuration(workers):
    if not 1 <= workers <= len(SEEDS):
        raise ValueError("workers must be in 1..8")
    if _sha(DEVELOPMENT/"protocol.json") != DEV_PROTOCOL_SHA or _sha(DEVELOPMENT/"summary.json") != DEV_SUMMARY_SHA:
        raise ValueError("Development reference changed")
    parent = json.loads((DEVELOPMENT/"protocol.json").read_bytes())
    prior = json.loads((DEVELOPMENT/"summary.json").read_bytes())
    sources = dict(parent["source_sha256"])
    for name, reference in {**sources, **{str((DEVELOPMENT/k).relative_to(ROOT)): v
                            for k, v in prior["map_file_sha256"].items()}}.items():
        if _sha(ROOT/name) != reference:
            raise ValueError(f"Frozen source or reference changed: {name}")
    if verify_all_baselines_untouched() != parent["frozen_inputs"]:
        raise ValueError("Frozen background sources changed")
    for path in (Path(__file__), Path(__file__).with_name("frontier_map.py"),
                 Path(__file__).with_name("upper_budget_policy.py"), Path(__file__).with_name("holdout_map.py")):
        sources[str(path.relative_to(ROOT))] = _sha(path)
    return {
        "study": "Development: CE occupancy mixtures at fixed certificate budgets",
        "seeds": list(SEEDS), "workers": workers, "tasks_per_seed": 24, "steps_per_map": 460000,
        "methods": list(METHODS), "panel": "Previously observed E2 maps and sampled trajectories",
        "frozen_two_step_method": "Run twice, starting with Full_PAC -> Row_replan -> Row4.",
        "controls": {"reference": "Row_replan", "extra_steps_only": "Row4",
                     "mixture_endpoints": ["Row4", "CE"]},
        "budget_spec": {"KeepAll": "U_Row_replan", "KeepHalf": "(U_Row_replan + U_Full_PAC)/2"},
        "primary": "KeepAll J minus Row_replan J. Two-sided paired t 95% interval on 8 map means, upper < 0.",
        "validity": "All 192 original tasks and seven policies finite. L <= V_star <= J (1e-10 oracle tolerance) "
                    "and J <= U. Check both per-task budgets, Row4 upper vs Row_replan, and original policy identities.",
        "selection": "Propose from a conditional-entropy-adjusted occupancy envelope, at most two direct "
                     "candidate certificate evaluations per budget. A 1/32 strict probe is allowed if no positive "
                     "weight is obtained from the envelope. Accept only an actual policy certified on the same "
                     "confidence table. Retain a feasible endpoint on failure. No oracle input in selection.",
        "secondary": ["J versus Row4 and CE", "fraction of Row_replan-to-CE true-cost gap closed",
                      "upper bound vs Row_replan and Full_PAC", "wall time charged per deployable arm", "width <= 0.15"],
        "development_summary_sha256": DEV_SUMMARY_SHA, "development_protocol_sha256": DEV_PROTOCOL_SHA,
        "reference_map_sha256": prior["map_file_sha256"], "source_sha256": sources,
        "frozen_inputs": parent["frozen_inputs"], "delta_per_map": parent["delta_per_map"], "eps": parent["eps"],
    }


def _paired(maps, method, control, key):
    diffs = [[r["methods"][method][key]-r["methods"][control][key] for r in m["tasks"]] for m in maps]
    centers = [mean(d) for d in diffs]
    effect = mean(centers)
    margin = float(t.ppf(.975, len(centers)-1)) * stdev(centers) / math.sqrt(len(centers))
    return dict(mean_difference=effect, paired_map_t95=[effect-margin, effect+margin], map_means=centers,
                maps_lower=sum(x<0 for x in centers), tasks_lower=sum(x<0 for m in diffs for x in m))


def _valid_task(r):
    m = r["methods"]
    if r["errors"] or set(m) != set(METHODS):
        return False
    for v in m.values():
        a = (r["L"], r["V_star"], v["J"], v["U"], v["deployment_ms"])
        if not all(x is not None and math.isfinite(x) for x in a):
            return False
        if r["L"] > r["V_star"] or r["V_star"] > v["J"] + 1e-10 or v["J"] > v["U"] or v["deployment_ms"] < 0:
            return False
    two, full = m["Row_replan"]["U"], m["Full_PAC"]["U"]
    return (m["Row4"]["U"] <= two <= full and m["KeepAll"]["U"] <= two
            and 2*Fraction(m["KeepHalf"]["U"]) <= Fraction(two)+Fraction(full))


def summarize_frontier(maps):
    valid = (len(maps) == 8 and [m["seed"] for m in maps] == list(SEEDS)
             and all(m["complete"] and m["total_steps"] == 460000
                     and [r["task_index"] for r in m["tasks"]] == list(range(24))
                     and all(_valid_task(r) for r in m["tasks"]) for m in maps))
    summary = {"decision": {"status": "FAIL", "valid_panel": bool(valid), "strict_map_ci_below_zero": False}}
    if not valid:
        return summary
    tasks = [r for m in maps for r in m["tasks"]]
    methods = {}
    for name in METHODS:
        methods[name] = {k: mean(r["methods"][name][k] for r in tasks)
                         for k in ("J","U","width","regret","upper_excess","deployment_ms")}
        methods[name]["count_width_le_eps"] = sum(r["methods"][name]["width"] <= .15 for r in tasks)
    summary["methods"] = methods
    arms = {}
    for name in ("Row4","KeepAll","KeepHalf"):
        entry = {}
        for comparator in ("Row_replan","Full_PAC","CE") + (("Row4",) if name != "Row4" else ()):
            for field in ("J","U"):
                entry[f"paired_{field}_vs_{comparator}"] = _paired(maps, name, comparator, field)
        gap = methods["Row_replan"]["J"]-methods["CE"]["J"]
        entry["fraction_of_remaining_CE_gap_closed"] = (methods["Row_replan"]["J"]-methods[name]["J"])/gap if gap else None
        if name != "Row4":
            arm = [r["methods"][name] for r in tasks]
            entry["mean_ce_weight"] = mean(x["ce_weight"] for x in arm)
            entry["positive_ce_weights"] = sum(x["ce_weight"] > 0 for x in arm)
            entry["fallback_tasks"] = sum(bool(x["fallback_used"]) for x in arm)
        arms[name] = entry
    summary["arms"] = arms
    passed = arms["KeepAll"]["paired_J_vs_Row_replan"]["paired_map_t95"][1] < 0
    summary["decision"].update(status="PASS" if passed else "FAIL", strict_map_ci_below_zero=passed)
    return summary


def run(output, cache, policy_cache, workers):
    from .frontier_map import evaluate_map

    enforce_single_thread_env(force=True)
    protocol = configuration(workers)
    output.mkdir(parents=True, exist_ok=False)
    _write(output/"protocol.json", {**protocol, "frozen_at_utc": datetime.now(timezone.utc).isoformat(),
                                    "runtime": collect_runtime_metadata()})
    digest = _sha(output/"protocol.json")
    print(f"Protocol frozen: {digest}", flush=True)
    if not cache.exists():
        prepare(cache, workers)
    start = time.perf_counter()
    run_map_parallel(partial(evaluate_map, cache=cache, output=output, policy_cache=policy_cache),
                     SEEDS, max_workers=workers)
    if digest != _sha(output/"protocol.json") or protocol != configuration(workers):
        raise RuntimeError("Study configuration changed during evaluation")
    maps = [json.loads((output/f"map_{seed}.json").read_bytes()) for seed in SEEDS]
    summary = summarize_frontier(maps)
    summary.update(protocol_sha256=digest, evaluation_wall_s=time.perf_counter()-start,
                   map_file_sha256={f"map_{s}.json": _sha(output/f"map_{s}.json") for s in SEEDS})
    _write(output/"summary.json", summary)
    print(json.dumps(summary["decision"]), flush=True)
    return summary


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--output-dir", type=Path, required=True)
    cli.add_argument("--data-cache", type=Path, required=True, help="Frozen E2 trajectory and baseline cache; rebuild if absent")
    cli.add_argument("--policy-cache", type=Path, required=True, help="Retain the deployed CSR objects for verification")
    cli.add_argument("--workers", type=int, default=8)
    args = cli.parse_args()
    run(args.output_dir, args.data_cache, args.policy_cache, args.workers)
