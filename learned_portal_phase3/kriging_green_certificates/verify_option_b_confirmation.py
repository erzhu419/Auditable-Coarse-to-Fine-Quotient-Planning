"""Independently replay and verify a sealed Option B confirmation."""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
from fractions import Fraction
from functools import partial
import gzip
import math
from pathlib import Path
import statistics

import numpy as np

from learned_portal_phase3.spql_core import (
    build_curved_3d_cave_env,
    sample_unseen_goal_tasks,
)

from .basis_and_priors import (
    _collect_passive_splits,
    build_local_radius_support_csr,
    build_spatial_kriging_basis,
)
from .kriging_cost_certificate import verify_finite_feature_cost_contract
from .kriging_transition_certificate import _post_seal_transition_witness
from .multistep_certificates_and_spql import (
    KrigingGreenSPQLPlanner,
    _canonical_policy_sha256,
    _outward_float_interval,
    _reachable_policy_rows,
    certify_true_optimal_value_interval,
    certify_true_policy_value_interval,
    deserialize_policy_csr,
)
from .run_option_b_confirmation import (
    CANDIDATES, CE, COARSE, FULL, GATE_DIGEST, GATE_RECEIPT, GIT_FIELDS, KNOWN, LOWERS, METHOD_MODES, OPTION_A, RADIUS,
    TABULAR, TASKS, TIMINGS, TRACK_2A, TRACK_2B, UPPERS,
    _artifact_names, _atomic_file, _bytes_sha, _ce_config, _configuration, _directory_lock,
    _is_hex_digest, _json_bytes, _json_sha256, _load_protocol, _map_fingerprints, _option_a_config,
    _parallel_maps, _public_radius, _read_json, _read_json_bytes, _require, _seal_value, _sha,
    _split_diagnostics, _validate_gate_receipt, _write,
)

PASS, VIOLATION, UNDECIDED = "PASS", "VIOLATION", "UNDECIDED"
WIDTH_THRESHOLDS = (0.15, 10, 15, 20)
AUDIT_ERRORS = (OSError, ValueError, RuntimeError, ArithmeticError, KeyError, TypeError,
                AttributeError, EOFError, IndexError, np.linalg.LinAlgError)
METHOD_TIMINGS = (*TIMINGS, "anchor_ms", "row_replan_ms", "certificate_ms",
                  "policy_evaluation_ms", "greedy_ms")
SUMMARY_METRICS = ("J", "regret", "U_minus_J", "L_direct", "L_row", "U", "W")
FALLBACK_FIELDS = ("one_step_lower_fallback", "global_upper_fallback", "fallback_used")
SHARED_LOWER_FIELDS = (*LOWERS, "cache_key_sha256", "lower_bound_ms", "one_step_lower_fallback")
PRIMARY_REPLAY_FIELDS = (
    *LOWERS, "U", "U_row", "U_row_cand", "U_map_cand", "U_map_global", "U_global",
    "U_struct_row", "U_tabular_row", "selected_candidate", "row_cand_available",
    "map_available", "cache_key_sha256", "width", "effective_polish_rounds",
)


def _number(value):
    return type(value) in (int, float) and math.isfinite(value)


def _lower_check(lower, interval):
    lo, hi = interval
    if lower <= lo:
        return PASS
    return VIOLATION if lower > hi else UNDECIDED


def _upper_check(interval, upper):
    lo, hi = interval
    if hi <= upper:
        return PASS
    return VIOLATION if lo > upper else UNDECIDED


def _checked_interval(interval, *, allow_unresolved=False):
    lo, hi = interval
    if allow_unresolved and (lo, hi) == (-math.inf, math.inf):
        return lo, hi
    _require(math.isfinite(lo) and math.isfinite(hi) and lo <= hi,
             "Non-finite or unordered oracle interval")
    return lo, hi


def _midpoint(interval):
    return 0.5 * float(interval[0]) + 0.5 * float(interval[1])


def _record_interval(record, field, interval):
    rounded = _outward_float_interval(interval)
    record[field] = list(rounded)
    if rounded != interval:
        # Binary64 can hide strict separation from an adjacent endpoint.
        # Retain the exact dyadic endpoints as signed integers times powers of two.
        dyadics = []
        for value in interval:
            if hasattr(value, "_mpf_"):
                sign, significand, exponent, _ = value._mpf_
            else:
                num, den = float(value).as_integer_ratio()
                sign, significand, exponent = num < 0, abs(num), 1 - den.bit_length()
            dyadics.append({"significand": str(-significand if sign else significand), "exponent": exponent})
        record[f"{field}_dyadic"] = dyadics


def _escalation_endpoints(endpoints, direction):
    # The oracle escalates when a claim meets its enclosure.
    # Probe half a ULP inward for equality at the undecided side of an interval.
    probes = set(endpoints)
    for value in tuple(probes):
        neighbor = math.nextafter(value, direction)
        if math.isfinite(neighbor):
            probes.add((Fraction(value) + Fraction(neighbor)) / 2)
    return probes


def _expected_config_fields(name, coords, support, fingerprints, fixed):
    full = fingerprints["dataset_sha256"]
    if name == OPTION_A:
        return _option_a_config(fixed), None
    if name == CE:
        return _ce_config(), None
    known = name in (KNOWN, TRACK_2A)
    spatial = name in (RADIUS, TRACK_2A, TRACK_2B)
    radius = name in (RADIUS, TRACK_2B)
    expected = {
        "regime": name, "delta": fixed["delta_per_map"], "eps_tol": fixed["eps_tol"],
        "max_rooms": 10, "max_degree_bound": fixed["max_degree_bound"], "enable_gof_gate": True,
        "dim": coords.shape[1] if spatial else None,
        "coords_sha256": _json_sha256([list(coords.shape), fingerprints["geometry_sha256"]]) if spatial else None,
        "known_support_sha256": _json_sha256([list(support.shape), _canonical_policy_sha256(support)]) if known else None,
        "r_max": _public_radius(fixed) if radius else None,
    }
    if name in (TRACK_2A, TRACK_2B):
        two_d = coords.shape[1] == 2
        expected.update(
            cost_kernel_kind="rbf", trans_kernel_kind="rbf", kernel_c0_sq=0.25, eps_trunc_q=0.0,
            n_cost_basis=96 if two_d else 180, B_q=0.68 if two_d else 0.50,
            cost_lengthscale=0.28 if two_d else 0.40, trans_lengthscale=0.42 if two_d else 0.48,
            B_theta=1.4 if two_d else 1.3, eps_logit_inf=0.015 if two_d else 0.028,
            n_drift_landmarks=16, n_self_landmarks=0, self_base_logit=-1.75,
            prior_sigma0=0.40, prior_sigma0_self=0.50, cost_lam_reg=1.0,
        )
    if name == TRACK_2B:
        expected["prefix_frac"] = fixed["track2b_prefix_frac"]
        return expected, _json_sha256([fingerprints["split_suffix_sha256"],
                                      fingerprints["split_prefix_sha256"], full])
    return expected, _json_sha256([full, None, full])


