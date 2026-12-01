"""Dev Benchmark Runner & Markdown Report Generator for Option B
(`learned_portal_phase3.kriging_green_certificates.run_option_b_dev_benchmark`).

Evaluates across:
  1. `e1_2d_passive`: E1 Rotated Multiroom 2D (`seeds 2000..2003`, `240k` passive, `4 x 16 = 64` tasks)
  2. `e1_2d_active`:  E1 Rotated Multiroom 2D (`seeds 2000..2003`, `240k` portal-directed active, `4 x 16 = 64` tasks)
  3. `e2_3d_passive`: E2 Curved 3D Cave (`seeds 5000..5003`, `460k` passive, `4 x 24 = 96` tasks — ZERO holdout seeds!)
  4. `adversarial_cliff_2d`: Non-smooth discontinuous cost & shear-vortex cliff (`seed 9100`, `60k`, `16` tasks)
  5. `e2_prefix_split_ablation_50_50`: Paired 20/80 and 50/50 on the same E2 logs and tasks
  6. `track2b_radius_1p50_ablation`: Conservative diagonal-inclusive step radius `r_max = 1.50 * h_grid` on E1 `2000` Active & E2 `5000`

Saves strict JSON (`allow_nan=False`) `summary.json` and `REPORT_OPTION_B_DEV.md` in
`retained_evidence/green_kriging_option_b_dev_round3/`.
"""
from __future__ import annotations

import argparse
import os

from green_response.core import enforce_single_thread_env

enforce_single_thread_env(force=True)

from concurrent.futures import ProcessPoolExecutor, as_completed
import gzip
import hashlib
import json
import math
from pathlib import Path
import time
from typing import Dict, List, Optional, Tuple

import numpy as np
import scipy.sparse as sp

from learned_portal_phase3 import compute_phase3_manifest
from learned_portal_phase3.baselines_and_contracts import PlugInCEFullGraphPlanner
from learned_portal_phase3.kriging_green_certificates import (
    KrigingGreenSPQLPlanner,
    certify_true_optimal_value_interval,
    certify_true_policy_value_interval,
    deserialize_policy_csr,
    serialize_policy_csr,
    verify_finite_feature_cost_contract,
    collect_chronological_split_active,
    collect_chronological_split_passive,
    select_public_entry_states,
)
from learned_portal_phase3.kriging_green_certificates.basis_and_priors import _collect_passive_splits
from learned_portal_phase3.kriging_green_certificates.kriging_transition_certificate import (
    _post_seal_transition_witness,
)
from learned_portal_phase3.kriging_green_certificates.multistep_certificates_and_spql import (
    _dataset_sha256,
    _outward_float_interval,
)
from learned_portal_phase3.kriging_green_certificates.run_option_b_confirmation import (
    DEV_ROUND_DIR,
    DEV_ROUND_ID,
    _source_paths,
)
from learned_portal_phase3.row_confidence_study.run_fixed_data_row_confidence_study import (
    EXPECTED_P3_TOPLEVEL_SHA256,
    same_event_value_lower_bound,
    verify_all_baselines_untouched,
)
from learned_portal_phase3.spql_core import (
    SPQLPlanner,
    UnknownDiscreteKLEnv,
    build_curved_3d_cave_env,
    build_rotated_multiroom_2d_env,
    sample_unseen_goal_tasks,
)

ROOT = Path(__file__).resolve().parents[2]
OUT_DIR = DEV_ROUND_DIR

REGIMES = (
    "regime_0_tabular",
    "regime_0_tabular_multistep_known",
    "regime_0_tabular_multistep_radius",
    "regime_b1_graph_green",
    "regime_b2_track2a",
    "regime_b2_track2b",
)
WARMUP_PREFIX_FRAC = 0.20
PREFIX_50_KEY = "regime_b2_track2b_prefix_50_50"
KNOWN_TABULAR = "regime_0_tabular_multistep_known"
RADIUS_TABULAR = "regime_0_tabular_multistep_radius"
TIMING_FIELDS = ("query_ms", "lower_bound_ms", "policy_solve_ms", "single_query_ms", "amortized_query_ms")
SPLIT_FIELDS = (
    "interaction_budget_steps",
    "disjoint_prefix_visits",
    "disjoint_suffix_visits",
    "regime_fit_visits",
)


def build_adversarial_cliff_2d_env(seed: int = 9100, grid_n: int = 24) -> UnknownDiscreteKLEnv:
    """Adversarial non-smooth 2D environment with discontinuous quadrant/stripe cost cliffs
    and counter-clockwise discontinuous shear vortex driving trajectories across all cliff lines.
    """
    xs = np.linspace(-0.85, 0.85, grid_n)
    gx, gy = np.meshgrid(xs, xs, indexing="ij")
    pts = np.column_stack([gx.ravel(), gy.ravel()])
    N = len(pts)

    cliff_mask = ((pts[:, 0] >= 0.0) ^ (pts[:, 1] >= 0.0)) | (np.abs(pts[:, 0] - 0.35) < 0.12)
    q_true = np.where(cliff_mask, 0.585, 0.045).astype(float)
    b_vec = np.column_stack([
        np.where(pts[:, 1] < 0.0, 1.9, -1.9),
        np.where(pts[:, 0] < 0.0, -1.9, 1.9),
    ])

    p_rows, p_cols, p_vals = [], [], []
    for i in range(N):
        ix, iy = divmod(i, grid_n)
        nbs = [i]
        wts = [0.15]
        for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            nx, ny = ix + dx, iy + dy
            if 0 <= nx < grid_n and 0 <= ny < grid_n:
                nb = nx * grid_n + ny
                step_v = np.array([float(dx), float(dy)], dtype=float)
                nbs.append(nb)
                wts.append(float(np.exp(np.dot(b_vec[i], step_v))))
        w_arr = np.asarray(wts, dtype=float)
        w_arr /= float(np.sum(w_arr))
        p_rows.extend([i] * len(nbs))
        p_cols.extend(nbs)
        p_vals.extend(w_arr.tolist())

    P_true = sp.csr_matrix((p_vals, (p_rows, p_cols)), shape=(N, N))
    rooms = ((pts[:, 0] >= 0.0).astype(np.int64) * 2 + (pts[:, 1] >= 0.0).astype(np.int64))
    _ = seed
    return UnknownDiscreteKLEnv(
        name="AdversarialCliffShear2D",
        n_states=N,
        P_true=P_true,
        q_true=q_true,
        q_min=0.04,
        q_max=0.60,
        lam=1.0,
        cost_noise_std=0.03,
        coords=pts,
        true_room_hint_for_eval=rooms,
    )


def _finite_float_or_str(val: float):
    if math.isfinite(val):
        return float(val)
    return "nan" if math.isnan(val) else "+inf" if val > 0 else "-inf"


