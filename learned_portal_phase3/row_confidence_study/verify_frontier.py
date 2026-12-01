"""Verify the E2 development frontier using the delivered policies and frozen measurements."""
from __future__ import annotations

import argparse
from fractions import Fraction
from functools import partial
import json
import math
from pathlib import Path
from statistics import mean, stdev

import numpy as np
from scipy import sparse
from scipy.sparse import csgraph, linalg
from scipy.special import xlogy
from scipy.stats import t

from green_response import run_map_parallel
from learned_portal_phase3.spql_core import build_curved_3d_cave_env, sample_unseen_goal_tasks
from .row_kl_certificates import build_row_kl_confidence_table, evaluate_row_kl_policy_upper_bound
from .run_fixed_data_row_confidence_study import same_event_value_lower_bound
from .run_row_replanning import _load_dataset, _write
from .verify_holdout_replanning import (
    DEVELOPMENT, DEVELOPMENT_SHA, DEVELOPMENT_PROTOCOL_SHA, ROOT, _array_bytes, _compare,
    _csr_hash, _finite, _hash, _read, _require, _same,
)

SEEDS = tuple(range(5000, 5008))
BASE = ("CE", "Full_PAC", "Coarse_SPQL", "Row_replan")
ARMS = ("KeepAll", "KeepHalf")
METHODS = (*BASE, "Row4", *ARMS)


def _normal_rows(policy):
    p = policy.tocsr(copy=True)
    p.sum_duplicates()
    p.eliminate_zeros()
    totals = np.asarray(p.sum(axis=1)).ravel()
    rows = np.repeat(np.arange(p.shape[0]), np.diff(p.indptr))
    p.data /= totals[rows]
    return p


def _edge_flows(policy, goal, start):
    """Independently solve (I-Q.T)d=e_s on the reachable exterior states."""
    p = _normal_rows(policy)
    ext = np.flatnonzero(~goal)
    origin = np.searchsorted(ext, start)
    q = p[:, ext].tocsr()
    active = np.sort(csgraph.breadth_first_order(q, origin, directed=True, return_predecessors=False))
    qq = q[active, :][:, active].tocsc()
    rhs = (active == origin).astype(float)
    visits = linalg.spsolve(sparse.eye(len(active), format="csc") - qq.T.tocsc(), rhs)
    _require(np.all(np.isfinite(visits)) and visits.min() >= -1e-9, "Indeterminate occupancy in replay")
    d = np.zeros(len(ext))
    d[active] = np.maximum(visits, 0.)
    flow = p.multiply(d[:, None]).tocsr()
    _require(abs(float(flow[:, goal].sum()) - 1.) < 1e-7, "Goal-flow balance failed")
    return d, flow


def _conditional_negative_entropy(flow, visits):
    return float(xlogy(flow.data, flow.data).sum() - xlogy(visits, visits).sum())


def _check_mix(arm, pi, endpoints, weight, start, lam):
    """A flow mixture subtracts an entropy gain from the chord in true cost."""
    left, right = endpoints
    d0, x0, h0, j0 = left
    d1, x1, h1, j1 = right
    d = (1-weight)*d0 + weight*d1
    x = ((1-weight)*x0 + weight*x1).tocsr()
    x.eliminate_zeros()
    deployed_flow = _normal_rows(pi).multiply(d[:, None]).tocsr()
    flow_error = float(np.abs((deployed_flow-x).data).sum()/max(1., d.sum()))
    _require(flow_error < 1e-8, f"Wrong occupancy line on task starting at {start}: {flow_error}")
    bonus = lam*((1-weight)*h0 + weight*h1 - _conditional_negative_entropy(x, d))
    cost_error = abs(arm["J"] - ((1-weight)*j0 + weight*j1 - bonus))
    _require(bonus >= -1e-8 and cost_error <= 1e-7 * max(1., arm["J"]),
             f"True KL cost/entropy identity failed: {cost_error}")
    matching = [a for a in arm["attempts"] if a["ce_share"] == weight]
    if 0 < weight < 1:
        _require(len(matching) == 1, "Delivered weight missing from proposal ledger")
        _require(abs(matching[0]["js_bonus"]-bonus) < 1e-7*max(1.,abs(bonus)),
                 "Proposal entropy gain mismatch")
    return flow_error, cost_error


