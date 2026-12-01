"""Freeze the Option B confirmation protocol and seal learner-side map receipts."""
from __future__ import annotations

import argparse
from concurrent.futures import ProcessPoolExecutor
from contextlib import contextmanager
import fcntl
from functools import partial
import gzip
import hashlib
from io import StringIO
import json
import math
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import time

import numpy as np

from green_response.core import enforce_single_thread_env
from learned_portal_phase3 import compute_phase3_manifest
from learned_portal_phase3.baselines_and_contracts import (
    PlugInCEFullGraphPlanner,
    UncompressedSpectralSchurPACPlanner,
)
from learned_portal_phase3.row_confidence_study.row_kl_certificates import build_row_kl_confidence_table
from learned_portal_phase3.row_confidence_study.row_robust_planner import solve_row_robust_policy
from learned_portal_phase3.row_confidence_study.run_fixed_data_row_confidence_study import (
    same_event_value_lower_bound,
    verify_all_baselines_untouched,
)
from learned_portal_phase3.row_confidence_study.run_holdout_replanning import (
    SEEDS as FROZEN_E2_HOLDOUT_SEEDS,
)
from learned_portal_phase3.spql_core import build_curved_3d_cave_env, sample_unseen_goal_tasks

from .basis_and_priors import _collect_passive_splits
from .multistep_certificates_and_spql import (
    KrigingGreenSPQLPlanner,
    _canonical_policy_sha256,
    _dataset_sha256,
    _json_sha256,
    serialize_policy_csr,
)

ROOT = Path(__file__).resolve().parents[2]
DEV_DIR = ROOT / "retained_evidence/green_kriging_option_b_dev_round2"
DEV_REFERENCE = {
    "summary.json": "ff631745f388dd3809fce252eee6986319554baa9463f6ca1ccabb6467ebcb70",
    "REPORT_OPTION_B_DEV.md": "70bc2a88f118f7646bcd5df7eb54dbb36c11bf0fc1bf71962b3bccd490097e5c",
}
SEED_DOMAIN = "ACFQP/E2/option-b-kriging-green/fresh-confirmation/v1/"
SEED_MASK = 2**31 - 1000
STREAM_FIELDS = {"map": "map_seed", "acq": "acquisition_seed", "task": "task_seed"}

TABULAR = "regime_0_tabular"
KNOWN = "regime_0_tabular_multistep_known"
RADIUS = "regime_0_tabular_multistep_radius"
OPTION_A = "option_a_row_replan_2round"
TRACK_2A = "regime_b2_track2a"
TRACK_2B = "regime_b2_track2b"
CE = "plugin_ce_full_graph"
METHODS = (TABULAR, KNOWN, RADIUS, OPTION_A, TRACK_2A, TRACK_2B)
FULL, COARSE, TASKS = "full_res_tasks", "coarse_spql_tasks", "tasks"
METHOD_MODES = {name: (TASKS,) if name in (OPTION_A, CE) else (FULL, COARSE)
                for name in (*METHODS, CE)}
LOWERS = ("L", "L_direct", "L_row")
UPPERS = ("U", "U_global", "U_row", "U_tabular_row", "U_struct_row",
          "U_row_cand", "U_map_cand", "U_map_global")
TIMINGS = ("lower_bound_ms", "policy_solve_ms", "single_query_ms", "amortized_query_ms")
CANDIDATES = {
    "deployed": ("Pi_ext_csr", "policy_sha256"),
    "row": ("Pi_row_csr", "row_policy_sha256"),
    "row_cand": ("Pi_row_cand_csr", "row_cand_policy_sha256"),
    "map_cand": ("Pi_map_csr", "map_policy_sha256"),
}
FIXED = {
    "gn": 38, "steps_per_map": 460000, "episode_len": 100, "tasks_per_map": 24,
    "goal_radius_nodes": 12, "avoid_states": None, "delta_per_map": 0.05,
    "eps_tol": 0.15, "max_degree_bound": 8, "public_radius_mult": 1.05,
    "track2b_prefix_frac": 0.50, "full_improvement_rounds": 1, "coarse_polish_rounds": 0,
    "tie_break_rule": "row_robust_on_tie",
}
CERTIFICATE_EVENT = (
    "delta=0.05 is per map and per certified method. Each method's shared model event on that map "
    "covers all 24 tasks, candidate policies, and post-selection deployments. The 192 tasks are "
    "not independent coverage tests. No family-wise simultaneous 8-map-all-method 95% coverage is claimed."
)
NUMERICAL_ERRORS = (ArithmeticError, ValueError, RuntimeError, np.linalg.LinAlgError)


