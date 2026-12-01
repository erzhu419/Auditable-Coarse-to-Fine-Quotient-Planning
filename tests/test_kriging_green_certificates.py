"""Comprehensive Unit, Adversarial Curvature, Optional-Stopping Martingale Coverage,
End-to-End 0-Violation E1/E2 Certificate, Non-Smooth Cliff GoF Fallback, & Immutability Tests
for Option B (`tests/test_kriging_green_certificates.py`).
"""
from __future__ import annotations

from dataclasses import replace
from fractions import Fraction
import hashlib
import json
import math
from pathlib import Path
import subprocess
import sys

import mpmath
import numpy as np
import pytest
import scipy.linalg as la
import scipy.sparse as sp

from learned_portal_phase3 import compute_phase3_manifest
from learned_portal_phase3.kriging_green_certificates import (
    ChronologicalSplitDataset,
    KrigingGreenSPQLPlanner,
    _build_exact_categorical_table,
    _sample_exact_categorical_index,
    build_graph_green_basis,
    build_kriging_transition_certificate,
    build_local_radius_support_csr,
    build_spatial_kriging_basis,
    build_transition_edge_features,
    certify_lower_triangular_min_sv,
    certify_true_optimal_value_interval,
    certify_true_policy_value_interval,
    deserialize_policy_csr,
    collect_chronological_split_active,
    collect_chronological_split_passive,
    compute_bohning_global_hessian_bound,
    compute_kriging_cost_bounds,
    compute_median_observed_step,
    compute_row_bohning_matrix,
    compute_support_reference_step,
    evaluate_global_coupled_policy_upper_bound,
    evaluate_kriging_green_policy_upper_bound,
    serialize_policy_csr,
    sample_exact_unbiased_bounded_cost,
    verify_finite_feature_cost_contract,
    verify_finite_feature_transition_contract,
    select_public_entry_states,
    solve_multistep_optimistic_lower_bound,
    solve_whitened_with_residual_bound,
)
from learned_portal_phase3.kriging_green_certificates.kriging_transition_certificate import (
    _psi_self_concordant_hi,
    _psi_self_concordant_lo,
    _signed_row_kl_lower,
)
from learned_portal_phase3.row_confidence_study.row_kl_certificates import RowKLConfidenceTable
from learned_portal_phase3.row_confidence_study.run_fixed_data_row_confidence_study import (
    EXPECTED_P3_TOPLEVEL_SHA256,
    verify_all_baselines_untouched,
)
from learned_portal_phase3.spql_core import (
    EmpiricalTrajectoryDataset,
    UnknownDiscreteKLEnv,
    build_curved_3d_cave_env,
    build_rotated_multiroom_2d_env,
    collect_exploration_trajectories,
    collect_portal_directed_active_trajectories,
    sample_unbiased_bounded_cost,
    sample_unseen_goal_tasks,
)

ROOT = Path(__file__).resolve().parents[1]

# Frozen SHA-256 digests of Option A (`row_confidence_study`) core files at commit b19c4e4
EXPECTED_OPTION_A_CORE_FILES = (
    "learned_portal_phase3/row_confidence_study/__init__.py",
    "learned_portal_phase3/row_confidence_study/row_kl_certificates.py",
    "learned_portal_phase3/row_confidence_study/row_robust_planner.py",
    "learned_portal_phase3/row_confidence_study/run_fixed_data_row_confidence_study.py",
    "learned_portal_phase3/row_confidence_study/holdout_map.py",
    "learned_portal_phase3/row_confidence_study/run_holdout_replanning.py",
)


def build_adversarial_cliff_2d_env(seed: int = 9100, grid_n: int = 24) -> UnknownDiscreteKLEnv:
    """Constructs an adversarial non-smooth 2D environment with:
      1. Razor-sharp discontinuous checkerboard/step cliffs in cost `q^*(x)`: jumping instantaneously
         between `0.045` and `0.585` across `x_0 = 0` and `x_1 = 0`;
      2. Razor-sharp discontinuous counter-clockwise shear vortex `b^*(x)` that circulates trajectories
         directly across all four cliff fault lines (instead of pinning in corners)!
    """
    xs = np.linspace(-0.85, 0.85, grid_n)
    gx, gy = np.meshgrid(xs, xs, indexing="ij")
    pts = np.column_stack([gx.ravel(), gy.ravel()])
    N = len(pts)

    # Discontinuous quadrant / stripe cliffs in q^*(x)
    cliff_mask = ((pts[:, 0] >= 0.0) ^ (pts[:, 1] >= 0.0)) | (np.abs(pts[:, 0] - 0.35) < 0.12)
    q_true = np.where(cliff_mask, 0.585, 0.045).astype(float)
    # Counter-clockwise discontinuous shear vortex driving trajectories across x_0=0 and x_1=0!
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


# ==============================================================================
# (a) Global PSD Curvature Bound `H_ub >= -nabla^2 ell_T(theta)` Adversarial Tests
# ==============================================================================
def test_bohning_row_covariance_bound_adversarial_distributions_and_tightness():
    """Verifies `M_i >= Cov_p(Phi_i)` across 2,500 randomized adversarial distributions `p in Delta_K`
    (extreme 2-point antipodes, Dirichlet(0.01) corners, heavy-tailed features) and exact 0-gap tightness
    on symmetric 2D/3D lattice displacements.
    """
    rng = np.random.default_rng(20261201)

    # 1. Exact tightness on symmetric 2D (K=5) and 3D (K=7) lattice displacements
    for d, K in ((2, 5), (3, 7)):
        Phi_lat = np.zeros((K, d), dtype=float)
        for a in range(d):
            Phi_lat[1 + 2 * a, a] = 1.0
            Phi_lat[2 + 2 * a, a] = -1.0
        M_lat = compute_row_bohning_matrix(Phi_lat)
        assert np.allclose(M_lat, np.eye(d), atol=1e-15)
        # Adversarial antipodal distribution p = 0.5 e_{+x} + 0.5 e_{-x} achieves Var == 1.0 == M_lat[0, 0]!
        p_antipode = np.zeros(K, dtype=float)
        p_antipode[1] = 0.5
        p_antipode[2] = 0.5
        mu = p_antipode @ Phi_lat
        cov_p = (Phi_lat - mu).T @ ((Phi_lat - mu) * p_antipode[:, None])
        assert cov_p[0, 0] == pytest.approx(M_lat[0, 0], rel=0.0, abs=1e-15)

    # 2. 2,500 randomized adversarial simplex & feature trials across K in {1, 2, 3, 5, 7, 11}
    for trial in range(2500):
        K = int(rng.choice([1, 2, 3, 5, 7, 11]))
        p_dim = int(rng.integers(2, 18))
        Phi = rng.standard_normal((K, p_dim)) * float(rng.uniform(0.1, 8.0))
        M_i = compute_row_bohning_matrix(Phi)

        mode = trial % 5
        if mode == 0:
            # Worst-case 2-point boundary distribution
            i1, i2 = int(rng.integers(0, K)), int(rng.integers(0, K))
            p = np.zeros(K, dtype=float)
            w = 0.5 if trial % 10 == 0 else float(rng.uniform(0.0, 1.0))
            p[i1] += w
            p[i2] += 1.0 - w
        elif mode == 1:
            # Sparse Dirichlet(0.02) corner
            p = rng.dirichlet(np.full(K, 0.02))
        elif mode == 2:
            # Uniform
            p = np.full(K, 1.0 / K)
        elif mode == 3:
            # Softmax under extreme adversarial theta
            logits = rng.standard_normal(K) * 35.0
            logits -= np.max(logits)
            p = np.exp(logits)
            p /= np.sum(p)
        else:
            p = rng.dirichlet(np.ones(K))

        mu = p @ Phi
        diff = Phi - mu[None, :]
        cov_p = (diff * p[:, None]).T @ diff
        cov_p = 0.5 * (cov_p + cov_p.T)
        min_eig = float(np.min(la.eigvalsh(M_i - cov_p)))
        scale = max(1.0, float(la.norm(M_i, ord="fro")))
        assert min_eig >= -1e-13 * scale


def test_global_bohning_hessian_dominates_exact_softmax_hessian_for_all_theta():
    """Verifies `H_ub >= -nabla^2 ell_T(theta)` across extreme randomized `theta` vectors on a real 2D graph."""
    rng = np.random.default_rng(120199)
    env = build_rotated_multiroom_2d_env(seed=2000, grid_n=20, angle_deg=37.0, door_half_width=0.12, add_baffles=True)
    S_csr = (env.P_true > 0).astype(float).tocsr()
    S_csr.sort_indices()
    basis_dr = build_spatial_kriging_basis(env.coords, n_landmarks=10, kernel_kind="matern52", lengthscale=0.45)
    basis_sf = build_spatial_kriging_basis(env.coords, n_landmarks=3, kernel_kind="matern52", lengthscale=0.50)
    h_med = compute_median_observed_step(env.coords, env.P_true)
    et = build_transition_edge_features(S_csr, env.coords, basis_dr.Psi, h_med=h_med, Psi_self=basis_sf.Psi)

    visits = rng.integers(0, 80, size=env.n_states, dtype=np.int64)
    H_ub, _ = compute_bohning_global_hessian_bound(et, visits)

    row_starts = S_csr.indptr[:-1]
    m_edge = visits[et.row_ids].astype(float)
    for scale in (0.0, 0.2, 1.5, 8.0, 40.0):
        for _ in range(12):
            theta = rng.standard_normal(et.p_total) * scale
            logits = et.Phi_edges @ theta
            mx = np.maximum.reduceat(logits, row_starts)
            el = np.exp(logits - mx[et.row_ids])
            pr = el / np.add.reduceat(el, row_starts)[et.row_ids]
            mu = np.add.reduceat(et.Phi_edges * pr[:, None], row_starts, axis=0)
            Phi_c = et.Phi_edges - mu[et.row_ids]
            w_Phi = Phi_c * np.sqrt(m_edge * pr)[:, None]
            neg_hess = w_Phi.T @ w_Phi
            min_eig = float(np.min(la.eigvalsh(H_ub - neg_hess)))
            assert min_eig >= -1e-11 * max(1.0, float(np.trace(H_ub)))


# ==============================================================================
# (b) Basis Zero-Coordinate Isolation & Nystrom Kernel Tail Invariant Tests
# ==============================================================================
def test_graph_green_coord_free_and_spatial_nystrom_tail_certificate():
    env = build_rotated_multiroom_2d_env(seed=2001, grid_n=22, angle_deg=37.0, door_half_width=0.12, add_baffles=True)
    ds = collect_exploration_trajectories(env, total_steps=15000, episode_len=70, seed=2011)

    gb = build_graph_green_basis(ds.trans_counts, n_basis=24, kappa=0.15, power_s=1.5, laplacian_mode="sym_rw_unbiased")
    assert gb.Psi.shape == (env.n_states, 24)
    # First mode on single connected component is exact constant 1.0!
    assert np.allclose(gb.Psi[:, 0], 1.0, atol=1e-12)
    assert gb.eigenvalues[0] == pytest.approx(0.0, abs=1e-12)

    sb = build_spatial_kriging_basis(env.coords, n_landmarks=20, kernel_kind="rbf", lengthscale=0.38, c0_sq=0.25)
    # Verify exact RKHS Cauchy-Schwarz truncation inequality |f(x_i) - Psi(x_i) w^*| <= ||f||_H * tau_nys(x_i)!
    from learned_portal_phase3.kriging_green_certificates.basis_and_priors import _eval_normalized_kernel
    K_full, _ = _eval_normalized_kernel(env.coords, env.coords, "rbf", 0.38, 0.25)
    rng = np.random.default_rng(8801)
    alpha = rng.standard_normal(env.n_states)
    f_true = K_full @ alpha
    B_exact = float(np.sqrt(max(0.0, float(alpha @ f_true))))
    # Orthogonal RKHS projection onto landmark span Z
    Z = env.coords[sb.landmark_indices]
    K_zz, _ = _eval_normalized_kernel(Z, Z, "rbf", 0.38, 0.25)
    K_xz, _ = _eval_normalized_kernel(env.coords, Z, "rbf", 0.38, 0.25)
    w_proj = la.solve(sb.Psi.T @ sb.Psi + 1e-13 * np.eye(sb.n_basis), sb.Psi.T @ f_true, assume_a="pos")
    # Exact interpolant on Z: f_parallel = K_xz @ K_zz^{-1} @ f_true[landmark_indices]
    f_par = K_xz @ la.solve(K_zz + 1e-14 * np.eye(len(Z)), f_true[sb.landmark_indices], assume_a="pos")
    err_perp = np.abs(f_true - f_par)
    assert np.all(err_perp <= B_exact * sb.nystrom_tail_sd + 1e-10)
    _ = w_proj


# ==============================================================================
# (c) Time-Uniform Optional-Stopping Monte Carlo Coverage Tests (`>= 1 - delta`)
# ==============================================================================
def test_kriging_cost_martingale_optional_stopping_empirical_coverage():
    """Verifies simultaneous time-uniform optional-stopping coverage (`>= 1 - delta`) of
    `compute_kriging_cost_bounds` under adaptive UCB-like state selection and bounded sensor noise.
    """
    rng = np.random.default_rng(314159)
    N = 36
    xs = np.linspace(-0.8, 0.8, 6)
    gx, gy = np.meshgrid(xs, xs, indexing="ij")
    coords = np.column_stack([gx.ravel(), gy.ravel()])

    basis = build_spatial_kriging_basis(coords, n_landmarks=12, kernel_kind="rbf", lengthscale=0.50, c0_sq=0.25)
    p = basis.n_basis
    q_min, q_max = 0.05, 0.55
    q_mid = 0.5 * (q_min + q_max)
    # Construct exact RKHS function y^* = Psi @ w^* in [-0.20, +0.20]
    w_raw = rng.standard_normal(p)
    y_raw = basis.Psi @ w_raw
    scale = 0.18 / max(1e-9, float(np.max(np.abs(y_raw))))
    w_star = w_raw * scale
    B_q = float(np.linalg.norm(w_star)) + 1e-9
    q_true = q_mid + (basis.Psi @ w_star)
    assert np.all((q_true >= q_min) & (q_true <= q_max))

    delta_cost = 0.05
    looks = [12, 25, 50, 100, 200, 400, 800]
    n_mc = 320
    ever_violated = np.zeros(n_mc, dtype=bool)
    empty_T = sp.csr_matrix((N, N), dtype=float)

    for mc in range(n_mc):
        v_cnt = np.zeros(N, dtype=np.int64)
        c_sums = np.zeros(N, dtype=float)
        cur_t = 0
        q_ucb = np.full(N, q_max, dtype=float)
        for t_target in looks:
            for _ in range(cur_t, t_target):
                # Predictable adaptive sampling: pick state with highest upper confidence + tiny tie-break
                s = int(np.argmax(q_ucb + 1e-6 * rng.random(N)))
                v_cnt[s] += 1
                c_sums[s] += sample_unbiased_bounded_cost(float(q_true[s]), q_min, q_max, 0.18, rng)
            cur_t = t_target
            ds = EmpiricalTrajectoryDataset(N, cur_t, v_cnt.copy(), empty_T, c_sums.copy(), q_min, q_max, 1.0)
            cert = compute_kriging_cost_bounds(
                ds, basis.Psi, B_q=B_q, eps_trunc_q=0.0, nystrom_tail_sd=None,
                lam_reg=1.0, delta_cost=delta_cost, intersect_tabular_kt=False, enable_gof_gate=False,
            )
            q_ucb = cert.q_hi
            if np.any((q_true < cert.q_lo - 1e-14) | (q_true > cert.q_hi + 1e-14)):
                ever_violated[mc] = True
                break

    viol_rate = float(np.mean(ever_violated))
    assert viol_rate <= delta_cost + 0.015


def test_bayes_mixture_transition_supermartingale_optional_stopping_coverage():
    """Verifies simultaneous time-uniform optional-stopping coverage (`>= 1 - delta`) of
    `build_kriging_transition_certificate` (sublevel threshold, certified ellipsoid, edge `[p_lo, p_hi]`,
    and row-KL radii `r_i_kg` simultaneously across all states and stopping times!).
    """
    rng = np.random.default_rng(271828)
    grid_n = 5
    N = grid_n * grid_n
    xs = np.linspace(-0.7, 0.7, grid_n)
    gx, gy = np.meshgrid(xs, xs, indexing="ij")
    coords = np.column_stack([gx.ravel(), gy.ravel()])

    # Known 4-neighbor + self-loop support
    rows_s, cols_s = [], []
    for i in range(N):
        ix, iy = divmod(i, grid_n)
        rows_s.append(i); cols_s.append(i)
        for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            nx, ny = ix + dx, iy + dy
            if 0 <= nx < grid_n and 0 <= ny < grid_n:
                rows_s.append(i); cols_s.append(nx * grid_n + ny)
    S_csr = sp.csr_matrix((np.ones(len(rows_s)), (rows_s, cols_s)), shape=(N, N))
    S_csr.sort_indices()

    h_med = float(xs[1] - xs[0])
    p_dr, p_sf = 6, 2
    b_dr = build_spatial_kriging_basis(coords, n_landmarks=p_dr, kernel_kind="matern52", lengthscale=0.55)
    b_sf = build_spatial_kriging_basis(coords, n_landmarks=p_sf, kernel_kind="matern52", lengthscale=0.55, c0_sq=0.50)
    et = build_transition_edge_features(S_csr, coords, b_dr.Psi, h_med=h_med, Psi_self=b_sf.Psi)

    sigma0_dr, sigma0_sf = 0.25, 0.50
    prior_std = np.array([sigma0_dr] * (2 * et.p_drift) + [sigma0_sf] * et.p_self, dtype=float)
    theta_star = np.zeros(et.p_total, dtype=float)
    theta_star[: 2 * et.p_drift] = rng.standard_normal(2 * et.p_drift) * 0.08
    theta_star[2 * et.p_drift :] = np.array([-0.15, 0.12])[: et.p_self]
    B_theta = float(np.linalg.norm(theta_star / prior_std)) + 0.05

    # Ground-truth softmax transition probabilities from base_logits + Phi @ theta_star (exact 0 misspecification!)
    logits_true = et.base_logits + (et.Phi_edges @ theta_star)
    starts = S_csr.indptr[:-1]
    mx = np.maximum.reduceat(logits_true, starts)
    el = np.exp(logits_true - mx[et.row_ids])
    p_true_data = el / np.add.reduceat(el, starts)[et.row_ids]
    P_true = sp.csr_matrix((p_true_data, S_csr.indices.copy(), S_csr.indptr.copy()), shape=(N, N))
    P_true.sort_indices()

    row_cdfs = [np.cumsum(P_true.data[P_true.indptr[i] : P_true.indptr[i + 1]]) for i in range(N)]
    row_cols = [P_true.indices[P_true.indptr[i] : P_true.indptr[i + 1]] for i in range(N)]

    delta_trans = 0.05
    looks = [25, 60, 140, 320, 700]
    n_mc = 180
    ever_violated = np.zeros(n_mc, dtype=bool)
    q_dummy = np.full(N, 0.1, dtype=float)

    for mc in range(n_mc):
        v_cnt = np.zeros(N, dtype=np.int64)
        edge_counts = {}
        cur_t = 0
        s = int(rng.integers(0, N))
        for t_target in looks:
            for step in range(cur_t, t_target):
                if step % 15 == 0:
                    # Adaptive reset to least-visited state!
                    s = int(np.argmin(v_cnt + 0.1 * rng.random(N)))
                v_cnt[s] += 1
                u = float(rng.random())
                k_idx = min(int(np.searchsorted(row_cdfs[s], u, side="right")), len(row_cols[s]) - 1)
                sn = int(row_cols[s][k_idx])
                edge_counts[(s, sn)] = edge_counts.get((s, sn), 0) + 1
                s = sn
            cur_t = t_target
            ri = np.fromiter((k[0] for k in edge_counts), dtype=np.int64, count=len(edge_counts))
            ci = np.fromiter((k[1] for k in edge_counts), dtype=np.int64, count=len(edge_counts))
            vi = np.fromiter(edge_counts.values(), dtype=float, count=len(edge_counts))
            T_mat = sp.csr_matrix((vi, (ri, ci)), shape=(N, N))
            ds = EmpiricalTrajectoryDataset(N, cur_t, v_cnt.copy(), T_mat, np.zeros(N), 0.05, 0.5, 1.0)
            tc = build_kriging_transition_certificate(
                ds, coords, q_lo=q_dummy, q_hi=q_dummy,
                support_track="known_local_support", known_support_csr=S_csr,
                n_landmarks_drift=p_dr, n_landmarks_self=p_sf,
                kernel_kind="matern52", lengthscale=0.55, c0_sq=0.25,
                prior_sigma0=sigma0_dr, prior_sigma0_self=sigma0_sf,
                B_theta=B_theta, eps_logit_inf=0.0,
                delta_trans=delta_trans, enable_gof_gate=False,
            )
            p_lo_e = tc.P_lo_int_csr.data
            p_hi_e = tc.P_hi_int_csr.data
            p_hat_e = tc.kg_row_table.P_hat_csr.data
            kl_rows = np.add.reduceat(p_hat_e * (np.log(p_hat_e) - np.log(p_true_data)), starts)
            if (np.any(p_true_data < p_lo_e - 1e-14)
                    or np.any(p_true_data > p_hi_e + 1e-14)
                    or np.any(kl_rows > tc.kg_row_table.kl_radii_hi + 1e-14)):
                ever_violated[mc] = True
                break

    assert float(np.mean(ever_violated)) <= delta_trans + 0.02