def _check_proposals(record, row_upper, ce_upper):
    """Check choice against all attempted weights, including rejected proposals."""
    attempts = record["attempts"]
    _require(0 <= len(attempts) == record["certificate_evaluations"] <= 2, "Wrong proposal budget")
    if not attempts and ce_upper <= record["cap"]:
        _require(record["ce_weight"] == 1 and record["selected_u"] == ce_upper, "Expected direct CE endpoint")
        return
    chosen_weight, chosen_upper = 0., row_upper
    for proposal in attempts:
        weight = proposal["ce_share"]
        _require(chosen_weight < weight <= 1 and _finite(proposal["js_bonus"]), "Invalid proposal history")
        envelope = (1-weight)*row_upper + weight*ce_upper - proposal["js_bonus"]
        _same(proposal["envelope"], envelope, "Candidate envelope")
        if _finite(proposal["upper"]) and proposal["upper"] <= record["cap"]:
            chosen_weight, chosen_upper = weight, proposal["upper"]
    _require(record["ce_weight"] == chosen_weight and record["selected_u"] == chosen_upper,
             "Delivered weight differs from the largest accepted proposal")


def _check_time(task, map_data):
    methods = task["methods"]
    n = len(map_data["tasks"])
    init = map_data["init_ms"]
    shared_table = map_data["table_build_ms"]/n
    for name in ("CE", "Full_PAC", "Coarse_SPQL"):
        row = methods[name]
        _same(row["deployment_ms"], init[name]/n + row["query_ms"] + row["post_eval_ms"] + shared_table, "Baseline cost")
    r2, r4 = methods["Row_replan"], methods["Row4"]
    _same(r2["deployment_ms"], init["Full_PAC"]/n + methods["Full_PAC"]["query_ms"] + shared_table + r2["query_ms"], "Row2 cost")
    _same(r4["deployment_ms"], r2["deployment_ms"] + r4["query_ms"], "Row4 cost")
    ce_endpoint = init["CE"]/n + methods["CE"]["query_ms"] + methods["CE"]["post_eval_ms"]
    for name in ARMS:
        arm = methods[name]
        _same(arm["query_ms"], arm["shared_ms"] + arm["arm_ms"], f"{name} added planning")
        _same(arm["deployment_ms"], r4["deployment_ms"] + ce_endpoint + arm["query_ms"], f"{name} deployment")


