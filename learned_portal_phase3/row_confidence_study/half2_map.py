"""Paired half-budget comparison on the frozen E2 development maps."""
from __future__ import annotations

from fractions import Fraction
import hashlib
import json
import math
from pathlib import Path
import time

import numpy as np
from scipy import sparse

from learned_portal_phase3.run_phase3_r675_targeted_audit import _goal_sha1
from learned_portal_phase3.spql_core import build_curved_3d_cave_env
from .frontier_map import _bound, _json_numbers, _replan
from .holdout_map import _attempt, _finite
from .row_kl_certificates import build_row_kl_confidence_table, evaluate_row_kl_policy_upper_bound
from .run_row_replanning import DELTA, ROOT, SEEDS, _load_dataset, _policy_id, _sha, _tasks, _write
from .upper_budget_policy import _OccupancyLine, _envelope_share

FRONTIER = ROOT / "retained_evidence/green_row_frontier_dev_20261128"
FRONTIER_SUMMARY_SHA = "41665fa6bcb90c1b7ef6d07b431ba0c3bb8d5e9497825a639c05e20c5a30687d"
ENDPOINT = {"KeepHalf": "Row4", "Row2KeepHalf": "Row_replan"}


def mixture_order(seed, index):
    order = list(ENDPOINT)
    return order if (seed + index) % 2 == 0 else order[::-1]


def charged_ms(endpoint_ms, ce_increment_ms, query_ms):
    """Wall-time charge for deploying one arm, sharing the row table with CE."""
    return endpoint_ms + ce_increment_ms + query_ms


def solve_half_budget(table, anchor, ce, goal_mask, start, lam, *, row_u, ce_u, full_u, row2_u):
    """Execute only the archived half-budget search, with either robust endpoint."""
    begin = time.perf_counter()
    goal = np.asarray(goal_mask, dtype=bool)
    if goal.shape != (table.n_states,) or not 0 <= start < len(goal) or not math.isfinite(lam) or lam <= 0:
        raise ValueError("Invalid goal, start or temperature")
    if not (math.isfinite(row_u) and row_u <= row2_u <= full_u < math.inf):
        raise ValueError("Expected finite ordered endpoint bounds")
    midpoint = (Fraction(float(row2_u)) + Fraction(float(full_u))) / 2
    cap = float(midpoint)
    if Fraction(cap) > midpoint:
        cap = math.nextafter(cap, -math.inf)

    line = None
    status = "unavailable_ce"
    if goal[start]:
        status = "terminal_start"
    elif ce is not None and math.isfinite(ce_u) and ce_u > cap:
        try:
            line = _OccupancyLine(anchor, ce, goal, start)
        except (ArithmeticError, ValueError):
            status = "occupancy_failure"

    ready = time.perf_counter()
    arm = dict(Pi_ext_csr=anchor, cap=cap, selected_u=float(row_u), ce_weight=0.,
               proposed_ce_share=0., candidate_u=None, fallback_used=True, solver_status=status,
               certificate_evaluations=0, certificate_ms=0., envelope_u_at_proposal=None,
               occupancy_js_bonus=0., attempts=[], shared_ms=(ready-begin)*1000.)
    if not goal[start] and ce is not None and math.isfinite(ce_u) and ce_u <= cap:
        arm.update(Pi_ext_csr=ce, selected_u=float(ce_u), ce_weight=1., proposed_ce_share=1.,
                   candidate_u=float(ce_u), fallback_used=False, solver_status="ce_endpoint",
                   envelope_u_at_proposal=float(ce_u))
    elif line is not None:
        share = _envelope_share(line, row_u, ce_u, cap, lam)
        arm["solver_status"] = "retained_anchor"
        for _ in range(2):
            if share <= arm["ce_weight"]:
                break
            pi = line.policy(share)
            upper, ms = evaluate_row_kl_policy_upper_bound(
                table, pi, goal, 0., start, lam, outward_higham_certify=True)
            bonus = float(lam*line.entropy_gain(share))
            envelope = float((1-share)*row_u + share*ce_u - bonus)
            arm["attempts"].append(dict(ce_share=share, upper=upper, envelope=envelope, js_bonus=bonus))
            arm.update(proposed_ce_share=share, candidate_u=upper, envelope_u_at_proposal=envelope,
                       occupancy_js_bonus=bonus, certificate_evaluations=len(arm["attempts"]),
                       certificate_ms=arm["certificate_ms"] + ms)
            if not math.isfinite(upper) or upper > cap:
                break
            arm.update(Pi_ext_csr=pi, selected_u=float(upper), ce_weight=share,
                       fallback_used=False, solver_status="accepted_mix")
            next_share = share + (1-share)*(cap-upper)/(ce_u-upper)
            if next_share-share <= 1e-6:
                break
            share = min(1., next_share)
    arm["arm_ms"] = (time.perf_counter() - ready)*1000.
    arm["query_ms"] = arm["shared_ms"] + arm["arm_ms"]
    return arm


