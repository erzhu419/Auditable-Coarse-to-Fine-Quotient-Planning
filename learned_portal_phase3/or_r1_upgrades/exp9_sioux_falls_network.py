"""Experiment 9 (`exp9_sioux_falls_network`):
Authentic Public-Topology Operations Research Benchmark —
Stochastic Sioux Falls Congestion-Routing SSP (LeBlanc, Morlok & Pierskalla 1975).

Embeds the exact canonical 24-node, 76-directed-link Sioux Falls urban arterial network
(`TransportationNetworks` / LeBlanc et al. 1975: all 24 node coordinates, all 76 directed
links, standard free-flow travel times, link capacities, and BPR `0.15 * (v/c)^4` parameters)
and lifts each intersection/zone into a smooth 2D approach-queue x congestion-regime grid
coupled across the 76 directed arterial links via sparse corridor boundary portal states
(`N = 2,498` states, spectral bottleneck separator ratio `|Gamma| / N ~ 1.36% << 1`).

Evaluates the complete ambiguity & coarsening hierarchy across cross-city O-D routing queries
(`4` independent logging seeds x `16` O-D queries = `64` queries in `--full`;
`1` seed x `4` queries in `--smoke`):
  - `PlugIn_CE` (`Plug-In CE`, uncertified certainty-equivalent)
  - `RowKL_OptionA` (`Row-KL RDP (2-rd)`, exact s-rectangular Row-KL + CP + KT-cost)
  - `Tabular_Multistep_Known` (`Tabular-RDP (known)`, both `PQ` and `FS`)
  - `Tabular_Multistep_Radius` (`Tabular-RDP (radius)`, both `PQ` and `FS`)
  - `Track2B_5050_Radius` (`KG-Radius (50/50)`, both `PQ` and `FS`)
  - `Track2A_Known` (`KG-Known`, both `PQ` and `FS`)
Verification requires zero oracle violations, zero undecided checks, and passing
post-seal cost and transition witnesses on every structural arm and seed.
"""
from __future__ import annotations

import os
for _k in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "VECLIB_MAXIMUM_THREADS", "NUMEXPR_NUM_THREADS"):
    os.environ[_k] = "1"

import argparse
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
    build_spatial_kriging_basis,
    build_transition_edge_features,
    compute_support_reference_step,
    verify_finite_feature_cost_contract,
    verify_finite_feature_transition_contract,
)
from learned_portal_phase3.kriging_green_certificates.basis_and_priors import (
    _collect_passive_splits,
    _eval_normalized_kernel,
)
from learned_portal_phase3.kriging_green_certificates.multistep_certificates_and_spql import (
    _dataset_sha256,
)
from learned_portal_phase3.or_supplementary.oracle_and_utils import (
    UNAVAILABLE,
    _fmt,
    evaluate_option_a_row_kl_baseline,
    evaluate_plugin_ce_baseline,
    exact_width_ratio,
    finite_or_none,
    post_seal_structural_witnesses,
    sanitize_for_json,
    sha256_file,
    summarize_plugin_ce_records,
    summarize_verified_task_records,
    verify_frozen_packages_untouched,
    verify_planner_mode_result_zero_slack,
    write_strict_json,
    write_text_atomic,
)
from learned_portal_phase3.spql_core import (
    UnknownDiscreteKLEnv,
    discover_spectral_portals_from_trajectories,
)

DEFAULT_LOGGING_SEEDS: Tuple[int, ...] = (9000, 9001, 9002, 9003)

PLUGIN_CE = "PlugIn_CE"
ROWKL_OPTION_A = "RowKL_OptionA"
TABULAR_KNOWN = "Tabular_Multistep_Known"
TABULAR_RADIUS = "Tabular_Multistep_Radius"
TRACK2B_RADIUS = "Track2B_5050_Radius"
TRACK2A_KNOWN = "Track2A_Known"

METHOD_DISPLAY_LABELS: Dict[str, str] = {
    PLUGIN_CE: "Plug-In CE",
    ROWKL_OPTION_A: "Row-KL RDP (2-rd)",
    TABULAR_KNOWN: "Tabular-RDP (known)",
    TABULAR_RADIUS: "Tabular-RDP (radius)",
    TRACK2B_RADIUS: "KG-Radius (50/50)",
    TRACK2A_KNOWN: "KG-Known",
}

# Exact public 24-node coordinates from `SiouxFalls_node.tntp` (TransportationNetworks / LeBlanc et al. 1975):
# node_id (1..24) -> (X_lon, Y_lat)
SIOUX_FALLS_NODE_COORDS: Dict[int, Tuple[float, float]] = {
    1: (-96.77041974, 43.61282792),
    2: (-96.71125063, 43.60581298),
    3: (-96.77430341, 43.57296160),
    4: (-96.74716843, 43.56365362),
    5: (-96.73156909, 43.56403357),
    6: (-96.71164389, 43.58758553),
    7: (-96.69342281, 43.56384360),
    8: (-96.71138171, 43.56232379),
    9: (-96.73124137, 43.54859634),
    10: (-96.73143801, 43.54527088),
    11: (-96.74684071, 43.54413068),
    12: (-96.78013678, 43.54394065),
    13: (-96.79337655, 43.49070718),
    14: (-96.75103549, 43.52930613),
    15: (-96.73150355, 43.52940117),
    16: (-96.71138171, 43.54674361),
    17: (-96.71138171, 43.54128009),
    18: (-96.69407825, 43.54674361),
    19: (-96.71131617, 43.52959125),
    20: (-96.71118508, 43.51533350),
    21: (-96.73097920, 43.51048509),
    22: (-96.73124137, 43.51485818),
    23: (-96.75090441, 43.51485818),
    24: (-96.74920028, 43.50316422),
}

