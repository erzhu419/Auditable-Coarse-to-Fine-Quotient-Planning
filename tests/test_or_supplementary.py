"""Comprehensive Unit, Structural-Contract, Counterfactual-Chain, GoF-Fallback, CLI-Manifest,
and Frozen-Immutability Tests for the Operations Research Supplementary Experiment Suite
(`tests/test_or_supplementary.py`).
"""
from __future__ import annotations

import json
import math
from pathlib import Path

import numpy as np
import pytest
from scipy.sparse.csgraph import connected_components

from learned_portal_phase3.kriging_green_certificates import (
    build_local_radius_support_csr,
    build_spatial_kriging_basis,
    build_transition_edge_features,
    compute_support_reference_step,
    run_option_b_confirmation as conf_mod,
    verify_finite_feature_cost_contract,
    verify_finite_feature_transition_contract,
)
from learned_portal_phase3.or_supplementary import (
    build_multi_hub_fulfillment_ssp,
    run_exp1_radius_false_positives,
    run_exp2_or_fulfillment_network,
    run_exp3_conservatism_and_gap,
    run_exp4_prior_misspecification,
    sample_fulfillment_od_tasks,
    verify_frozen_packages_untouched,
)
from learned_portal_phase3.or_supplementary.exp3_conservatism_and_gap import (
    AMORTIZATION_KS,
)
from learned_portal_phase3.or_supplementary.oracle_and_utils import sha256_file
from learned_portal_phase3.or_supplementary.run_or_supplementary_suite import (
    main as suite_cli_main,
    parse_experiment_list,
)
from learned_portal_phase3.spql_core import build_curved_3d_cave_env


def test_frozen_baselines_and_confirmation_protocol_untouched():
    """Verify 0 edits to frozen Phase-I/II/III, Option A, and Option B confirmation protocol."""
    status = verify_frozen_packages_untouched()
    assert status["option_b_confirmation_source_count"] == 11
    assert status["option_b_confirmation_config_keys"] == 16
    conf = conf_mod._configuration()
    assert len(conf["map_specs"]) == 8
    assert conf["primary_endpoint"]["comparison"].startswith("Coarse-SPQL")


def test_exp1_full_e2_geometry_false_positives_and_smoke_zero_slack():
    """Verify full-scale gn=38 r_max=1.50*h_grid has >100k false-positive edges and smoke run has 0 violations."""
    # 1. Exact full-scale geometry check on E2 dev seed 5000 (gn=38)
    env38 = build_curved_3d_cave_env(seed=5000, gn=38)
    sup38 = (env38.P_true > 0).astype(float).tocsr()
    h38 = 2.0 / 37.0
    cand_105 = build_local_radius_support_csr(env38.coords, 1.05 * h38)
    cand_150 = build_local_radius_support_csr(env38.coords, 1.50 * h38)

    assert int(sup38.multiply(cand_105).nnz) == int(sup38.nnz)
    assert int(sup38.multiply(cand_150).nnz) == int(sup38.nnz)
    fp_150 = int(cand_150.nnz - sup38.nnz)
    assert fp_150 > 100_000
    assert fp_150 / float(cand_150.nnz) > 0.50

    # 2. End-to-end smoke execution of Exp 1 (50/50 split, both 1.05h and 1.50h)
    res1 = run_exp1_radius_false_positives(smoke=True, max_workers=1)
    assert res1["zero_slack_violations"] == 0
    assert res1["undecided_checks"] == 0
    assert res1["oracle_pass_count"] > 0

    r105 = res1["pooled_by_radius"]["r_1.05h"]
    r150 = res1["pooled_by_radius"]["r_1.50h"]
    assert r105["total_missed_true_edges"] == 0
    assert r150["total_missed_true_edges"] == 0
    assert r105["total_o1_false_positive_edges"] == 0
    assert r150["total_o1_false_positive_edges"] == 0
    assert r150["mean_false_positive_edges"] > 10_000
    assert r150["mean_false_positive_fraction"] > 0.50
    assert 0.0 < r105["pooled_W_ratio_coarse"] < 1.0
    assert 0.0 < r105["pooled_W_ratio_full"] < 1.0
    assert 0.0 < r150["pooled_W_ratio_coarse"] < 1.05
    assert 0.0 < r150["pooled_W_ratio_full"] < 1.25


