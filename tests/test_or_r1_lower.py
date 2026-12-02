"""Unit and verification tests for Frontiers 1A & 2 (`coupled_lower_bound.py`)."""
from __future__ import annotations

import hashlib
import json
import math
from fractions import Fraction
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pytest
from scipy import sparse as sp
from scipy.optimize import linprog
from scipy.spatial import ConvexHull

from learned_portal_phase3.kriging_green_certificates import (
    KrigingGreenSPQLPlanner,
    certify_true_optimal_value_interval,
)
from learned_portal_phase3.kriging_green_certificates.basis_and_priors import (
    collect_chronological_split_passive,
)
from learned_portal_phase3.or_r1_upgrades import coupled_lower_bound
from learned_portal_phase3.or_r1_upgrades.coupled_lower_bound import (
    _certify_holder_blended_vertex_v_space,
    _project_row_onto_cap_simplex,
    build_constrained_operational_policies,
    build_global_drift_ucorridor_ssp,
    certify_constrained_policies_prop5,
    certify_intersected_lower_bound,
    certify_subspace_polytope_lower_bound,
    circumscribed_unit_ball_polytope,
    coupled_lower_result_to_json_record,
    run_exp_coupled_lower_and_prop5,
    sample_ucorridor_detour_tasks,
)
from learned_portal_phase3.or_supplementary.exp2_or_fulfillment_network import (
    build_multi_hub_fulfillment_ssp,
    sample_fulfillment_od_tasks,
)
from learned_portal_phase3.or_supplementary.oracle_and_utils import post_seal_structural_witnesses, sanitize_for_json
from learned_portal_phase3.row_confidence_study.row_kl_certificates import build_row_kl_confidence_table
from learned_portal_phase3.spql_core import (
    EmpiricalTrajectoryDataset,
    UnknownDiscreteKLEnv,
    backward_reachable_mask,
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


@pytest.mark.parametrize("dim", [1, 2, 3, 4])
@pytest.mark.parametrize("scale", [math.ulp(0.0), 1e-300, 1e308])
def test_circumscribed_polytopes_handle_extreme_radius(dim: int, scale: float) -> None:
    verts, meta = circumscribed_unit_ball_polytope(dim, radius_scale=scale, n_2d_sides=7)
    assert np.all(np.isfinite(verts))
    assert meta["verified_inradius"] >= scale
    if dim > 1:
        with pytest.raises(ValueError, match="overflow float64"):
            circumscribed_unit_ball_polytope(dim, radius_scale=np.finfo(float).max)


def _three_state_shortcut_env() -> UnknownDiscreteKLEnv:
    return UnknownDiscreteKLEnv(
        name="unobserved_known_shortcut",
        n_states=3,
        coords=np.arange(3, dtype=float)[:, None],
        P_true=sp.csr_matrix([[0., 0.5, 0.5], [0., 0., 1.], [0., 0., 1.]]),
        q_true=np.ones(3),
        q_min=0.25,
        q_max=2.0,
        lam=1.0,
        cost_noise_std=0.0,
    )


def test_track2a_tabular_intersection_allows_unobserved_known_shortcut() -> None:
    env = _three_state_shortcut_env()
    visits = np.array([1, 1, 1])
    counts = sp.csr_matrix([[0, 1, 0], [0, 0, 1], [0, 0, 1]])
    ds = EmpiricalTrajectoryDataset(3, 3, visits, counts, env.q_true.copy(), env.q_min, env.q_max, env.lam)
    planner = SimpleNamespace(
        N=3,
        regime="regime_b2_track2a",
        lower_support_csr=(env.P_true > 0).astype(float),
        lower_P_lo_csr=sp.csr_matrix([[0., 0.25, 0.], [0., 0., 1.], [0., 0., 1.]]),
        lower_P_hi_csr=sp.csr_matrix([[0., 1., 0.75], [0., 0., 1.], [0., 0., 1.]]),
        lower_rho_unobs=np.zeros(3),
        q_lo=env.q_true,
        q_min=env.q_min,
        lam=env.lam,
        tabular_table=build_row_kl_confidence_table(ds),
        kg_row_table=None,
        certify_lower_bounds_pair=lambda *args, **kwargs: {"L": 1.0, "L_direct": 1.0, "L_row": 1.0},
    )
    gm = np.array([False, False, True])
    v_lo, _ = certify_true_optimal_value_interval(env, gm, 0.0, 0)
    result = certify_intersected_lower_bound(planner, 0, gm)
    assert result["L_box_cap_tab_kl"] > result["L_base"]
    assert result["L_intersect"] <= v_lo


def test_holder_blended_vertex_certifies_finite_mixed_alpha_bound() -> None:
    env = _three_state_shortcut_env()
    gm = np.array([False, False, True])
    support = (env.P_true > 0).astype(float)
    alpha = np.array([0.5, 1.0, 1.0])
    assert 0.0 < alpha[~gm].min() < 1.0
    # W >= P* componentwise, with a nonzero log-normalization shift.
    L_poly, diag = _certify_holder_blended_vertex_v_space(
        support, env.P_true, env.P_true, 1.5 * env.P_true.data, np.full(3, 1.5),
        alpha, env.q_true, 0.5, env.lam, gm, 0,
    )
    v_lo, _ = certify_true_optimal_value_interval(env, gm, 0.0, 0)
    assert diag["status"] == "certified_holder_blended_v_space"
    assert math.isfinite(L_poly)
    assert L_poly <= v_lo


def test_all_zero_alpha_fallback_python_and_json_contract() -> None:
    visits = np.array([2, 2])
    counts = sp.csr_matrix([[1, 1], [1, 1]])
    # Every observed cost is q_min. Keeping the entire floor forces alpha to zero.
    ds = EmpiricalTrajectoryDataset(2, 4, visits, counts, visits.astype(float), 1.0, 2.0, 1.0)
    planner = KrigingGreenSPQLPlanner(
        ds, regime="regime_b2_track2a", coords=np.array([[0., 0.], [1., 0.]]),
        known_support_csr=counts, n_cost_basis=2, n_drift_landmarks=1,
    )
    res = certify_subspace_polytope_lower_bound(planner, 0, np.array([False, True]), q_keep_frac=1.0)
    assert res["alpha_mean"] == 0.0
    assert res["status"] == "polytope_fallback_to_intersect"
    assert res["L_poly"] == res["L_poly_vertex_max"] == -math.inf
    assert math.isfinite(res["L_intersect"])
    assert res["L_coupled"] == res["L_intersect"]

    json_rec = coupled_lower_result_to_json_record(res)
    assert json_rec["L_poly"] is None and json_rec["L_poly_vertex_max"] is None
    decoded = json.loads(json.dumps(sanitize_for_json(json_rec), allow_nan=False))
    assert decoded["L_poly"] is None and decoded["L_poly_vertex_max"] is None


def test_expedite_projection_respects_tiny_cap() -> None:
    caps = np.array([1.5e-20, 0.55, 0.55])
    proposed = np.array([1e-15, 0.5, 0.5 - 1e-15])
    projected = _project_row_onto_cap_simplex(proposed, caps)
    assert np.all(projected >= 0.0)
    assert np.all(projected <= caps)
    assert math.fsum(projected) == 1.0


@pytest.mark.parametrize("key,kappa", [("expedite_cap_1p5", 1.5), ("expedite_cap_2p0", 2.0)])
def test_expedite_projection_preserves_subnormal_goal_exit(key: str, kappa: float) -> None:
    tiny = 5e-324
    nominal = sp.csr_matrix([[0., 1., 0.], [0., 1., tiny], [0., 0., 1.]])
    gm = np.array([False, False, True])
    costs = np.array([1., tiny, 0.])
    planner = SimpleNamespace(
        N=3, cost_cert=None, q_lo=costs, trans_cert=SimpleNamespace(P_hat_kg_full_csr=nominal),
    )
    proposed = nominal[~gm].copy()
    proposed[1, 2] = 3 * tiny  # Exceeds both caps on the sole exit to the goal.
    result = build_constrained_operational_policies(planner, proposed, gm, 0)[key]
    assert result["binding_rows"] == 1
    policy = result["Pi_ext_csr"]
    assert policy[1, 2] == tiny
    assert np.all(backward_reachable_mask(sp.vstack([policy, nominal[gm]], format="csr"), gm))

    # Binary64 rounds 1.5 * tiny up to 2 * tiny. Check the real cap exactly.
    for row, reference in zip(policy.toarray(), nominal[~gm].toarray()):
        for weight, nominal_weight in zip(row, reference):
            assert 0 <= Fraction(weight) <= Fraction(kappa) * Fraction(nominal_weight)

    # Both deployed rows equal the passive rows, hence their KL costs are zero.
    # State 0 visits state 1 once, then state 1 tries the goal until it succeeds.
    np.testing.assert_array_equal(policy.toarray(), nominal[~gm].toarray())
    exit_weight = Fraction(policy[1, 2])
    exit_probability = exit_weight / (Fraction(policy[1, 1]) + exit_weight)
    exact_cost = Fraction(costs[0]) + Fraction(costs[1]) / exit_probability
    assert exact_cost == 2 + Fraction(tiny)


@pytest.mark.parametrize("key,kappa", [("expedite_cap_1p5", 1.5), ("expedite_cap_2p0", 2.0)])
def test_expedite_projection_preserves_exit_after_upward_rounding(key: str, kappa: float) -> None:
    tiny = 5e-324
    passive = np.zeros((7, 7))
    passive[0] = [1 / 6] * 6 + [tiny]
    passive[1:6, 0] = 1.0
    passive[6, 6] = 1.0
    normalized = passive[0] / np.sum(passive[0])
    assert math.fsum(normalized) > 1.0
    assert normalized[6] == tiny

    nominal = sp.csr_matrix(passive)
    gm = np.arange(7) == 6
    costs = np.where(gm, 0.0, tiny)
    planner = SimpleNamespace(
        N=7, cost_cert=None, q_lo=costs, trans_cert=SimpleNamespace(P_hat_kg_full_csr=nominal),
    )
    result = build_constrained_operational_policies(planner, nominal[~gm], gm, 0)[key]
    policy = result["Pi_ext_csr"].toarray()
    assert policy[0, 6] == tiny
    assert math.fsum(policy[0]) == 1.0
    assert all(Fraction(w) <= Fraction(kappa) * Fraction(p) for w, p in zip(policy[0], normalized))
    np.testing.assert_array_equal(policy, passive[~gm])  # The deployed policy has zero KL cost.

    # Each attempt at state 0 costs tiny. A visit to states 1..5 costs one extra step.
    weights = list(map(Fraction, policy[0]))
    exit_probability = weights[6] / sum(weights)
    detour_probability = sum(weights[1:6]) / sum(weights)
    exact_cost = Fraction(tiny) * (1 + detour_probability) / exit_probability
    assert exact_cost == 11 * Fraction(1 / 6) + Fraction(tiny)


def test_curfew_protects_only_positive_policy_route_to_goal() -> None:
    nominal = sp.csr_matrix([
        [0.25, 0.25, 0.25, 0.25, 0.0],
        [0.0, 0.0, 1.0, 0.0, 0.0],
        [0.0, 0.0, 0.0, 0.0, 1.0],
        [0.0, 0.0, 0.0, 0.0, 1.0],
        [0.0, 0.0, 0.0, 0.0, 1.0],
    ])
    Pi_u = nominal[:4].copy()
    Pi_u.data[:4] = [0.5, 0.5, 0.0, 0.0]
    planner = SimpleNamespace(
        N=5, cost_cert=None, q_lo=np.ones(5),
        trans_cert=SimpleNamespace(P_hat_kg_full_csr=nominal, model_support_csr=(nominal > 0).astype(float)),
    )
    gm = np.array([False, False, False, False, True])
    result = build_constrained_operational_policies(planner, Pi_u, gm, 0)["blocked_corridor_curfew"]
    Pi_blk = result["Pi_ext_csr"]
    assert Pi_blk[0, 1] > 0.0
    assert result["binding_rows"] == 0
    Pi_blk_full = sp.vstack([Pi_blk, sp.csr_matrix((1, 5))], format="csr")
    assert np.all(backward_reachable_mask(Pi_blk_full, gm))


@pytest.mark.parametrize("j_interval,uppers,expected", [
    ((2.0, 2.5), (float("nan"), -math.inf, math.inf), (2, 2, 0)),
    ((2.0, 2.5), (1.9, 2.1, 2.5), (2, 1, 1)),
    ((1.0, 2.0), (2.0, 2.0, 2.0), (3, 0, 1)),
    ((math.inf, math.inf), (math.inf, math.inf, math.inf), (0, 1, 0)),
    ((-math.inf, math.inf), (math.inf, math.inf, math.inf), (0, 1, 0)),
    ((float("nan"), 2.5), (math.inf, math.inf, math.inf), (0, 1, 0)),
])
def test_prop5_oracle_uses_strict_interval_checks(monkeypatch, j_interval, uppers, expected) -> None:
    env = _three_state_shortcut_env()
    gm = np.array([False, False, True])
    policy = env.P_true[~gm]
    planner = SimpleNamespace(tabular_table=None, cost_cert=None, trans_cert=None, lam=1.0)
    monkeypatch.setattr(coupled_lower_bound, "build_constrained_operational_policies", lambda *args: {
        "test": {"Pi_ext_csr": policy, "label": "Test", "binding_rows": 0, "binding_frac": 0.0},
    })
    monkeypatch.setattr(coupled_lower_bound, "certify_true_optimal_value_interval", lambda *args: (1.25, 1.5))
    monkeypatch.setattr(coupled_lower_bound, "certify_true_policy_value_interval", lambda *args: j_interval)
    monkeypatch.setattr(coupled_lower_bound, "evaluate_global_coupled_policy_upper_bound", lambda *args, **kwargs: (
        uppers[0], dict(zip(("U_global", "U_struct_row", "U_tabular_row"), uppers)),
    ))
    result = certify_constrained_policies_prop5(env, planner, policy, gm, 0)
    assert tuple(result[k] for k in ("oracle_pass_count", "zero_slack_violations", "undecided_checks")) == expected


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
        eps_logit_inf=0.002,
    )
    witnesses = post_seal_structural_witnesses(env, pl)
    assert witnesses["cost_contract"]["passed"] is True
    assert witnesses["cost_contract"]["max_tail_ratio"] < 1.0
    assert witnesses["transition_contract"]["passed"] is True
    assert witnesses["transition_contract"]["max_abs_logit_residual_hi"] < 1e-12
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

    # Verify Proposition 5 certification & zero-slack oracle checks (both phi_goal=0 and negative phi_goal=-10)
    p5 = certify_constrained_policies_prop5(env, pl, res_pq["Pi_ext_csr"], gm, s0)
    assert p5["zero_slack_violations"] == 0
    assert p5["undecided_checks"] == 0
    for pk, pv in p5["policies"].items():
        assert pv["U_global"] is not None and math.isfinite(pv["U_global"])
        assert pv["U_struct_row"] is not None and math.isfinite(pv["U_struct_row"])
        assert pv["U_global"] <= pv["U_struct_row"] + 1e-9
        assert pv["J_true"] <= pv["U_global"] + 1e-12
    p5_neg = certify_constrained_policies_prop5(env, pl, res_pq["Pi_ext_csr"], gm, s0, phi_goal=-10.0)
    assert p5_neg["zero_slack_violations"] == 0
    assert p5_neg["undecided_checks"] == 0