def _task(seed, index, start, goal, env, ds, table, reference_cache, new_cache, prior, ce_init_ms):
    reference = prior["methods"]
    goal_sha = hashlib.sha256(np.asarray(goal, dtype="u1").tobytes()).hexdigest()
    if (index, start, _goal_sha1(goal), goal_sha) != tuple(prior[k] for k in ("task_index", "start", "goal_sha1", "goal_sha256")):
        raise ValueError(f"Changed task identity at {seed}/{index}")
    methods = {name: dict(reference[name]) for name in ("Row_replan", "CE", "Full_PAC")}
    policies = {}
    for name in ("Row_replan", "CE"):
        pi = sparse.load_npz(reference_cache/f"{index}_{name}.npz")
        if _policy_id(pi) != reference[name]["policy_sha256"]:
            raise ValueError(f"Changed input policy at {seed}/{index}/{name}")
        policies[name] = pi
    errors = []
    order = mixture_order(seed, index)
    row2 = methods["Row_replan"]
    ce = methods["CE"]
    ce_increment_ms = ce_init_ms/24 + ce["query_ms"] + ce["post_eval_ms"]
    for name in order:
        endpoint = ENDPOINT[name]
        if endpoint == "Row4":
            pi, details = _replan(table, policies["Row_replan"], goal, start, ds.lam, "Row4", errors)
            policies[endpoint] = pi
            digest = _policy_id(pi) if pi is not None else None
            if (digest != reference["Row4"]["policy_sha256"] or details["anchor_hi"] != row2["U"]
                    or details["selected_hi"] != reference["Row4"]["U"]):
                errors.append("Row4: fresh two-step update differs from the frozen four-step endpoint")
            methods["Row4"] = {**reference["Row4"], **details, "policy_sha256": digest,
                               "U": details["selected_hi"], "deployment_ms": row2["deployment_ms"] + details["query_ms"]}
        if policies[endpoint] is None or methods[endpoint]["U"] is None:
            methods[name] = {}
            continue
        arm, _ = _attempt(lambda: solve_half_budget(
            table, policies[endpoint], policies["CE"], goal, start, ds.lam, row_u=methods[endpoint]["U"],
            ce_u=ce["U"], full_u=methods["Full_PAC"]["U"], row2_u=row2["U"]), name, errors)
        if arm is None:
            methods[name] = {}
            continue
        policies[name] = arm.pop("Pi_ext_csr")
        arm["deployment_ms"] = charged_ms(methods[endpoint]["deployment_ms"], ce_increment_ms, arm["query_ms"])
        methods[name] = _json_numbers(arm)

    # Select both deployed matrices before looking at their true costs.
    for name in ENDPOINT:
        entry = methods[name]
        pi = policies.get(name)
        if pi is None:
            errors.append(f"{name}: missing selected policy")
            entry.update(J=None, U=None, policy_sha256=None, deployment_ms=None)
            continue
        digest = _policy_id(pi)
        sparse.save_npz(new_cache/f"{index}_{name}.npz", pi)
        j, _ = _attempt(lambda: env.evaluate_deployed_policy_true_cost(pi, goal, 0., start), f"{name}/J", errors)
        u, ms = _attempt(lambda: _bound(table, pi, goal, start, ds.lam), f"{name}/U", errors)
        j, u = _finite(j), _finite(u)
        lo, star = prior["L"], prior["V_star"]
        entry.update(J=j, U=u, policy_sha256=digest, post_eval_ms=ms,
                     width=None if u is None else (float(np.nextafter(u-lo, np.inf)) if u > lo else 0.),
                     regret=None if j is None else j-star,
                     upper_excess=None if u is None or j is None else u-j)
        if j is None or u is None or not (lo <= star <= j+1e-10 and j <= u):
            errors.append(f"{name}: deployment or certificate ordering mismatch")
        if entry["cap"] != reference["KeepHalf"]["cap"] or u != entry["selected_u"] or u is None or u > entry["cap"]:
            errors.append(f"{name}: certificate or midpoint budget mismatch")
        if name == "KeepHalf":
            old = reference[name]
            if (digest != old["policy_sha256"] or j is None or not np.isclose(j, old["J"], rtol=1e-10, atol=1e-9)
                    or u != old["U"] or entry["ce_weight"] != old["ce_weight"] or entry["attempts"] != old["attempts"]):
                errors.append("KeepHalf: four-step half-only replay differs from the frozen control")
    record = {k: prior[k] for k in ("task_index", "start", "goal_sha1", "goal_sha256", "L", "V_star")}
    return dict(**record, methods=methods, errors=errors, mixture_order=order, ce_increment_ms=ce_increment_ms)


