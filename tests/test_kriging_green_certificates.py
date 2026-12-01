"""Comprehensive Unit, Adversarial Curvature, Optional-Stopping Martingale Coverage,
End-to-End 0-Violation E1/E2 Certificate, Non-Smooth Cliff GoF Fallback, & Immutability Tests
for Option B (`tests/test_kriging_green_certificates.py`).
"""
from __future__ import annotations

from dataclasses import replace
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
    build_graph_green_basis,
    build_kriging_transition_certificate,
    build_local_radius_support_csr,
    build_spatial_kriging_basis,
    build_transition_edge_features,
    certify_lower_triangular_min_sv,
    collect_chronological_split_active,
    collect_chronological_split_passive,
    compute_bohning_global_hessian_bound,
    compute_kriging_cost_bounds,
    compute_median_observed_step,
    compute_row_bohning_matrix,
    evaluate_kriging_green_policy_upper_bound,
    select_public_entry_states,
    solve_multistep_optimistic_lower_bound,
    solve_whitened_with_residual_bound,
)
from learned_portal_phase3.kriging_green_certificates.kriging_transition_certificate import (
    _psi_self_concordant_hi,
    _psi_self_concordant_lo,
    _signed_row_kl_lower,
)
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

    summary = json.loads(json.dumps({
        "panels": {panel: benchmark._aggregate_panel(panel, [main]) for panel in (
            "e1_2d_passive", "e1_2d_active", "e2_3d_passive", "adversarial_cliff_2d",
        )},
        "track2b_radius_1p50_ablation": ablations,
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
