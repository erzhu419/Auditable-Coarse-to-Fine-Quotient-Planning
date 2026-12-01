"""Verify paired two-step versus four-step occupancy mixtures at the same half budget."""
from __future__ import annotations

import argparse
from fractions import Fraction
from functools import partial
import json
import math
from pathlib import Path
from statistics import mean

import numpy as np
from scipy import sparse

from green_response import enforce_single_thread_env, run_map_parallel
from learned_portal_phase3.spql_core import build_curved_3d_cave_env, sample_unseen_goal_tasks
from .row_kl_certificates import build_row_kl_confidence_table, evaluate_row_kl_policy_upper_bound
from .run_fixed_data_row_confidence_study import same_event_value_lower_bound
from .run_row_replanning import _load_dataset, _write
from .verify_frontier import (
    SEEDS, _check_mix, _check_proposals, _conditional_negative_entropy, _edge_flows, _paired,
)
from .verify_holdout_replanning import (
    ROOT, _array_bytes, _compare, _csr_hash, _finite, _hash, _read, _require, _same,
)

FRONTIER = ROOT / "retained_evidence/green_row_frontier_dev_20261128"
REFERENCE = {
    "protocol.json": "4511c83fbe93d6523fa85e95f326d1bc62b30280e478782b03c1085c0f97d77a",
    "summary.json": "41665fa6bcb90c1b7ef6d07b431ba0c3bb8d5e9497825a639c05e20c5a30687d",
    "validation.json": "7f5c1264e2f2ec5530f94b276bf433f1209fdf15709cec8dc04604b5db3851cd",
}
METHODS = ("Row_replan", "Row4", "CE", "Full_PAC", "KeepHalf", "Row2KeepHalf")
ANCHORS = {"KeepHalf": "Row4", "Row2KeepHalf": "Row_replan"}


def _check_costs(methods, prior, init, charged_ce):
    for key in ("CE", "Full_PAC", "Row_replan"):
        _same(methods[key]["deployment_ms"], prior[key]["deployment_ms"], f"Frozen cost {key}")
    r2, r4 = (methods[k] for k in ("Row_replan", "Row4"))
    _require(_finite(r4["query_ms"]) and r4["query_ms"] >= 0, "Invalid extra two-step time")
    _same(r4["deployment_ms"], r2["deployment_ms"]+r4["query_ms"], "Standalone Row4 cost")
    ce_increment = init["CE"]/24 + prior["CE"]["query_ms"] + prior["CE"]["post_eval_ms"]
    _same(charged_ce, ce_increment, "Shared CE endpoint")
    for name, anchor in ANCHORS.items():
        arm = methods[name]
        for key in ("query_ms", "shared_ms", "arm_ms", "certificate_ms"):
            _require(_finite(arm[key]) and arm[key] >= 0, f"{name} invalid timing {key}")
        _same(arm["query_ms"], arm["shared_ms"]+arm["arm_ms"], f"{name} planning time")
        _same(arm["deployment_ms"], methods[anchor]["deployment_ms"]+ce_increment+arm["query_ms"],
              f"{name} end-to-end accounting")


def _check_budget(arm, row2, full):
    cap = (Fraction(row2)+Fraction(full))/2
    upper = arm["U"]
    # The solver's binary cap is the greatest representable value no higher
    # than the exact midpoint of the two certified upper endpoints.
    budget = arm["cap"]
    _require(Fraction(budget) <= cap < Fraction(math.nextafter(budget, math.inf)), "Half cap changed")
    _require(upper == arm["selected_u"] and Fraction(upper) <= cap and upper <= budget, "Uncertified half budget")
    w = arm["ce_weight"]
    _require(_finite(w) and 0 <= w <= 1 and arm["fallback_used"] == (w == 0), "Invalid delivered weight")


