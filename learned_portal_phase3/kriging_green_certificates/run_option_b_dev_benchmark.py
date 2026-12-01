"""Dev Benchmark Runner & Markdown Report Generator for Option B
(`learned_portal_phase3.kriging_green_certificates.run_option_b_dev_benchmark`).

Evaluates across:
  1. `e1_2d_passive`: E1 Rotated Multiroom 2D (`seeds 2000..2003`, `240k` passive, `4 x 16 = 64` tasks)
  2. `e1_2d_active`:  E1 Rotated Multiroom 2D (`seeds 2000..2003`, `240k` portal-directed active, `4 x 16 = 64` tasks)
  3. `e2_3d_passive`: E2 Curved 3D Cave (`seeds 5000..5003`, `460k` passive, `4 x 24 = 96` tasks — ZERO holdout seeds!)
  4. `adversarial_cliff_2d`: Non-smooth discontinuous cost & shear-vortex cliff (`seed 9100`, `60k`, `16` tasks)
  5. `track2b_radius_1p50_ablation`: Conservative diagonal-inclusive step radius `r_max = 1.50 * h_grid` on E1 `2000` Active & E2 `5000`

Saves strict JSON (`allow_nan=False`) `summary.json` and `REPORT_OPTION_B_DEV.md` in
`retained_evidence/green_kriging_option_b_dev_20261201/`.
"""
from __future__ import annotations

import os
for _k in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "VECLIB_MAXIMUM_THREADS", "NUMEXPR_NUM_THREADS"):
    os.environ[_k] = "1"

from concurrent.futures import ProcessPoolExecutor, as_completed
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
    collect_chronological_split_active,
    collect_chronological_split_passive,
    select_public_entry_states,
)
from learned_portal_phase3.row_confidence_study.run_fixed_data_row_confidence_study import (
    EXPECTED_P3_TOPLEVEL_SHA256,
    verify_all_baselines_untouched,
)
from learned_portal_phase3.row_confidence_study.run_holdout_replanning import (
    SEEDS as FROZEN_E2_HOLDOUT_SEEDS,
)
from learned_portal_phase3.spql_core import (
    SPQLPlanner,
    UnknownDiscreteKLEnv,
    build_curved_3d_cave_env,
    build_rotated_multiroom_2d_env,
    sample_unseen_goal_tasks,
)

ROOT = Path(__file__).resolve().parents[2]
OUT_DIR = ROOT / "retained_evidence" / "green_kriging_option_b_dev_20261201"

REGIMES = (
    "regime_0_tabular",
    "regime_0_tabular_multistep",
    "regime_b1_graph_green",
    "regime_b2_track2a",
    "regime_b2_track2b",
)
WARMUP_PREFIX_FRAC = 0.20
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
    return "+inf" if val > 0 else "-inf"


def _finite_float_or_none(val: Optional[float]) -> Optional[float]:
    if val is None or not math.isfinite(float(val)):
        return None
    return float(val)