def _require(condition, message):
    if not condition:
        raise ValueError(message)


def _sha(path):
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _bytes_sha(data):
    return hashlib.sha256(data).hexdigest()


def _json_bytes(value):
    return (json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False) + "\n").encode()


def _read_json(stream):
    def object_pairs(pairs):
        obj = dict(pairs)
        _require(len(obj) == len(pairs), "Duplicate JSON key")
        return obj

    def reject_constant(value):
        raise ValueError(f"Non-finite JSON constant {value}")

    def finite_number(value):
        number = float(value)
        _require(math.isfinite(number), "Non-finite JSON number")
        return number

    return json.load(stream, object_pairs_hook=object_pairs,
                     parse_constant=reject_constant, parse_float=finite_number)


def _load(path):
    with path.open("rb") as stream:
        return _read_json(stream)


def _read_json_bytes(raw):
    return _read_json(StringIO(raw.decode("utf-8")))


@contextmanager
def _atomic_file(path):
    with tempfile.NamedTemporaryFile(dir=path.parent, prefix=f".{path.name}.", delete=False) as stream:
        temporary = Path(stream.name)
        try:
            yield stream
            stream.flush()
            os.fsync(stream.fileno())
            stream.close()
            os.replace(temporary, path)
            directory = os.open(path.parent, os.O_RDONLY | os.O_DIRECTORY)
            try:
                os.fsync(directory)
            finally:
                os.close(directory)
        finally:
            temporary.unlink(missing_ok=True)


def _write(path, value):
    with _atomic_file(path) as stream:
        stream.write(_json_bytes(value))


def _write_archive(path, policies):
    with _atomic_file(path) as stream:
        with gzip.GzipFile(filename="", fileobj=stream, mode="wb", compresslevel=1, mtime=0) as archive:
            encoder = json.JSONEncoder(sort_keys=True, separators=(",", ":"), allow_nan=False)
            for chunk in encoder.iterencode(policies):
                archive.write(chunk.encode("ascii"))


@contextmanager
def _directory_lock(output):
    desc = os.open(output, os.O_RDONLY | os.O_DIRECTORY)
    try:
        fcntl.flock(desc, fcntl.LOCK_EX | fcntl.LOCK_NB)
        yield
    finally:
        os.close(desc)


def _forbidden_streams():
    return (
        {seed + offset for seed in range(2000, 2100) for offset in (0, 300, 600, 1000, 240000, 240017)}
        | {seed + offset for seed in range(5000, 5100) for offset in (0, 300, 600)}
        | {9100, 9200, 9300}
        | {seed + offset for seed in FROZEN_E2_HOLDOUT_SEEDS for offset in (0, 300, 600)}
    )


def _derive_map_specs(entropy_hex=""):
    _require(isinstance(entropy_hex, str) and re.fullmatch(r"(?:[0-9a-fA-F]{2})*", entropy_hex),
             "Entropy must be a hex-encoded byte string")
    domain = SEED_DOMAIN + (f"{entropy_hex}/" if entropy_hex else "")
    forbidden = _forbidden_streams()
    occupied = forbidden.copy()
    roster = []
    for i in range(8):
        spec = {"map_index": i}
        for role, field in STREAM_FIELDS.items():
            name = f"{domain}{role}/{i}"
            counter = 0
            while True:
                suffix = f":r{counter}" if counter else ""
                digest = hashlib.sha256((name + suffix).encode("ascii")).digest()
                seed = int.from_bytes(digest[:4], "big") & SEED_MASK
                if seed not in occupied:
                    occupied.add(seed)
                    spec[field] = seed
                    break
                counter += 1
        roster.append(spec)
    streams = {spec[field] for spec in roster for field in STREAM_FIELDS.values()}
    _require(len(streams) == 24 and streams.isdisjoint(forbidden), "Random stream overlap")
    return roster


