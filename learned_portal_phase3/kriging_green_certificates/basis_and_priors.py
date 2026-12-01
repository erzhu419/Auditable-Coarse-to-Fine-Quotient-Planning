"""Regime B1 (Coordinate-Free Graph-Green Basis), Regime B2 (Spatial Kriging-Green Basis),
and Chronological Prefix-Split Trajectory Helpers
(`learned_portal_phase3.kriging_green_certificates.basis_and_priors`).

Zero-Cheating Structural & Predictability Contract
--------------------------------------------------
1. **Regime B1 (`build_graph_green_basis`)**:
   - Constructs the Screened-Poisson / normalized graph-Laplacian Green eigenbasis
     `G_{kappa, s} = (I + L_op / kappa^2)^{-s}` purely from empirical undirected transition counts
     `T + T.T` (**ZERO coordinates, ZERO wall/room/doorway priors!**).
   - **Predictability & Adaptation Contract**:
     - *Anytime-valid adaptive mode (`warmup_dataset` + `inference_dataset`)*: Build and freeze
       `GraphGreenBasis` strictly on the chronological prefix `warmup_dataset.trans_counts` (`F_{T_1}`-measurable!)
       before certifying costs on `inference_dataset`. On states unvisited during Phase 1 (`~active_mask`),
       `Psi[i] == 0` and `compute_kriging_cost_bounds` assigns exact range budget `sigma_q = (q_max - q_min)/2`.
     - *Single-dataset transition-only mode*: When no `warmup_dataset` is used and trajectory acquisition
       depends ONLY on transitions (never reading noisy cost realizations `q_tilde_t`), `T + T.T` is measurable
       w.r.t. the full state-trajectory sigma-field `G_T` while sensor cost noises `eps_t` remain conditionally
       independent and `sigma_q`-sub-Gaussian given `G_T` (a fixed-horizon trajectory-conditioned certificate).

2. **Regime B2 (`build_spatial_kriging_basis`, `build_transition_edge_features`)**:
   - Uses ONLY observed state coordinates `x_i in R^d` (**ZERO wall/room/doorway hints!**) and
     deterministic farthest-point Nystrom landmarks `Z = {z_1..z_p}` (`F_0`-measurable!).
   - Encloses kernel evaluation roundoff, eigensolve residual (`A_cert^T K_{ZZ,exact} A_cert <= I` in IEEE-754),
     and `Psi = K_{XZ} A_cert` matrix-multiply roundoff inside `nystrom_tail_sd[i]`, certifying
     `|f(x_i) - Psi[i] @ w^*| <= ||f||_{H_K} * nystrom_tail_sd[i]` for ALL `f in H_K` with `eps_trunc_q == 0`!
   - Reference step normalization `h_med` is strictly predictable before inference:
     - Track 2A (`known_local_support`): `compute_support_reference_step(coords, known_support_csr)` (`F_0`-measurable).
     - Track 2B (`unknown_support_local_radius`): frozen strictly on `warmup_dataset` (`F_{T_1}`-measurable).
"""
from __future__ import annotations

import os
for _k in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "VECLIB_MAXIMUM_THREADS", "NUMEXPR_NUM_THREADS"):
    os.environ[_k] = "1"

from dataclasses import dataclass
import math
import time
from typing import Dict, List, Optional, Tuple

import numpy as np
import scipy.linalg as la
import scipy.sparse as sp
import scipy.sparse.linalg as spla
from scipy.spatial import cKDTree
from scipy.spatial.distance import cdist

from learned_portal_phase3.spql_core import (
    ETA_SUB_F64,
    EmpiricalTrajectoryDataset,
    U_MACH_F64,
    UnknownDiscreteKLEnv,
    _up1,
    _up2,
    build_pac_mmatrix_pair,
    discover_spectral_portals_from_trajectories,
    sample_unbiased_bounded_cost,
)


@dataclass
class GraphGreenBasis:
    """Coordinate-free Screened-Poisson / Graph-Laplacian Green feature map on empirical graph."""
    n_states: int
    n_basis: int
    kappa: float
    power_s: float
    laplacian_mode: str
    Psi: np.ndarray                 # (N, p_eff) float64 feature matrix
    eigenvalues: np.ndarray         # (p_eff,) non-negative Laplacian eigenvalues / Rayleigh quotients
    green_weights: np.ndarray       # (p_eff,) (1 + lam_k / kappa^2)^{-s} in (0, 1]
    tail_eigenvalue_lb: float       # lam_{p_eff + 1} spectral tail lower bound
    active_mask: np.ndarray         # (N,) bool mask of non-isolated empirical states
    max_row_l2_norm: float
    build_ms: float


@dataclass
class SpatialKrigingBasis:
    """Spatial Nystrom Kriging-Green feature map `psi(x_i)` with IEEE-754 certified kernel tail `tau_nys(x_i)`."""
    n_states: int
    dim: int
    n_landmarks_requested: int
    n_basis: int
    kernel_kind: str
    lengthscale: float
    c0_sq: float
    landmark_indices: np.ndarray    # (p_req,) int64 deterministic farthest-point indices
    Psi: np.ndarray                 # (N, p_eff) float64 feature matrix; A_cert^T K_{ZZ,exact} A_cert <= I
    nystrom_tail_sd: np.ndarray     # (N,) float64 certified upper bound on sqrt(1 - ||psi_exact[i]||^2) + ||err(Psi[i])||
    max_row_l2_norm: float
    max_nystrom_tail_sd: float
    gram_cert_scale: float
    build_ms: float