def _map(seed, folder, data_cache, policy_cache, reference_hash):
    path = folder / f"map_{seed}.json"
    m = _read(path)
    old_path = DEVELOPMENT.parent / path.name
    _require(_hash(old_path.read_bytes()) == reference_hash[path.name] == m["reference_sha256"], "Changed development map")
    old = _read(old_path)
    _require(m["seed"] == old["seed"] == seed and len(m["tasks"]) == len(old["tasks"]) == 24, "Unpaired map")
    source = data_cache / str(seed)
    dataset = _load_dataset(source, old)
    for key in ("dataset_sha256", "counts_sha256", "archive_sha256", "acquisition_ms", "init_ms"):
        _require(m[key] == old[key], f"Changed acquisition: {seed}/{key}")
    _require(dataset.total_steps == m["total_steps"] == m["observed_visits"] == m["observed_transitions"]
             == dataset.visit_counts.sum() == dataset.trans_counts.sum() == 460000, "Wrong sampling budget")
    env = build_curved_3d_cave_env(seed=seed, gn=38)
    tasks = sample_unseen_goal_tasks(env, n_tasks=24, seed=seed+600, goal_radius_nodes=12, avoid_states=None)
    _require(len(tasks) == 24, f"Map {seed} generated incomplete tasks")
    table = build_row_kl_confidence_table(dataset, delta=.05, alpha0=.5, max_degree_bound=8,
                                          intersect_clopper_pearson=True, cost_bound_mode="continuous_kt")
    counts = {"policies": 0, "costs": 0, "new_uppers": 0, "mixtures": 0}
    errors = []
    max_flow_error = max_cost_error = 0.
    for i, ((start, goal), task, reference) in enumerate(zip(tasks, m["tasks"], old["tasks"])):
        label = f"{seed}/{i}"
        _require(i == task["task_index"] == reference["task_index"] and start == task["start"] == reference["start"]
                 and task["goal_sha1"] == reference["goal_sha1"] and task["goal_sha256"] == _hash(_array_bytes(goal,"u1")),
                 f"Changed start/goal: {label}")
        _require(set(task["methods"]) == set(METHODS), f"Incomplete method roster: {label}")
        reasons = list(task["errors"])
        values = task["methods"]
        pis = {}
        low = same_event_value_lower_bound(table, goal, start, dataset.lam)
        _same(low, reference["L"], "Frozen lower")
        if _finite(task["L"]):
            _same(task["L"], low, "Delivered lower")
        if _finite(task["V_star"]):
            _same(task["V_star"], reference["V_star"], "Frozen optimum")
        for name in METHODS:
            record = values[name]
            key = f"{label}/{name}"
            if not record.get("policy_sha256"):
                reasons.append(f"{name}: unavailable CSR")
                continue
            p = sparse.load_npz(policy_cache / str(seed) / f"{i}_{name}.npz")
            _require(_csr_hash(p) == record["policy_sha256"], f"Policy digest mismatch: {key}")
            counts["policies"] += 1
            pis[name] = p
            if not all(_finite(record.get(k)) for k in ("J","U","deployment_ms")):
                reasons.append(f"{name}: unavailable J, U or cost")
                continue
            j = env.evaluate_deployed_policy_true_cost(p, goal, 0., start)
            _same(j, record["J"], f"Replayed J {key}")
            counts["costs"] += 1
            if name in BASE:
                ref = reference["methods"][name]
                _require(record["policy_sha256"] == ref["policy_sha256"] and record["U"] == ref["U"],
                         f"Frozen endpoint changed: {key}")
                _same(record["J"], ref["J"], f"Frozen J {key}")
                if name != "Row_replan":
                    _same(record["query_ms"], ref["query_ms"], f"Frozen construction time {key}")
            else:
                u, _ = evaluate_row_kl_policy_upper_bound(table, p, goal, 0., start, dataset.lam, outward_higham_certify=True)
                _require(u == record["U"], f"Independently certified U differs: {key}")
                counts["new_uppers"] += 1
            if not (low <= reference["V_star"] <= j+1e-10 and record["J"] <= record["U"]
                    and record["deployment_ms"] >= 0):
                reasons.append(f"{name}: invalid certificate or timing")
            _same(record["regret"], record["J"]-reference["V_star"], "Regret")
            _same(record["upper_excess"], record["U"]-record["J"], "Excess")
            _require(record["width"] == np.nextafter(record["U"]-low, np.inf), f"Width mismatch: {key}")
        if reasons or not m["complete"]:
            errors.append({"map": seed, "task": i, "reasons": reasons or ["incomplete map"]})
            continue
        _check_time(task, m)
        for name, anchor in (("Row_replan","Full_PAC"),("Row4","Row_replan")):
            row = values[name]
            _require(row["selected_hi"] == row["U"] <= row["anchor_hi"] == values[anchor]["U"],
                     f"Unbound anchor or selected upper: {label}/{name}")
            accepted = [u for u in row["candidate_uppers"] if _finite(u) and u < row["anchor_hi"]]
            _require(min([row["anchor_hi"], *accepted]) == row["U"] and
                     len(row["candidate_uppers"]) == row["iterations"] <= 2 and
                     row["certificate_evaluations"] == row["iterations"] + 1,
                     f"Invalid anchor improvement history: {label}/{name}")
            if row["fallback_used"]:
                _require(row["policy_sha256"] == values[anchor]["policy_sha256"], "Anchor fallback mismatch")
        endpoints = None
        for name in ARMS:
            record = values[name]
            w = record["ce_weight"]
            _require(_finite(w) and 0 <= w <= 1 and record["fallback_used"] == (w == 0), f"Invalid weight: {label}/{name}")
            row2 = Fraction(values["Row_replan"]["U"])
            full = Fraction(values["Full_PAC"]["U"])
            exact_cap = row2 if name == "KeepAll" else (row2+full)/2
            _require(abs(record["cap"]-float(exact_cap)) <= math.ulp(float(exact_cap)) and
                     record["selected_u"] == record["U"], f"Budget allocation mismatch: {label}/{name}")
            if Fraction(record["U"]) > exact_cap or record["U"] > record["cap"]:
                errors.append({"map": seed, "task": i, "reasons": [f"{name} exceeded exact cap"]})
            _check_proposals(record, values["Row4"]["U"], values["CE"]["U"])
            if w in (0,1):
                endpoint = "Row4" if w == 0 else "CE"
                _require(record["policy_sha256"] == values[endpoint]["policy_sha256"], f"Endpoint binding: {label}/{name}")
            else:
                if endpoints is None:
                    endpoints = []
                    for end in ("Row4","CE"):
                        d, x = _edge_flows(pis[end], goal, start)
                        endpoints.append((d, x, _conditional_negative_entropy(x, d), values[end]["J"]))
                ferr, jerr = _check_mix(record, pis[name], endpoints, w, start, dataset.lam)
                counts["mixtures"] += 1
                max_flow_error = max(max_flow_error, ferr)
                max_cost_error = max(max_cost_error, jerr)
    return m, errors, counts, max_flow_error, max_cost_error


