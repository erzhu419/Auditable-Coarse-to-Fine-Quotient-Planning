""" shared post-seal interval oracle verification, baseline wrappers, and JSON/SHA-256 helpers
for the Operations Research Supplementary Experiment Suite (`learned_portal_phase3.or_supplementary`).

Strictly read-only consumer of frozen `green_response`, `quotient_phase2`, `learned_portal_phase3`,
`learned_portal_phase3.row_confidence_study`, and `learned_portal_phase3.kriging_green_certificates`.
"""
from __future__ import annotations

import os
for _k in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "VECLIB_MAXIMUM_THREADS", "NUMEXPR_NUM_THREADS"):
    os.environ[_k] = "1"

from collections import Counter
from contextlib import contextmanager
from fractions import Fraction
import hashlib
import json
import math
from pathlib import Path
import tempfile
import time
from typing import Any, Dict, Iterable, List, Optional, Sequence, Tuple

import numpy as np
import scipy.sparse as sp

from learned_portal_phase3 import compute_phase3_manifest
from learned_portal_phase3.baselines_and_contracts import (
    PlugInCEFullGraphPlanner,
    UncompressedSpectralSchurPACPlanner,
)
from learned_portal_phase3.kriging_green_certificates import (
    KrigingGreenSPQLPlanner,
    certify_true_optimal_value_interval,
    certify_true_policy_value_interval,
    deserialize_policy_csr,
    serialize_policy_csr,
    verify_finite_feature_cost_contract,
)
from learned_portal_phase3.kriging_green_certificates.kriging_transition_certificate import (
    _post_seal_transition_witness,
)
from learned_portal_phase3.kriging_green_certificates.multistep_certificates_and_spql import (
    _outward_float_interval,
    _reachable_policy_rows,
)
from learned_portal_phase3.kriging_green_certificates import run_option_b_confirmation as _conf_mod
from learned_portal_phase3.row_confidence_study.row_kl_certificates import (
    build_row_kl_confidence_table,
)
from learned_portal_phase3.row_confidence_study.row_robust_planner import (
    solve_row_robust_policy,
)
from learned_portal_phase3.row_confidence_study.run_fixed_data_row_confidence_study import (
    EXPECTED_P3_TOPLEVEL_SHA256,
    same_event_value_lower_bound,
    verify_all_baselines_untouched,
)
from learned_portal_phase3.spql_core import (
    EmpiricalTrajectoryDataset,
    UnknownDiscreteKLEnv,
)

ROOT = Path(__file__).resolve().parents[2]

PASS = "PASS"
VIOLATION = "VIOLATION"
UNDECIDED = "UNDECIDED"
UNAVAILABLE = "UNAVAILABLE"


def verify_frozen_packages_untouched() -> Dict[str, Any]:
    """Verify all frozen Phase-I, Phase-II, Phase-III, Option A, and Option B sources & ledgers."""
    p3_manifest = compute_phase3_manifest()
    p3_sha = str(p3_manifest["phase3_package_py_sha256"])
    if p3_sha != EXPECTED_P3_TOPLEVEL_SHA256:
        raise RuntimeError(
            f"Top-level learned_portal_phase3 modified: {p3_sha} != {EXPECTED_P3_TOPLEVEL_SHA256}"
        )
    baselines = verify_all_baselines_untouched()
    conf = _conf_mod._configuration()
    return {
        "phase3_package_py_sha256": p3_sha,
        "phase1_py_sha256": str(p3_manifest["phase1_py_sha256"]),
        "phase2_py_sha256": str(p3_manifest["phase2_py_sha256"]),
        "baselines_untouched": baselines,
        "option_b_confirmation_source_count": len(conf["source_sha256"]),
        "option_b_confirmation_config_keys": len(conf),
        "option_b_source_sha256": dict(conf["source_sha256"]),
    }


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def canonical_json_bytes(obj: Any) -> bytes:
    return (json.dumps(obj, sort_keys=True, indent=2, allow_nan=False) + "\n").encode("utf-8")


@contextmanager
def atomic_write_bytes(path: Path):
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=path.parent, prefix=f".{path.name}.", delete=False) as tmp:
        tmp_path = Path(tmp.name)
        try:
            yield tmp
            tmp.flush()
            os.fsync(tmp.fileno())
            tmp.close()
            os.replace(tmp_path, path)
        finally:
            tmp_path.unlink(missing_ok=True)


def write_strict_json(path: Path, payload: Any) -> str:
    raw = canonical_json_bytes(payload)
    with atomic_write_bytes(path) as f:
        f.write(raw)
    return hashlib.sha256(raw).hexdigest()