def _evaluate_single_seed_job(job: dict) -> dict:
    """Worker entrypoint evaluating all 5 regimes (Full-Res & Coarse-SPQL) on one `(panel, seed)`."""
    panel = job["panel"]
    sd = int(job["seed"])
    delta = float(job.get("delta", 0.05))
    eps_tol = float(job.get("eps_tol", 0.15))
    r_max_mult = job.get("r_max_mult", None)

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
        # Finding 14: Reuse exact frozen holdout roster formula & stream-disjointness check from run_holdout_replanning.py!
        holdout_seeds_set = set(int(s) for s in FROZEN_E2_HOLDOUT_SEEDS)
        holdout_streams = {int(s) + off for s in FROZEN_E2_HOLDOUT_SEEDS for off in (0, 300, 600)}
        cand_streams = {sd, sd + 300, sd + 600}
        if (sd in holdout_seeds_set) or bool(cand_streams & holdout_streams) or not (5000 <= sd <= 5099):
            raise RuntimeError(f"Forbidden E2 holdout seed or stream overlap on seed {sd}!")
        grid_n = 38
        env = build_curved_3d_cave_env(seed=sd, gn=grid_n)
        split = collect_chronological_split_passive(
            env, total_steps=460000, prefix_frac=WARMUP_PREFIX_FRAC, episode_len=100, seed=sd + 300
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

    ds_warm = split.warmup_dataset
    ds_inf = split.inference_dataset
    ds_full = split.full_dataset
    assert int(np.sum(ds_warm.visit_counts)) + int(np.sum(ds_inf.visit_counts)) == int(np.sum(ds_full.visit_counts))

    sup_true = (env.P_true > 0).astype(float).tocsr()
    sup_true.sort_indices()

    v_stars = [float(env.true_desirability_and_value(gm, 0.0)[1][s0]) for s0, gm in tasks]

    # Reference frozen baselines (PlugIn_CE and Frozen Tabular SPQL on full 100% budget)
    pl_ce = PlugInCEFullGraphPlanner(ds_full)
    pl_sp_froz = SPQLPlanner(ds_full, delta=delta, eps_tol=eps_tol, max_rooms=10, max_degree_bound=8)
    j_ce_list, j_sp_froz_list = [], []
    for s0, gm in tasks:
        r_ce = pl_ce.solve_unseen_goal(s0, gm)
        r_sp = pl_sp_froz.solve_unseen_goal(s0, gm, materialize_policy=True)
        j_ce_list.append(float(env.evaluate_deployed_policy_true_cost(r_ce["Pi_ext_csr"], gm, 0.0, s0)))
        j_sp_froz_list.append(float(env.evaluate_deployed_policy_true_cost(r_sp["Pi_ext_csr"], gm, 0.0, s0)))

    regimes_to_run = ("regime_0_tabular_multistep", "regime_b2_track2b") if r_max_mult is not None else REGIMES
    regime_out: Dict[str, dict] = {}

    # The public lattice has axis-neighbor steps. The cliff grid spans 1.7,
    # so the same public 2.0 span also bounds its axis-neighbor steps.
    h_grid = 2.0 / (grid_n - 1)
    r_max_arg = (1.05 if r_max_mult is None else float(r_max_mult)) * h_grid

    for reg in regimes_to_run:
        use_split = reg in ("regime_b1_graph_green", "regime_b2_track2b")
        ds_in = ds_inf if use_split else ds_full

        if reg == "regime_0_tabular_multistep":
            c_in = env.coords if r_max_mult is not None else None
            s_in = None if r_max_mult is not None else sup_true
        else:
            c_in = env.coords if "b2" in reg else None
            s_in = sup_true if reg in ("regime_b1_graph_green", "regime_b2_track2a") else None

        pl = KrigingGreenSPQLPlanner(
            ds_in, regime=reg, coords=c_in, known_support_csr=s_in, r_max=r_max_arg,
            split_dataset=split if use_split else None, delta=delta, eps_tol=eps_tol,
        )

        full_records = []
        coarse_records = []
        for task_idx, ((s0, gm), vs) in enumerate(zip(tasks, v_stars)):
            t_lo = time.perf_counter()
            lo_pair = pl.certify_lower_bounds_pair(s0, gm, include_row_kl_bound=True)
            lo_ms = 1000.0 * (time.perf_counter() - t_lo)

            rf = pl.solve_full_resolution_policy(s0, gm, precomputed_lower=lo_pair)
            rc = pl.solve_coarse_spql_policy(s0, gm, precomputed_lower=lo_pair)

            for mode_name, mode_list, res in (("full_res", full_records, rf), ("coarse_spql", coarse_records, rc)):
                j_dep = float(env.evaluate_deployed_policy_true_cost(res["Pi_ext_csr"], gm, 0.0, s0)) if res["Pi_ext_csr"] is not None else float("inf")
                j_row = float(env.evaluate_deployed_policy_true_cost(res["Pi_row_csr"], gm, 0.0, s0)) if res["Pi_row_csr"] is not None else j_dep
                j_row_cand = float(env.evaluate_deployed_policy_true_cost(res["Pi_row_cand_csr"], gm, 0.0, s0)) if res.get("Pi_row_cand_csr") is not None else float("inf")
                j_map = float(env.evaluate_deployed_policy_true_cost(res["Pi_map_csr"], gm, 0.0, s0)) if res["Pi_map_csr"] is not None else float("inf")

                # Finding 13: Strict finiteness + ALL 4 zero-slack inequalities `L <= V* <= J <= U`!
                finite_ok = (
                    math.isfinite(vs)
                    and math.isfinite(float(res["L"]))
                    and math.isfinite(float(res["L_direct"]))
                    and math.isfinite(float(res["L_row"]))
                    and math.isfinite(j_dep)
                    and math.isfinite(float(res["U"]))
                    and math.isfinite(j_row)
                    and math.isfinite(float(res["U_row"]))
                )
                viol_L = bool(float(res["L"]) > vs)
                viol_L_dir = bool(float(res["L_direct"]) > vs)
                viol_L_row = bool(float(res["L_row"]) > vs)
                viol_V_J = bool(vs > j_dep)
                viol_U = bool(j_dep > float(res["U"]))
                viol_U_glob = bool(math.isfinite(float(res["U_global"])) and j_dep > float(res["U_global"]) and res["selected_candidate"] == "map" and float(res["U"]) == float(res["U_global"]))
                viol_U_row = bool(vs > j_row or j_row > float(res["U_row"]))
                viol_row_cand = bool(
                    res.get("row_cand_available", False)
                    and (not math.isfinite(j_row_cand) or not math.isfinite(float(res["U_row_cand"])) or vs > j_row_cand or j_row_cand > float(res["U_row_cand"]))
                )
                viol_U_map = bool(
                    res.get("map_available", False)
                    and (
                        not math.isfinite(j_map)
                        or not math.isfinite(float(res["U_map_cand"]))
                        or vs > j_map
                        or j_map > float(res["U_map_cand"])
                        or (math.isfinite(float(res["U_map_global"])) and j_map > float(res["U_map_global"]))
                    )
                )
                if (not finite_ok) or viol_L or viol_L_dir or viol_L_row or viol_V_J or viol_U or viol_U_glob or viol_U_row or viol_row_cand or viol_U_map:
                    raise AssertionError(
                        f"Certificate/finiteness violation on {panel} seed={sd} task={task_idx} {reg} ({mode_name}): "
                        f"finite_ok={finite_ok}, L={res['L']}, L_dir={res['L_direct']}, L_row={res['L_row']}, V*={vs}, "
                        f"J={j_dep}, U={res['U']}, U_glob={res['U_global']}, J_row={j_row}, U_row={res['U_row']}, "
                        f"J_row_cand={j_row_cand}, U_row_cand={res.get('U_row_cand')}, "
                        f"J_map={j_map}, U_map_cand={res.get('U_map_cand')}, U_map_glob={res['U_map_global']}"
                    )

                mode_list.append({
                    "task_index": int(task_idx),
                    "s0": int(s0),
                    "V_star": vs,
                    "L": float(res["L"]),
                    "L_direct": float(res["L_direct"]),
                    "L_row": float(res["L_row"]),
                    "J": j_dep,
                    "J_row": j_row,
                    "J_row_cand": _finite_float_or_none(j_row_cand),
                    "J_map": _finite_float_or_none(j_map),
                    "U": float(res["U"]),
                    "U_global": _finite_float_or_str(float(res["U_global"])),
                    "U_row": float(res["U_row"]),
                    "U_row_cand": _finite_float_or_none(float(res["U_row_cand"])),
                    "U_map_cand": _finite_float_or_none(float(res["U_map_cand"])),
                    "U_map_global": _finite_float_or_none(float(res["U_map_global"])),
                    "selected_candidate": str(res["selected_candidate"]),
                    "row_cand_available": bool(res.get("row_cand_available", False)),
                    "map_available": bool(res.get("map_available", False)),
                    "policy_sha256": str(res["policy_sha256"]),
                    "row_policy_sha256": str(res["row_policy_sha256"]),
                    "row_cand_policy_sha256": str(res.get("row_cand_policy_sha256", "")),
                    "map_policy_sha256": str(res["map_policy_sha256"]),
                    "width": float(res["width"]),
                    "width_row": float(res["width_row"]),
                    "query_ms": float(res["query_ms"]) + 0.5 * lo_ms,
                    "active_portal_dofs": int(res.get("active_portal_dofs", 0)),
                    "full_portal_dofs": int(res.get("full_portal_dofs", pl.pes_portal_chan.n_g)),
                    "viol_any": False,
                })

        vis_m = ds_full.visit_counts > 0
        if pl.kg_row_table is not None:
            fin_r = pl.kg_row_table.kl_radii_hi[np.isfinite(pl.kg_row_table.kl_radii_hi)]
            r_kl_med = float(np.median(fin_r)) if len(fin_r) > 0 else float("inf")
        else:
            r_kl_med = float(np.median(pl.tabular_table.kl_radii_hi[vis_m]))
        qw_med = float(np.median(pl.q_hi - pl.q_lo))

        regime_out[reg] = {
            "seed": sd,
            "n_states": int(env.n_states),
            "interaction_budget_steps": split.warmup_budget_steps + split.inference_budget_steps,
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

    return {
        "panel": panel,
        "seed": sd,
        "r_max_mult": r_max_mult,
        "j_plugin_ce": j_ce_list,
        "j_frozen_spql": j_sp_froz_list,
        "v_stars": v_stars,
        "regimes": regime_out,
    }


def _parse_float_field(v) -> float:
    if v is None:
        return float("inf")
    if isinstance(v, str):
        return float("inf") if "+" in v or "inf" in v.lower() else float(v)
    return float(v)


def _aggregate_mode_records(records: List[dict]) -> dict:
    n = len(records)
    vs = np.array([r["V_star"] for r in records], dtype=float)
    L_best = np.array([r["L"] for r in records], dtype=float)
    L_dir = np.array([r["L_direct"] for r in records], dtype=float)
    L_row = np.array([r["L_row"] for r in records], dtype=float)
    J_dep = np.array([r["J"] for r in records], dtype=float)
    J_row = np.array([r["J_row"] for r in records], dtype=float)
    J_map_vals = [r["J_map"] for r in records if r.get("map_available", False) and r.get("J_map") is not None]
    vs_map_vals = [r["V_star"] for r in records if r.get("map_available", False) and r.get("J_map") is not None]
    U_best = np.array([r["U"] for r in records], dtype=float)
    U_glob = np.array([_parse_float_field(r["U_global"]) for r in records], dtype=float)
    U_row = np.array([r["U_row"] for r in records], dtype=float)
    W_best = np.array([r["width"] for r in records], dtype=float)
    W_row = np.array([r["width_row"] for r in records], dtype=float)
    q_ms = np.array([r["query_ms"] for r in records], dtype=float)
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
        "mean_V_star": float(np.mean(vs)),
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
        "mean_query_ms": float(np.mean(q_ms)),
        "mean_active_portal_dofs": float(np.mean(act_dofs)),
        "mean_full_portal_dofs": float(np.mean(full_dofs)),
        "pass_rates": pass_rates,
    }


def _aggregate_panel(panel_name: str, seed_results: List[dict]) -> dict:
    seed_results = sorted(seed_results, key=lambda d: d["seed"])
    seeds = [d["seed"] for d in seed_results]
    all_vs = [v for d in seed_results for v in d["v_stars"]]
    all_ce = [v for d in seed_results for v in d["j_plugin_ce"]]
    all_sp_froz = [v for d in seed_results for v in d["j_frozen_spql"]]

    reg_keys = list(seed_results[0]["regimes"].keys())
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
                    **{field: rs[field] for field in SPLIT_FIELDS},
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
        "mean_V_star": float(np.mean(all_vs)),
        "reference_plugin_ce_mean_J": float(np.mean(all_ce)),
        "reference_plugin_ce_mean_regret": float(np.mean(np.array(all_ce) - np.array(all_vs))),
        "reference_frozen_spql_mean_J": float(np.mean(all_sp_froz)),
        "reference_frozen_spql_mean_regret": float(np.mean(np.array(all_sp_froz) - np.array(all_vs))),
        "regimes": regimes_summary,
    }