# Exact public 76 directed links from `SiouxFalls_net.tntp` (LeBlanc, Morlok & Pierskalla 1975):
# (init_node, term_node, capacity, length, free_flow_time, bpr_b, bpr_power)
SIOUX_FALLS_DIRECTED_LINKS: Tuple[Tuple[int, int, float, float, float, float, float], ...] = (
    (1, 2, 25900.20064, 6.0, 6.0, 0.15, 4.0),
    (1, 3, 23403.47319, 4.0, 4.0, 0.15, 4.0),
    (2, 1, 25900.20064, 6.0, 6.0, 0.15, 4.0),
    (2, 6, 4958.180928, 5.0, 5.0, 0.15, 4.0),
    (3, 1, 23403.47319, 4.0, 4.0, 0.15, 4.0),
    (3, 4, 17110.52372, 4.0, 4.0, 0.15, 4.0),
    (3, 12, 23403.47319, 4.0, 4.0, 0.15, 4.0),
    (4, 3, 17110.52372, 4.0, 4.0, 0.15, 4.0),
    (4, 5, 17782.7941, 2.0, 2.0, 0.15, 4.0),
    (4, 11, 4908.82673, 6.0, 6.0, 0.15, 4.0),
    (5, 4, 17782.7941, 2.0, 2.0, 0.15, 4.0),
    (5, 6, 4947.995469, 4.0, 4.0, 0.15, 4.0),
    (5, 9, 10000.0, 5.0, 5.0, 0.15, 4.0),
    (6, 2, 4958.180928, 5.0, 5.0, 0.15, 4.0),
    (6, 5, 4947.995469, 4.0, 4.0, 0.15, 4.0),
    (6, 8, 4898.587646, 2.0, 2.0, 0.15, 4.0),
    (7, 8, 7841.81131, 3.0, 3.0, 0.15, 4.0),
    (7, 18, 23403.47319, 2.0, 2.0, 0.15, 4.0),
    (8, 6, 4898.587646, 2.0, 2.0, 0.15, 4.0),
    (8, 7, 7841.81131, 3.0, 3.0, 0.15, 4.0),
    (8, 9, 5050.193156, 10.0, 10.0, 0.15, 4.0),
    (8, 16, 5045.822583, 5.0, 5.0, 0.15, 4.0),
    (9, 5, 10000.0, 5.0, 5.0, 0.15, 4.0),
    (9, 8, 5050.193156, 10.0, 10.0, 0.15, 4.0),
    (9, 10, 13915.78842, 3.0, 3.0, 0.15, 4.0),
    (10, 9, 13915.78842, 3.0, 3.0, 0.15, 4.0),
    (10, 11, 10000.0, 5.0, 5.0, 0.15, 4.0),
    (10, 15, 13512.00155, 6.0, 6.0, 0.15, 4.0),
    (10, 16, 4854.917717, 4.0, 4.0, 0.15, 4.0),
    (10, 17, 4993.510694, 8.0, 8.0, 0.15, 4.0),
    (11, 4, 4908.82673, 6.0, 6.0, 0.15, 4.0),
    (11, 10, 10000.0, 5.0, 5.0, 0.15, 4.0),
    (11, 12, 4908.82673, 6.0, 6.0, 0.15, 4.0),
    (11, 14, 4876.508287, 4.0, 4.0, 0.15, 4.0),
    (12, 3, 23403.47319, 4.0, 4.0, 0.15, 4.0),
    (12, 11, 4908.82673, 6.0, 6.0, 0.15, 4.0),
    (12, 13, 25900.20064, 3.0, 3.0, 0.15, 4.0),
    (13, 12, 25900.20064, 3.0, 3.0, 0.15, 4.0),
    (13, 24, 5091.256152, 4.0, 4.0, 0.15, 4.0),
    (14, 11, 4876.508287, 4.0, 4.0, 0.15, 4.0),
    (14, 15, 5127.526119, 5.0, 5.0, 0.15, 4.0),
    (14, 23, 4924.790605, 4.0, 4.0, 0.15, 4.0),
    (15, 10, 13512.00155, 6.0, 6.0, 0.15, 4.0),
    (15, 14, 5127.526119, 5.0, 5.0, 0.15, 4.0),
    (15, 19, 14564.75315, 3.0, 3.0, 0.15, 4.0),
    (15, 22, 9599.180565, 3.0, 3.0, 0.15, 4.0),
    (16, 8, 5045.822583, 5.0, 5.0, 0.15, 4.0),
    (16, 10, 4854.917717, 4.0, 4.0, 0.15, 4.0),
    (16, 17, 5229.910063, 2.0, 2.0, 0.15, 4.0),
    (16, 18, 19679.89671, 3.0, 3.0, 0.15, 4.0),
    (17, 10, 4993.510694, 8.0, 8.0, 0.15, 4.0),
    (17, 16, 5229.910063, 2.0, 2.0, 0.15, 4.0),
    (17, 19, 4823.950831, 2.0, 2.0, 0.15, 4.0),
    (18, 7, 23403.47319, 2.0, 2.0, 0.15, 4.0),
    (18, 16, 19679.89671, 3.0, 3.0, 0.15, 4.0),
    (18, 20, 23403.47319, 4.0, 4.0, 0.15, 4.0),
    (19, 15, 14564.75315, 3.0, 3.0, 0.15, 4.0),
    (19, 17, 4823.950831, 2.0, 2.0, 0.15, 4.0),
    (19, 20, 5002.607563, 4.0, 4.0, 0.15, 4.0),
    (20, 18, 23403.47319, 4.0, 4.0, 0.15, 4.0),
    (20, 19, 5002.607563, 4.0, 4.0, 0.15, 4.0),
    (20, 21, 5059.91234, 6.0, 6.0, 0.15, 4.0),
    (20, 22, 5075.697193, 5.0, 5.0, 0.15, 4.0),
    (21, 20, 5059.91234, 6.0, 6.0, 0.15, 4.0),
    (21, 22, 5229.910063, 2.0, 2.0, 0.15, 4.0),
    (21, 24, 4885.357564, 3.0, 3.0, 0.15, 4.0),
    (22, 15, 9599.180565, 3.0, 3.0, 0.15, 4.0),
    (22, 20, 5075.697193, 5.0, 5.0, 0.15, 4.0),
    (22, 21, 5229.910063, 2.0, 2.0, 0.15, 4.0),
    (22, 23, 5000.0, 4.0, 4.0, 0.15, 4.0),
    (23, 14, 4924.790605, 4.0, 4.0, 0.15, 4.0),
    (23, 22, 5000.0, 4.0, 4.0, 0.15, 4.0),
    (23, 24, 5078.508436, 2.0, 2.0, 0.15, 4.0),
    (24, 13, 5091.256152, 4.0, 4.0, 0.15, 4.0),
    (24, 21, 4885.357564, 3.0, 3.0, 0.15, 4.0),
    (24, 23, 5078.508436, 2.0, 2.0, 0.15, 4.0),
)


@dataclass(frozen=True)
class SiouxFallsPublicTopology:
    """Verified canonical 24-node, 76-directed-link Sioux Falls network data."""
    n_nodes: int
    n_directed_links: int
    n_undirected_corridors: int
    node_coords_lonlat: np.ndarray      # (24, 2) exact lon/lat from SiouxFalls_node.tntp
    node_coords_norm: np.ndarray        # (24, 2) affine normalized coordinates in [0.06, 0.94]^2
    adjacency_csr: sp.csr_matrix        # (24, 24) binary directed adjacency (nnz == 76)
    capacity_csr: sp.csr_matrix         # (24, 24) link capacities
    free_flow_time_csr: sp.csr_matrix   # (24, 24) link free-flow travel times
    length_csr: sp.csr_matrix           # (24, 24) link lengths
    zone_hop_distances: np.ndarray      # (24, 24) unweighted directed shortest-path hops
    node_bpr_severity: np.ndarray       # (24,) normalized BPR quartic congestion vulnerability in [0, 1]


@dataclass(frozen=True)
class SiouxFallsSSPSpec:
    """Lifted Stochastic Sioux Falls Congestion-Routing SSP specification."""
    topology: SiouxFallsPublicTopology
    env: UnknownDiscreteKLEnv
    true_support_csr: sp.csr_matrix
    zone_ids: np.ndarray                # (N,) int64 in 0..23
    congestion_levels: np.ndarray       # (N,) float64 in [0, 1]
    is_corridor_portal: np.ndarray      # (N,) bool mask of corridor/gateway boundary states
    is_corridor_interior: np.ndarray    # (N,) bool mask of inter-zone arterial corridor states
    n_approach_lanes: int
    n_congestion_tiers: int
    h_ref: float
    max_true_step: float
    r_max_public: float
    max_degree_bound: int


def get_sioux_falls_public_topology() -> SiouxFallsPublicTopology:
    """Load and verify the canonical 24-node, 76-directed-link Sioux Falls network."""
    if len(SIOUX_FALLS_NODE_COORDS) != 24 or set(SIOUX_FALLS_NODE_COORDS) != set(range(1, 25)):
        raise AssertionError("Sioux Falls node table must contain exact nodes 1..24.")
    if len(SIOUX_FALLS_DIRECTED_LINKS) != 76:
        raise AssertionError(f"Expected 76 Sioux Falls directed links, got {len(SIOUX_FALLS_DIRECTED_LINKS)}.")

    lonlat = np.array([SIOUX_FALLS_NODE_COORDS[u] for u in range(1, 25)], dtype=float)
    span = lonlat.max(axis=0) - lonlat.min(axis=0)
    xy_norm = 0.06 + 0.88 * (lonlat - lonlat.min(axis=0)) / span

    rows: List[int] = []
    cols: List[int] = []
    caps: List[float] = []
    lens: List[float] = []
    ffts: List[float] = []
    link_map: Dict[Tuple[int, int], Tuple[float, float, float, float, float]] = {}

    for u1, v1, cap, length, fft, b_par, p_par in SIOUX_FALLS_DIRECTED_LINKS:
        if not (1 <= u1 <= 24 and 1 <= v1 <= 24 and u1 != v1):
            raise AssertionError(f"Invalid Sioux Falls link endpoints ({u1}, {v1}).")
        key = (u1 - 1, v1 - 1)
        if key in link_map:
            raise AssertionError(f"Duplicate Sioux Falls link ({u1}, {v1}).")
        link_map[key] = (float(cap), float(length), float(fft), float(b_par), float(p_par))
        rows.append(key[0])
        cols.append(key[1])
        caps.append(float(cap))
        lens.append(float(length))
        ffts.append(float(fft))

    # Verify exact bidirectional corridor symmetry
    for (u0, v0), props_uv in link_map.items():
        if (v0, u0) not in link_map:
            raise AssertionError(f"Missing reverse link for ({u0 + 1}, {v0 + 1}).")
        props_vu = link_map[(v0, u0)]
        if not np.allclose(props_uv, props_vu, rtol=0.0, atol=1e-12):
            raise AssertionError(f"Asymmetric link attributes on ({u0 + 1}, {v0 + 1}).")

    adj = sp.csr_matrix((np.ones(76, dtype=float), (rows, cols)), shape=(24, 24))
    adj.sort_indices()
    cap_csr = sp.csr_matrix((caps, (rows, cols)), shape=(24, 24))
    cap_csr.sort_indices()
    fft_csr = sp.csr_matrix((ffts, (rows, cols)), shape=(24, 24))
    fft_csr.sort_indices()
    len_csr = sp.csr_matrix((lens, (rows, cols)), shape=(24, 24))
    len_csr.sort_indices()

    n_scc, _ = connected_components(adj, directed=True, connection="strong")
    if n_scc != 1 or int(adj.nnz) != 76:
        raise AssertionError(f"Sioux Falls topology failed SCC/nnz check: n_scc={n_scc}, nnz={adj.nnz}.")

    hops = shortest_path(adj, directed=True, unweighted=True)
    if not np.all(np.isfinite(hops)):
        raise AssertionError("Sioux Falls shortest-path hop matrix contains unreachable pairs.")

    # Compute zone-level BPR congestion vulnerability at reference flow v_ref = 8,500 veh
    node_bpr_sum = np.zeros(24, dtype=float)
    node_out_deg = np.zeros(24, dtype=float)
    v_ref = 8500.0
    for (u0, _), (cap, _, fft, b_par, p_par) in link_map.items():
        node_bpr_sum[u0] += fft * (1.0 + b_par * ((v_ref / cap) ** p_par))
        node_out_deg[u0] += 1.0
    node_bpr = node_bpr_sum / np.maximum(node_out_deg, 1.0)
    node_bpr_norm = (node_bpr - float(np.min(node_bpr))) / (float(np.max(node_bpr) - np.min(node_bpr)))

    return SiouxFallsPublicTopology(
        n_nodes=24,
        n_directed_links=76,
        n_undirected_corridors=38,
        node_coords_lonlat=lonlat,
        node_coords_norm=xy_norm,
        adjacency_csr=adj,
        capacity_csr=cap_csr,
        free_flow_time_csr=fft_csr,
        length_csr=len_csr,
        zone_hop_distances=hops,
        node_bpr_severity=node_bpr_norm,
    )


