"""Experiment 2 (`exp2_or_fulfillment_network`):
Non-Spatial Operations Research Domain — Multi-Hub Stochastic Fulfillment & Congestion Routing SSP.

Models a 6-Hub Regional E-Commerce / Freight Consolidation Network (`Z = 6` operational zones:
3 linehaul processing echelons x 2 yard-congestion wings) over discrete operational states
`s = (zone_id, congestion_level, processing_stage, service_tier)` with bounded 3D operational
feature coordinates `xi(s) = (corridor_axis, congestion_load, service_tier) in [0, 1]^3`,
sparse inter-hub consolidation dock portals, smooth holding/congestion cost `q*(s)`, and smooth
downstream processing + queue mean-reversion flow bias `b*(s)`.

Evaluates the complete ambiguity hierarchy on 4 independent networks (`7000, 7001, 7002, 7003`)
x 16 origin-destination fulfillment routing tasks = 64 tasks under a matched 240,000-transition
trajectory budget:
  - `PlugIn_CE` (uncertified certainty-equivalent)
  - `Tabular_Multistep_Known` (Coarse-SPQL & Full-Res)
  - `Tabular_Multistep_Radius` (Coarse-SPQL & Full-Res, matched radius reference for Track 2B)
  - `RowKL_OptionA` (exact s-rectangular Row-KL + CP + KT-cost baseline)
  - `Track2B_5050_Radius` (Coarse-SPQL & Full-Res, 50/50 split)
  - `Track2A_Known` (Coarse-SPQL & Full-Res)
"""
from __future__ import annotations

import os
for _k in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "VECLIB_MAXIMUM_THREADS", "NUMEXPR_NUM_THREADS"):
    os.environ[_k] = "1"

from concurrent.futures import ProcessPoolExecutor
from dataclasses import dataclass
import math
from pathlib import Path
import time
from typing import Any, Dict, List, Optional, Sequence, Tuple

import numpy as np
import scipy.sparse as sp
from scipy.sparse.csgraph import connected_components, shortest_path

from green_response.core import enforce_single_thread_env
from learned_portal_phase3.kriging_green_certificates import (
    KrigingGreenSPQLPlanner,
    build_local_radius_support_csr,
)
from learned_portal_phase3.kriging_green_certificates.basis_and_priors import (
    _collect_passive_splits,
)
from learned_portal_phase3.kriging_green_certificates.multistep_certificates_and_spql import (
    _dataset_sha256,
)
from learned_portal_phase3.spql_core import UnknownDiscreteKLEnv

from .oracle_and_utils import (
    UNAVAILABLE,
    _fmt,
    evaluate_option_a_row_kl_baseline,
    evaluate_plugin_ce_baseline,
    exact_width_ratio,
    finite_or_none,
    post_seal_structural_witnesses,
    sanitize_for_json,
    summarize_plugin_ce_records,
    summarize_verified_task_records,
    verify_frozen_packages_untouched,
    verify_planner_mode_result_zero_slack,
    write_strict_json,
    write_text_atomic,
)

DEFAULT_NETWORK_SEEDS: Tuple[int, ...] = (7000, 7001, 7002, 7003)

PLUGIN_CE = "PlugIn_CE"
TABULAR_KNOWN = "Tabular_Multistep_Known"
TABULAR_RADIUS = "Tabular_Multistep_Radius"
ROWKL_OPTION_A = "RowKL_OptionA"
TRACK2B_RADIUS = "Track2B_5050_Radius"
TRACK2A_KNOWN = "Track2A_Known"


@dataclass(frozen=True)
class FulfillmentNetworkSpec:
    """Metadata for a Multi-Hub Stochastic Fulfillment & Consolidation SSP instance."""
    env: UnknownDiscreteKLEnv
    zone_ids: np.ndarray            # (N,) int64 in 0..5
    congestion_levels: np.ndarray   # (N,) int64
    processing_stages: np.ndarray   # (N,) int64
    service_tiers: np.ndarray       # (N,) int64
    is_interhub_portal: np.ndarray  # (N,) bool mask of inter-hub dock states
    h_op: float                     # Isotropic operational feature step in [0, 1]^3
    closed_interface: str