def _cost_witness(env, config):
    basis = build_spatial_kriging_basis(
        env.coords, n_landmarks=config["n_cost_basis"], kernel_kind=config["cost_kernel_kind"],
        lengthscale=config["cost_lengthscale"], c0_sq=config["kernel_c0_sq"],
    )
    _require(basis.Psi.shape[1] == config["n_cost_basis_realized"], "Spatial basis rank mismatch")
    if not np.all(np.isfinite(basis.nystrom_tail_sd)):
        return {"passed": False, "reason": "unverified_nystrom_basis"}
    return _seal_value(verify_finite_feature_cost_contract(
        env.q_true, 0.5 * env.q_min + 0.5 * env.q_max, basis.Psi, basis.nystrom_tail_sd,
        config["B_q"], config["eps_trunc_q"],
    ))


def _replay_planner(name, split, coords, support, fixed):
    track2b = name == TRACK_2B
    return KrigingGreenSPQLPlanner(
        split.inference_dataset if track2b else split.full_dataset, regime=name,
        coords=None if name == KNOWN else coords, known_support_csr=None if track2b else support,
        r_max=_public_radius(fixed) if track2b else None, split_dataset=split if track2b else None,
        delta=fixed["delta_per_map"], eps_tol=fixed["eps_tol"], max_degree_bound=fixed["max_degree_bound"],
    )


def _check_primary_replay(planner, entry, s0, gm, fixed):
    lower = planner.certify_lower_bounds_pair(s0, gm, include_row_kl_bound=True)
    replay = planner.solve_coarse_spql_policy(
        s0, gm, precomputed_lower=lower, include_row_kl_lower=True,
        polish_rounds=fixed["coarse_polish_rounds"],
    )
    actual = {key: _seal_value(replay[key]) for key in PRIMARY_REPLAY_FIELDS}
    claimed = {key: entry[key] for key in PRIMARY_REPLAY_FIELDS}
    for role in ("deployed", "row", "row_cand", "map_cand"):
        _, key = CANDIDATES[role]
        actual[key] = replay[key] or None
        claimed[key] = entry["policy_sha256s"][role]
    for label, info_key in (("row_cand", "info_row"), ("map_cand", "info_map")):
        for metric in ("U_row", "U_struct_row", "U_global", "U_tabular_row"):
            actual[f"{label}.{metric}"] = _seal_value(replay[info_key].get(metric))
            claimed[f"{label}.{metric}"] = entry["candidate_breakdown"][label].get(metric)
    mismatches = [key for key in actual if _json_bytes(actual[key]) != _json_bytes(claimed[key])]
    _require(not mismatches, f"Primary Coarse replay mismatch for {', '.join(mismatches)}")


def _task_claims(name, mode, entry, method, task_spec, fixed):
    """Associate every finite claim with its exact policy reference."""
    refs = entry["policy_sha256s"]
    _require(all(ref is None or isinstance(ref, str) and len(ref) == 64 for ref in refs.values()),
             "Invalid policy digest")
    _require(isinstance(entry["solver_status"], str) and entry["solver_status"] != "failed", "Missing solver status")
    timing_names = TIMINGS[1:] if name == CE else TIMINGS
    _require(all(_number(entry[key]) and entry[key] >= 0 for key in timing_names), "Invalid query timings")
    if name == CE:
        _require(set(refs) == {"CE"} and refs["CE"], "Missing CE deployment")
        _require(not any(key in entry for key in (*LOWERS, *UPPERS)), "Unexpected CE certificate")
        return "CE", {}, {"CE": {}}
    if name == OPTION_A:
        _require(set(refs) == {"anchor", "replanned", "deployed"} and all(refs.values())
                 and refs["replanned"] == refs["deployed"], "Missing Option A anchor or selected policy")
        _require(all(_number(entry[key]) for key in ("L", "L_row", "U", "selected_hi", "anchor_hi"))
                 and entry["L"] == entry["L_row"] and entry["L_direct"] is None
                 and entry["selected_hi"] == entry["U"] <= entry["anchor_hi"],
                 "Option A selected certificate or lower endpoint mismatch")
        _require(type(entry["iterations"]) is int and 0 <= entry["iterations"] <= 2,
                 "Option A exceeded the frozen solver rounds")
        return "deployed", {"L": entry["L"], "L_row": entry["L_row"]}, {
            "deployed": {"U": entry["U"]}, "anchor": {"anchor_hi": entry["anchor_hi"]},
            "replanned": {"selected_hi": entry["selected_hi"]},
        }

    _require(set(refs) == set(CANDIDATES) and refs["deployed"] and refs["row"],
             "Missing deployed or best row-only policy")
    lowers = {key: entry[key] for key in LOWERS}
    _require(all(map(_number, lowers.values())) and entry["L"] == max(entry["L_direct"], entry["L_row"]),
             "Non-finite or inconsistent lower bounds")
    bounds = {key: entry[key] for key in UPPERS}
    _require(all(value is None or _number(value) for value in bounds.values())
             and all(_number(bounds[key]) for key in ("U", "U_row")) and entry["L"] <= entry["U"],
             "Non-finite or unordered deployment certificates")
    cache_key = _json_sha256([
        method["config_sha256"], method["planner_dataset_sha256"], task_spec["s0"],
        task_spec["goal_mask_sha256"], repr(0.0), True,
    ])
    _require(entry["cache_key_sha256"] == cache_key, "Lower-bound cache binding mismatch")
    rounds, wanted = (("effective_improvement_rounds", fixed["full_improvement_rounds"]) if mode == FULL
                      else ("effective_polish_rounds", fixed["coarse_polish_rounds"]))
    _require(type(entry[rounds]) is int and entry[rounds] == wanted, "Frozen solver rounds mismatch")
    if mode == FULL:
        proposals = entry["improvement_proposals_evaluated"]
        _require(type(proposals) is int and 0 <= proposals <= entry[rounds],
                 "Improvement proposal count exceeds frozen solver rounds or is invalid")
    _require(type(entry["one_step_lower_fallback"]) is bool, "Missing lower-bound fallback flag")

    breakdown = entry["candidate_breakdown"]
    _require(set(breakdown) == {"row_cand", "map_cand"}, "Missing candidate breakdown")
    candidate_uppers = {}
    for role, available_key, upper_key in (
        ("row_cand", "row_cand_available", "U_row_cand"), ("map_cand", "map_available", "U_map_cand"),
    ):
        upper = bounds[upper_key]
        info = breakdown[role]
        endpoints = {key: info[key] for key in ("U_row", "U_global", "U_tabular_row", "U_struct_row")}
        _require(all(value is None or _number(value) for value in endpoints.values()),
                 "Invalid candidate bound")
        if "U_best" in info:
            _require(info["U_best"] == upper, "Candidate best upper mismatch")
        _require(upper == min((endpoints["U_row"], endpoints["U_global"]), key=_upper_order),
                 "Candidate upper is inconsistent with its certificates")
        _require(entry[available_key] is (refs[role] is not None and upper is not None),
                 "Candidate availability mismatch")
        _require(refs[role] or all(value is None for value in endpoints.values()),
                 "Candidate certificates without policy")
        candidate_uppers[role] = {upper_key: upper, **endpoints}

    winner = ("map_cand" if _upper_order(bounds["U_map_cand"]) < _upper_order(bounds["U_row_cand"])
              else "row_cand")
    label = "map" if winner == "map_cand" else "row_robust"
    selected = breakdown[winner]
    _require(entry["selected_candidate"] == label and refs["deployed"] == refs[winner]
             and bounds["U"] == candidate_uppers[winner][f"U_{winner}"]
             and all(bounds[key] == selected[key] for key in ("U_global", "U_tabular_row", "U_struct_row"))
             and entry["occupancy_unobs_kl_hi"] == selected.get("unobs_kl_hi"),
             "Deployed policy or selected certificate violates the frozen selection rule")
    row_winner = min(("row_cand", "map_cand"), key=lambda role: _upper_order(breakdown[role]["U_row"]))
    _require(bounds["U_row"] == breakdown[row_winner]["U_row"] and refs["row"] == refs[row_winner]
             and bounds["U_map_global"] == breakdown["map_cand"]["U_global"]
             and entry["global_upper_fallback"] is (bounds["U_global"] is None),
             "Best row-only or MAP global certificate mismatch")
    candidate_uppers["map_cand"]["U_map_global"] = bounds["U_map_global"]
    return "deployed", lowers, {
        "deployed": {key: bounds[key] for key in ("U", "U_global", "U_tabular_row", "U_struct_row")},
        "row": {"U_row": bounds["U_row"]}, **candidate_uppers,
    }