def _paired(maps, arm, control, field):
    differences = [[r["methods"][arm][field] - r["methods"][control][field] for r in m["tasks"]] for m in maps]
    centers = [mean(data) for data in differences]
    center = mean(centers)
    margin = float(t.ppf(.975, len(centers)-1) * stdev(centers) / math.sqrt(len(centers)))
    return {"map_means": centers, "mean_difference": center, "paired_map_t95": [center-margin, center+margin],
            "maps_lower": sum(d<0 for d in centers), "tasks_lower": sum(x<0 for ds in differences for x in ds)}


def _verify_stats(maps, summary):
    tasks = [r for m in maps for r in m["tasks"]]
    means = {}
    for name in METHODS:
        entries = [r["methods"][name] for r in tasks]
        means[name] = {field: mean(e[field] for e in entries) for field in ("J","U","regret","width","upper_excess","deployment_ms")}
        means[name]["count_width_le_eps"] = sum(e["width"] <= .15 for e in entries)
        _compare(summary["methods"][name], means[name], f"Method summary: {name}")
    estimates = {}
    for name in ("Row4", *ARMS):
        effects = {}
        for control in ("Row_replan", "Full_PAC", "CE") + (("Row4",) if name in ARMS else ()):
            for field in ("J","U"):
                effects[f"paired_{field}_vs_{control}"] = _paired(maps, name, control, field)
        row2, full, ce, arm = (means[k] for k in ("Row_replan","Full_PAC","CE",name))
        effects["fraction_of_remaining_CE_gap_closed"] = (row2["J"]-arm["J"])/(row2["J"]-ce["J"])
        if name in ARMS:
            entries = [r["methods"][name] for r in tasks]
            effects.update(mean_ce_weight=mean(r["ce_weight"] for r in entries),
                           positive_ce_weights=sum(r["ce_weight"]>0 for r in entries),
                           fallback_tasks=sum(r["fallback_used"] for r in entries))
        _compare(summary["arms"][name], effects, f"Arm summary: {name}")
        estimates[name] = dict(mean_J=arm["J"], mean_U=arm["U"],
            mean_J_saving_vs_original_row2=row2["J"]-arm["J"], mean_J_saving_vs_Full_PAC=full["J"]-arm["J"],
            fraction_remaining_CE_gap_closed=effects["fraction_of_remaining_CE_gap_closed"],
            fraction_original_U_improvement_retained=(full["U"]-arm["U"])/(full["U"]-row2["U"]),
            paired_J_vs_original_row2=effects["paired_J_vs_Row_replan"])
        if name in ARMS:
            estimates[name].update(positive_ce_weights=effects["positive_ce_weights"],
                                   fallback_tasks=effects["fallback_tasks"])
            entries = [r["methods"] for r in tasks]
            policy_gain = mean(e["Row4"]["J"]-e[name]["J"] for e in entries)
            endpoint_component = mean(e[name]["ce_weight"]*(e["Row4"]["J"]-e["CE"]["J"]) for e in entries)
            estimates[name].update(mean_J_saving_from_mixing_vs_Row4=policy_gain,
                                   mean_J_saving_from_endpoint_share=endpoint_component,
                                   mean_J_saving_from_conditional_entropy=policy_gain-endpoint_component)
    return estimates