@dataclass
class TransitionEdgeFeatureTable:
    """Precomputed edge-level features `phi(i, j)` aligned to a sparse candidate support CSR."""
    n_states: int
    dim: int
    n_edges: int
    p_drift: int
    p_self: int
    p_total: int
    h_med: float
    self_base_logit: float
    support_csr: sp.csr_matrix      # (N, N) binary/indicator CSR with sorted column indices per row
    row_ids: np.ndarray             # (n_edges,) int64 row index for each CSR entry
    col_ids: np.ndarray             # (n_edges,) int64 col index for each CSR entry
    is_self: np.ndarray             # (n_edges,) bool mask `row_ids == col_ids`
    dx_norm: np.ndarray             # (n_edges, d) normalized displacement `(x_j - x_i) / h_med`
    base_logits: np.ndarray         # (n_edges,) float64 predictable baseline logit offset (`self_base_logit * 1_{j==i}`)
    Phi_edges: np.ndarray           # (n_edges, p_total) float64 edge feature matrix
    max_step_norm_normalized: float
    max_edge_feature_l2_norm: float
    build_ms: float


@dataclass
class ChronologicalSplitDataset:
    """Exact chronological split of a single `total_steps` trajectory budget into a predictable
    Phase-1 prefix (`warmup_dataset`, `F_{T_1}`-measurable) and Phase-2 suffix (`inference_dataset`),
    plus the exact combined `full_dataset` (`ZERO` extra environment interactions!).
    """
    warmup_dataset: EmpiricalTrajectoryDataset
    inference_dataset: EmpiricalTrajectoryDataset
    full_dataset: EmpiricalTrajectoryDataset
    warmup_budget_steps: int
    inference_budget_steps: int