def _upper_order(value):
    return math.inf if value is None else value


def _policy_admissible(pi, support, gm, s0):
    return _reachable_policy_rows(pi, support, gm, s0) is not None


def _audit_task(env, true_support, task_spec, gm, records, archive, errors, counts):
    label = f"task {task_spec['task_index']}"
    s0 = task_spec["s0"]
    all_lowers = [value for record in records for value in record["lowers"].values()]
    endpoints_by_policy = defaultdict(set)
    for record in records:
        for role, digest in record["refs"].items():
            if digest is not None:
                endpoints_by_policy[digest].update(
                    value for value in record["uppers"][role].values() if value is not None
                )
    if not records:
        return
    try:
        optimum = _checked_interval(certify_true_optimal_value_interval(
            env, gm, 0.0, s0, endpoints=_escalation_endpoints(all_lowers, -math.inf),
        ))
    except AUDIT_ERRORS as exc:
        errors.append(f"{label} optimal oracle: {exc}")
        return

    policy_audits = {}
    for digest, endpoints in endpoints_by_policy.items():
        policy_audit = {}
        policy_audits[digest] = policy_audit
        try:
            sealed = archive[digest]
            _require(sealed["sha256"] == digest and sealed["shape"] == [
                len(gm) - int(gm.sum()), len(gm)
            ], "Policy archive key or shape mismatch")
            pi = deserialize_policy_csr(sealed)
            admissible = _policy_admissible(pi, true_support, gm, s0)
            policy_audit["support_and_properness"] = PASS if admissible else VIOLATION
            if admissible:
                policy_audit["J_interval"] = _checked_interval(certify_true_policy_value_interval(
                    env, pi, gm, 0.0, s0, endpoints=_escalation_endpoints(endpoints, math.inf),
                ), allow_unresolved=True)
        except AUDIT_ERRORS as exc:
            errors.append(f"{label} policy {digest}: {type(exc).__name__}: {exc}")

    for record in records:
        entry = record["verified"]
        _record_interval(entry, "V_star_interval", optimum)
        entry["lower_checks"] = check = {
            key: _lower_check(value, optimum) for key, value in record["lowers"].items()
        }
        counts.update(check.values())
        entry["policies"] = {}
        for role, digest in record["refs"].items():
            if digest is None:
                continue
            audit = policy_audits[digest]
            verified_policy = {"policy_sha256": digest}
            entry["policies"][role] = verified_policy
            if "support_and_properness" in audit:
                admissibility = audit["support_and_properness"]
                verified_policy["support_and_properness"] = admissibility
                counts[admissibility] += 1
            if "J_interval" not in audit:
                continue
            interval = audit["J_interval"]
            unresolved = interval == (-math.inf, math.inf)
            # Properness and admissibility give V* <= J. Also require the two oracle
            # enclosures to be consistent with that ordering.
            optimality = UNDECIDED if unresolved else (PASS if optimum[0] <= interval[1] else VIOLATION)
            upper_checks = {key: _upper_check(interval, value)
                            for key, value in record["uppers"][role].items() if value is not None}
            counts[optimality] += 1
            counts.update(upper_checks.values())
            verified_policy.update(optimality=optimality, upper_checks=upper_checks)
            if unresolved:
                verified_policy["J_interval"] = [None, None]
            else:
                _record_interval(verified_policy, "J_interval", interval)
            if role == record["deployment"]:
                if "U" in entry:
                    entry["W"] = entry["U"] - entry["L"]
                if unresolved:
                    continue
                cost = _midpoint(interval)
                entry.update(J=cost, regret=cost - _midpoint(optimum))
                if "U" in entry:
                    entry["U_minus_J"] = entry["U"] - cost


