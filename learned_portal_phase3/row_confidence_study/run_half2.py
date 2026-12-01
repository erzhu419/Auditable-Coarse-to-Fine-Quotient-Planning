"""Paired endpoint ablation on the eight original development maps."""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
from fractions import Fraction
from functools import partial
import json
import math
from pathlib import Path
from statistics import mean
from time import perf_counter

from green_response import collect_runtime_metadata, enforce_single_thread_env, run_map_parallel
from .run_frontier import _paired
from .run_fixed_data_row_confidence_study import verify_all_baselines_untouched
from .run_row_replanning import ROOT, SEEDS, _sha, _write

REFERENCE = ROOT / "retained_evidence/green_row_frontier_dev_20261128"
REFERENCE_SHA = {
    "protocol.json": "4511c83fbe93d6523fa85e95f326d1bc62b30280e478782b03c1085c0f97d77a",
    "summary.json": "41665fa6bcb90c1b7ef6d07b431ba0c3bb8d5e9497825a639c05e20c5a30687d",
    "validation.json": "7f5c1264e2f2ec5530f94b276bf433f1209fdf15709cec8dc04604b5db3851cd",
}
METHODS = ("Row_replan", "Row4", "CE", "Full_PAC", "KeepHalf", "Row2KeepHalf")
ARMS = ("Row2KeepHalf", "KeepHalf")


def configuration(workers):
    if not 1 <= workers <= len(SEEDS):
        raise ValueError("workers must be in 1..8")
    for name, expected in REFERENCE_SHA.items():
        if _sha(REFERENCE / name) != expected:
            raise ValueError(f"Changed frontier evidence: {name}")
    parent = json.loads((REFERENCE / "protocol.json").read_bytes())
    summary = json.loads((REFERENCE / "summary.json").read_bytes())
    validation = json.loads((REFERENCE / "validation.json").read_bytes())
    if (not validation["valid"] or not validation["decision"]["valid_panel"]
            or validation["summary_sha256"] != REFERENCE_SHA["summary.json"]):
        raise ValueError("Unverified four-step reference")
    if verify_all_baselines_untouched() != parent["frozen_inputs"]:
        raise ValueError("Frozen baseline sources changed")
    sources = dict(parent["source_sha256"])
    for name, expected in sources.items():
        if _sha(ROOT / name) != expected:
            raise ValueError(f"Changed frozen source: {name}")
    for name, expected in summary["map_file_sha256"].items():
        if _sha(REFERENCE / name) != expected:
            raise ValueError(f"Changed reference map: {name}")
    for name in ("run_half2.py", "half2_map.py"):
        path = Path(__file__).with_name(name)
        sources[str(path.relative_to(ROOT))] = _sha(path)
    return {
        "study": "Two- versus four-step endpoint under the same half-retention budget",
        "seeds": list(SEEDS), "workers": workers, "tasks_per_seed": 24, "steps_per_map": 460000,
        "methods": list(METHODS), "reference_sha256": REFERENCE_SHA,
        "reference_map_sha256": summary["map_file_sha256"], "source_sha256": sources,
        "frozen_inputs": parent["frozen_inputs"], "eps": parent["eps"], "delta_per_map": parent["delta_per_map"],
        "mixture_endpoints": {"KeepHalf": ["Row4", "CE"], "Row2KeepHalf": ["Row_replan", "CE"]},
        "budget_spec": "(U_Row_replan + U_Full_PAC)/2",
        "selection": "Both half-only arms use the previous conditional-entropy envelope and at most two "
                     "outward certificate evaluations. Score true J after choosing both policies.",
        "pairing": "Same original counts, endpoints, goals, starts, confidence table and half budget. "
                   "The four-step mixed policy must match the previous delivery on each task.",
        "timing": "Charge the same frozen Row2 deployment and CE endpoint cost to both arms. Retime the "
                  "two additional robust updates and both half-only selectors. Alternate selector order. "
                  "Exclude shared data acquisition, policy file I/O and post-selection oracle/audit replay.",
        "estimands": {
            "gain_retention": "(mean J(Row_replan) - mean J(Row2KeepHalf)) / "
                              "(mean J(Row_replan) - mean J(KeepHalf))",
            "time_saved_fraction": "1 - mean charged time(Row2KeepHalf) / mean charged time(KeepHalf)",
            "time_speedup": "mean charged time(KeepHalf) / mean charged time(Row2KeepHalf)",
            "ce_gap_closed": "(mean J(Row_replan) - mean J(Row2KeepHalf)) / (mean J(Row_replan) - mean J(CE))",
            "paired_differences": "Two-sided 95% paired t intervals across eight equally weighted map means.",
        },
        "validity": "Complete 8x24 roster; same per-task cap for both arms. Report descriptive retention "
                    "and paired effects on this development panel without a new promotion threshold.",
    }