def _finite_float_or_none(val: Optional[float]) -> Optional[float]:
    if val is None or not math.isfinite(float(val)):
        return None
    return float(val)


def _evaluate_single_seed_job(job: dict) -> dict:
    """Evaluate Coarse and Full on one dev map with shared logs and tasks."""
    enforce_single_thread_env(force=True)
    panel = job["panel"]
    sd = int(job["seed"])
    delta = float(job.get("delta", 0.05))
    eps_tol = float(job.get("eps_tol", 0.15))
    r_max_mult = job.get("r_max_mult")
    split_50 = None
    dev_seeds = {
        "e1_2d_passive": range(2000, 2004), "e1_2d_active": range(2000, 2004),
        "e2_3d_passive": range(5000, 5004), "adversarial_cliff_2d": (9100,),
    }
    if sd not in dev_seeds.get(panel, ()):
        raise ValueError(f"Invalid Option B dev map {panel}, seed {sd}.")

    if panel in ("e1_2d_passive", "e1_2d_active"):
        grid_n = 40
        env = build_rotated_multiroom_2d_env(seed=sd, grid_n=grid_n, angle_deg=37.0, door_half_width=0.10, add_baffles=True)
        # Finding 04: Purely public F_0-measurable geometric entry states (ZERO room hints!)
        es = select_public_entry_states(env.coords, radius=0.25)
        tasks = sample_unseen_goal_tasks(env, n_tasks=16, seed=sd + 1000, goal_radius_nodes=6, avoid_states=None)
        if panel == "e1_2d_passive":
            split = collect_chronological_split_passive(
                env, total_steps=240000, prefix_frac=WARMUP_PREFIX_FRAC,
                episode_len=110, seed=sd + 240000, entry_states=es, ambient_reset_prob=0.10,
            )
        else:
            split = collect_chronological_split_active(
                env, total_steps=240000, episode_len=110, seed=sd + 240017,
                entry_states=es, ambient_reset_prob=0.10, warmup_frac=WARMUP_PREFIX_FRAC,
            )
    elif panel == "e2_3d_passive":
        grid_n = 38
        env = build_curved_3d_cave_env(seed=sd, gn=grid_n)
        if job.get("paired_prefix_ablation"):
            split, split_50 = _collect_passive_splits(
                env, total_steps=460000, prefix_fracs=(WARMUP_PREFIX_FRAC, 0.50),
                episode_len=100, seed=sd + 300,
            )
        else:
            split = collect_chronological_split_passive(
                env, total_steps=460000, prefix_frac=WARMUP_PREFIX_FRAC, episode_len=100, seed=sd + 300,
            )
        tasks = sample_unseen_goal_tasks(env, n_tasks=24, seed=sd + 600, goal_radius_nodes=12, avoid_states=None)
    elif panel == "adversarial_cliff_2d":
        grid_n = 24
        env = build_adversarial_cliff_2d_env(seed=sd, grid_n=grid_n)
        split = collect_chronological_split_passive(
            env, total_steps=60000, prefix_frac=WARMUP_PREFIX_FRAC, episode_len=80, seed=9200, ambient_reset_prob=1.0
        )
        tasks = sample_unseen_goal_tasks(env, n_tasks=16, seed=9300, goal_radius_nodes=5, avoid_states=None)
    else:
        raise ValueError(f"Unknown panel: {panel}")

    ds_full = split.full_dataset
    sup_true = (env.P_true > 0).astype(float).tocsr()
    sup_true.sort_indices()
    regimes = (RADIUS_TABULAR, "regime_b2_track2b") if r_max_mult is not None else REGIMES
    regime_splits = [(reg, reg, split) for reg in regimes]
    if split_50 is not None:
        regime_splits.append((PREFIX_50_KEY, "regime_b2_track2b", split_50))
    regime_out: Dict[str, dict] = {}
    v_intervals = {}
    policies = {}
    task_specs = [
        {"s0": int(s0), "phi_goal": 0.0, "n_states": len(gm),
         "goal_mask_bits_hex": np.packbits(gm, bitorder="little").tobytes().hex(),
         "goal_mask_sha256": hashlib.sha256(np.asarray(gm, dtype=bool).tobytes()).hexdigest()}
        for s0, gm in tasks
    ]

    # The public lattice has axis-neighbor steps. The cliff grid spans 1.7,
    # so the same public 2.0 span also bounds its axis-neighbor steps.
    h_grid = 2.0 / (grid_n - 1)
    r_max_arg = (1.05 if r_max_mult is None else float(r_max_mult)) * h_grid

    for reg_key, reg, reg_split in regime_splits:
        ds_warm, ds_inf = reg_split.warmup_dataset, reg_split.inference_dataset
        use_split = reg in ("regime_b1_graph_green", "regime_b2_track2b")
        ds_in = ds_inf if use_split else ds_full
        c_in = env.coords if reg.startswith("regime_b2") or reg == RADIUS_TABULAR else None
        s_in = sup_true if reg in (KNOWN_TABULAR, "regime_b1_graph_green", "regime_b2_track2a") else None
        public_r = r_max_arg if reg in (RADIUS_TABULAR, "regime_b2_track2b") else None
        pl = KrigingGreenSPQLPlanner(
            ds_in, regime=reg, coords=c_in, known_support_csr=s_in, r_max=public_r,
            split_dataset=reg_split if use_split else None, delta=delta, eps_tol=eps_tol,
        )

        full_records, coarse_records = [], []
        for task_idx, (s0, gm) in enumerate(tasks):
            lo_pair = pl.certify_lower_bounds_pair(s0, gm, include_row_kl_bound=True)
            rf = pl.solve_full_resolution_policy(s0, gm, precomputed_lower=lo_pair, include_row_kl_lower=True)
            rc = pl.solve_coarse_spql_policy(s0, gm, precomputed_lower=lo_pair, include_row_kl_lower=True)
            for result in (rf, rc):
                for matrix_key, hash_key in (
                    ("Pi_ext_csr", "policy_sha256"), ("Pi_row_csr", "row_policy_sha256"),
                    ("Pi_row_cand_csr", "row_cand_policy_sha256"), ("Pi_map_csr", "map_policy_sha256"),
                ):
                    if result[matrix_key] is None:
                        continue
                    digest = result[hash_key]
                    if digest not in policies:
                        policy = serialize_policy_csr(result[matrix_key])
                        if digest != policy["sha256"]:
                            raise AssertionError("Policy changed before sealing.")
                        policies[digest] = policy

            # The verifier consumes only the sealed policy and query after both
            # planners have selected and certified their candidates.
            lowers = (lo_pair["L"], lo_pair["L_direct"], lo_pair["L_row"])
            v_interval = v_intervals.get(task_idx)
            if v_interval is None or any(v_interval[0] < lower <= v_interval[1] for lower in lowers):
                v_interval = certify_true_optimal_value_interval(env, gm, 0.0, s0, endpoints=lowers)
                v_intervals[task_idx] = v_interval
            vs = 0.5 * float(v_interval[0]) + 0.5 * float(v_interval[1])
            verified = {}

            def verify_policy(digest, *endpoints):
                if not digest:
                    return (0.0, 0.0) if gm[s0] else (np.inf, np.inf)
                interval = verified.get(digest)
                if interval is None or any(interval[0] <= endpoint < interval[1] for endpoint in endpoints):
                    policy = deserialize_policy_csr(policies[digest])
                    interval = certify_true_policy_value_interval(env, policy, gm, 0.0, s0, endpoints=endpoints)
                    verified[digest] = interval
                return interval

            one_step = regime_out.get("regime_0_tabular") or regime_out.get(RADIUS_TABULAR)
            lo_1 = (one_step["full_res_tasks"][task_idx]["L_1step_tabular"] if one_step is not None else
                    same_event_value_lower_bound(pl.tabular_table, gm, s0, pl.lam))
            matched = RADIUS_TABULAR if reg == "regime_b2_track2b" else KNOWN_TABULAR
            matched_result = regime_out.get(matched)
            matched_lower = (matched_result["full_res_tasks"][task_idx]["L"] if matched_result is not None
                             else lo_pair["L"] if reg in (KNOWN_TABULAR, RADIUS_TABULAR) else None)
            for mode_name, mode_list, res in (("full_res", full_records, rf), ("coarse_spql", coarse_records, rc)):
                j_dep_iv = verify_policy(
                    res["policy_sha256"], res["U"], res["U_struct_row"], res["U_global"], res["U_tabular_row"]
                )
                j_row_iv = verify_policy(res["row_policy_sha256"], res["U_row"])
                j_rc_iv = verify_policy(res["row_cand_policy_sha256"], res["U_row_cand"],
                                        *[res["info_row"].get(k, np.inf) for k in ("U_row", "U_global", "U_tabular_row")])
                j_map_iv = verify_policy(res["map_policy_sha256"], res["U_map_cand"],
                                         *[res["info_map"].get(k, np.inf) for k in ("U_row", "U_global", "U_tabular_row")])

                def midpoint(interval):
                    return 0.5 * float(interval[0]) + 0.5 * float(interval[1])

                checks = [
                    (j_dep_iv, (res["U"], res["U_struct_row"], res["U_global"], res["U_tabular_row"])),
                    (j_row_iv, (res["U_row"],)),
                ]
                for available, interval, info, upper in (
                    (res["row_cand_available"], j_rc_iv, res["info_row"], res["U_row_cand"]),
                    (res["map_available"], j_map_iv, res["info_map"], res["U_map_cand"]),
                ):
                    if available:
                        checks.append((interval, (upper, info["U_row"], info["U_global"], info["U_tabular_row"])))
                primary_finite = all(map(math.isfinite, (
                    *lowers, *v_interval, *j_dep_iv, *j_row_iv, res["U"], res["U_row"],
                )))
                # Optimality supplies V* <= J for an admissible policy. The
                # interval test also rejects any discrepancy between the solvers.
                violated = (not primary_finite or max(lowers) > v_interval[0] or any(
                    not all(map(math.isfinite, interval)) or v_interval[0] > interval[1]
                    or any(interval[1] > upper for upper in uppers if math.isfinite(upper))
                    for interval, uppers in checks
                ))
                if violated:
                    print(
                        f"Zero-slack verification failed on {panel} seed={sd} task={task_idx} "
                        f"{reg_key} ({mode_name}), L={lowers}, V*={v_interval}, J and U={checks}", flush=True
                    )
                selected_info = res["info_map"] if res["selected_candidate"] == "map" else res["info_row"]
                breakdown = {
                    label: {key: _finite_float_or_str(float(value)) if value is not None else None
                            for key, value in info.items()}
                    for label, info in (("row_cand", res["info_row"]), ("map_cand", res["info_map"]))
                }
                mode_list.append({
                    "task_index": int(task_idx), "s0": int(s0), "V_star": _finite_float_or_str(vs),
                    "V_star_interval": [_finite_float_or_str(value) for value in _outward_float_interval(v_interval)],
                    "J_interval": [_finite_float_or_str(value) for value in _outward_float_interval(j_dep_iv)],
                    "J_row_interval": [_finite_float_or_str(value) for value in _outward_float_interval(j_row_iv)],
                    "J_row_cand_interval": [_finite_float_or_str(value) for value in _outward_float_interval(j_rc_iv)] if res["row_cand_available"] else None,
                    "J_map_interval": [_finite_float_or_str(value) for value in _outward_float_interval(j_map_iv)] if res["map_available"] else None,
                    "L": _finite_float_or_str(res["L"]), "L_direct": _finite_float_or_str(res["L_direct"]), "L_row": _finite_float_or_str(res["L_row"]),
                    "L_1step_tabular": float(lo_1), "L_tab_multistep": matched_lower,
                    "J": _finite_float_or_str(midpoint(j_dep_iv)), "J_row": _finite_float_or_str(midpoint(j_row_iv)),
                    "J_row_cand": _finite_float_or_none(midpoint(j_rc_iv)),
                    "J_map": _finite_float_or_none(midpoint(j_map_iv)),
                    "U": _finite_float_or_str(res["U"]), "U_global": _finite_float_or_str(res["U_global"]),
                    "U_row": _finite_float_or_str(res["U_row"]), "U_tabular_row": _finite_float_or_str(res["U_tabular_row"]),
                    "U_struct_row": _finite_float_or_str(res["U_struct_row"]),
                    "U_global_coupled": _finite_float_or_str(res["U_global"]),
                    "U_row_cand": _finite_float_or_none(res["U_row_cand"]),
                    "U_map_cand": _finite_float_or_none(res["U_map_cand"]),
                    "U_map_global": _finite_float_or_none(res["U_map_global"]),
                    "occupancy_unobs_kl_hi": selected_info.get("unobs_kl_hi"),
                    "candidate_breakdown": breakdown,
                    "selected_candidate": res["selected_candidate"],
                    "row_cand_available": res["row_cand_available"], "map_available": res["map_available"],
                    **{key: res[key] for key in ("policy_sha256", "row_policy_sha256", "row_cand_policy_sha256",
                                               "map_policy_sha256", "cache_key_sha256")},
                    "width": _finite_float_or_str(res["width"]), "width_row": _finite_float_or_str(res["width_row"]),
                    **{field: float(res[field]) for field in TIMING_FIELDS},
                    "query_ms": float(res["amortized_query_ms"]),
                    "offline_init_ms": float(pl.offline_init_ms),
                    "effective_improvement_rounds": res.get("effective_improvement_rounds"),
                    "effective_polish_rounds": res.get("effective_polish_rounds"),
                    "active_portal_dofs": int(res.get("active_portal_dofs", 0)),
                    "full_portal_dofs": int(res.get("full_portal_dofs", pl.pes_portal_chan.n_g)),
                    "one_step_lower_fallback": lo_pair["status"] == "same_event_1step_fallback",
                    "global_upper_fallback": not math.isfinite(res["U_global"]),
                    "viol_any": bool(violated),
                })

        audit = None
        if pl.spatial_cost_basis is not None and np.all(np.isfinite(pl.spatial_cost_basis.nystrom_tail_sd)):
            audit = verify_finite_feature_cost_contract(
                env.q_true, pl.cost_cert.q_mid, pl.spatial_cost_basis.Psi,
                pl.spatial_cost_basis.nystrom_tail_sd, pl.cost_cert.B_q, pl.cost_cert.eps_trunc_q,
            )
            audit = {key: _finite_float_or_str(value) if isinstance(value, float) else value for key, value in audit.items()}
        elif pl.spatial_cost_basis is not None:
            audit = {"passed": False, "reason": "unverified_nystrom_basis"}
        transition_audit = None
        if reg in ("regime_b2_track2a", "regime_b2_track2b"):
            witness = _post_seal_transition_witness(env.P_true, pl.trans_cert, pl.effective_config)
            transition_audit = {key: _finite_float_or_str(value) if isinstance(value, float) else value
                                for key, value in witness.items()}
        o1_mask = ds_warm.trans_counts.astype(bool).tocsr()
        o1_mask.eliminate_zeros()
        row_deg_warm = np.diff(o1_mask.indptr)
        hits_csr = ds_inf.trans_counts.multiply(o1_mask).tocsr()
        raw_o1_hits = int(hits_csr.sum())
        effective_hits = int(hits_csr[row_deg_warm >= 2].sum())
        suffix_visits = int(ds_inf.visit_counts.sum())
        vis_m = ds_full.visit_counts > 0
        if pl.kg_row_table is not None:
            fin_r = pl.kg_row_table.kl_radii_hi[np.isfinite(pl.kg_row_table.kl_radii_hi)]
            r_kl_med = float(np.median(fin_r)) if len(fin_r) > 0 else float("inf")
        else:
            r_kl_med = float(np.median(pl.tabular_table.kl_radii_hi[vis_m]))
        qw_med = float(np.median(pl.q_hi - pl.q_lo))

        regime_out[reg_key] = {
            "seed": sd,
            "effective_config": pl.effective_config, "config_sha256": pl.config_sha256,
            "dataset_sha256": pl.dataset_sha256,
            "post_seal_finite_feature_cost_contract": audit,
            "post_seal_finite_feature_transition_contract": transition_audit,
            "median_prefix_visits": float(np.median(ds_warm.visit_counts)),
            "median_prefix_degree": float(np.median(row_deg_warm)),
            "raw_o1_hits": raw_o1_hits,
            "effective_conditional_hits": effective_hits,
            "suffix_escape_rate": (suffix_visits - raw_o1_hits) / suffix_visits if suffix_visits else 0.0,
            "n_states": int(env.n_states),
            "interaction_budget_steps": reg_split.warmup_budget_steps + reg_split.inference_budget_steps,
            "disjoint_prefix_visits": int(np.sum(ds_warm.visit_counts)),
            "disjoint_suffix_visits": int(np.sum(ds_inf.visit_counts)),
            "regime_fit_visits": int(np.sum(ds_in.visit_counts)),
            "offline_init_ms": float(pl.offline_init_ms),
            "q_width_median": qw_med,
            "r_kl_hi_median": _finite_float_or_str(r_kl_med),
            "cost_gof_passed": bool(pl.cost_cert.gof_passed) if pl.cost_cert is not None else True,
            "cost_gof_fallback": bool(pl.cost_cert.gof_fallback_triggered) if pl.cost_cert is not None else False,
            "cost_gof_reason": str(pl.cost_cert.gof_reason) if pl.cost_cert is not None else "tabular_kt",
            "trans_gof_passed": bool(pl.trans_cert.gof_passed) if pl.trans_cert is not None else True,
            "trans_gof_fallback": bool(pl.trans_cert.gof_fallback_triggered) if pl.trans_cert is not None else False,
            "trans_gof_reason": str(pl.trans_cert.gof_reason) if pl.trans_cert is not None else "tabular_row_kl_cp",
            "ellipsoid_radius_R": _finite_float_or_str(pl.trans_cert.ellipsoid_radius_R) if pl.trans_cert is not None else 0.0,
            "curv_factor_c": float(pl.trans_cert.curv_factor_c) if pl.trans_cert is not None else 0.0,
            "full_res_tasks": full_records,
            "coarse_spql_tasks": coarse_records,
        }

    # Reference frozen baselines use the same full interaction log.
    pl_ce = PlugInCEFullGraphPlanner(ds_full)
    pl_sp_froz = SPQLPlanner(ds_full, delta=delta, eps_tol=eps_tol, max_rooms=10, max_degree_bound=8)
    j_ce_list, j_sp_froz_list = [], []
    for s0, gm in tasks:
        r_ce = pl_ce.solve_unseen_goal(s0, gm)
        r_sp = pl_sp_froz.solve_unseen_goal(s0, gm, materialize_policy=True)
        j_ce_list.append(float(env.evaluate_deployed_policy_true_cost(r_ce["Pi_ext_csr"], gm, 0.0, s0)))
        j_sp_froz_list.append(float(env.evaluate_deployed_policy_true_cost(r_sp["Pi_ext_csr"], gm, 0.0, s0)))

    return {
        "panel": panel,
        "seed": sd,
        "r_max_mult": r_max_mult,
        "j_plugin_ce": j_ce_list,
        "j_frozen_spql": j_sp_froz_list,
        "v_stars": [0.5 * float(lo) + 0.5 * float(hi)
                    for lo, hi in (v_intervals[i] for i in range(len(tasks)))],
        "task_specs": task_specs,
        "full_log_sha256": _dataset_sha256(ds_full),
        "sealed_policy_csr_by_sha256": policies,
        "regimes": regime_out,
    }