def _configuration(entropy_hex=""):
    roster = _derive_map_specs(entropy_hex)
    dev_reference = {name: _sha(DEV_DIR / name) for name in DEV_REFERENCE}
    _require(dev_reference == DEV_REFERENCE, "Retained Round 2 development reference changed")
    dev = _load(DEV_DIR / "summary.json")
    package = Path(__file__).resolve().parent
    option_a = package.parent / "row_confidence_study"
    source_files = sorted(package.glob("*.py")) + [
        option_a / name for name in ("row_kl_certificates.py", "row_robust_planner.py",
                                     "run_fixed_data_row_confidence_study.py")
    ]
    sources = {path.relative_to(ROOT).as_posix(): _sha(path) for path in source_files}
    # Confirmation binds the repaired sources. The retained dev summary binds
    # the versions that generated the development evidence.
    repaired = {"kriging_cost_certificate.py", "kriging_transition_certificate.py",
                "multistep_certificates_and_spql.py"}
    for name, digest in dev["option_b_source_sha256"].items():
        path = Path(name)
        if path.suffix == ".py" and path.parent == package.relative_to(ROOT) and path.name not in repaired:
            _require(sources.get(name) == digest, f"Round 2 certificate source changed: {name}")
    frozen_inputs = {
        **verify_all_baselines_untouched(),
        "phase3_package_py_sha256": compute_phase3_manifest()["phase3_package_py_sha256"],
    }
    _require(frozen_inputs == dev["frozen_manifest"], "Frozen inputs differ from Round 2 development")
    return {
        "study": "Option B Kriging-Green Cross-State Structural Certificates — Fresh Independent 8-Map E2 Confirmation",
        "seed_domain": SEED_DOMAIN, "entropy_hex": entropy_hex, "map_specs": roster,
        "fixed_environment_and_sample": FIXED.copy(),
        "methods": list(METHODS),
        "method_declarations": {
            TABULAR: "Full-Res and Coarse-SPQL, one-step tabular lower bound",
            KNOWN: "Full-Res and Coarse-SPQL, multistep tabular with known binary collision adjacency",
            RADIUS: "Full-Res and Coarse-SPQL, multistep tabular with coordinates and public radius only",
            OPTION_A: "Frozen two-round RowReplan with the Full-PAC anchor on the full passive log",
            TRACK_2A: "Full-Res and Coarse-SPQL with coordinates and known binary collision adjacency",
            TRACK_2B: "Full-Res and Coarse-SPQL with coordinates and public radius only, fixed 50/50 split",
        },
        "uncertified_reference": CE,
        "primary_endpoint": {
            "comparison": "Coarse-SPQL regime_b2_track2a vs Coarse-SPQL regime_0_tabular_multistep_known",
            "metric": "Per-map ratio R_m = mean_24(W_Coarse_2A) / mean_24(W_Coarse_tab_known) over the identical 24 tasks on map m",
            "width": "U - L from the sealed endpoints",
            "decision_rule": (
                "PASS iff full_roster_valid, zero_slack_violations == 0, undecided_checks == 0, "
                "integrity_errors == 0, and strictly R_m < 0.50 on at least 7 of 8 independent maps "
                "(ties count as non-wins; exact one-sided sign test under H0: P(R_m < 0.50) <= 0.5 "
                "gives p = 9/256 = 0.03515625 for 7/8 and 1/256 = 0.00390625 for 8/8)."
            ),
        },
        "certificate_event_declaration": CERTIFICATE_EVENT,
        "stopping_and_integrity_rules": (
            "Fixed 8 maps, no early stopping, seed replacement or fallback exclusion. Infrastructure "
            "resume requires identical protocol.json bytes, source_sha256 and frozen_inputs. A "
            "deterministic certificate violation, ground-truth leakage, hash mismatch, non-finite "
            "deployment, undecided interval check or missing task blocks PASS."
        ),
        "dev_round2_reference": dev_reference,
        "source_sha256": sources, "frozen_inputs": frozen_inputs,
    }