def build_multi_hub_fulfillment_ssp(
    seed: int = 7000,
    *,
    small_smoke: bool = False,
) -> FulfillmentNetworkSpec:
    """Construct a Multi-Zone Stochastic Fulfillment & Inter-Hub Consolidation Network SSP.

    Operational state tuple: `(zone_id, congestion_level, processing_stage, service_tier)`
    Operational feature coordinates `xi(s) in [0, 1]^3`:
      - `xi_0`: `corridor_axis` (linehaul consolidation & sortation stage progression in [0, 1])
      - `xi_1`: `congestion_load` (normalized yard/queue utilization in [0.10, 0.90])
      - `xi_2`: `service_tier` (normalized SLA priority class in [0.20, 0.80])
    """
    rng = np.random.default_rng(seed)

    if small_smoke:
        # 13 stages x 11 congestion levels x 7 SLA tiers, uniform step h_op = 1/12
        n_stage, n_cong, n_tier = 13, 11, 7
        h_op = 1.0 / 12.0
        stage_gates = (4, 8)
        cong_gate = 5
        echelon_ranges = ((0, 3), (5, 7), (9, 12))
        wing_ranges = ((0, 4), (6, 10))
        dock_half_w = 1
        xi0_grid = np.arange(n_stage, dtype=float) * h_op
        xi1_grid = (1.0 + np.arange(n_cong, dtype=float)) * h_op
        xi2_grid = (3.0 + np.arange(n_tier, dtype=float)) * h_op
        env_rad = (1.18, 1.15, 1.15)
        ell_cutoff = 1.68
    else:
        # 21 stages x 17 congestion levels x 13 SLA tiers = 4,641 raw lattice points, uniform step h_op = 0.05
        # Admissible hub staffing envelopes + sparse inter-hub docks yield N ~ 2,650 - 2,950 states!
        n_stage, n_cong, n_tier = 21, 17, 13
        h_op = 0.05
        stage_gates = (6, 14)
        cong_gate = 8
        echelon_ranges = ((0, 5), (7, 13), (15, 20))
        wing_ranges = ((0, 7), (9, 16))
        dock_half_w = 1
        xi0_grid = np.arange(n_stage, dtype=float) * h_op          # [0.00, 1.00]
        xi1_grid = 0.10 + np.arange(n_cong, dtype=float) * h_op    # [0.10, 0.90]
        xi2_grid = 0.20 + np.arange(n_tier, dtype=float) * h_op    # [0.20, 0.80]
        env_rad = (0.98, 0.96, 0.94)
        ell_cutoff = 1.25

    gs, gc, gt = np.meshgrid(
        np.arange(n_stage, dtype=np.int64),
        np.arange(n_cong, dtype=np.int64),
        np.arange(n_tier, dtype=np.int64),
        indexing="ij",
    )
    st_all = gs.ravel()
    cg_all = gc.ravel()
    tr_all = gt.ravel()
    pts_all = np.column_stack([xi0_grid[st_all], xi1_grid[cg_all], xi2_grid[tr_all]])
    if np.any(pts_all < -1e-15) or np.any(pts_all > 1.0 + 1e-15):
        raise AssertionError("Operational feature coordinates must lie inside [0, 1]^3.")

    admissible = np.zeros(len(st_all), dtype=bool)
    zone_raw = np.full(len(st_all), -1, dtype=np.int64)
    is_dock_raw = np.zeros(len(st_all), dtype=bool)

    # 1. Six Regional Fulfillment Zones (3 corridor echelons x 2 yard congestion wings)
    for ech_id, (s_lo, s_hi) in enumerate(echelon_ranges):
        s_mid = 0.5 * (s_lo + s_hi)
        s_span = max(1.5, 0.5 * (s_hi - s_lo) + 0.5)
        for wing_id, (c_lo, c_hi) in enumerate(wing_ranges):
            z_id = 2 * ech_id + wing_id
            c_mid = 0.5 * (c_lo + c_hi) + float(rng.uniform(-0.35, 0.35))
            c_span = max(1.5, 0.5 * (c_hi - c_lo) + 0.5)
            t_mid = 0.5 * (n_tier - 1) + float(rng.uniform(-0.45, 0.45))
            t_span = max(1.5, 0.5 * (n_tier - 1) + 0.5)

            in_box = (
                (st_all >= s_lo) & (st_all <= s_hi)
                & (cg_all >= c_lo) & (cg_all <= c_hi)
            )
            # Smooth staffing/capacity envelope trimming extreme simultaneous congestion + tier corners
            ell_val = (
                ((st_all - s_mid) / (env_rad[0] * s_span)) ** 2
                + ((cg_all - c_mid) / (env_rad[1] * c_span)) ** 2
                + ((tr_all - t_mid) / (env_rad[2] * t_span)) ** 2
            )
            # Seed-specific interior scheduled buffer lockout pocket inside even-indexed zones
            if (not small_smoke) and (z_id % 2 == 0):
                lock_s = int(round(s_mid))
                lock_c = int(round(0.5 * (c_lo + c_hi)))
                lock_t = int(round(0.5 * (n_tier - 1)))
                lockout = (
                    (np.abs(st_all - lock_s) <= 0)
                    & (np.abs(cg_all - lock_c) <= 1)
                    & (np.abs(tr_all - lock_t) <= 1)
                )
            else:
                lockout = np.zeros(len(st_all), dtype=bool)

            z_mask = in_box & (ell_val <= ell_cutoff) & (~lockout)
            admissible |= z_mask
            zone_raw[z_mask] = z_id

    # 2. Seven Inter-Hub Consolidation Transfer Interfaces (close 1 interface per seed for detours!)
    # Interfaces: 4 inter-echelon linehaul docks (2 gates x 2 wings) + 3 cross-wing overflow docks
    interfaces = [
        ("linehaul_g0_w0", "stage", stage_gates[0], wing_ranges[0]),
        ("linehaul_g0_w1", "stage", stage_gates[0], wing_ranges[1]),
        ("linehaul_g1_w0", "stage", stage_gates[1], wing_ranges[0]),
        ("linehaul_g1_w1", "stage", stage_gates[1], wing_ranges[1]),
        ("overflow_e0", "cong", cong_gate, echelon_ranges[0]),
        ("overflow_e1", "cong", cong_gate, echelon_ranges[1]),
        ("overflow_e2", "cong", cong_gate, echelon_ranges[2]),
    ]
    closed_idx = int(rng.integers(0, len(interfaces)))
    closed_name = interfaces[closed_idx][0]
    t_center_base = n_tier // 2

    for idx, (if_name, kind, gate_pos, orth_range) in enumerate(interfaces):
        if idx == closed_idx:
            continue
        orth_mid = int(round(0.5 * (orth_range[0] + orth_range[1]) + float(rng.uniform(-0.8, 0.8))))
        orth_mid = max(orth_range[0] + dock_half_w, min(orth_range[1] - dock_half_w, orth_mid))
        t_mid = int(round(t_center_base + float(rng.uniform(-1.0, 1.0))))
        t_mid = max(dock_half_w, min(n_tier - 1 - dock_half_w, t_mid))

        if kind == "stage":
            # Open narrow dock through stage_gate AND ensure immediate +/-1 stage entry/exit cells are open
            dock_window = (
                (np.abs(st_all - gate_pos) <= 1)
                & (np.abs(cg_all - orth_mid) <= dock_half_w)
                & (np.abs(tr_all - t_mid) <= dock_half_w)
            )
            gate_slice = dock_window & (st_all == gate_pos)
            ech_near = 0 if gate_pos == stage_gates[0] else 1
            wing_near = 0 if orth_range == wing_ranges[0] else 1
            admissible |= dock_window
            is_dock_raw |= gate_slice
            zone_raw[gate_slice] = 2 * ech_near + wing_near
            for s_adj, e_adj in ((gate_pos - 1, ech_near), (gate_pos + 1, ech_near + 1)):
                adj_m = dock_window & (st_all == s_adj) & (zone_raw < 0)
                zone_raw[adj_m] = 2 * e_adj + wing_near
        else:
            # Open narrow overflow dock through cong_gate AND immediate +/-1 congestion entry/exit cells
            dock_window = (
                (np.abs(cg_all - gate_pos) <= 1)
                & (np.abs(st_all - orth_mid) <= dock_half_w)
                & (np.abs(tr_all - t_mid) <= dock_half_w)
            )
            gate_slice = dock_window & (cg_all == gate_pos)
            ech_near = 0 if orth_range == echelon_ranges[0] else (1 if orth_range == echelon_ranges[1] else 2)
            admissible |= dock_window
            is_dock_raw |= gate_slice
            zone_raw[gate_slice] = 2 * ech_near
            for c_adj, w_adj in ((gate_pos - 1, 0), (gate_pos + 1, 1)):
                adj_m = dock_window & (cg_all == c_adj) & (zone_raw < 0)
                zone_raw[adj_m] = 2 * ech_near + w_adj
        _ = if_name

    keep_idx = np.flatnonzero(admissible)
    strides = (n_cong * n_tier, n_tier, 1)
    idx_map = np.full(len(st_all), -1, dtype=np.int64)
    idx_map[keep_idx] = np.arange(len(keep_idx), dtype=np.int64)

    # Verify single connected operational transition component on 6-neighbor lattice
    rows_g, cols_g = [], []
    for loc_i, raw_i in enumerate(keep_idx):
        si, ci, ti = int(st_all[raw_i]), int(cg_all[raw_i]), int(tr_all[raw_i])
        for ds, dc, dt in ((1, 0, 0), (-1, 0, 0), (0, 1, 0), (0, -1, 0), (0, 0, 1), (0, 0, -1)):
            ns, nc, nt = si + ds, ci + dc, ti + dt
            if 0 <= ns < n_stage and 0 <= nc < n_cong and 0 <= nt < n_tier:
                nb = int(idx_map[ns * strides[0] + nc * strides[1] + nt])
                if nb >= 0:
                    rows_g.append(loc_i)
                    cols_g.append(nb)
    adj = sp.csr_matrix((np.ones(len(rows_g)), (rows_g, cols_g)), shape=(len(keep_idx), len(keep_idx)))
    n_cc, cc_labels = connected_components(adj, directed=False)
    if n_cc > 1:
        main_cc = int(np.argmax(np.bincount(cc_labels)))
        keep_idx = keep_idx[cc_labels == main_cc]
        idx_map.fill(-1)
        idx_map[keep_idx] = np.arange(len(keep_idx), dtype=np.int64)

    N = len(keep_idx)
    xi = pts_all[keep_idx]
    zones = zone_raw[keep_idx].astype(np.int64)
    congs = cg_all[keep_idx].astype(np.int64)
    stages = st_all[keep_idx].astype(np.int64)
    tiers = tr_all[keep_idx].astype(np.int64)
    portals = is_dock_raw[keep_idx].astype(bool)

    # 3. Smooth Operational Flow & Queue Mean-Reversion Drift b*(xi)
    #    - Downstream fulfillment progression (+corridor_axis)
    #    - Yard congestion mean-reversion toward nominal load ~0.45
    #    - Mild SLA tier stabilization toward mid-tier ~0.50
    c_flow = rng.uniform(0.30, 0.70, size=(1, 3))
    b_corridor = 0.14 + 0.08 * np.exp(-np.sum((xi - c_flow) ** 2, axis=1) / 0.45)
    b_congest = -0.22 * (xi[:, 1] - 0.45) + 0.05 * np.sin(2.2 * xi[:, 0])
    b_tier = -0.14 * (xi[:, 2] - 0.50)
    b_op = np.column_stack([b_corridor, b_congest, b_tier])

    w_self = float(math.exp(-1.65))  # Hold/queueing self-transition weight (~0.192, close to exp(-1.75))
    p_rows, p_cols, p_vals = [], [], []
    for i, raw_i in enumerate(keep_idx):
        si, ci, ti = int(st_all[raw_i]), int(cg_all[raw_i]), int(tr_all[raw_i])
        nbs = [i]
        wts = [w_self]
        for ds, dc, dt in ((1, 0, 0), (-1, 0, 0), (0, 1, 0), (0, -1, 0), (0, 0, 1), (0, 0, -1)):
            ns, nc, nt = si + ds, ci + dc, ti + dt
            if 0 <= ns < n_stage and 0 <= nc < n_cong and 0 <= nt < n_tier:
                nb = int(idx_map[ns * strides[0] + nc * strides[1] + nt])
                if nb >= 0:
                    step_unit = np.array([float(ds), float(dc), float(dt)], dtype=float)
                    nbs.append(nb)
                    wts.append(float(math.exp(float(np.dot(b_op[i], step_unit)))))
        w_arr = np.asarray(wts, dtype=float)
        w_arr /= float(np.sum(w_arr))
        p_rows.extend([i] * len(nbs))
        p_cols.extend(nbs)
        p_vals.extend(w_arr.tolist())

    P_true = sp.csr_matrix((p_vals, (p_rows, p_cols)), shape=(N, N))
    P_true.sort_indices()

    # 4. Smooth Operational Holding & Congestion Cost q*(s) in [q_min, q_max] = [0.04, 0.38] (q_mid = 0.21)
    #    Centered cleanly inside the RBF(ell=0.40, c0_sq=0.25) RKHS ball (B_q = 0.50):
    #    Higher yard congestion (xi_1 ~ 0.85) + Express SLA priority (xi_2 ~ 0.75) + seed hotspot incur higher cost.
    q_min, q_max = 0.04, 0.38
    mu_surge = np.array([[0.55, 0.85, 0.75]], dtype=float)
    mu_bottleneck = rng.uniform(0.25, 0.75, size=(1, 3))
    q_true = (
        0.135
        + 0.085 * np.exp(-np.sum((xi - mu_surge) ** 2, axis=1) / 0.38)
        + 0.075 * np.exp(-np.sum((xi - mu_bottleneck) ** 2, axis=1) / 0.36)
    )
    q_true = np.clip(q_true, 0.05, 0.35)

    env = UnknownDiscreteKLEnv(
        name=f"MultiHubFulfillmentSSP_seed{seed}",
        n_states=N,
        P_true=P_true,
        q_true=q_true,
        q_min=q_min,
        q_max=q_max,
        lam=1.0,
        cost_noise_std=0.03,
        coords=xi,
        true_room_hint_for_eval=zones,
    )
    return FulfillmentNetworkSpec(
        env=env,
        zone_ids=zones,
        congestion_levels=congs,
        processing_stages=stages,
        service_tiers=tiers,
        is_interhub_portal=portals,
        h_op=h_op,
        closed_interface=closed_name,
    )


