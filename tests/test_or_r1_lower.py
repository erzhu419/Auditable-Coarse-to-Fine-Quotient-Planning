"""Unit and verification tests for Frontiers 1A & 2 (`coupled_lower_bound.py`)."""
from __future__ import annotations

import json
import math
from pathlib import Path
import numpy as np
import pytest
from scipy.optimize import linprog
from scipy.spatial import ConvexHull

from learned_portal_phase3.kriging_green_certificates import (
    KrigingGreenSPQLPlanner,
    certify_true_optimal_value_interval,
)
from learned_portal_phase3.kriging_green_certificates.basis_and_priors import (
    collect_chronological_split_passive,
)
from learned_portal_phase3.or_r1_upgrades.coupled_lower_bound import (
    build_constrained_operational_policies,
    build_global_drift_ucorridor_ssp,
    certify_constrained_policies_prop5,
    certify_intersected_lower_bound,
    certify_subspace_polytope_lower_bound,
    circumscribed_unit_ball_polytope,
    run_exp_coupled_lower_and_prop5,
    sample_ucorridor_detour_tasks,
)
from learned_portal_phase3.or_supplementary.exp2_or_fulfillment_network import (
    build_multi_hub_fulfillment_ssp,
    sample_fulfillment_od_tasks,
)


@pytest.mark.parametrize("dim,expected_n", [(1, 2), (2, 12), (3, 20), (4, 24)])
def test_circumscribed_polytopes_contain_unit_ball(dim: int, expected_n: int) -> None:
    rng = np.random.default_rng(2026 + dim)
    scale = 1.07
    verts, meta = circumscribed_unit_ball_polytope(dim, radius_scale=scale)
    assert verts.shape == (expected_n, dim)
    assert meta["verified_inradius"] >= scale

    # Test 2,000 random points on the boundary sphere ||x||_2 = scale via half-space inequalities
    pts = rng.normal(size=(2000, dim))
    pts = pts / np.linalg.norm(pts, axis=1, keepdims=True) * scale
    if dim == 1:
        assert np.all(pts[:, 0] >= float(np.min(verts[:, 0])))
        assert np.all(pts[:, 0] <= float(np.max(verts[:, 0])))
    else:
        hull = ConvexHull(verts)
        # hull.equations: a . x + b <= 0 for interior/boundary points
        vals = pts @ hull.equations[:, :-1].T + hull.equations[:, -1][None, :]
        assert float(np.max(vals)) <= 1e-10

    # Exact LP convex-combination check on 25 extreme boundary vectors
    A_eq = np.vstack([verts.T, np.ones((1, expected_n))])
    c_zero = np.zeros(expected_n)
    for idx in range(25):
        b_eq = np.append(pts[idx], 1.0)
        sol = linprog(c_zero, A_eq=A_eq, b_eq=b_eq, bounds=(0.0, 1.0), method="highs")
        assert sol.success, f"LP convex combination failed for dim={dim}, idx={idx}"


def test_ucorridor_polytope_strictly_tightens_lower_bound_zero_violations() -> None:
    env, sup, idx_map = build_global_drift_ucorridor_ssp(seed=9000)
    split = collect_chronological_split_passive(env, total_steps=12000, prefix_frac=0.50, episode_len=80, seed=9400)
    pl = KrigingGreenSPQLPlanner(
        split.full_dataset,
        regime="regime_b2_track2a",
        coords=env.coords,
        known_support_csr=sup,
        delta=0.05,
        n_cost_basis=16,
        B_q=0.50,
        n_drift_landmarks=1,
        n_self_landmarks=0,
        B_theta=1.0,
        eps_logit_inf=0.0,
    )
    tasks = sample_ucorridor_detour_tasks(idx_map, env.n_states, n_tasks=2)
    for s0, gm in tasks:
        v_lo, v_hi = certify_true_optimal_value_interval(env, gm, 0.0, s0)
        res = certify_subspace_polytope_lower_bound(pl, s0, gm, k_subspace=3)
        assert res["p_theta"] == 3
        assert res["all_full_alpha"] is True
        assert res["L_poly"] is not None
        # Zero-slack oracle soundness!
        assert res["L_base"] <= v_lo
        assert res["L_intersect"] <= v_lo
        assert res["L_poly"] <= v_lo
        assert res["L_coupled"] <= v_lo
        # Strictly tightens rectangular baseline on non-monotone U-corridor!
        assert res["L_poly"] > res["L_base"] + 0.5