def _load_protocol(output, configuration):
    path = output / "protocol.json"
    raw = path.read_bytes()
    protocol = _read_json_bytes(raw)
    canonical = _json_bytes(configuration(protocol["entropy_hex"]))
    _require(raw == canonical,
             "Frozen protocol does not match current configuration and canonical bytes")
    return protocol, _bytes_sha(raw)


def freeze(output, entropy_hex=""):
    protocol = _configuration(entropy_hex)
    output.mkdir(parents=True, exist_ok=False)
    _write(output / "protocol.json", protocol)
    return _sha(output / "protocol.json")


def _sample_map(env, spec, fixed):
    start = time.perf_counter()
    split = _collect_passive_splits(
        env, total_steps=fixed["steps_per_map"], prefix_fracs=(fixed["track2b_prefix_frac"],),
        episode_len=fixed["episode_len"], seed=spec["acquisition_seed"],
    )[0]
    acquisition_ms = 1000 * (time.perf_counter() - start)
    tasks = sample_unseen_goal_tasks(
        env, n_tasks=fixed["tasks_per_map"], seed=spec["task_seed"],
        goal_radius_nodes=fixed["goal_radius_nodes"], avoid_states=fixed["avoid_states"],
    )
    return split, tasks, acquisition_ms


def _map_fingerprints(coords, split, tasks, fixed):
    full = split.full_dataset
    visits = int(full.visit_counts.sum())
    transitions = int(full.trans_counts.sum())
    n = int(full.n_states)
    _require(n == len(coords) and visits == transitions == full.total_steps == fixed["steps_per_map"],
             "Unexpected state or observation count")
    _require(len(tasks) == fixed["tasks_per_map"], "Incomplete task roster")
    task_specs = []
    for index, (s0, gm) in enumerate(tasks):
        _require(gm.shape == (n,) and gm.dtype == bool and 0 <= s0 < n and not gm[s0]
                 and np.count_nonzero(gm) == fixed["goal_radius_nodes"], f"Invalid task {index}")
        task_specs.append({
            "task_index": index, "s0": int(s0), "phi_goal": 0.0, "n_states": n,
            "goal_mask_bits_hex": np.packbits(gm, bitorder="little").tobytes().hex(),
            "goal_mask_sha256": _bytes_sha(gm.tobytes()),
        })
    return {
        "n_states": n, "total_steps": full.total_steps, "observed_visits": visits,
        "observed_transitions": transitions,
        "geometry_sha256": _bytes_sha(np.ascontiguousarray(coords, dtype="<f8").tobytes()),
        "dataset_sha256": _dataset_sha256(full),
        "split_prefix_sha256": _dataset_sha256(split.warmup_dataset),
        "split_suffix_sha256": _dataset_sha256(split.inference_dataset),
        "task_roster_sha256": _json_sha256(task_specs), "task_specs": task_specs,
    }


def _split_diagnostics(split):
    prefix, suffix = split.warmup_dataset, split.inference_dataset
    observed = prefix.trans_counts.astype(bool).tocsr()
    observed.eliminate_zeros()
    degree = np.diff(observed.indptr)
    hits = suffix.trans_counts.multiply(observed).tocsr()
    raw = int(hits.sum())
    return {
        "median_prefix_visits": float(np.median(prefix.visit_counts)),
        "median_prefix_degree": float(np.median(degree)),
        "raw_o1_hits": raw, "effective_conditional_hits": int(hits[degree >= 2].sum()),
        "suffix_escape_rate": (suffix.total_steps - raw) / suffix.total_steps,
    }