def build_sioux_falls_congestion_ssp() -> SiouxFallsSSPSpec:
    """Lift the 24-node, 76-link Sioux Falls network into a stochastic congestion-routing SSP.

    Each of the 24 intersections `u in 0..23` is lifted into a `9 x 11` local 2D operational
    approach-queue x congestion-regime grid (`2,376` intersection states), coupled across all
    38 bidirectional arterial corridors (`76` directed links) through sparse corridor boundary
    portal states (`N = 2,498` total states; `170` boundary/corridor portal states).

    3D bounded feature coordinates `xi(s) in [0, 1]^3`:
      - `(xi_0, xi_1)`: normalized Sioux Falls spatial coordinates `(norm_x(u), norm_y(u))`
        with zero-mean micro-approach offsets (`<= 0.012`) inside intersection `u` and linear
        milepost interpolation along arterial corridors `(u, v)`.
      - `xi_2`: operational congestion level `in [0.06, 0.94]`.
    """
    topo = get_sioux_falls_public_topology()
    xy_norm = topo.node_coords_norm

    n_a = 9
    n_c = 11
    corr_step = 0.086
    portal_c_tiers = (4, 5)

    coords_list: List[List[float]] = []
    zone_ids_list: List[int] = []
    is_portal_list: List[bool] = []
    is_corr_int_list: List[bool] = []
    zone_grid_idx: Dict[Tuple[int, int, int], int] = {}

    # 1. 24 Sioux Falls intersections x (9 x 11) local 2D approach-queue x congestion-regime grid
    for u in range(24):
        for a in range(n_a):
            ang = 2.0 * math.pi * (a / float(n_a))
            dx_loc = 0.012 * (a - 0.5 * (n_a - 1)) / (0.5 * (n_a - 1))
            dy_loc = 0.008 * math.sin(ang)
            for c in range(n_c):
                idx = len(coords_list)
                zone_grid_idx[(u, a, c)] = idx
                cong = 0.06 + 0.88 * (c / float(n_c - 1))
                coords_list.append([
                    float(np.clip(xy_norm[u, 0] + dx_loc, 0.0, 1.0)),
                    float(np.clip(xy_norm[u, 1] + dy_loc, 0.0, 1.0)),
                    cong,
                ])
                zone_ids_list.append(u)
                is_portal_list.append(a == n_a - 1 and c in portal_c_tiers)
                is_corr_int_list.append(False)

    adj_pairs = set()
    for u in range(24):
        for a in range(n_a):
            for c in range(n_c):
                i = zone_grid_idx[(u, a, c)]
                for da, dc in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                    na, nc = a + da, c + dc
                    if 0 <= na < n_a and 0 <= nc < n_c:
                        adj_pairs.add((i, zone_grid_idx[(u, na, nc)]))

    # 2. Sparse arterial corridor boundary portal chains across all 76 directed Sioux Falls links
    link_props = {
        (u1 - 1, v1 - 1): (float(cap), float(fft))
        for u1, v1, cap, _, fft, _, _ in SIOUX_FALLS_DIRECTED_LINKS
    }
    edge_link_meta: Dict[Tuple[int, int], Tuple[int, int, float, float]] = {}
    undir_corridors = sorted({(min(u0, v0), max(u0, v0)) for u0, v0 in link_props})
    if len(undir_corridors) != 38:
        raise AssertionError(f"Expected 38 undirected corridors, got {len(undir_corridors)}.")

    for u, v in undir_corridors:
        p_u0 = np.asarray(coords_list[zone_grid_idx[(u, n_a - 1, portal_c_tiers[0])]][:2], dtype=float)
        p_v0 = np.asarray(coords_list[zone_grid_idx[(v, n_a - 1, portal_c_tiers[0])]][:2], dtype=float)
        d_uv = float(np.linalg.norm(p_v0 - p_u0))
        n_mid = max(0, int(math.ceil(d_uv / corr_step)) - 1)
        mid_rows_by_tier: List[List[int]] = []
        for c_val in portal_c_tiers:
            s_u = zone_grid_idx[(u, n_a - 1, c_val)]
            s_v = zone_grid_idx[(v, n_a - 1, c_val)]
            xy_u_p = np.asarray(coords_list[s_u][:2], dtype=float)
            xy_v_p = np.asarray(coords_list[s_v][:2], dtype=float)
            cong_val = float(coords_list[s_u][2])
            chain = [s_u]
            tier_mids: List[int] = []
            for k in range(1, n_mid + 1):
                frac = k / float(n_mid + 1)
                pos_xy = (1.0 - frac) * xy_u_p + frac * xy_v_p
                idx = len(coords_list)
                coords_list.append([float(pos_xy[0]), float(pos_xy[1]), cong_val])
                zone_ids_list.append(u if frac <= 0.5 else v)
                is_portal_list.append(True)
                is_corr_int_list.append(True)
                chain.append(idx)
                tier_mids.append(idx)
            chain.append(s_v)
            mid_rows_by_tier.append(tier_mids)
            for x_i, y_i in zip(chain[:-1], chain[1:]):
                adj_pairs.add((x_i, y_i))
                adj_pairs.add((y_i, x_i))
                edge_link_meta[(x_i, y_i)] = (u, v, *link_props[(u, v)])
                edge_link_meta[(y_i, x_i)] = (v, u, *link_props[(v, u)])
        if n_mid >= 1:
            for s_lo, s_hi in zip(mid_rows_by_tier[0], mid_rows_by_tier[1]):
                adj_pairs.add((s_lo, s_hi))
                adj_pairs.add((s_hi, s_lo))

    xi = np.asarray(coords_list, dtype=float)
    N = int(len(xi))
    zones = np.asarray(zone_ids_list, dtype=np.int64)
    portals = np.asarray(is_portal_list, dtype=bool)
    corr_interior = np.asarray(is_corr_int_list, dtype=bool)
    if np.any(xi < 0.0) or np.any(xi > 1.0):
        raise AssertionError("All lifted coordinates xi(s) must lie in [0, 1]^3.")

    rows_s = list(range(N)) + [u for u, v in adj_pairs]
    cols_s = list(range(N)) + [v for u, v in adj_pairs]
    sup_bin = sp.csr_matrix((np.ones(len(rows_s), dtype=float), (rows_s, cols_s)), shape=(N, N))
    sup_bin.sum_duplicates()
    sup_bin.data[:] = 1.0
    sup_bin.sort_indices()

    h_ref = compute_support_reference_step(xi, sup_bin)
    coo = sup_bin.tocoo()
    off_mask = coo.row != coo.col
    step_lengths = np.linalg.norm(xi[coo.col[off_mask]] - xi[coo.row[off_mask]], axis=1)
    max_step = float(np.max(step_lengths))
    r_max_public = 1.04 * max_step
    max_deg = int(np.max(np.diff(sup_bin.indptr)))

    # 3. Smooth 3D RKHS traffic-drift field b*(xi) + link-specific BPR conductance bonus
    drift_centers = np.array([
        [xy_norm[9, 0], xy_norm[9, 1], 0.35],    # Downtown Sioux Falls (Node 10) inflow bias
        [0.50, 0.50, 0.10],                      # Exogenous arrival pressure at low backlog
        [0.50, 0.50, 0.90],                      # Signal green-phase queue dissipation at high backlog
        [xy_norm[19, 0], xy_norm[19, 1], 0.55],  # South I-229 corridor (Node 20) circulation
    ], dtype=float)
    K_dr, _ = _eval_normalized_kernel(xi, drift_centers, "rbf", 0.48, 0.25)
    W_dr = np.array([
        [0.08, 0.04, 0.03],
        [0.02, -0.02, 0.14],
        [-0.03, 0.02, -0.22],
        [0.05, -0.06, -0.04],
    ], dtype=float)
    b_field = K_dr @ W_dr

    all_caps = np.array([c for _, _, c, _, _, _, _ in SIOUX_FALLS_DIRECTED_LINKS], dtype=float)
    all_ffts = np.array([t for _, _, _, _, t, _, _ in SIOUX_FALLS_DIRECTED_LINKS], dtype=float)
    cap_med = float(np.median(all_caps))
    fft_med = float(np.median(all_ffts))

    w_self = math.exp(-1.75)
    p_rows: List[int] = []
    p_cols: List[int] = []
    p_vals: List[float] = []
    for i in range(N):
        a_ptr, b_ptr = sup_bin.indptr[i], sup_bin.indptr[i + 1]
        nbs = sup_bin.indices[a_ptr:b_ptr]
        wts: List[float] = []
        for j_raw in nbs:
            j = int(j_raw)
            if j == i:
                wts.append(w_self)
            else:
                dx = (xi[j] - xi[i]) / h_ref
                logit = float(np.dot(b_field[i], dx))
                if (i, j) in edge_link_meta:
                    _, _, cap_uv, fft_uv = edge_link_meta[(i, j)]
                    bpr_bonus = 0.007 * math.tanh(
                        math.log(cap_uv / cap_med) - 0.5 * math.log(fft_uv / fft_med)
                    )
                    logit += bpr_bonus
                wts.append(math.exp(logit))
        w_arr = np.asarray(wts, dtype=float)
        w_arr /= float(np.sum(w_arr))
        p_rows.extend([i] * len(nbs))
        p_cols.extend(nbs.tolist())
        p_vals.extend(w_arr.tolist())
    P_true = sp.csr_matrix((p_vals, (p_rows, p_cols)), shape=(N, N))
    P_true.sort_indices()

    # 4. Smooth BPR-inspired congestion holding cost q*(xi) in [q_min, q_max] = [0.04, 0.38]
    q_min, q_max = 0.04, 0.38
    q_mid = 0.5 * (q_min + q_max)
    node_weights = 0.085 * (topo.node_bpr_severity / float(np.sum(topo.node_bpr_severity)))
    zone_high_centers = np.column_stack([xy_norm[:, 0], xy_norm[:, 1], np.full(24, 0.90)])
    base_centers = np.array([
        [0.50, 0.50, 0.05],  # Uncongested free-flow regime (< q_mid)
        [0.50, 0.50, 0.95],  # Network-wide BPR saturation regime (> q_mid)
    ], dtype=float)
    cost_centers = np.vstack([base_centers, zone_high_centers])
    cost_alphas = np.concatenate([np.array([-0.140, 0.068], dtype=float), node_weights])
    K_q, _ = _eval_normalized_kernel(xi, cost_centers, "rbf", 0.40, 0.25)
    q_true = q_mid + (K_q @ cost_alphas)
    if float(np.min(q_true)) <= q_min or float(np.max(q_true)) >= q_max:
        raise AssertionError(f"q_true range [{q_true.min()}, {q_true.max()}] outside ({q_min}, {q_max}).")

    env = UnknownDiscreteKLEnv(
        name="SiouxFallsStochasticCongestionSSP",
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
    return SiouxFallsSSPSpec(
        topology=topo,
        env=env,
        true_support_csr=sup_bin,
        zone_ids=zones,
        congestion_levels=xi[:, 2].copy(),
        is_corridor_portal=portals,
        is_corridor_interior=corr_interior,
        n_approach_lanes=n_a,
        n_congestion_tiers=n_c,
        h_ref=h_ref,
        max_true_step=max_step,
        r_max_public=r_max_public,
        max_degree_bound=max_deg + 1,
    )


def verify_sioux_falls_ssp_contracts(spec: SiouxFallsSSPSpec) -> Dict[str, Any]:
    """Verify topology projection, strong connectivity, separator ratio, and honest RKHS witnesses."""
    env = spec.env
    sup = spec.true_support_csr
    topo = spec.topology

    n_scc, _ = connected_components(sup, directed=True, connection="strong")
    if n_scc != 1:
        raise AssertionError(f"Lifted Sioux Falls SSP has {n_scc} SCCs; expected 1.")

    coo = sup.tocoo()
    cross_links = {
        (int(spec.zone_ids[u]), int(spec.zone_ids[v]))
        for u, v in zip(coo.row, coo.col)
        if spec.zone_ids[u] != spec.zone_ids[v]
    }
    expected_links = {(u1 - 1, v1 - 1) for u1, v1, _, _, _, _, _ in SIOUX_FALLS_DIRECTED_LINKS}
    if cross_links != expected_links or len(cross_links) != 76:
        raise AssertionError("Cross-zone quotient transitions do not match the exact 76 Sioux Falls links.")

    cand_rad = build_local_radius_support_csr(env.coords, spec.r_max_public)
    missed_true_edges = int((sup - sup.multiply(cand_rad)).nnz)
    if missed_true_edges != 0:
        raise AssertionError(f"Public radius {spec.r_max_public} missed {missed_true_edges} true edges.")

    # Ground-truth spectral portal decomposition separator check
    dec_true = discover_spectral_portals_from_trajectories(
        env.P_true * 240000.0, max_rooms=12, min_room_size=max(20, env.n_states // 35)
    )
    gamma_size = int(len(dec_true.gamma_nodes))
    sep_ratio = float(gamma_size / float(env.n_states))

    # Exact declared Option-B 3D finite-feature cost & transition witnesses on ground-truth support
    cost_basis = build_spatial_kriging_basis(
        env.coords, n_landmarks=180, kernel_kind="rbf", lengthscale=0.40, c0_sq=0.25
    )
    cost_witness = verify_finite_feature_cost_contract(
        env.q_true, 0.5 * (env.q_min + env.q_max),
        cost_basis.Psi, cost_basis.nystrom_tail_sd, 0.50, 0.0,
    )
    drift_basis = build_spatial_kriging_basis(
        env.coords, n_landmarks=16, kernel_kind="rbf", lengthscale=0.48, c0_sq=0.25
    )
    edge_tbl = build_transition_edge_features(
        sup, env.coords, drift_basis.Psi, h_med=spec.h_ref, self_base_logit=-1.75
    )
    trans_witness = verify_finite_feature_transition_contract(
        env.P_true, sup, edge_tbl, 1.30, 0.028, 0.40, 0.50
    )

    if not cost_witness["passed"]:
        raise AssertionError(f"Sioux Falls cost witness failed: {cost_witness}")
    if not trans_witness["passed"]:
        raise AssertionError(f"Sioux Falls transition witness failed: {trans_witness}")

    return sanitize_for_json({
        "n_physical_nodes": topo.n_nodes,
        "n_physical_directed_links": topo.n_directed_links,
        "n_physical_corridors": topo.n_undirected_corridors,
        "quotient_projection_exact_76_links": True,
        "n_states": int(env.n_states),
        "n_corridor_portal_states": int(np.sum(spec.is_corridor_portal)),
        "corridor_portal_fraction": float(np.mean(spec.is_corridor_portal)),
        "true_directed_edges": int(sup.nnz),
        "radius_candidate_edges": int(cand_rad.nnz),
        "missed_true_edges_in_radius": missed_true_edges,
        "h_ref": float(spec.h_ref),
        "max_true_step": float(spec.max_true_step),
        "r_max_public": float(spec.r_max_public),
        "true_spectral_separator": {
            "n_rooms": int(len(dec_true.room_nodes)),
            "n_portals": int(len(dec_true.portal_nodes_loc)),
            "gamma_size": gamma_size,
            "separator_ratio": sep_ratio,
            "mean_cluster_conductance": float(dec_true.mean_cluster_conductance),
        },
        "ground_truth_cost_witness": cost_witness,
        "ground_truth_transition_witness": trans_witness,
    })


def sample_sioux_falls_od_queries(
    spec: SiouxFallsSSPSpec,
    n_queries: int,
    seed: int,
    *,
    min_zone_hops: int = 3,
    goal_radius_nodes: int = 8,
) -> Tuple[List[Tuple[int, np.ndarray]], List[Dict[str, Any]]]:
    """Sample distinct cross-city Origin-Destination routing queries (`zone_hops >= min_zone_hops`)."""
    env = spec.env
    rng = np.random.default_rng(seed)
    zones = spec.zone_ids
    non_portal = ~spec.is_corridor_portal
    hops = spec.topology.zone_hop_distances
    adj_undir = ((env.P_true + env.P_true.T) > 0).tocsr()

    od_candidates = [
        (u_o, u_d)
        for u_o in range(24)
        for u_d in range(24)
        if u_o != u_d and float(hops[u_o, u_d]) >= float(min_zone_hops)
    ]
    perm = rng.permutation(len(od_candidates))

    tasks: List[Tuple[int, np.ndarray]] = []
    meta_list: List[Dict[str, Any]] = []
    cursor = 0
    attempts = 0
    while len(tasks) < n_queries and attempts < n_queries * 80:
        attempts += 1
        u_o, u_d = od_candidates[int(perm[cursor % len(perm)])]
        cursor += 1
        # Origin starts in moderate-to-congested interior queue states; goal clears queue in destination zone
        cand_o = np.flatnonzero((zones == u_o) & non_portal & (spec.congestion_levels >= 0.35))
        if len(cand_o) == 0:
            cand_o = np.flatnonzero((zones == u_o) & non_portal)
        cand_d_low = np.flatnonzero((zones == u_d) & non_portal & (spec.congestion_levels <= 0.45))
        cand_d_all = np.flatnonzero((zones == u_d) & non_portal)
        if len(cand_o) == 0 or len(cand_d_all) < goal_radius_nodes:
            continue

        s0 = int(rng.choice(cand_o))
        g_anchor = int(rng.choice(cand_d_low if len(cand_d_low) > 0 else cand_d_all))
        dists = shortest_path(adj_undir, directed=False, unweighted=True, indices=g_anchor)
        elig = np.flatnonzero((zones == u_d) & non_portal & np.isfinite(dists))
        if len(elig) < goal_radius_nodes:
            continue
        goal_nodes = elig[np.argsort(dists[elig], kind="mergesort")[:goal_radius_nodes]]
        if s0 in goal_nodes:
            continue
        gm = np.zeros(env.n_states, dtype=bool)
        gm[goal_nodes] = True
        tasks.append((s0, gm))
        meta_list.append({
            "query_index": len(tasks) - 1,
            "origin_node_1based": int(u_o + 1),
            "dest_node_1based": int(u_d + 1),
            "arterial_hops": int(round(float(hops[u_o, u_d]))),
            "s0": int(s0),
            "n_goal_states": int(len(goal_nodes)),
        })

    if len(tasks) != n_queries:
        raise RuntimeError(f"Could only sample {len(tasks)}/{n_queries} Sioux Falls OD queries.")
    return tasks, meta_list


def _same_policy_attribution_summary(records: Sequence[Dict[str, Any]]) -> Dict[str, Any]:
    """Compute paired same-policy upper-bound tightening (`U_tabular_row -> U_struct_row -> U_global`)."""
    endpoints = [
        tuple(finite_or_none(r.get(key)) for key in ("U_tabular_row", "U_struct_row", "U_global"))
        for r in records
    ]
    finite_tab = [tab for tab, _, _ in endpoints if tab is not None]
    struct_global = [(struct, glob) for _, struct, glob in endpoints if struct is not None and glob is not None]
    row_gains = [tab - struct for tab, struct, _ in endpoints if tab is not None and struct is not None]
    total_gains = [tab - glob for tab, _, glob in endpoints if tab is not None and glob is not None]
    occupancy_gains = [struct - glob for struct, glob in struct_global]

    def _mean(values: Sequence[float]) -> Optional[float]:
        return float(np.mean(values)) if values else None

    mean_occ = _mean(occupancy_gains)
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
        "mean_U_tabular_row": _mean(finite_tab),
        "mean_U_struct_row": _mean([struct for struct, _ in struct_global]),
        "mean_U_global": _mean([glob for _, glob in struct_global]),
        "mean_abs_reduction": mean_occ,
        "mean_pct_reduction": (
            _mean([100.0 * (struct - glob) / struct for struct, glob in struct_global])
            if struct_global and all(struct != 0.0 for struct, _ in struct_global) else None
        ),
        "mean_row_tightening_gain": _mean(row_gains),
        "mean_global_occupancy_coupling_gain": mean_occ,
        "mean_total_upper_gain": _mean(total_gains),
    }


def _evaluate_single_planner_arm(arm_job: Dict[str, Any]) -> Tuple[str, Dict[str, Any]]:
    """Run one `KrigingGreenSPQLPlanner` regime (`PQ` + `FS`) and post-seal zero-slack oracle."""
    enforce_single_thread_env(force=True)
    m_key = str(arm_job["m_key"])
    reg_name = str(arm_job["reg_name"])
    env: UnknownDiscreteKLEnv = arm_job["env"]
    sup_true: sp.csr_matrix = arm_job["sup_true"]
    ds_in = arm_job["ds_in"]
    coords_in = arm_job["coords_in"]
    sup_in = arm_job["sup_in"]
    r_in = arm_job["r_in"]
    split_in = arm_job["split_in"]
    tasks = arm_job["tasks"]
    delta = float(arm_job["delta"])
    eps_tol = float(arm_job["eps_tol"])
    max_degree_bound = int(arm_job["max_degree_bound"])
    v_star_cache = dict(arm_job["v_star_cache"])

    pl = KrigingGreenSPQLPlanner(
        ds_in,
        regime=reg_name,
        coords=coords_in,
        known_support_csr=sup_in,
        r_max=r_in,
        split_dataset=split_in,
        delta=delta,
        eps_tol=eps_tol,
        max_rooms=12,
        max_degree_bound=max_degree_bound,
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
    gamma_sz = int(len(pl.dec.gamma_nodes))
    out = {
        "regime": reg_name,
        "display_label": METHOD_DISPLAY_LABELS[m_key],
        "offline_init_ms": float(pl.offline_init_ms),
        "empirical_separator": {
            "n_rooms": int(len(pl.dec.room_nodes)),
            "n_portals": int(len(pl.dec.portal_nodes_loc)),
            "gamma_size": gamma_sz,
            "separator_ratio": float(gamma_sz / float(env.n_states)),
            "mean_cluster_conductance": float(pl.dec.mean_cluster_conductance),
        },
        "cost_gof_passed": bool(pl.cost_cert.gof_passed) if pl.cost_cert is not None else None,
        "cost_gof_fallback": bool(pl.cost_cert.gof_fallback_triggered) if pl.cost_cert is not None else False,
        "trans_gof_passed": bool(pl.trans_cert.gof_passed) if pl.trans_cert is not None else None,
        "trans_gof_fallback": bool(pl.trans_cert.gof_fallback_triggered) if pl.trans_cert is not None else False,
        "post_seal_witnesses": witnesses,
        "coarse_spql": {
            "mode_label": "PQ",
            "summary": summarize_verified_task_records(coarse_recs),
            "same_policy_attribution": _same_policy_attribution_summary(coarse_recs),
            "tasks": coarse_recs,
        },
        "full_res": {
            "mode_label": "FS",
            "summary": summarize_verified_task_records(full_recs),
            "same_policy_attribution": _same_policy_attribution_summary(full_recs),
            "tasks": full_recs,
        },
    }
    return m_key, out


def _evaluate_sioux_logging_seed(job: Dict[str, Any]) -> Dict[str, Any]:
    """Evaluate all 6 ambiguity-hierarchy methods on one independent trajectory logging seed."""
    enforce_single_thread_env(force=True)
    t_seed = time.perf_counter()
    seed = int(job["seed"])
    steps = int(job["steps"])
    n_queries = int(job["n_queries"])
    goal_radius_nodes = int(job["goal_radius_nodes"])
    delta = float(job["delta"])
    eps_tol = float(job["eps_tol"])
    arm_workers = max(1, int(job.get("arm_workers", 1)))

    spec = build_sioux_falls_congestion_ssp()
    env = spec.env
    sup_true = spec.true_support_csr
    r_max = spec.r_max_public

    split_50 = _collect_passive_splits(
        env, total_steps=steps, prefix_fracs=(0.50,), episode_len=90, seed=seed + 400
    )[0]
    split_50.verify()
    ds_full = split_50.full_dataset

    tasks, od_meta = sample_sioux_falls_od_queries(
        spec, n_queries=n_queries, seed=seed + 800, min_zone_hops=3, goal_radius_nodes=goal_radius_nodes
    )

    # Pre-certify true V*(s0) intervals once so parallel planner arms share identical baseline cache
    v_star_cache: Dict[int, Tuple[Any, Any]] = {}
    for t_idx, (_, gm) in enumerate(tasks):
        _, v_vec = env.true_desirability_and_value(gm, 0.0)
        if not np.all(np.isfinite(v_vec)):
            raise AssertionError(f"Non-finite V* encountered on Sioux Falls seed={seed} query={t_idx}.")

    methods_out: Dict[str, Any] = {}
    methods_out[PLUGIN_CE] = evaluate_plugin_ce_baseline(
        env, sup_true, ds_full, tasks, v_star_cache=v_star_cache
    )
    methods_out[ROWKL_OPTION_A] = evaluate_option_a_row_kl_baseline(
        env,
        sup_true,
        ds_full,
        tasks,
        delta=delta,
        max_degree_bound=spec.max_degree_bound,
        max_rooms=12,
        v_star_cache=v_star_cache,
    )

    arm_specs = [
        (TABULAR_KNOWN, "regime_0_tabular_multistep_known", ds_full, None, sup_true, None, None),
        (TABULAR_RADIUS, "regime_0_tabular_multistep_radius", ds_full, env.coords, None, r_max, None),
        (TRACK2B_RADIUS, "regime_b2_track2b", split_50.inference_dataset, env.coords, None, r_max, split_50),
        (TRACK2A_KNOWN, "regime_b2_track2a", ds_full, env.coords, sup_true, None, None),
    ]
    arm_jobs = [
        {
            "m_key": m_key,
            "reg_name": reg_name,
            "env": env,
            "sup_true": sup_true,
            "ds_in": ds_in,
            "coords_in": coords_in,
            "sup_in": sup_in,
            "r_in": r_in,
            "split_in": split_in,
            "tasks": tasks,
            "delta": delta,
            "eps_tol": eps_tol,
            "max_degree_bound": spec.max_degree_bound,
            "v_star_cache": v_star_cache,
        }
        for m_key, reg_name, ds_in, coords_in, sup_in, r_in, split_in in arm_specs
    ]

    eff_arm_workers = min(arm_workers, len(arm_jobs))
    if eff_arm_workers == 1:
        arm_pairs = [_evaluate_single_planner_arm(aj) for aj in arm_jobs]
    else:
        with ProcessPoolExecutor(max_workers=eff_arm_workers) as ex:
            arm_pairs = list(ex.map(_evaluate_single_planner_arm, arm_jobs))
    for m_key, arm_res in arm_pairs:
        methods_out[m_key] = arm_res

    w_2a_pq = [r["W"] for r in methods_out[TRACK2A_KNOWN]["coarse_spql"]["tasks"]]
    w_2a_fs = [r["W"] for r in methods_out[TRACK2A_KNOWN]["full_res"]["tasks"]]
    w_tk_pq = [r["W"] for r in methods_out[TABULAR_KNOWN]["coarse_spql"]["tasks"]]
    w_tk_fs = [r["W"] for r in methods_out[TABULAR_KNOWN]["full_res"]["tasks"]]
    w_2b_pq = [r["W"] for r in methods_out[TRACK2B_RADIUS]["coarse_spql"]["tasks"]]
    w_2b_fs = [r["W"] for r in methods_out[TRACK2B_RADIUS]["full_res"]["tasks"]]
    w_tr_pq = [r["W"] for r in methods_out[TABULAR_RADIUS]["coarse_spql"]["tasks"]]
    w_tr_fs = [r["W"] for r in methods_out[TABULAR_RADIUS]["full_res"]["tasks"]]
    w_oa = [r["W"] for r in methods_out[ROWKL_OPTION_A]["tasks"]]

    emp_sep = methods_out[TRACK2A_KNOWN]["empirical_separator"]
    return {
        "seed": seed,
        "domain": "SiouxFallsStochasticCongestionSSP",
        "n_states": int(env.n_states),
        "n_physical_nodes": 24,
        "n_physical_directed_links": 76,
        "steps": steps,
        "n_queries": len(tasks),
        "od_queries": od_meta,
        "full_dataset_sha256": _dataset_sha256(ds_full),
        "empirical_separator": emp_sep,
        "ratios": {
            "kg_known_over_tabular_known_pq": exact_width_ratio(w_2a_pq, w_tk_pq),
            "kg_known_over_tabular_known_fs": exact_width_ratio(w_2a_fs, w_tk_fs),
            "kg_known_pq_over_rowkl_rdp": exact_width_ratio(w_2a_pq, w_oa),
            "kg_known_fs_over_rowkl_rdp": exact_width_ratio(w_2a_fs, w_oa),
            "kg_radius_over_tabular_radius_pq": exact_width_ratio(w_2b_pq, w_tr_pq),
            "kg_radius_over_tabular_radius_fs": exact_width_ratio(w_2b_fs, w_tr_fs),
            "kg_radius_over_tabular_known_pq": exact_width_ratio(w_2b_pq, w_tk_pq),
            "kg_radius_over_tabular_known_fs": exact_width_ratio(w_2b_fs, w_tk_fs),
        },
        "methods": methods_out,
        "wall_clock_s": float(time.perf_counter() - t_seed),
    }


def _summarize_structural_witnesses(
    seed_results: Sequence[Dict[str, Any]], method: str,
) -> Dict[str, Any]:
    witnesses = [sr["methods"][method].get("post_seal_witnesses") or {} for sr in seed_results]

    def available_contracts(key: str) -> List[Dict[str, Any]]:
        return [
            entry for witness in witnesses
            if isinstance(entry := witness.get(key), dict) and entry
            and entry.get("available") is not False and entry.get("status") != UNAVAILABLE
        ]

    def values(entries: Sequence[Dict[str, Any]], key: str) -> List[float]:
        return [float(value) for entry in entries if (value := entry.get(key)) is not None]

    costs = available_contracts("cost_contract")
    transitions = available_contracts("transition_contract")
    edge_counts = values(transitions, "n_checked_edges")
    return {
        "n_seeds": len(seed_results),
        "cost_passed_count": sum(c.get("passed") is True for c in costs),
        "trans_passed_count": sum(t.get("passed") is True for t in transitions),
        "max_cost_w_norm_hi": max(values(costs, "w_norm_hi"), default=None),
        "B_q": next(iter(values(costs, "B_q")), None),
        "max_cost_abs_residual_hi": max(values(costs, "max_abs_residual_hi"), default=None),
        "max_cost_tail_ratio": max(values(costs, "max_tail_ratio"), default=None),
        "max_trans_whitened_norm_hi": max(values(transitions, "whitened_norm_hi"), default=None),
        "B_theta": next(iter(values(transitions, "B_theta")), None),
        "max_trans_abs_logit_residual_hi": max(values(transitions, "max_abs_logit_residual_hi"), default=None),
        "eps_logit_inf": next(iter(values(transitions, "eps_logit_inf")), None),
        "mean_checked_edges": float(np.mean(edge_counts)) if edge_counts else None,
    }


def run_exp9_sioux_falls_network(
    *,
    smoke: bool = False,
    max_workers: int = 4,
    output_dir: Optional[Path] = None,
    seeds: Optional[Sequence[int]] = None,
    seed_offset: int = 0,
) -> Dict[str, Any]:
    """Run Experiment 9 (Stochastic Sioux Falls Congestion-Routing SSP)."""
    enforce_single_thread_env(force=True)
    t0 = time.perf_counter()
    pre_manifest = verify_frozen_packages_untouched()

    spec = build_sioux_falls_congestion_ssp()
    static_contracts = verify_sioux_falls_ssp_contracts(spec)

    if seeds is not None:
        eff_seeds = tuple(int(s) + int(seed_offset) for s in seeds)
    elif smoke:
        eff_seeds = (int(DEFAULT_LOGGING_SEEDS[0]) + int(seed_offset),)
    else:
        eff_seeds = tuple(int(s) + int(seed_offset) for s in DEFAULT_LOGGING_SEEDS)

    steps = 36000 if smoke else 240000
    n_queries = 4 if smoke else 16
    goal_radius_nodes = 8
    workers = max(1, int(max_workers))

    if not eff_seeds:
        raise ValueError("Experiment 9 requires at least one logging seed")
    seed_workers = min(workers, len(eff_seeds))
    arm_workers = max(1, workers // seed_workers) if len(eff_seeds) == 1 else 1

    jobs = [
        {
            "seed": sd,
            "steps": steps,
            "n_queries": n_queries,
            "goal_radius_nodes": goal_radius_nodes,
            "delta": 0.05,
            "eps_tol": 0.15,
            "arm_workers": arm_workers,
        }
        for sd in eff_seeds
    ]

    if seed_workers == 1:
        seed_results = [_evaluate_sioux_logging_seed(j) for j in jobs]
    else:
        with ProcessPoolExecutor(max_workers=seed_workers) as ex:
            seed_results = list(ex.map(_evaluate_sioux_logging_seed, jobs))
    seed_results.sort(key=lambda d: d["seed"])

    total_viols = 0
    total_undecided = 0
    total_passes = 0

    ce_tasks = [t for sr in seed_results for t in sr["methods"][PLUGIN_CE]["tasks"]]
    ce_sum = summarize_plugin_ce_records(ce_tasks)
    total_undecided += ce_sum["undecided_checks"]

    oa_tasks = [t for sr in seed_results for t in sr["methods"][ROWKL_OPTION_A]["tasks"]]
    oa_sum = summarize_verified_task_records(oa_tasks)
    total_viols += oa_sum["zero_slack_violations"]
    total_undecided += oa_sum["undecided_checks"]
    total_passes += oa_sum["oracle_pass_count"]

    pooled_methods: Dict[str, Any] = {
        PLUGIN_CE: {
            "display_label": METHOD_DISPLAY_LABELS[PLUGIN_CE],
            "mean_offline_init_ms": float(np.mean([sr["methods"][PLUGIN_CE]["offline_init_ms"] for sr in seed_results])),
            **ce_sum,
        },
        ROWKL_OPTION_A: {
            "display_label": METHOD_DISPLAY_LABELS[ROWKL_OPTION_A],
            "mean_offline_init_ms": float(np.mean([sr["methods"][ROWKL_OPTION_A]["offline_init_ms"] for sr in seed_results])),
            "summary": oa_sum,
        },
    }

    witness_summary: Dict[str, Any] = {}
    for m_key in (TABULAR_KNOWN, TABULAR_RADIUS, TRACK2B_RADIUS, TRACK2A_KNOWN):
        all_pq = [t for sr in seed_results for t in sr["methods"][m_key]["coarse_spql"]["tasks"]]
        all_fs = [t for sr in seed_results for t in sr["methods"][m_key]["full_res"]["tasks"]]
        pq_s = summarize_verified_task_records(all_pq)
        fs_s = summarize_verified_task_records(all_fs)
        total_viols += pq_s["zero_slack_violations"] + fs_s["zero_slack_violations"]
        total_undecided += pq_s["undecided_checks"] + fs_s["undecided_checks"]
        total_passes += pq_s["oracle_pass_count"] + fs_s["oracle_pass_count"]

        w_cost_pass = None
        w_trans_pass = None
        if m_key in (TRACK2A_KNOWN, TRACK2B_RADIUS):
            witnesses = _summarize_structural_witnesses(seed_results, m_key)
            witness_summary[m_key] = witnesses
            w_cost_pass = witnesses["cost_passed_count"]
            w_trans_pass = witnesses["trans_passed_count"]

        pooled_methods[m_key] = {
            "display_label": METHOD_DISPLAY_LABELS[m_key],
            "mean_offline_init_ms": float(np.mean([sr["methods"][m_key]["offline_init_ms"] for sr in seed_results])),
            "cost_gof_fallback_seeds": sum(1 for sr in seed_results if sr["methods"][m_key]["cost_gof_fallback"]),
            "trans_gof_fallback_seeds": sum(1 for sr in seed_results if sr["methods"][m_key]["trans_gof_fallback"]),
            "post_seal_cost_witness_passed_seeds": w_cost_pass,
            "post_seal_trans_witness_passed_seeds": w_trans_pass,
            "coarse_spql": pq_s,
            "coarse_same_policy_attribution": _same_policy_attribution_summary(all_pq),
            "full_res": fs_s,
            "full_same_policy_attribution": _same_policy_attribution_summary(all_fs),
        }

    w_2a_pq = [t["W"] for sr in seed_results for t in sr["methods"][TRACK2A_KNOWN]["coarse_spql"]["tasks"]]
    w_2a_fs = [t["W"] for sr in seed_results for t in sr["methods"][TRACK2A_KNOWN]["full_res"]["tasks"]]
    w_tk_pq = [t["W"] for sr in seed_results for t in sr["methods"][TABULAR_KNOWN]["coarse_spql"]["tasks"]]
    w_tk_fs = [t["W"] for sr in seed_results for t in sr["methods"][TABULAR_KNOWN]["full_res"]["tasks"]]
    w_2b_pq = [t["W"] for sr in seed_results for t in sr["methods"][TRACK2B_RADIUS]["coarse_spql"]["tasks"]]
    w_2b_fs = [t["W"] for sr in seed_results for t in sr["methods"][TRACK2B_RADIUS]["full_res"]["tasks"]]
    w_tr_pq = [t["W"] for sr in seed_results for t in sr["methods"][TABULAR_RADIUS]["coarse_spql"]["tasks"]]
    w_tr_fs = [t["W"] for sr in seed_results for t in sr["methods"][TABULAR_RADIUS]["full_res"]["tasks"]]
    w_oa = [t["W"] for t in oa_tasks]

    pooled_ratios = {
        "kg_known_over_tabular_known_pq": exact_width_ratio(w_2a_pq, w_tk_pq),
        "kg_known_over_tabular_known_fs": exact_width_ratio(w_2a_fs, w_tk_fs),
        "kg_known_pq_over_rowkl_rdp": exact_width_ratio(w_2a_pq, w_oa),
        "kg_known_fs_over_rowkl_rdp": exact_width_ratio(w_2a_fs, w_oa),
        "kg_radius_over_tabular_radius_pq": exact_width_ratio(w_2b_pq, w_tr_pq),
        "kg_radius_over_tabular_radius_fs": exact_width_ratio(w_2b_fs, w_tr_fs),
        "kg_radius_over_tabular_known_pq": exact_width_ratio(w_2b_pq, w_tk_pq),
        "kg_radius_over_tabular_known_fs": exact_width_ratio(w_2b_fs, w_tk_fs),
    }

    post_manifest = verify_frozen_packages_untouched()
    if pre_manifest["option_b_source_sha256"] != post_manifest["option_b_source_sha256"]:
        raise RuntimeError("Frozen Option B source digests changed during Experiment 9!")

    mean_emp_sep_ratio = float(np.mean([sr["empirical_separator"]["separator_ratio"] for sr in seed_results]))
    mean_emp_gamma = float(np.mean([sr["empirical_separator"]["gamma_size"] for sr in seed_results]))

    all_witnesses_passed = all(
        w["cost_passed_count"] == w["trans_passed_count"] == w["n_seeds"]
        for w in witness_summary.values()
    )
    all_verified = total_viols == 0 and total_undecided == 0 and all_witnesses_passed
    summary = sanitize_for_json({
        "experiment": "exp9_sioux_falls_network",
        "domain": "Stochastic Sioux Falls Urban Arterial Congestion-Routing SSP (LeBlanc et al. 1975)",
        "smoke": bool(smoke),
        "mode": "smoke" if smoke else "full",
        "seeds": list(eff_seeds),
        "n_states": int(spec.env.n_states),
        "sioux_falls_contracts": static_contracts,
        "mean_empirical_gamma_size": mean_emp_gamma,
        "mean_empirical_separator_ratio": mean_emp_sep_ratio,
        "steps_per_seed": steps,
        "queries_per_seed": n_queries,
        "total_queries": len(eff_seeds) * n_queries,
        "oracle_pass_count": total_passes,
        "zero_slack_violations": total_viols,
        "undecided_checks": total_undecided,
        "all_witnesses_passed": all_witnesses_passed,
        "all_verified": all_verified,
        "witness_summary": witness_summary,
        "pooled_ratios": pooled_ratios,
        "pooled_methods": pooled_methods,
        "per_seed": seed_results,
        "frozen_immutability_check": post_manifest,
        "wall_clock_s": float(time.perf_counter() - t0),
    })

    if output_dir is not None:
        out_p = Path(output_dir)
        json_path = out_p / "exp9_sioux_falls_network.json"
        md_path = out_p / "exp9_sioux_falls_network.md"
        json_sha = write_strict_json(json_path, summary)
        md_sha = write_text_atomic(md_path, format_exp9_markdown(summary))
        manifest = sanitize_for_json({
            "experiment": "exp9_sioux_falls_network",
            "status": "PASS" if all_verified else "FAIL_OR_UNDECIDED",
            "zero_slack_violations": total_viols,
            "undecided_checks": total_undecided,
            "all_witnesses_passed": all_witnesses_passed,
            "all_verified": all_verified,
            "generated_files_sha256": {
                json_path.name: json_sha,
                md_path.name: md_sha,
            },
            "exp9_source_sha256": sha256_file(Path(__file__).resolve()),
        })
        write_strict_json(out_p / "sha256_manifest.json", manifest)

    return summary


def format_exp9_markdown(summary: Dict[str, Any]) -> str:
    """Render clean Markdown summary report for Experiment 9 (`Sioux Falls Congestion-Routing SSP`)."""
    pm = summary["pooled_methods"]
    pr = summary["pooled_ratios"]
    sc = summary["sioux_falls_contracts"]
    ws = summary["witness_summary"]
    ce = pm[PLUGIN_CE]
    oa = pm[ROWKL_OPTION_A]["summary"]
    sep_t = sc["true_spectral_separator"]

    lines = [
        "# Experiment 9 — Stochastic Sioux Falls Congestion-Routing SSP (`Public OR Topology`)",
        "",
        f"- **Mode**: `{summary['mode']}` | **Canonical Topology**: `{sc['n_physical_nodes']}` nodes, `{sc['n_physical_directed_links']}` directed links (`{sc['n_physical_corridors']}` bidirectional corridors, exact 76-link quotient = `{sc['quotient_projection_exact_76_links']}`)",
        f"- **Lifted State Space**: `N = {summary['n_states']:,}` states (`{sc['n_corridor_portal_states']}` corridor boundary portals = `{_fmt(sc['corridor_portal_fraction'], 2, scale=100, suffix='%')}`; spectral vertex separator `|Gamma| = {sep_t['gamma_size']}`, **`|Gamma| / N = {_fmt(sep_t['separator_ratio'], 4)}`**; empirical `|Gamma| / N = {_fmt(summary['mean_empirical_separator_ratio'], 4)}`)",
        f"- **Logging Protocol**: seeds `{summary['seeds']}` x `{summary['steps_per_seed']:,}` transitions/seed | **`{summary['total_queries']}`** cross-city O-D queries (`mean V* = {_fmt(oa['mean_V_star'], 3)}`)",
        f"- **Zero-Slack Oracle**: **`{summary['zero_slack_violations']}`** violations, **`{summary['undecided_checks']}`** undecided (`{summary['oracle_pass_count']}` checks passed) | Wall-clock `{_fmt(summary['wall_clock_s'], 2, suffix='s')}`",
        f"- **Verification** {'PASS' if summary['all_verified'] else 'FAIL_OR_UNDECIDED'} | All structural witnesses passed = `{summary['all_witnesses_passed']}`",
        f"- **Key Width Ratios**: `KG-Known (PQ) / Tabular-RDP (known, PQ)` = **`{_fmt(pr['kg_known_over_tabular_known_pq'])}`** | `KG-Known (PQ) / Row-KL RDP (2-rd)` = **`{_fmt(pr['kg_known_pq_over_rowkl_rdp'])}`** | `KG-Radius (PQ) / Tabular-RDP (radius, PQ)` = **`{_fmt(pr['kg_radius_over_tabular_radius_pq'])}`**",
        "",
        "## Ambiguity & Coarsening Hierarchy",
        "",
        "| Method | Planner | Mean `L` | Mean `J` (`Regret`) | Mean `U` (`U_glob`) | Mean `W` | Init (ms) | Query (ms) | Viols |",
        "| :--- | :---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |",
        f"| `{METHOD_DISPLAY_LABELS[PLUGIN_CE]}` *(uncertified)* | FS | — | {_fmt(ce['mean_J'], 3)} ({_fmt(ce['mean_regret'], 3)}) | — | — | {_fmt(ce['mean_offline_init_ms'], 1)} | {_fmt(ce['mean_single_query_ms'], 1)} | — |",
        f"| `{METHOD_DISPLAY_LABELS[ROWKL_OPTION_A]}` *(s-rect)* | FS | {_fmt(oa['mean_L'], 3)} | {_fmt(oa['mean_J'], 3)} ({_fmt(oa['mean_regret'], 3)}) | {_fmt(oa['mean_U'], 3)} (—) | {_fmt(oa['mean_W'], 3)} | {_fmt(pm[ROWKL_OPTION_A]['mean_offline_init_ms'], 1)} | {_fmt(oa['mean_single_query_ms'], 1)} | {oa['zero_slack_violations']} |",
    ]
    for m_key in (TABULAR_KNOWN, TABULAR_RADIUS, TRACK2B_RADIUS, TRACK2A_KNOWN):
        mp = pm[m_key]
        lbl = METHOD_DISPLAY_LABELS[m_key]
        for mode_lbl, mk in (("PQ", "coarse_spql"), ("FS", "full_res")):
            ms = mp[mk]
            lines.append(
                f"| `{lbl}` | {mode_lbl} | {_fmt(ms['mean_L'], 3)} | {_fmt(ms['mean_J'], 3)} ({_fmt(ms['mean_regret'], 3)}) | "
                f"{_fmt(ms['mean_U'], 3)} ({_fmt(ms['mean_U_global'], 3)}) | **{_fmt(ms['mean_W'], 3)}** | {_fmt(mp['mean_offline_init_ms'], 1)} | "
                f"{_fmt(ms['mean_single_query_ms'], 1)} | {ms['zero_slack_violations']} |"
            )

    lines.extend([
        "",
        "## Honest Post-Seal Finite-Feature Structural Witnesses",
        "",
        "| Method | Cost `||w*||_2 <= B_q` | Max Cost Residual | Trans `||theta*||_{Lambda_0} <= B_theta` | Max Logit Residual `<= eps_logit` | Checked Edges | Status |",
        "| :--- | ---: | ---: | ---: | ---: | ---: | :---: |",
    ])
    for m_key in (TRACK2B_RADIUS, TRACK2A_KNOWN):
        w = ws[m_key]
        ok = (w["cost_passed_count"] == w["n_seeds"]) and (w["trans_passed_count"] == w["n_seeds"])
        lines.append(
            f"| `{METHOD_DISPLAY_LABELS[m_key]}` | `{_fmt(w['max_cost_w_norm_hi'], 4)} <= {_fmt(w['B_q'], 2)}` | "
            f"`{_fmt(w['max_cost_abs_residual_hi'], 6)}` | "
            f"`{_fmt(w['max_trans_whitened_norm_hi'], 4)} <= {_fmt(w['B_theta'], 2)}` | "
            f"`{_fmt(w['max_trans_abs_logit_residual_hi'], 6)} <= {_fmt(w['eps_logit_inf'], 3)}` | "
            f"`{_fmt(w['mean_checked_edges'], 0, grouping=True)}` | {'PASS' if ok else 'FAIL'} |"
        )

    lines.extend([
        "",
        "## Same-Policy Upper-Bound Attribution (`U_tabular_row -> U_struct_row -> U_global`)",
        "",
        "| Method | Planner | Queries | Tabular Finite / +∞ | Struct->Global Pairs | Mean `U_struct_row` | Mean `U_global` | Mean Occupancy Gain (%) |",
        "| :--- | :---: | ---: | ---: | ---: | ---: | ---: | ---: |",
    ])
    for m_key in (TRACK2B_RADIUS, TRACK2A_KNOWN):
        mp = pm[m_key]
        lbl = METHOD_DISPLAY_LABELS[m_key]
        for mode_lbl, ak in (("PQ", "coarse_same_policy_attribution"), ("FS", "full_same_policy_attribution")):
            at = mp[ak]
            lines.append(
                f"| `{lbl}` | {mode_lbl} | {at['n_total_tasks']} | {at['n_finite_tabular_row']} / {at['n_inf_tabular_row']} | "
                f"{at['n_finite_struct_vs_global']} | {_fmt(at['mean_U_struct_row'], 3)} | "
                f"{_fmt(at['mean_U_global'], 3)} | **{_fmt(at['mean_abs_reduction'], 3)}** "
                f"({_fmt(at['mean_pct_reduction'], 2, suffix='%')}) |"
            )
    lines.append("")
    return "\n".join(lines)


def build_arg_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Experiment 9: Stochastic Sioux Falls Congestion-Routing SSP Benchmark."
    )
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--smoke", action="store_true", help="Run fast smoke verification (1 seed x 4 queries).")
    mode.add_argument("--full", action="store_true", help="Run full benchmark (4 seeds x 16 queries = 64 queries).")
    parser.add_argument("--out-dir", "--output-dir", dest="out_dir", type=Path, default=None, help="Output directory for JSON/Markdown/SHA-256 manifest.")
    parser.add_argument("--workers", "--max-workers", dest="workers", type=int, default=4, help="Maximum worker processes (each single-threaded BLAS).")
    parser.add_argument("--seed-offset", type=int, default=0, help="Deterministic integer offset added to canonical logging seeds.")
    return parser


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = build_arg_parser()
    args = parser.parse_args(argv)
    smoke_mode = True if (args.smoke or not args.full) else False
    summary = run_exp9_sioux_falls_network(
        smoke=smoke_mode,
        max_workers=args.workers,
        output_dir=args.out_dir,
        seed_offset=args.seed_offset,
    )
    print(
        f"[exp9_sioux_falls_network] mode={summary['mode']} N={summary['n_states']} "
        f"queries={summary['total_queries']} violations={summary['zero_slack_violations']} "
        f"undecided={summary['undecided_checks']} witnesses_passed={summary['all_witnesses_passed']} "
        f"wall={summary['wall_clock_s']:.2f}s"
    )
    return 0 if summary["all_verified"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