def test_exp2_fulfillment_ssp_full_topology_witnesses_and_smoke_hierarchy():
    """Verify all 4 full-scale OR fulfillment networks (7000..7003) satisfy state/SSP/witness contracts
    and smoke hierarchy run passes at 0.0 slack.
    """
    for sd in (7000, 7001, 7002, 7003):
        spec = build_multi_hub_fulfillment_ssp(seed=sd, small_smoke=False)
        env = spec.env
        assert 2400 <= env.n_states <= 3200
        assert env.coords.shape == (env.n_states, 3)
        assert float(np.min(env.coords)) >= 0.0
        assert float(np.max(env.coords)) <= 1.0
        assert 0.005 < float(np.mean(spec.is_interhub_portal)) < 0.05

        sup = (env.P_true > 0).astype(float).tocsr()
        sup.sort_indices()
        n_scc, _ = connected_components(sup, directed=True, connection="strong")
        assert n_scc == 1

        tasks = sample_fulfillment_od_tasks(spec, n_tasks=16, seed=sd + 800, goal_radius_nodes=8)
        assert len(tasks) == 16
        _, v_star_vec = env.true_desirability_and_value(tasks[0][1], 0.0)
        assert np.all(np.isfinite(v_star_vec))

        # Verify declared 3D RKHS cost and transition contracts hold on every network seed
        cb = build_spatial_kriging_basis(env.coords, n_landmarks=180, kernel_kind="rbf", lengthscale=0.40, c0_sq=0.25)
        cw = verify_finite_feature_cost_contract(
            env.q_true, 0.5 * (env.q_min + env.q_max), cb.Psi, cb.nystrom_tail_sd, 0.50, 0.0
        )
        assert cw["passed"] is True

        db = build_spatial_kriging_basis(env.coords, n_landmarks=16, kernel_kind="rbf", lengthscale=0.48, c0_sq=0.25)
        h_ref = compute_support_reference_step(env.coords, sup)
        et = build_transition_edge_features(sup, env.coords, db.Psi, h_med=h_ref, self_base_logit=-1.75)
        tw = verify_finite_feature_transition_contract(env.P_true, sup, et, 1.3, 0.028, 0.40, 0.50)
        assert tw["passed"] is True

    res2 = run_exp2_or_fulfillment_network(smoke=True, max_workers=1)
    assert res2["zero_slack_violations"] == 0
    assert res2["undecided_checks"] == 0
    assert 0.0 < res2["pooled_ratios"]["track2a_over_tabular_known_coarse"] < 1.0
    assert 0.0 < res2["pooled_ratios"]["track2a_coarse_over_rowkl_option_a"] < 1.0