def _valid_task(task):
    methods = task["methods"]
    if task["errors"] or set(methods) != set(METHODS):
        return False
    for arm in methods.values():
        values = (task["L"], task["V_star"], arm["J"], arm["U"], arm["width"], arm["deployment_ms"])
        if any(v is None or not math.isfinite(v) for v in values):
            return False
        if (not task["L"] <= task["V_star"] <= arm["J"]+1e-10 or arm["J"] > arm["U"]
                or arm["width"] < 0 or arm["deployment_ms"] <= 0):
            return False
    two, full = methods["Row_replan"]["U"], methods["Full_PAC"]["U"]
    exact_cap = (Fraction(two) + Fraction(full)) / 2
    cap = methods["KeepHalf"]["cap"]
    return (two <= full and cap == methods["Row2KeepHalf"]["cap"] and math.isfinite(cap)
            and cap <= exact_cap < math.nextafter(cap, math.inf)
            and all(methods[name]["U"] <= cap for name in ARMS))


def summarize(maps):
    valid = ([m["seed"] for m in maps] == list(SEEDS)
             and all(m["complete"] and m["total_steps"] == 460000
                     and [r["task_index"] for r in m["tasks"]] == list(range(24))
                     and all(_valid_task(r) for r in m["tasks"]) for m in maps))
    summary = {"decision": {"valid_panel": valid}}
    if not valid:
        return summary
    tasks = [r for m in maps for r in m["tasks"]]
    methods = {}
    for name in METHODS:
        records = [r["methods"][name] for r in tasks]
        methods[name] = {key: mean(rec[key] for rec in records) for key in ("J", "U", "deployment_ms")}
        methods[name]["count_width_le_eps"] = sum(rec["width"] <= .15 for rec in records)
    short, long = (methods[name] for name in ARMS)
    row2 = methods["Row_replan"]["J"]
    gains = [row2 - arm["J"] for arm in (short, long)]
    ce_gap = row2 - methods["CE"]["J"]
    time_saved = long["deployment_ms"] - short["deployment_ms"]
    effects = {
        "mean_gain_row2mix": gains[0], "mean_gain_row4mix": gains[1],
        "gain_retention": gains[0]/gains[1] if gains[1] else None,
        "ce_gap_closed": gains[0]/ce_gap if ce_gap else None,
        "time_saved_ms": time_saved, "time_saved_fraction": time_saved/long["deployment_ms"],
        "time_speedup": long["deployment_ms"]/short["deployment_ms"],
        "paired_J_new_minus_original": _paired(maps, ARMS[0], "Row_replan", "J"),
        "paired_J_new_minus_four_mix": _paired(maps, *ARMS, "J"),
        "paired_ms_new_minus_four_mix": _paired(maps, *ARMS, "deployment_ms"),
    }
    summary.update(methods=methods, effects=effects)
    return summary


def run(output, cache, reference_policy_cache, policy_cache, workers):
    from .half2_map import evaluate_map

    enforce_single_thread_env(force=True)
    protocol = configuration(workers)
    if not all((cache / str(s) / "prepared.json").is_file() and
               (reference_policy_cache / str(s) / "0_Row_replan.npz").is_file() for s in SEEDS):
        raise ValueError("Supply the existing development data cache and frontier policies")
    if policy_cache.resolve() in (cache.resolve(), reference_policy_cache.resolve(), output.resolve()):
        raise ValueError("Use a separate directory for new mixed policies")
    output.mkdir(parents=True, exist_ok=False)
    policy_cache.mkdir(parents=True, exist_ok=False)
    _write(output / "protocol.json", {**protocol, "frozen_at_utc": datetime.now(timezone.utc).isoformat(),
                                      "runtime": collect_runtime_metadata(workers)})
    digest = _sha(output / "protocol.json")
    print(f"Frozen protocol {digest}", flush=True)
    start = perf_counter()
    maps = run_map_parallel(partial(evaluate_map, cache=cache, output=output,
                                    reference_policy_cache=reference_policy_cache, policy_cache=policy_cache),
                            SEEDS, max_workers=workers)
    if digest != _sha(output / "protocol.json") or configuration(workers) != protocol:
        raise ValueError("Changed protocol, reference or sources")
    summary = summarize(maps)
    summary.update(protocol_sha256=digest, evaluation_wall_s=perf_counter()-start,
                   map_file_sha256={f"map_{s}.json": _sha(output/f"map_{s}.json") for s in SEEDS})
    _write(output / "summary.json", summary)
    print(json.dumps(summary["decision"]), flush=True)
    return summary


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    for option in ("output-dir", "data-cache", "reference-policy-cache", "policy-cache"):
        cli.add_argument(f"--{option}", type=Path, required=True)
    cli.add_argument("--workers", type=int, choices=range(1, 9), default=8)
    args = cli.parse_args()
    run(args.output_dir, args.data_cache, args.reference_policy_cache, args.policy_cache, args.workers)