def _parse_float_field(v) -> float:
    if v is None:
        return float("inf")
    if isinstance(v, str):
        return float(v)
    return float(v)


@np.errstate(invalid="ignore", over="ignore")
def _aggregate_mode_records(records: List[dict]) -> dict:
    n = len(records)
    vs = np.array([r["V_star"] for r in records], dtype=float)
    L_best = np.array([r["L"] for r in records], dtype=float)
    L_dir = np.array([r["L_direct"] for r in records], dtype=float)
    L_row = np.array([r["L_row"] for r in records], dtype=float)
    J_dep = np.array([r["J"] for r in records], dtype=float)
    J_row = np.array([r["J_row"] for r in records], dtype=float)
    J_map_vals = [r["J_map"] for r in records if r.get("map_available", False) and r.get("J_map") is not None]
    vs_map_vals = [float(r["V_star"]) for r in records if r.get("map_available", False) and r.get("J_map") is not None]
    U_best = np.array([r["U"] for r in records], dtype=float)
    U_glob = np.array([_parse_float_field(r["U_global"]) for r in records], dtype=float)
    U_row = np.array([r["U_row"] for r in records], dtype=float)
    W_best = np.array([r["width"] for r in records], dtype=float)
    W_row = np.array([r["width_row"] for r in records], dtype=float)
    occupancy_penalties = [r["occupancy_unobs_kl_hi"] for r in records if r["occupancy_unobs_kl_hi"] is not None]
    act_dofs = np.array([r["active_portal_dofs"] for r in records], dtype=float)
    full_dofs = np.array([r["full_portal_dofs"] for r in records], dtype=float)
    map_sel_cnt = int(sum(1 for r in records if r.get("selected_candidate") == "map"))
    map_avail_cnt = int(sum(1 for r in records if r.get("map_available", False)))

    has_map = len(J_map_vals) == n and n > 0
    fin_w = W_best[np.isfinite(W_best)]
    fin_wr = W_row[np.isfinite(W_row)]
    fin_ug = U_glob[np.isfinite(U_glob)]

    pass_rates = {}
    for thr in (0.15, 1.0, 5.0, 10.0, 15.0, 20.0, 30.0):
        key = f"le_{str(thr).replace('.', 'p')}"
        cnt = int(np.sum(W_best <= thr))
        pass_rates[key] = {"count": cnt, "total": n, "rate": float(cnt / max(1, n))}

    return {
        "n_tasks": n,
        "zero_slack_violations": int(np.sum([1 for r in records if r["viol_any"]])),
        "map_available_tasks": map_avail_cnt,
        "map_selected_tasks": map_sel_cnt,
        "mean_V_star": _finite_float_or_str(float(np.mean(vs))),
        # Coupled / Best certified metrics (`L = max(L_direct, L_row)`, `U = min(U_global, U_row)`)
        "mean_L": _finite_float_or_str(float(np.mean(L_best))),
        "mean_L_direct": _finite_float_or_str(float(np.mean(L_dir))),
        "mean_J": _finite_float_or_str(float(np.mean(J_dep))),
        "mean_regret": _finite_float_or_str(float(np.mean(J_dep - vs))),
        "mean_U": _finite_float_or_str(float(np.mean(U_best))),
        "mean_U_global": _finite_float_or_str(float(np.mean(U_glob))) if len(fin_ug) == n else "+inf",
        "mean_excess_U_minus_J": _finite_float_or_str(float(np.mean(U_best - J_dep))),
        "mean_width": _finite_float_or_str(float(np.mean(W_best))) if len(fin_w) == n else "+inf",
        "median_width": _finite_float_or_str(float(np.median(W_best))) if len(fin_w) > 0 else "+inf",
        "max_width": _finite_float_or_str(float(np.max(W_best))) if len(fin_w) == n else "+inf",
        # Row-projected metrics (`L_row`, `J_row`, `U_row`, `width_row = U_row - L_row`)
        "mean_L_row": _finite_float_or_str(float(np.mean(L_row))),
        "mean_J_row": _finite_float_or_str(float(np.mean(J_row))),
        "mean_regret_row": _finite_float_or_str(float(np.mean(J_row - vs))),
        "mean_U_row": _finite_float_or_str(float(np.mean(U_row))),
        "mean_width_row": _finite_float_or_str(float(np.mean(W_row))) if len(fin_wr) == n else "+inf",
        "median_width_row": _finite_float_or_str(float(np.median(W_row))) if len(fin_wr) > 0 else "+inf",
        # Pure Pi_KG_MAP metrics (when available across all tasks)
        "mean_J_map": float(np.mean(J_map_vals)) if has_map else None,
        "mean_regret_map": float(np.mean(np.array(J_map_vals) - np.array(vs_map_vals))) if has_map else None,
        # Efficiency & Portal DOFs
        **{f"mean_{field}": float(np.mean([r[field] for r in records])) for field in TIMING_FIELDS},
        "mean_occupancy_unobs_kl_hi": float(np.mean(occupancy_penalties)) if occupancy_penalties else None,
        "occupancy_unobs_kl_available_tasks": len(occupancy_penalties),
        "one_step_lower_fallback_tasks": sum(r["one_step_lower_fallback"] for r in records),
        "global_upper_fallback_tasks": sum(r["global_upper_fallback"] for r in records),
        "mean_active_portal_dofs": float(np.mean(act_dofs)),
        "mean_full_portal_dofs": float(np.mean(full_dofs)),
        "pass_rates": pass_rates,
    }


