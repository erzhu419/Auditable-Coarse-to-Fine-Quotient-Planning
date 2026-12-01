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
     - With no verified chronological prefix, the planner uses tabular KT cost and tabular transitions.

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

from dataclasses import dataclass, field
from itertools import accumulate
from fractions import Fraction
import math
import time
from typing import Dict, List, Optional, Tuple

import numpy as np
import scipy.linalg as la
import scipy.sparse as sp
import scipy.sparse.linalg as spla
from scipy.spatial import cKDTree

from learned_portal_phase3.spql_core import (
    ETA_SUB_F64,
    EmpiricalTrajectoryDataset,
    U_MACH_F64,
    UnknownDiscreteKLEnv,
    _up1,
    _up2,
    build_pac_mmatrix_pair,
    discover_spectral_portals_from_trajectories,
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
    nystrom_tail_sd: np.ndarray     # (N,) certified root residual plus feature error, or +inf if verification failed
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


@dataclass(frozen=True)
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
    _windows: Optional[Tuple[range, range]] = field(default=None, init=False, repr=False, compare=False)

    @classmethod
    def _from_collection(
        cls,
        prefix: EmpiricalTrajectoryDataset,
        suffix: EmpiricalTrajectoryDataset,
        full: EmpiricalTrajectoryDataset,
        prefix_steps: int,
        suffix_steps: int,
    ) -> ChronologicalSplitDataset:
        split = cls(prefix, suffix, full, prefix_steps, suffix_steps)
        # Both collectors assign each interaction index to exactly one window.
        object.__setattr__(split, "_windows", (range(prefix_steps), range(prefix_steps, prefix_steps + suffix_steps)))
        split.verify()
        return split

    def verify(self) -> None:
        """Verify collector provenance, window lengths, and independent count storage."""
        prefix, suffix, full = self.warmup_dataset, self.inference_dataset, self.full_dataset
        _require_independent_datasets(prefix, suffix)
        _require_independent_datasets(prefix, full)
        _require_independent_datasets(suffix, full)
        stop = self.warmup_budget_steps + self.inference_budget_steps
        if (
            self.warmup_budget_steps <= 0
            or self.inference_budget_steps <= 0
            or self._windows != (range(self.warmup_budget_steps), range(self.warmup_budget_steps, stop))
            or (prefix.total_steps, suffix.total_steps, full.total_steps)
            != (self.warmup_budget_steps, self.inference_budget_steps, stop)
        ):
            raise ValueError("Chronological split requires verified disjoint collection windows.")

        for window in (prefix, suffix):
            if (window.n_states, window.q_min, window.q_max, window.lam) != (
                full.n_states, full.q_min, full.q_max, full.lam
            ):
                raise ValueError("Split datasets must share state and cost parameters.")
            if int(np.sum(window.visit_counts)) > window.total_steps:
                raise ValueError("Logged visits exceed the interaction window.")
        if (
            not np.array_equal(prefix.visit_counts + suffix.visit_counts, full.visit_counts)
            or (prefix.trans_counts + suffix.trans_counts != full.trans_counts).nnz
        ):
            raise ValueError("Full counts must equal the sum of the disjoint windows.")

    def resolve(
        self,
        inference: EmpiricalTrajectoryDataset,
        warmup: Optional[EmpiricalTrajectoryDataset] = None,
        full: Optional[EmpiricalTrajectoryDataset] = None,
    ) -> Tuple[EmpiricalTrajectoryDataset, EmpiricalTrajectoryDataset]:
        self.verify()
        if (
            inference is not self.inference_dataset
            or (warmup is not None and warmup is not self.warmup_dataset)
            or (full is not None and full is not self.full_dataset)
        ):
            raise ValueError("Datasets must match the verified chronological split.")
        return self.warmup_dataset, self.full_dataset


def _require_independent_datasets(first: EmpiricalTrajectoryDataset, second: EmpiricalTrajectoryDataset) -> None:
    if first is second or first.trans_counts is second.trans_counts:
        raise ValueError("Aliased chronological datasets.")
    for field_name in ("visit_counts", "cost_sums"):
        left, right = getattr(first, field_name), getattr(second, field_name)
        if left is right or np.shares_memory(left, right):
            raise ValueError(f"Aliased chronological dataset {field_name}.")
    for field_name in ("data", "indices", "indptr"):
        left, right = getattr(first.trans_counts, field_name), getattr(second.trans_counts, field_name)
        if left is right or np.shares_memory(left, right):
            raise ValueError(f"Aliased chronological transition count {field_name}.")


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


_DYADIC_BITS = 53
_DYADIC_SCALE = 1 << _DYADIC_BITS


def _dyadic_cumulative_weights(weights):
    ratios = [float(weight).as_integer_ratio() for weight in weights]
    scale = max(den.bit_length() - 1 for _, den in ratios)
    return tuple(accumulate(num << (scale - (den.bit_length() - 1)) for num, den in ratios))


def _ratio_float_bounds(num, den):
    nearest = num / den
    near_num, near_den = nearest.as_integer_ratio()
    comparison = near_num * den - num * near_den
    lo = math.nextafter(nearest, -math.inf) if comparison > 0 else nearest
    hi = math.nextafter(nearest, math.inf) if comparison < 0 else nearest
    return lo, hi


@dataclass(frozen=True)
class _ExactCategoricalRow:
    columns: np.ndarray
    cumulative: Tuple[int, ...]
    total: int
    cdf_lo: np.ndarray
    cdf_hi: np.ndarray


def _build_exact_categorical_table(P_csr):
    """Build exact row weights from the positive binary64 entries of a CSR kernel."""
    if not P_csr.has_canonical_format:
        P_csr = P_csr.sorted_indices()
    if (not P_csr.has_canonical_format or np.any(~np.isfinite(P_csr.data))
            or np.any(P_csr.data < 0.0)):
        raise ValueError("Passive weights must be finite, nonnegative, and unique within rows.")
    table = []
    for a, b in zip(P_csr.indptr[:-1], P_csr.indptr[1:]):
        weights = P_csr.data[a:b]
        positive = weights > 0.0
        if not np.any(positive):
            raise ValueError("Every passive row must have positive mass.")
        cumulative = _dyadic_cumulative_weights(weights[positive])
        total = cumulative[-1]
        lo, hi = zip(*(_ratio_float_bounds(c, total) for c in cumulative))
        table.append(_ExactCategoricalRow(
            P_csr.indices[a:b][positive], cumulative, total, np.array(lo), np.array(hi),
        ))
    return table


def _refine_dyadic_index(cumulative, total, lo_int, rng):
    shift = _DYADIC_BITS
    while True:
        lower, upper = lo_int * total, (lo_int + 1) * total
        # Binary search for the first cumulative boundary strictly above lower.
        left, right = 0, len(cumulative) - 1
        while left < right:
            mid = (left + right) // 2
            if lower < cumulative[mid] << shift:
                right = mid
            else:
                left = mid + 1
        if upper <= cumulative[left] << shift:
            return left
        lo_int = (lo_int << _DYADIC_BITS) | int(rng.integers(0, _DYADIC_SCALE))
        shift += _DYADIC_BITS


def _sample_exact_categorical_index(row_spec, rng):
    """Sample a bin by extending the uniform dyadic cell only at a boundary."""
    u = float(rng.random())
    k0 = int(u * _DYADIC_SCALE)
    idx = int(row_spec.cdf_lo.searchsorted(u, side="right"))
    if ((idx == 0 or u >= row_spec.cdf_hi[idx - 1])
            and (idx == len(row_spec.cumulative) - 1
                 or (k0 + 1) / _DYADIC_SCALE <= row_spec.cdf_lo[idx])):
        return idx
    return _refine_dyadic_index(row_spec.cumulative, row_spec.total, k0, rng)


def _exact_cost_mixture(q_val, q_min, q_max, noise_std):
    q_min, q_max = float(q_min), float(q_max)
    qv = float(np.clip(q_val, q_min, q_max))
    if noise_std <= 0.0 or q_max <= q_min or qv == q_min or qv == q_max:
        return qv, qv, 0, 1
    eta = min(1.0, 2.0 * float(noise_std) / (q_max - q_min))
    v_lo = float(np.clip((1.0 - eta) * qv + eta * q_min, q_min, qv))
    v_hi = float(np.clip((1.0 - eta) * qv + eta * q_max, qv, q_max))
    if not q_min <= v_lo < qv < v_hi <= q_max:
        v_lo, v_hi = q_min, q_max
    p = (Fraction(qv) - Fraction(v_lo)) / (Fraction(v_hi) - Fraction(v_lo))
    return v_lo, v_hi, p.numerator, p.denominator


def _sample_cost_mixture(mixture, rng):
    lo, hi, num, den = mixture
    if num == 0:
        return lo
    k0 = int(float(rng.random()) * _DYADIC_SCALE)
    lower, upper, threshold = k0 * den, (k0 + 1) * den, num << _DYADIC_BITS
    if upper <= threshold:
        return hi
    if lower >= threshold:
        return lo
    return lo if _refine_dyadic_index((num, den), den, k0, rng) else hi


def sample_exact_unbiased_bounded_cost(q_val, q_min, q_max, noise_std, rng):
    """Return a bounded binary64 observation with exact mean equal to the clipped cost."""
    return _sample_cost_mixture(_exact_cost_mixture(q_val, q_min, q_max, noise_std), rng)


def _cost_mixtures(env):
    return [_exact_cost_mixture(q, env.q_min, env.q_max, env.cost_noise_std) for q in env.q_true]


def collect_chronological_split_passive(
    env: UnknownDiscreteKLEnv,
    total_steps: int,
    prefix_frac: float = 0.30,
    episode_len: int = 80,
    seed: int = 0,
    entry_states: Optional[np.ndarray] = None,
    ambient_reset_prob: float = 0.12,
) -> ChronologicalSplitDataset:
    """Runs Option B's exact passive trajectory generator for `total_steps`
    and partitions the single realized stream chronologically at `T_1 = int(round(prefix_frac * total_steps))`
    into `(warmup_dataset, inference_dataset, full_dataset)` with **ZERO** extra samples!
    """
    return _collect_passive_splits(
        env, total_steps, (prefix_frac,), episode_len, seed, entry_states, ambient_reset_prob,
    )[0]


def _collect_passive_splits(
    env: UnknownDiscreteKLEnv,
    total_steps: int,
    prefix_fracs: Tuple[float, ...],
    episode_len: int,
    seed: int,
    entry_states: Optional[np.ndarray] = None,
    ambient_reset_prob: float = 0.12,
) -> List[ChronologicalSplitDataset]:
    """Partition one passive stream at each requested cut."""
    if any(not 0.0 < float(frac) < 1.0 for frac in prefix_fracs):
        raise ValueError("prefix fractions must lie in (0, 1).")
    tot = int(total_steps)
    if tot < 2:
        raise ValueError(f"total_steps must be >= 2 for chronological split, got {tot}")
    cuts = [max(1, min(tot - 1, int(round(tot * float(frac))))) for frac in prefix_fracs]

    rng = np.random.default_rng(seed)
    N = env.n_states
    rows = _build_exact_categorical_table(env.P_true)
    cost_mixtures = _cost_mixtures(env)
    entry_arr = np.asarray(entry_states, dtype=np.int64) if (entry_states is not None and len(entry_states) > 0) else None

    visits = np.zeros((len(cuts), 2, N), dtype=np.int64)
    vf = np.zeros(N, dtype=np.int64)
    costs = np.zeros((len(cuts), 2, N), dtype=float)
    cf = np.zeros(N, dtype=float)
    edges = [({}, {}) for _ in cuts]
    ef: Dict[Tuple[int, int], int] = {}

    def _sample_episode_start() -> int:
        if entry_arr is not None and (rng.random() >= ambient_reset_prob):
            return int(entry_arr[int(rng.integers(0, len(entry_arr)))])
        return int(rng.integers(0, N))

    s = _sample_episode_start()
    for step in range(tot):
        if step % episode_len == 0:
            s = _sample_episode_start()

        q_obs = _sample_cost_mixture(cost_mixtures[s], rng)
        row = rows[s]
        s_nxt = int(row.columns[_sample_exact_categorical_index(row, rng)])

        vf[s] += 1
        cf[s] += q_obs
        ef[(s, s_nxt)] = ef.get((s, s_nxt), 0) + 1
        for k, cut in enumerate(cuts):
            window = int(step >= cut)
            visits[k, window, s] += 1
            costs[k, window, s] += q_obs
            window_edges = edges[k][window]
            window_edges[(s, s_nxt)] = window_edges.get((s, s_nxt), 0) + 1
        s = s_nxt

    full = EmpiricalTrajectoryDataset(N, tot, vf, _edge_dict_to_csr(ef, N), cf, env.q_min, env.q_max, env.lam)
    splits = []
    for k, cut in enumerate(cuts):
        prefix = EmpiricalTrajectoryDataset(
            N, cut, visits[k, 0].copy(), _edge_dict_to_csr(edges[k][0], N),
            costs[k, 0].copy(), env.q_min, env.q_max, env.lam,
        )
        suffix = EmpiricalTrajectoryDataset(
            N, tot - cut, visits[k, 1].copy(), _edge_dict_to_csr(edges[k][1], N),
            costs[k, 1].copy(), env.q_min, env.q_max, env.lam,
        )
        splits.append(ChronologicalSplitDataset._from_collection(prefix, suffix, full, cut, tot - cut))
    return splits


def collect_chronological_split_active(
    env: UnknownDiscreteKLEnv,
    total_steps: int,
    episode_len: int = 110,
    seed: int = 0,
    entry_states: Optional[np.ndarray] = None,
    ambient_reset_prob: float = 0.12,
    warmup_frac: float = 0.34,
) -> ChronologicalSplitDataset:
    """Runs two-phase portal-directed active acquisition with Option B's exact sensors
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

    # Phase 1: passive warmup with the same kernel and sensor as the suffix.
    split_p1 = collect_chronological_split_passive(
        env, total_steps=warm_steps, prefix_frac=0.5, episode_len=episode_len,
        seed=seed, entry_states=entry_states, ambient_reset_prob=ambient_reset_prob,
    )
    ds_warm = split_p1.full_dataset
    rem_steps = tot - warm_steps

    rng = np.random.default_rng(seed + 7919)
    N = env.n_states
    rows = _build_exact_categorical_table(env.P_true)
    cost_mixtures = _cost_mixtures(env)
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

                q_obs = _sample_cost_mixture(cost_mixtures[s], rng)
                row = rows[s]
                s_nxt = int(row.columns[_sample_exact_categorical_index(row, rng)])

                vf[s] += 1
                cf[s] += q_obs
                ef[(s, s_nxt)] = ef.get((s, s_nxt), 0) + 1

                v2[s] += 1
                c2[s] += q_obs
                e2[(s, s_nxt)] = e2.get((s, s_nxt), 0) + 1
                s = s_nxt

    ds_inf = EmpiricalTrajectoryDataset(N, rem_steps, v2, _edge_dict_to_csr(e2, N), c2, env.q_min, env.q_max, env.lam)
    ds_full = EmpiricalTrajectoryDataset(N, tot, vf, _edge_dict_to_csr(ef, N), cf, env.q_min, env.q_max, env.lam)
    return ChronologicalSplitDataset._from_collection(ds_warm, ds_inf, ds_full, warm_steps, rem_steps)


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
    # Power-of-two scaling preserves the lattice geometry and avoids overflow.
    _, exponent = math.frexp(float(np.max(np.abs(X))))
    X_scaled = np.ldexp(X, -exponent)
    center = np.mean(X_scaled, axis=0, keepdims=True)
    first = int(np.argmin(np.hypot.reduce(X_scaled - center, axis=1)))
    idx = np.empty(p, dtype=np.int64)
    idx[0] = first
    min_dist = np.hypot.reduce(X_scaled - X_scaled[first], axis=1)
    min_dist[first] = -1.0
    for k in range(1, p):
        nxt = int(np.argmax(min_dist))
        idx[k] = nxt
        dist = np.hypot.reduce(X_scaled - X_scaled[nxt], axis=1)
        min_dist = np.minimum(min_dist, dist)
        min_dist[nxt] = -1.0
    return idx


def _scaled_l2_bounds(values: np.ndarray) -> Tuple[np.ndarray, np.ndarray]:
    """Outward Euclidean norm on the last axis, using the maximum magnitude as scale."""
    mag = np.abs(values)
    scale = np.max(mag, axis=-1)
    with np.errstate(over="ignore", under="ignore", invalid="ignore"):
        normalized = mag / np.where((scale > 0.0) & np.isfinite(scale), scale, 1.0)[..., None]
        unit_norm = np.sqrt(np.sum(normalized * normalized, axis=-1))
        # Every nonzero normalized vector has a unit entry. Dropped subnormal
        # terms therefore fit inside the relative roundoff allowance.
        pad = (2.0 * values.shape[-1] + 8.0) * U_MACH_F64
        lo = np.nextafter(scale * (unit_norm * (1.0 - pad)), -np.inf)
        hi = np.nextafter(scale * (unit_norm * (1.0 + pad)), np.inf)
    return np.maximum(0.0, lo), np.where(scale == 0.0, 0.0, hi)


def _exp_neg_bounds(x: np.ndarray) -> Tuple[np.ndarray, np.ndarray]:
    """Enclose exp(-x) for 0 <= x <= 64 by positive Taylor sums and squaring."""
    _, exponent = np.frexp(x)
    shifts = np.maximum(0, exponent + 1)
    y = np.ldexp(x, -shifts)
    poly = np.ones_like(y)
    for k in range(16, 0, -1):
        poly = 1.0 + (y / k) * poly
    # y <= 1/2, so the omitted tail is < 2^-60. Positive Horner has
    # 48 roundings, and the allowance also covers subnormal y.
    pad = 64.0 * U_MACH_F64 * poly + 2.0**-60
    lo = np.nextafter(1.0 / np.nextafter(poly + pad, np.inf), 0.0)
    hi = np.nextafter(1.0 / np.nextafter(poly - pad, 0.0), np.inf)
    for k in range(int(np.max(shifts))):
        active = shifts > k
        lo = np.where(active, np.nextafter(lo * lo, 0.0), lo)
        hi = np.where(active, np.nextafter(hi * hi, np.inf), hi)
    return lo, np.minimum(1.0, hi)


def _eval_normalized_kernel(
    X1: np.ndarray,
    X2: np.ndarray,
    kernel_kind: str,
    lengthscale: float,
    c0_sq: float,
) -> Tuple[np.ndarray, np.ndarray]:
    """Return a kernel approximation and a verified entrywise absolute error."""
    if kernel_kind not in ("rbf", "matern32", "matern52"):
        raise ValueError(f"Unknown kernel_kind: {kernel_kind}")

    # The kernels decrease with radius. Saturating scaled differences at 64
    # gives a finite upper bound on the kernel even at unrepresentable radii.
    cap = 64.0
    a, b = X1[:, None, :], X2[None, :, :]
    with np.errstate(over="ignore", under="ignore"):
        diff = np.abs(a - b)
        overflow = np.isinf(diff)
        if np.any(overflow):
            diff = np.where(overflow, np.abs(0.5 * a - 0.5 * b), diff)
        diff_lo = np.maximum(0.0, np.nextafter(diff, 0.0))
        diff_hi = np.nextafter(diff, np.inf)
        multiplier = np.where(overflow, 2.0, 1.0)
        scaled_lo = np.maximum(0.0, np.nextafter(np.nextafter(diff_lo / lengthscale, 0.0) * multiplier, 0.0))
        scaled_hi = np.where(a == b, 0.0, np.nextafter(np.nextafter(diff_hi / lengthscale, np.inf) * multiplier, np.inf))
    radius_lo, _ = _scaled_l2_bounds(np.minimum(cap, scaled_lo))
    _, radius_hi = _scaled_l2_bounds(np.minimum(cap, scaled_hi))
    radius_hi = np.where(np.any(scaled_hi >= cap, axis=-1), np.inf, radius_hi)

    if kernel_kind == "rbf":
        # Evaluate the decay at enclosing distances. Exponents above the
        # series range use exp(-64) as an upper bound and zero as a lower bound.
        r_lo, r_hi = np.minimum(cap, radius_lo), np.minimum(cap, radius_hi)
        u_lo = np.nextafter(0.5 * np.nextafter(r_lo * r_lo, 0.0), 0.0)
        u_hi = np.nextafter(0.5 * np.nextafter(r_hi * r_hi, np.inf), np.inf)
        lo, _ = _exp_neg_bounds(np.minimum(cap, u_hi))
        _, hi = _exp_neg_bounds(np.minimum(cap, u_lo))
        lo = np.where(u_hi > cap, 0.0, lo)
    else:
        root = math.sqrt(3.0 if kernel_kind == "matern32" else 5.0)

        u_lo = np.nextafter(np.minimum(cap, radius_lo) * math.nextafter(root, 0.0), 0.0)
        u_hi = np.nextafter(np.minimum(cap, radius_hi) * math.nextafter(root, math.inf), np.inf)
        u_lo, u_hi = np.minimum(cap, u_lo), np.minimum(cap, u_hi)
        lo_exp, _ = _exp_neg_bounds(u_hi)
        _, hi_exp = _exp_neg_bounds(u_lo)
        poly_lo, poly_hi = np.nextafter(1.0 + u_hi, 0.0), np.nextafter(1.0 + u_lo, np.inf)
        if kernel_kind == "matern52":
            sq_at_hi_lo = np.nextafter(u_hi * u_hi, 0.0)
            sq_at_lo_hi = np.nextafter(u_lo * u_lo, np.inf)
            poly_lo = np.nextafter(poly_lo + np.nextafter(sq_at_hi_lo / 3.0, 0.0), 0.0)
            poly_hi = np.nextafter(poly_hi + np.nextafter(sq_at_lo_hi / 3.0, np.inf), np.inf)
        lo = np.where(u_hi >= cap, 0.0, np.nextafter(poly_lo * lo_exp, 0.0))
        hi = np.minimum(1.0, np.nextafter(poly_hi * hi_exp, np.inf))

    if c0_sq > 0.0:
        # k_normalized = 1 - (1 - k) / (1 + c0_sq).
        den = 1.0 + c0_sq
        den_lo, den_hi = math.nextafter(den, 0.0), math.nextafter(den, math.inf)
        lo = np.maximum(0.0, np.nextafter(1.0 - np.nextafter(np.nextafter(1.0 - lo, np.inf) / den_lo, np.inf), 0.0))
        hi = np.minimum(1.0, np.nextafter(1.0 - np.nextafter(np.nextafter(1.0 - hi, 0.0) / den_hi, 0.0), np.inf))
    same = np.all(a == b, axis=-1)
    lo, hi = np.where(same, 1.0, lo), np.where(same, 1.0, hi)
    approx = 0.5 * (lo + hi)
    error = np.nextafter(np.maximum(approx - lo, hi - approx), np.inf)
    return approx, error


def _kernel_gram_upper(K: np.ndarray, K_err: np.ndarray, A: np.ndarray, center: float = 1.0) -> float:
    """Enclose the largest eigenvalue of A.T @ K_exact @ A."""
    p_z, p_eff = A.shape
    abs_A = np.abs(A)
    gram = A.T @ (K @ A)
    abs_product = abs_A.T @ (np.abs(K) @ abs_A)
    kern_product = abs_A.T @ (K_err @ abs_A)
    pad = (4.0 * p_z + 8.0) * U_MACH_F64
    err = np.nextafter(
        pad * abs_product + (1.0 + pad) * kern_product
        + p_z * ETA_SUB_F64 * (1.0 + np.sum(abs_A, axis=0)[:, None]),
        np.inf,
    )
    _, residual_hi = _scaled_l2_bounds((gram - center * np.eye(p_eff)).ravel())
    _, error_hi = _scaled_l2_bounds(err.ravel())
    residual_hi = _up1(float(residual_hi) * (1.0 + 2.0 * U_MACH_F64) + p_eff * ETA_SUB_F64)
    return _up2(center + _up1(residual_hi + float(error_hi)))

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

    def fallback() -> SpatialKrigingBasis:
        return SpatialKrigingBasis(
            N, d, p_z, 1, kernel_kind, float(lengthscale), float(c0_sq), z_idx,
            np.zeros((N, 1)), np.full(N, np.inf), 0.0, np.inf, np.inf,
            1000.0 * (time.perf_counter() - t0),
        )

    K_zz, err_zz = _eval_normalized_kernel(Z, Z, kernel_kind, lengthscale, c0_sq)
    if np.any(~np.isfinite(K_zz)) or np.any(~np.isfinite(err_zz)):
        return fallback()
    try:
        vals, vecs = la.eigh(K_zz)
    except la.LinAlgError:
        return fallback()
    cutoff = float(eig_rel_cutoff) * max(1.0, float(np.max(vals)))
    keep = (vals > 0.0) & (vals > cutoff)
    if not np.any(keep):
        return fallback()

    A0 = _canonical_sign_columns(vecs[:, keep]) * (1.0 / np.sqrt(vals[keep]))[None, :]
    p_eff = int(A0.shape[1])
    gram_hi = _kernel_gram_upper(K_zz, err_zz, A0)
    if not math.isfinite(gram_hi):
        return fallback()
    # Verify the stored, rounded coefficients after contraction. A bound on
    # ||A.T K A - I|| alone cannot show a strict contraction, so use a shifted
    # identity to turn the same residual enclosure into a one-sided check.
    slack = gram_hi - 1.0
    gram_scale = _up2(math.sqrt(gram_hi) * (1.0 + slack + 8.0 * U_MACH_F64))
    A_cert = A0 / gram_scale
    if not _kernel_gram_upper(K_zz, err_zz, A_cert, center=(1.0 / gram_scale)**2) <= 1.0:
        return fallback()

    Psi = np.empty((N, p_eff))
    psi_entry_err = np.empty_like(Psi)
    abs_A_cert = np.abs(A_cert)
    pad = (2.0 * p_z + 8.0) * U_MACH_F64
    for start in range(0, N, 512):
        rows = slice(start, start + 512)
        K_xz, err_xz = _eval_normalized_kernel(X[rows], Z, kernel_kind, lengthscale, c0_sq)
        Psi[rows] = K_xz @ A_cert
        psi_entry_err[rows] = np.nextafter(
            pad * (np.abs(K_xz) @ abs_A_cert)
            + (1.0 + pad) * (err_xz @ abs_A_cert) + p_z * ETA_SUB_F64,
            np.inf,
        )
    _, psi_err_l2_hi = _scaled_l2_bounds(psi_entry_err)
    # A_cert is a contraction in the landmark RKHS. For the exact projected
    # features, K - Psi_exact Psi_exact.T is PSD and its diagonal is
    # 1 - ||Psi_exact[i]||^2. Add the stored feature error via the triangle inequality.
    psi_exact_abs_lo = np.maximum(0.0, np.nextafter(np.abs(Psi) - psi_entry_err, 0.0))
    psi_norm_lo, _ = _scaled_l2_bounds(psi_exact_abs_lo)
    sq_lo = np.nextafter(psi_norm_lo * psi_norm_lo, 0.0)
    if np.any(~np.isfinite(psi_err_l2_hi)) or np.any(sq_lo > 1.0):
        return fallback()
    rem_hi = np.nextafter(1.0 - sq_lo, np.inf)
    tail_sd = np.nextafter(np.nextafter(np.sqrt(rem_hi), np.inf) + psi_err_l2_hi, np.inf)
    if np.any(~np.isfinite(tail_sd)):
        return fallback()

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
    N, dim = X.shape
    states = np.arange(N, dtype=np.int64)
    if dim == 0:
        return sp.csr_matrix(np.ones((N, N), dtype=float))

    # A Euclidean neighbor differs by at most r_max along every axis.
    # Sort along the widest axis and round each search endpoint upward.
    # An overflowing endpoint only enlarges the candidate set.
    with np.errstate(over="ignore", under="ignore"):
        axis = int(np.argmax(X.max(axis=0) - X.min(axis=0)))
        order = np.argsort(X[:, axis], kind="stable")
        x_axis = X[order, axis]
        upper = x_axis if r_max == 0.0 else np.nextafter(x_axis + r_max, np.inf)
    stops = np.searchsorted(x_axis, upper, side="right")
    exact_radius_sq = Fraction(float(r_max)) ** 2
    blocks = []
    # Bound temporary storage even when the axis sweep admits dense blocks.
    block_rows = max(1, min(128, 262144 // max(1, N * dim)))
    for start in range(0, N, block_rows):
        begin = states[start:start + block_rows] + 1
        counts = stops[start:start + block_rows] - begin
        left = order[np.repeat(begin - 1, counts)]
        right = order[np.repeat(begin - (np.cumsum(counts) - counts), counts) + np.arange(counts.sum())]
        if not len(left):
            continue
        if r_max == 0.0:
            keep = np.all(X[left] == X[right], axis=1)
        else:
            # Enclose each |x-y| / r_max directly. Working in radius units
            # avoids squaring tiny or huge physical distances. A rounded
            # subtraction overflow yields [max_float, +inf] before scaling.
            with np.errstate(over="ignore", under="ignore"):
                distance = np.abs(X[left] - X[right])
                lo = np.nextafter(np.nextafter(distance, 0.0) / r_max, 0.0)
                hi = np.nextafter(np.nextafter(distance, np.inf) / r_max, np.inf)
                lo2 = np.nextafter(lo * lo, 0.0)
                hi2 = np.nextafter(hi * hi, np.inf)
                pad = (2.0 * dim + 4.0) * U_MACH_F64
                if pad >= 0.25:
                    raise ArithmeticError("Cannot enclose radius distance sum")
                sq_lo = np.nextafter(np.sum(lo2, axis=1) * (1.0 - pad), 0.0)
                sq_hi = np.nextafter(np.sum(hi2, axis=1) * (1.0 + pad), np.inf)
            keep = sq_hi <= 1.0
            for k in np.flatnonzero(~keep & (sq_lo <= 1.0)):
                keep[k] = sum(
                    (Fraction(float(a)) - Fraction(float(b))) ** 2
                    for a, b in zip(X[left[k]], X[right[k]])
                ) <= exact_radius_sq
        blocks.append(np.column_stack((left[keep], right[keep])))
    pairs = np.concatenate(blocks) if blocks else np.empty((0, 2), dtype=np.int64)
    r_idx = np.concatenate([pairs[:, 0], pairs[:, 1], states])
    c_idx = np.concatenate([pairs[:, 1], pairs[:, 0], states])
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