def select_public_entry_states(
    coords: np.ndarray,
    anchor: Optional[np.ndarray] = None,
    radius: float = 0.28,
    min_fallback_count: int = 12,
) -> np.ndarray:
    """Selects home-base exploration entry states purely from public state coordinates `coords`
    (`F_0`-measurable, ZERO access to `true_room_hint_for_eval` or any oracle room labels!).
    """
    X = np.asarray(coords, dtype=float)
    if X.ndim != 2 or X.shape[0] < 1 or np.any(~np.isfinite(X)):
        raise ValueError("coords must be a finite 2D array.")
    N, d = X.shape
    anc = np.full(d, -0.55, dtype=float) if anchor is None else np.asarray(anchor, dtype=float)
    if anc.shape != (d,):
        raise ValueError(f"anchor shape {anc.shape} must match coords dimension ({d},)")
    dists = np.linalg.norm(X - anc[None, :], axis=1)
    in_ball = np.flatnonzero(dists <= float(radius))
    if len(in_ball) >= 4:
        return in_ball.astype(np.int64)
    k_fb = min(N, max(int(min_fallback_count), N // 16))
    return np.sort(np.argsort(dists, kind="mergesort")[:k_fb]).astype(np.int64)


def _edge_dict_to_csr(edge_dict: Dict[Tuple[int, int], int], n_states: int) -> sp.csr_matrix:
    if not edge_dict:
        return sp.csr_matrix((n_states, n_states), dtype=float)
    r_idx = np.fromiter((k[0] for k in edge_dict.keys()), dtype=np.int64, count=len(edge_dict))
    c_idx = np.fromiter((k[1] for k in edge_dict.keys()), dtype=np.int64, count=len(edge_dict))
    v_val = np.fromiter(edge_dict.values(), dtype=float, count=len(edge_dict))
    T_mat = sp.csr_matrix((v_val, (r_idx, c_idx)), shape=(n_states, n_states))
    T_mat.sum_duplicates()
    T_mat.sort_indices()
    return T_mat


def combine_chronological_datasets(
    warmup_dataset: EmpiricalTrajectoryDataset,
    inference_dataset: EmpiricalTrajectoryDataset,
) -> EmpiricalTrajectoryDataset:
    """Combines consecutive chronological Phase-1 `warmup_dataset` and Phase-2 `inference_dataset`
    into their exact full-horizon sufficient statistics (`T = T_1 + T_2`).
    """
    N = int(warmup_dataset.n_states)
    if int(inference_dataset.n_states) != N:
        raise ValueError("warmup_dataset and inference_dataset must have identical n_states.")
    if (
        float(warmup_dataset.q_min) != float(inference_dataset.q_min)
        or float(warmup_dataset.q_max) != float(inference_dataset.q_max)
        or float(warmup_dataset.lam) != float(inference_dataset.lam)
    ):
        raise ValueError("warmup_dataset and inference_dataset must share (q_min, q_max, lam).")
    v_full = np.asarray(warmup_dataset.visit_counts, dtype=np.int64) + np.asarray(inference_dataset.visit_counts, dtype=np.int64)
    T_full = (warmup_dataset.trans_counts.tocsr() + inference_dataset.trans_counts.tocsr()).tocsr()
    T_full.sum_duplicates()
    T_full.eliminate_zeros()
    T_full.sort_indices()
    c_full = np.asarray(warmup_dataset.cost_sums, dtype=float) + np.asarray(inference_dataset.cost_sums, dtype=float)
    tot_steps = int(warmup_dataset.total_steps) + int(inference_dataset.total_steps)
    return EmpiricalTrajectoryDataset(
        N, tot_steps, v_full, T_full, c_full,
        float(inference_dataset.q_min), float(inference_dataset.q_max), float(inference_dataset.lam),
    )


def collect_chronological_split_passive(
    env: UnknownDiscreteKLEnv,
    total_steps: int,
    prefix_frac: float = 0.30,
    episode_len: int = 80,
    seed: int = 0,
    entry_states: Optional[np.ndarray] = None,
    ambient_reset_prob: float = 0.12,
) -> ChronologicalSplitDataset:
    """Runs the exact passive trajectory generator of `collect_exploration_trajectories` for `total_steps`
    and partitions the single realized stream chronologically at `T_1 = int(round(prefix_frac * total_steps))`
    into `(warmup_dataset, inference_dataset, full_dataset)` with **ZERO** extra samples!
    """
    if not (0.0 < float(prefix_frac) < 1.0):
        raise ValueError(f"prefix_frac must lie in (0, 1), got {prefix_frac}")
    tot = int(total_steps)
    if tot < 2:
        raise ValueError(f"total_steps must be >= 2 for chronological split, got {tot}")
    warm_steps = max(1, min(tot - 1, int(round(tot * float(prefix_frac)))))

    rng = np.random.default_rng(seed)
    N = env.n_states
    P_csr = env.P_true
    indptr, indices, data = P_csr.indptr, P_csr.indices, P_csr.data
    row_cdfs = [np.cumsum(data[indptr[i] : indptr[i + 1]]) for i in range(N)]
    row_cols = [indices[indptr[i] : indptr[i + 1]] for i in range(N)]
    entry_arr = np.asarray(entry_states, dtype=np.int64) if (entry_states is not None and len(entry_states) > 0) else None

    v1 = np.zeros(N, dtype=np.int64)
    v2 = np.zeros(N, dtype=np.int64)
    vf = np.zeros(N, dtype=np.int64)
    c1 = np.zeros(N, dtype=float)
    c2 = np.zeros(N, dtype=float)
    cf = np.zeros(N, dtype=float)
    e1: Dict[Tuple[int, int], int] = {}
    e2: Dict[Tuple[int, int], int] = {}
    ef: Dict[Tuple[int, int], int] = {}

    def _sample_episode_start() -> int:
        if entry_arr is not None and (rng.random() >= ambient_reset_prob):
            return int(entry_arr[int(rng.integers(0, len(entry_arr)))])
        return int(rng.integers(0, N))

    s = _sample_episode_start()
    for step in range(tot):
        if step % episode_len == 0:
            s = _sample_episode_start()

        q_obs = sample_unbiased_bounded_cost(env.q_true[s], env.q_min, env.q_max, env.cost_noise_std, rng)
        cols_s = row_cols[s]
        u = float(rng.random())
        idx_k = min(int(np.searchsorted(row_cdfs[s], u, side="right")), len(cols_s) - 1)
        s_nxt = int(cols_s[idx_k])

        vf[s] += 1
        cf[s] += q_obs
        ef[(s, s_nxt)] = ef.get((s, s_nxt), 0) + 1
        if step < warm_steps:
            v1[s] += 1
            c1[s] += q_obs
            e1[(s, s_nxt)] = e1.get((s, s_nxt), 0) + 1
        else:
            v2[s] += 1
            c2[s] += q_obs
            e2[(s, s_nxt)] = e2.get((s, s_nxt), 0) + 1
        s = s_nxt

    ds_warm = EmpiricalTrajectoryDataset(N, warm_steps, v1, _edge_dict_to_csr(e1, N), c1, env.q_min, env.q_max, env.lam)
    ds_inf = EmpiricalTrajectoryDataset(N, tot - warm_steps, v2, _edge_dict_to_csr(e2, N), c2, env.q_min, env.q_max, env.lam)
    ds_full = EmpiricalTrajectoryDataset(N, tot, vf, _edge_dict_to_csr(ef, N), cf, env.q_min, env.q_max, env.lam)
    return ChronologicalSplitDataset(
        warmup_dataset=ds_warm,
        inference_dataset=ds_inf,
        full_dataset=ds_full,
        warmup_budget_steps=warm_steps,
        inference_budget_steps=tot - warm_steps,
    )


def collect_chronological_split_active(
    env: UnknownDiscreteKLEnv,
    total_steps: int,
    episode_len: int = 110,
    seed: int = 0,
    entry_states: Optional[np.ndarray] = None,
    ambient_reset_prob: float = 0.12,
    warmup_frac: float = 0.34,
) -> ChronologicalSplitDataset:
    """Runs the exact two-phase portal-directed active acquisition of `collect_portal_directed_active_trajectories`
    for `total_steps`, returning the chronological Phase-1 passive warmup (`warmup_dataset`), Phase-2 active
    inference suffix (`inference_dataset`), and bit-identical combined `full_dataset` with **ZERO** extra samples!
    """
    tot = int(total_steps)
    warm_steps = max(episode_len, int(round(tot * float(warmup_frac))))
    if warm_steps >= tot:
        return collect_chronological_split_passive(
            env, total_steps=tot, prefix_frac=min(0.5, max(0.1, float(warmup_frac))),
            episode_len=episode_len, seed=seed, entry_states=entry_states, ambient_reset_prob=ambient_reset_prob,
        )

    # Phase 1: exact passive warmup (identical RNG stream to collect_portal_directed_active_trajectories!)
    split_p1 = collect_chronological_split_passive(
        env, total_steps=warm_steps, prefix_frac=0.5, episode_len=episode_len,
        seed=seed, entry_states=entry_states, ambient_reset_prob=ambient_reset_prob,
    )
    ds_warm = split_p1.full_dataset
    rem_steps = tot - warm_steps

    rng = np.random.default_rng(seed + 7919)
    N = env.n_states
    P_csr = env.P_true
    indptr, indices, data = P_csr.indptr, P_csr.indices, P_csr.data
    row_cdfs = [np.cumsum(data[indptr[i] : indptr[i + 1]]) for i in range(N)]
    row_cols = [indices[indptr[i] : indptr[i + 1]] for i in range(N)]
    entry_arr = np.asarray(entry_states, dtype=np.int64) if (entry_states is not None and len(entry_states) > 0) else None

    vf = ds_warm.visit_counts.copy()
    t_coo = ds_warm.trans_counts.tocoo()
    ef: Dict[Tuple[int, int], int] = {
        (int(r), int(c)): int(v) for r, c, v in zip(t_coo.row, t_coo.col, t_coo.data) if v > 0
    }
    cf = ds_warm.cost_sums.copy()

    v2 = np.zeros(N, dtype=np.int64)
    c2 = np.zeros(N, dtype=float)
    e2: Dict[Tuple[int, int], int] = {}

    def _sample_episode_start() -> int:
        if entry_arr is not None and (rng.random() >= ambient_reset_prob):
            return int(entry_arr[int(rng.integers(0, len(entry_arr)))])
        return int(rng.integers(0, N))

    stage_budgets = [rem_steps // 2, rem_steps - (rem_steps // 2)]
    for stg_steps in stage_budgets:
        if stg_steps <= 0:
            continue
        T_cur = _edge_dict_to_csr(ef, N)
        ds_cur = EmpiricalTrajectoryDataset(N, warm_steps, vf.copy(), T_cur, cf.copy(), env.q_min, env.q_max, env.lam)
        pac_cur = build_pac_mmatrix_pair(ds_cur, delta=0.05, max_degree_bound=8)
        dec_cur = discover_spectral_portals_from_trajectories(T_cur, max_rooms=10, min_room_size=max(20, N // 35))

        target_sets: List[np.ndarray] = []
        target_scores: List[float] = []
        for p_loc in dec_cur.portal_nodes_loc:
            g_nodes = dec_cur.gamma_nodes[p_loc]
            if len(g_nodes) > 0:
                target_sets.append(g_nodes)
                target_scores.append(1.35 * float(np.mean(pac_cur.rho_epistemic[g_nodes])))
        for rn in dec_cur.room_nodes:
            if len(rn) > 0:
                sub_ord = np.argsort(vf[rn])[: max(4, len(rn) // 6)]
                cand_rn = rn[sub_ord]
                target_sets.append(cand_rn)
                target_scores.append(float(np.mean(pac_cur.rho_epistemic[cand_rn])))

        order_t = np.argsort(target_scores)[::-1][: min(10, len(target_sets))]
        nav_potentials: List[Tuple[np.ndarray, np.ndarray]] = []
        rs = np.maximum(np.asarray(T_cur.sum(axis=1)).ravel(), 1.0)
        P_hat_obs = (sp.diags(1.0 / rs) @ T_cur).tocsr()
        obs_adj_bin = (T_cur > 0).tocsr()
        for tid in order_t:
            t_nodes = target_sets[int(tid)]
            t_mask = np.zeros(N, dtype=bool)
            t_mask[t_nodes] = True
            z_nav = np.zeros(N, dtype=float)
            z_nav[t_mask] = 1.0
            for _ in range(55):
                z_nav = 0.94 * (P_hat_obs @ z_nav)
                z_nav[t_mask] = 1.0
            nav_potentials.append((t_mask, z_nav))

        steps_used = 0
        ep_counter = 0
        while steps_used < stg_steps:
            s = _sample_episode_start()
            ep_budget = min(episode_len, stg_steps - steps_used)
            use_nav = len(nav_potentials) > 0 and (ep_counter % 5 != 4)
            t_mask, z_nav = nav_potentials[ep_counter % len(nav_potentials)] if use_nav else (None, None)
            ep_counter += 1
            reached_target = (t_mask is None) or bool(t_mask[s])
            max_nav_steps = ep_budget // 2

            for t_in_ep in range(ep_budget):
                steps_used += 1
                if (not reached_target) and (t_in_ep < max_nav_steps) and (z_nav is not None) and (z_nav[s] > 1e-8):
                    obs_nbs = obs_adj_bin.indices[obs_adj_bin.indptr[s] : obs_adj_bin.indptr[s + 1]]
                    if len(obs_nbs) > 0:
                        scores_nb = np.maximum(z_nav[obs_nbs], 1e-12) ** 4.0
                        cdf_nb = np.cumsum(scores_nb / float(np.sum(scores_nb)))
                        s = int(obs_nbs[min(int(np.searchsorted(cdf_nb, rng.random(), side="right")), len(obs_nbs) - 1)])
                        if bool(t_mask[s]):
                            reached_target = True
                        continue

                q_obs = sample_unbiased_bounded_cost(env.q_true[s], env.q_min, env.q_max, env.cost_noise_std, rng)
                cols_s = row_cols[s]
                idx_k = min(int(np.searchsorted(row_cdfs[s], float(rng.random()), side="right")), len(cols_s) - 1)
                s_nxt = int(cols_s[idx_k])

                vf[s] += 1
                cf[s] += q_obs
                ef[(s, s_nxt)] = ef.get((s, s_nxt), 0) + 1

                v2[s] += 1
                c2[s] += q_obs
                e2[(s, s_nxt)] = e2.get((s, s_nxt), 0) + 1
                s = s_nxt

    ds_inf = EmpiricalTrajectoryDataset(N, rem_steps, v2, _edge_dict_to_csr(e2, N), c2, env.q_min, env.q_max, env.lam)
    ds_full = EmpiricalTrajectoryDataset(N, tot, vf, _edge_dict_to_csr(ef, N), cf, env.q_min, env.q_max, env.lam)
    return ChronologicalSplitDataset(
        warmup_dataset=ds_warm,
        inference_dataset=ds_inf,
        full_dataset=ds_full,
        warmup_budget_steps=warm_steps,
        inference_budget_steps=rem_steps,
    )


def _canonical_sign_columns(mat: np.ndarray) -> np.ndarray:
    """Enforce deterministic sign orientation on eigenvector / QR columns."""
    out = mat.copy()
    for k in range(out.shape[1]):
        col = out[:, k]
        idx = int(np.argmax(np.abs(col)))
        if col[idx] < 0.0:
            out[:, k] = -col
    return out


def build_graph_green_basis(
    trans_counts: sp.csr_matrix,
    n_basis: int = 64,
    kappa: float = 0.15,
    power_s: float = 1.5,
    laplacian_mode: str = "combinatorial_obs",
) -> GraphGreenBasis:
    """Builds the coordinate-free Screened-Poisson / Graph-Laplacian Green eigenbasis purely from
    empirical undirected transition counts `T + T.T` (ZERO spatial coordinates!).
    """
    t0 = time.perf_counter()
    if not sp.issparse(trans_counts):
        trans_counts = sp.csr_matrix(trans_counts)
    T = trans_counts.tocsr().astype(float)
    N = int(T.shape[0])
    if T.shape != (N, N) or N < 1:
        raise ValueError(f"Expected square non-empty transition count matrix, got {T.shape}")
    if np.any(~np.isfinite(T.data)) or np.any(T.data < 0.0):
        raise ValueError("Transition counts must be finite and non-negative.")
    if not (math.isfinite(kappa) and kappa > 0.0 and math.isfinite(power_s) and power_s > 0.0):
        raise ValueError(f"Expected positive finite (kappa, power_s), got ({kappa}, {power_s})")
    if n_basis < 1:
        raise ValueError(f"n_basis must be >= 1, got {n_basis}")

    W_sym = 0.5 * (T + T.T)
    W_off = (W_sym - sp.diags(W_sym.diagonal())).tocsr()
    W_off.eliminate_zeros()
    deg_flux = np.asarray(W_off.sum(axis=1)).ravel()
    active = deg_flux > 0.0
    active_idx = np.flatnonzero(active)
    n_act = len(active_idx)

    if n_act == 0:
        return GraphGreenBasis(
            n_states=N,
            n_basis=1,
            kappa=float(kappa),
            power_s=float(power_s),
            laplacian_mode=laplacian_mode,
            Psi=np.zeros((N, 1), dtype=float),
            eigenvalues=np.array([0.0], dtype=float),
            green_weights=np.array([1.0], dtype=float),
            tail_eigenvalue_lb=0.0,
            active_mask=active,
            max_row_l2_norm=0.0,
            build_ms=1000.0 * (time.perf_counter() - t0),
        )

    W_act = W_off[active_idx, :][:, active_idx].tocsr()
    deg_act = deg_flux[active_idx]
    inv_sqrt_d = 1.0 / np.sqrt(deg_act)

    A_obs = (W_act > 0).astype(float).tocsr()
    deg_obs = np.asarray(A_obs.sum(axis=1)).ravel()
    d_obs_max = max(1.0, float(np.max(deg_obs)))
    L_comb_scaled = (sp.diags(deg_obs) - A_obs) / d_obs_max

    if laplacian_mode in ("sym_rw_unbiased", "sym_raw"):
        L_op = sp.eye(n_act, format="csr") - (sp.diags(inv_sqrt_d) @ W_act @ sp.diags(inv_sqrt_d))
    elif laplacian_mode == "combinatorial_obs":
        L_op = L_comb_scaled.tocsr()
    else:
        raise ValueError(f"Unknown laplacian_mode: {laplacian_mode}")

    p_eff = min(int(n_basis), n_act)
    k_solve = min(p_eff + 1, n_act)

    if n_act <= 900 or k_solve >= n_act - 1:
        vals_all, vecs_all = la.eigh(L_op.toarray())
        vals_all = np.maximum(vals_all, 0.0)
        vals = vals_all[:p_eff]
        vecs = vecs_all[:, :p_eff]
        tail_lb = float(vals_all[p_eff]) if p_eff < n_act else float(vals_all[-1])
    else:
        v0 = np.linspace(0.5, 1.5, n_act, dtype=float)
        try:
            vals_raw, vecs_raw = spla.eigsh(L_op, k=k_solve, sigma=-1e-4, which="LM", tol=1e-6, maxiter=2500, v0=v0)
        except Exception:
            M_shift = (2.05 * sp.eye(n_act, format="csr") - L_op).tocsr()
            vals_m, vecs_raw = spla.eigsh(M_shift, k=k_solve, which="LA", tol=1e-5, maxiter=3500, v0=v0)
            vals_raw = 2.05 - vals_m
        order = np.argsort(vals_raw)
        vals_sorted = np.maximum(vals_raw[order], 0.0)
        vecs_sorted = vecs_raw[:, order]
        vals = vals_sorted[:p_eff]
        vecs = vecs_sorted[:, :p_eff]
        tail_lb = float(vals_sorted[p_eff]) if len(vals_sorted) > p_eff else float(vals[-1])

    vecs = _canonical_sign_columns(vecs)

    if laplacian_mode == "sym_rw_unbiased":
        U_rw = vecs * inv_sqrt_d[:, None]
        U_rw[:, 0] = 1.0
        Q, _ = la.qr(U_rw, mode="economic")
        Q = _canonical_sign_columns(Q)
        LQ = L_comb_scaled @ Q
        rayleigh = np.maximum(0.0, np.einsum("ij,ij->j", Q, LQ))
        ord_r = np.argsort(rayleigh, kind="mergesort")
        Q = Q[:, ord_r]
        eff_eigs = rayleigh[ord_r]
        U_l2 = Q * math.sqrt(float(n_act))
    elif laplacian_mode == "combinatorial_obs":
        if vals[0] < 1e-10 and p_eff >= 1:
            vecs_c = vecs.copy()
            vecs_c[:, 0] = 1.0 / math.sqrt(float(n_act))
            if p_eff > 1:
                Q, _ = la.qr(vecs_c, mode="economic")
                Q[:, 0] = 1.0 / math.sqrt(float(n_act))
                vecs_c = _canonical_sign_columns(Q)
                vecs_c[:, 0] = 1.0 / math.sqrt(float(n_act))
            eff_eigs = vals.copy()
            eff_eigs[0] = 0.0
            U_l2 = vecs_c * math.sqrt(float(n_act))
        else:
            eff_eigs = vals
            U_l2 = vecs * math.sqrt(float(n_act))
    else:
        eff_eigs = vals
        U_l2 = vecs * math.sqrt(float(n_act))

    g_weights = (1.0 + eff_eigs / (float(kappa) ** 2)) ** (-float(power_s))
    Psi_act = U_l2 * np.sqrt(g_weights)[None, :]

    Psi = np.zeros((N, p_eff), dtype=float)
    Psi[active_idx, :] = Psi_act
    row_norms = np.linalg.norm(Psi, axis=1)
    max_rn = float(np.max(row_norms)) if N > 0 else 0.0

    return GraphGreenBasis(
        n_states=N,
        n_basis=p_eff,
        kappa=float(kappa),
        power_s=float(power_s),
        laplacian_mode=laplacian_mode,
        Psi=Psi,
        eigenvalues=eff_eigs,
        green_weights=g_weights,
        tail_eigenvalue_lb=float(tail_lb),
        active_mask=active,
        max_row_l2_norm=max_rn,
        build_ms=1000.0 * (time.perf_counter() - t0),
    )


def farthest_point_landmarks(coords: np.ndarray, n_landmarks: int) -> np.ndarray:
    """Deterministic `F_0`-measurable farthest-point landmark selection on state coordinates `coords`."""
    X = np.asarray(coords, dtype=float)
    if X.ndim != 2 or X.shape[0] < 1:
        raise ValueError(f"Expected 2D non-empty coords array, got shape {X.shape}")
    N = X.shape[0]
    p = min(int(n_landmarks), N)
    if p < 1:
        raise ValueError(f"n_landmarks must be >= 1, got {n_landmarks}")
    center = np.mean(X, axis=0, keepdims=True)
    first = int(np.argmin(np.sum((X - center) ** 2, axis=1)))
    idx = np.empty(p, dtype=np.int64)
    idx[0] = first
    min_d2 = np.sum((X - X[first]) ** 2, axis=1)
    for k in range(1, p):
        nxt = int(np.argmax(min_d2))
        idx[k] = nxt
        d2 = np.sum((X - X[nxt]) ** 2, axis=1)
        min_d2 = np.minimum(min_d2, d2)
    return idx


def _eval_normalized_kernel(
    X1: np.ndarray,
    X2: np.ndarray,
    kernel_kind: str,
    lengthscale: float,
    c0_sq: float,
) -> np.ndarray:
    """Evaluates translation-invariant spatial Green/Kriging kernel normalized so `k(x, x) == 1.0`."""
    r = cdist(X1, X2, metric="euclidean")
    ell = float(lengthscale)
    if kernel_kind == "rbf":
        k_raw = np.exp(-0.5 * (r / ell) ** 2)
    elif kernel_kind == "matern32":
        u = math.sqrt(3.0) * r / ell
        k_raw = (1.0 + u) * np.exp(-u)
    elif kernel_kind == "matern52":
        u = math.sqrt(5.0) * r / ell
        k_raw = (1.0 + u + (u ** 2) / 3.0) * np.exp(-u)
    else:
        raise ValueError(f"Unknown kernel_kind: {kernel_kind}")
    if c0_sq > 0.0:
        return (float(c0_sq) + k_raw) / (1.0 + float(c0_sq))
    return k_raw


def build_spatial_kriging_basis(
    coords: np.ndarray,
    n_landmarks: int = 64,
    kernel_kind: str = "rbf",
    lengthscale: float = 0.35,
    c0_sq: float = 0.25,
    eig_rel_cutoff: float = 1e-12,
) -> SpatialKrigingBasis:
    """Builds the deterministic Nystrom spatial Kriging-Green basis `psi(x_i)` using ONLY `coords`
    (ZERO wall, room, or doorway hints!), together with a strictly IEEE-754 certified pointwise Nystrom
    truncation bound `nystrom_tail_sd[i]` enclosing kernel roundoff, eigensolve residual (`A_cert^T K_{ZZ} A_cert <= I`),
    and `Psi = K_{XZ} A_cert` matrix-multiply error!
    """
    t0 = time.perf_counter()
    X = np.asarray(coords, dtype=float)
    if X.ndim != 2 or X.shape[0] < 1 or X.shape[1] < 1 or np.any(~np.isfinite(X)):
        raise ValueError("coords must be a finite 2D array of shape (N, d).")
    if not (math.isfinite(lengthscale) and lengthscale > 0.0 and math.isfinite(c0_sq) and c0_sq >= 0.0):
        raise ValueError(f"Invalid (lengthscale, c0_sq): ({lengthscale}, {c0_sq})")

    N, d = X.shape
    z_idx = farthest_point_landmarks(X, n_landmarks)
    Z = X[z_idx]
    p_z = int(len(z_idx))

    K_zz = _eval_normalized_kernel(Z, Z, kernel_kind, lengthscale, c0_sq)
    K_zz = 0.5 * (K_zz + K_zz.T)
    K_xz = _eval_normalized_kernel(X, Z, kernel_kind, lengthscale, c0_sq)

    vals, vecs = la.eigh(K_zz)
    cutoff = float(eig_rel_cutoff) * max(1.0, float(np.max(vals)))
    keep = vals > cutoff
    if not np.any(keep):
        raise RuntimeError("Nystrom landmark kernel matrix has no positive eigenvalues.")

    vals_k = vals[keep]
    vecs_k = _canonical_sign_columns(vecs[:, keep])
    A0 = vecs_k * (1.0 / np.sqrt(vals_k))[None, :]
    p_eff = int(A0.shape[1])

    # Certified PSD contraction: rescale A0 -> A_cert so A_cert^T K_{ZZ,exact} A_cert <= I_{p_eff}!
    # Uniform entrywise kernel roundoff bound |k_exact(x, z) - k_hat(x, z)| <= (2*d + 24) * u_mach:
    eps_kern = (2.0 * d + 24.0) * U_MACH_F64
    KA = K_zz @ A0
    M_hat = A0.T @ KA
    abs_A0 = np.abs(A0)
    err_M_matmul = ((2.0 * p_z + 8.0) * U_MACH_F64) * float(
        la.norm(abs_A0.T @ (np.abs(K_zz) @ abs_A0), ord="fro")
    ) + (p_eff * p_eff) * ETA_SUB_F64
    err_M_kern = (p_z * eps_kern) * float(np.sum(A0 * A0))
    res_frob = float(la.norm(M_hat - np.eye(p_eff, dtype=float), ord="fro"))
    lmax_M_hi = _up2(1.0 + res_frob + err_M_matmul + err_M_kern)
    gram_scale = _up2(math.sqrt(max(1.0, lmax_M_hi)))
    A_cert = A0 / gram_scale

    Psi = K_xz @ A_cert
    abs_A_cert = np.abs(A_cert)
    # Entrywise discrepancy |Psi[i, a] - psi_exact(x_i)_a| from matmul + kernel evaluation roundoff:
    psi_entry_err = (
        ((p_z + 4.0) * U_MACH_F64) * (np.abs(K_xz) @ abs_A_cert)
        + eps_kern * np.sum(abs_A_cert, axis=0)[None, :]
        + p_z * ETA_SUB_F64
    )
    psi_err_l2_hi = np.nextafter(
        np.sqrt(np.sum(psi_entry_err * psi_entry_err, axis=1) * (1.0 + (p_eff + 4.0) * U_MACH_F64)),
        float("inf"),
    )

    # Certified lower bound on ||psi_exact(x_i)||_2^2 and outward Nystrom tail:
    psi_exact_abs_lo = np.maximum(0.0, np.abs(Psi) - psi_entry_err)
    sq_lo = np.maximum(0.0, (1.0 - (p_eff + 4.0) * U_MACH_F64) * np.sum(psi_exact_abs_lo * psi_exact_abs_lo, axis=1))
    rem_hi = np.nextafter(np.maximum(0.0, 1.0 - sq_lo), float("inf"))
    tail_sd = np.nextafter(np.nextafter(np.sqrt(rem_hi), float("inf")) + psi_err_l2_hi, float("inf"))

    row_norms = np.linalg.norm(Psi, axis=1)
    return SpatialKrigingBasis(
        n_states=N,
        dim=d,
        n_landmarks_requested=p_z,
        n_basis=p_eff,
        kernel_kind=kernel_kind,
        lengthscale=float(lengthscale),
        c0_sq=float(c0_sq),
        landmark_indices=z_idx,
        Psi=Psi,
        nystrom_tail_sd=tail_sd,
        max_row_l2_norm=float(np.max(row_norms)),
        max_nystrom_tail_sd=float(np.max(tail_sd)),
        gram_cert_scale=gram_scale,
        build_ms=1000.0 * (time.perf_counter() - t0),
    )


def compute_support_reference_step(coords: np.ndarray, support_csr: sp.csr_matrix) -> float:
    """Computes the deterministic `F_0`-measurable median Euclidean step length `h_ref` strictly
    over declared off-diagonal support edges `(i, j)` in `support_csr` (`ZERO` trajectory dependence!).
    """
    X = np.asarray(coords, dtype=float)
    if X.ndim != 2 or X.shape[0] < 1 or np.any(~np.isfinite(X)):
        raise ValueError("coords must be a finite 2D array.")
    S = support_csr.tocoo()
    off = (S.row != S.col) & (S.data > 0.0)
    if not np.any(off):
        if X.shape[0] <= 1:
            return 1.0
        tree = cKDTree(X)
        dists, _ = tree.query(X, k=2)
        h_nn = float(np.median(dists[:, 1]))
        if not (math.isfinite(h_nn) and h_nn > 0.0):
            raise ValueError("Cannot determine positive step length from degenerate coordinates.")
        return h_nn
    steps = np.linalg.norm(X[S.col[off]] - X[S.row[off]], axis=1)
    pos_steps = steps[steps > 0.0]
    if len(pos_steps) == 0:
        raise ValueError("Declared off-diagonal support edges have zero Euclidean displacement.")
    h_ref = float(np.median(pos_steps))
    if not (math.isfinite(h_ref) and h_ref > 0.0):
        raise ValueError(f"Non-positive or non-finite support reference step: {h_ref}")
    return h_ref


def compute_median_observed_step(coords: np.ndarray, trans_counts: sp.csr_matrix) -> float:
    """Computes median Euclidean step length `h_med` over observed off-diagonal transitions `k_{ij} >= 1`
    (used strictly on frozen Phase-1 `warmup_dataset` before Phase-2 inference starts!).
    """
    X = np.asarray(coords, dtype=float)
    T = trans_counts.tocoo()
    off = (T.row != T.col) & (T.data > 0.0)
    if not np.any(off):
        if X.shape[0] <= 1:
            return 1.0
        tree = cKDTree(X)
        dists, _ = tree.query(X, k=2)
        h_nn = float(np.median(dists[:, 1]))
        if not (math.isfinite(h_nn) and h_nn > 0.0):
            raise ValueError("Cannot determine positive step length from degenerate coordinates.")
        return h_nn
    steps = np.linalg.norm(X[T.col[off]] - X[T.row[off]], axis=1)
    pos_steps = steps[steps > 0.0]
    if len(pos_steps) == 0:
        raise ValueError("Observed off-diagonal transitions have zero Euclidean displacement.")
    h_med = float(np.median(pos_steps))
    if not (math.isfinite(h_med) and h_med > 0.0):
        raise ValueError(f"Non-positive or non-finite median step length: {h_med}")
    return h_med


def build_local_radius_support_csr(coords: np.ndarray, r_max: float) -> sp.csr_matrix:
    """Constructs the deterministic candidate support graph
    `C(i) = {j in 0..N-1 : ||x_j - x_i||_2 <= r_max}` (always including self-loop `j = i`).
    """
    X = np.asarray(coords, dtype=float)
    if X.ndim != 2 or X.shape[0] < 1 or np.any(~np.isfinite(X)):
        raise ValueError("coords must be a finite 2D array.")
    if not (math.isfinite(r_max) and r_max >= 0.0):
        raise ValueError(f"r_max must be finite and non-negative, got {r_max}")
    N = X.shape[0]
    tree = cKDTree(X)
    pairs = tree.query_pairs(r=float(r_max), output_type="ndarray")
    if len(pairs) > 0:
        r_idx = np.concatenate([pairs[:, 0], pairs[:, 1], np.arange(N, dtype=np.int64)])
        c_idx = np.concatenate([pairs[:, 1], pairs[:, 0], np.arange(N, dtype=np.int64)])
    else:
        r_idx = np.arange(N, dtype=np.int64)
        c_idx = np.arange(N, dtype=np.int64)
    ones = np.ones(len(r_idx), dtype=float)
    C_csr = sp.csr_matrix((ones, (r_idx, c_idx)), shape=(N, N))
    C_csr.sum_duplicates()
    C_csr.data[:] = 1.0
    C_csr.sort_indices()
    return C_csr


def build_transition_edge_features(
    support_csr: sp.csr_matrix,
    coords: np.ndarray,
    Psi_drift: np.ndarray,
    h_med: float,
    Psi_self: Optional[np.ndarray] = None,
    self_base_logit: float = -1.75,
    max_allowed_normalized_step: float = 8.0,
) -> TransitionEdgeFeatureTable:
    """Builds local displacement + self-loop Kriging feature map on all edges `(i, j)` of `support_csr`:
        `phi(i, j) = [psi_drift(x_i) (x) ((x_j - x_i) / h_med),  psi_self(x_i) * 1_{j == i}]`
    centered around deterministic predictable baseline self-loop log-weight `self_base_logit * 1_{j == i}`.
    """
    t0 = time.perf_counter()
    X = np.asarray(coords, dtype=float)
    P_dr = np.asarray(Psi_drift, dtype=float)
    N, d = X.shape
    P_sf = np.ones((N, 1), dtype=float) if Psi_self is None else np.asarray(Psi_self, dtype=float)

    if P_dr.ndim != 2 or P_dr.shape[0] != N or P_sf.ndim != 2 or P_sf.shape[0] != N:
        raise ValueError("Psi_drift and Psi_self must have shape (N, p).")
    if not (math.isfinite(h_med) and h_med > 0.0 and math.isfinite(self_base_logit)):
        raise ValueError(f"h_med and self_base_logit must be finite (h_med > 0), got ({h_med}, {self_base_logit})")

    S_csr = support_csr.tocsr().copy()
    S_csr.sum_duplicates()
    S_csr.eliminate_zeros()
    S_csr.sort_indices()
    if S_csr.shape != (N, N):
        raise ValueError(f"support_csr shape {S_csr.shape} does not match N={N}")
    deg = np.diff(S_csr.indptr)
    if np.any(deg < 1):
        raise ValueError("Every state in support_csr must have at least 1 outgoing candidate edge.")

    S_csr.data = np.ones_like(S_csr.data, dtype=float)
    n_edges = int(S_csr.nnz)
    row_ids = np.repeat(np.arange(N, dtype=np.int64), deg)
    col_ids = S_csr.indices.astype(np.int64, copy=True)
    is_self = row_ids == col_ids

    dx_norm = (X[col_ids] - X[row_ids]) / float(h_med)
    dx_norm[is_self] = 0.0
    step_norms = np.linalg.norm(dx_norm, axis=1)
    max_step_norm = float(np.max(step_norms)) if n_edges > 0 else 0.0
    if not math.isfinite(max_step_norm) or max_step_norm > float(max_allowed_normalized_step):
        raise ValueError(
            f"Normalized step length {max_step_norm:.4f} exceeds max_allowed_normalized_step={max_allowed_normalized_step}"
        )

    base_logits = np.where(is_self, float(self_base_logit), 0.0)

    p_drift = int(P_dr.shape[1])
    p_self = int(P_sf.shape[1])
    p_total = d * p_drift + p_self

    Phi_edges = np.zeros((n_edges, p_total), dtype=float)
    off_mask = ~is_self
    if np.any(off_mask):
        psi_r_off = P_dr[row_ids[off_mask]]
        dx_off = dx_norm[off_mask]
        for a in range(d):
            Phi_edges[off_mask, a * p_drift : (a + 1) * p_drift] = psi_r_off * dx_off[:, a : a + 1]
    if np.any(is_self):
        Phi_edges[is_self, d * p_drift :] = P_sf[row_ids[is_self]]

    edge_norms = np.linalg.norm(Phi_edges, axis=1)
    max_feat_norm = _up1(float(np.max(edge_norms))) if n_edges > 0 else 0.0
    if not math.isfinite(max_feat_norm):
        raise ValueError("Non-finite edge feature norm encountered.")

    return TransitionEdgeFeatureTable(
        n_states=N,
        dim=d,
        n_edges=n_edges,
        p_drift=p_drift,
        p_self=p_self,
        p_total=p_total,
        h_med=float(h_med),
        self_base_logit=float(self_base_logit),
        support_csr=S_csr,
        row_ids=row_ids,
        col_ids=col_ids,
        is_self=is_self,
        dx_norm=dx_norm,
        base_logits=base_logits,
        Phi_edges=Phi_edges,
        max_step_norm_normalized=max_step_norm,
        max_edge_feature_l2_norm=max_feat_norm,
        build_ms=1000.0 * (time.perf_counter() - t0),
    )