@np.errstate(invalid="ignore", over="ignore")
def _aggregate_panel(panel_name: str, seed_results: List[dict], regimes=None) -> dict:
    seed_results = sorted(seed_results, key=lambda d: d["seed"])
    seeds = [d["seed"] for d in seed_results]
    all_vs = np.array([v for d in seed_results for v in d["v_stars"]], dtype=float)
    all_ce = [v for d in seed_results for v in d["j_plugin_ce"]]
    all_sp_froz = [v for d in seed_results for v in d["j_frozen_spql"]]

    reg_keys = regimes if regimes is not None else seed_results[0]["regimes"]
    regimes_summary = {}
    for rk in reg_keys:
        r_seeds = [d["regimes"][rk] for d in seed_results]
        full_all = [rec for rs in r_seeds for rec in rs["full_res_tasks"]]
        coarse_all = [rec for rs in r_seeds for rec in rs["coarse_spql_tasks"]]

        r_kl_vals = [_parse_float_field(rs["r_kl_hi_median"]) for rs in r_seeds]
        regimes_summary[rk] = {
            "n_seeds": len(r_seeds),
            "mean_n_states": float(np.mean([rs["n_states"] for rs in r_seeds])),
            **{f"mean_{field}": float(np.mean([rs[field] for rs in r_seeds])) for field in SPLIT_FIELDS},
            "mean_offline_init_ms": float(np.mean([rs["offline_init_ms"] for rs in r_seeds])),
            "median_q_width": float(np.mean([rs["q_width_median"] for rs in r_seeds])),
            "median_r_kl_hi": _finite_float_or_str(float(np.mean(r_kl_vals))),
            "cost_gof_passed_seeds": int(sum(1 for rs in r_seeds if rs["cost_gof_passed"])),
            "cost_gof_fallback_seeds": int(sum(1 for rs in r_seeds if rs["cost_gof_fallback"])),
            "cost_gof_reasons": [rs["cost_gof_reason"] for rs in r_seeds],
            "trans_gof_passed_seeds": int(sum(1 for rs in r_seeds if rs["trans_gof_passed"])),
            "trans_gof_fallback_seeds": int(sum(1 for rs in r_seeds if rs["trans_gof_fallback"])),
            "trans_gof_reasons": [rs["trans_gof_reason"] for rs in r_seeds],
            "full_resolution": _aggregate_mode_records(full_all),
            "coarse_spql": _aggregate_mode_records(coarse_all),
            "per_seed_tasks": {
                str(rs["seed"]): {
                    **{field: rs[field] for field in (*SPLIT_FIELDS, "offline_init_ms", "effective_config",
                       "config_sha256", "dataset_sha256", "post_seal_finite_feature_cost_contract",
                       "post_seal_finite_feature_transition_contract",
                       "median_prefix_visits", "effective_conditional_hits", "suffix_escape_rate",
                       "cost_gof_fallback", "trans_gof_fallback")},
                    "full_resolution_summary": _aggregate_mode_records(rs["full_res_tasks"]),
                    "coarse_spql_summary": _aggregate_mode_records(rs["coarse_spql_tasks"]),
                    "full_resolution": rs["full_res_tasks"],
                    "coarse_spql": rs["coarse_spql_tasks"],
                }
                for rs in r_seeds
            },
        }

    return {
        "panel": panel_name,
        "seeds": seeds,
        "n_tasks_total": len(all_vs),
        "mean_V_star": _finite_float_or_str(float(np.mean(all_vs))),
        "reference_plugin_ce_mean_J": _finite_float_or_str(float(np.mean(all_ce))),
        "reference_plugin_ce_mean_regret": _finite_float_or_str(float(np.mean(np.array(all_ce) - np.array(all_vs, dtype=float)))),
        "reference_frozen_spql_mean_J": _finite_float_or_str(float(np.mean(all_sp_froz))),
        "reference_frozen_spql_mean_regret": _finite_float_or_str(float(np.mean(np.array(all_sp_froz) - np.array(all_vs, dtype=float)))),
        "regimes": regimes_summary,
        "task_specs_by_seed": {str(r["seed"]): r["task_specs"] for r in seed_results},
        "full_log_sha256_by_seed": {str(r["seed"]): r["full_log_sha256"] for r in seed_results},
    }