# ==============================================================================
# (d) End-to-End 0-Violation E1 & E2 Tests (`L <= V* <= J <= U` at `0.0` Slack)
# ==============================================================================
def test_end_to_end_zero_violation_and_tightening_on_e1_and_e2():
    # 1. E1 2D Rotated Multiroom (Public Entry States + Chronological 20%/80% Split)
    env1 = build_rotated_multiroom_2d_env(seed=2000, grid_n=32, angle_deg=37.0, door_half_width=0.11, add_baffles=True)
    es = select_public_entry_states(env1.coords, radius=0.25)
    sp1 = collect_chronological_split_active(
        env1, total_steps=90000, episode_len=100, seed=209017, entry_states=es, ambient_reset_prob=0.12, warmup_frac=0.20
    )
    tasks1 = sample_unseen_goal_tasks(env1, n_tasks=4, seed=3000, goal_radius_nodes=5)
    sup1 = (env1.P_true > 0).astype(float).tocsr()

    planners_1 = {
        "r0": KrigingGreenSPQLPlanner(sp1.full_dataset, regime="regime_0_tabular", delta=0.05),
        "r0_ms": KrigingGreenSPQLPlanner(sp1.full_dataset, regime="regime_0_tabular_multistep", known_support_csr=sup1, delta=0.05),
        "b1": KrigingGreenSPQLPlanner(
            sp1.inference_dataset, regime="regime_b1_graph_green", known_support_csr=sup1,
            split_dataset=sp1, delta=0.05,
        ),
        "b2_2a": KrigingGreenSPQLPlanner(sp1.full_dataset, regime="regime_b2_track2a", coords=env1.coords, known_support_csr=sup1, delta=0.05),
        "b2_2b": KrigingGreenSPQLPlanner(
            sp1.inference_dataset, regime="regime_b2_track2b", coords=env1.coords,
            split_dataset=sp1, r_max=1.05 * 2.0 / 31, delta=0.05,
        ),
    }
    assert planners_1["b2_2a"].cost_cert.gof_passed and planners_1["b2_2a"].trans_cert.gof_passed
    assert planners_1["b2_2b"].cost_cert.gof_passed and planners_1["b2_2b"].trans_cert.gof_passed

    widths_r0, widths_r0_ms, widths_2a, widths_2b = [], [], [], []
    widths_2a_row = []
    lowers_r0, lowers_r0_ms, lowers_2a_direct, lowers_2a_row = [], [], [], []
    for s0, gm in tasks1:
        v_star = float(env1.true_desirability_and_value(gm, 0.0)[1][s0])
        for key, pl in planners_1.items():
            lo_pair = pl.certify_lower_bounds_pair(s0, gm, include_row_kl_bound=True)
            assert lo_pair["L_direct"] <= v_star
            assert lo_pair["L_row"] <= v_star
            rf = pl.solve_full_resolution_policy(s0, gm, precomputed_lower=lo_pair)
            rc = pl.solve_coarse_spql_policy(s0, gm, precomputed_lower=lo_pair)
            for res in (rf, rc):
                j_true = float(env1.evaluate_deployed_policy_true_cost(res["Pi_ext_csr"], gm, 0.0, s0))
                assert math.isfinite(res["L"]) and math.isfinite(j_true) and math.isfinite(res["U"])
                assert res["L"] <= v_star <= j_true <= res["U"]
                assert res["L_direct"] <= v_star
                assert res["L_row"] <= v_star
                if math.isfinite(res["U_global"]):
                    assert j_true <= res["U_global"] or res["U"] == res["U_row"]
                if res["Pi_row_csr"] is not None:
                    j_row = float(env1.evaluate_deployed_policy_true_cost(res["Pi_row_csr"], gm, 0.0, s0))
                    assert v_star <= j_row <= res["U_row"]
                if res["map_available"] and res["Pi_map_csr"] is not None:
                    j_map = float(env1.evaluate_deployed_policy_true_cost(res["Pi_map_csr"], gm, 0.0, s0))
                    assert v_star <= j_map <= res["U_map_cand"]
                    if math.isfinite(res["U_map_global"]):
                        assert j_map <= res["U_map_global"]
            if key == "r0":
                widths_r0.append(rf["width"])
                lowers_r0.append(rf["L"])
            elif key == "r0_ms":
                widths_r0_ms.append(rf["width"])
                lowers_r0_ms.append(rf["L"])
            elif key == "b2_2a":
                widths_2a.append(rf["width"])
                widths_2a_row.append(rf["width_row"])
                lowers_2a_direct.append(rf["L_direct"])
                lowers_2a_row.append(rf["L_row"])
            elif key == "b2_2b":
                widths_2b.append(rf["width"])

    assert float(np.mean(lowers_r0_ms)) > 3.0 * float(np.mean(lowers_r0))
    assert float(np.mean(lowers_2a_direct)) > float(np.mean(lowers_r0_ms))
    assert float(np.mean(lowers_2a_row)) > 5.0 * float(np.mean(lowers_r0))
    assert float(np.mean(widths_2a)) < float(np.mean(widths_2a_row))
    assert float(np.mean(widths_2a)) < float(np.mean(widths_r0_ms))
    assert float(np.mean(widths_2b)) < float(np.mean(widths_r0))

    # 2. E2 3D Curved Cave
    env2 = build_curved_3d_cave_env(seed=5000, gn=22)
    sp2 = collect_chronological_split_passive(env2, total_steps=95000, prefix_frac=0.20, episode_len=90, seed=5300)
    tasks2 = sample_unseen_goal_tasks(env2, n_tasks=3, seed=5600, goal_radius_nodes=6)
    sup2 = (env2.P_true > 0).astype(float).tocsr()

    pl2_r0 = KrigingGreenSPQLPlanner(sp2.full_dataset, regime="regime_0_tabular", delta=0.05)
    pl2_r0_ms = KrigingGreenSPQLPlanner(sp2.full_dataset, regime="regime_0_tabular_multistep", known_support_csr=sup2, delta=0.05)
    pl2_2a = KrigingGreenSPQLPlanner(sp2.full_dataset, regime="regime_b2_track2a", coords=env2.coords, known_support_csr=sup2, delta=0.05)
    pl2_2b = KrigingGreenSPQLPlanner(
        sp2.inference_dataset, regime="regime_b2_track2b", coords=env2.coords,
        split_dataset=sp2, r_max=1.05 * 2.0 / 21, delta=0.05,
    )

    for s0, gm in tasks2:
        v_star = float(env2.true_desirability_and_value(gm, 0.0)[1][s0])
        for pl in (pl2_r0, pl2_r0_ms, pl2_2a, pl2_2b):
            rf = pl.solve_full_resolution_policy(s0, gm)
            rc = pl.solve_coarse_spql_policy(s0, gm)
            jf = float(env2.evaluate_deployed_policy_true_cost(rf["Pi_ext_csr"], gm, 0.0, s0))
            jc = float(env2.evaluate_deployed_policy_true_cost(rc["Pi_ext_csr"], gm, 0.0, s0))
            assert rf["L"] <= v_star <= jf <= rf["U"]
            assert rc["L"] <= v_star <= jc <= rc["U"]
        assert pl2_2a.solve_full_resolution_policy(s0, gm)["width"] < pl2_r0_ms.solve_full_resolution_policy(s0, gm)["width"]


# ==============================================================================
# (e) Adversarial Non-Smooth Cliff / Step-Jump Misspecification Stress Test
# ==============================================================================
def test_adversarial_nonsmooth_cliff_triggers_gof_fallback_with_zero_violations():
    """Verifies that sharp discontinuous cost & drift cliffs automatically trigger the Goodness-of-Fit
    (GoF) safety gate in BOTH cost and transition certificates, falling back to Tabular `Row-KL cap CP`
    with 0 certificate violations at 0.0 slack!
    """
    env = build_adversarial_cliff_2d_env(seed=9100, grid_n=22)
    sp_cliff = collect_chronological_split_passive(
        env, total_steps=60000, prefix_frac=0.20, episode_len=80, seed=9200, ambient_reset_prob=1.0
    )
    tasks = sample_unseen_goal_tasks(env, n_tasks=6, seed=9300, goal_radius_nodes=5)
    sup = (env.P_true > 0).astype(float).tocsr()

    for reg in ("regime_b1_graph_green", "regime_b2_track2a", "regime_b2_track2b"):
        c_in = env.coords if "b2" in reg else None
        s_in = sup if reg in ("regime_b1_graph_green", "regime_b2_track2a") else None
        ds_in = sp_cliff.full_dataset if reg == "regime_b2_track2a" else sp_cliff.inference_dataset
        split_in = None if reg == "regime_b2_track2a" else sp_cliff
        pl = KrigingGreenSPQLPlanner(
            ds_in, regime=reg, coords=c_in, known_support_csr=s_in,
            split_dataset=split_in, r_max=1.05 * 2.0 / 21, delta=0.05,
        )

        assert pl.cost_cert.gof_fallback_triggered is True
        assert pl.cost_cert.gof_passed is False
        if pl.trans_cert is not None:
            assert pl.trans_cert.gof_fallback_triggered is True
            assert pl.trans_cert.gof_passed is False
            assert pl.kg_row_table is None

        # Verify 0 violations at 0.0 slack across all unseen goals on the adversarial cliff map!
        for s0, gm in tasks:
            v_star = float(env.true_desirability_and_value(gm, 0.0)[1][s0])
            for res in (pl.solve_full_resolution_policy(s0, gm), pl.solve_coarse_spql_policy(s0, gm)):
                j_true = float(env.evaluate_deployed_policy_true_cost(res["Pi_ext_csr"], gm, 0.0, s0))
                assert res["L"] <= v_star <= j_true <= res["U"]


# ==============================================================================
# (e2) Explicit Regression Tests for ALL Codex Forensic Audit Counterexamples (01..14)
# ==============================================================================
def test_codex_finding_05_shared_capacity_two_goal_edge_water_filling():
    """Reproduces Codex Finding 05 counterexample: 2 unobserved goal edges capped at 0.25 each,
    1 observed absorbing trap edge, shared unobserved cap rho = 0.50, q_lo = 0.1, lam = 1.0 ->
    exact V*(0) = 0.1 + ln(2) = 0.7931471805599453 (old solver gave 1.4862943611 > V*!).
    """
    N = 4  # 0: start, 1: observed trap, 2: unobs goal A, 3: unobs goal B
    S_csr = sp.csr_matrix(
        ([1.0, 1.0, 1.0, 1.0, 1.0, 1.0], ([0, 0, 0, 1, 2, 3], [1, 2, 3, 1, 2, 3])),
        shape=(N, N),
    )
    P_lo_csr = sp.csr_matrix(
        ([0.0, 0.0, 0.0, 1.0, 1.0, 1.0], ([0, 0, 0, 1, 2, 3], [1, 2, 3, 1, 2, 3])),
        shape=(N, N),
    )
    P_hi_csr = sp.csr_matrix(
        ([1.0, 0.25, 0.25, 1.0, 1.0, 1.0], ([0, 0, 0, 1, 2, 3], [1, 2, 3, 1, 2, 3])),
        shape=(N, N),
    )
    obs_sup = sp.csr_matrix(([1.0, 1.0], ([0, 1], [1, 1])), shape=(N, N))
    rho = np.array([0.50, 0.0, 0.0, 0.0], dtype=float)
    q_lo = np.full(N, 0.1, dtype=float)
    gm = np.array([False, False, True, True], dtype=bool)

    v_star_exact = 0.1 + math.log(2.0)  # 0.7931471805599453
    lo_cert, info = solve_multistep_optimistic_lower_bound(
        S_csr, P_lo_csr, P_hi_csr, q_lo=q_lo, q_min=0.1, lam=1.0,
        goal_mask=gm, s0=0, phi_goal=0.0, obs_support_csr=obs_sup, rho_unobs_hi=rho,
    )
    assert info["status"].startswith("certified_multistep")
    assert lo_cert <= v_star_exact
    assert lo_cert == pytest.approx(v_star_exact, rel=0.0, abs=1e-11)


def test_codex_finding_07_cole_hopf_upper_log_endpoint_deterministic_one_edge():
    """Reproduces Codex Finding 07 counterexample: deterministic 1-edge problem with exact V* = 1.0
    (old reversed log endpoint returned 1.0000000000000264 > 1.0!).
    """
    S_csr = sp.csr_matrix(([1.0, 1.0], ([0, 1], [1, 1])), shape=(2, 2))
    gm = np.array([False, True], dtype=bool)
    for lam in (0.1, 0.3, 0.7, 1.0, 1.7, 3.3, 10.0):
        q_lo = np.array([1.0, 1.0], dtype=float)
        lo_cert, _ = solve_multistep_optimistic_lower_bound(
            S_csr, S_csr, S_csr, q_lo=q_lo, q_min=1.0, lam=lam, goal_mask=gm, s0=0, phi_goal=0.0
        )
        assert lo_cert <= 1.0
        assert lo_cert == pytest.approx(1.0, rel=0.0, abs=1e-12)


def test_codex_finding_06_known_support_zero_mass_fallback_and_track2b_fallback():
    """Reproduces Codex Finding 06 counterexample: known-support state 0 has unobserved direct goal edge
    (0 -> 2, P* = 0.20, k = 0) and observed 2-hop edge (0 -> 1 -> 2, P* = 0.80, k = 18) with q = 0.1, lam = 1.0
    -> V*(0) = 0.17918397... < 0.200000! When GoF triggers fallback on Track 2A (or Track 2B), both L_direct
    and L_row must satisfy L <= V*(0) at 0.0 slack!
    """
    N = 10
    coords = np.column_stack([np.arange(N, dtype=float), np.zeros(N, dtype=float)])
    rows, cols, p_vals = [], [], []
    # State 0 -> {1 (0.80), 2 (0.20)}; State 1 -> {2 (1.0)}; State 2 (goal) -> {2 (1.0)}
    rows.extend([0, 0, 1, 2]); cols.extend([1, 2, 2, 2]); p_vals.extend([0.80, 0.20, 1.0, 1.0])
    # States 3..9: alternating violent drift cliff to force GoF rejection on Track 2A & Track 2B!
    for i in range(3, N):
        nb_l = i - 1
        nb_r = min(N - 1, i + 1)
        if i % 2 == 1:
            rows.extend([i, i]); cols.extend([nb_l, i]); p_vals.extend([0.98, 0.02])
        else:
            rows.extend([i, i]); cols.extend([nb_r, i]); p_vals.extend([0.98, 0.02])
    P_true = sp.csr_matrix((p_vals, (rows, cols)), shape=(N, N))
    P_true.sum_duplicates()
    P_true.sort_indices()
    S_known = (P_true > 0).astype(float).tocsr()

    # Empirical counts: k_{0, 1} = 18, k_{0, 2} = 0 (unobserved direct goal edge!); heavy counts on 3..9 cliff
    t_r, t_c, t_v = [0, 1, 2], [1, 2, 2], [18.0, 25.0, 5.0]
    v_cnt = np.zeros(N, dtype=np.int64)
    v_cnt[0], v_cnt[1], v_cnt[2] = 18, 25, 5
    for i in range(3, N):
        v_cnt[i] = 400
        nb = (i - 1) if (i % 2 == 1) else min(N - 1, i + 1)
        t_r.extend([i, i]); t_c.extend([nb, i]); t_v.extend([392.0, 8.0])
    T_full = sp.csr_matrix((t_v, (t_r, t_c)), shape=(N, N))
    T_full.sum_duplicates()
    T_full.sort_indices()

    q_true = np.full(N, 0.10, dtype=float)
    ds_full = EmpiricalTrajectoryDataset(N, int(np.sum(v_cnt)), v_cnt, T_full, v_cnt.astype(float) * 0.10, 0.10, 0.10, 1.0)

    env = UnknownDiscreteKLEnv("ZeroMassFallbackProbe", N, P_true, q_true, 0.10, 0.10, 1.0, 0.0, coords=coords)
    gm = np.zeros(N, dtype=bool)
    gm[2] = True
    v_star_0 = float(env.true_desirability_and_value(gm, 0.0)[1][0])
    assert v_star_0 == pytest.approx(0.1 - math.log(0.2 + 0.8 * math.exp(-0.1)), abs=1e-12)
    assert v_star_0 < 0.18  # ~0.179184 < 0.200000!

    pl_2a = KrigingGreenSPQLPlanner(ds_full, regime="regime_b2_track2a", coords=coords, known_support_csr=S_known, delta=0.05)
    assert pl_2a.trans_cert.gof_fallback_triggered is True
    assert pl_2a.lower_rho_unobs[0] > 0.20
    pair_2a = pl_2a.certify_lower_bounds_pair(0, gm, include_row_kl_bound=True)
    assert pair_2a["L_direct"] <= v_star_0
    assert pair_2a["L_row"] <= v_star_0

    pl_2b = KrigingGreenSPQLPlanner(
        ds_full, regime="regime_b2_track2b", coords=coords, r_max=2.1, delta=0.05,
    )
    pair_2b = pl_2b.certify_lower_bounds_pair(0, gm, include_row_kl_bound=True)
    assert pair_2b["L_direct"] <= v_star_0
    assert pair_2b["L_row"] <= v_star_0


def test_codex_finding_08_self_base_logit_neg730_and_curvature_enclosures():
    """Reproduces Codex Finding 08b & 08c counterexamples:
    1) Self-concordance curvature helpers at u = 0.00010001 and u = 0.00101 (plus dense log-grid) vs 50-dps mpmath;
    2) self_base_logit = -730 with exact theta* = 0 (true p_ii = 9.23e-318, old +700 clip returned floor 9.86e-305 > p_ii!).
    """
    mpmath.mp.dps = 50
    probe_u = np.concatenate([np.array([0.0, 1e-12, 0.00010001, 0.00101, 0.0999, 0.1001]), np.logspace(-11, 2, 160)])
    for u_val in probe_u:
        u_f = float(u_val)
        lo_got = _psi_self_concordant_lo(u_f)
        hi_got = float(_psi_self_concordant_hi(np.array([u_f]))[0])
        if u_f == 0.0:
            assert lo_got <= 1.0 <= hi_got
        else:
            um = mpmath.mpf(repr(u_f))
            exact_lo = float(2 * (um - 1 + mpmath.exp(-um)) / (um * um))
            exact_hi = float(2 * (mpmath.exp(um) - 1 - um) / (um * um))
            assert lo_got <= exact_lo, f"lo violated at u={u_f}: {lo_got} > {exact_lo}"
            assert hi_got >= exact_hi, f"hi violated at u={u_f}: {hi_got} < {exact_hi}"

    # self_base_logit = -730 probe: exact theta^* = 0 -> p^*_{0,0} = exp(-730)/(1 + exp(-730)) ~ 9.2315e-318
    coords = np.array([[0.0, 0.0], [1.0, 0.0]], dtype=float)
    S_csr = sp.csr_matrix(np.ones((2, 2), dtype=float))
    T_csr = sp.csr_matrix(([0.0, 100.0, 100.0, 0.0], ([0, 0, 1, 1], [0, 1, 0, 1])), shape=(2, 2))
    T_csr.eliminate_zeros()
    ds = EmpiricalTrajectoryDataset(2, 200, np.array([100, 100], dtype=np.int64), T_csr, np.array([10.0, 10.0]), 0.1, 0.1, 1.0)
    tc = build_kriging_transition_certificate(
        ds, coords, q_lo=np.array([0.1, 0.1]), q_hi=np.array([0.1, 0.1]),
        support_track="known_local_support", known_support_csr=S_csr,
        n_landmarks_drift=2, n_landmarks_self=0, self_base_logit=-730.0,
        eps_logit_inf=0.0, delta_trans=0.05, enable_gof_gate=True,
    )
    p_self_true = float(mpmath.exp(-730) / (1 + mpmath.exp(-730)))
    assert tc.gof_passed is True
    assert float(tc.P_lo_int_csr[0, 0]) <= p_self_true
    assert float(tc.P_lo_int_csr[1, 1]) <= p_self_true


def test_codex_finding_09_outside_support_fallback_3state_013_and_csr_alignment():
    """Reproduces Codex Finding 09 counterexample: 3-state coordinates (0, 1, 3) where warmup observes
    length-1 steps and inference logs an edge outside the declared radius 1.06, while state 0 also has an
    unobserved length-3 true edge directly to goal 2! Verifies zero IndexError and 0-slack 1-step fallback.
    """
    coords = np.array([[0.0], [1.0], [3.0]], dtype=float)
    P_true = sp.csr_matrix(
        ([0.85, 0.15, 0.50, 0.50, 1.0], ([0, 0, 1, 1, 2], [1, 2, 0, 2, 2])),
        shape=(3, 3),
    )
    T_inf = sp.csr_matrix(([15.0, 7.0, 8.0, 5.0], ([0, 1, 1, 2], [1, 0, 2, 2])), shape=(3, 3))
    ds_inf = EmpiricalTrajectoryDataset(3, 35, np.array([15, 15, 5], dtype=np.int64), T_inf, np.array([1.5, 1.5, 0.5]), 0.1, 0.1, 1.0)

    env = UnknownDiscreteKLEnv("OutsideSupport013", 3, P_true, np.full(3, 0.1), 0.1, 0.1, 1.0, 0.0, coords=coords)
    gm = np.array([False, False, True], dtype=bool)
    v_star = float(env.true_desirability_and_value(gm, 0.0)[1][0])

    pl = KrigingGreenSPQLPlanner(ds_inf, regime="regime_b2_track2b", coords=coords, r_max=1.06, delta=0.05)
    assert pl.trans_cert.invalid_support_detected is True
    assert pl.trans_cert.gof_reason == "observed_transition_outside_declared_support"
    assert pl.lower_support_csr is None
    rf = pl.solve_full_resolution_policy(0, gm, include_row_kl_lower=True)
    j_dep = float(env.evaluate_deployed_policy_true_cost(rf["Pi_ext_csr"], gm, 0.0, 0))
    assert rf["L"] <= v_star <= j_dep <= rf["U"]

    # Also verify solve_multistep_optimistic_lower_bound rejects misaligned P_lo_csr outside support_csr!
    S_small = sp.csr_matrix(([1.0, 1.0, 1.0], ([0, 1, 2], [1, 2, 2])), shape=(3, 3))
    P_lo_bad = sp.csr_matrix(([0.5, 0.5, 1.0, 1.0], ([0, 0, 1, 2], [1, 2, 2, 2])), shape=(3, 3))
    with pytest.raises(ValueError, match="outside support_csr"):
        solve_multistep_optimistic_lower_bound(S_small, P_lo_bad, S_small, np.full(3, 0.1), 0.1, 1.0, gm, 0)