def _verify_map(spec, *, output, protocol, protocol_sha256, file_hashes, gate_receipt_sha256=None):
    fixed = protocol["fixed_environment_and_sample"]
    receipt_name, archive_name = _artifact_names(spec)
    errors = []
    counts = Counter()
    result = {**spec, "integrity_error_details": errors, "methods": {}, "cost_witnesses": {},
              "post_seal_finite_feature_transition_contract": {},
              "sealed_artifact_sha256": {name: file_hashes[name] for name in (receipt_name, archive_name)}}
    try:
        raw = (output / receipt_name).read_bytes()
        _require(_bytes_sha(raw) == file_hashes[receipt_name], "Sealed map receipt SHA-256 mismatch")
        receipt = _read_json_bytes(raw)
        _require(receipt["protocol_sha256"] == protocol_sha256
                 and all(receipt[key] == value for key, value in spec.items()), "Map receipt binding mismatch")
        if gate_receipt_sha256 is not None:
            _require(receipt.get(GATE_DIGEST) == gate_receipt_sha256,
                     "Map receipt confirmation gate receipt SHA-256 mismatch")
        else:
            _require(GATE_DIGEST not in receipt, "Unexpected confirmation gate digest in ungated map receipt")
        archive_raw = (output / archive_name).read_bytes()
        _require(receipt["sealed_policies_archive"] == archive_name
                 and receipt["sealed_policies_archive_sha256"] == file_hashes[archive_name]
                 and _bytes_sha(archive_raw) == file_hashes[archive_name], "Map archive binding mismatch")
        archive = _read_json_bytes(gzip.decompress(archive_raw))
        _require(type(archive) is dict and len(archive) == receipt["sealed_policy_count"],
                 "Sealed policy count mismatch")

        env = build_curved_3d_cave_env(seed=spec["map_seed"], gn=fixed["gn"])
        split = _collect_passive_splits(
            env, total_steps=fixed["steps_per_map"], prefix_fracs=(fixed["track2b_prefix_frac"],),
            episode_len=fixed["episode_len"], seed=spec["acquisition_seed"],
        )[0]
        tasks = sample_unseen_goal_tasks(
            env, n_tasks=fixed["tasks_per_map"], seed=spec["task_seed"],
            goal_radius_nodes=fixed["goal_radius_nodes"], avoid_states=fixed["avoid_states"],
        )
        coords = np.asarray(env.coords, dtype="<f8")
        fingerprints = _map_fingerprints(coords, split, tasks, fixed)
        for key, value in fingerprints.items():
            _require(receipt[key] == value, f"Independent replay mismatch for {key}")
        result.update(fingerprints)
        _require(_number(receipt["acquisition_ms"]) and receipt["acquisition_ms"] >= 0, "Invalid acquisition timing")
        result["acquisition_ms"] = receipt["acquisition_ms"]
        _require(set(receipt["methods"]) == set(METHOD_MODES), "Incomplete method roster")
        if receipt["errors"]:
            errors.append("Sealed learner recorded task failures")

        true_support = (env.P_true > 0).astype(float).tocsr()
        # Check the public envelope post-seal, before auditing the radius-only lower bounds.
        radius_support = build_local_radius_support_csr(coords, _public_radius(fixed))
        _require((true_support != true_support.multiply(radius_support)).nnz == 0,
                 "True collision support exceeds the frozen public radius")

        by_task = [[] for _ in tasks]
        all_refs = set()
        split_diagnostics = _split_diagnostics(split)
        for name, modes in METHOD_MODES.items():
            method = receipt["methods"][name]
            verified_method = {mode: [] for mode in modes}
            result["methods"][name] = verified_method
            replay_planner = None
            try:
                _require(not method["errors"], f"Learner method failed: {method['errors']}")
                config = method["effective_config"]
                expected, dataset_hash = _expected_config_fields(name, coords, true_support, fingerprints, fixed)
                _require(_json_sha256(config) == method["config_sha256"] and
                         all(key in config and config[key] == value for key, value in expected.items()),
                         "Effective method configuration mismatch")
                _require((set(config) == set(expected) if dataset_hash is None else
                          method["planner_dataset_sha256"] == dataset_hash), "Planner input binding mismatch")
                _require(all(method[key] == value for key, value in split_diagnostics.items()),
                         "Prefix/suffix diagnostics mismatch")
                _require(_number(method["offline_init_ms"]) and method["offline_init_ms"] >= 0, "Invalid initialization timing")
                for prefix in ("cost", "trans"):
                    _require(type(method[f"{prefix}_gof_fallback"]) is bool
                             and type(method[f"{prefix}_gof_passed"]) in (bool, type(None))
                             and isinstance(method[f"{prefix}_gof_reason"], (str, type(None))),
                             "Invalid GoF diagnostics")
                verified_method.update({key: value for key, value in method.items()
                                        if key not in modes and key != "errors"})
                if name in (TABULAR, KNOWN, RADIUS, OPTION_A, CE):
                    expected_tab_gof = {
                        "cost_gof_passed": None, "cost_gof_fallback": False,
                        "cost_gof_reason": None if name == CE else "tabular_kt",
                        "trans_gof_passed": None, "trans_gof_fallback": False,
                        "trans_gof_reason": None if name == CE else "tabular_row_kl_cp",
                    }
                    _require(all(method[k] == v for k, v in expected_tab_gof.items()),
                             "Tabular GoF diagnostics mismatch")
                if name in (KNOWN, TRACK_2A, TRACK_2B):
                    replay_planner = _replay_planner(name, split, coords, true_support, fixed)
                    _require(_json_bytes(replay_planner.effective_config) == _json_bytes(config),
                             "Independent planner configuration mismatch")
                if name in (TRACK_2A, TRACK_2B):
                    replayed_gof = {
                        "cost_gof_passed": bool(replay_planner.cost_cert.gof_passed),
                        "cost_gof_fallback": bool(replay_planner.cost_cert.gof_fallback_triggered),
                        "cost_gof_reason": str(replay_planner.cost_cert.gof_reason),
                        "trans_gof_passed": bool(replay_planner.trans_cert.gof_passed),
                        "trans_gof_fallback": bool(replay_planner.trans_cert.gof_fallback_triggered),
                        "trans_gof_reason": str(replay_planner.trans_cert.gof_reason),
                    }
                    gof_mismatches = [key for key, value in replayed_gof.items() if method[key] != value]
                    if gof_mismatches:
                        errors.append(
                            f"{name}: GoF diagnostics mismatch against reconstructed planner "
                            f"for {', '.join(gof_mismatches)}"
                        )
                    witness = _cost_witness(env, config)
                    result["cost_witnesses"][name] = witness
                    # Only the independently reconstructed cost certificate decides whether
                    # a failed structural witness is exempted by a genuine tabular fallback.
                    if not witness["passed"] and not replay_planner.cost_cert.gof_fallback_triggered:
                        errors.append(f"{name}: finite-feature cost contract was not verified")
            except AUDIT_ERRORS as exc:
                errors.append(f"{name}: {exc}")

            if name in (TRACK_2A, TRACK_2B):
                try:
                    _require(replay_planner is not None, "Independent planner unavailable for transition witness")
                    witness = _post_seal_transition_witness(
                        env.P_true, replay_planner.trans_cert, replay_planner.effective_config,
                    )
                    witness = _seal_value(witness)
                except AUDIT_ERRORS as exc:
                    witness = {"passed": False, "reason": f"{type(exc).__name__}: {exc}"}
                result["post_seal_finite_feature_transition_contract"][name] = witness

            if modes == (FULL, COARSE):
                for index, (s0, gm) in enumerate(tasks):
                    try:
                        left, right = method[FULL][index], method[COARSE][index]
                        differences = [key for key in SHARED_LOWER_FIELDS
                                       if _json_bytes(left[key]) != _json_bytes(right[key])]
                        _require(not differences, f"Full/Coarse shared lower mismatch for {', '.join(differences)}")
                    except AUDIT_ERRORS as exc:
                        errors.append(f"{name}/task {index}: {exc}")
                    if name in (KNOWN, TRACK_2A) and replay_planner is not None:
                        try:
                            _check_primary_replay(replay_planner, method[COARSE][index], s0, gm, fixed)
                        except AUDIT_ERRORS as exc:
                            errors.append(f"{name}/{COARSE}/task {index}: {exc}")

            for mode in modes:
                entries = method[mode]
                _require(len(entries) == len(tasks), f"Incomplete {name}/{mode} task roster")
                for task_spec, entry in zip(fingerprints["task_specs"], entries):
                    index, s0 = task_spec["task_index"], task_spec["s0"]
                    checked = {"task_index": index, "s0": s0}
                    verified_method[mode].append(checked)
                    try:
                        _require(entry["task_index"] == index and entry["s0"] == s0, "Task slot mismatch")
                        _require(not entry["errors"], f"Learner task failed: {entry['errors']}")
                        deployment, lowers, uppers = _task_claims(name, mode, entry, method, task_spec, fixed)
                        refs = entry["policy_sha256s"]
                        all_refs.update(ref for ref in refs.values() if ref is not None)
                        checked.update({key: entry[key] for key in (
                            *LOWERS, "U", *METHOD_TIMINGS, *FALLBACK_FIELDS,
                            "occupancy_unobs_kl_hi", "map_available", "selected_candidate",
                        ) if key in entry})
                        by_task[index].append({
                            "verified": checked, "deployment": deployment, "refs": refs,
                            "lowers": lowers, "uppers": uppers,
                        })
                    except AUDIT_ERRORS as exc:
                        errors.append(f"{name}/{mode}/task {index}: {exc}")
        _require(set(archive) == all_refs, "Archive differs from the set of referenced policies")
        for task_spec, (_, gm), records in zip(fingerprints["task_specs"], tasks, by_task):
            _audit_task(env, true_support, task_spec, gm, records, archive, errors, counts)
    except AUDIT_ERRORS as exc:
        errors.append(f"Map replay: {type(exc).__name__}: {exc}")
    result.update(
        full_roster_valid=not errors,
        zero_slack_violations=counts[VIOLATION], undecided_checks=counts[UNDECIDED],
        integrity_errors=len(errors), check_counts={key: counts[key] for key in (PASS, VIOLATION, UNDECIDED)},
    )
    _write(output / f"map_{spec['map_seed']}_verified.json", result)
    return result