def test_exp3_pareto_counterfactual_chain_and_amortization():
    """Verify Part 3A Pareto, Part 3B counterfactual inequality chain, and Part 3C amortization curves."""
    res3 = run_exp3_conservatism_and_gap(smoke=True, max_workers=1)
    assert res3["zero_slack_violations"] == 0
    assert res3["undecided_checks"] == 0

    for arm in ("coarse_spql_polish_0", "coarse_spql_polish_1", "full_res_imp_0", "full_res_imp_1", "full_res_imp_2"):
        assert arm in res3["part_3a_pareto"]
        assert res3["part_3a_pareto"][arm]["zero_slack_violations"] == 0

    for mode_key in ("coarse_spql", "full_res"):
        gb = res3["part_3b_gap_attribution"][mode_key]
        assert gb["all_chain_inequalities_hold"] is True
        assert gb["zero_slack_violations"] == 0

    # Check exact task-level counterfactual ordering
    map0 = res3["per_map"][0]
    for task_rec in map0["gap_attribution_coarse_tasks"] + map0["gap_attribution_full_tasks"]:
        l_joint = task_rec["L_joint"]
        l_cost = task_rec["L_cost_only"]
        l_trans = task_rec["L_trans_only"]
        v_lo, _ = task_rec["V_star_interval"]
        _, vp_hi = task_rec["V_pi_interval"]
        u_cost = task_rec["U_cost_only"]
        u_trans = task_rec["U_trans_only"]
        u_joint = task_rec["U_joint"]
        assert l_joint <= min(l_cost, l_trans)
        assert max(l_cost, l_trans) <= v_lo
        assert v_lo <= vp_hi
        assert vp_hi <= min(u_cost, u_trans)
        assert max(u_cost, u_trans) <= u_joint

    # Check Part 3C sealed fresh-8 confirmation & dev amortization monotonicity
    p3c = res3["part_3c_multi_query_amortization"]
    sealed = p3c["sealed_fresh8_confirmation"]
    assert sealed["n_maps"] == 8
    c2a_by_k = sealed["curves"]["regime_b2_track2a:coarse_spql_tasks"]["by_K"]
    per_q = [c2a_by_k[str(k)]["per_query_wall_clock_s"] for k in AMORTIZATION_KS]
    assert all(per_q[i] > per_q[i + 1] for i in range(len(per_q) - 1))


def test_exp4_prior_misspecification_zero_slack_and_cliff_fallback():
    """Verify 0 zero-slack violations across under/over-specified gamma on smooth E2 and cliff 9100."""
    res4 = run_exp4_prior_misspecification(smoke=True, max_workers=4, gammas=(0.25, 1.00, 2.00))
    assert res4["zero_slack_violations"] == 0
    assert res4["undecided_checks"] == 0

    cliff = res4["regimes"]["adversarial_cliff_seed_9100"]["gamma_sweep"]
    for g_key in ("0.25", "1.00"):
        t2a = cliff[g_key]["regime_b2_track2a"]
        assert t2a["cost_gof_fallback"] is True or t2a["trans_gof_fallback"] is True

    smooth_200 = res4["regimes"]["e2_smooth_seed_5000"]["gamma_sweep"]["2.00"]["regime_b2_track2a"]
    assert smooth_200["W_ratio_coarse_vs_matched_tabular"] < 1.0


def test_unified_cli_runner_and_sha256_manifest(tmp_path: Path):
    """Verify CLI argument parsing, strict JSON output, and SHA-256 manifest integrity."""
    assert parse_experiment_list("exp1, exp3, exp1") == ["exp1", "exp3"]
    with pytest.raises(ValueError):
        parse_experiment_list("exp99")

    out_dir = tmp_path / "or_cli_smoke"
    rc = suite_cli_main([
        "--experiments", "exp2",
        "--smoke",
        "--max-workers", "1",
        "--output-dir", str(out_dir),
    ])
    assert rc == 0

    manifest = json.loads((out_dir / "sha256_manifest.json").read_text(encoding="utf-8"))
    files_map = manifest["generated_files_sha256"]
    assert "or_supplementary_summary.json" in files_map
    assert "REPORT_OR_SUPPLEMENTARY.md" in files_map
    assert "exp2_or_fulfillment_network.json" in files_map
    for fname, expected_sha in files_map.items():
        fpath = out_dir / fname
        assert fpath.is_file()
        assert sha256_file(fpath) == expected_sha

    summary = json.loads((out_dir / "or_supplementary_summary.json").read_text(encoding="utf-8"))
    assert summary["all_zero_slack_verified"] is True
    assert summary["total_zero_slack_violations"] == 0
    assert math.isfinite(float(summary["wall_clock_s"]))