def test_codex_finding_10_nondiagonal_triangular_svd_whitening():
    """Reproduces Codex Finding 10b counterexample: L = [[2, 0], [2, 2]] has min(|diag(L)|) = 2.0
    while true sigma_min(L) = sqrt(5) - 1 = 1.2360679774997898!
    """
    L = np.array([[2.0, 0.0], [2.0, 2.0]], dtype=float)
    exact_sv_min = math.sqrt(5.0) - 1.0
    sv_lo = certify_lower_triangular_min_sv(L)
    assert 0.0 < sv_lo <= exact_sv_min
    assert sv_lo == pytest.approx(exact_sv_min, rel=0.0, abs=1e-13)

    rng = np.random.default_rng(1010)
    L_inv_exact = np.array([[0.5, 0.0], [-0.5, 0.5]], dtype=float)
    for _ in range(50):
        b = rng.standard_normal(2) * 10.0
        y, err_hi = solve_whitened_with_residual_bound(L, b, sv_lo)
        true_y = L_inv_exact @ b
        assert float(np.linalg.norm(y - true_y)) <= float(err_hi[0])


def test_codex_finding_03_e1_certified_nystrom_tail_and_no_kt_gof_rejection():
    """Reproduces Codex Finding 03a & 03b counterexamples:
    1) On E1 dev seeds 2000 & 2001, the deployed B2 basis (p=96, rbf ell=0.28, B_q=0.68, eps_trunc_q=0.0)
       strictly encloses the true cost approximation residual inside B_q * basis.nystrom_tail_sd!
    2) When intersect_tabular_kt=False and GoF rejects a non-smooth cost cliff, compute_kriging_cost_bounds
       fails closed to [q_min, q_max] (NEVER returning the rejected structural interval!).
    """
    for sd in (2000, 2001):
        env = build_rotated_multiroom_2d_env(seed=sd, grid_n=40, angle_deg=37.0, door_half_width=0.10, add_baffles=True)
        basis = build_spatial_kriging_basis(env.coords, n_landmarks=96, kernel_kind="rbf", lengthscale=0.28, c0_sq=0.25)
        q_mid = 0.5 * (env.q_min + env.q_max)
        y_true = env.q_true - q_mid
        B_q = 0.68
        # Fit ridge/projection inside ||w||_2 <= B_q and verify pointwise residual <= B_q * nystrom_tail_sd!
        w_fit = la.solve(basis.Psi.T @ basis.Psi + 1e-12 * np.eye(basis.n_basis), basis.Psi.T @ y_true, assume_a="pos")
        if float(np.linalg.norm(w_fit)) > B_q:
            w_fit *= B_q / float(np.linalg.norm(w_fit))
        res_abs = np.abs(y_true - (basis.Psi @ w_fit))
        assert float(np.linalg.norm(w_fit)) <= B_q + 1e-12
        assert np.all(res_abs <= B_q * basis.nystrom_tail_sd)

    # GoF rejection with intersect_tabular_kt=False must return [q_min, q_max]!
    N_c = 16
    coords_c = np.linspace(-1.0, 1.0, N_c)[:, None]
    Psi_const = np.ones((N_c, 1), dtype=float)
    v_c = np.full(N_c, 500, dtype=np.int64)
    q_cliff = np.where(np.arange(N_c) < N_c // 2, 0.08, 0.52)
    ds_c = EmpiricalTrajectoryDataset(N_c, int(np.sum(v_c)), v_c, sp.eye(N_c, format="csr") * 500.0, v_c * q_cliff, 0.05, 0.55, 1.0)
    cc_nokt = compute_kriging_cost_bounds(
        ds_c, Psi_const, B_q=0.25, eps_trunc_q=0.0, intersect_tabular_kt=False,
        enable_gof_gate=True, coords_for_audit_patches=coords_c,
    )
    assert cc_nokt.gof_passed is False and cc_nokt.gof_fallback_triggered is True
    assert np.all(cc_nokt.q_lo == 0.05) and np.all(cc_nokt.q_hi == 0.55)


def test_codex_finding_01_blocked_diagonal_1p50_hmed_conditional_iia_and_no_warmup_fail_closed():
    """Reproduces Codex Finding 01 counterexample: on a baffled 2D map with r_max = 1.50 * h_grid
    (containing hundreds of wall-blocked candidate edges):
      (a) Calling Track 2B without warmup_dataset fails closed to fixed-candidate tabular;
      (b) Calling Track 2B with chronological warmup_dataset -> inference_dataset fits Conditional-IIA
          strictly on O_1(i) <= S*(i) (ZERO wall-blocked edges in kg_row_table!), passes GoF, and has 0 violations!
    """
    env = build_rotated_multiroom_2d_env(seed=2000, grid_n=28, angle_deg=37.0, door_half_width=0.11, add_baffles=True)
    es = select_public_entry_states(env.coords, radius=0.25)
    sp_act = collect_chronological_split_active(
        env, total_steps=75000, episode_len=100, seed=207517, entry_states=es, ambient_reset_prob=0.12, warmup_frac=0.20
    )
    r_1p50 = 1.50 * 2.0 / 27
    C_1p50 = build_local_radius_support_csr(env.coords, r_max=r_1p50)
    sup_true = (env.P_true > 0).astype(int)
    # Confirm C_1p50 genuinely contains many wall-blocked candidate edges!
    n_blocked = int(C_1p50.nnz - C_1p50.multiply(sup_true).nnz)
    assert n_blocked > 200

    # (a) Fail-closed without warmup_dataset:
    pl_nowarm = KrigingGreenSPQLPlanner(sp_act.full_dataset, regime="regime_b2_track2b", coords=env.coords, r_max=r_1p50)
    assert pl_nowarm.kg_row_table is None
    assert pl_nowarm.trans_cert.gof_reason == "track2b_requires_warmup_dataset_for_prefix_conditional_iia"

    # (b) Prefix-Frozen Conditional-IIA with warmup_dataset:
    pl_iia = KrigingGreenSPQLPlanner(
        sp_act.inference_dataset, regime="regime_b2_track2b", coords=env.coords, r_max=r_1p50,
        split_dataset=sp_act,
    )
    assert pl_iia.trans_cert.gof_passed is True
    assert pl_iia.kg_row_table is not None
    # Verify ZERO wall-blocked edges exist in kg_row_table.P_hat_csr!
    kg_sup = (pl_iia.kg_row_table.P_hat_csr > 0).astype(int)
    assert int(kg_sup.nnz - kg_sup.multiply(sup_true).nnz) == 0

    for s0, gm in sample_unseen_goal_tasks(env, n_tasks=4, seed=3100, goal_radius_nodes=5):
        vs = float(env.true_desirability_and_value(gm, 0.0)[1][s0])
        rf = pl_iia.solve_full_resolution_policy(s0, gm, include_row_kl_lower=True)
        j_dep = float(env.evaluate_deployed_policy_true_cost(rf["Pi_ext_csr"], gm, 0.0, s0))
        assert rf["L"] <= vs <= j_dep <= rf["U"]


def test_codex_finding_11_and_13_clean_map_solve_and_signed_gof_row_kl():
    """Verifies Finding 11 (Full-Res MAP candidate non-negativity & direct-solve accuracy) and
    Finding 13 (signed GoF row-KL lower bound does not clip negative summands).
    """
    from learned_portal_phase3.kriging_green_certificates.multistep_certificates_and_spql import _synthesize_clean_mmatrix_policy

    # 1. Signed GoF row-KL check: p_emp = [0.6, 0.4] on 2-state self+neighbor with large visits so r_tab ~ 0.02,
    #    where true p* = [0.58, 0.42] gives p_hi > [0.58, 0.42] and valid signed KL <= r_tab!
    coords = np.array([[0.0, 0.0], [1.0, 0.0]], dtype=float)
    S_csr = sp.csr_matrix(np.ones((2, 2), dtype=float))
    T_csr = sp.csr_matrix(([300.0, 200.0, 300.0, 200.0], ([0, 0, 1, 1], [0, 1, 1, 0])), shape=(2, 2))
    T_csr.sort_indices()
    ds = EmpiricalTrajectoryDataset(2, 1000, np.array([500, 500], dtype=np.int64), T_csr, np.array([50.0, 50.0]), 0.1, 0.1, 1.0)
    tc = build_kriging_transition_certificate(
        ds, coords, q_lo=np.array([0.1, 0.1]), q_hi=np.array([0.1, 0.1]),
        support_track="known_local_support", known_support_csr=S_csr,
        n_landmarks_drift=2, n_landmarks_self=1, self_base_logit=0.4,
        eps_logit_inf=0.0, delta_trans=0.05, enable_gof_gate=True,
    )
    assert tc.gof_passed is True

    # 2. Clean MAP candidate synthesis on 3D cave matches exact Bellman value (zero negative-entry clipping!)
    env3 = build_curved_3d_cave_env(seed=5000, gn=26)
    tasks3 = sample_unseen_goal_tasks(env3, n_tasks=3, seed=5600, goal_radius_nodes=8)
    for s0, gm in tasks3:
        Pi_map, _, _ = _synthesize_clean_mmatrix_policy(env3.P_true, env3.q_true, env3.lam, gm, s0)
        assert Pi_map is not None
        assert np.all(Pi_map.data >= 0.0)
        vs = float(env3.true_desirability_and_value(gm, 0.0)[1][s0])
        j_m = float(env3.evaluate_deployed_policy_true_cost(Pi_map, gm, 0.0, s0))
        assert j_m == pytest.approx(vs, rel=1e-9, abs=1e-9)


def _dataset_from_counts(counts, q_min=0.1, q_max=0.1, q_obs=None, budget=None):
    transitions = sp.csr_matrix(counts, dtype=float)
    visits = np.asarray(transitions.sum(axis=1)).ravel().astype(np.int64)
    steps = int(visits.sum()) if budget is None else budget
    costs = visits * (q_min if q_obs is None else q_obs)
    return EmpiricalTrajectoryDataset(len(visits), steps, visits, transitions, costs, q_min, q_max, 1.0)


def test_r01_three_step_log_requires_public_support_radius():
    coords = np.arange(3.0)[:, None]
    passive = sp.csr_matrix([[0, 0.5, 0.5], [0, 0, 1], [0, 0, 1]])
    env = UnknownDiscreteKLEnv("RadiusProbe", 3, passive, np.full(3, 0.1), 0.1, 0.1, 1.0, 0.0, coords=coords)
    split = collect_chronological_split_passive(
        env, 3, prefix_frac=2 / 3, episode_len=1, seed=20, entry_states=np.array([0]), ambient_reset_prob=0.0,
    )
    assert split.warmup_dataset.trans_counts[0, 1] == 2
    assert split.full_dataset.trans_counts[0, 1] == 3
    assert split.full_dataset.trans_counts[0, 2] == 0
    goal = np.array([False, False, True])
    v_star = env.true_desirability_and_value(goal, 0.0)[1][0]
    assert v_star == pytest.approx(0.148750520486, abs=1e-12)

    for regime in ("regime_0_tabular_multistep", "regime_b2_track2b"):
        planner = KrigingGreenSPQLPlanner(split.inference_dataset, regime=regime, coords=coords, split_dataset=split)
        assert planner.lower_support_csr is None
        bound = planner.certify_lower_bounds_pair(0, goal, include_row_kl_bound=True)
        assert bound["status"] == "same_event_1step_fallback"
        assert bound["L"] <= v_star
        if planner.trans_cert is not None:
            assert planner.trans_cert.gof_reason == "track2b_requires_public_r_max"
            assert planner.kg_row_table is None

        declared = KrigingGreenSPQLPlanner(
            split.inference_dataset, regime=regime, coords=coords, split_dataset=split, r_max=2.0,
        )
        assert declared.lower_support_csr[0, 2] > 0
        assert declared.certify_lower_bounds_pair(0, goal, include_row_kl_bound=True)["L"] <= v_star


def test_r02_near_identical_successors_preserve_transition_interval():
    coords = np.array([[0.0], [1.0], [1.0 + 2.0**-30]])
    ds = _dataset_from_counts([[0, 64, 64], [0, 1, 0], [0, 0, 1]])
    support = (ds.trans_counts > 0).astype(float)
    goal = np.array([False, True, False])
    planner = KrigingGreenSPQLPlanner(
        ds, regime="regime_b2_track2a", coords=coords, known_support_csr=support,
        n_drift_landmarks=1, B_theta=0.5, eps_logit_inf=0.0,
    )
    cert = planner.trans_cert
    assert cert.gof_passed
    phi = cert.edge_table.Phi_edges[:2, 0]
    assert 0 < phi[1] - phi[0] < 2.0**-29
    # A parameter in the declared prior ball yields a true probability below 1/2.
    true_p = 1.0 / (1.0 + math.exp(0.14 * (phi[1] - phi[0])))
    assert true_p < 0.5
    assert cert.P_lo_int_csr[0, 1] <= true_p <= cert.P_hi_int_csr[0, 1]
    assert cert.P_lo_int_csr[0, 2] <= 1.0 - true_p <= cert.P_hi_int_csr[0, 2]
    assert planner.certify_lower_bounds_pair(0, goal, include_row_kl_bound=True)["L"] <= 0.1 - math.log(true_p)


def test_r03_scaled_kernel_nystrom_enclosure_and_unverified_fallback(monkeypatch):
    from learned_portal_phase3.kriging_green_certificates import basis_and_priors as basis_module

    coords = np.array([[0.0], [1e-200]])
    basis = build_spatial_kriging_basis(coords, 1, "rbf", 1e-200, 0.0)
    k01 = math.exp(-0.5)
    kernel = np.array([[1.0, k01], [k01, 1.0]])
    assert basis.Psi[1, 0] == pytest.approx(k01, abs=1e-12)
    assert np.linalg.eigvalsh(kernel - basis.Psi @ basis.Psi.T)[0] >= 0.0
    assert basis.nystrom_tail_sd[1] >= math.sqrt(1.0 - k01**2)
    q_true = 0.290726
    q_mid = q_true + 0.19 * math.sqrt(1.0 - k01**2)
    ds = _dataset_from_counts([[10000, 0], [0, 0]], q_mid - 0.20, q_mid + 0.20, q_obs=q_mid)
    cert = compute_kriging_cost_bounds(ds, basis.Psi, B_q=0.20, nystrom_tail_sd=basis.nystrom_tail_sd)
    assert cert.q_lo[1] <= q_true <= cert.q_hi[1]

    # Subtraction overflows at this scale, though the scaled distance is exactly 2.
    x_large = np.array([[-1e308], [1e308]])
    for kind in ("rbf", "matern32", "matern52"):
        kernel_hat, kernel_err = basis_module._eval_normalized_kernel(x_large, x_large, kind, 1e308, 0.0)
        with mpmath.workdps(80):
            u = 2 * mpmath.sqrt(3 if kind == "matern32" else 5)
            if kind == "rbf":
                exact = mpmath.exp(-2)
            else:
                poly = 1 + u + (u**2 / 3 if kind == "matern52" else 0)
                exact = poly * mpmath.exp(-u)
            assert abs(mpmath.mpf(kernel_hat[0, 1]) - exact) <= kernel_err[0, 1]

    monkeypatch.setattr(basis_module, "_kernel_gram_upper", lambda *args, **kwargs: np.inf)
    rejected = build_spatial_kriging_basis(coords, 1, "rbf", 1e-200, 0.0)
    for use_kt in (True, False):
        fallback = compute_kriging_cost_bounds(
            ds, rejected.Psi, nystrom_tail_sd=rejected.nystrom_tail_sd,
            intersect_tabular_kt=use_kt, enable_gof_gate=False,
        )
        assert fallback.gof_reason == "unverified_nystrom_basis"
        np.testing.assert_array_equal(fallback.q_lo, fallback.q_lo_kt if use_kt else ds.q_min)
        np.testing.assert_array_equal(fallback.q_hi, fallback.q_hi_kt if use_kt else ds.q_max)


def test_r04_scaled_svd_and_residual_certify_tiny_triangular_inputs(monkeypatch):
    L = np.array([[3e-200]])
    B = np.array([1e-200])
    sigma_lo = certify_lower_triangular_min_sv(L)
    assert 0 < sigma_lo <= L[0, 0]
    y, err_hi = solve_whitened_with_residual_bound(L, B, sigma_lo)
    small = np.array([[6.785455551880413e-182, 0.0], [1.816813639915141e-181, 2.261619661100039e-181]])
    with mpmath.workdps(100):
        exact_y = mpmath.mpf(B[0]) / mpmath.mpf(L[0, 0])
        assert 0 < abs(exact_y - mpmath.mpf(y[0])) <= err_hi[0]
        m = mpmath.matrix(small.tolist())
        exact_sv = mpmath.sqrt(mpmath.eigsy(m.T * m, eigvals_only=True)[0])
        assert 0 < certify_lower_triangular_min_sv(small) <= exact_sv
    assert certify_lower_triangular_min_sv(np.diag([1.0, 0.0])) == 0.0

    # An exact reconstruction alone cannot trust the inflated singular value.
    monkeypatch.setattr(la, "svd", lambda *args, **kwargs: (np.array([[0.5]]), np.array([2.0]), np.array([[0.5]])))
    assert 0 < certify_lower_triangular_min_sv(np.array([[1.0]])) <= 1.0


def test_r05_goal_only_visits_preserve_empty_primal_box_bound():
    ds = _dataset_from_counts([[0, 0], [0, 3]])
    coords = np.array([[0.0], [1.0]])
    gm = np.array([False, True])
    for regime in ("regime_0_tabular_multistep", "regime_b2_track2b"):
        planner = KrigingGreenSPQLPlanner(ds, regime=regime, coords=coords, r_max=1.05)
        bound = planner.certify_lower_bounds_pair(0, gm, include_row_kl_bound=True)
        assert planner.lower_support_csr[0, 1] > 0
        assert 0 < bound["L_row"] <= 0.1
        assert bound["L_row"] == bound["L_direct"]


def test_r06_map_log_fallback_recovers_underflowed_deterministic_edge(monkeypatch):
    from learned_portal_phase3.kriging_green_certificates import multistep_certificates_and_spql as planner_module

    passive = sp.csr_matrix([[0.0, 1.0], [0.0, 1.0]])
    q = np.array([750.0, 750.0])
    gm = np.array([False, True])
    policy, z, discounted = planner_module._synthesize_clean_mmatrix_policy(passive, q, 1.0, gm, 0)
    assert discounted[0, 1] == 0.0
    assert policy[0, 1] == 1.0
    np.testing.assert_array_equal(z, [0.0, 1.0])

    monkeypatch.setattr(planner_module, "_doob_equilibrated_policy_value_in_v_space", lambda *args: np.array([0.0]))
    monkeypatch.setattr(planner_module.spla, "spsolve", lambda *args: np.array([0.0]))
    policy, z, _ = planner_module._synthesize_clean_mmatrix_policy(passive, q, 1.0, gm, 0)
    assert policy is None and z is None


def test_r07_benchmark_reports_disjoint_split_and_fit_visits(monkeypatch, tmp_path):
    from learned_portal_phase3.kriging_green_certificates import run_option_b_dev_benchmark as benchmark

    passive = sp.csr_matrix([[0, 1], [0, 1]])
    q = math.log(2.0)
    coords = np.array([[0.0, 0.0], [0.05, 0.0]])
    env = UnknownDiscreteKLEnv("Accounting", 2, passive, np.full(2, q), q, q, 1.0, 0.0, coords=coords)
    gm = np.array([False, True])

    def make_split(prefix_visits, suffix_visits, prefix_budget, suffix_budget):
        prefix = _dataset_from_counts([[0, prefix_visits], [0, 0]], q, q, budget=prefix_budget)
        suffix = _dataset_from_counts([[0, suffix_visits], [0, 0]], q, q, budget=suffix_budget)
        full = _dataset_from_counts([[0, prefix_visits + suffix_visits], [0, 0]], q, q, budget=prefix_budget + suffix_budget)
        return ChronologicalSplitDataset._from_collection(prefix, suffix, full, prefix_budget, suffix_budget)

    e1 = make_split(48_000, 156_774, 48_000, 192_000)
    e2 = make_split(92_000, 368_000, 92_000, 368_000)
    monkeypatch.setattr(benchmark, "build_rotated_multiroom_2d_env", lambda **kwargs: env)
    monkeypatch.setattr(benchmark, "build_curved_3d_cave_env", lambda **kwargs: env)
    monkeypatch.setattr(benchmark, "collect_chronological_split_active", lambda *args, **kwargs: e1)
    monkeypatch.setattr(benchmark, "collect_chronological_split_passive", lambda *args, **kwargs: e2)
    monkeypatch.setattr(benchmark, "sample_unseen_goal_tasks", lambda *args, **kwargs: [(0, gm)])

    candidates = []
    original_planner = benchmark.KrigingGreenSPQLPlanner

    def capture_planner(*args, **kwargs):
        if kwargs["regime"] == "regime_b2_track2b":
            candidates.append(kwargs["r_max"])
        return original_planner(*args, **kwargs)

    monkeypatch.setattr(benchmark, "KrigingGreenSPQLPlanner", capture_planner)
    main = benchmark._evaluate_single_seed_job({"panel": "e1_2d_active", "seed": 2000})
    ablations = {}
    for panel, seed, budget, prefix, suffix in (
        ("e1_2d_active", 2000, 240_000, 48_000, 156_774),
        ("e2_3d_passive", 5000, 460_000, 92_000, 368_000),
    ):
        raw = benchmark._evaluate_single_seed_job({"panel": panel, "seed": seed, "r_max_mult": 1.50})
        report_panel = benchmark._aggregate_panel(panel, [raw])
        ablations[panel] = report_panel
        for regime, result in report_panel["regimes"].items():
            per_seed = result["per_seed_tasks"][str(seed)]
            assert per_seed["interaction_budget_steps"] == budget
            assert per_seed["disjoint_prefix_visits"] == prefix
            assert per_seed["disjoint_suffix_visits"] == suffix
            fit = suffix if regime == "regime_b2_track2b" else prefix + suffix
            assert per_seed["regime_fit_visits"] == fit
    assert candidates == pytest.approx([1.05 * 2 / 39, 1.50 * 2 / 39, 1.50 * 2 / 37])

    half = make_split(230_000, 230_000, 230_000, 230_000)
    half = ChronologicalSplitDataset._from_collection(
        half.warmup_dataset, half.inference_dataset, e2.full_dataset, 230_000, 230_000,
    )

    def paired_splits(*args, **kwargs):
        assert kwargs["prefix_fracs"] == (0.20, 0.50)
        assert kwargs["total_steps"] == 460_000
        return e2, half

    monkeypatch.setattr(benchmark, "_collect_passive_splits", paired_splits)
    paired = benchmark._evaluate_single_seed_job({
        "panel": "e2_3d_passive", "seed": 5000, "paired_prefix_ablation": True,
    })
    paired_keys = (benchmark.KNOWN_TABULAR, benchmark.RADIUS_TABULAR, "regime_b2_track2b", benchmark.PREFIX_50_KEY)
    prefix_ablation = benchmark._aggregate_panel("e2_prefix_split_ablation_50_50", [paired], paired_keys)
    by_regime = paired["regimes"]
    a20, a50 = by_regime["regime_b2_track2b"], by_regime[benchmark.PREFIX_50_KEY]
    assert (a20["effective_config"]["prefix_frac"], a50["effective_config"]["prefix_frac"]) == (0.20, 0.50)
    assert (a20["raw_o1_hits"], a50["raw_o1_hits"]) == (368_000, 230_000)
    # A single prefix successor contributes hits but gives no conditional comparison.
    assert a20["effective_conditional_hits"] == a50["effective_conditional_hits"] == 0
    assert a20["suffix_escape_rate"] == a50["suffix_escape_rate"] == 0.0
    assert by_regime[benchmark.KNOWN_TABULAR]["effective_config"]["coords_sha256"] is None
    assert by_regime[benchmark.RADIUS_TABULAR]["effective_config"]["known_support_sha256"] is None
    for arm in (a20, a50):
        rec = arm["coarse_spql_tasks"][0]
        assert rec["L_tab_multistep"] == by_regime[benchmark.RADIUS_TABULAR]["coarse_spql_tasks"][0]["L"]
        assert rec["U_struct_row"] in tuple(info["U_struct_row"] for info in rec["candidate_breakdown"].values())
        assert rec["policy_sha256"] in paired["sealed_policy_csr_by_sha256"]
        assert rec["J_interval"][1] <= rec["U"]

    summary = json.loads(json.dumps({
        "panels": {panel: benchmark._aggregate_panel(panel, [main]) for panel in (
            "e1_2d_passive", "e1_2d_active", "e2_3d_passive", "adversarial_cliff_2d",
        )},
        "track2b_radius_1p50_ablation": ablations,
        "e2_prefix_split_ablation_50_50": prefix_ablation,
        "warmup_prefix_frac": 0.20,
        "total_zero_slack_violations": 0,
        "total_policy_evaluations": 1,
        "frozen_manifest": {"phase3_package_py_sha256": "example"},
    }, allow_nan=False))
    output = tmp_path / "REPORT_OPTION_B_DEV.md"
    benchmark._write_markdown_report(summary, output)
    markdown = output.read_text()
    assert "Interaction budget steps | Disjoint prefix visits | Disjoint suffix visits | Regime fit visits" in markdown
    assert "240,000.00 | 48,000.00 | 156,774.00 | 204,774.00" in markdown
    assert "460,000.00 | 92,000.00 | 368,000.00 | 368,000.00" in markdown
    assert "receives the full `delta=0.05` tabular budget" in markdown
    assert "in favor of the tabular baseline" in markdown
    assert "E2 Paired 20/80 and 50/50 Prefix Splits" in markdown
    assert "amortized_query_ms" in markdown


def test_r08_reject_aliased_track2b_and_route_unverified_b1_to_tabular(monkeypatch):
    from learned_portal_phase3.kriging_green_certificates import multistep_certificates_and_spql as planner_module

    ds = _dataset_from_counts([[1, 2], [0, 3]], q_max=0.3)
    coords = np.array([[0.0], [1.0]])
    for warmup in (ds, replace(ds), replace(ds, visit_counts=ds.visit_counts.view(), trans_counts=ds.trans_counts.copy())):
        with pytest.raises(ValueError, match="Aliased"):
            build_kriging_transition_certificate(
                ds, coords, np.full(2, 0.1), np.full(2, 0.3),
                support_track="unknown_support_local_radius", r_max=1.05, warmup_dataset=warmup,
            )
        with pytest.raises(ValueError, match="Aliased"):
            KrigingGreenSPQLPlanner(ds, coords=coords, r_max=1.05, warmup_dataset=warmup)

    duplicate = _dataset_from_counts([[1, 2], [0, 3]], q_max=0.3)
    full = _dataset_from_counts([[2, 4], [0, 6]], q_max=0.3)
    unverified = ChronologicalSplitDataset(duplicate, ds, full, 6, 6)
    with pytest.raises(ValueError, match="verified disjoint"):
        KrigingGreenSPQLPlanner(ds, coords=coords, r_max=1.05, split_dataset=unverified)

    def unexpected_basis(*args, **kwargs):
        pytest.fail("Unverified prefix reached the graph basis builder")

    monkeypatch.setattr(planner_module, "build_graph_green_basis", unexpected_basis)
    tabular = KrigingGreenSPQLPlanner(ds, regime="regime_0_tabular")
    for warmup in (None, duplicate):
        b1 = KrigingGreenSPQLPlanner(ds, regime="regime_b1_graph_green", warmup_dataset=warmup)
        assert b1.graph_basis is None and b1.cost_cert is None and b1.kg_row_table is None
        np.testing.assert_array_equal(b1.q_lo, tabular.q_lo)
        np.testing.assert_array_equal(b1.q_hi, tabular.q_hi)
        np.testing.assert_array_equal(b1.tabular_table.kl_radii_hi, tabular.tabular_table.kl_radii_hi)
    track2b = KrigingGreenSPQLPlanner(ds, coords=coords, r_max=1.05, warmup_dataset=duplicate)
    assert track2b.kg_row_table is None
    np.testing.assert_array_equal(track2b.tabular_table.visit_counts, ds.visit_counts)


def test_r09_signed_kl_terms_enclose_near_zero_and_mixed_sign_rows():
    counts = np.array([1.0, 127.0, 1.0, 2.0, 0.0])
    visits = np.array([128, 128, 3, 3, 3])
    ceilings = np.r_[np.nextafter(counts[:2] / visits[:2], np.inf), 0.4, 0.65, 0.0]
    lower = _signed_row_kl_lower(counts, visits, ceilings, np.array([0, 2]))
    with mpmath.workdps(100):
        for i, row in enumerate((range(2), range(2, 5))):
            exact = mpmath.mpf(0)
            for k in row:
                if counts[k] > 0:
                    emp = mpmath.mpf(counts[k]) / int(visits[k])
                    exact += emp * mpmath.log(emp / mpmath.mpf(ceilings[k]))
            assert lower[i] < 0.0
            assert mpmath.mpf(lower[i]) <= exact


# ==============================================================================
# (f) Immutability & Frozen Phase-I / Phase-II / Phase-III Check
# ==============================================================================
def test_immutability_of_all_frozen_baselines_and_sisc_check():
    manifest = compute_phase3_manifest()
    assert manifest["phase3_package_py_sha256"] == EXPECTED_P3_TOPLEVEL_SHA256
    frozen = verify_all_baselines_untouched()
    assert frozen["phase3_package_py_sha256"] == EXPECTED_P3_TOPLEVEL_SHA256

    for rel in EXPECTED_OPTION_A_CORE_FILES:
        assert (ROOT / rel).is_file()

    # Verify `git diff` on frozen directories has zero changes
    git_chk = subprocess.run(
        [
            "git", "diff", "--exit-code", "--",
            "green_response", "quotient_phase2", "learned_portal_phase3/row_confidence_study",
            "learned_portal_phase3/spql_core.py", "learned_portal_phase3/baselines_and_contracts.py",
        ],
        cwd=ROOT,
        capture_output=True,
        text=True,
        check=False,
    )
    assert git_chk.returncode == 0, git_chk.stdout + git_chk.stderr

    # Verify SISC reproduction check passes
    sisc_chk = subprocess.run(
        [sys.executable, "-B", "quotient_phase2/reproduce/run.py", "check"],
        cwd=ROOT,
        capture_output=True,
        text=True,
        check=False,
    )
    assert sisc_chk.returncode == 0, sisc_chk.stdout + sisc_chk.stderr
    assert "Sources and roster verified." in sisc_chk.stdout
    _ = hashlib



def test_b01_radius_graph_boundary_counterexample():
    x = np.array([0.8479130511848841, 0.5280743274752192, 0.046700773997172554])
    coords = np.array([x * 0.0, x / 2.0, x])
    radius_graph = build_local_radius_support_csr(coords, 1.0)
    assert radius_graph[0, 2] == radius_graph[2, 0] == 1.0
    assert build_local_radius_support_csr(coords, np.nextafter(1.0, 0.0))[0, 2] == 0.0
    assert build_local_radius_support_csr(np.array([[1e-300], [2e-300]]), 1e-300)[0, 1] == 1.0
    assert build_local_radius_support_csr(np.array([[-1e308], [1e308]]), 1e308)[0, 1] == 0.0
    duplicates = build_local_radius_support_csr(np.array([[1e308], [1e308], [0.0]]), 0.0)
    assert duplicates[0, 1] == 1.0 and duplicates[0, 2] == 0.0

    true_p = sp.csr_matrix([[0., 0., 1.]] * 3)
    env = UnknownDiscreteKLEnv("Radius boundary", 3, true_p, np.full(3, 1.05), 1.0, 1.1, 1.0, 0.0, coords)
    split = collect_chronological_split_passive(
        env, total_steps=10, prefix_frac=0.2, entry_states=np.array([2]), ambient_reset_prob=0.0,
    )
    planner = KrigingGreenSPQLPlanner(
        split.inference_dataset, coords=coords, r_max=1.0, split_dataset=split,
    )
    assert planner.trans_cert.gof_passed
    assert not planner.invalid_support_detected
    bound = planner.certify_lower_bounds_pair(0, np.array([False, False, True]), include_row_kl_bound=True)
    assert bound["L"] <= 1.05
    tabular = KrigingGreenSPQLPlanner(
        split.full_dataset, regime="regime_0_tabular_multistep_radius", coords=coords, r_max=1.0,
    )
    assert tabular.certify_lower_bound(0, np.array([False, False, True]))[0] <= 1.05


def test_b02_u_global_extreme_underflow_counterexample():
    coords = np.array([[0., 0.], [1., 0.]])
    support = sp.csr_matrix(np.ones((2, 2)))
    ds = _dataset_from_counts([[0, 1], [0, 0]])
    q = np.full(2, 0.1)
    cert = build_kriging_transition_certificate(
        ds, coords, q, q, support_track="known_local_support", known_support_csr=support,
        n_landmarks_drift=2, n_landmarks_self=0, self_base_logit=-800.0, eps_logit_inf=0.0,
        prior_sigma0=400.0, prior_sigma0_self=400.0, B_theta=2.0, delta_trans=0.05,
    )
    assert cert.gof_passed
    assert cert.kg_row_table.P_hat_csr[0, 0] == 0.0
    theta_true = np.zeros_like(cert.theta_hat)
    theta_true[-1] = 800.0
    assert np.linalg.norm(cert.L_P.T @ (theta_true - cert.theta_hat)) <= cert.ellipsoid_radius_R
    assert cert.P_lo_int_csr[0, 0] <= 0.5 <= cert.P_hi_int_csr[0, 0]
    policy = sp.csr_matrix([[0., 1.]])
    upper, info = evaluate_global_coupled_policy_upper_bound(
        cert.tabular_row_table, None, cert, policy, np.array([False, True]), 0.0, 0, 1.0,
    )
    truth = 0.1 + math.log(2.0)
    assert truth <= info["U_global"] < np.inf
    assert truth <= upper
    assert info["term2_kl_hi"] > 0.0


@pytest.mark.parametrize(("self_logit", "prior_scale"), [(-800.0, 1e100), (-800.0, 1e154), (-1e4, 1e100)])
def test_b02_extreme_prior_transition_falls_back_without_warnings(self_logit, prior_scale):
    coords = np.column_stack((np.arange(3.0), np.zeros(3)))
    support = sp.csr_matrix([[1., 1., 0.], [1., 1., 1.], [0., 0., 1.]])
    ds = _dataset_from_counts([[0, 3, 0], [1, 2, 3], [0, 0, 1]])
    q = np.full(3, 0.1)
    cert = build_kriging_transition_certificate(
        ds, coords, q, q, support_track="known_local_support", known_support_csr=support,
        n_landmarks_drift=3, n_landmarks_self=3, self_base_logit=self_logit,
        prior_sigma0=prior_scale, prior_sigma0_self=prior_scale,
    )
    assert cert.gof_fallback_triggered and cert.kg_row_table is None
    assert not cert.invalid_support_detected
    lo, hi = cert.P_lo_int_csr.toarray(), cert.P_hi_int_csr.toarray()
    truth = ds.trans_counts.toarray() / ds.visit_counts[:, None]
    assert np.all(np.isfinite(lo)) and np.all(np.isfinite(hi))
    assert np.all(lo <= truth) and np.all(truth <= hi)
    policy = sp.csr_matrix([[0., 1., 0.], [0., 0., 1.]])
    goal = np.array([False, False, True])
    upper, _ = evaluate_kriging_green_policy_upper_bound(cert.tabular_row_table, None, policy, goal, 0.0, 0, 1.0)
    assert 0.2 + math.log(2.0) <= upper < math.inf


def test_b03_multistep_lower_bound_missing_rho_unobs_counterexample():
    support = sp.csr_matrix([[0., 1., 1.], [0., 0., 1.], [0., 0., 1.]])
    empirical = sp.csr_matrix([[0., 1., 0.], [0., 0., 1.], [0., 0., 1.]])
    ones = np.ones(3)
    table = RowKLConfidenceTable(
        3, 0.05, 0.5, 3, False, False, empirical, None, np.ones(3, dtype=int),
        ones, ones, ones, ones, 0.0,
    )
    args = (support, sp.csr_matrix((3, 3)), support, ones, 1.0, 1.0, np.array([False, False, True]), 0)
    truth = 1.0 - math.log((1.0 + math.exp(-1.0)) / 2.0)
    assert solve_multistep_optimistic_lower_bound(*args, obs_row_kl_table=table)[0] <= truth
    stale_support = replace(table, known_observed_support=True)
    assert solve_multistep_optimistic_lower_bound(*args, obs_row_kl_table=stale_support)[0] <= truth
    for invalid in ([0.0], [0., 0., np.nan], [-0.01, 0., 0.], [0., 1.01, 0.]):
        with pytest.raises(ValueError, match="rho_unobs_hi"):
            solve_multistep_optimistic_lower_bound(*args, obs_row_kl_table=table, rho_unobs_hi=invalid)


@pytest.mark.parametrize("known_support", [False, True])
def test_b03_row_kl_proposal_with_zero_desirability(known_support):
    support = sp.csr_matrix([[1., 1., 0., 1.], [0., 1., 1., 0.], [0., 0., 1., 1.], [0., 0., 0., 1.]])
    empirical = sp.csr_matrix((np.ones(4), (np.arange(4), [1, 2, 3, 3])), shape=(4, 4))
    q = np.full(4, 0.2)
    radii = np.full(4, 6.0)
    table = RowKLConfidenceTable(
        4, 0.05, 0.5, 3, known_support, False, empirical, None, np.ones(4, dtype=int),
        radii, radii, q, q, 0.0,
    )
    goal = np.array([False, False, False, True])
    lower, _ = solve_multistep_optimistic_lower_bound(
        support, sp.csr_matrix((4, 4)), support, q, 0.1, 1.0, goal, 0, obs_row_kl_table=table,
    )
    assert math.isfinite(lower) and lower <= 3 * 0.2


def test_b04_cost_certificate_tiny_scale_counterexample():
    from learned_portal_phase3.kriging_green_certificates.multistep_certificates_and_spql import _coupled_cost_functional_hi

    q = 5.4e-200
    ds = _dataset_from_counts([[40]], q_min=0.0, q_max=1e-199, q_obs=q)
    cert = compute_kriging_cost_bounds(ds, np.array([[1e-200]]), B_q=0.5)
    assert cert.gof_passed
    assert cert.q_lo[0] <= q <= cert.q_hi[0]
    nu = np.array([3.0])
    assert _coupled_cost_functional_hi(cert, np.array([0]), nu, 0.0) > nu[0] * q
    for intersect in (False, True):
        overflow = compute_kriging_cost_bounds(ds, np.array([[1e308]]), B_q=0.5, intersect_tabular_kt=intersect)
        assert overflow.gof_fallback_triggered
        assert overflow.q_lo[0] <= q <= overflow.q_hi[0]


def test_b04_gof_patch_rejects_at_subnormal_residual_scale():
    from learned_portal_phase3.kriging_green_certificates.kriging_cost_certificate import _gof_ratio

    ratios = []
    for q_max in (1e-295, 1e-305):
        ds = _dataset_from_counts([[10_000]], q_min=0.0, q_max=q_max, q_obs=q_max)
        cert = compute_kriging_cost_bounds(ds, np.zeros((1, 1)), B_q=0.0, intersect_tabular_kt=False)
        assert not cert.gof_passed and cert.gof_fallback_triggered
        assert cert.gof_reason.startswith("patch_residual_ratio=")
        assert cert.q_lo[0] == 0.0 and cert.q_hi[0] == q_max
        ratios.append(cert.gof_max_patch_z_ratio)
    assert ratios[0] > 1.0 and ratios[0] == pytest.approx(ratios[1], rel=1e-10)
    assert _gof_ratio(1e-305, 0.0) == math.inf
    assert _gof_ratio(0.0, 0.0) == 0.0


def test_b05_finite_feature_cost_contract_verifier_on_dev_maps():
    cases = (
        (build_rotated_multiroom_2d_env(seed=2000, grid_n=40, angle_deg=37.0, door_half_width=0.10, add_baffles=True), 96, 0.28, 0.68),
        (build_curved_3d_cave_env(seed=5000, gn=38), 180, 0.40, 0.50),
    )
    for env, n_basis, ell, bq in cases:
        basis = build_spatial_kriging_basis(env.coords, n_basis, "rbf", ell, 0.25)
        witness = verify_finite_feature_cost_contract(
            env.q_true, 0.5 * (env.q_min + env.q_max), basis.Psi, basis.nystrom_tail_sd, bq,
        )
        assert witness["passed"], witness
        assert witness["w_norm_hi"] < bq
        assert witness["max_tail_ratio"] < 0.25


def test_b06_explicit_b_theta_2_preserved_and_effective_config_logged():
    ds = _dataset_from_counts([[1, 2], [2, 1]])
    support = sp.csr_matrix(np.ones((2, 2)))
    for dim, default in ((2, 1.4), (3, 1.3)):
        coords = np.zeros((2, dim))
        coords[1, 0] = 1.0
        planners = [
            KrigingGreenSPQLPlanner(ds, regime="regime_b2_track2a", coords=coords, known_support_csr=support, B_theta=b)
            for b in (2.0, None)
        ]
        for planner, expected in zip(planners, (2.0, default)):
            assert planner.trans_cert.B_theta == expected
            assert planner.effective_config["B_theta"] == expected
            assert planner.effective_config["dim"] == dim
            assert len(planner.config_sha256) == 64
        assert planners[0].config_sha256 != planners[1].config_sha256


def test_b09_precomputed_lower_cache_binding_and_interval_verifier():
    ds = _dataset_from_counts([[2, 3, 1], [0, 2, 3], [0, 0, 1]], 0.1, 0.5, q_obs=0.2)
    pl = KrigingGreenSPQLPlanner(ds, regime="regime_0_tabular")
    mask = np.array([False, False, True])
    lower = pl.certify_lower_bounds_pair(0, mask, include_row_kl_bound=True)
    assert len(lower["cache_key_sha256"]) == 64 and lower["lower_bound_ms"] >= 0
    other = KrigingGreenSPQLPlanner(ds, regime="regime_0_tabular", delta=0.04)
    other_data = KrigingGreenSPQLPlanner(replace(ds, total_steps=ds.total_steps + 1), regime="regime_0_tabular")
    for method in ("solve_full_resolution_policy", "solve_coarse_spql_policy"):
        mismatches = (
            (pl, 1, mask, 0.0, True), (pl, 0, ~mask, 0.0, True), (pl, 0, mask, 0.1, True),
            (pl, 0, mask, 0.0, False), (other, 0, mask, 0.0, True), (other_data, 0, mask, 0.0, True),
        )
        for planner, s0, gm, phi, row_kl in mismatches:
            with pytest.raises(ValueError, match="precomputed_lower cache key mismatch"):
                getattr(planner, method)(s0, gm, phi, precomputed_lower=lower, include_row_kl_lower=row_kl)
        with pytest.raises(ValueError, match="precomputed_lower cache key mismatch"):
            getattr(pl, method)(0, mask, precomputed_lower={})
        result = getattr(pl, method)(0, mask, precomputed_lower=lower, include_row_kl_lower=True)
        assert result["cache_key_sha256"] == lower["cache_key_sha256"]

    P = sp.csr_matrix([[0.25, 0.5, 0.25], [0.0, 0.5, 0.5], [0.0, 0.0, 1.0]])
    Pi = sp.csr_matrix([[0.0, 0.5, 0.5], [0.0, 0.25, 0.75]])
    env = UnknownDiscreteKLEnv("Verification", 3, P, np.array([0.2, 0.3, 0.3]), 0.1, 0.5, 1.0, 0.0)
    phi = 0.125
    sealed = serialize_policy_csr(Pi)
    recovered = deserialize_policy_csr(json.loads(json.dumps(sealed)))
    assert serialize_policy_csr(recovered) == sealed
    with pytest.raises(ValueError, match="digest mismatch"):
        deserialize_policy_csr({**sealed, "sha256": "wrong"})
    with mpmath.workdps(100):
        m = mpmath.mpf
        j1 = (m(0.3) + m(0.25) * mpmath.log(m(0.5)) + m(0.75) * mpmath.log(m(1.5))) / m(0.75)
        j0 = m(phi) + m(0.2) + m(0.5) * mpmath.log(2) + m(0.5) * j1
        z1 = m(0.5) / (mpmath.exp(m(0.3)) - m(0.5))
        z0 = (m(0.25) + m(0.5) * z1) / (mpmath.exp(m(0.2)) - m(0.25))
        v0 = m(phi) - mpmath.log(z0)
        # Both endpoints force the interval-verified high precision path.
        ji = certify_true_policy_value_interval(env, recovered, mask, phi, 0, endpoints=(float(j0),))
        vi = certify_true_optimal_value_interval(env, mask, phi, 0, endpoints=(float(v0),))
        assert m(ji[0]) <= j0 <= m(ji[1])
        assert m(vi[0]) <= v0 <= m(vi[1])
        assert ji[1] - ji[0] < 1e-12 and vi[1] - vi[0] < 1e-12
    assert certify_true_policy_value_interval(env, sp.csr_matrix([[1., 0., 0.], [0., 0., 1.]]), mask, 0.0, 0) == (np.inf, np.inf)
    assert certify_true_policy_value_interval(env, sp.csr_matrix([[0., 1., 0.], [1., 0., 0.]]), mask, 0.0, 0) == (np.inf, np.inf)


def test_b09_forged_query_digest_cannot_reuse_or_tamper_with_lower_bound():
    ds = _dataset_from_counts([[0, 50], [0, 10]])
    planner = KrigingGreenSPQLPlanner(ds, regime="regime_0_tabular")
    goal = np.array([False, True])
    wrong = planner.certify_lower_bounds_pair(0, goal, phi_goal=1.0)
    expected_key = planner._lower_cache_key(0, goal, 0.0, False)
    forged = {**wrong, "cache_key_sha256": expected_key}
    assert forged["L"] > 0.1
    solvers = (planner.solve_coarse_spql_policy, planner.solve_full_resolution_policy)
    for solve in solvers:
        with pytest.raises(ValueError, match="precomputed_lower cache key mismatch"):
            solve(0, goal, precomputed_lower=forged)

    correct = planner.certify_lower_bounds_pair(0, goal, phi_goal=0.0)
    assert correct["cache_key_sha256"] == expected_key
    for solve in solvers:
        with pytest.raises(ValueError, match="precomputed_lower cache key mismatch"):
            solve(0, goal, precomputed_lower=forged)
        for field in ("L", "L_direct", "L_row", "status", "lower_bound_ms"):
            tampered = correct.copy()
            tampered[field] = "forged" if field == "status" else correct[field] + 1.0
            with pytest.raises(ValueError, match="precomputed_lower cache key mismatch"):
                solve(0, goal, precomputed_lower=tampered)
        assert solve(0, goal, precomputed_lower=correct.copy())["L"] <= 0.1


def test_b09_sparse_high_precision_oracle_with_tiny_exit_mass():
    n = 66  # 65 reachable transient states and one goal.
    chain = sp.diags(np.ones(n - 1), offsets=1, shape=(n, n), format="csr")
    truth_matrix = chain.tolil()
    truth_matrix[0, 0] = truth_matrix[0, 1] = 0.5
    truth_matrix[-1, -1] = 1.0
    weights = chain[:-1].tolil()
    weights[0, 0], weights[0, 1] = 1.0, 2.0**-60
    env = UnknownDiscreteKLEnv("Tiny exit", n, truth_matrix.tocsr(), np.full(n, 0.1), 0.1, 0.1, 1.0, 0.0)
    goal = np.arange(n) == n - 1
    with mpmath.workdps(100):
        m = mpmath.mpf
        exit_prob = m(2)**-60 / (1 + m(2)**-60)
        self_prob = 1 - exit_prob
        kl = self_prob * mpmath.log(2 * self_prob) + exit_prob * mpmath.log(2 * exit_prob)
        truth = (m(0.1) + kl) / exit_prob + (n - 2) * m(0.1)
        lo, hi = certify_true_policy_value_interval(env, weights.tocsr(), goal, 0.0, 0, endpoints=(float(truth),))
        assert math.isfinite(lo) and math.isfinite(hi)
        assert m(lo) <= truth <= m(hi)
        assert hi - lo <= 2 * math.ulp(float(truth))


def test_b10_explicit_improvement_rounds_and_separate_timings(monkeypatch):
    from learned_portal_phase3.kriging_green_certificates import multistep_certificates_and_spql as module

    n = 5000
    counts = sp.csr_matrix(([20.0], ([0], [1])), shape=(n, n))
    visits = np.zeros(n, dtype=int)
    visits[0] = 20
    ds = EmpiricalTrajectoryDataset(n, 20, visits, counts, visits * 0.1, 0.1, 0.1, 1.0)
    pl = KrigingGreenSPQLPlanner(ds, regime="regime_0_tabular")
    mask = np.arange(n) != 0
    original = module.solve_kriging_green_robust_policy
    observed_rounds = []

    def capture(*args, **kwargs):
        observed_rounds.append(kwargs["improvement_rounds"])
        return original(*args, **kwargs)

    monkeypatch.setattr(module, "solve_kriging_green_robust_policy", capture)
    lo = pl.certify_lower_bounds_pair(0, mask)
    full = pl.solve_full_resolution_policy(0, mask, precomputed_lower=lo, improvement_rounds=2)
    default = pl.solve_full_resolution_policy(0, mask)
    coarse = pl.solve_coarse_spql_policy(0, mask, precomputed_lower=lo, polish_rounds=1)
    assert observed_rounds == [2, 1, 1]
    assert full["effective_improvement_rounds"] == 2
    assert full["improvement_proposals_evaluated"] == 2
    assert default["effective_improvement_rounds"] == 1
    assert coarse["effective_polish_rounds"] == 1
    for result in (full, coarse, default):
        assert result["policy_solve_ms"] >= 0.0
        assert result["single_query_ms"] == result["lower_bound_ms"] + result["policy_solve_ms"]
        assert result["amortized_query_ms"] == result["policy_solve_ms"] + 0.5 * result["lower_bound_ms"]
        assert "U_tabular_row" in result["info_row"] and "q_global_hi" in result["info_map"]
    assert full["lower_bound_ms"] == coarse["lower_bound_ms"] == lo["lower_bound_ms"]
    assert full["query_ms"] == full["policy_solve_ms"]
    assert default["query_ms"] == default["single_query_ms"]


@pytest.mark.parametrize("dim", [2, 3])
def test_b10_explicit_budget_is_shared_by_track2a_tables(monkeypatch, dim):
    from learned_portal_phase3.kriging_green_certificates import multistep_certificates_and_spql as module

    ds = _dataset_from_counts([[0, 50], [0, 10]])
    coords = np.zeros((2, dim))
    coords[1, 0] = 1.0
    planner = KrigingGreenSPQLPlanner(
        ds, regime="regime_b2_track2a", coords=coords, known_support_csr=ds.trans_counts,
    )
    assert planner.kg_row_table is not None
    kg_radius = planner.kg_row_table.kl_radii_hi[0]
    tabular_radius = planner.tabular_table.kl_radii_hi[0]
    assert kg_radius != tabular_radius
    radii_used = []
    greedy_rows = module._greedy_rows

    def capture(empirical, floors, radii, value, lam):
        radii_used.extend(radii)
        return greedy_rows(empirical, floors, radii, value, lam)

    monkeypatch.setattr(module, "_greedy_rows", capture)
    goal = np.array([False, True])
    for budget, expected in ((1, [kg_radius]), (2, [kg_radius, tabular_radius])):
        radii_used.clear()
        result = planner.solve_full_resolution_policy(0, goal, improvement_rounds=budget)
        assert result["effective_improvement_rounds"] == result["improvement_proposals_evaluated"] == budget
        assert radii_used == expected


@pytest.fixture
def round3_dev_reference(monkeypatch, tmp_path):
    from learned_portal_phase3.kriging_green_certificates import (
        run_option_b_confirmation as runner,
        run_option_b_dev_benchmark as benchmark,
    )

    dev_dir = tmp_path / runner.DEV_ROUND_ID
    dev_dir.mkdir()
    runner._write(dev_dir / "summary.json", {
        "benchmark_id": runner.DEV_ROUND_ID,
        "option_b_source_sha256": benchmark._compute_option_b_source_manifest(),
        "frozen_manifest": verify_all_baselines_untouched(),
    })
    (dev_dir / "REPORT_OPTION_B_DEV.md").write_text("# Test development reference\n")
    monkeypatch.setattr(runner, "DEV_ROUND_DIR", dev_dir)
    return dev_dir


@pytest.fixture
def dual_audited_git_repo(monkeypatch, tmp_path):
    import subprocess

    from learned_portal_phase3.kriging_green_certificates import run_option_b_confirmation as runner

    repo = tmp_path / "dual_audited_repo"
    repo.mkdir()

    def git_out(*args, text=False):
        proc = subprocess.Popen(["git", *args], cwd=repo, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
        out, _ = proc.communicate()
        if proc.returncode != 0:
            raise subprocess.CalledProcessError(proc.returncode, ["git", *args], output=out)
        return out.decode("utf-8") if text else out

    def git(*args):
        return git_out(*args, text=True).strip()

    def make_state(audited_sha, *, rounds=None, web_enabled=True, codex_enabled=True, open_issues=None):
        rows = rounds if rounds is not None else [{
            "round": 5, "commit_sha": audited_sha, "verdict": "pre_experiment_ok",
            "p0_count": 0, "p1_count": 0,
            "tests_verified": True, "tier1_verdict": "pass", "tier2_verdict": "approved",
        }]
        return {
            "loop_type": "code",
            "current_round": max((r["round"] for r in rows if type(r.get("round")) is int), default=0),
            "open_issues": [] if open_issues is None else open_issues,
            "steps": {
                "codex_audit": {"enabled": codex_enabled},
                "web_audit": {"enabled": web_enabled},
            },
            "termination": {"stop_on_verdicts": ["pass", "code_stage_complete"]},
            "rounds": rows,
        }

    git("init")
    git("config", "user.email", "test@example.com")
    git("config", "user.name", "Test User")
    (repo / "app.py").write_text("x = 1\n")
    git("add", ".")
    git("commit", "-m", "S1 dual audited code")
    s1 = git("rev-parse", "HEAD")

    (repo / "workflow").mkdir()
    (repo / "workflow" / "loop_state_code.json").write_text(json.dumps(make_state(s1)) + "\n")
    (repo / "workflow" / "notes.md").write_text("# Round 5\n")
    git("add", ".")
    git("commit", "-m", "S2 workflow metadata only")
    s2 = git("rev-parse", "HEAD")
    s2_tree = git("rev-parse", "HEAD^{tree}")

    monkeypatch.setattr(runner, "_git_output", git_out)
    gate_result = {
        "ok": True,
        "allowed": True,
        "experiment_tier": "confirmation",
        "head_sha": s2,
        "last_any_audited_sha": s1,
        "last_dual_audited_sha": s1,
        "has_head_tier1_audit": False,
        "has_head_tier2_audit": False,
        "diff_stats": {
            "head_sha": s2,
            "effective_base": s1,
            "committed_code_lines": 0,
            "dirty_code_lines": 0,
            "changed_code_lines": 0,
            "changed_code_files": [],
            "core_or_runner_files": [],
            "core_or_runner_touched": False,
        },
        "reasons": [],
    }
    return {
        "repo": repo, "git": git, "git_out": git_out, "make_state": make_state,
        "s1": s1, "s2": s2, "s2_tree": s2_tree,
        "git_identity": {"git_head_sha": s2, "git_tree_sha": s2_tree, "git_clean": True},
        "gate_result": gate_result,
        "diff_files": ["workflow/loop_state_code.json", "workflow/notes.md"],
    }


def test_b08_confirmation_seed_roster_disjointness_and_protocol_schema(monkeypatch, round3_dev_reference, tmp_path):
    from learned_portal_phase3.kriging_green_certificates import run_option_b_confirmation as runner
    from learned_portal_phase3.row_confidence_study.run_holdout_replanning import SEEDS

    hist_offsets = (0, 300, 500, 501, 502, 600, 777, 900, 1000, 7919, 240000, 240017, 247936)
    forbidden = {seed + offset for seed in (*range(2000, 2100), *range(4000, 4100), *range(5000, 5100))
                 for offset in hist_offsets}
    forbidden |= {seed + offset for seed in SEEDS for offset in (0, 300, 600, 1000, 7919)}
    forbidden |= {9100, 9200, 9300}
    protocol = runner._configuration()
    roster = protocol["map_specs"]
    assert roster == runner._derive_map_specs()
    assert [spec["map_index"] for spec in roster] == list(range(8))
    assert runner._forbidden_streams() == forbidden
    for specs in (roster, runner._derive_map_specs("a08F42")):
        streams = [spec[field] for spec in specs for field in runner.STREAM_FIELDS.values()]
        assert all(type(seed) is int and 0 <= seed < 2**31 - 1000 for seed in streams)
        assert len(set(streams)) == len(streams) == 24
        assert set(streams).isdisjoint(forbidden)
        assert set(streams).isdisjoint(range(9100, 9301))
    assert roster != runner._derive_map_specs("a08F42")
    assert runner._derive_map_specs("a08F42") == runner._derive_map_specs("a08F42")
    expected_first = hashlib.sha256(f"{runner.SEED_DOMAIN}map/0".encode("ascii")).digest()
    assert roster[0]["map_seed"] == int.from_bytes(expected_first[:8], "big") % runner.SEED_MODULUS
    with pytest.raises(ValueError, match="hex-encoded"):
        runner._derive_map_specs("xyz")

    prior_forbidden = runner._forbidden_streams()
    monkeypatch.setattr(runner, "_forbidden_streams", lambda: prior_forbidden | {roster[0]["map_seed"]})
    recovered = runner._derive_map_specs()
    retry = hashlib.sha256(f"{runner.SEED_DOMAIN}map/0:r1".encode("ascii")).digest()
    assert recovered[0]["map_seed"] == int.from_bytes(retry[:8], "big") % runner.SEED_MODULUS
    assert recovered[1:] == roster[1:]

    assert protocol["fixed_environment_and_sample"] == {
        "gn": 38, "steps_per_map": 460000, "episode_len": 100, "tasks_per_map": 24,
        "goal_radius_nodes": 12, "avoid_states": None, "delta_per_map": 0.05,
        "eps_tol": 0.15, "max_degree_bound": 8, "public_radius_mult": 1.05,
        "track2b_prefix_frac": 0.50, "full_improvement_rounds": 1, "coarse_polish_rounds": 0,
        "tie_break_rule": "row_robust_on_tie",
    }
    assert protocol["methods"] == list(runner.METHODS)
    assert "at least 7 of 8" in protocol["primary_endpoint"]["decision_rule"]
    assert "family-wise" in protocol["certificate_event_declaration"]
    package = Path(runner.__file__).parent
    option_a = package.parent / "row_confidence_study"
    expected_files = set(package.glob("*.py")) | {
        option_a / name for name in ("row_kl_certificates.py", "row_robust_planner.py",
                                     "run_fixed_data_row_confidence_study.py")
    }
    assert protocol["source_sha256"] == {
        str(path.relative_to(ROOT)): hashlib.sha256(path.read_bytes()).hexdigest() for path in expected_files
    }
    assert protocol["frozen_inputs"] == verify_all_baselines_untouched()
    assert protocol["frozen_inputs"]["phase3_package_py_sha256"] == compute_phase3_manifest()["phase3_package_py_sha256"]
    assert protocol["dev_round3_reference"] == {
        name: hashlib.sha256((round3_dev_reference / name).read_bytes()).hexdigest()
        for name in ("summary.json", "REPORT_OPTION_B_DEV.md")
    }
    assert set(protocol["runtime_versions"]) == {"python", "numpy", "scipy", "mpmath"}
    with monkeypatch.context() as bad:
        bad.setattr(runner, "verify_all_baselines_untouched",
                    lambda: {**protocol["frozen_inputs"], "p3_v1": "0" * 64})
        with pytest.raises(ValueError, match="Frozen inputs differ"):
            runner._configuration()
    with monkeypatch.context() as bad:
        original_sha = runner._sha
        bad.setattr(runner, "_sha", lambda path: "0" * 64
                    if path.name == "run_option_b_dev_benchmark.py" else original_sha(path))
        with pytest.raises(ValueError, match="certificate source changed"):
            runner._configuration()
    output = tmp_path / "frozen"
    runner.freeze(output)
    (round3_dev_reference / "REPORT_OPTION_B_DEV.md").write_text("Changed development report")
    with pytest.raises(ValueError, match="Frozen protocol does not match"):
        runner._load_protocol(output, runner._configuration)
    with monkeypatch.context() as missing:
        missing.setattr(runner, "DEV_ROUND_DIR", tmp_path / "not-generated")
        with pytest.raises(FileNotFoundError, match="Round 3 development summary and report are required"):
            runner.freeze(tmp_path / "missing-development")


def _synthetic_confirmation_env(seed, gn):
    assert seed in {71, 72} and gn == 12
    n = 16
    transitions = np.diag(np.ones(n - 1), 1) + np.diag(np.ones(n - 1), -1)
    transitions += np.eye(n) * math.exp(-1.75)
    transitions /= transitions.sum(axis=1, keepdims=True)
    env = UnknownDiscreteKLEnv("synthetic", n, sp.csr_matrix(transitions), np.full(n, 0.1),
                               0.1, 0.1, 1.0, 0.0)
    env.coords = np.column_stack((np.arange(n) * 0.16, np.full(n, seed * 0.001)))
    return env


def test_b08_b09_sealed_learner_and_independent_verifier_end_to_end_synthetic(
    monkeypatch, tmp_path, round3_dev_reference, dual_audited_git_repo,
):
    import gzip
    from io import BytesIO
    from types import SimpleNamespace
    import weakref

    from learned_portal_phase3.kriging_green_certificates import (
        run_option_b_confirmation as runner,
        verify_option_b_confirmation as verifier,
    )

    roster = [
        {"map_index": 0, "map_seed": 71, "acquisition_seed": 81, "task_seed": 95},
        {"map_index": 1, "map_seed": 72, "acquisition_seed": 82, "task_seed": 92},
    ]
    protocol = runner._configuration()
    protocol["map_specs"] = roster
    protocol["study"] = "Synthetic two-map confirmation"
    protocol["fixed_environment_and_sample"].update(
        gn=12, steps_per_map=1200, episode_len=12, tasks_per_map=2, goal_radius_nodes=2,
    )
    fixed = protocol["fixed_environment_and_sample"]

    def configuration(entropy_hex):
        assert entropy_hex == ""
        return protocol

    learner_envs = []
    replayed_maps = []

    def learner_env(seed, gn):
        env = _synthetic_confirmation_env(seed, gn)
        learner_envs.append(weakref.ref(env))
        return env

    def verifier_env(seed, gn):
        assert (tmp_path / "synthetic" / "sealed_manifest.json").exists()
        assert all(ref() is None for ref in learner_envs)
        replayed_maps.append(seed)
        return _synthetic_confirmation_env(seed, gn)

    plan = runner._plan_method

    def isolated_plan(name, split, coords, known_support, tasks, settings, policies):
        assert all(ref() is None for ref in learner_envs)
        assert split.full_dataset.total_steps == 1200 and len(tasks) == 2
        if name in (runner.KNOWN, runner.TRACK_2A):
            assert known_support is not None and np.all(known_support.data == 1.0)
        else:
            assert known_support is None
        assert (coords is not None) is (name in (runner.RADIUS, runner.TRACK_2A, runner.TRACK_2B))
        return plan(name, split, coords, known_support, tasks, settings, policies)

    monkeypatch.setattr(runner, "_configuration", configuration)
    monkeypatch.setattr(runner, "build_curved_3d_cave_env", learner_env)
    monkeypatch.setattr(runner, "_plan_method", isolated_plan)
    monkeypatch.setattr(verifier, "build_curved_3d_cave_env", verifier_env)
    controller = tmp_path / "synthetic-controller.py"
    controller.write_text("# Synthetic controller\n")
    gate_result = json.loads(json.dumps(dual_audited_git_repo["gate_result"]))
    monkeypatch.setattr(runner.subprocess, "run", lambda *args, **kwargs:
                        SimpleNamespace(returncode=0, stdout=json.dumps(gate_result)))
    output = tmp_path / "synthetic"
    protocol_sha = runner.freeze(output)
    assert learner_envs == []
    with pytest.raises(FileNotFoundError, match="Sealed manifest is missing"):
        verifier._verify(output, 1, configuration=configuration, min_wins=2)
    assert not (output / "summary_verified.json").exists()
    # Pre-gate map artifacts MUST be rejected on initial launch (R3-02).
    runner._seal_map(roster[0], output=output, fixed=fixed, protocol_sha256=protocol_sha)
    with pytest.raises(ValueError, match="Pre-existing map or manifest artifacts found before initial confirmation gate"):
        runner._execute(output, 1, configuration=configuration, controller=controller)
    assert not (output / runner.GATE_RECEIPT).exists()
    for name in runner._artifact_names(roster[0]):
        (output / name).unlink()
    learner_envs.clear()

    # Valid resume: initial gate passes FIRST, then map 0 seals with gate digest, then resume completes map 1 preserving map 0 bytes.
    gate_sha = runner._check_confirmation_gate(controller, runner._load(output / "protocol.json"), output)
    runner._seal_map(roster[0], output=output, fixed=fixed, protocol_sha256=protocol_sha, gate_receipt_sha256=gate_sha)
    first = {name: (output / name).read_bytes() for name in runner._artifact_names(roster[0])}
    manifest = runner._execute(output, 1, configuration=configuration, controller=controller)
    assert len(learner_envs) == 2 and replayed_maps == []
    assert len(manifest["files"]) == 4
    assert all((output / name).read_bytes() == data for name, data in first.items())
    assert manifest[runner.GATE_DIGEST] == gate_sha == runner._sha(output / runner.GATE_RECEIPT)
    assert runner._execute(output, 1, configuration=configuration, controller=controller) == manifest
    assert len(learner_envs) == 2

    # A second file-backed JSON read would see replacement bytes after hashing.
    protected = {output / "protocol.json": {**protocol, "entropy_hex": "abcd"},
                 output / "sealed_manifest.json": {**manifest, "files": {}}}
    acquisition_ms = []
    for spec in roster:
        path = output / runner._artifact_names(spec)[0]
        receipt = runner._load(path)
        acquisition_ms.append(receipt["acquisition_ms"])
        protected[path] = {**receipt, "acquisition_ms": 1e9}
    bytes_reads = dict.fromkeys(protected, 0)
    json_load = json.load
    path_read_bytes = Path.read_bytes

    def replaced_file_json(stream, *args, **kwargs):
        name = getattr(stream, "name", None)
        if isinstance(name, str) and Path(name) in protected:
            stream = BytesIO(runner._json_bytes(protected[Path(name)]))
        return json_load(stream, *args, **kwargs)

    def read_snapshot(path):
        if path in protected:
            bytes_reads[path] += 1
        return path_read_bytes(path)

    with monkeypatch.context() as race:
        race.setattr(json, "load", replaced_file_json)
        race.setattr(Path, "read_bytes", read_snapshot)
        summary = verifier._verify(
            output, 1, configuration=configuration, min_wins=2, expected_protocol_sha256=protocol_sha,
            expected_sealed_manifest_sha256=runner._sha(output / "sealed_manifest.json"),
        )
    assert list(bytes_reads.values()) == [1] * len(protected)
    assert [item["acquisition_ms"] for item in summary["per_map"]] == acquisition_ms
    assert summary["sealed_manifest_sha256"] == runner._sha(output / "sealed_manifest.json")
    assert summary[runner.GATE_DIGEST] == manifest[runner.GATE_DIGEST]
    assert replayed_maps == [71, 72]
    assert summary["integrity_errors"] == 0, summary["integrity_error_details"]
    assert summary["zero_slack_violations"] == summary["undecided_checks"] == 0
    assert summary["confirmation"] == {"status": "PASS", "full_roster_valid": True}
    assert summary["primary_endpoint"]["n_maps_lt_0p50"] == 2
    assert summary["primary_endpoint"]["p_value"] == 0.25
    assert all(item["primary_ratio"] < 0.5 for item in summary["per_map"])
    assert all(set(item["post_seal_finite_feature_transition_contract"]) == {runner.TRACK_2A, runner.TRACK_2B}
               for item in summary["per_map"])
    assert set(summary["verified_map_sha256"]) == {f"map_{seed}_verified.json" for seed in (71, 72)}
    assert verifier._sign_test_p_value(7, 8) == 9 / 256
    assert verifier._sign_test_p_value(8, 8) == 1 / 256
    assert all(runner._load(output / f"map_{seed}_verified.json")["check_counts"]["PASS"] > 0 for seed in (71, 72))
    assert (output / "REPORT_OPTION_B_CONFIRMATION.md").is_file()
    assert runner._load(output / "summary_verified.json") == summary
    with pytest.raises(FileExistsError, match="verification summary"):
        runner._execute(output, 1, configuration=configuration)

    receipt_name, archive_name = runner._artifact_names(roster[0])
    receipt_path, archive_path = output / receipt_name, output / archive_name
    manifest_path = output / "sealed_manifest.json"
    paths = receipt_path, archive_path, manifest_path
    original = {path: path.read_bytes() for path in paths}

    def verify():
        return verifier._verify(output, 1, configuration=configuration, min_wins=2)

    def rehash():
        receipt = runner._load(receipt_path)
        receipt["sealed_policies_archive_sha256"] = runner._sha(archive_path)
        runner._write(receipt_path, receipt)
        new_hashes = {name: runner._sha(output / name) for name in manifest["files"]}
        runner._write(manifest_path, {**manifest, "files": new_hashes})

    receipt_path.write_bytes(original[receipt_path] + b" ")
    result = verify()
    assert result["confirmation"]["status"] == "FAIL"
    assert any("SHA-256 mismatch" in detail for detail in result["integrity_error_details"])
    assert replayed_maps == [71, 72]

    for field, expected in (
        ("policy_csr", "policy"), ("selected_candidate", "frozen selection"),
        ("goal_mask_sha256", "task_specs"), ("U", "frozen selection"),
        ("improvement_proposals_evaluated", "Improvement proposal count"),
        ("effective_improvement_rounds", "Frozen solver rounds mismatch"),
    ):
        for path, content in original.items():
            path.write_bytes(content)
        receipt = runner._load(receipt_path)
        entry = receipt["methods"][runner.TRACK_2A][runner.COARSE][0]
        if field == "policy_csr":
            with gzip.open(archive_path, "rb") as stream:
                policies = runner._read_json(stream)
            digest = entry["policy_sha256s"]["deployed"]
            policies[digest]["data"] = "!"
            runner._write_archive(archive_path, policies)
        elif field == "selected_candidate":
            entry[field] = "row_robust" if entry[field] == "map" else "map"
        elif field == "goal_mask_sha256":
            receipt["task_specs"][0][field] = "0" * 64
        elif field in ("improvement_proposals_evaluated", "effective_improvement_rounds"):
            full = receipt["methods"][runner.TRACK_2A][runner.FULL][0]
            full[field] = full["effective_improvement_rounds"] + 1
        else:
            entry[field] += 1.0
        runner._write(receipt_path, receipt)
        rehash()
        result = verify()
        assert result["confirmation"]["status"] == "FAIL"
        assert result["integrity_errors"] > 0
        assert any(expected in detail for detail in result["integrity_error_details"]), result

    for path, content in original.items():
        path.write_bytes(content)
    receipt = runner._load(receipt_path)
    entry = receipt["methods"][runner.TRACK_2B][runner.COARSE][0]
    winner = "map_cand" if entry["selected_candidate"] == "map" else "row_cand"
    # A hash-consistent forgery that preserves the choice still fails the oracle check.
    entry["U_tabular_row"] = entry["candidate_breakdown"][winner]["U_tabular_row"] = -1.0
    runner._write(receipt_path, receipt)
    rehash()
    result = verify()
    assert result["confirmation"]["status"] == "FAIL"
    assert result["integrity_errors"] == result["undecided_checks"] == 0
    assert result["zero_slack_violations"] > 0
    verified_entry = runner._load(output / "map_71_verified.json")["methods"][runner.TRACK_2B][runner.COARSE][0]
    assert verified_entry["policies"]["deployed"]["upper_checks"]["U_tabular_row"] == "VIOLATION"
    assert verifier._lower_check(2.0, (1.0, 2.0)) == "UNDECIDED"
    assert verifier._upper_check((1.0, 2.0), 1.0) == "UNDECIDED"
    neighbor = math.nextafter(1.0, math.inf)
    assert any(1.0 < probe < neighbor for probe in verifier._escalation_endpoints([1.0], math.inf))

    for path, content in original.items():
        path.write_bytes(content)
    monkeypatch.setattr(verifier, "certify_true_policy_value_interval", lambda *args, **kwargs: (-math.inf, math.inf))
    result = verify()
    assert result["confirmation"] == {"status": "FAIL", "full_roster_valid": True}
    assert result["integrity_errors"] == result["zero_slack_violations"] == 0
    assert result["undecided_checks"] > 0
    verified_entry = runner._load(output / "map_71_verified.json")["methods"][runner.TRACK_2A][runner.COARSE][0]
    assert "J" not in verified_entry
    deployed = verified_entry["policies"]["deployed"]
    assert deployed["support_and_properness"] == "PASS"
    assert deployed["J_interval"] == [None, None]
    assert deployed["optimality"] == "UNDECIDED"
    assert set(deployed["upper_checks"].values()) == {"UNDECIDED"}


def test_r2_01_oracle_exact_passive_normalization_and_e2_1step():
    from learned_portal_phase3.kriging_green_certificates.verify_option_b_confirmation import (
        _lower_check,
        _upper_check,
    )

    q = 0.035
    gm = np.array([False, True, True])
    passive = sp.csr_matrix([[0.0, 0.9, 0.1], [0.0, 1.0, 0.0], [0.0, 0.0, 1.0]])
    assert sum(Fraction(float(w)) for w in passive[0].data) == 1 + Fraction(1, 2**55)
    env = UnknownDiscreteKLEnv("Nonunit passive mass", 3, passive, np.full(3, q), q, q, 1.0, 0.0)
    upper = math.nextafter(q, -math.inf)
    policy_iv = certify_true_policy_value_interval(env, passive[:1], gm, 0.0, 0, endpoints=(upper,))
    optimal_iv = certify_true_optimal_value_interval(env, gm, 0.0, 0, endpoints=(q,))
    for interval in (policy_iv, optimal_iv):
        assert interval[0] <= q <= interval[1]
        assert _upper_check(interval, upper) == "VIOLATION"
        assert _lower_check(q, interval) == "PASS"

    env = build_curved_3d_cave_env(seed=5000, gn=38)
    gm = np.isin(np.arange(env.n_states), np.arange(1, 13))
    policy = sp.csr_matrix(([1.0], ([0], [1])), shape=(env.n_states - 12, env.n_states))
    upper = float.fromhex("0x1.3a3c659408edbp+0")
    interval = certify_true_policy_value_interval(env, policy, gm, 0.0, 0, endpoints=(upper,))
    with mpmath.workdps(150):
        mpf = mpmath.mpf
        mass = sum(mpf(float(w)) for w in env.P_true[0].data)
        exact = mpf(float(env.q_true[0])) - mpmath.log(mpf(float(env.P_true[0, 1])) / mass)
        assert abs(exact - mpf("1.2274840818799280203587014182499217")) < mpf("1e-33")
        assert mpf(upper) < mpf(interval[0]) <= exact <= mpf(interval[1])
    assert _upper_check(interval, upper) == "VIOLATION"


class _DyadicRNG:
    def __init__(self, u, *bits):
        self.u = u
        self.bits = list(bits)

    def random(self):
        return self.u

    def integers(self, low, high):
        assert (low, high) == (0, 1 << 53)
        return self.bits.pop(0)


def test_r2_01_exact_dyadic_categorical_sampler_preserves_2_minus_54_support():
    matrix = sp.csr_matrix([[0.5, 2.0**-54, 0.5 - 2.0**-54]])
    row, = _build_exact_categorical_table(matrix)
    assert Fraction(row.cumulative[1] - row.cumulative[0], row.total) == Fraction(1, 2**54)
    assert tuple(row.columns) == (0, 1, 2)
    assert row.cdf_lo[1] == 0.5 and row.cdf_hi[1] == math.nextafter(0.5, math.inf)
    assert row.cdf_lo[-1] == row.cdf_hi[-1] == 1.0
    assert _sample_exact_categorical_index(row, _DyadicRNG(0.5, 0)) == 1
    assert _sample_exact_categorical_index(row, _DyadicRNG(0.5, (1 << 52) - 1)) == 1
    assert _sample_exact_categorical_index(row, _DyadicRNG(0.5, 1 << 52)) == 2
    assert _sample_exact_categorical_index(row, _DyadicRNG(math.nextafter(0.5, math.inf))) == 2


def test_r2_05_exact_dyadic_bounded_cost_sensor_unbiased_at_2_minus_60():
    q = 2.0**-60
    cut = 1 << 46
    high = sample_exact_unbiased_bounded_cost(q, 0.0, 1.0, 0.5, _DyadicRNG(0.0, cut - 1))
    low = sample_exact_unbiased_bounded_cost(q, 0.0, 1.0, 0.5, _DyadicRNG(0.0, cut))
    assert (low, high) == (0.0, 1.0)
    assert sample_exact_unbiased_bounded_cost(q, 0.0, 1.0, 0.5, _DyadicRNG(2.0**-53)) == low
    probability = Fraction(1, 2**53) * Fraction(cut, 2**53)
    assert probability == Fraction(1, 2**60)
    assert (1 - probability) * Fraction(low) + probability * Fraction(high) == Fraction(q)
    assert sample_exact_unbiased_bounded_cost(q, 0.0, 1.0, q / 2, _DyadicRNG(0.0, cut - 1)) == 1.0


def test_r2_05_post_seal_transition_witness():
    env = build_curved_3d_cave_env(seed=5000, gn=38)
    support = (env.P_true > 0.0).astype(float).tocsr()
    basis = build_spatial_kriging_basis(env.coords, 16, "rbf", 0.48, 0.25)
    table = build_transition_edge_features(
        support, env.coords, basis.Psi, compute_support_reference_step(env.coords, support),
    )
    witness = verify_finite_feature_transition_contract(env.P_true, support, table, 1.3, 0.028, 0.40, 0.50)
    assert witness["passed"], witness
    assert witness["whitened_norm_hi"] <= 1.3
    assert witness["max_abs_logit_residual_hi"] <= 0.028
    assert witness["n_checked_rows"] == np.count_nonzero(np.diff(support.indptr) >= 2)
    assert 0 < witness["n_checked_edges"] <= support.nnz


def test_r2_02_verifier_catches_pre_seal_shared_lower_mismatch_and_primary_replay_drift(
    monkeypatch, tmp_path, round3_dev_reference,
):
    from learned_portal_phase3.kriging_green_certificates import (
        run_option_b_confirmation as runner,
        verify_option_b_confirmation as verifier,
    )

    protocol = runner._configuration()
    protocol["study"] = "Synthetic two-map confirmation replay negative control"
    protocol["map_specs"] = [
        {"map_index": 0, "map_seed": 71, "acquisition_seed": 81, "task_seed": 95},
        {"map_index": 1, "map_seed": 72, "acquisition_seed": 82, "task_seed": 92},
    ]
    protocol["fixed_environment_and_sample"].update(
        gn=12, steps_per_map=5000, episode_len=12, tasks_per_map=2, goal_radius_nodes=2,
    )

    def configuration(entropy_hex):
        assert entropy_hex == ""
        return protocol

    monkeypatch.setattr(runner, "_configuration", configuration)
    monkeypatch.setattr(runner, "build_curved_3d_cave_env", _synthetic_confirmation_env)
    monkeypatch.setattr(verifier, "build_curved_3d_cave_env", _synthetic_confirmation_env)
    plan = runner._plan_method

    for modes in ((), (runner.COARSE,), (runner.FULL, runner.COARSE)):
        def drift_before_seal(name, split, coords, support, tasks, fixed, policies):
            receipt = plan(name, split, coords, support, tasks, fixed, policies)
            if name == runner.KNOWN:
                starts = [s0 for s0, _ in tasks]
                assert starts in ([0, 7], [7, 15])
                task_index = 0 if starts == [0, 7] else 1
                for mode in modes:
                    entry = receipt[mode][task_index]
                    assert entry["L"] > 0.1
                    entry.update(L=0.1, L_direct=0.1, L_row=0.1,
                                 width=math.nextafter(entry["U"] - 0.1, math.inf))
            return receipt

        monkeypatch.setattr(runner, "_plan_method", drift_before_seal)
        output = tmp_path / f"synthetic-{len(modes)}"
        runner.freeze(output)
        runner._execute(output, 1, configuration=configuration)
        verified = verifier._verify(output, 1, configuration=configuration, min_wins=2)
        assert verified["confirmation"]["status"] == "FAIL"
        assert verified["zero_slack_violations"] == verified["undecided_checks"] == 0
        errors = verified["integrity_error_details"]
        if not modes:
            assert verified["primary_endpoint"]["n_maps_lt_0p50"] == 0
            assert verified["integrity_errors"] == 0
        else:
            assert verified["primary_endpoint"]["n_maps_lt_0p50"] == 2
            assert verified["integrity_errors"] > 0
            for seed, index in ((71, 0), (72, 1)):
                assert any(f"Map {seed}: {runner.KNOWN}/{runner.COARSE}/task {index}: Primary Coarse replay mismatch"
                           in error for error in errors), errors
            shared_errors = [error for error in errors if "Full/Coarse shared lower mismatch" in error]
            assert len(shared_errors) == (2 if modes == (runner.COARSE,) else 0), errors


def test_r2_03_unreachable_row_admissibility_paired_test():
    from collections import Counter

    from learned_portal_phase3.kriging_green_certificates import verify_option_b_confirmation as verifier

    gm = np.array([False, True, False])
    for first_row, wanted in (([0.0, 1.0, 0.0], "PASS"), ([0.0, 0.5, 0.5], "VIOLATION")):
        passive = sp.csr_matrix([first_row, [0.0, 1.0, 0.0], [0.0, 0.0, 1.0]])
        policy = sp.csr_matrix([first_row, [1.0, 0.0, 0.0]])
        env = UnknownDiscreteKLEnv("Reachability pair", 3, passive, np.ones(3), 1.0, 1.0, 1.0, 0.0)
        interval = certify_true_policy_value_interval(env, policy, gm, 0.0, 0)
        assert interval == ((1.0, 1.0) if wanted == "PASS" else (math.inf, math.inf))
        sealed = serialize_policy_csr(policy)
        digest = sealed["sha256"]
        checked, errors, counts = {}, [], Counter()
        verifier._audit_task(env, passive > 0.0, {"task_index": 0, "s0": 0}, gm, [{
            "verified": checked, "lowers": {}, "deployment": "deployed",
            "refs": {"deployed": digest}, "uppers": {"deployed": {"U": 1.0}},
        }], {digest: sealed}, errors, counts)
        assert errors == []
        assert checked["policies"]["deployed"]["support_and_properness"] == wanted
        assert counts["VIOLATION"] == int(wanted == "VIOLATION")
        assert certify_true_policy_value_interval(env, policy, gm, 0.25, 1) == (0.25, 0.25)


def test_r2_04_triple_sha_gate_binding_and_external_digests_and_seed_hygiene(
    monkeypatch, tmp_path, round3_dev_reference, dual_audited_git_repo,
):
    from types import SimpleNamespace

    from learned_portal_phase3.kriging_green_certificates import (
        run_option_b_confirmation as runner,
        verify_option_b_confirmation as verifier,
    )

    head, tree = dual_audited_git_repo["s2"], dual_audited_git_repo["s2_tree"]
    actual_git = dual_audited_git_repo["git_identity"].copy()
    monkeypatch.setattr(runner, "_git_identity", lambda: actual_git.copy())
    output = tmp_path / "gate"
    protocol_sha = runner.freeze(output, "  a08F42\n")
    protocol = runner._load(output / "protocol.json")
    assert protocol["entropy_hex"] == "a08f42"
    assert {field: protocol[field] for field in actual_git} == actual_git
    assert protocol["map_specs"] == runner._derive_map_specs("a08f42")
    assert "% SEED_MODULUS" in protocol["seed_rule"]
    assert max(spec[field] for spec in protocol["map_specs"] for field in runner.STREAM_FIELDS.values()) > 2**30
    for invalid in ("hello", "a", "a0 8f"):
        with pytest.raises(ValueError, match="hex-encoded"):
            runner._derive_map_specs(invalid)
    first_role = f"{runner.SEED_DOMAIN}map/0".encode("ascii")
    real_sha256 = hashlib.sha256

    def boundary_digest(data):
        draws = {first_role: runner.SEED_LIMIT, first_role + b":r1": runner.SEED_MODULUS - 1}
        if data in draws:
            return SimpleNamespace(digest=lambda: draws[data].to_bytes(8, "big") + bytes(24))
        return real_sha256(data)

    with monkeypatch.context() as boundary:
        boundary.setattr(runner.hashlib, "sha256", boundary_digest)
        assert runner._derive_map_specs()[0]["map_seed"] == runner.SEED_MODULUS - 1

    controller = tmp_path / "loop_controller.py"
    controller.write_text("# Synthetic gate controller\n")
    gate = json.loads(json.dumps(dual_audited_git_repo["gate_result"]))
    gate["head_sha"] = "deadbeef" * 5

    def check_gate(command, **kwargs):
        assert command[-4:] == ["check-pre-experiment", str(ROOT), "--experiment-tier", "confirmation"]
        return SimpleNamespace(returncode=0, stdout=json.dumps(gate), stderr="")

    monkeypatch.setattr(runner.subprocess, "run", check_gate)
    with pytest.raises(ValueError, match="HEAD SHA mismatch"):
        runner._check_confirmation_gate(controller, protocol, output)
    gate["head_sha"] = head
    actual_git["git_clean"] = False
    with pytest.raises(ValueError, match="clean worktree"):
        runner._check_confirmation_gate(controller, protocol, output)
    actual_git["git_clean"] = True
    actual_git["git_tree_sha"] = "c3" * 20
    with pytest.raises(ValueError, match="tree SHA mismatch"):
        runner._check_confirmation_gate(controller, protocol, output)
    actual_git["git_tree_sha"] = tree
    gate["last_dual_audited_sha"] = None
    with pytest.raises(ValueError, match="both post-build audits"):
        runner._check_confirmation_gate(controller, protocol, output)
    gate["last_dual_audited_sha"] = dual_audited_git_repo["s1"]
    receipt_path = output / runner.GATE_RECEIPT
    assert not receipt_path.exists()
    gate_sha = runner._check_confirmation_gate(controller, protocol, output)
    receipt = runner._load(receipt_path)
    assert gate_sha == runner._sha(receipt_path)
    assert receipt["actual_head_sha"] == receipt["controller_result"]["head_sha"] == head
    assert receipt["actual_tree_sha"] == tree and receipt["git_clean"] is True
    assert receipt["controller_sha256"] == runner._sha(controller)
    assert runner._check_confirmation_gate(controller, protocol, output) == gate_sha

    manifest_path = output / "sealed_manifest.json"
    runner._write(manifest_path, {"protocol_sha256": protocol_sha, runner.GATE_DIGEST: gate_sha, "files": {}})
    manifest_sha = runner._sha(manifest_path)
    for flag, field in (("--expected-protocol-sha256", "protocol"),
                        ("--expected-sealed-manifest-sha256", "sealed manifest")):
        monkeypatch.setattr(sys, "argv", ["verify", "--output", str(output), flag, "0" * 64])
        assert verifier.main() == 1
        verified = runner._load(output / "summary_verified.json")
        assert verified["confirmation"]["status"] == "FAIL"
        assert verified[flag[2:].replace("-", "_")] == "0" * 64
        assert any(f"Expected {field} SHA-256 mismatch" in error for error in verified["integrity_error_details"])

    runner._write(receipt_path, {**receipt, "actual_head_sha": "deadbeef" * 5})
    verified = verifier._verify(output, 1, expected_protocol_sha256=protocol_sha,
                                expected_sealed_manifest_sha256=manifest_sha)
    assert any("gate receipt SHA-256 mismatch" in error for error in verified["integrity_error_details"])
    runner._write(manifest_path, {"protocol_sha256": protocol_sha, runner.GATE_DIGEST: runner._sha(receipt_path),
                                 "files": {}})
    verified = verifier._verify(output, 1)
    assert any("HEAD SHA mismatch" in error for error in verified["integrity_error_details"])


def test_r2_02_primary_replay_catches_mutated_row_only_policy(monkeypatch, tmp_path, round3_dev_reference):
    from learned_portal_phase3.kriging_green_certificates import (
        run_option_b_confirmation as runner,
        verify_option_b_confirmation as verifier,
    )

    protocol = runner._configuration()
    protocol["study"] = "Synthetic primary replay row-only policy mutation test"
    protocol["map_specs"] = [
        {"map_index": 0, "map_seed": 71, "acquisition_seed": 81, "task_seed": 95},
    ]
    protocol["fixed_environment_and_sample"].update(
        gn=12, steps_per_map=5000, episode_len=12, tasks_per_map=1, goal_radius_nodes=2,
    )

    def configuration(entropy_hex):
        assert entropy_hex == ""
        return protocol

    monkeypatch.setattr(runner, "_configuration", configuration)
    monkeypatch.setattr(runner, "build_curved_3d_cave_env", _synthetic_confirmation_env)
    monkeypatch.setattr(verifier, "build_curved_3d_cave_env", _synthetic_confirmation_env)
    plan = runner._plan_method

    def mutate_row_only(name, split, coords, support, tasks, fixed, policies):
        receipt = plan(name, split, coords, support, tasks, fixed, policies)
        if name == runner.TRACK_2A:
            entry = receipt[runner.COARSE][0]
            row = entry["candidate_breakdown"]["row_cand"]
            map_cand = entry["candidate_breakdown"]["map_cand"]
            row["U_row"] = row["U_struct_row"] = math.nextafter(float(map_cand["U_row"]), math.inf)
            entry["U_row"] = map_cand["U_row"]
            entry["policy_sha256s"]["row"] = entry["policy_sha256s"]["map_cand"]
        return receipt

    monkeypatch.setattr(runner, "_plan_method", mutate_row_only)
    output = tmp_path / "row-only-drift"
    runner.freeze(output)
    runner._execute(output, 1, configuration=configuration)
    verified = verifier._verify(output, 1, configuration=configuration, min_wins=1)
    assert verified["confirmation"]["status"] == "FAIL"
    assert verified["integrity_errors"] > 0
    assert any("Primary Coarse replay mismatch" in error and "U_row" in error
               for error in verified["integrity_error_details"])


def test_r2_04_forbidden_streams_excludes_historical_option_a_e1_active_seeds():
    from learned_portal_phase3.kriging_green_certificates import run_option_b_confirmation as runner

    forbidden = runner._forbidden_streams()
    for seed in range(4000, 4008):
        assert seed in forbidden
        assert seed + 240017 in forbidden
        assert seed + 240017 + 7919 in forbidden
    assert 244024 in forbidden and 251938 in forbidden
    for entropy in ("09de4ddd", "00653dca"):
        roster = runner._derive_map_specs(entropy)
        streams = {spec[field] for spec in roster for field in runner.STREAM_FIELDS.values()}
        assert 244024 not in streams and 251938 not in streams
        assert all(seed >= runner.SEED_MIN for seed in streams)
        assert streams.isdisjoint(forbidden)


def test_r3_01_verifier_rejects_forged_cost_gof_fallback_on_failing_witness(monkeypatch, tmp_path, round3_dev_reference):
    from learned_portal_phase3.kriging_green_certificates import (
        run_option_b_confirmation as runner,
        verify_option_b_confirmation as verifier,
    )

    def oscillating_chain_env(seed, gn):
        n = 16
        step = 2.0 / (gn - 1)
        coords = np.zeros((n, 3), dtype=float)
        coords[:, 0] = np.arange(n, dtype=float) * step
        rows, cols, data = [], [], []
        for i in range(n):
            nb = [j for j in (i - 1, i, i + 1) if 0 <= j < n]
            w = 1.0 / len(nb)
            for j in nb:
                rows.append(i)
                cols.append(j)
                data.append(w)
        P = sp.csr_matrix((data, (rows, cols)), shape=(n, n))
        P.sort_indices()
        q = np.array([0.1 + 0.01 * ((-1.0) ** i) for i in range(n)], dtype=float)
        env = UnknownDiscreteKLEnv(
            f"OscillatingChain-{seed}", n, P, q, 0.05, 0.20, 1.0, 0.01,
            coords=coords, true_room_hint_for_eval=np.array([0 if i < 8 else 1 for i in range(n)], dtype=int),
        )
        return env

    protocol = runner._configuration()
    protocol["study"] = "Synthetic R3-01 failing cost witness GoF tamper control"
    protocol["map_specs"] = [
        {"map_index": 0, "map_seed": 71, "acquisition_seed": 81, "task_seed": 21},
        {"map_index": 1, "map_seed": 72, "acquisition_seed": 82, "task_seed": 29},
    ]
    protocol["fixed_environment_and_sample"].update(
        gn=12, steps_per_map=300, episode_len=12, tasks_per_map=1, goal_radius_nodes=2,
    )

    def configuration(entropy_hex):
        assert entropy_hex == ""
        return protocol

    monkeypatch.setattr(runner, "_configuration", configuration)
    monkeypatch.setattr(runner, "build_curved_3d_cave_env", oscillating_chain_env)
    monkeypatch.setattr(verifier, "build_curved_3d_cave_env", oscillating_chain_env)
    plan = runner._plan_method

    for mode_tag, mutator in (
        ("truthful", None),
        ("fallback_only", lambda r: r.update(cost_gof_fallback=True)),
        ("all_three_gof", lambda r: r.update(cost_gof_passed=False, cost_gof_fallback=True, cost_gof_reason="empty_state_intersections=1")),
    ):
        def patched_plan(name, split, coords, support, tasks, fixed, policies, _mut=mutator):
            receipt = plan(name, split, coords, support, tasks, fixed, policies)
            if _mut is not None and name in (runner.TRACK_2A, runner.TRACK_2B):
                _mut(receipt)
            return receipt

        monkeypatch.setattr(runner, "_plan_method", patched_plan)
        output = tmp_path / f"r3-01-{mode_tag}"
        runner.freeze(output)
        runner._execute(output, 1, configuration=configuration)
        verified = verifier._verify(output, 1, configuration=configuration, min_wins=2)
        assert verified["confirmation"]["status"] == "FAIL", f"{mode_tag}: {verified['confirmation']}"
        assert verified["integrity_errors"] >= 4, f"{mode_tag}: {verified['integrity_error_details']}"
        assert any("finite-feature cost contract was not verified" in e for e in verified["integrity_error_details"])
        if mutator is not None:
            assert any("GoF diagnostics mismatch against reconstructed planner" in e for e in verified["integrity_error_details"])

    # Genuine tabular fallback (forced via large cost cliff where reconstructed cost_cert triggers GoF fallback) remains eligible.
    def cliff_chain_env(seed, gn):
        env = oscillating_chain_env(seed, gn)
        q = np.array([0.06 if i < 8 else 0.94 for i in range(env.n_states)], dtype=float)
        return UnknownDiscreteKLEnv(
            f"CliffChain-{seed}", env.n_states, env.P_true, q, 0.05, 0.95, 1.0, 0.0,
            coords=env.coords, true_room_hint_for_eval=env.true_room_hint_for_eval,
        )

    monkeypatch.setattr(runner, "_plan_method", plan)
    monkeypatch.setattr(runner, "build_curved_3d_cave_env", cliff_chain_env)
    monkeypatch.setattr(verifier, "build_curved_3d_cave_env", cliff_chain_env)
    output_fb = tmp_path / "r3-01-genuine-fallback"
    protocol_fb = {**protocol, "fixed_environment_and_sample": {**protocol["fixed_environment_and_sample"], "steps_per_map": 1600}}
    monkeypatch.setattr(runner, "_configuration", lambda entropy_hex="": protocol_fb)
    runner.freeze(output_fb)
    runner._execute(output_fb, 1, configuration=lambda entropy_hex="": protocol_fb)
    verified_fb = verifier._verify(output_fb, 1, configuration=lambda entropy_hex="": protocol_fb, min_wins=0)
    assert all(m["methods"][runner.TRACK_2A]["cost_gof_fallback"] is True for m in verified_fb["per_map"])
    assert not any("finite-feature cost contract was not verified" in e for e in verified_fb["integrity_error_details"])
    assert not any("GoF diagnostics mismatch" in e for e in verified_fb["integrity_error_details"])


def test_r3_02_initial_gate_rejects_preexisting_maps_and_verifier_checks_map_gate_digest(
    monkeypatch, tmp_path, round3_dev_reference, dual_audited_git_repo,
):
    from types import SimpleNamespace
    from learned_portal_phase3.kriging_green_certificates import (
        run_option_b_confirmation as runner,
        verify_option_b_confirmation as verifier,
    )

    protocol = runner._configuration()
    protocol["study"] = "Synthetic R3-02 pre-gate map ratification control"
    protocol["map_specs"] = [
        {"map_index": 0, "map_seed": 71, "acquisition_seed": 81, "task_seed": 95},
        {"map_index": 1, "map_seed": 72, "acquisition_seed": 82, "task_seed": 92},
    ]
    protocol["fixed_environment_and_sample"].update(
        gn=12, steps_per_map=1200, episode_len=12, tasks_per_map=1, goal_radius_nodes=2,
    )

    def configuration(entropy_hex):
        assert entropy_hex == ""
        return protocol

    git = dual_audited_git_repo["git_identity"].copy()
    controller = tmp_path / "gate-controller.py"
    controller.write_text("# Synthetic gate controller\n")
    gate_result = json.loads(json.dumps(dual_audited_git_repo["gate_result"]))
    monkeypatch.setattr(runner, "_configuration", configuration)
    monkeypatch.setattr(runner, "build_curved_3d_cave_env", _synthetic_confirmation_env)
    monkeypatch.setattr(verifier, "build_curved_3d_cave_env", _synthetic_confirmation_env)
    monkeypatch.setattr(runner.subprocess, "run", lambda *args, **kwargs:
                        SimpleNamespace(returncode=0, stdout=json.dumps(gate_result)))

    output = tmp_path / "r3-02-pregate"
    protocol_sha = runner.freeze(output)
    for spec in protocol["map_specs"]:
        runner._seal_map(spec, output=output, fixed=protocol["fixed_environment_and_sample"], protocol_sha256=protocol_sha)
    assert not (output / runner.GATE_RECEIPT).exists()
    # Initial gated execute MUST fail closed on pre-existing maps with zero post-gate planning calls.
    orig_plan_method = runner._plan_method
    monkeypatch.setattr(runner, "_plan_method", lambda *a, **kw: (_ for _ in ()).throw(AssertionError("Should not plan")))
    with pytest.raises(ValueError, match="Pre-existing map or manifest artifacts found before initial confirmation gate"):
        runner._execute(output, 1, configuration=configuration, controller=controller)
    assert not (output / runner.GATE_RECEIPT).exists()
    monkeypatch.setattr(runner, "_plan_method", orig_plan_method)

    # Even if an attacker manually writes a valid gate receipt + manifest onto ungated map receipts, verifier MUST fail closed.
    gate_receipt = {
        "protocol_sha256": protocol_sha,
        "controller_result": gate_result, "controller_path": str(controller.resolve()),
        "controller_sha256": runner._sha(controller), "actual_head_sha": git["git_head_sha"],
        "actual_tree_sha": git["git_tree_sha"], "git_clean": True,
        "dual_audited_code_sha": dual_audited_git_repo["s1"],
        "dual_audited_is_ancestor": True,
        "metadata_only_diff_files": dual_audited_git_repo["diff_files"],
        "checked_at_utc": "2026-12-01T00:00:00+00:00",
    }
    runner._write(output / runner.GATE_RECEIPT, gate_receipt)
    gate_sha = runner._sha(output / runner.GATE_RECEIPT)
    files = {}
    for spec in protocol["map_specs"]:
        for name in runner._artifact_names(spec):
            files[name] = runner._sha(output / name)
    runner._write(output / "sealed_manifest.json", {
        "protocol_sha256": protocol_sha, runner.GATE_DIGEST: gate_sha, "files": files,
    })
    verified = verifier._verify(output, 1, configuration=configuration, min_wins=2,
                                expected_gate_receipt_sha256=gate_sha)
    assert verified["confirmation"]["status"] == "FAIL"
    assert verified["integrity_errors"] >= 2
    assert any("confirmation gate receipt SHA-256 mismatch" in e for e in verified["integrity_error_details"])
    verified_bad_gate = verifier._verify(output, 1, configuration=configuration, min_wins=2,
                                         expected_gate_receipt_sha256="0" * 64)
    assert any("Expected confirmation gate receipt SHA-256 mismatch" in e for e in verified_bad_gate["integrity_error_details"])

    # Cross-protocol gate receipt reuse on the same Git revision MUST also fail closed.
    cross_gate = {**gate_receipt, "protocol_sha256": "f" * 64}
    runner._write(output / runner.GATE_RECEIPT, cross_gate)
    cross_sha = runner._sha(output / runner.GATE_RECEIPT)
    runner._write(output / "sealed_manifest.json", {
        "protocol_sha256": protocol_sha, runner.GATE_DIGEST: cross_sha, "files": files,
    })
    verified_cross = verifier._verify(output, 1, configuration=configuration, min_wins=2,
                                      expected_gate_receipt_sha256=cross_sha)
    assert verified_cross["confirmation"]["status"] == "FAIL"
    assert any("Confirmation gate protocol SHA-256 mismatch" in e for e in verified_cross["integrity_error_details"])

    # Archive decompression uses the exact hashed byte snapshot (no gzip.open reopen TOCTOU).
    orig_gzip_open = verifier.gzip.open
    monkeypatch.setattr(verifier.gzip, "open", lambda *a, **kw: (_ for _ in ()).throw(AssertionError("Should not reopen archive path")))
    try:
        output_clean = tmp_path / "r3-02-archive-snapshot"
        clean_proto_sha = runner.freeze(output_clean)
        clean_manifest = runner._execute(output_clean, 1, configuration=configuration, controller=controller)
        clean_verified = verifier._verify(
            output_clean, 1, configuration=configuration, min_wins=2,
            expected_protocol_sha256=clean_proto_sha,
            expected_gate_receipt_sha256=clean_manifest[runner.GATE_DIGEST],
            expected_sealed_manifest_sha256=runner._sha(output_clean / "sealed_manifest.json"),
        )
        assert clean_verified["integrity_errors"] == 0, clean_verified["integrity_error_details"]
    finally:
        monkeypatch.setattr(verifier.gzip, "open", orig_gzip_open)


def test_r5_metadata_only_already_dual_covered_gate_and_real_git_diff(monkeypatch, tmp_path, round3_dev_reference):
    import subprocess
    from types import SimpleNamespace

    from learned_portal_phase3.kriging_green_certificates import (
        run_option_b_confirmation as runner,
        verify_option_b_confirmation as verifier,
    )

    def _loop_state(audited_sha, *, rounds=None, web_enabled=True, codex_enabled=True,
                    open_issues=None, stop_on_verdicts=None, current_round="auto"):
        rows = rounds if rounds is not None else [{
            "round": 5, "commit_sha": audited_sha, "verdict": "pre_experiment_ok",
            "p0_count": 0, "p1_count": 0,
            "tests_verified": True, "tier1_verdict": "pass", "tier2_verdict": "approved",
        }]
        st = {
            "loop_type": "code",
            "open_issues": [] if open_issues is None else open_issues,
            "steps": {
                "codex_audit": {"enabled": codex_enabled},
                "web_audit": {"enabled": web_enabled},
            },
            "termination": {"stop_on_verdicts": ["pass", "code_stage_complete"]
                            if stop_on_verdicts is None else stop_on_verdicts},
            "rounds": rows,
        }
        if current_round == "auto":
            st["current_round"] = max((r["round"] for r in rows if type(r.get("round")) is int), default=0)
        elif current_round != "omit":
            st["current_round"] = current_round
        return st

    # 1. Real temporary git repository exercising _git_metadata_diff + _verify_committed_loop_state.
    repo = tmp_path / "repo"
    repo.mkdir()

    def git(*args):
        proc = subprocess.Popen(["git", *args], cwd=repo, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
        out, _ = proc.communicate()
        assert proc.returncode == 0
        return out.decode("utf-8").strip()

    git("init")
    git("config", "user.email", "test@example.com")
    git("config", "user.name", "Test User")
    (repo / "app.py").write_text("x = 1\n")
    (repo / "workflow").mkdir()
    (repo / "workflow" / "loop_state_code.json").write_text(json.dumps(_loop_state("0" * 40)) + "\n")
    git("add", ".")
    git("commit", "-m", "S1 dual audited code")
    s1 = git("rev-parse", "HEAD")

    # Clean metadata-only commit S2 (workflow/*.json and workflow/*.md only, valid dual-audit state for S1).
    (repo / "workflow" / "loop_state_code.json").write_text(json.dumps(_loop_state(s1)) + "\n")
    (repo / "workflow" / "notes.md").write_text("# Round 5\n")
    git("add", ".")
    git("commit", "-m", "S2 workflow metadata only")
    s2 = git("rev-parse", "HEAD")
    s2_tree = git("rev-parse", "HEAD^{tree}")

    # Descendant commit S3 on top of S2 (for later-checkout verification test).
    (repo / "workflow" / "later.md").write_text("# Later post-confirmation doc\n")
    git("add", ".")
    git("commit", "-m", "S3 later checkout")
    s3 = git("rev-parse", "HEAD")

    # Side branch commit where S1 is NOT an ancestor of side_head.
    git("checkout", "--orphan", "side")
    git("rm", "-rf", ".")
    (repo / "workflow").mkdir(exist_ok=True)
    (repo / "workflow" / "loop_state_code.json").write_text(json.dumps(_loop_state(s1)) + "\n")
    git("add", ".")
    git("commit", "-m", "orphan side commit")
    s_side = git("rev-parse", "HEAD")

    # Commit modifying Python code alongside loop_state_code.json.
    git("checkout", "-f", s1)
    (repo / "workflow" / "loop_state_code.json").write_text(json.dumps(_loop_state(s1)) + "\n")
    (repo / "app.py").write_text("x = 2\n")
    git("add", ".")
    git("commit", "-m", "bad code change")
    s_bad_code = git("rev-parse", "HEAD")

    # Commit adding executable mode under workflow/.
    git("checkout", "-f", s1)
    (repo / "workflow" / "loop_state_code.json").write_text(json.dumps(_loop_state(s1)) + "\n")
    exec_md = repo / "workflow" / "exec.md"
    exec_md.write_text("# exec\n")
    exec_md.chmod(0o755)
    git("add", ".")
    git("commit", "-m", "bad mode change")
    s_bad_mode = git("rev-parse", "HEAD")

    # Commit deleting workflow/loop_state_code.json.
    git("checkout", "-f", s1)
    (repo / "workflow" / "loop_state_code.json").unlink()
    (repo / "workflow" / "only_doc.md").write_text("# doc\n")
    git("add", "-A")
    git("commit", "-m", "deleted state")
    s_deleted = git("rev-parse", "HEAD")

    # Commit modifying workflow/script.py.
    git("checkout", "-f", s1)
    (repo / "workflow" / "loop_state_code.json").write_text(json.dumps(_loop_state(s1)) + "\n")
    (repo / "workflow" / "script.py").write_text("print(1)\n")
    git("add", ".")
    git("commit", "-m", "bad workflow py")
    s_wf_py = git("rev-parse", "HEAD")

    # Codex P1-1 + Tier-2 R5-01/R5-02 negative controls (plus valid remediation positive control).
    bad_state_commits = {}
    for tag, state_obj in (
        ("later_p0", _loop_state(s1, rounds=[
            {"round": 4, "commit_sha": s1, "verdict": "pre_experiment_ok", "p0_count": 0, "p1_count": 0,
             "tests_verified": True, "tier1_verdict": "pass", "tier2_verdict": "approved"},
            {"round": 5, "commit_sha": s1, "verdict": "needs_targeted_fix", "p0_count": 1, "p1_count": 0,
             "tests_verified": True, "tier1_verdict": "needs_surgical_fix", "tier2_verdict": "p0_blocker"},
        ])),
        ("web_disabled", _loop_state(s1, web_enabled=False, rounds=[
            {"round": 5, "commit_sha": s1, "verdict": "pre_experiment_ok", "p0_count": 0, "p1_count": 0,
             "tests_verified": True, "tier1_verdict": "pass", "tier2_verdict": None},
        ])),
        ("open_issues", _loop_state(s1, open_issues=[{"id": "P1-X", "severity": "P1", "status": "open"}])),
        ("tests_unverified", _loop_state(s1, rounds=[
            {"round": 5, "commit_sha": s1, "verdict": "pre_experiment_ok", "p0_count": 0, "p1_count": 0,
             "tests_verified": False, "tier1_verdict": "pass", "tier2_verdict": "approved"},
        ])),
        ("later_abbrev_fail", _loop_state(s1, rounds=[
            {"round": 4, "commit_sha": s1, "verdict": "pre_experiment_ok", "p0_count": 0, "p1_count": 0,
             "tests_verified": True, "tier1_verdict": "pass", "tier2_verdict": "approved"},
            {"round": 5, "commit_sha": s1[:12], "verdict": "needs_targeted_fix", "p0_count": 0, "p1_count": 0,
             "tests_verified": False, "tier1_verdict": "needs_surgical_fix", "tier2_verdict": "p1_blocker"},
        ])),
        ("r5_01_reject_in_stop_verdicts", _loop_state(s1, stop_on_verdicts=["reject", "pass"], rounds=[
            {"round": 5, "commit_sha": s1, "verdict": "pre_experiment_ok", "p0_count": 0, "p1_count": 0,
             "tests_verified": True, "tier1_verdict": "pass", "tier2_verdict": "reject"},
        ])),
        ("r5_01_role_swapped", _loop_state(s1, rounds=[
            {"round": 5, "commit_sha": s1, "verdict": "pre_experiment_ok", "p0_count": 0, "p1_count": 0,
             "tests_verified": True, "tier1_verdict": "approved", "tier2_verdict": "pass"},
        ])),
        ("r5_01_reject_round_verdict", _loop_state(s1, stop_on_verdicts=["reject"], rounds=[
            {"round": 5, "commit_sha": s1, "verdict": "reject", "p0_count": 0, "p1_count": 0,
             "tests_verified": True, "tier1_verdict": "pass", "tier2_verdict": "approved"},
        ])),
        ("r5_02_out_of_order_6_5", _loop_state(s1, rounds=[
            {"round": 6, "commit_sha": s1, "verdict": "needs_targeted_fix", "p0_count": 0, "p1_count": 1,
             "tests_verified": False, "tier1_verdict": "pass", "tier2_verdict": "p1_blocker"},
            {"round": 5, "commit_sha": s1, "verdict": "pre_experiment_ok", "p0_count": 0, "p1_count": 0,
             "tests_verified": True, "tier1_verdict": "pass", "tier2_verdict": "approved"},
        ])),
        ("r5_02_duplicate_5_5", _loop_state(s1, rounds=[
            {"round": 5, "commit_sha": s1, "verdict": "needs_targeted_fix", "p0_count": 0, "p1_count": 1,
             "tests_verified": False, "tier1_verdict": "pass", "tier2_verdict": "p1_blocker"},
            {"round": 5, "commit_sha": s1, "verdict": "pre_experiment_ok", "p0_count": 0, "p1_count": 0,
             "tests_verified": True, "tier1_verdict": "pass", "tier2_verdict": "approved"},
        ])),
        ("r5_02_non_positive_round", _loop_state(s1, rounds=[
            {"round": 0, "commit_sha": s1, "verdict": "pre_experiment_ok", "p0_count": 0, "p1_count": 0,
             "tests_verified": True, "tier1_verdict": "pass", "tier2_verdict": "approved"},
        ])),
        ("r5_02_stale_current_round", _loop_state(s1, current_round=4, rounds=[
            {"round": 5, "commit_sha": s1, "verdict": "pre_experiment_ok", "p0_count": 0, "p1_count": 0,
             "tests_verified": True, "tier1_verdict": "pass", "tier2_verdict": "approved"},
        ])),
        ("r5_02_null_current_round", _loop_state(s1, current_round=None)),
        ("r5_02_missing_current_round", _loop_state(s1, current_round="omit")),
        ("r5_02_bool_current_round", _loop_state(s1, current_round=True)),
        ("later_reject_after_pass", _loop_state(s1, rounds=[
            {"round": 5, "commit_sha": s1, "verdict": "pre_experiment_ok", "p0_count": 0, "p1_count": 0,
             "tests_verified": True, "tier1_verdict": "pass", "tier2_verdict": "approved"},
            {"round": 6, "commit_sha": "0" * 40, "verdict": "reject", "p0_count": 0, "p1_count": 0,
             "tests_verified": True, "tier1_verdict": "pass", "tier2_verdict": "reject"},
        ])),
    ):
        git("checkout", "-f", s1)
        (repo / "workflow" / "loop_state_code.json").write_text(json.dumps(state_obj) + "\n")
        git("add", ".")
        git("commit", "-m", f"bad state {tag}")
        bad_state_commits[tag] = git("rev-parse", "HEAD")

    # R5-02 legal remediation positive control: round 6 fails, round 7 remediates and passes cleanly.
    git("checkout", "-f", s1)
    (repo / "workflow" / "loop_state_code.json").write_text(json.dumps(_loop_state(s1, current_round=7, rounds=[
        {"round": 6, "commit_sha": s1, "verdict": "needs_targeted_fix", "p0_count": 0, "p1_count": 1,
         "tests_verified": False, "tier1_verdict": "pass", "tier2_verdict": "p1_blocker"},
        {"round": 7, "commit_sha": s1, "verdict": "pre_experiment_ok", "p0_count": 0, "p1_count": 0,
         "tests_verified": True, "tier1_verdict": "pass", "tier2_verdict": "approved"},
    ])) + "\n")
    git("add", ".")
    git("commit", "-m", "good state remediated 6 fail 7 pass")
    s_remediated_ok = git("rev-parse", "HEAD")

    # Submodule gitlink commit with diff.ignoreSubmodules=all configured locally.
    git("checkout", "-f", s1)
    (repo / "workflow" / "loop_state_code.json").write_text(json.dumps(_loop_state(s1)) + "\n")
    git("add", "workflow/loop_state_code.json")
    git("update-index", "--add", "--cacheinfo", f"160000,{s1},submod")
    git("commit", "-m", "bad gitlink change")
    s_gitlink = git("rev-parse", "HEAD")
    git("config", "diff.ignoreSubmodules", "all")

    git("checkout", "-f", s2)

    with monkeypatch.context() as mp:
        mp.setattr(runner, "ROOT", repo)
        is_anc, diff_files = runner._git_metadata_diff(s1, s2)
        assert is_anc is True
        assert diff_files == ["workflow/loop_state_code.json", "workflow/notes.md"]
        assert all(runner._is_allowed_workflow_metadata_path(p) for p in diff_files)
        runner._verify_committed_loop_state(s2, s1)
        runner._verify_committed_loop_state(s_remediated_ok, s1)

        for tag, pattern in (
            ("later_p0", "did not pass both tiers cleanly"),
            ("web_disabled", "enable both Codex Tier-1 and Web Tier-2"),
            ("open_issues", "still has open audit issues"),
            ("tests_unverified", "did not pass both tiers cleanly"),
            ("later_abbrev_fail", "did not pass both tiers cleanly"),
            ("r5_01_reject_in_stop_verdicts", "did not pass both tiers cleanly"),
            ("r5_01_role_swapped", "did not pass both tiers cleanly"),
            ("r5_01_reject_round_verdict", "did not pass both tiers cleanly"),
            ("r5_02_out_of_order_6_5", "unique strictly increasing positive integers"),
            ("r5_02_duplicate_5_5", "unique strictly increasing positive integers"),
            ("r5_02_non_positive_round", "unique strictly increasing positive integers"),
            ("r5_02_stale_current_round", "current_round is inconsistent"),
            ("r5_02_null_current_round", "current_round is inconsistent"),
            ("r5_02_missing_current_round", "current_round is inconsistent"),
            ("r5_02_bool_current_round", "current_round is inconsistent"),
            ("later_reject_after_pass", "unresolved audit issues after dual-audited commit"),
        ):
            with pytest.raises(ValueError, match=pattern):
                runner._verify_committed_loop_state(bad_state_commits[tag], s1)

        with pytest.raises(ValueError, match="Disallowed git file mode change"):
            runner._git_metadata_diff(s1, s_gitlink)

        is_anc_side, _ = runner._git_metadata_diff(s1, s_side)
        assert is_anc_side is False

        is_anc_code, files_code = runner._git_metadata_diff(s1, s_bad_code)
        assert is_anc_code is True and "app.py" in files_code
        assert not all(runner._is_allowed_workflow_metadata_path(p) for p in files_code)

        with pytest.raises(ValueError, match="Disallowed git file mode change"):
            runner._git_metadata_diff(s1, s_bad_mode)

        with pytest.raises(ValueError, match="must remain a regular file"):
            runner._git_metadata_diff(s1, s_deleted)

        _, files_wf_py = runner._git_metadata_diff(s1, s_wf_py)
        assert not all(runner._is_allowed_workflow_metadata_path(p) for p in files_wf_py)

    # 2. Gate receipt validation + end-to-end freeze -> execute -> verify at S2 and descendant checkout S3.
    assert not runner._is_allowed_workflow_metadata_path("workflow/../app.json")
    assert not runner._is_allowed_workflow_metadata_path("/workflow/loop_state_code.json")
    assert not runner._is_allowed_workflow_metadata_path("workflow/helper.py")
    assert not runner._is_allowed_workflow_metadata_path("README.md")

    protocol_cfg = runner._configuration()
    protocol_cfg["study"] = "Synthetic Round 5 metadata-only gate end-to-end"
    protocol_cfg["map_specs"] = [
        {"map_index": 0, "map_seed": 71, "acquisition_seed": 81, "task_seed": 95},
    ]
    protocol_cfg["fixed_environment_and_sample"].update(
        gn=12, steps_per_map=1200, episode_len=12, tasks_per_map=1, goal_radius_nodes=2,
    )

    def configuration(entropy_hex):
        assert entropy_hex == ""
        return protocol_cfg

    actual_git = {"git_head_sha": s2, "git_tree_sha": s2_tree, "git_clean": True}
    controller = tmp_path / "loop_controller.py"
    controller.write_text("# Synthetic controller\n")
    base_gate = {
        "ok": True,
        "allowed": True,
        "experiment_tier": "confirmation",
        "head_sha": s2,
        "last_any_audited_sha": s1,
        "last_dual_audited_sha": s1,
        "has_head_tier1_audit": False,
        "has_head_tier2_audit": False,
        "diff_stats": {
            "head_sha": s2,
            "effective_base": s1,
            "committed_code_lines": 0,
            "dirty_code_lines": 0,
            "changed_code_lines": 0,
            "changed_code_files": [],
            "core_or_runner_files": [],
            "core_or_runner_touched": False,
        },
        "reasons": [],
    }
    monkeypatch.setattr(runner, "_configuration", configuration)
    monkeypatch.setattr(runner, "_git_identity", lambda: actual_git.copy())
    monkeypatch.setattr(runner, "build_curved_3d_cave_env", _synthetic_confirmation_env)
    monkeypatch.setattr(verifier, "build_curved_3d_cave_env", _synthetic_confirmation_env)
    monkeypatch.setattr(runner.subprocess, "run", lambda *args, **kwargs:
                        SimpleNamespace(returncode=0, stdout=json.dumps(base_gate), stderr=""))
    monkeypatch.setattr(runner, "ROOT", repo)

    output = tmp_path / "meta-gate"
    protocol_sha = runner.freeze(output)
    protocol = runner._load(output / "protocol.json")
    manifest = runner._execute(output, 1, configuration=configuration, controller=controller)
    gate_sha = manifest[runner.GATE_DIGEST]
    manifest_sha = runner._sha(output / "sealed_manifest.json")
    receipt = runner._load(output / runner.GATE_RECEIPT)
    assert receipt["dual_audited_code_sha"] == s1
    assert receipt["dual_audited_is_ancestor"] is True
    assert receipt["metadata_only_diff_files"] == ["workflow/loop_state_code.json", "workflow/notes.md"]

    # End-to-end verifier at S2 AND at later descendant checkout S3.
    for checkout_sha in (s2, s3):
        git("checkout", "-f", checkout_sha)
        verified = verifier._verify(
            output, 1, configuration=configuration, min_wins=1,
            expected_protocol_sha256=protocol_sha,
            expected_gate_receipt_sha256=gate_sha,
            expected_sealed_manifest_sha256=manifest_sha,
        )
        assert verified["integrity_errors"] == 0, verified["integrity_error_details"]
        assert verified["zero_slack_violations"] == verified["undecided_checks"] == 0
    git("checkout", "-f", s2)

    # Codex P1-2 negative controls:
    # (a) Forged direct-HEAD receipt on S2 (both nonexistent controller path AND real controller path) rejected by unpinned verifier.
    forged_direct = {
        "protocol_sha256": protocol_sha,
        "controller_result": {
            "ok": True, "allowed": True, "experiment_tier": "confirmation", "head_sha": s2,
            "has_head_tier1_audit": True, "has_head_tier2_audit": True, "reasons": [],
        },
        "controller_path": "/nonexistent/fake_controller.py",
        "controller_sha256": "0" * 64,
        "actual_head_sha": s2, "actual_tree_sha": s2_tree, "git_clean": True,
        "checked_at_utc": "2026-12-01T00:00:00+00:00",
    }
    with pytest.raises(ValueError, match="controller path or SHA-256"):
        runner._validate_gate_receipt(forged_direct, protocol, protocol_sha)
    forged_direct_real_ctrl = {
        **forged_direct,
        "controller_path": str(controller.resolve()),
        "controller_sha256": runner._sha(controller),
    }
    with pytest.raises(ValueError, match="both post-build audits on a committed ancestor"):
        runner._validate_gate_receipt(forged_direct_real_ctrl, protocol, protocol_sha)
    # Even on a commit with NO committed loop_state_code.json (e.g., S1 before S2), forged direct-HEAD is rejected.
    s1_tree = git("rev-parse", f"{s1}^{{tree}}")
    forged_s1 = {
        **forged_direct_real_ctrl,
        "actual_head_sha": s1, "actual_tree_sha": s1_tree,
        "controller_result": {**forged_direct_real_ctrl["controller_result"], "head_sha": s1},
    }
    with pytest.raises(ValueError, match="both post-build audits on a committed ancestor"):
        runner._validate_gate_receipt(forged_s1, {**protocol, "git_head_sha": s1, "git_tree_sha": s1_tree}, protocol_sha)

    # (b) Runner resume MUST reject an on-disk gate receipt that diverges from the live controller check.
    resume_dir = tmp_path / "resume-tamper"
    resume_proto_sha = runner.freeze(resume_dir)
    resume_proto = runner._load(resume_dir / "protocol.json")
    runner._check_confirmation_gate(controller, resume_proto, resume_dir, resume_proto_sha)
    tampered_existing = runner._load(resume_dir / runner.GATE_RECEIPT)
    tampered_existing["controller_result"]["last_any_audited_sha"] = "f" * 40
    runner._write(resume_dir / runner.GATE_RECEIPT, tampered_existing)
    with pytest.raises(ValueError, match="does not match live controller gate check"):
        runner._check_confirmation_gate(controller, resume_proto, resume_dir, resume_proto_sha)

    # Other negative controls: bool spoofing, non-zero code lines, code files, missing state file, non-workflow file, tampered diff.
    for mutator, pattern in (
        (lambda r: r["controller_result"]["diff_stats"].update(committed_code_lines=False), "both post-build audits"),
        (lambda r: r["controller_result"]["diff_stats"].update(changed_code_lines=1), "both post-build audits"),
        (lambda r: r["controller_result"]["diff_stats"].update(changed_code_files=["app.py"]), "both post-build audits"),
        (lambda r: r["controller_result"]["diff_stats"].update(core_or_runner_touched=True), "both post-build audits"),
        (lambda r: r["controller_result"].update(last_dual_audited_sha=s2), "both post-build audits"),
        (lambda r: r["controller_result"].update(reasons=["open_p0_on_head"]), "allow confirmation cleanly"),
        (lambda r: r.update(metadata_only_diff_files=["workflow/notes.md"]), "loop_state_code.json"),
        (lambda r: r.update(metadata_only_diff_files=["workflow/loop_state_code.json"]), "failed metadata-only verification"),
        (lambda r: r.update(dual_audited_is_ancestor=False), "loop_state_code.json"),
    ):
        bad = json.loads(json.dumps(receipt))
        mutator(bad)
        with pytest.raises(ValueError, match=pattern):
            runner._validate_gate_receipt(bad, protocol, protocol_sha)

    # Live git negative control: if HEAD were s_bad_code, gate rejects even if controller falsely reported 0 changed code lines.
    bad_code_tree = git("rev-parse", f"{s_bad_code}^{{tree}}")
    bad_proto = {**protocol, "git_head_sha": s_bad_code, "git_tree_sha": bad_code_tree}
    bad_receipt = json.loads(json.dumps(receipt))
    bad_receipt["actual_head_sha"] = s_bad_code
    bad_receipt["actual_tree_sha"] = bad_code_tree
    bad_receipt["controller_result"]["head_sha"] = s_bad_code
    bad_receipt["controller_result"]["diff_stats"]["head_sha"] = s_bad_code
    with pytest.raises(ValueError, match="failed metadata-only verification"):
        runner._validate_gate_receipt(bad_receipt, bad_proto, protocol_sha)

    # Protocol frozen on dirty worktree is also rejected.
    with pytest.raises(ValueError, match="clean worktree"):
        runner._validate_gate_receipt(receipt, {**protocol, "git_clean": False}, protocol_sha)

    # Matching protocol/receipt tree SHAs that disagree with the recorded Git commit's real tree are rejected.
    wrong_tree_proto = {**protocol, "git_tree_sha": s1_tree}
    wrong_tree_receipt = {**receipt, "actual_tree_sha": s1_tree}
    with pytest.raises(ValueError, match="does not match recorded Git commit"):
        runner._validate_gate_receipt(wrong_tree_receipt, wrong_tree_proto, protocol_sha)