def write_text_atomic(path: Path, text: str) -> str:
    raw = text.encode("utf-8")
    with atomic_write_bytes(path) as f:
        f.write(raw)
    return hashlib.sha256(raw).hexdigest()


def sanitize_for_json(value: Any) -> Any:
    """Convert numpy scalars and represent +inf/-inf cleanly without NaN."""
    if isinstance(value, dict):
        return {str(k): sanitize_for_json(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [sanitize_for_json(v) for v in value]
    if isinstance(value, np.ndarray):
        return [sanitize_for_json(v) for v in value.tolist()]
    if isinstance(value, np.generic):
        return sanitize_for_json(value.item())
    if isinstance(value, float):
        if math.isnan(value):
            raise ValueError("NaN encountered in strict JSON serialization.")
        if not math.isfinite(value):
            return "+inf" if value > 0 else "-inf"
        return float(value)
    return value


def finite_or_none(value: Any) -> Optional[float]:
    if value is None:
        return None
    f = float(value)
    return f if math.isfinite(f) else None


def _finite_claim(value: Any) -> Optional[float]:
    if not isinstance(value, (int, float, np.integer, np.floating)) or isinstance(value, (bool, np.bool_)):
        return None
    try:
        return finite_or_none(value)
    except OverflowError:
        return None


def _positive_infinity(value: Any) -> bool:
    return isinstance(value, (float, np.floating)) and value == math.inf


def _same_upper(left: Any, right: Any) -> bool:
    if left is None or right is None:
        return left is right
    if _positive_infinity(left) and _positive_infinity(right):
        return True
    finite_left = _finite_claim(left)
    return finite_left is not None and finite_left == _finite_claim(right)


def _fmt(val: Any, digits: int = 4, *, scale: float = 1.0, suffix: str = "", grouping: bool = False) -> str:
    value = _finite_claim(val)
    if value is None:
        return "N/A"
    scaled = value * scale
    if not math.isfinite(scaled):
        return "N/A"
    return f"{scaled:{',' if grouping else ''}.{digits}f}{suffix}"


def escalation_endpoints(endpoints: Iterable[float], direction: float) -> set:
    """Probe half a ULP inward from claimed endpoints to trigger exact mpmath.iv disambiguation."""
    probes = {float(v) for v in endpoints if v is not None and math.isfinite(float(v))}
    for value in tuple(probes):
        neighbor = math.nextafter(value, direction)
        if math.isfinite(neighbor):
            probes.add((Fraction(value) + Fraction(neighbor)) / 2)
    return probes


def lower_interval_check(lower: float, interval: Tuple[Any, Any]) -> str:
    if not math.isfinite(lower):
        return VIOLATION
    lo, hi = interval
    if lower <= lo:
        return PASS
    return VIOLATION if lower > hi else UNDECIDED


def upper_interval_check(interval: Tuple[Any, Any], upper: float) -> str:
    if not math.isfinite(upper):
        return VIOLATION
    lo, hi = interval
    if hi <= upper:
        return PASS
    return VIOLATION if lo > upper else UNDECIDED


def midpoint_float(interval: Tuple[Any, Any]) -> float:
    return 0.5 * float(interval[0]) + 0.5 * float(interval[1])


def report_value_interval(interval: Tuple[Any, Any]) -> List[Optional[float]]:
    return [None if math.isnan(x) else x for x in _outward_float_interval(interval)]


def exact_width_ratio(widths_num: Sequence[float], widths_den: Sequence[float]) -> Optional[float]:
    """Exact rational mean-width ratio matching verify_option_b_confirmation._compare_widths."""
    if len(widths_num) == 0 or len(widths_num) != len(widths_den):
        return None
    if not all(math.isfinite(float(w)) for w in (*widths_num, *widths_den)):
        return None
    den = sum(Fraction(float(w)) for w in widths_den)
    if den <= 0:
        return None
    num = sum(Fraction(float(w)) for w in widths_num)
    return float(num / den)


def post_seal_structural_witnesses(env: UnknownDiscreteKLEnv, planner: KrigingGreenSPQLPlanner) -> Dict[str, Any]:
    """Evaluate post-seal finite-feature cost and transition contracts on ground truth."""
    cost_witness = None
    if planner.spatial_cost_basis is not None and planner.cost_cert is not None:
        if np.all(np.isfinite(planner.spatial_cost_basis.nystrom_tail_sd)):
            cw = verify_finite_feature_cost_contract(
                env.q_true,
                planner.cost_cert.q_mid,
                planner.spatial_cost_basis.Psi,
                planner.spatial_cost_basis.nystrom_tail_sd,
                planner.cost_cert.B_q,
                planner.cost_cert.eps_trunc_q,
            )
            cost_witness = sanitize_for_json(cw)
        else:
            cost_witness = {"passed": False, "reason": "unverified_nystrom_basis"}

    trans_witness = None
    if planner.trans_cert is not None:
        tw = _post_seal_transition_witness(env.P_true, planner.trans_cert, planner.effective_config)
        trans_witness = sanitize_for_json(tw)

    return {
        "cost_contract": cost_witness,
        "transition_contract": trans_witness,
    }


def verify_planner_mode_result_zero_slack(
    env: UnknownDiscreteKLEnv,
    true_support_csr: sp.csr_matrix,
    s0: int,
    gm: np.ndarray,
    res: Dict[str, Any],
    phi_goal: float = 0.0,
    v_star_cache: Optional[Dict[int, Tuple[Any, Any]]] = None,
    cache_key: Optional[int] = None,
) -> Dict[str, Any]:
    """Seal candidate policies and run exact zero-slack interval oracle checks on a KrigingGreenSPQLPlanner result."""
    counts: Counter = Counter()
    integrity_checks: Dict[str, str] = {}
    goal_at_start = bool(gm[s0])
    lowers = {key: _finite_claim(res.get(key)) for key in ("L", "L_direct", "L_row")}
    esc_lo = escalation_endpoints(lowers.values(), -math.inf)

    v_iv = None if (v_star_cache is None or cache_key is None) else v_star_cache.get(cache_key)
    if v_iv is None or any(v_iv[0] < lv <= v_iv[1] for lv in lowers.values() if lv is not None):
        v_iv = certify_true_optimal_value_interval(env, gm, phi_goal, s0, endpoints=esc_lo)
        if v_star_cache is not None and cache_key is not None:
            v_star_cache[cache_key] = v_iv

    lower_checks = {k: VIOLATION if v is None else lower_interval_check(v, v_iv) for k, v in lowers.items()}
    counts.update(lower_checks.values())

    # Seal and deserialize every candidate policy before oracle evaluation
    role_specs = [
        ("deployed", res.get("Pi_ext_csr"), res.get("policy_sha256"), {
            "U": res.get("U"),
            "U_global": res.get("U_global"),
            "U_tabular_row": res.get("U_tabular_row"),
            "U_struct_row": res.get("U_struct_row"),
        }),
        ("row", res.get("Pi_row_csr"), res.get("row_policy_sha256"), {
            "U_row": res.get("U_row"),
        }),
    ]
    candidate_specs = (
        ("row_cand", "Pi_row_cand_csr", "row_cand_policy_sha256", "row_cand_available", "info_row", "U_row_cand"),
        ("map_cand", "Pi_map_csr", "map_policy_sha256", "map_available", "info_map", "U_map_cand"),
    )
    candidate_info = {}
    for role, matrix_key, sha_key, available_key, info_key, upper_key in candidate_specs:
        info = res.get(info_key, {})
        if not isinstance(info, dict):
            integrity_checks[info_key] = VIOLATION
            info = {}
        candidate_info[role] = info
        uppers = {key: info.get(key) for key in ("U_row", "U_global", "U_tabular_row", "U_struct_row")}
        uppers[upper_key] = res.get(upper_key)
        if role == "map_cand":
            uppers["U_map_global"] = res.get("U_map_global")
        if res.get(matrix_key) is None and not res.get(available_key) and not res.get(sha_key):
            if all(value is None for value in uppers.values()):
                continue
            # A missing candidate from the frozen planner has a complete +inf placeholder record.
            if (all(_positive_infinity(uppers[key]) for key in (upper_key, "U_row", "U_global"))
                    and all(value is None or _positive_infinity(value) for value in uppers.values())):
                continue
        role_specs.append((role, res.get(matrix_key), res.get(sha_key), uppers))

    sealed_by_sha: Dict[str, dict] = {}
    endpoints_by_sha: Dict[str, set] = {}
    digest_by_role: Dict[str, str] = {}
    for role, pi_mat, sha, uppers in role_specs:
        if pi_mat is None:
            if not goal_at_start:
                counts[VIOLATION] += 1
            continue
        sealed = serialize_policy_csr(pi_mat)
        digest = sealed["sha256"]
        if sha is not None:
            integrity_checks[f"{role}_policy_digest"] = PASS if (isinstance(sha, str) and digest == sha) else VIOLATION
        digest_by_role[role] = digest
        sealed_by_sha[digest] = sealed
        fin_u = [value for u in uppers.values() if (value := _finite_claim(u)) is not None]
        endpoints_by_sha.setdefault(digest, set()).update(fin_u)

    j_iv_by_sha: Dict[str, Tuple[Any, Any]] = {}
    for digest, sealed in sealed_by_sha.items():
        pi_chk = deserialize_policy_csr(sealed)
        adm = _reachable_policy_rows(pi_chk, true_support_csr, gm, s0) is not None
        if not adm:
            counts[VIOLATION] += 1
            continue
        counts[PASS] += 1
        esc_hi = escalation_endpoints(endpoints_by_sha[digest], math.inf)
        j_iv_by_sha[digest] = certify_true_policy_value_interval(
            env, pi_chk, gm, phi_goal, s0, endpoints=esc_hi
        )

    best_upper_key = {"deployed": "U", "row_cand": "U_row_cand", "map_cand": "U_map_cand"}
    upper_checks_by_role: Dict[str, Dict[str, str]] = {}
    verified_row_uppers_by_sha: Dict[str, set] = {}
    optional_global_sentinels = []
    for role, _, _, uppers in role_specs:
        digest = digest_by_role.get(role)
        j_iv = (phi_goal, phi_goal) if goal_at_start else j_iv_by_sha.get(digest)
        resolved = j_iv is not None and all(math.isfinite(x) for x in j_iv)
        if j_iv is not None:
            optimality = PASS if v_iv[0] <= j_iv[1] else VIOLATION
            counts[optimality if resolved else UNDECIDED] += 1
        uchk = upper_checks_by_role[role] = {}
        for uk, uv in uppers.items():
            mandatory = (uk == "U" or (uk == "U_row" and role == "row")
                         or (not goal_at_start and uk in ("U_row", best_upper_key.get(role))))
            if uv is None and not mandatory:
                continue
            if uk == "U_tabular_row" and _positive_infinity(uv):
                uchk[uk] = UNAVAILABLE
                continue
            if uk in ("U_global", "U_map_global") and _positive_infinity(uv):
                optional_global_sentinels.append((role, uk))
                continue
            upper = _finite_claim(uv)
            if upper is None or j_iv is None:
                uchk[uk] = VIOLATION
            else:
                uchk[uk] = upper_interval_check(j_iv, upper) if resolved else UNDECIDED
            if uk == "U_row" and uchk[uk] == PASS and digest is not None:
                verified_row_uppers_by_sha.setdefault(digest, set()).add(upper)

    # Optional sentinels can only be decided after checking the row bounds on each sealed policy.
    for role, key in optional_global_sentinels:
        checks = upper_checks_by_role[role]
        backing_rows = verified_row_uppers_by_sha.get(digest_by_role.get(role), ())
        best_key = best_upper_key[role]
        best_upper = _finite_claim(res.get(best_key))
        documented_fallback = role == "deployed" and res.get("global_upper_fallback") is True
        backed = (checks.get(best_key) == PASS and bool(backing_rows)
                  and (best_upper in backing_rows or documented_fallback))
        checks[key] = UNAVAILABLE if backed else VIOLATION
    for checks in upper_checks_by_role.values():
        counts.update(checks.values())

    dep_sha = digest_by_role.get("deployed")
    row_sha = digest_by_role.get("row_cand")
    map_sha = digest_by_role.get("map_cand")
    selected_candidate = str(res.get("selected_candidate", ""))
    u_row_cand = _finite_claim(res.get("U_row_cand"))
    u_map_cand = _finite_claim(res.get("U_map_cand"))
    u_val = _finite_claim(res.get("U"))
    recomputed_winner = "goal_at_start"
    selected_info = {}
    if goal_at_start:
        integrity_checks["selected_candidate"] = PASS if selected_candidate == recomputed_winner else VIOLATION
    else:
        recomputed_avail: Dict[str, bool] = {}
        for role, _, _, available_key, _, upper_key in candidate_specs:
            info = candidate_info[role]
            upper = _finite_claim(res.get(upper_key))
            available = (role in digest_by_role and upper is not None
                         and upper_checks_by_role.get(role, {}).get(upper_key) != VIOLATION)
            recomputed_avail[role] = available
            integrity_checks[available_key] = PASS if res.get(available_key, False) is available else VIOLATION
            if available:
                finite_uppers = [
                    value for key in ("U_row", "U_global")
                    if (value := _finite_claim(info.get(key))) is not None
                ]
                consistent = (bool(finite_uppers) and upper == min(finite_uppers)
                              and ("U_best" not in info or _same_upper(upper, info["U_best"])))
                integrity_checks[upper_key] = PASS if consistent else VIOLATION

        def _ord(v: Any) -> float:
            fin = _finite_claim(v)
            return math.inf if fin is None else fin

        map_eff = u_map_cand if recomputed_avail["map_cand"] else None
        row_eff = u_row_cand if recomputed_avail["row_cand"] else None
        map_wins = _ord(map_eff) < _ord(row_eff)
        recomputed_winner = "map" if map_wins else "row"
        win_role = "map_cand" if map_wins else "row_cand"
        win_key = "U_map_cand" if map_wins else "U_row_cand"
        winning_sha = map_sha if map_wins else row_sha
        winning_upper = map_eff if map_wins else row_eff
        selected_info = candidate_info[win_role]
        row_u_r = candidate_info["row_cand"].get("U_row")
        map_u_r = candidate_info["map_cand"].get("U_row")
        row_winner_role = "row_cand" if _ord(row_u_r) <= _ord(map_u_r) else "map_cand"
        normalized_label = "row" if selected_candidate == "row_robust" else selected_candidate
        integrity_checks.update({
            "selected_candidate": PASS if normalized_label == recomputed_winner else VIOLATION,
            "deployed_policy": PASS if winning_sha is not None and dep_sha == winning_sha else VIOLATION,
            "deployed_upper": PASS if winning_upper is not None and u_val == winning_upper else VIOLATION,
            "winning_candidate_oracle": PASS if upper_checks_by_role.get(win_role, {}).get(win_key) in (PASS, UNDECIDED) else VIOLATION,
            "selected_upper_diagnostics": PASS if all(
                _same_upper(res.get(key), selected_info.get(key))
                for key in ("U_global", "U_tabular_row", "U_struct_row")
            ) else VIOLATION,
            "best_row_policy": PASS if (
                digest_by_role.get(row_winner_role) is not None
                and digest_by_role.get("row") == digest_by_role.get(row_winner_role)
            ) else VIOLATION,
            "best_row_upper": PASS if _same_upper(
                res.get("U_row"), candidate_info[row_winner_role].get("U_row")
            ) else VIOLATION,
            "map_global_binding": PASS if (
                "U_map_global" not in res
                or _same_upper(res.get("U_map_global"), candidate_info["map_cand"].get("U_global"))
            ) else VIOLATION,
        })
    counts[VIOLATION] += sum(check == VIOLATION for check in integrity_checks.values())

    if goal_at_start:
        j_dep_iv: Tuple[Any, Any] = (float(phi_goal), float(phi_goal))
    elif dep_sha in j_iv_by_sha:
        j_dep_iv = j_iv_by_sha[dep_sha]
    else:
        j_dep_iv = (math.inf, math.inf)
        counts[VIOLATION] += 1

    vs_mid = finite_or_none(midpoint_float(v_iv))
    j_mid = midpoint_float(j_dep_iv) if all(math.isfinite(float(x)) for x in j_dep_iv) else float("inf")
    l_val = lowers["L"]
    w_val = float(Fraction(u_val) - Fraction(l_val)) if u_val is not None and l_val is not None else float("inf")

    candidate_midpoints = {}
    for role in ("map_cand", "row_cand"):
        iv = j_iv_by_sha.get(digest_by_role.get(role))
        candidate_midpoints[role] = midpoint_float(iv) if iv is not None and all(math.isfinite(x) for x in iv) else None

    return {
        "s0": int(s0),
        "V_star": vs_mid,
        "V_star_interval": report_value_interval(v_iv),
        "J": j_mid,
        "J_interval": report_value_interval(j_dep_iv),
        "regret": j_mid - vs_mid if vs_mid is not None and math.isfinite(j_mid) else None,
        "L": l_val,
        "L_direct": lowers["L_direct"],
        "L_row": lowers["L_row"],
        "U": u_val,
        "U_global": _finite_claim(res.get("U_global")),
        "U_row": _finite_claim(res.get("U_row")),
        "U_tabular_row": _finite_claim(res.get("U_tabular_row")),
        "U_struct_row": _finite_claim(res.get("U_struct_row")),
        "U_row_cand": u_row_cand,
        "U_map_cand": u_map_cand,
        "J_row_cand": candidate_midpoints["row_cand"],
        "J_map_cand": candidate_midpoints["map_cand"],
        "U_minus_J": u_val - j_mid if u_val is not None and math.isfinite(j_mid) else float("inf"),
        "W": w_val,
        "deployed_sha256": dep_sha,
        "row_sha256": row_sha,
        "row_only_sha256": digest_by_role.get("row"),
        "map_sha256": map_sha,
        "recomputed_winner": recomputed_winner,
        "selected_candidate": selected_candidate,
        "map_available": bool(res.get("map_available", False)),
        "row_cand_available": bool(res.get("row_cand_available", False)),
        "occupancy_unobs_kl_hi": finite_or_none(selected_info.get("unobs_kl_hi")),
        "one_step_lower_fallback": bool(res.get("solver_status") == "same_event_1step_fallback"),
        "global_upper_fallback": upper_checks_by_role["deployed"].get("U_global") == UNAVAILABLE,
        "lower_bound_ms": float(res.get("lower_bound_ms", 0.0)),
        "policy_solve_ms": float(res.get("policy_solve_ms", 0.0)),
        "single_query_ms": float(res.get("single_query_ms", 0.0)),
        "amortized_query_ms": float(res.get("amortized_query_ms", 0.0)),
        "lower_checks": lower_checks,
        "upper_checks": upper_checks_by_role,
        "integrity_checks": integrity_checks,
        "oracle_pass_count": int(counts[PASS]),
        "zero_slack_violations": int(counts[VIOLATION]),
        "undecided_checks": int(counts[UNDECIDED]),
    }


def evaluate_option_a_row_kl_baseline(
    env: UnknownDiscreteKLEnv,
    true_support_csr: sp.csr_matrix,
    dataset: EmpiricalTrajectoryDataset,
    tasks: Sequence[Tuple[int, np.ndarray]],
    delta: float = 0.05,
    max_degree_bound: int = 8,
    max_rooms: int = 10,
    v_star_cache: Optional[Dict[int, Tuple[Any, Any]]] = None,
) -> Dict[str, Any]:
    """Run frozen s-rectangular Option A Row-KL + Clopper-Pearson + KT-cost baseline read-only."""
    t0 = time.perf_counter()
    table = build_row_kl_confidence_table(
        dataset,
        delta=delta,
        alpha0=0.5,
        max_degree_bound=max_degree_bound,
        intersect_clopper_pearson=True,
        cost_bound_mode="continuous_kt",
    )
    anchor_planner = UncompressedSpectralSchurPACPlanner(
        dataset, delta=delta, max_rooms=max_rooms, max_degree_bound=max_degree_bound
    )
    offline_init_ms = 1000.0 * (time.perf_counter() - t0)

    records: List[Dict[str, Any]] = []
    for idx, (s0, gm) in enumerate(tasks):
        counts: Counter = Counter()
        t_lo = time.perf_counter()
        low = float(same_event_value_lower_bound(table, gm, s0, anchor_planner.lam))
        lower_ms = 1000.0 * (time.perf_counter() - t_lo)

        t_anc = time.perf_counter()
        anc_res = anchor_planner.solve_unseen_goal(s0, gm, materialize_policy=True)
        anchor_ms = 1000.0 * (time.perf_counter() - t_anc)
        anchor_pi = anc_res["Pi_ext_csr"]
        row_res = solve_row_robust_policy(table, anchor_pi, gm, s0, anchor_planner.lam)
        sel_pi = row_res["Pi_ext_csr"]
        solve_ms = anchor_ms + float(row_res["query_ms"])

        esc_lo = escalation_endpoints([low], -math.inf)
        v_iv = None if v_star_cache is None else v_star_cache.get(idx)
        if v_iv is None or (v_iv[0] < low <= v_iv[1]):
            v_iv = certify_true_optimal_value_interval(env, gm, 0.0, s0, endpoints=esc_lo)
            if v_star_cache is not None:
                v_star_cache[idx] = v_iv

        counts[lower_interval_check(low, v_iv)] += 1

        u_sel = float(row_res["hi"])
        u_anc = float(row_res["anchor_hi"])
        j_mid = float("inf")
        j_iv: Tuple[Any, Any] = (math.inf, math.inf)
        for role_pi, u_claim in (("selected", sel_pi, u_sel), ("anchor", anchor_pi, u_anc)) if False else []:
            _ = (role_pi, u_claim)

        for is_dep, pi_mat, u_claim in ((True, sel_pi, u_sel), (False, anchor_pi, u_anc)):
            if pi_mat is None or not math.isfinite(u_claim):
                counts[VIOLATION] += 1
                continue
            sealed = serialize_policy_csr(pi_mat)
            pi_chk = deserialize_policy_csr(sealed)
            adm = _reachable_policy_rows(pi_chk, true_support_csr, gm, s0) is not None
            if not adm:
                counts[VIOLATION] += 1
                continue
            counts[PASS] += 1
            esc_hi = escalation_endpoints([u_claim], math.inf)
            iv_cur = certify_true_policy_value_interval(env, pi_chk, gm, 0.0, s0, endpoints=esc_hi)
            if not all(math.isfinite(endpoint) for endpoint in iv_cur):
                counts[UNDECIDED] += 1
                if is_dep:
                    j_iv = iv_cur
                continue
            counts[PASS if v_iv[0] <= iv_cur[1] else VIOLATION] += 1
            counts[upper_interval_check(iv_cur, u_claim)] += 1
            if is_dep:
                j_iv = iv_cur
                j_mid = midpoint_float(iv_cur)

        vs_mid = finite_or_none(midpoint_float(v_iv))
        w_val = float(Fraction(u_sel) - Fraction(low)) if (math.isfinite(u_sel) and math.isfinite(low)) else float("inf")
        records.append({
            "task_index": int(idx),
            "s0": int(s0),
            "V_star": vs_mid,
            "J": j_mid,
            "J_interval": report_value_interval(j_iv),
            "regret": j_mid - vs_mid if vs_mid is not None and math.isfinite(j_mid) else None,
            "L": low,
            "L_row": low,
            "U": u_sel,
            "anchor_U": u_anc,
            "U_minus_J": u_sel - j_mid if (math.isfinite(u_sel) and math.isfinite(j_mid)) else float("inf"),
            "W": w_val,
            "lower_bound_ms": lower_ms,
            "policy_solve_ms": solve_ms,
            "single_query_ms": lower_ms + solve_ms,
            "amortized_query_ms": lower_ms + solve_ms,
            "oracle_pass_count": int(counts[PASS]),
            "zero_slack_violations": int(counts[VIOLATION]),
            "undecided_checks": int(counts[UNDECIDED]),
        })

    return {
        "offline_init_ms": offline_init_ms,
        "tasks": records,
        "summary": summarize_verified_task_records(records),
    }


def evaluate_plugin_ce_baseline(
    env: UnknownDiscreteKLEnv,
    true_support_csr: sp.csr_matrix,
    dataset: EmpiricalTrajectoryDataset,
    tasks: Sequence[Tuple[int, np.ndarray]],
    v_star_cache: Optional[Dict[int, Tuple[Any, Any]]] = None,
) -> Dict[str, Any]:
    """Run uncertified PlugIn_CE baseline on the identical interaction log and post-seal oracle."""
    t0 = time.perf_counter()
    planner = PlugInCEFullGraphPlanner(dataset)
    offline_init_ms = 1000.0 * (time.perf_counter() - t0)

    records: List[Dict[str, Any]] = []
    for idx, (s0, gm) in enumerate(tasks):
        res = planner.solve_unseen_goal(s0, gm, materialize_policy=True)
        pi_mat = res["Pi_ext_csr"]
        v_iv = None if v_star_cache is None else v_star_cache.get(idx)
        if v_iv is None:
            v_iv = certify_true_optimal_value_interval(env, gm, 0.0, s0)
            if v_star_cache is not None:
                v_star_cache[idx] = v_iv
        vs_mid = finite_or_none(midpoint_float(v_iv))

        admissible = False
        j_mid = math.inf
        undecided = int(vs_mid is None)
        if pi_mat is not None:
            sealed = serialize_policy_csr(pi_mat)
            pi_chk = deserialize_policy_csr(sealed)
            admissible = _reachable_policy_rows(pi_chk, true_support_csr, gm, s0) is not None
            if admissible:
                j_iv = certify_true_policy_value_interval(env, pi_chk, gm, 0.0, s0)
                if all(math.isfinite(endpoint) for endpoint in j_iv):
                    j_mid = midpoint_float(j_iv)
                else:
                    j_mid = None
                    undecided += 1

        q_ms = float(res["query_ms"])
        records.append({
            "task_index": int(idx),
            "s0": int(s0),
            "V_star": vs_mid,
            "J": j_mid,
            "regret": None if undecided else j_mid - vs_mid if admissible else math.inf,
            "admissible_proper": bool(admissible),
            "undecided_checks": undecided,
            "policy_solve_ms": q_ms,
            "single_query_ms": q_ms,
            "amortized_query_ms": q_ms,
        })

    return {
        "offline_init_ms": offline_init_ms,
        "tasks": records,
        "summary": summarize_plugin_ce_records(records),
    }


def summarize_plugin_ce_records(records: Sequence[Dict[str, Any]]) -> Dict[str, Any]:
    resolved = [r for r in records if r["admissible_proper"] and not r["undecided_checks"]]
    undecided = sum(r["undecided_checks"] for r in records)
    mean_j = float(np.mean([r["J"] for r in resolved])) if resolved else None
    mean_regret = float(np.mean([r["regret"] for r in resolved])) if resolved else None
    all_resolved = bool(records) and len(resolved) == len(records)
    return {
        "n_tasks": len(records),
        "n_proper_deployments": len(resolved),
        "improper_deployments": sum(1 for r in records if not r["admissible_proper"]),
        "undecided_checks": undecided,
        "mean_V_star": (
            float(np.mean([r["V_star"] for r in records]))
            if records and all(r["V_star"] is not None for r in records) else None
        ),
        "mean_J": mean_j if all_resolved else (None if undecided else "+inf"),
        "mean_regret": mean_regret if all_resolved else (None if undecided else "+inf"),
        "mean_Proper_J": mean_j,
        "mean_Proper_regret": mean_regret,
        "mean_single_query_ms": float(np.mean([r["single_query_ms"] for r in records])) if records else 0.0,
    }


def summarize_verified_task_records(records: Sequence[Dict[str, Any]]) -> Dict[str, Any]:
    """Aggregate verified task records with exact zero-slack counts and attribution means."""
    n = len(records)
    if n == 0:
        return {"n_tasks": 0, "zero_slack_violations": 0, "undecided_checks": 0}

    def _mean_if_all_finite(key: str):
        vals = [r.get(key) for r in records]
        if any(v is None or isinstance(v, str) or not math.isfinite(float(v)) for v in vals):
            return None
        return float(np.mean([float(v) for v in vals]))

    w_vals = [r["W"] for r in records if isinstance(r.get("W"), (int, float)) and math.isfinite(float(r["W"]))]
    unobs_vals = [float(r["occupancy_unobs_kl_hi"]) for r in records if r.get("occupancy_unobs_kl_hi") is not None]
    map_avail = sum(1 for r in records if r.get("map_available"))
    map_sel = sum(1 for r in records if r.get("recomputed_winner", r.get("selected_candidate")) == "map")

    one_step_fb = sum(1 for r in records if r.get("one_step_lower_fallback"))
    glob_fb = sum(1 for r in records if r.get("global_upper_fallback"))

    return {
        "n_tasks": n,
        "oracle_pass_count": int(sum(int(r.get("oracle_pass_count", 0)) for r in records)),
        "zero_slack_violations": int(sum(int(r.get("zero_slack_violations", 0)) for r in records)),
        "undecided_checks": int(sum(int(r.get("undecided_checks", 0)) for r in records)),
        "mean_V_star": _mean_if_all_finite("V_star"),
        "mean_L": _mean_if_all_finite("L"),
        "mean_L_direct": _mean_if_all_finite("L_direct"),
        "mean_L_row": _mean_if_all_finite("L_row"),
        "mean_J": _mean_if_all_finite("J"),
        "mean_regret": _mean_if_all_finite("regret"),
        "mean_U": _mean_if_all_finite("U"),
        "mean_U_global": _mean_if_all_finite("U_global"),
        "mean_U_row": _mean_if_all_finite("U_row"),
        "mean_U_tabular_row": _mean_if_all_finite("U_tabular_row"),
        "mean_U_struct_row": _mean_if_all_finite("U_struct_row"),
        "mean_U_minus_J": _mean_if_all_finite("U_minus_J"),
        "mean_W": float(sum(Fraction(float(w)) for w in w_vals) / n) if len(w_vals) == n else None,
        "median_W": float(np.median(w_vals)) if w_vals else None,
        "max_W": float(np.max(w_vals)) if len(w_vals) == n else None,
        "map_available_count": map_avail,
        "map_selected_count": map_sel,
        "map_selection_rate": float(map_sel / n),
        "mean_occupancy_unobs_kl_hi": float(np.mean(unobs_vals)) if unobs_vals else None,
        "max_occupancy_unobs_kl_hi": float(np.max(unobs_vals)) if unobs_vals else None,
        "one_step_lower_fallback_count": one_step_fb,
        "global_upper_fallback_count": glob_fb,
        "task_fallback_count": one_step_fb + glob_fb,
        "mean_lower_bound_ms": float(np.mean([float(r.get("lower_bound_ms", 0.0)) for r in records])),
        "mean_policy_solve_ms": float(np.mean([float(r.get("policy_solve_ms", 0.0)) for r in records])),
        "mean_single_query_ms": float(np.mean([float(r.get("single_query_ms", 0.0)) for r in records])),
        "mean_amortized_query_ms": float(np.mean([float(r.get("amortized_query_ms", 0.0)) for r in records])),
    }