def _compute_option_b_source_manifest() -> Dict[str, str]:
    pkg_dir = ROOT / "learned_portal_phase3" / "kriging_green_certificates"
    files = _source_paths() + [pkg_dir / "README.md", ROOT / "tests" / "test_kriging_green_certificates.py"]
    out = {}
    for fp in files:
        if fp.is_file():
            out[str(fp.relative_to(ROOT)).replace("\\", "/")] = hashlib.sha256(fp.read_bytes()).hexdigest()
    return out


def _fmt(v) -> str:
    if v is None:
        return "—"
    if isinstance(v, str):
        return v
    return f"{float(v):.3f}"


def _fmt4(v) -> str:
    if v is None:
        return "—"
    if isinstance(v, str):
        return v
    return f"{float(v):.4f}"


def _write_markdown_report(summary: dict, out_path: Path) -> None:
    panels = summary["panels"]
    ablation = summary["track2b_radius_1p50_ablation"]

    lines = [
        "# Option B Dev Benchmark Report — Kriging–Green Cross-State Structural Certificates",
        "",
        f"- **Generated Package**: `learned_portal_phase3/kriging_green_certificates/`",
        f"- **Failure Budget**: $\\delta_{{\\mathrm{{total}}}} = 0.05$ (`0` Laplace approximations; exact outward IEEE-754 Higham/Ville/Abbasi-Yadkori bounds; chronological `{int(round(100 * summary['warmup_prefix_frac']))}%` warmup / `{int(round(100 * (1.0 - summary['warmup_prefix_frac'])))}%` inference split for B1 & Track 2B)",
        f"- **Total Zero-Slack Certificate Violations (`L <= V* <= J <= U`)**: **`{summary['total_zero_slack_violations']}`** across **`{summary['total_policy_evaluations']}`** certified policy evaluations",
        f"- **Frozen Baselines Untouched**: `phase3_package_py_sha256 = {summary['frozen_manifest']['phase3_package_py_sha256']}` (verified pre- & post-run; **0** E2 holdout seeds touched)",
        "",
        "---",
        "",
        "## 1. Side-by-Side Comparison Across All 6 Regimes (`1`-Step & Matched Multi-Step Tabular vs B1, Track 2A, Track 2B)",
        "",
    ]

    panel_titles = {
        "e1_2d_passive": "Panel A — E1 2D Rotated Multiroom (`seeds 2000..2003`, `240k` Public-Entry Passive, `64` Tasks)",
        "e1_2d_active": "Panel B — E1 2D Rotated Multiroom (`seeds 2000..2003`, `240k` Public-Entry Portal-Directed Active, `64` Tasks)",
        "e2_3d_passive": "Panel C — E2 3D Curved Cave (`seeds 5000..5003`, `460k` Passive, `96` Tasks)",
        "adversarial_cliff_2d": "Panel D — Adversarial Discontinuous Cost & Shear-Vortex Cliff (`seed 9100`, `60k`, `16` Tasks)",
    }

    for pk in ("e1_2d_passive", "e1_2d_active", "e2_3d_passive", "adversarial_cliff_2d"):
        p = panels[pk]
        lines.extend([
            f"### {panel_titles[pk]}",
            "",
            f"- Ground-truth optimal mean $V^* = \\mathbf{{{_fmt(p['mean_V_star'])}}}$ | Reference uncertified `PlugIn_CE` $J = {_fmt(p['reference_plugin_ce_mean_J'])}$ (regret `{_fmt(p['reference_plugin_ce_mean_regret'])}`) | Frozen tabular `SPQL` $J = {_fmt(p['reference_frozen_spql_mean_J'])}$ (regret `{_fmt(p['reference_frozen_spql_mean_regret'])}`)",
            "",
            "| Regime | Mode | GoF (`q`/`P`) | Med `q_w` / `r_kl` | Row $L_{\\mathrm{row}}$ | Row $U_{\\mathrm{row}}$ | **Best $L$** *(Direct)* | **Deployed $J$** *(Regret)* | **Mean $U_{\\mathrm{glob}}$** | **Best $U$** | **Best Width $U - L$** *(Med)* | `<=10` / `<=15` / `<=20` | Single query ms |",
            "| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |",
        ])
        for rk in REGIMES:
            rs = p["regimes"][rk]
            gof_str = f"`{rs['cost_gof_passed_seeds']}/{rs['n_seeds']}` / `{rs['trans_gof_passed_seeds']}/{rs['n_seeds']}`"
            qr_str = f"`{rs['median_q_width']:.3f}` / `{_fmt4(rs['median_r_kl_hi'])}`"
            for mode_label, mk in (("Full-Res", "full_resolution"), ("Coarse-SPQL", "coarse_spql")):
                m = rs[mk]
                nt = m["n_tasks"]
                p10 = m["pass_rates"]["le_10p0"]["count"]
                p15 = m["pass_rates"]["le_15p0"]["count"]
                p20 = m["pass_rates"]["le_20p0"]["count"]
                lines.append(
                    f"| `{rk}` | {mode_label} | {gof_str} | {qr_str} | "
                    f"{_fmt(m['mean_L_row'])} | {_fmt(m['mean_U_row'])} | "
                    f"**{_fmt(m['mean_L'])}** (`{_fmt(m['mean_L_direct'])}`) | **{_fmt(m['mean_J'])}** (`{_fmt(m['mean_regret'])}`) | "
                    f"`{_fmt(m['mean_U_global'])}` | **{_fmt(m['mean_U'])}** | **{_fmt(m['mean_width'])}** (`{_fmt(m['median_width'])}`) | "
                    f"`{p10}/{nt}` / `{p15}/{nt}` / `{p20}/{nt}` | `{m['mean_single_query_ms']:.1f}` |"
                )
        lines.append("")

    lines.extend([
        "---",
        "",
        "## 2. Track 2B Conservative Step-Radius Sensitivity (`r_max = 1.50 * h_grid` Diagonal-Inclusive Ball with Wall-Blocked Candidates)",
        "",
        "| Benchmark Slice | Regime | Mode | GoF (`q`/`P`) | Med `r_kl_hi` | Row $L_{\\mathrm{row}}$ | Row $U_{\\mathrm{row}}$ | **Best $L$** *(Direct)* | **Deployed $J$** *(Regret)* | **Mean $U_{\\mathrm{glob}}$** | **Best $U$** | **Best Width $U - L$** | 0-Slack Viols |",
        "| :--- | :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |",
    ])
    for ab_key, ab_val in ablation.items():
        for rk in ab_val["regimes"]:
            rs = ab_val["regimes"][rk]
            gof_str = f"`{rs['cost_gof_passed_seeds']}/{rs['n_seeds']}` / `{rs['trans_gof_passed_seeds']}/{rs['n_seeds']}`"
            for mode_label, mk in (("Full-Res", "full_resolution"), ("Coarse-SPQL", "coarse_spql")):
                m = rs[mk]
                lines.append(
                    f"| `{ab_key}` (`1.50 h_grid`) | `{rk}` | {mode_label} | {gof_str} | `{_fmt4(rs['median_r_kl_hi'])}` | "
                    f"{_fmt(m['mean_L_row'])} | {_fmt(m['mean_U_row'])} | **{_fmt(m['mean_L'])}** (`{_fmt(m['mean_L_direct'])}`) | "
                    f"**{_fmt(m['mean_J'])}** (`{_fmt(m['mean_regret'])}`) | `{_fmt(m['mean_U_global'])}` | **{_fmt(m['mean_U'])}** | "
                    f"**{_fmt(m['mean_width'])}** | `{m['zero_slack_violations']}` |"
                )

    lines.extend([
        "",
        "## 3. Interaction and Fit Accounting",
        "",
        "Values are per-seed means. The disjoint prefix and suffix sum to the logged visits. "
        "Fit visits count the main dataset passed to each regime. B1 structural cost and Track 2B "
        "conditional transitions fit on the suffix. The B2 spatial cost and tabular certificates use the full log.",
        "",
        "| Benchmark slice | Regime | Interaction budget steps | Disjoint prefix visits | Disjoint suffix visits | Regime fit visits |",
        "| :--- | :--- | ---: | ---: | ---: | ---: |",
    ])
    for panel_key, panel in (*panels.items(), *ablation.items()):
        for regime, record in panel["regimes"].items():
            counts = " | ".join(f"{record[f'mean_{field}']:,.2f}" for field in SPLIT_FIELDS)
            lines.append(f"| `{panel_key}` | `{regime}` | {counts} |")

    paired = summary.get("e2_prefix_split_ablation_50_50")
    if paired is not None:
        lines.extend([
            "",
            "## 4. E2 Paired 20/80 and 50/50 Prefix Splits",
            "",
            "The four E2 maps use the same 460,000-interaction passive log and 24 queries per map in both splits. "
            "Occupancy penalties are reported over policies with a coupled bound. Fallbacks count cost and transition "
            "GoF, one-step lower bounds, and unavailable global upper bounds in that order.",
            "",
            "| Map | Regime | Mode | Median prefix visits | Conditional hits | Suffix escape rate | Mean occupancy escape KL | Mean L | Mean J | Mean U | Mean W | Fallbacks | 0-slack violations |",
            "| --- | --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |",
        ])
        for regime, aggregate in paired["regimes"].items():
            for seed, map_info in aggregate["per_seed_tasks"].items():
                for mode in ("coarse_spql", "full_resolution"):
                    m = map_info[f"{mode}_summary"]
                    fallbacks = "/".join(map(str, (int(map_info["cost_gof_fallback"]), int(map_info["trans_gof_fallback"]),
                                                   m["one_step_lower_fallback_tasks"], m["global_upper_fallback_tasks"])))
                    lines.append(
                        f"| {seed} | `{regime}` | {mode} | {map_info['median_prefix_visits']:.1f} | "
                        f"{map_info['effective_conditional_hits']:,} | {map_info['suffix_escape_rate']:.2%} | "
                        f"{_fmt4(m['mean_occupancy_unobs_kl_hi'])} | {_fmt(m['mean_L'])} | {_fmt(m['mean_J'])} | "
                        f"{_fmt(m['mean_U'])} | {_fmt(m['mean_width'])} | {fallbacks} | {m['zero_slack_violations']} |"
                    )

    lines.extend([
        "",
        "## 5. Attribution and Timing",
        "",
        "The known-support comparator matches B1 and Track 2A. The radius-only comparator matches Track 2B. "
        "Each matched comparator receives the full `delta=0.05` tabular budget. B2 allocates the same total "
        "budget across structural and tabular certificates, in favor of the tabular baseline.",
        "",
        "The JSON records tabular Row-KL plus CP with KT costs, structural row, and occupancy-coupled bounds "
        "on each deployed policy. Candidate breakdowns and sealed CSR digests identify the source of MAP and row flips. "
        "The report uses true-value intervals to check the certificates at zero slack. GoF can reveal "
        "misspecification supported by the logged observations. The finite-feature witness is checked after sealing.",
        "",
        "`offline_init_ms` measures planner initialization. `lower_bound_ms` measures the shared lower bound. "
        "`policy_solve_ms` covers synthesis and upper certification. `single_query_ms` adds the entire lower-bound time. "
        "`amortized_query_ms` adds half of it when Full and Coarse share the lower bound. "
        "The benchmark's legacy `query_ms` aliases `amortized_query_ms`. "
        "The planner API's `query_ms` measures work performed by the call.",
        "",
    ])

    out_path.write_text("\n".join(lines), encoding="utf-8")