def _map(seed, output, data_cache, reference_policy_cache, policy_cache, old_digests):
    filename = f"map_{seed}.json"
    m = _read(output/filename)
    old_file = FRONTIER/filename
    _require(_hash(old_file.read_bytes()) == old_digests[filename] == m["reference_sha256"], "Reference map changed")
    old = _read(old_file)
    for key in ("seed", "counts_sha256", "dataset_sha256", "archive_sha256", "acquisition_ms", "init_ms",
                "n_states", "observed_visits", "observed_transitions", "table_build_ms"):
        _require(m[key] == old[key], f"Frozen map field changed: {key}")
    ds = _load_dataset(data_cache/str(seed), old)
    env = build_curved_3d_cave_env(seed=seed, gn=38)
    tasks = sample_unseen_goal_tasks(env, n_tasks=24, seed=seed+600, goal_radius_nodes=12, avoid_states=None)
    _require(seed == m["seed"] and len(tasks) == len(old["tasks"]) == len(m["tasks"]) == 24, "Wrong map roster")
    _require(ds.n_states == env.n_states and ds.total_steps == ds.visit_counts.sum() ==
             ds.trans_counts.sum() == m["total_steps"] == 460000, "Wrong dataset size")
    table = build_row_kl_confidence_table(ds, delta=.05, alpha0=.5, max_degree_bound=8,
                                          intersect_clopper_pearson=True, cost_bound_mode="continuous_kt")
    counts = {"policies": 0, "true_costs": 0, "mixture_uppers": 0, "interior_mixtures": 0}
    max_flow_error = max_cost_error = 0.
    issues = []
    for i, ((start, goal), record, previous) in enumerate(zip(tasks, m["tasks"], old["tasks"])):
        label = f"{seed}/{i}"
        goal_hash = _hash(_array_bytes(goal, "u1"))
        _require(record["task_index"] == previous["task_index"] == i and record["start"] == previous["start"] == start
                 and record["goal_sha256"] == previous["goal_sha256"] == goal_hash
                 and record["goal_sha1"] == previous["goal_sha1"], f"{label}: roster changed")
        _require(set(record["methods"]) == set(METHODS), f"{label}: missing arm")
        order = ["KeepHalf", "Row2KeepHalf"] if (seed+i) % 2 == 0 else ["Row2KeepHalf", "KeepHalf"]
        _require(record["mixture_order"] == order, f"{label}: counterbalanced timing order changed")
        if record["errors"] or not m["complete"]:
            issues.append({"map": seed, "task": i, "reasons": record["errors"] or ["incomplete map"]})
            continue
        low = same_event_value_lower_bound(table, goal, start, ds.lam)
        v = float(env.true_desirability_and_value(goal)[1][start])
        _same(record["L"], low, f"{label} lower")
        _same(record["V_star"], v, f"{label} optimum")
        _same(previous["L"], low, f"{label} frozen lower")
        _same(previous["V_star"], v, f"{label} frozen optimum")
        methods, prior = record["methods"], previous["methods"]
        _check_costs(methods, prior, m["init_ms"], record["ce_increment_ms"])
        _require(methods["Row4"]["U"] <= methods["Row_replan"]["U"] <= methods["Full_PAC"]["U"],
                 f"{label} invalid robust endpoint order")
        policies = {}
        for name in METHODS:
            entry = methods[name]
            stub = Path(str(seed))/f"{i}_{name}.npz"
            p = sparse.load_npz((policy_cache if name in ANCHORS else reference_policy_cache)/stub)
            policies[name] = p
            _require(_csr_hash(p) == entry["policy_sha256"], f"{label}/{name}: policy differs")
            counts["policies"] += 1
            j = float(env.evaluate_deployed_policy_true_cost(p, goal, 0., start))
            _same(entry["J"], j, f"{label}/{name} true cost")
            counts["true_costs"] += 1
            u = entry["U"]
            _require(_finite(u) and low <= v <= j+1e-10 and j <= u and _finite(entry["deployment_ms"])
                     and entry["deployment_ms"] >= 0, f"{label}/{name} invalid cost or certificate")
            width = float(np.nextafter(u-low, np.inf)) if u > low else 0.
            _require(entry["width"] == width, f"{label}/{name} wrong outward width")
            _same(entry["regret"], j-v, f"{label}/{name} regret")
            if name in prior:
                _require(entry["policy_sha256"] == prior[name]["policy_sha256"] and u == prior[name]["U"],
                         f"{label}/{name} frozen policy or certificate changed")
                _same(j, prior[name]["J"], f"{label}/{name} frozen true cost")
            if name == "KeepHalf":
                for key in ("attempts", "ce_weight", "cap"):
                    _require(entry[key] == prior[name][key], f"{label}/{name} four-step replay differs: {key}")
            if name == "Row4":
                for key in ("anchor_hi", "selected_hi", "candidate_uppers", "certificate_evaluations"):
                    _require(entry[key] == prior[name][key], f"{label}/{name} four-step replan differs: {key}")
            if name in ANCHORS:
                certified, _ = evaluate_row_kl_policy_upper_bound(table, p, goal, 0., start, ds.lam,
                                                                  outward_higham_certify=True)
                _require(u == certified, f"{label}/{name} deployed policy U differs")
                counts["mixture_uppers"] += 1
        endpoints = {}
        for name, anchor in ANCHORS.items():
            arm = methods[name]
            _check_budget(arm, methods["Row_replan"]["U"], methods["Full_PAC"]["U"])
            _check_proposals(arm, methods[anchor]["U"], methods["CE"]["U"])
            w = arm["ce_weight"]
            if w in (0, 1):
                source = "CE" if w else anchor
                _require(arm["policy_sha256"] == methods[source]["policy_sha256"], f"{label}/{name} endpoint changed")
                continue
            for end in (anchor, "CE"):
                if end not in endpoints:
                    d, x = _edge_flows(policies[end], goal, start)
                    endpoints[end] = (d, x, _conditional_negative_entropy(x, d), methods[end]["J"])
            f, c = _check_mix(arm, policies[name], [endpoints[anchor], endpoints["CE"]], w, start, ds.lam)
            max_flow_error = max(max_flow_error, f)
            max_cost_error = max(max_cost_error, c)
            counts["interior_mixtures"] += 1
    return m, issues, counts, max_flow_error, max_cost_error