def test_prop5_constrained_policies_and_high_dim_asymmetry() -> None:
    spec = build_multi_hub_fulfillment_ssp(seed=7000, small_smoke=False)
    env = spec.env
    sup_true = (env.P_true > 0).astype(float).tocsr()
    sup_true.sort_indices()
    split = collect_chronological_split_passive(env, total_steps=180000, prefix_frac=0.50, episode_len=90, seed=7400)
    pl = KrigingGreenSPQLPlanner(
        split.full_dataset, regime="regime_b2_track2a", coords=env.coords, known_support_csr=sup_true, delta=0.05
    )
    tasks = sample_fulfillment_od_tasks(spec, n_tasks=2, seed=7800, goal_radius_nodes=4)
    s0, gm = tasks[0]
    v_lo, v_hi = certify_true_optimal_value_interval(env, gm, 0.0, s0)

    # High-dimensional asymmetry & simultaneous intersection
    inter = certify_intersected_lower_bound(pl, s0, gm)
    assert inter["L_intersect"] >= inter["L_base"]
    assert inter["L_intersect"] <= v_lo
    res_hi = certify_subspace_polytope_lower_bound(pl, s0, gm, k_subspace=2, intersect_info=inter)
    assert res_hi["L_coupled"] >= inter["L_intersect"]
    assert res_hi["L_coupled"] <= v_lo
    assert res_hi["eff_rank_P"] is not None and res_hi["eff_rank_P"] > 25.0

    # Proposition 5 constrained policy classes
    res_pq = pl.solve_coarse_spql_policy(s0, gm, include_row_kl_lower=True, polish_rounds=0)
    pols = build_constrained_operational_policies(pl, res_pq["Pi_ext_csr"], gm, s0)
    assert set(pols.keys()) == {
        "expedite_cap_1p5",
        "expedite_cap_2p0",
        "blocked_corridor_curfew",
        "conservative_blend_0p35",
    }
    # Verify exact cap feasibility on expedite_cap_1p5
    ext = np.flatnonzero(~gm)
    P_nom_ext = pl.trans_cert.P_hat_kg_full_csr[ext].tocsr()
    Pi_15 = pols["expedite_cap_1p5"]["Pi_ext_csr"].tocsr()
    assert np.allclose(np.asarray(Pi_15.sum(axis=1)).ravel(), 1.0, atol=1e-11)
    assert np.all(Pi_15.data >= -1e-15)
    # Check elementwise ratio <= 1.5 + 1e-8
    P_nom_dense_ratio = []
    for r in range(len(ext)):
        p_r = P_nom_ext.data[P_nom_ext.indptr[r]:P_nom_ext.indptr[r + 1]]
        p_r = p_r / np.sum(p_r)
        pi_r = Pi_15.data[Pi_15.indptr[r]:Pi_15.indptr[r + 1]]
        P_nom_dense_ratio.append(float(np.max(pi_r / np.maximum(p_r, 1e-300))))
    assert max(P_nom_dense_ratio) <= 1.5 + 1e-8

    # Verify Proposition 5 certification & zero-slack oracle checks
    p5 = certify_constrained_policies_prop5(env, pl, res_pq["Pi_ext_csr"], gm, s0)
    assert p5["zero_slack_violations"] == 0
    assert p5["undecided_checks"] == 0
    for pk, pv in p5["policies"].items():
        assert pv["U_global"] is not None and math.isfinite(pv["U_global"])
        assert pv["U_struct_row"] is not None and math.isfinite(pv["U_struct_row"])
        assert pv["U_global"] <= pv["U_struct_row"] + 1e-9
        assert pv["J_true"] <= pv["U_global"] + 1e-12


def test_smoke_driver_outputs_and_zero_violations(tmp_path: Path) -> None:
    summary = run_exp_coupled_lower_and_prop5(smoke=True, max_workers=2, output_dir=tmp_path)
    assert summary["all_zero_slack_verified"] is True
    assert summary["zero_slack_violations"] == 0
    assert summary["undecided_checks"] == 0
    assert summary["oracle_pass_count"] >= 40
    assert (tmp_path / "coupled_lower_and_prop5_summary.json").exists()
    assert (tmp_path / "coupled_lower_and_prop5_report.md").exists()
    assert (tmp_path / "sha256_manifest.json").exists()
    loaded = json.loads((tmp_path / "coupled_lower_and_prop5_summary.json").read_text(encoding="utf-8"))
    assert loaded["frontier_1a"]["ucorridor_lowdim"]["mean_gain_coupled_vs_base"] > 0.5
    assert loaded["frontier_2_prop5"]["fulfillment"]["expedite_cap_1p5"]["zero_slack_violations"] == 0