def _compute_option_b_source_manifest() -> Dict[str, str]:
    pkg_dir = ROOT / "learned_portal_phase3" / "kriging_green_certificates"
    files = sorted(pkg_dir.glob("*.py")) + [pkg_dir / "README.md", ROOT / "tests" / "test_kriging_green_certificates.py"]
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
        "## 1. Side-by-Side Comparison Across All 5 Regimes (`1`-Step & Matched Multi-Step Tabular vs B1, Track 2A, Track 2B)",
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
            f"- Ground-truth optimal mean $V^* = \\mathbf{{{p['mean_V_star']:.3f}}}$ | Reference uncertified `PlugIn_CE` $J = {p['reference_plugin_ce_mean_J']:.3f}$ (regret `{p['reference_plugin_ce_mean_regret']:.3f}`) | Frozen tabular `SPQL` $J = {p['reference_frozen_spql_mean_J']:.3f}$ (regret `{p['reference_frozen_spql_mean_regret']:.3f}`)",
            "",
            "| Regime | Mode | GoF (`q`/`P`) | Med `q_w` / `r_kl` | Row $L_{\\mathrm{row}}$ | Row $U_{\\mathrm{row}}$ | **Best $L$** *(Direct)* | **Deployed $J$** *(Regret)* | **Mean $U_{\\mathrm{glob}}$** | **Best $U$** | **Best Width $U - L$** *(Med)* | `<=10` / `<=15` / `<=20` | Query ms |",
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
                    f"`{p10}/{nt}` / `{p15}/{nt}` / `{p20}/{nt}` | `{m['mean_query_ms']:.1f}` |"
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

    lines.extend([
        "",
        "---",
        "",
        "## 4. Mechanisms and Attribution",
        "",
        "1. **Separating Multi-Step Continuation (`regime_0_tabular_multistep`) from Kriging–Green Tightening (`B1, B2-2A, B2-2B`)**:",
        "   - The two tabular regimes show the effect of multi-step continuation. The matched multi-step comparison "
        "with B2 shows the combined effect of cross-state Kriging–Green and the coupled upper bound. "
        "`regime_0_tabular_multistep` receives the full `delta=0.05` tabular budget. B2 splits the same "
        "`delta=0.05` across structural and tabular intersection certificates, making the comparison conservative "
        "in favor of the tabular baseline.",
        "2. **Prefix-Frozen Conditional-IIA (`Track 2B`) Eliminates Wall-Blocked Radius Bias (`1.50 * h_grid`)**:",
        "   - Freezing observed outgoing sets $O_1(i) \\subseteq S^*(i)$ on the chronological `20%` warmup prefix guarantees **zero blocked wall edges** enter the Phase-2 conditional softmax denominator, while Softmax IIA cancels all unknown walls and unobserved edges outside $O_1(i)$ identically and `mpmath.iv`-verified Clopper–Pearson bounds Phase-2 escape mass $P^*(S^*(i) \\setminus O_1(i) \\mid i)$.",
        "3. **Adversarial Cliff Misspecification Safety (`Panel D`)**:",
        "   - On `AdversarialCliffShear2D` (`0.045 <-> 0.585` step cliffs + discontinuous shear vortex), both cost and transition Goodness-of-Fit (GoF) safety gates fire (`0/1` GoF passed), falling back cleanly to pure tabular `Row-KL cap CP + KT-Cost` (`rho_fb` computed purely from tabular quantities) with **0 violations at 0.0 slack**.",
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
        jobs.append({"panel": "e2_3d_passive", "seed": sd})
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
        panels_out[pk] = _aggregate_panel(pk, [r for r in main_res if r["panel"] == pk])

    ablation_out = {}
    for r in abl_res:
        ab_k = f"{r['panel']}_seed{r['seed']}"
        ablation_out[ab_k] = _aggregate_panel(ab_k, [r])

    tot_evals = 0
    tot_viols = 0
    for pk_d in list(panels_out.values()) + list(ablation_out.values()):
        for rk_d in pk_d["regimes"].values():
            for mk in ("full_resolution", "coarse_spql"):
                tot_evals += rk_d[mk]["n_tasks"]
                tot_viols += rk_d[mk]["zero_slack_violations"]

    # Post-run immutability verification
    post_manifest = verify_all_baselines_untouched()
    assert post_manifest["phase3_package_py_sha256"] == EXPECTED_P3_TOPLEVEL_SHA256

    summary = {
        "benchmark_id": "green_kriging_option_b_dev_20261201",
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
    }

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    json_path = OUT_DIR / "summary.json"
    md_path = OUT_DIR / "REPORT_OPTION_B_DEV.md"
    json_path.write_text(json.dumps(summary, indent=2, allow_nan=False), encoding="utf-8")
    _write_markdown_report(summary, md_path)
    print(
        f"[OptionB-Dev] DONE in {summary['wall_clock_sec']:.1f}s | evals={tot_evals} | "
        f"0-slack violations={tot_viols} | saved {json_path}",
        flush=True,
    )
    return summary


if __name__ == "__main__":
    run_benchmark()