def _sign_test_p_value(wins, maps):
    _require(0 <= wins <= maps and maps > 0, "Invalid sign-test counts")
    return sum(math.comb(maps, k) for k in range(wins, maps + 1)) / 2**maps


def _mean(values):
    return statistics.mean(values) if values else None


def _width(entry):
    return Fraction(entry["U"]) - Fraction(entry["L"])


def _summarize_rows(records, expected_n):
    metrics = {}
    for field in (*SUMMARY_METRICS[:-1], *METHOD_TIMINGS, "occupancy_unobs_kl_hi"):
        values = [row[field] for row in records if _number(row.get(field))]
        metrics[field] = _mean(values) if len(values) == expected_n else None
        if field == "occupancy_unobs_kl_hi":
            metrics[field] = _mean(values)
            metrics["occupancy_unobs_kl_n"] = len(values)
    widths = [_width(row) for row in records if _number(row.get("W"))]
    metrics["W"] = float(statistics.mean(widths)) if len(widths) == expected_n else None
    available = sum(row.get("map_available") is True for row in records)
    selected = sum(row.get("selected_candidate") == "map" for row in records)
    return {
        "n_tasks": expected_n, "n_verified_deployments": sum("J" in row for row in records),
        **metrics, "n_certified_widths": len(widths),
        "width_at_most": {str(threshold): sum(w <= Fraction(str(threshold)) for w in widths)
                          for threshold in WIDTH_THRESHOLDS} if len(widths) == expected_n else None,
        "map_available": available, "map_selected": selected,
        "map_availability_rate": available / expected_n if len(records) == expected_n and
        all("map_available" in row for row in records) else None,
        "map_selection_rate": selected / expected_n if len(records) == expected_n and
        all("map_available" in row for row in records) else None,
        "fallbacks": {key: sum(row.get(key) is True for row in records) for key in FALLBACK_FIELDS},
    }


def _entries(result, method, mode):
    return result["methods"].get(method, {}).get(mode, [])


def _compare_widths(left, right, n_tasks):
    if not (len(left) == len(right) == n_tasks and all(_number(row.get("W")) for row in (*left, *right))):
        return None
    denominator = sum(map(_width, right))
    if denominator <= 0:
        return None
    return sum(map(_width, left)) / denominator


def _pooled_map_diagnostics(maps, n_maps, fixed):
    initialization = {}
    for name in METHOD_MODES:
        methods = [result["methods"].get(name, {}) for result in maps]
        times = [method["offline_init_ms"] for method in methods if "offline_init_ms" in method]
        initialization[name] = {
            "mean_offline_init_ms": _mean(times) if len(times) == n_maps else None,
            "cost_gof_fallback_maps": sum(method.get("cost_gof_fallback") is True for method in methods),
            "trans_gof_fallback_maps": sum(method.get("trans_gof_fallback") is True for method in methods),
        }
    acquisition = [result["acquisition_ms"] for result in maps if "acquisition_ms" in result]
    split = [result["methods"].get(TRACK_2B, {}) for result in maps]
    prefix = {}
    if len(split) == n_maps and all("raw_o1_hits" in method for method in split):
        suffix_steps = fixed["steps_per_map"] - int(round(fixed["steps_per_map"] * fixed["track2b_prefix_frac"]))
        hits = sum(method["raw_o1_hits"] for method in split)
        prefix = {
            "mean_map_median_prefix_visits": _mean([method["median_prefix_visits"] for method in split]),
            "mean_map_median_prefix_degree": _mean([method["median_prefix_degree"] for method in split]),
            "raw_o1_hits": hits,
            "effective_conditional_hits": sum(method["effective_conditional_hits"] for method in split),
            "suffix_escape_rate": 1.0 - hits / (n_maps * suffix_steps),
        }
    return {"methods": initialization, "track2b_split": prefix,
            "mean_acquisition_ms": _mean(acquisition) if len(acquisition) == n_maps else None}