def test_smoke_driver_outputs_and_zero_violations(tmp_path: Path) -> None:
    summary = run_exp_coupled_lower_and_prop5(smoke=True, max_workers=2, output_dir=tmp_path)
    assert summary["all_zero_slack_verified"] is True
    assert summary["all_zero_slack_and_witnesses_verified"] is True
    assert summary["all_witnesses_passed"] is True
    assert {w["domain"] for w in summary["structural_witnesses"]} == {"ucorridor", "fulfillment", "cave3d"}
    assert summary["zero_slack_violations"] == 0
    assert summary["undecided_checks"] == 0
    assert summary["oracle_pass_count"] >= 40
    assert (tmp_path / "coupled_lower_and_prop5_summary.json").exists()
    assert (tmp_path / "coupled_lower_and_prop5_report.md").exists()
    assert (tmp_path / "sha256_manifest.json").exists()
    loaded = json.loads((tmp_path / "coupled_lower_and_prop5_summary.json").read_text(encoding="utf-8"))
    assert loaded["frontier_1a"]["ucorridor_lowdim"]["mean_gain_coupled_vs_base"] > 0.5
    assert loaded["frontier_2_prop5"]["fulfillment"]["expedite_cap_1p5"]["zero_slack_violations"] == 0
    assert loaded["source_sha256"] == hashlib.sha256(Path(coupled_lower_bound.__file__).read_bytes()).hexdigest()
    assert all(loaded["software_versions"][name] for name in ("python", "numpy", "scipy", "mpmath"))

    lower = loaded["frontier_1a"]
    records = [r for domain in lower.values() for r in domain["records"]]
    assert len(records) == 8
    for name, domain in lower.items():
        seeds = domain["per_seed_records"]
        assert [r["seed"] for r in seeds] == domain["seeds"]
        assert np.mean([r["effective_rank_d_eff"] for r in seeds]) == domain["mean_eff_rank_P"]
        assert np.mean([r["top3_energy_fraction"] for r in seeds]) == pytest.approx(domain.get("mean_top3_energy_P", 1.0))
        assert np.mean([r["effective_rank_d_eff_Q"] for r in seeds]) == domain["mean_eff_rank_Q"]
        for r in seeds:
            assert r["p_theta"] == domain["p_theta"]
            assert r["effective_rank_d_eff_P"] == r["effective_rank_d_eff"]
            energy = r["top_k_energy_P"]
            assert set(energy) == {"1", "2", "3", "4"}
            assert all(math.isfinite(energy[k]) for k in ("1", "2", "3"))
            assert energy["3"] == r["top3_energy_fraction"]
            if name == "ucorridor_lowdim":
                assert r["p_theta"] == 3 and energy["4"] is None
            else:
                assert isinstance(energy["4"], float) and math.isfinite(energy["4"])

    for domain, classes in loaded["frontier_2_prop5"].items():
        queries = {(r["seed"], r["query_idx"]) for r in lower[domain]["records"]}
        for policy, group in classes.items():
            rows = group["records"]
            assert len(rows) == group["n_queries"] == len(queries)
            assert {(r["seed"], r["query_idx"]) for r in rows} == queries
            for r in rows:
                assert (r["domain"], r["policy_class"]) == (domain, policy)
                assert {"s0", "binding_row_fraction", "U_global", "U_struct_row",
                        "U_gain_vs_struct_row", "overestimation_reduction"} <= r.keys()
                assert r["J_interval"][0] <= r["J_true"] <= r["J_interval"][1]
                assert r["tabular_is_inf"] == (r["U_tabular_row"] == "+inf")
                assert len(bytes.fromhex(r["policy_sha256"])) == 32
            records.extend(rows)
    assert len(records) == 8 + 24
    for key in ("oracle_pass_count", "zero_slack_violations", "undecided_checks"):
        assert sum(r[key] for r in records) == loaded[key]