def evaluate_map(seed, *, cache, output, reference_policy_cache, policy_cache):
    if seed not in SEEDS:
        raise ValueError(f"Unknown development seed: {seed}")
    out = Path(output)/f"map_{seed}.json"
    if out.exists():
        raise FileExistsError(out)
    if _sha(FRONTIER/"summary.json") != FRONTIER_SUMMARY_SHA:
        raise ValueError("Prior frontier summary changed")
    reference = FRONTIER/out.name
    digest = _sha(reference)
    if digest != json.loads((FRONTIER/"summary.json").read_bytes())["map_file_sha256"][out.name]:
        raise ValueError(f"Prior map changed: {seed}")
    prior = json.loads(reference.read_bytes())
    dest = Path(cache)/str(seed)
    previous = Path(reference_policy_cache)/str(seed)
    fresh = Path(policy_cache)/str(seed)
    if fresh.resolve() in (dest.resolve(), previous.resolve()):
        raise ValueError("Output policies must use a separate directory")
    fresh.mkdir(parents=True, exist_ok=True)
    ds = _load_dataset(dest, prior)
    env = build_curved_3d_cave_env(seed=seed, gn=38)
    if not (env.n_states == ds.n_states == prior["n_states"] and
            460000 == ds.total_steps == int(ds.visit_counts.sum()) == int(ds.trans_counts.sum())):
        raise ValueError(f"Changed acquisition budget or shape: {seed}")
    table = build_row_kl_confidence_table(ds, delta=DELTA, alpha0=0.5, max_degree_bound=8,
                                          intersect_clopper_pearson=True, cost_bound_mode="continuous_kt")
    tasks = _tasks(env, seed)
    if not len(prior["tasks"]) == len(tasks) == 24:
        raise ValueError(f"Incomplete task roster: {seed}")
    records = []
    for i, (start, goal) in enumerate(tasks):
        records.append(_task(seed, i, start, goal, env, ds, table, previous, fresh,
                             prior["tasks"][i], prior["init_ms"]["CE"]))
        if (i+1) % 6 == 0:
            print(f"Half-budget map {seed}: {i+1}/24", flush=True)
    result = {k: prior[k] for k in ("seed", "counts_sha256", "dataset_sha256", "archive_sha256", "init_ms",
                                    "acquisition_ms", "total_steps", "n_states", "observed_visits",
                                    "observed_transitions", "table_build_ms")}
    result.update(reference_sha256=digest, complete=True, tasks=records)
    _write(out, result)
    return result
