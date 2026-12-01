"""Freeze the Option B confirmation protocol and seal learner-side map receipts."""
from __future__ import annotations

import argparse
from concurrent.futures import ProcessPoolExecutor
from contextlib import contextmanager
from datetime import datetime, timezone
import fcntl
from functools import partial
import gzip
import hashlib
from io import StringIO
import json
import math
import os
from pathlib import Path, PurePosixPath
import platform
import re
import shutil
import subprocess
import sys
import tempfile
import time

import mpmath
import numpy as np
import scipy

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
DEV_ROUND_ID = "green_kriging_option_b_dev_round3"
DEV_ROUND_DIR = ROOT / "retained_evidence" / DEV_ROUND_ID
SEED_DOMAIN = "ACFQP/E2/option-b-kriging-green/fresh-confirmation/v1/"
SEED_MIN = 1_000_000
SEED_MODULUS = 2**31 - 1000
SEED_LIMIT = (2**64 // SEED_MODULUS) * SEED_MODULUS
SEED_RULE = (
    'int.from_bytes(digest[:8], "big") % SEED_MODULUS, with SEED_MIN = 1_000_000 and SEED_MODULUS = 2**31 - 1000. '
    "Retry with :rN for draws in the incomplete final residue block, reserved low seeds (< SEED_MIN), forbidden seeds, or collisions."
)
GATE_RECEIPT = "confirmation_gate_receipt.json"
GATE_DIGEST = "confirmation_gate_receipt_sha256"
GIT_FIELDS = ("git_head_sha", "git_tree_sha", "git_clean")
TIER1_CONFIRMATION_VERDICTS = frozenset({"pass"})
TIER2_CONFIRMATION_VERDICTS = frozenset({"approved"})
ROUND_CONFIRMATION_VERDICTS = frozenset({
    "pre_experiment_ok", "pass", "approved", "milestone_passed", "code_stage_complete",
})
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
    hist_offsets = (0, 300, 500, 501, 502, 600, 777, 900, 1000, 7919, 240000, 240017, 247936)
    return (
        {seed + offset for seed in (*range(2000, 2100), *range(4000, 4100), *range(5000, 5100)) for offset in hist_offsets}
        | {9100, 9200, 9300}
        | {seed + offset for seed in FROZEN_E2_HOLDOUT_SEEDS for offset in (0, 300, 600, 1000, 7919)}
    )


def _canonical_entropy(entropy_hex):
    _require(isinstance(entropy_hex, str), "Entropy must be a hex-encoded byte string")
    norm = entropy_hex.strip().lower()
    _require(re.fullmatch(r"(?:[0-9a-f]{2})*", norm),
             "Entropy must be a hex-encoded byte string")
    return norm


def _derive_map_specs(entropy_hex=""):
    entropy_hex = _canonical_entropy(entropy_hex)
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
                draw = int.from_bytes(digest[:8], "big")
                seed = draw % SEED_MODULUS
                if draw < SEED_LIMIT and seed >= SEED_MIN and seed not in occupied:
                    occupied.add(seed)
                    spec[field] = seed
                    break
                counter += 1
        roster.append(spec)
    streams = {spec[field] for spec in roster for field in STREAM_FIELDS.values()}
    _require(
        len(streams) == 24 and all(SEED_MIN <= seed < SEED_MODULUS for seed in streams) and streams.isdisjoint(forbidden),
        "Random stream overlap",
    )
    return roster


def _source_paths():
    package = Path(__file__).resolve().parent
    option_a = package.parent / "row_confidence_study"
    return sorted(package.glob("*.py")) + [
        option_a / name for name in ("row_kl_certificates.py", "row_robust_planner.py",
                                     "run_fixed_data_row_confidence_study.py")
    ]


def _configuration(entropy_hex="", *, dev_dir=None):
    entropy_hex = _canonical_entropy(entropy_hex)
    roster = _derive_map_specs(entropy_hex)
    dev_dir = DEV_ROUND_DIR if dev_dir is None else Path(dev_dir)
    try:
        summary_raw = (dev_dir / "summary.json").read_bytes()
        dev_reference = {"summary.json": _bytes_sha(summary_raw),
                         "REPORT_OPTION_B_DEV.md": _sha(dev_dir / "REPORT_OPTION_B_DEV.md")}
    except FileNotFoundError as exc:
        raise FileNotFoundError(f"Round 3 development summary and report are required in {dev_dir}") from exc
    dev = _read_json_bytes(summary_raw)
    _require(dev["benchmark_id"] == DEV_ROUND_ID, "Development reference is not Round 3")
    package = Path(__file__).resolve().parent
    sources = {path.relative_to(ROOT).as_posix(): _sha(path) for path in _source_paths()}
    dev_core_keys = {
        path.relative_to(ROOT).as_posix()
        for path in _source_paths()
        if path.name not in ("run_option_b_confirmation.py", "verify_option_b_confirmation.py")
    }
    _require(
        all(dev["option_b_source_sha256"].get(key) == sources[key] for key in dev_core_keys),
        "Round 3 certificate source changed since development",
    )
    frozen_inputs = {
        **verify_all_baselines_untouched(),
        "phase3_package_py_sha256": compute_phase3_manifest()["phase3_package_py_sha256"],
    }
    _require(frozen_inputs == dev["frozen_manifest"], "Frozen inputs differ from Round 3 development")
    return {
        "study": "Option B Kriging-Green Cross-State Structural Certificates — Fresh Independent 8-Map E2 Confirmation",
        "seed_domain": SEED_DOMAIN, "seed_rule": SEED_RULE, "entropy_hex": entropy_hex, "map_specs": roster,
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
        "dev_round3_reference": dev_reference,
        "source_sha256": sources, "frozen_inputs": frozen_inputs,
        "runtime_versions": {"python": platform.python_version(), "numpy": np.__version__,
                             "scipy": scipy.__version__, "mpmath": mpmath.__version__},
    }


def _is_hex_digest(value, length):
    return isinstance(value, str) and re.fullmatch(rf"[0-9a-f]{{{length}}}", value) is not None


def _git_output(*args, text=False):
    proc = subprocess.Popen(["git", *args], cwd=ROOT, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
    out, _ = proc.communicate()
    if proc.returncode != 0:
        raise subprocess.CalledProcessError(proc.returncode, ["git", *args], output=out)
    return out.decode("utf-8") if text else out


def _git_identity():
    return {"git_head_sha": _git_output("rev-parse", "HEAD", text=True).strip(),
            "git_tree_sha": _git_output("rev-parse", "HEAD^{tree}", text=True).strip(),
            "git_clean": _git_output("status", "--porcelain", "--untracked-files=all", text=True) == ""}


def _is_allowed_workflow_metadata_path(path):
    if not isinstance(path, str) or not path or "\x00" in path or path.startswith("/"):
        return False
    parts = PurePosixPath(path).parts
    return (
        len(parts) >= 2
        and parts[0] == "workflow"
        and ".." not in parts
        and "." not in parts
        and path == PurePosixPath(*parts).as_posix()
        and PurePosixPath(path).suffix in (".json", ".md")
    )


def _git_metadata_diff(base_sha, head_sha):
    _require(_is_hex_digest(base_sha, 40) and _is_hex_digest(head_sha, 40),
             "Invalid commit SHA for metadata-only diff verification")
    for sha in (base_sha, head_sha):
        try:
            resolved = _git_output("rev-parse", "--verify", f"{sha}^{{commit}}", text=True).strip()
        except subprocess.CalledProcessError as exc:
            raise ValueError(f"Confirmation gate commit not found in repository: {sha}") from exc
        _require(resolved == sha, f"Confirmation gate commit not found in repository: {sha}")
    try:
        _git_output("merge-base", "--is-ancestor", base_sha, head_sha)
        is_ancestor = True
    except subprocess.CalledProcessError:
        is_ancestor = False
    try:
        raw = _git_output(
            "-c", "core.quotePath=false",
            "diff-tree", "-r", "--no-renames", "--ignore-submodules=none", "--raw", "-z",
            base_sha, head_sha, text=True,
        )
    except subprocess.CalledProcessError as exc:
        raise ValueError("Failed to inspect git diff between dual-audited commit and HEAD") from exc
    if raw:
        _require(raw.endswith("\x00"), "Malformed git raw diff terminator")
        tokens = raw[:-1].split("\x00")
    else:
        tokens = []
    _require(len(tokens) % 2 == 0, "Malformed git raw diff output")
    files = []
    for idx in range(0, len(tokens), 2):
        meta, path = tokens[idx], tokens[idx + 1]
        _require(meta.startswith(":"), "Malformed git raw diff header")
        fields = meta[1:].split()
        _require(len(fields) == 5, "Malformed git raw diff metadata")
        src_mode, dst_mode = fields[0], fields[1]
        _require(src_mode in ("100644", "000000") and dst_mode in ("100644", "000000"),
                 f"Disallowed git file mode change between dual-audited commit and HEAD: {path} ({src_mode}->{dst_mode})")
        if path == "workflow/loop_state_code.json":
            _require(dst_mode == "100644", "workflow/loop_state_code.json must remain a regular file")
        files.append(path)
    return is_ancestor, sorted(files)


def _git_committed_file_bytes(commit_sha, rel_path):
    try:
        return _git_output("show", f"{commit_sha}:{rel_path}")
    except subprocess.CalledProcessError:
        return None


def _matches_commit(recorded_sha, full_sha):
    if not isinstance(recorded_sha, str):
        return False
    norm = recorded_sha.strip().lower()
    if not re.fullmatch(r"[0-9a-f]{7,40}", norm):
        return False
    if full_sha.startswith(norm):
        return True
    try:
        resolved = _git_output("rev-parse", "--verify", f"{norm}^{{commit}}", text=True).strip()
    except subprocess.CalledProcessError:
        return False
    return resolved == full_sha


def _verify_committed_loop_state(head_sha, audited_sha):
    raw = _git_committed_file_bytes(head_sha, "workflow/loop_state_code.json")
    _require(raw is not None, f"Committed workflow/loop_state_code.json missing at {head_sha}")
    state = _read_json_bytes(raw)
    _require(isinstance(state, dict) and state.get("loop_type") == "code",
             "Committed loop state must be a code loop")
    steps = state.get("steps")
    _require(
        isinstance(steps, dict)
        and isinstance(steps.get("codex_audit"), dict) and steps["codex_audit"].get("enabled") is True
        and isinstance(steps.get("web_audit"), dict) and steps["web_audit"].get("enabled") is True,
        "Committed loop state must enable both Codex Tier-1 and Web Tier-2 audits",
    )
    _require(state.get("open_issues") == [], "Committed loop state still has open audit issues")
    rounds = state.get("rounds")
    _require(isinstance(rounds, list) and bool(rounds), "Committed loop state has no recorded audit rounds")
    prev_round = 0
    for entry in rounds:
        _require(isinstance(entry, dict), "Committed loop state contains malformed round entry")
        rnum = entry.get("round")
        _require(
            type(rnum) is int and rnum > prev_round,
            "Committed loop state round numbers must be unique strictly increasing positive integers",
        )
        prev_round = rnum
    if "current_round" in state and state["current_round"] is not None:
        _require(
            type(state["current_round"]) is int and state["current_round"] >= prev_round,
            "Committed loop state current_round is inconsistent with recorded rounds",
        )
    matching_indices = [
        idx for idx, entry in enumerate(rounds)
        if _matches_commit(entry.get("commit_sha"), audited_sha)
    ]
    _require(bool(matching_indices), f"Committed loop state has no audit round for {audited_sha}")
    last_idx = matching_indices[-1]
    latest = rounds[last_idx]
    rv = latest.get("verdict")
    t1 = latest.get("tier1_verdict")
    t2 = latest.get("tier2_verdict")
    _require(
        latest.get("commit_sha") == audited_sha
        and type(latest.get("p0_count")) is int and latest["p0_count"] == 0
        and type(latest.get("p1_count")) is int and latest["p1_count"] == 0
        and latest.get("tests_verified") is True
        and isinstance(rv, str) and rv.strip().lower() in ROUND_CONFIRMATION_VERDICTS
        and isinstance(t1, str) and t1.strip().lower() in TIER1_CONFIRMATION_VERDICTS
        and isinstance(t2, str) and t2.strip().lower() in TIER2_CONFIRMATION_VERDICTS,
        f"Latest committed audit round for {audited_sha} did not pass both tiers cleanly",
    )
    for later in rounds[last_idx + 1:]:
        l_rv, l_t1, l_t2 = later.get("verdict"), later.get("tier1_verdict"), later.get("tier2_verdict")
        _require(
            type(later.get("p0_count")) is int and later["p0_count"] == 0
            and type(later.get("p1_count")) is int and later["p1_count"] == 0
            and later.get("tests_verified") is not False
            and (l_rv is None or isinstance(l_rv, str) and l_rv.strip().lower() in ROUND_CONFIRMATION_VERDICTS)
            and (l_t1 is None or isinstance(l_t1, str) and l_t1.strip().lower() in TIER1_CONFIRMATION_VERDICTS)
            and (l_t2 is None or isinstance(l_t2, str) and l_t2.strip().lower() in TIER2_CONFIRMATION_VERDICTS),
            "Committed loop state records unresolved audit issues after dual-audited commit",
        )


def _load_protocol(output, configuration):
    path = output / "protocol.json"
    raw = path.read_bytes()
    protocol = _read_json_bytes(raw)
    git = {field: protocol[field] for field in GIT_FIELDS}
    _require(all(_is_hex_digest(git[key], 40) for key in GIT_FIELDS[:2])
             and type(git["git_clean"]) is bool, "Invalid frozen Git provenance")
    canonical = _json_bytes({**configuration(protocol["entropy_hex"]), **git})
    _require(raw == canonical,
             "Frozen protocol does not match current configuration and canonical bytes")
    return protocol, _bytes_sha(raw)


def freeze(output, entropy_hex=""):
    protocol = {**_configuration(entropy_hex), **_git_identity()}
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
    fields = (*LOWERS, *UPPERS, *TIMINGS, "width", "selected_candidate", "row_cand_available", "map_available",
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


def _seal_map(spec, *, output, fixed, protocol_sha256, gate_receipt_sha256=None):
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
    gate_field = {GATE_DIGEST: gate_receipt_sha256} if gate_receipt_sha256 is not None else {}
    _write(output / receipt_name, {
        **spec, **fingerprints, "protocol_sha256": protocol_sha256, **gate_field, "acquisition_ms": acquisition_ms,
        "sealed_policies_archive": archive_name, "sealed_policies_archive_sha256": _sha(output / archive_name),
        "sealed_policy_count": len(referenced), "methods": methods,
        "errors": [f"{name}/{mode}/{task['task_index']}: {error}"
                   for name, method in methods.items() for mode in METHOD_MODES[name]
                   for task in method[mode] for error in task["errors"]],
    })


def _map_file_hashes(output, roster, protocol_sha256, gate_receipt_sha256=None):
    files = {}
    for spec in roster:
        receipt_name, archive_name = _artifact_names(spec)
        raw = (output / receipt_name).read_bytes()
        receipt = _read_json_bytes(raw)
        _require(all(receipt[key] == value for key, value in spec.items())
                 and receipt["protocol_sha256"] == protocol_sha256, f"Map receipt binding mismatch: {receipt_name}")
        if gate_receipt_sha256 is not None:
            _require(receipt.get(GATE_DIGEST) == gate_receipt_sha256,
                     f"Map receipt gate binding mismatch: {receipt_name}")
        else:
            _require(GATE_DIGEST not in receipt, f"Unexpected gate digest in ungated map receipt: {receipt_name}")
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


_CONFIRMATION_CONFIGURATION = _configuration


def _execute(output, max_workers, *, controller=None, configuration=_CONFIRMATION_CONFIGURATION):
    _require(max_workers >= 1, "max-workers must be positive")
    with _directory_lock(output):
        if (output / "summary_verified.json").exists():
            raise FileExistsError("A verification summary already exists")
        protocol, protocol_sha256 = _load_protocol(output, configuration)
        gate_binding = {}
        if configuration is _CONFIRMATION_CONFIGURATION or controller is not None:
            gate_binding[GATE_DIGEST] = _check_confirmation_gate(controller, protocol, output, protocol_sha256)
        gate_sha = gate_binding.get(GATE_DIGEST)
        roster = protocol["map_specs"]
        manifest_path = output / "sealed_manifest.json"
        if manifest_path.exists():
            manifest = _load(manifest_path)
            _require(manifest == {"protocol_sha256": protocol_sha256, **gate_binding,
                                  "files": _map_file_hashes(output, roster, protocol_sha256, gate_sha)},
                     "Existing sealed manifest mismatch")
            return manifest

        missing = [spec for spec in roster if not (output / _artifact_names(spec)[0]).exists()]
        existing = [spec for spec in roster if spec not in missing]
        existing_files = _map_file_hashes(output, existing, protocol_sha256, gate_sha)
        worker = partial(_seal_map, output=output, fixed=protocol["fixed_environment_and_sample"],
                         protocol_sha256=protocol_sha256, gate_receipt_sha256=gate_sha)
        _parallel_maps(worker, missing, max_workers)
        _, checked_sha = _load_protocol(output, configuration)
        _require(checked_sha == protocol_sha256, "Protocol changed during execution")
        files = _map_file_hashes(output, roster, protocol_sha256, gate_sha)
        _require(all(files[name] == value for name, value in existing_files.items()),
                 "Existing map artifacts changed during resume")
        if gate_binding:
            _require(_sha(output / GATE_RECEIPT) == gate_binding[GATE_DIGEST],
                     "Confirmation gate receipt changed during execution")
        manifest = {"protocol_sha256": protocol_sha256, "files": files, **gate_binding}
        _write(manifest_path, manifest)
        return manifest


def _validate_gate_receipt(receipt, protocol, protocol_sha256=None, *, trusted_gate_digest=False):
    result = receipt["controller_result"]
    _require(
        result.get("ok") is True
        and result.get("allowed") is True
        and result.get("experiment_tier") == "confirmation"
        and result.get("reasons") == [],
        "Confirmation gate controller did not allow confirmation cleanly",
    )
    if protocol_sha256 is not None:
        _require(_is_hex_digest(protocol_sha256, 64) and receipt.get("protocol_sha256") == protocol_sha256,
                 "Confirmation gate protocol SHA-256 mismatch")
    _require(_is_hex_digest(protocol["git_head_sha"], 40)
             and receipt["actual_head_sha"] == protocol["git_head_sha"] == result.get("head_sha"),
             "Confirmation gate HEAD SHA mismatch")
    _require(_is_hex_digest(protocol["git_tree_sha"], 40)
             and receipt["actual_tree_sha"] == protocol["git_tree_sha"], "Confirmation gate tree SHA mismatch")
    try:
        resolved_tree = _git_output("rev-parse", "--verify", f"{receipt['actual_head_sha']}^{{tree}}", text=True).strip()
    except subprocess.CalledProcessError as exc:
        raise ValueError("Failed to resolve Git tree SHA for confirmation commit") from exc
    _require(resolved_tree == receipt["actual_tree_sha"] == protocol["git_tree_sha"],
             "Confirmation gate tree SHA does not match recorded Git commit")
    _require(protocol.get("git_clean") is True and receipt["git_clean"] is True,
             "Confirmation execution requires a clean worktree")
    controller_path = Path(receipt["controller_path"])
    _require(controller_path.is_absolute() and _is_hex_digest(receipt["controller_sha256"], 64)
             and datetime.fromisoformat(receipt["checked_at_utc"]).utcoffset() == timezone.utc.utcoffset(None),
             "Invalid confirmation gate receipt provenance")
    if not trusted_gate_digest:
        _require(controller_path.is_file() and _sha(controller_path) == receipt["controller_sha256"],
                 "Confirmation gate controller path or SHA-256 could not be verified locally")
    last_dual = result.get("last_dual_audited_sha")
    diff_stats = result.get("diff_stats")
    _require(
        _is_hex_digest(last_dual, 40)
        and last_dual != receipt["actual_head_sha"]
        and isinstance(diff_stats, dict)
        and diff_stats.get("head_sha") == receipt["actual_head_sha"]
        and diff_stats.get("effective_base") == last_dual
        and type(diff_stats.get("committed_code_lines")) is int and diff_stats["committed_code_lines"] == 0
        and type(diff_stats.get("dirty_code_lines")) is int and diff_stats["dirty_code_lines"] == 0
        and type(diff_stats.get("changed_code_lines")) is int and diff_stats["changed_code_lines"] == 0
        and diff_stats.get("changed_code_files") == []
        and diff_stats.get("core_or_runner_touched") is False,
        "Confirmation gate must record both post-build audits on a committed ancestor with zero code diff",
    )
    claimed_files = receipt.get("metadata_only_diff_files")
    _require(
        receipt.get("dual_audited_code_sha") == last_dual
        and receipt.get("dual_audited_is_ancestor") is True
        and isinstance(claimed_files, list)
        and bool(claimed_files)
        and claimed_files == sorted(set(claimed_files))
        and "workflow/loop_state_code.json" in claimed_files
        and all(_is_allowed_workflow_metadata_path(item) for item in claimed_files),
        "Confirmation gate metadata-only diff must change only workflow/*.{json,md} including loop_state_code.json",
    )
    is_ancestor, actual_files = _git_metadata_diff(last_dual, receipt["actual_head_sha"])
    _require(
        is_ancestor is True
        and actual_files == claimed_files
        and all(_is_allowed_workflow_metadata_path(item) for item in actual_files),
        "Confirmation gate git diff between dual-audited commit and HEAD failed metadata-only verification",
    )
    _verify_committed_loop_state(receipt["actual_head_sha"], last_dual)


def _check_confirmation_gate(controller, protocol, output_dir, protocol_sha256=None):
    controller = controller or shutil.which("loop_controller.py")
    _require(controller, "Provide the research relay loop_controller.py with --loop-controller")
    controller = Path(controller).resolve()
    controller_sha = _sha(controller)
    if protocol_sha256 is None:
        protocol_sha256 = _sha(output_dir / "protocol.json")
    gate = subprocess.run(
        [sys.executable, "-B", str(controller), "check-pre-experiment",
         str(ROOT), "--experiment-tier", "confirmation"],
        check=False, capture_output=True, text=True,
    )
    if gate.returncode:
        raise ValueError(f"Confirmation gate denied execution: {gate.stdout or gate.stderr}")
    actual = _git_identity()
    controller_result = _read_json(StringIO(gate.stdout))
    receipt = {
        "protocol_sha256": protocol_sha256,
        "controller_result": controller_result, "controller_path": str(controller),
        "controller_sha256": controller_sha, "actual_head_sha": actual["git_head_sha"],
        "actual_tree_sha": actual["git_tree_sha"], "git_clean": actual["git_clean"],
        "checked_at_utc": datetime.now(timezone.utc).isoformat(),
    }
    last_dual = controller_result.get("last_dual_audited_sha")
    if _is_hex_digest(last_dual, 40) and last_dual != actual["git_head_sha"]:
        is_ancestor, diff_files = _git_metadata_diff(last_dual, actual["git_head_sha"])
        receipt["dual_audited_code_sha"] = last_dual
        receipt["dual_audited_is_ancestor"] = is_ancestor
        receipt["metadata_only_diff_files"] = diff_files
    _validate_gate_receipt(receipt, protocol, protocol_sha256)
    _require(_sha(controller) == controller_sha, "Confirmation controller changed during the gate check")
    path = output_dir / GATE_RECEIPT
    if path.exists():
        raw = path.read_bytes()
        existing = _read_json_bytes(raw)
        _validate_gate_receipt(existing, protocol, protocol_sha256)
        _require(
            {k: v for k, v in existing.items() if k != "checked_at_utc"}
            == {k: v for k, v in receipt.items() if k != "checked_at_utc"},
            "Existing confirmation gate receipt does not match live controller gate check",
        )
        return _bytes_sha(raw)
    preexisting = sorted(
        p.name for p in output_dir.iterdir()
        if p.name in ("sealed_manifest.json", "summary_verified.json")
        or p.name.startswith("map_")
    )
    _require(not preexisting,
             f"Pre-existing map or manifest artifacts found before initial confirmation gate: {', '.join(preexisting)}")
    _write(path, receipt)
    return _sha(path)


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
            print(json.dumps(_execute(args.output, args.max_workers, controller=args.loop_controller), sort_keys=True))
    except (OSError, ValueError, RuntimeError, KeyError) as exc:
        parser.exit(1, f"{exc}\n")


if __name__ == "__main__":
    main()
