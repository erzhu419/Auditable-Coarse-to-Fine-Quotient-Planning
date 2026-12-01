"""Original E2 development-map replay for certificate-budgeted policy selection."""
from __future__ import annotations

import hashlib
import json
import math
from pathlib import Path

import numpy as np
from scipy import sparse

from learned_portal_phase3.run_phase3_r675_targeted_audit import _goal_sha1
from learned_portal_phase3.spql_core import build_curved_3d_cave_env
from .holdout_map import _attempt, _finite
from .row_kl_certificates import build_row_kl_confidence_table, evaluate_row_kl_policy_upper_bound
from .row_robust_planner import solve_row_robust_policy
from .run_fixed_data_row_confidence_study import same_event_value_lower_bound
from .run_row_replanning import (
    DELTA, METHODS, ROOT, SEEDS, _load_dataset, _policy_id, _sha, _tasks, _timed, _write,
)

DEVELOPMENT = ROOT / "retained_evidence/green_row_replan_e2_20261128"
SUMMARY_SHA = "54f09f263853508aea822fe5a020da6d31361cc438827d913af71734391f02a5"
ARMS = {"KeepAll": "strict", "KeepHalf": "half"}


def _bound(table, pi, goal, start, lam):
    value, _ = evaluate_row_kl_policy_upper_bound(
        table, pi, goal, 0., start, lam, outward_higham_certify=True)
    return value


def _replan(table, pi, goal, start, lam, label, errors):
    res, ms = _attempt(lambda: solve_row_robust_policy(table, pi, goal, start, lam), label, errors)
    keys = ("iterations", "accepted_iterations", "active_rows", "fallback_used",
            "certificate_evaluations", "certificate_ms", "policy_evaluation_ms", "greedy_ms")
    entry = {k: res[k] if res is not None else None for k in keys}
    entry.update(query_ms=ms, solver_status=res["solver_status"] if res else "failed",
                 selected_hi=_finite(res["hi"]) if res else None,
                 anchor_hi=_finite(res["anchor_hi"]) if res else None,
                 candidate_uppers=[_finite(u) for u in res["candidate_uppers"]] if res else [])
    return (res["Pi_ext_csr"] if res else None), entry