def run_benchmark(max_workers: int = 0) -> dict:
    if max_workers <= 0:
        max_workers = max(2, min(8, (os.cpu_count() or 4)))
    t0 = time.perf_counter()
    # Pre-run immutability verification
    pre_manifest = compute_phase3_manifest()
    assert pre_manifest["phase3_package_py_sha256"] == EXPECTED_P3_TOPLEVEL_SHA256
    verify_all_baselines_untouched()

    jobs = []
    for sd in (2000, 2001, 2002, 2003):
        jobs.append({"panel": "e1_2d_passive", "seed": sd})
        jobs.append({"panel": "e1_2d_active", "seed": sd})
    for sd in (5000, 5001, 5002, 5003):
        jobs.append({"panel": "e2_3d_passive", "seed": sd, "paired_prefix_ablation": True})
    jobs.append({"panel": "adversarial_cliff_2d", "seed": 9100})
    jobs.append({"panel": "e1_2d_active", "seed": 2000, "r_max_mult": 1.50})
    jobs.append({"panel": "e2_3d_passive", "seed": 5000, "r_max_mult": 1.50})

    print(f"[OptionB-Dev] Launching {len(jobs)} benchmark jobs across {max_workers} workers...", flush=True)
    results = []
    with ProcessPoolExecutor(max_workers=max_workers) as pool:
        fut_map = {pool.submit(_evaluate_single_seed_job, j): j for j in jobs}
        done_cnt = 0
        for fut in as_completed(fut_map):
            res = fut.result()
            done_cnt += 1
            tag = f" (r={res['r_max_mult']}h_grid)" if res["r_max_mult"] is not None else ""
            print(f"[OptionB-Dev] [{done_cnt}/{len(jobs)}] Completed {res['panel']} seed={res['seed']}{tag}", flush=True)
            results.append(res)

    main_res = [r for r in results if r["r_max_mult"] is None]
    abl_res = [r for r in results if r["r_max_mult"] is not None]

    panels_out = {}
    for pk in ("e1_2d_passive", "e1_2d_active", "e2_3d_passive", "adversarial_cliff_2d"):
        panels_out[pk] = _aggregate_panel(pk, [r for r in main_res if r["panel"] == pk], REGIMES)

    ablation_out = {}
    for r in abl_res:
        ab_k = f"{r['panel']}_seed{r['seed']}"
        ablation_out[ab_k] = _aggregate_panel(ab_k, [r])

    prefix_ablation = _aggregate_panel(
        "e2_prefix_split_ablation_50_50", [r for r in main_res if r["panel"] == "e2_3d_passive"],
        (KNOWN_TABULAR, RADIUS_TABULAR, "regime_b2_track2b", PREFIX_50_KEY),
    )
    prefix_ablation["prefix_fracs"] = {"regime_b2_track2b": 0.20, PREFIX_50_KEY: 0.50}
    tot_evals = 0
    tot_viols = 0
    for pk_d in list(panels_out.values()) + list(ablation_out.values()):
        for rk_d in pk_d["regimes"].values():
            for mk in ("full_resolution", "coarse_spql"):
                tot_evals += rk_d[mk]["n_tasks"]
                tot_viols += rk_d[mk]["zero_slack_violations"]

    paired_50 = prefix_ablation["regimes"][PREFIX_50_KEY]
    for mode in ("full_resolution", "coarse_spql"):
        tot_evals += paired_50[mode]["n_tasks"]
        tot_viols += paired_50[mode]["zero_slack_violations"]

    # Post-run immutability verification
    post_manifest = verify_all_baselines_untouched()
    assert post_manifest["phase3_package_py_sha256"] == EXPECTED_P3_TOPLEVEL_SHA256

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    sealed_policies = {
        digest: sealed for result in results for digest, sealed in result["sealed_policy_csr_by_sha256"].items()
    }
    sealed_path = OUT_DIR / "sealed_policies.json.gz"
    with gzip.open(sealed_path, "wt", encoding="utf-8", compresslevel=6) as gz_stream:
        json.dump(sealed_policies, gz_stream, allow_nan=False)
    sealed_archive_sha256 = hashlib.sha256(sealed_path.read_bytes()).hexdigest()

    summary = {
        "benchmark_id": DEV_ROUND_ID,
        "delta_total": 0.05,
        "warmup_prefix_frac": WARMUP_PREFIX_FRAC,
        "eps_tol_reference": 0.15,
        "wall_clock_sec": float(time.perf_counter() - t0),
        "total_policy_evaluations": tot_evals,
        "total_zero_slack_violations": tot_viols,
        "e2_holdout_seeds_touched": 0,
        "frozen_manifest": post_manifest,
        "option_b_source_sha256": _compute_option_b_source_manifest(),
        "panels": panels_out,
        "track2b_radius_1p50_ablation": ablation_out,
        "e2_prefix_split_ablation_50_50": prefix_ablation,
        "sealed_policies_archive": sealed_path.name,
        "sealed_policies_archive_sha256": sealed_archive_sha256,
        "sealed_policy_count": len(sealed_policies),
        "sealed_policy_seal_sha256_by_policy_sha256": {
            digest: sealed["seal_sha256"] for digest, sealed in sealed_policies.items()
        },
    }

    json_path = OUT_DIR / "summary.json"
    md_path = OUT_DIR / "REPORT_OPTION_B_DEV.md"
    with json_path.open("w", encoding="utf-8") as stream:
        json.dump(summary, stream, indent=2, allow_nan=False)
    _write_markdown_report(summary, md_path)
    print(
        f"[OptionB-Dev] DONE in {summary['wall_clock_sec']:.1f}s | evals={tot_evals} | "
        f"0-slack violations={tot_viols} | saved {json_path}",
        flush=True,
    )
    if tot_viols:
        raise AssertionError(f"{tot_viols} zero-slack verification failures recorded in {json_path}")
    return summary


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Run the Option B development benchmark on its fixed dev roster.")
    parser.add_argument("--max-workers", type=int, default=0, help="number of per-map workers (default is up to eight)")
    args = parser.parse_args()
    run_benchmark(max_workers=args.max_workers)