def _aggregate(protocol, maps, errors, protocol_sha256, file_hashes, min_wins):
    roster = protocol["map_specs"]
    n_maps = len(roster)
    n_tasks = protocol["fixed_environment_and_sample"]["tasks_per_map"]
    map_index = {m["map_index"]: m for m in maps}
    roster_valid = len(map_index) == len(maps) == n_maps and all(
        m.get("full_roster_valid") and all(m.get(key) == value for key, value in spec.items())
        for spec in roster for m in [map_index.get(spec["map_index"], {})]
    )
    if roster_valid:
        roster_valid = all(len({m[key] for m in maps}) == n_maps
                           for key in ("geometry_sha256", "dataset_sha256", "task_roster_sha256"))
        if not roster_valid:
            errors.append("Repeated geometry, dataset, or task roster across confirmation maps")

    per_map = []
    pooled_rows = defaultdict(list)
    ratios = []
    for result in maps:
        table = {}
        a_comparisons = {}
        b_comparisons = {}
        for name, modes in METHOD_MODES.items():
            method = result["methods"].get(name, {})
            table[name] = {"modes": {}}
            for mode in modes:
                rows = method.get(mode, [])
                table[name]["modes"][mode] = _summarize_rows(rows, n_tasks)
                pooled_rows[name, mode].extend(rows)
            table[name].update({key: method[key] for key in (
                "offline_init_ms", "cost_gof_fallback", "trans_gof_fallback", "cost_gof_reason", "trans_gof_reason",
                "median_prefix_visits", "median_prefix_degree", "raw_o1_hits", "effective_conditional_hits",
                "suffix_escape_rate",
            ) if key in method})
        for mode in (COARSE, FULL):
            ours = _entries(result, TRACK_2A, mode)
            option_a = _entries(result, OPTION_A, TASKS)
            ratio_a = _compare_widths(ours, option_a, n_tasks)
            ratio_b = _compare_widths(_entries(result, TRACK_2B, mode), _entries(result, RADIUS, mode), n_tasks)
            a_method = table[TRACK_2A]["modes"][mode]
            a_option = table[OPTION_A]["modes"][TASKS]
            a_comparisons[mode] = {
                "width_ratio": None if ratio_a is None else float(ratio_a),
                "J_difference": (a_method["J"] - a_option["J"]
                                 if a_method["J"] is not None and a_option["J"] is not None else None),
            }
            b_comparisons[mode] = {"width_ratio": None if ratio_b is None else float(ratio_b)}
        ratio = _compare_widths(_entries(result, TRACK_2A, COARSE), _entries(result, KNOWN, COARSE), n_tasks)
        if ratio is not None:
            ratios.append(ratio)
        per_map.append({
            "map_index": result["map_index"], "map_seed": result["map_seed"],
            "primary_ratio": None if ratio is None else float(ratio),
            "primary_win": None if ratio is None else ratio < Fraction(1, 2),
            "track2a_vs_option_a": a_comparisons, "track2b_vs_radius": b_comparisons,
            "methods": table, "post_seal_finite_feature_cost_contract": result["cost_witnesses"],
            "post_seal_finite_feature_transition_contract": result["post_seal_finite_feature_transition_contract"],
            "acquisition_ms": result.get("acquisition_ms"),
        })

    pooled = {name: {mode: _summarize_rows(pooled_rows[name, mode], n_maps * n_tasks)
                     for mode in modes} for name, modes in METHOD_MODES.items()}
    pooled_comparisons = {}
    for mode in (COARSE, FULL):
        ratio_a = _compare_widths(pooled_rows[TRACK_2A, mode], pooled_rows[OPTION_A, TASKS], n_maps * n_tasks)
        ratio_b = _compare_widths(pooled_rows[TRACK_2B, mode], pooled_rows[RADIUS, mode], n_maps * n_tasks)
        a_cost, a_baseline = pooled[TRACK_2A][mode]["J"], pooled[OPTION_A][TASKS]["J"]
        pooled_comparisons[mode] = {
            "track2a_vs_option_a_width_ratio": None if ratio_a is None else float(ratio_a),
            "track2a_vs_option_a_J_difference": None if None in (a_cost, a_baseline) else a_cost - a_baseline,
            "track2b_vs_radius_width_ratio": None if ratio_b is None else float(ratio_b),
        }
    complete_ratios = len(ratios) == n_maps
    if roster_valid and not complete_ratios:
        errors.append("Undefined primary ratio on required map")
    wins = sum(ratio < Fraction(1, 2) for ratio in ratios) if complete_ratios else None
    violations = sum(m["zero_slack_violations"] for m in maps)
    undecided = sum(m["undecided_checks"] for m in maps)
    integrity = len(errors) + sum(m["integrity_errors"] for m in maps)
    passed = (roster_valid and violations == undecided == integrity == 0
              and wins is not None and wins >= min_wins)
    return {
        "study": protocol["study"], "protocol_sha256": protocol_sha256,
        "sealed_artifact_sha256": file_hashes, "certificate_event_declaration": protocol["certificate_event_declaration"],
        "integrity_error_details": errors, "zero_slack_violations": violations,
        "undecided_checks": undecided, "integrity_errors": integrity,
        "primary_endpoint": {
            **protocol["primary_endpoint"], "n_maps": n_maps, "n_maps_lt_0p50": wins,
            "p_value": _sign_test_p_value(wins, n_maps) if complete_ratios else None,
            "equal_weight_mean_R_m": float(statistics.mean(ratios)) if complete_ratios else None,
            "pooled_mean_width_track2a": pooled[TRACK_2A][COARSE]["W"],
            "pooled_mean_width_tabular_multistep_known": pooled[KNOWN][COARSE]["W"],
        },
        "confirmation": {"status": PASS if passed else "FAIL", "full_roster_valid": roster_valid},
        "per_map": per_map, "pooled": pooled, "pooled_comparisons": pooled_comparisons,
        "pooled_map_diagnostics": _pooled_map_diagnostics(maps, n_maps, protocol["fixed_environment_and_sample"]),
    }