def _verify_means(maps, summary):
    means = {}
    for name in METHODS:
        rows = [r["methods"][name] for m in maps for r in m["tasks"]]
        means[name] = {k: mean(r[k] for r in rows) for k in ("J", "U", "deployment_ms")}
        means[name]["count_width_le_eps"] = sum(r["width"] <= .15 for r in rows)
        _compare(summary["methods"][name], means[name], f"{name} means")
    row2, direct, four, ce = (means[k] for k in ("Row_replan", "Row2KeepHalf", "KeepHalf", "CE"))
    gain_new = row2["J"] - direct["J"]
    gain_old = row2["J"] - four["J"]
    time_saved = four["deployment_ms"] - direct["deployment_ms"]
    def ratio(a, b):
        return a/b if b else None
    effects = dict(
        mean_gain_row2mix=gain_new, mean_gain_row4mix=gain_old, gain_retention=ratio(gain_new, gain_old),
        ce_gap_closed=ratio(gain_new, row2["J"]-ce["J"]), time_saved_ms=time_saved,
        time_saved_fraction=ratio(time_saved, four["deployment_ms"]),
        time_speedup=ratio(four["deployment_ms"], direct["deployment_ms"]),
        paired_J_new_minus_original=_paired(maps, "Row2KeepHalf", "Row_replan", "J"),
        paired_J_new_minus_four_mix=_paired(maps, "Row2KeepHalf", "KeepHalf", "J"),
        paired_ms_new_minus_four_mix=_paired(maps, "Row2KeepHalf", "KeepHalf", "deployment_ms"),
    )
    _compare(summary["effects"], effects, "Paired effects")
    return effects