def _public_radius(fixed):
    return fixed["public_radius_mult"] * (2.0 / (fixed["gn"] - 1))


def _option_a_config(fixed):
    return {
        "regime": OPTION_A, "delta": fixed["delta_per_map"], "max_degree_bound": fixed["max_degree_bound"],
        "max_rooms": 10, "alpha0": 0.5, "intersect_clopper_pearson": True,
        "cost_bound_mode": "continuous_kt", "improvement_rounds": 2,
        "anchor": "UncompressedSpectralSchurPACPlanner", "policy_api": "solve_row_robust_policy",
    }


def _ce_config():
    return {"regime": CE, "planner": "PlugInCEFullGraphPlanner", "certified": False}


def _seal_value(value):
    if isinstance(value, dict):
        return {key: _seal_value(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [_seal_value(item) for item in value]
    if isinstance(value, np.generic):
        value = value.item()
    if isinstance(value, float) and not math.isfinite(value):
        _require(value == math.inf, "Invalid numerical diagnostic or endpoint")
        return None
    return value


def _policy_ref(policies, pi, expected=None):
    if pi is None:
        _require(not expected, "Policy hash reported without a policy")
        return None
    if expected and expected in policies:
        # Confirm each reference against the actual matrix returned by the solver.
        _require(_canonical_policy_sha256(pi) == expected, "Policy changed before sealing")
        return expected
    sealed = serialize_policy_csr(pi)
    digest = sealed["sha256"]
    _require(expected is None or expected == digest, "Policy changed before sealing")
    policies[digest] = sealed
    return digest


def _b_record(result, lower, policies):
    selected = result["info_map"] if result["selected_candidate"] == "map" else result["info_row"]
    fields = (*LOWERS, *UPPERS, *TIMINGS, "selected_candidate", "row_cand_available", "map_available",
              "cache_key_sha256", "effective_improvement_rounds", "effective_polish_rounds",
              "improvement_proposals_evaluated", "solver_status")
    record = _seal_value({
        **{key: result.get(key) for key in fields},
        "candidate_breakdown": {"row_cand": result["info_row"], "map_cand": result["info_map"]},
        "occupancy_unobs_kl_hi": selected.get("unobs_kl_hi"),
        "one_step_lower_fallback": lower["status"] == "same_event_1step_fallback",
        "global_upper_fallback": result["U_global"] == math.inf,
    })
    _require(all(record[key] is not None for key in (*LOWERS, "U", "U_row")),
             "Missing or non-finite certificate for a deployment")
    record["policy_sha256s"] = {
        role: _policy_ref(policies, result[matrix], result[digest])
        for role, (matrix, digest) in CANDIDATES.items()
    }
    _require(record["policy_sha256s"]["deployed"] and record["policy_sha256s"]["row"],
             "Missing deployed or best row-only policy")
    return record


def _option_a_task(table, planner, s0, gm, policies):
    started = time.perf_counter()
    low = same_event_value_lower_bound(table, gm, s0, planner.lam)
    lower_ms = 1000 * (time.perf_counter() - started)
    started = time.perf_counter()
    result = planner.solve_unseen_goal(s0, gm, materialize_policy=True)
    anchor_ms = 1000 * (time.perf_counter() - started)
    anchor = result["Pi_ext_csr"]
    row = solve_row_robust_policy(table, anchor, gm, s0, planner.lam)
    selected = row["Pi_ext_csr"]
    _require(anchor is not None and selected is not None and all(
        math.isfinite(value) for value in (low, row["hi"], row["anchor_hi"])),
        "Option A deployment or certificate unavailable")
    anchor_ref = _policy_ref(policies, anchor)
    selected_ref = _policy_ref(policies, selected)
    solve_ms = anchor_ms + row["query_ms"]
    return _seal_value({
        "L": low, "L_direct": None, "L_row": low, "U": row["hi"],
        "anchor_hi": row["anchor_hi"], "selected_hi": row["hi"],
        "policy_sha256s": {"deployed": selected_ref, "anchor": anchor_ref, "replanned": selected_ref},
        "solver_status": row["solver_status"], "anchor_solver_status": result["solver_status"],
        "lower_bound_ms": lower_ms, "policy_solve_ms": solve_ms,
        "single_query_ms": lower_ms + solve_ms, "amortized_query_ms": lower_ms + solve_ms,
        "anchor_ms": anchor_ms, "row_replan_ms": row["query_ms"],
        **{key: row[key] for key in ("fallback_used", "iterations", "accepted_iterations",
                                    "candidate_uppers", "certificate_ms", "policy_evaluation_ms", "greedy_ms")},
    })


def _ce_task(planner, s0, gm, policies):
    result = planner.solve_unseen_goal(s0, gm, materialize_policy=True)
    pi = result["Pi_ext_csr"]
    _require(pi is not None and math.isfinite(result["pred_val"]), "CE deployment unavailable")
    return {
        "policy_sha256s": {"CE": _policy_ref(policies, pi)}, "solver_status": result["solver_status"],
        "policy_solve_ms": result["query_ms"], "single_query_ms": result["query_ms"],
        "amortized_query_ms": result["query_ms"],
    }


def _attempt_task(entry, solve):
    try:
        entry.update(solve())
    except NUMERICAL_ERRORS as exc:
        entry["solver_status"] = "failed"
        entry["errors"].append(f"{type(exc).__name__}: {exc}")


def _plan_method(name, split, coords, known_support, tasks, fixed, policies):
    """Planner inputs contain only logged statistics, public geometry and task queries."""
    full = split.full_dataset
    modes = METHOD_MODES[name]
    receipt = {"errors": [], **_split_diagnostics(split)}
    for mode in modes:
        receipt[mode] = [{"task_index": i, "s0": int(s0), "errors": []}
                         for i, (s0, _) in enumerate(tasks)]
    start = time.perf_counter()
    delta, degree = fixed["delta_per_map"], fixed["max_degree_bound"]
    try:
        if name == OPTION_A:
            table = build_row_kl_confidence_table(
                full, delta=delta, alpha0=0.5, max_degree_bound=degree,
                intersect_clopper_pearson=True, cost_bound_mode="continuous_kt",
            )
            planner = UncompressedSpectralSchurPACPlanner(
                full, delta=delta, max_rooms=10, max_degree_bound=degree,
            )
            config = _option_a_config(fixed)
        elif name == CE:
            planner = PlugInCEFullGraphPlanner(full)
            config = _ce_config()
        else:
            planner = KrigingGreenSPQLPlanner(
                split.inference_dataset if name == TRACK_2B else full, regime=name, coords=coords,
                known_support_csr=known_support,
                r_max=_public_radius(fixed) if name in (RADIUS, TRACK_2B) else None,
                split_dataset=split if name == TRACK_2B else None,
                delta=delta, eps_tol=fixed["eps_tol"], max_degree_bound=degree,
            )
            config = planner.effective_config
            receipt["planner_dataset_sha256"] = planner.dataset_sha256
    except NUMERICAL_ERRORS as exc:
        error = f"Planner initialization failed: {type(exc).__name__}: {exc}"
        receipt["errors"].append(error)
        for mode in modes:
            for entry in receipt[mode]:
                entry.update(solver_status="failed", errors=[error])
        return receipt

    receipt.update(effective_config=config, config_sha256=_json_sha256(config),
                   offline_init_ms=1000 * (time.perf_counter() - start))
    for prefix, fallback_reason in (("cost", "tabular_kt"), ("trans", "tabular_row_kl_cp")):
        cert = getattr(planner, f"{prefix}_cert", None)
        receipt[f"{prefix}_gof_passed"] = bool(cert.gof_passed) if cert is not None else None
        receipt[f"{prefix}_gof_fallback"] = bool(cert.gof_fallback_triggered) if cert is not None else False
        receipt[f"{prefix}_gof_reason"] = cert.gof_reason if cert is not None else (None if name == CE else fallback_reason)

    for i, (s0, gm) in enumerate(tasks):
        if name == OPTION_A:
            _attempt_task(receipt[TASKS][i], lambda: _option_a_task(table, planner, s0, gm, policies))
        elif name == CE:
            _attempt_task(receipt[TASKS][i], lambda: _ce_task(planner, s0, gm, policies))
        else:
            try:
                lower = planner.certify_lower_bounds_pair(s0, gm, include_row_kl_bound=True)
            except NUMERICAL_ERRORS as exc:
                for mode in modes:
                    receipt[mode][i].update(solver_status="failed", errors=[f"Lower bound failed: {exc}"])
                continue
            _attempt_task(receipt[FULL][i], lambda: _b_record(planner.solve_full_resolution_policy(
                s0, gm, precomputed_lower=lower, include_row_kl_lower=True,
                improvement_rounds=fixed["full_improvement_rounds"],
            ), lower, policies))
            _attempt_task(receipt[COARSE][i], lambda: _b_record(planner.solve_coarse_spql_policy(
                s0, gm, precomputed_lower=lower, include_row_kl_lower=True,
                polish_rounds=fixed["coarse_polish_rounds"],
            ), lower, policies))
    return receipt


def _artifact_names(spec):
    base = f"map_{spec['map_seed']}_sealed"
    return f"{base}.json", f"{base}_policies.json.gz"


def _seal_map(spec, *, output, fixed, protocol_sha256):
    env = build_curved_3d_cave_env(seed=spec["map_seed"], gn=fixed["gn"])
    split, tasks, acquisition_ms = _sample_map(env, spec, fixed)
    coords = env.coords.copy()
    sup_true = (env.P_true > 0).astype(float).tocsr()
    del env
    fingerprints = _map_fingerprints(coords, split, tasks, fixed)

    policies = {}
    methods = {
        name: _plan_method(
            name, split, coords if name in (RADIUS, TRACK_2A, TRACK_2B) else None,
            sup_true if name in (KNOWN, TRACK_2A) else None, tasks, fixed, policies,
        )
        for name in METHOD_MODES
    }
    referenced = {
        digest for name, method in methods.items() for mode in METHOD_MODES[name]
        for task in method[mode] for digest in task.get("policy_sha256s", {}).values() if digest
    }
    receipt_name, archive_name = _artifact_names(spec)
    _write_archive(output / archive_name, {digest: policies[digest] for digest in referenced})
    _write(output / receipt_name, {
        **spec, **fingerprints, "protocol_sha256": protocol_sha256, "acquisition_ms": acquisition_ms,
        "sealed_policies_archive": archive_name, "sealed_policies_archive_sha256": _sha(output / archive_name),
        "sealed_policy_count": len(referenced), "methods": methods,
        "errors": [f"{name}/{mode}/{task['task_index']}: {error}"
                   for name, method in methods.items() for mode in METHOD_MODES[name]
                   for task in method[mode] for error in task["errors"]],
    })


def _map_file_hashes(output, roster, protocol_sha256):
    files = {}
    for spec in roster:
        receipt_name, archive_name = _artifact_names(spec)
        raw = (output / receipt_name).read_bytes()
        receipt = _read_json_bytes(raw)
        _require(all(receipt[key] == value for key, value in spec.items())
                 and receipt["protocol_sha256"] == protocol_sha256, f"Map receipt binding mismatch: {receipt_name}")
        archive_sha256 = _sha(output / archive_name)
        _require(receipt["sealed_policies_archive"] == archive_name
                 and receipt["sealed_policies_archive_sha256"] == archive_sha256,
                 f"Map archive binding mismatch: {archive_name}")
        files.update({receipt_name: _bytes_sha(raw), archive_name: archive_sha256})
    return files


def _parallel_maps(fn, roster, max_workers):
    _require(max_workers >= 1, "max-workers must be positive")
    enforce_single_thread_env(force=True)
    if max_workers == 1 or not roster:
        return [fn(spec) for spec in roster]
    with ProcessPoolExecutor(max_workers=min(max_workers, len(roster)),
                             initializer=partial(enforce_single_thread_env, force=True)) as pool:
        return list(pool.map(fn, roster))


def _execute(output, max_workers, *, configuration=_configuration):
    _require(max_workers >= 1, "max-workers must be positive")
    with _directory_lock(output):
        if (output / "summary_verified.json").exists():
            raise FileExistsError("A verification summary already exists")
        protocol, protocol_sha256 = _load_protocol(output, configuration)
        roster = protocol["map_specs"]
        manifest_path = output / "sealed_manifest.json"
        if manifest_path.exists():
            manifest = _load(manifest_path)
            _require(manifest == {"protocol_sha256": protocol_sha256,
                                  "files": _map_file_hashes(output, roster, protocol_sha256)},
                     "Existing sealed manifest mismatch")
            return manifest

        missing = [spec for spec in roster if not (output / _artifact_names(spec)[0]).exists()]
        existing = [spec for spec in roster if spec not in missing]
        existing_files = _map_file_hashes(output, existing, protocol_sha256)
        worker = partial(_seal_map, output=output, fixed=protocol["fixed_environment_and_sample"],
                         protocol_sha256=protocol_sha256)
        _parallel_maps(worker, missing, max_workers)
        _, checked_sha = _load_protocol(output, configuration)
        _require(checked_sha == protocol_sha256, "Protocol changed during execution")
        files = _map_file_hashes(output, roster, protocol_sha256)
        _require(all(files[name] == value for name, value in existing_files.items()),
                 "Existing map artifacts changed during resume")
        manifest = {"protocol_sha256": protocol_sha256, "files": files}
        _write(manifest_path, manifest)
        return manifest


def _check_confirmation_gate(controller):
    controller = controller or shutil.which("loop_controller.py")
    _require(controller, "Provide the research relay loop_controller.py with --loop-controller")
    gate = subprocess.run(
        [sys.executable, "-B", str(Path(controller).resolve()), "check-pre-experiment",
         str(ROOT), "--experiment-tier", "confirmation"],
        check=False, capture_output=True, text=True,
    )
    if gate.returncode:
        raise ValueError(f"Confirmation gate denied execution: {gate.stdout or gate.stderr}")
    result = json.loads(gate.stdout)
    dual = (result.get("has_head_tier1_audit") is True and result.get("has_head_tier2_audit") is True)
    _require(result.get("allowed") is True and result.get("experiment_tier") == "confirmation"
             and result.get("head_sha") and dual,
             "Confirmation gate must record both post-build audits on the frozen revision")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    actions = parser.add_subparsers(dest="action", required=True)
    freeze_cli = actions.add_parser("freeze", help="Write the fixed protocol without sampling maps")
    execute_cli = actions.add_parser("execute", help="Seal map artifacts after the confirmation gate")
    for action in (freeze_cli, execute_cli):
        action.add_argument("--output", "--output-dir", type=Path, required=True)
    freeze_cli.add_argument("--entropy-hex", default="")
    execute_cli.add_argument("--max-workers", type=int, default=8)
    execute_cli.add_argument("--loop-controller", type=Path, help="Path to the research relay loop_controller.py")
    args = parser.parse_args()
    try:
        if args.action == "freeze":
            print(freeze(args.output, args.entropy_hex))
        else:
            _check_confirmation_gate(args.loop_controller)
            print(json.dumps(_execute(args.output, args.max_workers), sort_keys=True))
    except (OSError, ValueError, RuntimeError, KeyError) as exc:
        parser.exit(1, f"{exc}\n")


if __name__ == "__main__":
    main()