def _fmt(value):
    if value is None:
        return "—"
    return f"{value:.8g}" if isinstance(value, float) else str(value)


def _table_row(values):
    return "| " + " | ".join(map(_fmt, values)) + " |"


def _report(summary):
    primary = summary["primary_endpoint"]
    n_maps = primary["n_maps"]
    lines = [
        "# Option B E2 Confirmation", "",
        f"**{summary['confirmation']['status']}** · Full roster valid "
        f"{summary['confirmation']['full_roster_valid']} · {summary['zero_slack_violations']} violations · "
        f"{summary['undecided_checks']} undecided · {summary['integrity_errors']} integrity errors", "",
        summary["certificate_event_declaration"], "",
        "## Primary endpoint", "",
        primary.get("metric", ""), "", primary.get("decision_rule", ""), "",
        f"- Wins below 0.50 · {_fmt(primary['n_maps_lt_0p50'])}/{n_maps}",
        f"- Exact one-sided sign-test p-value · {_fmt(primary['p_value'])}",
        f"- Equal-weight mean map ratio · {_fmt(primary['equal_weight_mean_R_m'])}",
        f"- Pooled Coarse-SPQL mean widths · 2A {_fmt(primary['pooled_mean_width_track2a'])} · "
        f"known tabular {_fmt(primary['pooled_mean_width_tabular_multistep_known'])}", "",
        "## Paired width ratios and cost differences", "",
        "2A cost differences are relative to Option A RowReplan. 2B width ratios use the radius comparator.", "",
        _table_row(("Map", "2A / known Coarse", "2A / Option A Coarse", "2A / Option A Full",
                    "2A Coarse ΔJ", "2A Full ΔJ", "2B / radius Coarse", "2B / radius Full")),
        _table_row(("---",) * 8),
    ]
    for item in summary["per_map"]:
        a, b = item["track2a_vs_option_a"], item["track2b_vs_radius"]
        lines.append(_table_row((item["map_seed"], item["primary_ratio"], a[COARSE]["width_ratio"],
                                 a[FULL]["width_ratio"], a[COARSE]["J_difference"], a[FULL]["J_difference"],
                                 b[COARSE]["width_ratio"], b[FULL]["width_ratio"])))
    coarse, full = (summary["pooled_comparisons"][mode] for mode in (COARSE, FULL))
    lines.append(_table_row(("Pooled", None, coarse["track2a_vs_option_a_width_ratio"],
                             full["track2a_vs_option_a_width_ratio"], coarse["track2a_vs_option_a_J_difference"],
                             full["track2a_vs_option_a_J_difference"], coarse["track2b_vs_radius_width_ratio"],
                             full["track2b_vs_radius_width_ratio"])))
    lines.extend(["", "## Secondary endpoints by map and pooled", "",
                  "Policy costs and regret use oracle interval midpoints. Candidate checks use interval endpoints.", ""])
    metric_header = ("Method", "Mode", "Verified", *SUMMARY_METRICS, "W ≤ .15 / 10 / 15 / 20",
                     "MAP avail.", "MAP selected", "Lower / global / RowReplan fallbacks")
    timing_header = ("Method", "Mode", "Lower ms", "Policy ms", "Single ms", "Amortized ms", "Anchor ms",
                     "RowReplan ms", "Certificate ms", "Policy evaluation ms", "Greedy ms")
    mode_labels = {COARSE: "Coarse-SPQL", FULL: "Full-Res", TASKS: "—"}
    scopes = [(str(item["map_seed"]), {name: row["modes"] for name, row in item["methods"].items()})
              for item in summary["per_map"]] + [("Pooled", summary["pooled"])]
    for scope, methods in scopes:
        lines.extend([f"### {scope}", "", _table_row(metric_header), _table_row(("---",) * len(metric_header))])
        for name, modes in methods.items():
            for mode, row in modes.items():
                widths = row["width_at_most"]
                width_counts = None if widths is None else " / ".join(str(widths[str(t)]) for t in WIDTH_THRESHOLDS)
                lines.append(_table_row((
                    name, mode_labels[mode], f"{row['n_verified_deployments']}/{row['n_tasks']}",
                    *(row[field] for field in SUMMARY_METRICS), width_counts,
                    row["map_availability_rate"], row["map_selection_rate"],
                    " / ".join(str(row["fallbacks"][key]) for key in FALLBACK_FIELDS),
                )))
        lines.extend(["", _table_row(timing_header), _table_row(("---",) * len(timing_header))])
        for name, modes in methods.items():
            for mode, row in modes.items():
                lines.append(_table_row((name, mode_labels[mode], *(row[key] for key in METHOD_TIMINGS))))
        lines.append("")
    lines.extend(["## Acquisition, Track 2B escape diagnostics, and structural cost witnesses", "",
                  _table_row(("Map", "Acquisition ms", "2B prefix visits median", "2B prefix degree median",
                              "2B raw hits", "2B effective hits", "2B suffix escape rate", "2B Coarse KL",
                              "2B Full KL", "2A witness", "2B witness")),
                  _table_row(("---",) * 11)])
    for item in summary["per_map"]:
        b = item["methods"][TRACK_2B]
        witnesses = item["post_seal_finite_feature_cost_contract"]
        witness_strings = []
        for name in (TRACK_2A, TRACK_2B):
            witness = witnesses.get(name, {})
            witness_strings.append(
                f"{_fmt(witness.get('passed'))} (norm {_fmt(witness.get('w_norm_hi'))}, "
                f"tail ratio {_fmt(witness.get('max_tail_ratio'))})"
            )
        penalty = [b["modes"][mode]["occupancy_unobs_kl_hi"] for mode in (COARSE, FULL)]
        lines.append(_table_row((item["map_seed"], item["acquisition_ms"], b.get("median_prefix_visits"),
                                 b.get("median_prefix_degree"), b.get("raw_o1_hits"),
                                 b.get("effective_conditional_hits"), b.get("suffix_escape_rate"),
                                 *penalty, *witness_strings)))
    diagnostics = summary["pooled_map_diagnostics"]
    split = diagnostics["track2b_split"]
    pooled_b = summary["pooled"][TRACK_2B]
    lines.append(_table_row(("Pooled", diagnostics["mean_acquisition_ms"],
                             split.get("mean_map_median_prefix_visits"), split.get("mean_map_median_prefix_degree"),
                             split.get("raw_o1_hits"), split.get("effective_conditional_hits"),
                             split.get("suffix_escape_rate"),
                             *(pooled_b[mode]["occupancy_unobs_kl_hi"] for mode in (COARSE, FULL)), None, None)))
    lines.extend(["", "The pooled acquisition time and prefix medians average the per-map values.", ""])

    lines.extend(["", "### Planner initialization and GoF fallbacks", "",
                  _table_row(("Map", "Method", "Initialization ms", "Cost fallback", "Transition fallback")),
                  _table_row(("---",) * 5)])
    for item in summary["per_map"]:
        for name, row in item["methods"].items():
            lines.append(_table_row((item["map_seed"], name, row.get("offline_init_ms"),
                                     row.get("cost_gof_fallback"), row.get("trans_gof_fallback"))))
    for name, row in diagnostics["methods"].items():
        lines.append(_table_row(("Pooled", name, row["mean_offline_init_ms"],
                                 row["cost_gof_fallback_maps"], row["trans_gof_fallback_maps"])))
    lines.append("")
    if summary["integrity_error_details"]:
        lines.extend(["## Integrity errors", ""])
        lines.extend("- " + detail.replace("\n", " ") for detail in summary["integrity_error_details"])
        lines.append("")
    return "\n".join(lines)