def _json_numbers(value):
    if isinstance(value, dict):
        return {k: _json_numbers(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [_json_numbers(v) for v in value]
    if isinstance(value, (float, np.floating)):
        return _finite(value)
    if isinstance(value, np.integer):
        return int(value)
    if isinstance(value, np.bool_):
        return bool(value)
    return value


def _task(index, start, goal, env, ds, table, dest, prepared, prior, new_cache, table_ms, init_ms):
    from .upper_budget_policy import solve_upper_budget_policies

    identity = (index, int(start), _goal_sha1(goal))
    for ref in (prepared, prior):
        if identity != (ref["task_index"], ref["start"], ref["goal_sha1"]):
            raise ValueError(f"Wrong frozen task identity at {dest.name}/{index}")
    errors = []
    methods, policies = {}, {}
    for name in METHODS:
        file = dest / f"{index}_{name}.npz"
        entry = prepared["methods"][name]
        if _sha(file) != entry["npz_sha256"]:
            raise ValueError(f"Changed input policy bytes: {file}")
        policies[name] = sparse.load_npz(file)
        if _policy_id(policies[name]) != prior["methods"][name]["policy_sha256"]:
            raise ValueError(f"Changed input policy: {file}")
        methods[name] = {"query_ms": prior["methods"][name]["query_ms"]}

    policies["Row_replan"], methods["Row_replan"] = _replan(
        table, policies["Full_PAC"], goal, start, ds.lam, "Row_replan", errors)
    policies["Row4"], methods["Row4"] = _replan(
        table, policies["Row_replan"], goal, start, ds.lam, "Row4", errors)
    ce_u, ce_cert_ms = _attempt(lambda: _bound(table, policies["CE"], goal, start, ds.lam), "CE/upper", errors)
    row2_u = methods["Row_replan"]["selected_hi"]
    row4_u = methods["Row4"]["selected_hi"]
    full_u = methods["Row_replan"]["anchor_hi"]
    mix = None
    if all(_finite(v) is not None for v in (row2_u, row4_u, full_u, ce_u)):
        mix, _ = _attempt(lambda: solve_upper_budget_policies(
            table, policies["Row4"], policies["CE"], goal, start, ds.lam,
            row_u=row4_u, ce_u=ce_u, full_u=full_u, row2_u=row2_u), "Budgeted selection", errors)
    for name, key in ARMS.items():
        arm = mix[key] if mix else None
        policies[name] = arm["Pi_ext_csr"] if arm else None
        if arm is None:
            errors.append(f"{name}: endpoint certificate or selection unavailable")
            methods[name] = dict(query_ms=None, cap=None, ce_weight=None, fallback_used=None, selected_u=None)
            continue
        entry = _json_numbers({k: v for k, v in arm.items() if k != "Pi_ext_csr"})
        entry.update(cap=entry.pop("budget"), ce_weight=entry.pop("ce_share"), shared_ms=float(mix["shared_ms"]))
        entry["query_ms"] = entry["shared_ms"] + entry["arm_ms"]
        methods[name] = entry

    # All candidates and any fallback decision are fixed before this true-model call.
    optimum, _ = _attempt(lambda: env.true_desirability_and_value(goal)[1][start], "V_star", errors)
    low, _ = _attempt(lambda: same_event_value_lower_bound(table, goal, start, ds.lam), "L", errors)
    optimum, low = _finite(optimum), _finite(low)
    if (optimum is None or not np.isclose(optimum, prior["V_star"], rtol=1e-10, atol=1e-9)
            or low != prior["L"]):
        errors.append("Frozen V_star or lower bound mismatch")
    for name, pi in policies.items():
        entry = methods[name]
        j, _ = _attempt(lambda: env.evaluate_deployed_policy_true_cost(pi, goal, 0., start), f"{name}/J", errors)
        if name == "CE":
            u, cert_ms = ce_u, ce_cert_ms
        else:
            u, cert_ms = _attempt(lambda: _bound(table, pi, goal, start, ds.lam), f"{name}/upper", errors)
        j, u = _finite(j), _finite(u)
        digest = _policy_id(pi) if pi is not None else None
        if pi is not None and new_cache is not None:
            sparse.save_npz(new_cache / f"{index}_{name}.npz", pi)
        width = None if low is None or u is None else (float(np.nextafter(u-low, np.inf)) if u>low else 0.)
        entry.update(J=j, U=u, policy_sha256=digest, post_eval_ms=cert_ms, width=width,
                     regret=j-optimum if j is not None and optimum is not None else None,
                     upper_excess=u-j if j is not None and u is not None else None)
        if None in (j, u, low, optimum, digest) or not low <= optimum <= j+1e-10 or j > u:
            errors.append(f"{name}: missing deployment or certificate ordering violation")
        if name in prior["methods"]:
            ref = prior["methods"][name]
            if (ref["policy_sha256"] != digest or ref["U"] != u
                    or j is None or not np.isclose(j, ref["J"], rtol=1e-10, atol=1e-9)):
                errors.append(f"{name}: frozen policy, cost or upper mismatch")
        if name in ARMS and (u is None or entry["selected_u"] != u or u > entry["cap"]):
            errors.append(f"{name}: policy upper, selection or budget mismatch")

    if (row2_u != methods["Row_replan"]["U"] or full_u != methods["Full_PAC"]["U"]
            or methods["Row4"]["anchor_hi"] != row2_u or row4_u != methods["Row4"]["U"]
            or (row4_u is not None and row2_u is not None and row4_u > row2_u)):
        errors.append("Two- or four-step anchor/selection upper mismatch")

    # Reuse measured init/query times only for the unchanged archived baseline builders.
    amortized = table_ms / 24
    for name in METHODS:
        entry = methods[name]
        entry["deployment_ms"] = init_ms[name]/24 + entry["query_ms"] + amortized + entry["post_eval_ms"]
    methods["Row_replan"]["deployment_ms"] = (
        init_ms["Full_PAC"]/24 + methods["Full_PAC"]["query_ms"] + amortized + methods["Row_replan"]["query_ms"])
    methods["Row4"]["deployment_ms"] = methods["Row_replan"]["deployment_ms"] + methods["Row4"]["query_ms"]
    ce_increment = init_ms["CE"]/24 + methods["CE"]["query_ms"] + ce_cert_ms
    for name in ARMS:
        arm_ms = methods[name]["query_ms"]
        methods[name]["deployment_ms"] = methods["Row4"]["deployment_ms"] + ce_increment + arm_ms if arm_ms is not None else None
    return {"task_index": index, "start": int(start), "goal_sha1": identity[2],
            "goal_sha256": hashlib.sha256(np.asarray(goal,dtype="u1").tobytes()).hexdigest(),
            "V_star": optimum, "L": low, "methods": methods, "errors": errors}


def evaluate_map(seed, cache, output, policy_cache=None):
    """Rebuild the original two-step policy and evaluate both budget arms on one map."""
    if seed not in SEEDS:
        raise ValueError(f"Expected a development seed in {SEEDS}; got {seed}")
    out_file = Path(output) / f"map_{seed}.json"
    if out_file.exists():
        raise FileExistsError(out_file)
    dest = Path(cache) / str(seed)
    new_cache = Path(policy_cache) / str(seed) if policy_cache is not None else None
    if new_cache is not None:
        if new_cache.resolve() == dest.resolve():
            raise ValueError("Choose a separate directory for output policies")
        new_cache.mkdir(parents=True, exist_ok=True)
    if _sha(DEVELOPMENT / "summary.json") != SUMMARY_SHA:
        raise ValueError("The development reference summary has changed")
    summary = json.loads((DEVELOPMENT / "summary.json").read_bytes())
    reference_file = DEVELOPMENT / f"map_{seed}.json"
    reference_sha = _sha(reference_file)
    if summary["map_file_sha256"][reference_file.name] != reference_sha:
        raise ValueError(f"Changed development reference map: {reference_file}")
    prior = json.loads(reference_file.read_bytes())
    prepared = json.loads((dest / "prepared.json").read_bytes())
    if any(prior[k] != prepared[k] for k in ("seed", "counts_sha256", "dataset_sha256", "archive_sha256")):
        raise ValueError("Prior map is not bound to the prepared acquisition")
    ds = _load_dataset(dest, prepared)
    env = build_curved_3d_cave_env(seed=seed, gn=38)
    if env.n_states != ds.n_states or not (ds.total_steps == int(ds.visit_counts.sum()) == int(ds.trans_counts.sum()) == 460000):
        raise ValueError(f"Frozen observation budget mismatch: {seed}")
    table, table_ms = _timed(lambda: build_row_kl_confidence_table(
        ds, delta=DELTA, alpha0=0.5, max_degree_bound=8, intersect_clopper_pearson=True, cost_bound_mode="continuous_kt"))
    tasks = _tasks(env, seed)
    if not len(prior["tasks"]) == len(prepared["tasks"]) == len(tasks) == 24:
        raise ValueError(f"Development roster mismatch: {seed}")
    records = []
    for i, (start, goal) in enumerate(tasks):
        records.append(_task(i, start, goal, env, ds, table, dest, prepared["tasks"][i], prior["tasks"][i],
                             new_cache, table_ms, prior["init_ms"]))
        if (i+1) % 6 == 0:
            print(f"Development map {seed}: {i+1}/24", flush=True)
    result = {k: prior[k] for k in ("seed", "counts_sha256", "dataset_sha256", "archive_sha256",
                                      "init_ms", "acquisition_ms")}
    result.update(reference_sha256=reference_sha, total_steps=int(ds.total_steps), n_states=int(ds.n_states),
                  observed_visits=int(ds.visit_counts.sum()), observed_transitions=int(ds.trans_counts.sum()),
                  table_build_ms=table_ms, complete=True, tasks=records)
    _write(out_file, result)
    return result