def verify(output, data_cache, reference_policy_cache, policy_cache, workers):
    plan_path = output/"protocol.json"
    plan = _read(plan_path)
    summary = _read(output/"summary.json")
    _require(summary["protocol_sha256"] == _hash(plan_path.read_bytes()), "Protocol digest mismatch")
    _require(plan["seeds"] == list(SEEDS) and plan["steps_per_map"] == 460000 and plan["tasks_per_seed"] == 24
             and set(plan["methods"]) == set(METHODS), "Incorrect roster or observation budget")
    _require(plan["budget_spec"] == "(U_Row_replan + U_Full_PAC)/2" and plan["mixture_endpoints"] ==
             {k: [v, "CE"] for k, v in ANCHORS.items()}, "Incorrect half-budget or anchor identity")
    _require(plan["reference_sha256"] == REFERENCE, "Changed reference binding")
    for file, digest in REFERENCE.items():
        _require(_hash((FRONTIER/file).read_bytes()) == digest, f"Original frontier changed: {file}")
    parent = _read(FRONTIER/"protocol.json")
    for key in ("frozen_inputs", "eps", "delta_per_map"):
        _require(plan[key] == parent[key], f"Changed inherited protocol field: {key}")
    _require(plan["source_sha256"].items() >= parent["source_sha256"].items(), "Missing inherited source identity")
    for file, digest in plan["source_sha256"].items():
        _require(_hash((ROOT/file).read_bytes()) == digest, f"Changed experiment source: {file}")
    old_digests = _read(FRONTIER/"summary.json")["map_file_sha256"]
    _require(plan["reference_map_sha256"] == old_digests, "Previous panel hash mismatch")
    names = {f"map_{seed}.json" for seed in SEEDS}
    _require(names == set(summary["map_file_sha256"]) == {p.name for p in output.glob("map_*.json")}, "Incomplete panel")
    for name, digest in summary["map_file_sha256"].items():
        _require(_hash((output/name).read_bytes()) == digest, f"Changed new evidence: {name}")
    results = run_map_parallel(partial(_map, output=output, data_cache=data_cache, policy_cache=policy_cache,
                               reference_policy_cache=reference_policy_cache, old_digests=old_digests), SEEDS, max_workers=workers)
    issues = [issue for _, problems, *_ in results for issue in problems]
    _compare(summary["decision"], {"valid_panel": not issues}, "Panel integrity")
    if issues:
        _require("effects" not in summary and "methods" not in summary, "Incomplete cases reported as a full panel")
        effects = {}
    else:
        effects = _verify_means([r[0] for r in results], summary)
    return dict(valid=True, maps=len(results), tasks=sum(len(r[0]["tasks"]) for r in results),
                replayed={k: sum(r[2][k] for r in results) for k in results[0][2]}, decision=summary["decision"],
                failed_tasks=issues, effects=effects, maximum_occupancy_weighted_policy_L1_error=max(r[3] for r in results),
                maximum_absolute_true_cost_entropy_identity_error=max(r[4] for r in results),
                protocol_sha256=summary["protocol_sha256"], summary_sha256=_hash((output/"summary.json").read_bytes()),
                verifier_sha256=_hash(Path(__file__).read_bytes()))


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--output-dir", required=True, type=Path)
    cli.add_argument("--data-cache", required=True, type=Path)
    cli.add_argument("--reference-policy-cache", required=True, type=Path)
    cli.add_argument("--policy-cache", required=True, type=Path)
    cli.add_argument("--workers", type=int, choices=range(1, 9), default=1)
    args = cli.parse_args()
    enforce_single_thread_env(force=True)
    try:
        receipt = verify(args.output_dir, args.data_cache, args.reference_policy_cache, args.policy_cache, args.workers)
    except (KeyError, IndexError, OSError, ValueError, RuntimeError, ArithmeticError, TypeError) as exc:
        receipt = dict(valid=False, error=str(exc), verifier_sha256=_hash(Path(__file__).read_bytes()))
    _write(args.output_dir/"validation.json", receipt)
    print(json.dumps({k: receipt[k] for k in ("valid", "error", "decision", "replayed") if k in receipt}), flush=True)
    raise SystemExit(0 if receipt["valid"] else 1)