def _verify(output, max_workers=8, *, configuration=_configuration, min_wins=7,
            expected_protocol_sha256=None, expected_sealed_manifest_sha256=None,
            expected_gate_receipt_sha256=None):
    with _directory_lock(output):
        manifest_path = output / "sealed_manifest.json"
        if not manifest_path.exists() and not (output / "summary_verified.json").exists():
            raise FileNotFoundError(f"Sealed manifest is missing: {manifest_path}")
        protocol_sha256, file_hashes, maps, errors = None, {}, [], []
        protocol = None
        manifest_sha = None
        gate_binding = {}
        try:
            protocol, protocol_sha256 = _load_protocol(output, configuration)
            raw = manifest_path.read_bytes()
            manifest_sha = _bytes_sha(raw)
            for name, expected, actual in (
                ("protocol", expected_protocol_sha256, protocol_sha256),
                ("sealed manifest", expected_sealed_manifest_sha256, manifest_sha),
            ):
                if expected is not None:
                    _require(_is_hex_digest(expected, 64) and expected == actual,
                             f"Expected {name} SHA-256 mismatch")
            manifest = _read_json_bytes(raw)
            gate_path = output / GATE_RECEIPT
            if (configuration is _configuration or GATE_DIGEST in manifest or gate_path.exists()
                    or expected_gate_receipt_sha256 is not None):
                gate_raw = gate_path.read_bytes()
                gate_binding[GATE_DIGEST] = _bytes_sha(gate_raw)
                if expected_gate_receipt_sha256 is not None:
                    _require(_is_hex_digest(expected_gate_receipt_sha256, 64)
                             and expected_gate_receipt_sha256 == gate_binding[GATE_DIGEST],
                             "Expected confirmation gate receipt SHA-256 mismatch")
                _require(manifest.get(GATE_DIGEST) == gate_binding[GATE_DIGEST],
                         "Confirmation gate receipt SHA-256 mismatch")
                _validate_gate_receipt(
                    _read_json_bytes(gate_raw), protocol, protocol_sha256,
                    trusted_gate_digest=expected_gate_receipt_sha256 is not None,
                )
            names = [name for spec in protocol["map_specs"] for name in _artifact_names(spec)]
            file_hashes = {name: _sha(output / name) for name in names}
            _require(manifest == {"protocol_sha256": protocol_sha256, "files": file_hashes, **gate_binding},
                     "Sealed manifest or artifact SHA-256 mismatch")
            worker = partial(_verify_map, output=output, protocol=protocol,
                             protocol_sha256=protocol_sha256, file_hashes=file_hashes,
                             gate_receipt_sha256=gate_binding.get(GATE_DIGEST))
            maps = _parallel_maps(worker, protocol["map_specs"], max_workers)
            current = {**configuration(protocol["entropy_hex"]), **{key: protocol[key] for key in GIT_FIELDS}}
            _require(_bytes_sha(_json_bytes(current)) == protocol_sha256
                     and _sha(output / "protocol.json") == protocol_sha256 and _sha(manifest_path) == manifest_sha
                     and (not gate_binding or _sha(gate_path) == gate_binding[GATE_DIGEST])
                     and all(_sha(output / name) == digest for name, digest in file_hashes.items()),
                     "Protocol, manifest, or sealed artifacts changed during verification")
        except AUDIT_ERRORS as exc:
            errors.append(f"{type(exc).__name__}: {exc}")
        if protocol is None:
            # Record a terminal failure even when the protocol cannot be parsed or trusted.
            protocol = {
                "study": "Option B Kriging-Green confirmation", "map_specs": [None] * 8,
                "fixed_environment_and_sample": {"tasks_per_map": 24}, "primary_endpoint": {},
                "certificate_event_declaration": "The frozen certificate event could not be established.",
            }
        summary = _aggregate(protocol, maps, errors, protocol_sha256, file_hashes, min_wins)
        summary["sealed_manifest_sha256"] = manifest_sha
        summary["expected_protocol_sha256"] = expected_protocol_sha256
        summary["expected_sealed_manifest_sha256"] = expected_sealed_manifest_sha256
        summary["expected_gate_receipt_sha256"] = expected_gate_receipt_sha256
        summary.update(gate_binding)
        summary["verified_map_sha256"] = {
            name: _sha(output / name)
            for result in maps for name in [f"map_{result['map_seed']}_verified.json"]
        }
        for result in maps:
            summary["integrity_error_details"].extend(
                f"Map {result['map_seed']}: {detail}" for detail in result["integrity_error_details"]
            )
        with _atomic_file(output / "REPORT_OPTION_B_CONFIRMATION.md") as stream:
            stream.write(_report(summary).encode())
        _write(output / "summary_verified.json", summary)
        return summary


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--max-workers", type=int, default=8)
    parser.add_argument("--expected-protocol-sha256")
    parser.add_argument("--expected-sealed-manifest-sha256")
    parser.add_argument("--expected-gate-receipt-sha256")
    args = parser.parse_args()
    if args.max_workers < 1:
        parser.error("--max-workers must be positive")
    try:
        summary = _verify(
            args.output, args.max_workers, expected_protocol_sha256=args.expected_protocol_sha256,
            expected_sealed_manifest_sha256=args.expected_sealed_manifest_sha256,
            expected_gate_receipt_sha256=args.expected_gate_receipt_sha256,
        )
    except OSError as exc:
        parser.exit(1, f"{exc}\n")
    print(summary["confirmation"]["status"])
    return 0 if summary["confirmation"]["status"] == PASS else 1


if __name__ == "__main__":
    raise SystemExit(main())