def sample_fulfillment_od_tasks(
    spec: FulfillmentNetworkSpec,
    n_tasks: int,
    seed: int,
    goal_radius_nodes: int = 8,
) -> List[Tuple[int, np.ndarray]]:
    """Sample cross-hub Origin-Destination fulfillment routing tasks (`zone_origin != zone_dest`)."""
    env = spec.env
    rng = np.random.default_rng(seed)
    zones = spec.zone_ids
    non_portal = ~spec.is_interhub_portal
    uniq_zones = np.unique(zones[zones >= 0])
    adj_undir = ((env.P_true + env.P_true.T) > 0).tocsr()

    # Prefer cross-echelon or cross-wing origin-destination pairs requiring inter-hub consolidation
    zone_pairs = [
        (int(z_o), int(z_d))
        for z_o in uniq_zones
        for z_d in uniq_zones
        if int(z_o) != int(z_d) and abs(int(z_o) // 2 - int(z_d) // 2) >= 1
    ]
    if not zone_pairs:
        zone_pairs = [(int(z_o), int(z_d)) for z_o in uniq_zones for z_d in uniq_zones if int(z_o) != int(z_d)]

    tasks: List[Tuple[int, np.ndarray]] = []
    attempts = 0
    while len(tasks) < n_tasks and attempts < n_tasks * 80:
        attempts += 1
        z_o, z_d = zone_pairs[int(rng.integers(0, len(zone_pairs)))]
        cand_o = np.flatnonzero((zones == z_o) & non_portal)
        cand_d = np.flatnonzero((zones == z_d) & non_portal)
        if len(cand_o) == 0 or len(cand_d) < goal_radius_nodes:
            continue
        s0 = int(rng.choice(cand_o))
        g_anchor = int(rng.choice(cand_d))
        dists = shortest_path(adj_undir, directed=False, unweighted=True, indices=g_anchor)
        elig = np.flatnonzero((zones == z_d) & non_portal & np.isfinite(dists))
        if len(elig) < goal_radius_nodes:
            continue
        goal_nodes = elig[np.argsort(dists[elig], kind="mergesort")[:goal_radius_nodes]]
        if s0 in goal_nodes:
            continue
        gm = np.zeros(env.n_states, dtype=bool)
        gm[goal_nodes] = True
        tasks.append((s0, gm))

    if len(tasks) != n_tasks:
        raise RuntimeError(f"Could only sample {len(tasks)}/{n_tasks} fulfillment OD tasks.")
    return tasks


def _same_policy_attribution_summary(records: Sequence[Dict[str, Any]]) -> Dict[str, Any]:
    """Compute same-policy gains using the finite pairs for each comparison."""
    endpoints = [
        tuple(finite_or_none(r.get(key)) for key in ("U_tabular_row", "U_struct_row", "U_global"))
        for r in records
    ]
    finite_tab = [tab for tab, _, _ in endpoints if tab is not None]
    struct_global = [(struct, glob) for _, struct, glob in endpoints if struct is not None and glob is not None]
    row_gains = [tab - struct for tab, struct, _ in endpoints if tab is not None and struct is not None]
    total_gains = [tab - glob for tab, _, glob in endpoints if tab is not None and glob is not None]
    occupancy_gains = [struct - glob for struct, glob in struct_global]

    def mean(values):
        return float(np.mean(values)) if values else None

    mean_occupancy_gain = mean(occupancy_gains)
    return {
        "n_total_tasks": len(records),
        "n_inf_tabular_row": sum(
            r.get("U_tabular_row") in (math.inf, "+inf")
            or r.get("upper_checks", {}).get("deployed", {}).get("U_tabular_row") == UNAVAILABLE
            for r in records
        ),
        "n_finite_tabular_row": len(finite_tab),
        "n_finite_tabular_vs_struct": len(row_gains),
        "n_finite_tabular_vs_global": len(total_gains),
        "n_finite_struct_vs_global": len(struct_global),
        "n_complete_triple": sum(all(u is not None for u in triple) for triple in endpoints),
        "n_unavailable_global": sum(bool(r.get("global_upper_fallback")) for r in records),
        "mean_U_tabular_row": mean(finite_tab),
        "mean_U_struct_row": mean([struct for struct, _ in struct_global]),
        "mean_U_global": mean([glob for _, glob in struct_global]),
        "mean_abs_reduction": mean_occupancy_gain,
        "mean_pct_reduction": (
            mean([100.0 * (struct - glob) / struct for struct, glob in struct_global])
            if all(struct != 0.0 for struct, _ in struct_global) else None
        ),
        "mean_row_tightening_gain": mean(row_gains),
        "mean_global_occupancy_coupling_gain": mean_occupancy_gain,
        "mean_total_upper_gain": mean(total_gains),
    }


def _evaluate_exp2_network(job: Dict[str, Any]) -> Dict[str, Any]:
    enforce_single_thread_env(force=True)
    t_net = time.perf_counter()
    seed = int(job["seed"])
    small_smoke = bool(job["small_smoke"])
    steps = int(job["steps"])
    n_tasks = int(job["n_tasks"])
    goal_radius_nodes = int(job["goal_radius_nodes"])
    delta = float(job["delta"])
    eps_tol = float(job["eps_tol"])

    spec = build_multi_hub_fulfillment_ssp(seed=seed, small_smoke=small_smoke)
    env = spec.env
    sup_true = (env.P_true > 0).astype(float).tocsr()
    sup_true.sort_indices()

    # Verify strongly connected SSP & public radius coverage
    n_scc, _ = connected_components(sup_true, directed=True, connection="strong")
    if n_scc != 1:
        raise AssertionError(f"Fulfillment network seed={seed} has {n_scc} SCCs; expected 1.")
    r_max = 1.05 * spec.h_op
    cand_rad = build_local_radius_support_csr(env.coords, r_max)
    if int((sup_true - sup_true.multiply(cand_rad)).nnz) != 0:
        raise AssertionError("Public operational radius 1.05 * h_op failed to enclose true support.")

    split_50 = _collect_passive_splits(
        env, total_steps=steps, prefix_fracs=(0.50,), episode_len=90, seed=seed + 400
    )[0]
    split_50.verify()
    ds_full = split_50.full_dataset

    tasks = sample_fulfillment_od_tasks(
        spec, n_tasks=n_tasks, seed=seed + 800, goal_radius_nodes=goal_radius_nodes
    )

    # Verify proper SSP with finite V* on all tasks via exact interval oracle
    v_star_cache: Dict[int, Tuple[Any, Any]] = {}
    for t_idx, (s0, gm) in enumerate(tasks):
        _, v_vec = env.true_desirability_and_value(gm, 0.0)
        if not np.all(np.isfinite(v_vec)):
            raise AssertionError(f"Non-finite V* encountered on fulfillment network seed={seed} task={t_idx}.")
        _ = s0

    methods_out: Dict[str, Any] = {}

    # 1. PlugIn_CE (uncertified reference)
    methods_out[PLUGIN_CE] = evaluate_plugin_ce_baseline(
        env, sup_true, ds_full, tasks, v_star_cache=v_star_cache
    )

    # 2. RowKL_OptionA (frozen s-rectangular Row-KL + CP + KT-cost baseline)
    methods_out[ROWKL_OPTION_A] = evaluate_option_a_row_kl_baseline(
        env, sup_true, ds_full, tasks, delta=delta, max_degree_bound=8, max_rooms=10, v_star_cache=v_star_cache
    )

    # 3-6. Option B unified planners (Tabular Known, Tabular Radius, Track 2B 50/50, Track 2A Known)
    planner_specs = [
        (TABULAR_KNOWN, "regime_0_tabular_multistep_known", ds_full, None, sup_true, None, None),
        (TABULAR_RADIUS, "regime_0_tabular_multistep_radius", ds_full, env.coords, None, r_max, None),
        (TRACK2B_RADIUS, "regime_b2_track2b", split_50.inference_dataset, env.coords, None, r_max, split_50),
        (TRACK2A_KNOWN, "regime_b2_track2a", ds_full, env.coords, sup_true, None, None),
    ]

    for m_key, reg_name, ds_in, coords_in, sup_in, r_in, split_in in planner_specs:
        pl = KrigingGreenSPQLPlanner(
            ds_in,
            regime=reg_name,
            coords=coords_in,
            known_support_csr=sup_in,
            r_max=r_in,
            split_dataset=split_in,
            delta=delta,
            eps_tol=eps_tol,
            max_degree_bound=8,
        )
        coarse_recs: List[Dict[str, Any]] = []
        full_recs: List[Dict[str, Any]] = []
        for t_idx, (s0, gm) in enumerate(tasks):
            lo_pair = pl.certify_lower_bounds_pair(s0, gm, include_row_kl_bound=True)
            rc = pl.solve_coarse_spql_policy(
                s0, gm, precomputed_lower=lo_pair, include_row_kl_lower=True, polish_rounds=0
            )
            rf = pl.solve_full_resolution_policy(
                s0, gm, precomputed_lower=lo_pair, include_row_kl_lower=True, improvement_rounds=1
            )
            vc = verify_planner_mode_result_zero_slack(
                env, sup_true, s0, gm, rc, v_star_cache=v_star_cache, cache_key=t_idx
            )
            vf = verify_planner_mode_result_zero_slack(
                env, sup_true, s0, gm, rf, v_star_cache=v_star_cache, cache_key=t_idx
            )
            coarse_recs.append(vc)
            full_recs.append(vf)

        witnesses = post_seal_structural_witnesses(env, pl) if m_key in (TRACK2A_KNOWN, TRACK2B_RADIUS) else None
        methods_out[m_key] = {
            "regime": reg_name,
            "offline_init_ms": float(pl.offline_init_ms),
            "cost_gof_passed": bool(pl.cost_cert.gof_passed) if pl.cost_cert is not None else None,
            "cost_gof_fallback": bool(pl.cost_cert.gof_fallback_triggered) if pl.cost_cert is not None else False,
            "trans_gof_passed": bool(pl.trans_cert.gof_passed) if pl.trans_cert is not None else None,
            "trans_gof_fallback": bool(pl.trans_cert.gof_fallback_triggered) if pl.trans_cert is not None else False,
            "post_seal_witnesses": witnesses,
            "coarse_spql": {
                "summary": summarize_verified_task_records(coarse_recs),
                "same_policy_attribution": _same_policy_attribution_summary(coarse_recs),
                "tasks": coarse_recs,
            },
            "full_res": {
                "summary": summarize_verified_task_records(full_recs),
                "same_policy_attribution": _same_policy_attribution_summary(full_recs),
                "tasks": full_recs,
            },
        }

    # Paired width ratios on this network
    w_2a_c = [r["W"] for r in methods_out[TRACK2A_KNOWN]["coarse_spql"]["tasks"]]
    w_2a_f = [r["W"] for r in methods_out[TRACK2A_KNOWN]["full_res"]["tasks"]]
    w_tk_c = [r["W"] for r in methods_out[TABULAR_KNOWN]["coarse_spql"]["tasks"]]
    w_tk_f = [r["W"] for r in methods_out[TABULAR_KNOWN]["full_res"]["tasks"]]
    w_2b_c = [r["W"] for r in methods_out[TRACK2B_RADIUS]["coarse_spql"]["tasks"]]
    w_2b_f = [r["W"] for r in methods_out[TRACK2B_RADIUS]["full_res"]["tasks"]]
    w_tr_c = [r["W"] for r in methods_out[TABULAR_RADIUS]["coarse_spql"]["tasks"]]
    w_tr_f = [r["W"] for r in methods_out[TABULAR_RADIUS]["full_res"]["tasks"]]
    w_oa = [r["W"] for r in methods_out[ROWKL_OPTION_A]["tasks"]]

    zone_counts = {str(z): int(np.sum(spec.zone_ids == z)) for z in range(6)}
    return {
        "seed": seed,
        "domain": "MultiHubStochasticFulfillmentSSP",
        "n_states": int(env.n_states),
        "n_zones": 6,
        "zone_state_counts": zone_counts,
        "n_interhub_portal_states": int(np.sum(spec.is_interhub_portal)),
        "portal_fraction": float(np.mean(spec.is_interhub_portal)),
        "closed_interface": spec.closed_interface,
        "h_op": spec.h_op,
        "r_max_public": r_max,
        "true_directed_edges": int(sup_true.nnz),
        "radius_candidate_edges": int(cand_rad.nnz),
        "proper_ssp_verified": True,
        "steps": steps,
        "n_tasks": len(tasks),
        "full_dataset_sha256": _dataset_sha256(ds_full),
        "ratios": {
            "track2a_over_tabular_known_coarse": exact_width_ratio(w_2a_c, w_tk_c),
            "track2a_over_tabular_known_full": exact_width_ratio(w_2a_f, w_tk_f),
            "track2a_coarse_over_rowkl_option_a": exact_width_ratio(w_2a_c, w_oa),
            "track2a_full_over_rowkl_option_a": exact_width_ratio(w_2a_f, w_oa),
            "track2b_over_tabular_radius_coarse": exact_width_ratio(w_2b_c, w_tr_c),
            "track2b_over_tabular_radius_full": exact_width_ratio(w_2b_f, w_tr_f),
            "track2b_over_tabular_known_coarse": exact_width_ratio(w_2b_c, w_tk_c),
            "track2b_over_tabular_known_full": exact_width_ratio(w_2b_f, w_tk_f),
        },
        "methods": methods_out,
        "wall_clock_s": float(time.perf_counter() - t_net),
    }


def run_exp2_or_fulfillment_network(
    *,
    smoke: bool = False,
    max_workers: int = 4,
    output_dir: Optional[Path] = None,
    seeds: Optional[Sequence[int]] = None,
) -> Dict[str, Any]:
    """Execute Experiment 2 (Multi-Hub Stochastic Fulfillment & Congestion Routing SSP)."""
    t0 = time.perf_counter()
    pre_manifest = verify_frozen_packages_untouched()

    eff_seeds = tuple(seeds) if seeds is not None else ((7000,) if smoke else DEFAULT_NETWORK_SEEDS)
    steps = 30000 if smoke else 240000
    n_tasks = 2 if smoke else 16
    goal_radius_nodes = 4 if smoke else 8

    jobs = [
        {
            "seed": int(sd),
            "small_smoke": bool(smoke),
            "steps": steps,
            "n_tasks": n_tasks,
            "goal_radius_nodes": goal_radius_nodes,
            "delta": 0.05,
            "eps_tol": 0.15,
        }
        for sd in eff_seeds
    ]

    workers = max(1, min(int(max_workers), len(jobs)))
    if workers == 1:
        net_results = [_evaluate_exp2_network(j) for j in jobs]
    else:
        with ProcessPoolExecutor(max_workers=workers) as ex:
            net_results = list(ex.map(_evaluate_exp2_network, jobs))
    net_results.sort(key=lambda d: d["seed"])

    # Aggregate pooled hierarchy metrics
    total_viols = 0
    total_undecided = 0
    total_passes = 0

    ce_tasks = [t for nr in net_results for t in nr["methods"][PLUGIN_CE]["tasks"]]
    ce_sum = summarize_plugin_ce_records(ce_tasks)
    total_undecided += ce_sum["undecided_checks"]

    oa_tasks = [t for nr in net_results for t in nr["methods"][ROWKL_OPTION_A]["tasks"]]
    oa_sum = summarize_verified_task_records(oa_tasks)
    total_viols += oa_sum["zero_slack_violations"]
    total_undecided += oa_sum["undecided_checks"]
    total_passes += oa_sum["oracle_pass_count"]

    pooled_methods: Dict[str, Any] = {
        PLUGIN_CE: {
            "mean_offline_init_ms": float(np.mean([nr["methods"][PLUGIN_CE]["offline_init_ms"] for nr in net_results])),
            **ce_sum,
        },
        ROWKL_OPTION_A: {
            "mean_offline_init_ms": float(np.mean([nr["methods"][ROWKL_OPTION_A]["offline_init_ms"] for nr in net_results])),
            "summary": oa_sum,
        },
    }

    for m_key in (TABULAR_KNOWN, TABULAR_RADIUS, TRACK2B_RADIUS, TRACK2A_KNOWN):
        all_c = [t for nr in net_results for t in nr["methods"][m_key]["coarse_spql"]["tasks"]]
        all_f = [t for nr in net_results for t in nr["methods"][m_key]["full_res"]["tasks"]]
        cs = summarize_verified_task_records(all_c)
        fs = summarize_verified_task_records(all_f)
        total_viols += cs["zero_slack_violations"] + fs["zero_slack_violations"]
        total_undecided += cs["undecided_checks"] + fs["undecided_checks"]
        total_passes += cs["oracle_pass_count"] + fs["oracle_pass_count"]

        witness_cost_pass = sum(
            1 for nr in net_results
            if ((nr["methods"][m_key]["post_seal_witnesses"] or {}).get("cost_contract") or {}).get("passed") is True
        )
        witness_trans_pass = sum(
            1 for nr in net_results
            if ((nr["methods"][m_key]["post_seal_witnesses"] or {}).get("transition_contract") or {}).get("passed") is True
        )
        pooled_methods[m_key] = {
            "mean_offline_init_ms": float(np.mean([nr["methods"][m_key]["offline_init_ms"] for nr in net_results])),
            "cost_gof_fallback_networks": sum(1 for nr in net_results if nr["methods"][m_key]["cost_gof_fallback"]),
            "trans_gof_fallback_networks": sum(1 for nr in net_results if nr["methods"][m_key]["trans_gof_fallback"]),
            "post_seal_cost_witness_passed_networks": witness_cost_pass if m_key in (TRACK2A_KNOWN, TRACK2B_RADIUS) else None,
            "post_seal_trans_witness_passed_networks": witness_trans_pass if m_key in (TRACK2A_KNOWN, TRACK2B_RADIUS) else None,
            "coarse_spql": cs,
            "coarse_same_policy_attribution": _same_policy_attribution_summary(all_c),
            "full_res": fs,
            "full_same_policy_attribution": _same_policy_attribution_summary(all_f),
        }

    # Pooled width ratios
    w_2a_c = [t["W"] for nr in net_results for t in nr["methods"][TRACK2A_KNOWN]["coarse_spql"]["tasks"]]
    w_2a_f = [t["W"] for nr in net_results for t in nr["methods"][TRACK2A_KNOWN]["full_res"]["tasks"]]
    w_tk_c = [t["W"] for nr in net_results for t in nr["methods"][TABULAR_KNOWN]["coarse_spql"]["tasks"]]
    w_tk_f = [t["W"] for nr in net_results for t in nr["methods"][TABULAR_KNOWN]["full_res"]["tasks"]]
    w_2b_c = [t["W"] for nr in net_results for t in nr["methods"][TRACK2B_RADIUS]["coarse_spql"]["tasks"]]
    w_2b_f = [t["W"] for nr in net_results for t in nr["methods"][TRACK2B_RADIUS]["full_res"]["tasks"]]
    w_tr_c = [t["W"] for nr in net_results for t in nr["methods"][TABULAR_RADIUS]["coarse_spql"]["tasks"]]
    w_tr_f = [t["W"] for nr in net_results for t in nr["methods"][TABULAR_RADIUS]["full_res"]["tasks"]]
    w_oa = [t["W"] for t in oa_tasks]

    pooled_ratios = {
        "track2a_over_tabular_known_coarse": exact_width_ratio(w_2a_c, w_tk_c),
        "track2a_over_tabular_known_full": exact_width_ratio(w_2a_f, w_tk_f),
        "track2a_coarse_over_rowkl_option_a": exact_width_ratio(w_2a_c, w_oa),
        "track2a_full_over_rowkl_option_a": exact_width_ratio(w_2a_f, w_oa),
        "track2b_over_tabular_radius_coarse": exact_width_ratio(w_2b_c, w_tr_c),
        "track2b_over_tabular_radius_full": exact_width_ratio(w_2b_f, w_tr_f),
        "track2b_over_tabular_known_coarse": exact_width_ratio(w_2b_c, w_tk_c),
        "track2b_over_tabular_known_full": exact_width_ratio(w_2b_f, w_tk_f),
    }

    post_manifest = verify_frozen_packages_untouched()
    if pre_manifest["option_b_source_sha256"] != post_manifest["option_b_source_sha256"]:
        raise RuntimeError("Frozen Option B source digests changed during Experiment 2!")

    summary = sanitize_for_json({
        "experiment": "exp2_or_fulfillment_network",
        "domain": "Multi-Hub Stochastic Fulfillment & Inter-Hub Consolidation Network SSP",
        "smoke": bool(smoke),
        "seeds": list(eff_seeds),
        "mean_n_states": float(np.mean([nr["n_states"] for nr in net_results])),
        "min_n_states": int(min(nr["n_states"] for nr in net_results)),
        "max_n_states": int(max(nr["n_states"] for nr in net_results)),
        "mean_portal_fraction": float(np.mean([nr["portal_fraction"] for nr in net_results])),
        "steps_per_network": steps,
        "tasks_per_network": n_tasks,
        "total_tasks": len(eff_seeds) * n_tasks,
        "oracle_pass_count": total_passes,
        "zero_slack_violations": total_viols,
        "undecided_checks": total_undecided,
        "pooled_ratios": pooled_ratios,
        "pooled_methods": pooled_methods,
        "per_network": net_results,
        "frozen_immutability_check": post_manifest,
        "wall_clock_s": float(time.perf_counter() - t0),
    })

    if output_dir is not None:
        output_dir = Path(output_dir)
        write_strict_json(output_dir / "exp2_or_fulfillment_network.json", summary)
        write_text_atomic(output_dir / "exp2_or_fulfillment_network.md", format_exp2_markdown(summary))
    return summary


def format_exp2_markdown(summary: Dict[str, Any]) -> str:
    pm = summary["pooled_methods"]
    pr = summary["pooled_ratios"]
    ce = pm[PLUGIN_CE]
    oa = pm[ROWKL_OPTION_A]["summary"]
    lines = [
        "# Experiment 2 — Multi-Hub Stochastic Fulfillment & Consolidation Routing SSP (`Non-Spatial OR Domain`)",
        "",
        f"- **Mode**: `{'smoke' if summary['smoke'] else 'full'}` | **Networks**: `{summary['seeds']}` (`mean N = {_fmt(summary['mean_n_states'], 1)}`, sparse inter-hub dock fraction `{_fmt(summary['mean_portal_fraction'], 2, scale=100, suffix='%')}`)",
        f"- **Sample Budget**: `{summary['steps_per_network']:,}` transitions/network | **Tasks**: `{summary['total_tasks']}` cross-hub OD routing queries (`mean V* = {_fmt(oa['mean_V_star'], 3)}`)",
        f"- **Zero-Slack Oracle**: **`{summary['zero_slack_violations']}`** violations, **`{summary['undecided_checks']}`** undecided (`{summary['oracle_pass_count']}` checks passed)",
        f"- **Key Width Ratios**: Track 2A Coarse / Tabular Known = **`{_fmt(pr['track2a_over_tabular_known_coarse'])}`** | Track 2A Coarse / RowKL Option A = **`{_fmt(pr['track2a_coarse_over_rowkl_option_a'])}`** | Track 2B Coarse / Tabular Radius = **`{_fmt(pr['track2b_over_tabular_radius_coarse'])}`**",
        "",
        "| Method | Mode | Mean `L` | Mean `J` (`Regret`) | Mean `U` (`U_glob`) | Mean `W` | Init (ms) | Query (ms) | Viols |",
        "| :--- | :---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |",
        f"| `{PLUGIN_CE}` *(uncertified)* | Full | — | {_fmt(ce['mean_J'], 3)} ({_fmt(ce['mean_regret'], 3)}) | — | — | {_fmt(ce['mean_offline_init_ms'], 1)} | {_fmt(ce['mean_single_query_ms'], 1)} | — |",
        f"| `{ROWKL_OPTION_A}` *(s-rect)* | Full | {_fmt(oa['mean_L'], 3)} | {_fmt(oa['mean_J'], 3)} ({_fmt(oa['mean_regret'], 3)}) | {_fmt(oa['mean_U'], 3)} (—) | {_fmt(oa['mean_W'], 3)} | {_fmt(pm[ROWKL_OPTION_A]['mean_offline_init_ms'], 1)} | {_fmt(oa['mean_single_query_ms'], 1)} | {oa['zero_slack_violations']} |",
    ]
    for m_key in (TABULAR_KNOWN, TABULAR_RADIUS, TRACK2B_RADIUS, TRACK2A_KNOWN):
        mp = pm[m_key]
        for mode_lbl, mk in (("Coarse-SPQL", "coarse_spql"), ("Full-Res", "full_res")):
            ms = mp[mk]
            lines.append(
                f"| `{m_key}` | {mode_lbl} | {_fmt(ms['mean_L'], 3)} | {_fmt(ms['mean_J'], 3)} ({_fmt(ms['mean_regret'], 3)}) | "
                f"{_fmt(ms['mean_U'], 3)} ({_fmt(ms['mean_U_global'], 3)}) | **{_fmt(ms['mean_W'], 3)}** | {_fmt(mp['mean_offline_init_ms'], 1)} | "
                f"{_fmt(ms['mean_single_query_ms'], 1)} | {ms['zero_slack_violations']} |"
            )

    lines.extend([
        "",
        "## Same-Policy Upper-Bound Attribution (`U_tabular_row -> U_struct_row -> U_global`)",
        "",
        "| Method | Mode | Tasks | Tabular Row Finite / +∞ | Global Unavailable | Complete Triples | Tabular to Struct Gain (Pairs) | Tabular to Global Gain (Pairs) | Struct to Global Pairs | Paired Mean `U_struct_row` | Paired Mean `U_global` | Mean Occupancy Gain (%) |",
        "| :--- | :---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |",
    ])
    for m_key in (TRACK2B_RADIUS, TRACK2A_KNOWN):
        mp = pm[m_key]
        for mode_lbl, ak in (("Coarse-SPQL", "coarse_same_policy_attribution"), ("Full-Res", "full_same_policy_attribution")):
            at = mp[ak]
            lines.append(
                f"| `{m_key}` | {mode_lbl} | {at['n_total_tasks']} | {at['n_finite_tabular_row']} / {at['n_inf_tabular_row']} | "
                f"{at['n_unavailable_global']} | {at['n_complete_triple']} | "
                f"{_fmt(at['mean_row_tightening_gain'], 3)} ({at['n_finite_tabular_vs_struct']}) | "
                f"{_fmt(at['mean_total_upper_gain'], 3)} ({at['n_finite_tabular_vs_global']}) | "
                f"{at['n_finite_struct_vs_global']} | {_fmt(at['mean_U_struct_row'], 3)} | "
                f"{_fmt(at['mean_U_global'], 3)} | **{_fmt(at['mean_abs_reduction'], 3)}** "
                f"({_fmt(at['mean_pct_reduction'], 2, suffix='%')}) |"
            )
    lines.append("")
    return "\n".join(lines)