def verify(folder, data_cache, policy_cache, workers):
    protocol = _read(folder/"protocol.json")
    summary = _read(folder/"summary.json")
    protocol_sha = _hash((folder/"protocol.json").read_bytes())
    _require(protocol_sha == summary["protocol_sha256"], "Summary/plan mismatch")
    _require(protocol["seeds"] == list(SEEDS) and protocol["tasks_per_seed"] == 24 and protocol["steps_per_map"] == 460000,
             "Wrong development roster or budget")
    _require(tuple(protocol["methods"]) == METHODS and protocol["controls"]["mixture_endpoints"] == ["Row4","CE"]
             and protocol["budget_spec"] == {"KeepAll": "U_Row_replan", "KeepHalf": "(U_Row_replan + U_Full_PAC)/2"},
             "Wrong comparison/endpoint budget")
    _require(_hash(DEVELOPMENT.read_bytes()) == protocol["development_summary_sha256"] == DEVELOPMENT_SHA and
             _hash(DEVELOPMENT.with_name("protocol.json").read_bytes()) == protocol["development_protocol_sha256"] == DEVELOPMENT_PROTOCOL_SHA,
             "Changed previous E2 evidence")
    dev_protocol = _read(DEVELOPMENT.with_name("protocol.json"))
    _require(protocol["source_sha256"].items() >= dev_protocol["source_sha256"].items()
             and protocol["frozen_inputs"] == dev_protocol["frozen_inputs"], "Inherited lock mismatch")
    for filename, digest in protocol["source_sha256"].items():
        _require(_hash((ROOT/filename).read_bytes()) == digest, f"Source changed: {filename}")
    expected = {f"map_{s}.json" for s in SEEDS}
    _require(expected == {p.name for p in folder.glob("map_*.json")} == set(summary["map_file_sha256"]), "Incomplete map files")
    for filename, digest in summary["map_file_sha256"].items():
        _require(_hash((folder/filename).read_bytes()) == digest, f"Changed map: {filename}")
    dev_map_hashes = _read(DEVELOPMENT)["map_file_sha256"]
    _require(protocol["reference_map_sha256"] == dev_map_hashes, "Reference map identity changed")
    results = run_map_parallel(partial(_map, folder=folder, data_cache=data_cache, policy_cache=policy_cache,
                                       reference_hash=dev_map_hashes), SEEDS, max_workers=workers)
    maps = [r[0] for r in results]
    issues = [issue for r in results for issue in r[1]]
    stats = {}
    passed = False
    if not issues:
        stats = _verify_stats(maps, summary)
        passed = stats["KeepAll"]["paired_J_vs_original_row2"]["paired_map_t95"][1] < 0
    else:
        _require("methods" not in summary and "arms" not in summary, "A failed panel was averaged over complete cases")
    decision = {"status": "PASS" if passed else "FAIL", "valid_panel": not issues, "strict_map_ci_below_zero": passed}
    _compare(summary["decision"], decision, "Development decision")
    counts = {k: sum(r[2][k] for r in results) for k in results[0][2]}
    return {"valid": True, "decision": decision, "maps": len(maps), "tasks": sum(len(m["tasks"]) for m in maps),
            "replayed": counts, "failed_tasks": issues, "arms": stats,
            "maximum_occupancy_weighted_policy_L1_error": max(r[3] for r in results),
            "maximum_absolute_true_cost_entropy_identity_error": max(r[4] for r in results),
            "protocol_sha256": protocol_sha, "summary_sha256": _hash((folder/"summary.json").read_bytes()),
            "verifier_sha256": _hash(Path(__file__).read_bytes())}


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--output-dir", required=True, type=Path)
    cli.add_argument("--data-cache", required=True, type=Path)
    cli.add_argument("--policy-cache", required=True, type=Path)
    cli.add_argument("--workers", type=int, choices=range(1,9), default=1)
    args = cli.parse_args()
    try:
        receipt = verify(args.output_dir, args.data_cache, args.policy_cache, args.workers)
    except (KeyError, OSError, ValueError, RuntimeError, ArithmeticError, TypeError) as exc:
        receipt = {"valid": False, "error": str(exc), "verifier_sha256": _hash(Path(__file__).read_bytes())}
    _write(args.output_dir/"validation.json", receipt)
    print(json.dumps({k:receipt[k] for k in ("valid","error","decision","replayed") if k in receipt}), flush=True)
    raise SystemExit(0 if receipt["valid"] else 1)
