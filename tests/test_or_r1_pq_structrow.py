"""Unit, Zero-Global-Coupling Isolation, Timing-Sanity, `47^3` Witness, and Zero-Slack Interval
Oracle Tests for Workstream 3 (`exp6_pq_scale_crossover` & `exp8_struct_row_planner`).
"""
from __future__ import annotations

import os
for _k in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "VECLIB_MAXIMUM_THREADS", "NUMEXPR_NUM_THREADS"):
    os.environ[_k] = "1"

import json
import math
from pathlib import Path
import time

import numpy as np
import pytest
import scipy.sparse.linalg as spla
from scipy.sparse.csgraph import connected_components

from learned_portal_phase3.kriging_green_certificates import (
    KrigingGreenSPQLPlanner,
    build_spatial_kriging_basis,
    build_transition_edge_features,
    compute_support_reference_step,
    multistep_certificates_and_spql as mspql,
    verify_finite_feature_cost_contract,
    verify_finite_feature_transition_contract,
)
from learned_portal_phase3.kriging_green_certificates.basis_and_priors import (
    collect_chronological_split_passive,
)
from learned_portal_phase3.or_r1_upgrades import exp6_pq_scale_crossover as exp6
from learned_portal_phase3.or_r1_upgrades import exp8_struct_row_planner as exp8
from learned_portal_phase3.or_supplementary.exp2_or_fulfillment_network import (
    build_multi_hub_fulfillment_ssp,
    sample_fulfillment_od_tasks,
)
from learned_portal_phase3.or_supplementary.oracle_and_utils import (
    sha256_file,
    verify_frozen_packages_untouched,
    verify_planner_mode_result_zero_slack,
)
from learned_portal_phase3.spql_core import build_curved_3d_cave_env


def test_exp6_crossover_algebra_and_amortization_monotonicity():
    """Verify exact integer crossover boundaries, including ties."""
    # 1) Finite crossover: PQ init excess = 2.5s, per-query saving = 0.3s -> 2.5 / 0.3 = 8.333 -> K* = 9
    c_fin = exp6.compute_exact_crossover_k(
        pq_init_s=3.0, pq_per_query_s=0.4, comp_init_s=0.5, comp_per_query_s=0.7
    )
    assert c_fin["crossover_regime"] == "overtakes_at_K_star"
    k_star = c_fin["exact_K_star"]
    assert k_star == 9
    assert (3.0 + (k_star - 1) * 0.4) > (0.5 + (k_star - 1) * 0.7)
    assert (3.0 + k_star * 0.4) <= (0.5 + k_star * 0.7)
    assert c_fin["grid_first_K_star"] == 10
    assert c_fin["speedup_at_K500"] > c_fin["speedup_at_K100"] > c_fin["speedup_at_K24"] > 1.0

    # 2) PQ dominates immediately at K = 1
    c_dom = exp6.compute_exact_crossover_k(
        pq_init_s=1.0, pq_per_query_s=0.2, comp_init_s=1.0, comp_per_query_s=0.5
    )
    assert c_dom["crossover_regime"] == "always_faster"
    assert c_dom["exact_K_star"] == 1
    assert c_dom["grid_first_K_star"] == 1

    # 3) Comparator faster per query -> never crosses over
    c_never = exp6.compute_exact_crossover_k(
        pq_init_s=2.0, pq_per_query_s=0.6, comp_init_s=0.1, comp_per_query_s=0.4
    )
    assert c_never["crossover_regime"] == "never_faster"
    assert c_never["exact_K_star"] is None
    assert c_never["grid_first_K_star"] is None

    finite_window = exp6.compute_crossover_k_star(0, 2, 10, 1)
    assert finite_window["crossover_regime"] == "wins_up_to_K_max"
    assert finite_window["exact_K_star"] is None
    assert finite_window["exact_K_max"] == 10
    assert finite_window["speedup_by_K"]["10"] == 1.0
    boundary = exp6.compute_crossover_k_star(np.nextafter(1.0, np.inf), 1, 0, 2)
    assert boundary["exact_K_star"] == 2
    assert boundary["grid_first_K_star"] == 5
    exact_tie = exp6.compute_crossover_k_star(1.0, 1, 0, 2)
    assert exact_tie["exact_K_star"] == 1
    assert exact_tie["grid_first_K_star"] == 1
    identical = exp6.compute_crossover_k_star(0, 1, 0, 1)
    assert identical["crossover_regime"] == "identical_costs"
    assert identical["exact_K_star"] == identical["grid_first_K_star"] == 1
    assert identical["exact_K_max"] is None

    # Amortized time per query strictly decreases in K when init_s > 0.
    curve = exp6._build_amortization_curve(init_s=4.0, query_s=0.5)["by_K"]
    amort = [curve[str(k)]["amortized_per_query_s"] for k in exp6.THROUGHPUT_KS]
    assert all(amort[i] > amort[i + 1] for i in range(len(amort) - 1))


def test_exp6_certified_crossover_matches_amortization_with_shared_setup():
    shared_setup = 100
    pq = exp6._build_amortization_curve(shared_setup + 10, 1)
    comp = exp6._build_amortization_curve(shared_setup, 2)
    crossover = exp6.compute_crossover_k_star(
        pq["init_s"], pq["per_query_s"], comp["init_s"], comp["per_query_s"]
    )
    assert crossover["exact_K_star"] == crossover["grid_first_K_star"] == 10
    assert round(crossover["speedup_at_K24"], 4) == 1.1045
    for k, speedup in crossover["speedup_by_K"].items():
        assert speedup == comp["by_K"][k]["total_s"] / pq["by_K"][k]["total_s"]


def test_exp6_krylov_synthesis_uses_zero_splu_and_matches_direct_splu(monkeypatch):
    """Count zero synthesis splu calls and direct transpose solves during certification."""
    spec = build_multi_hub_fulfillment_ssp(seed=7000, small_smoke=True)
    env = spec.env
    sup = (env.P_true > 0).astype(float).tocsr()
    sup.sort_indices()
    split = collect_chronological_split_passive(
        env, total_steps=15000, prefix_frac=0.50, episode_len=90, seed=7400
    )
    frozen = KrigingGreenSPQLPlanner(
        split.full_dataset, regime="regime_b2_track2a", coords=env.coords, known_support_csr=sup
    )
    s0, gm = sample_fulfillment_od_tasks(spec, n_tasks=1, seed=7800, goal_radius_nodes=4)[0]
    lo_pair = frozen.certify_lower_bounds_pair(s0, gm, include_row_kl_bound=True)

    orig_splu = spla.splu
    calls = []

    def record_splu(*args, **kwargs):
        calls.append(args[0].shape)
        return orig_splu(*args, **kwargs)

    def forbid_portal(*_args, **_kwargs):
        raise AssertionError("FS setup and synthesis use no spectral portals or Schur channels")

    def forbid_rebuild(*_args, **_kwargs):
        raise AssertionError("FS synthesis must use the preassembled M matrices")

    monkeypatch.setattr(exp6.spla, "splu", record_splu)
    monkeypatch.setattr(exp6, "discover_spectral_portals_from_trajectories", forbid_portal)
    monkeypatch.setattr(exp6, "_SingleMMatrixPortalChannel", forbid_portal)
    monkeypatch.setattr(mspql, "discover_spectral_portals_from_trajectories", forbid_portal)
    monkeypatch.setattr(mspql, "_SingleMMatrixPortalChannel", forbid_portal)
    fit = exp6._KnownSupportCertificateFit(split.full_dataset, env.coords, sup, 0.05, 0.15)
    pes, map_inputs = exp6._prepare_synthesis_inputs(fit)
    assert calls == []
    assert fit.config_sha256 == frozen.config_sha256
    assert fit.dataset_sha256 == frozen.dataset_sha256
    assert np.array_equal(fit.cost_cert.q_hi, frozen.cost_cert.q_hi)
    assert np.array_equal(fit.trans_cert.P_hi_int_csr.data, frozen.trans_cert.P_hi_int_csr.data)
    assert np.array_equal(fit.tabular_table.kl_radii_hi, frozen.tabular_table.kl_radii_hi)
    assert (pes[2] != frozen.M_pes_kg).nnz == 0
    assert (map_inputs[2] != frozen.M_map_kg).nnz == 0

    monkeypatch.setattr(exp6, "_synthesis_matrix", forbid_rebuild)

    def synthesize(inputs, solver):
        passive, cost, matrix = inputs
        return exp6.synthesize_full_state_cole_hopf_policy(
            passive, cost, fit.lam, gm, s0, linear_solver=solver, M_mat=matrix
        )

    pi_lu_pes, st_lu_pes = synthesize(pes, "splu")
    pi_lu_map, _ = synthesize(map_inputs, "splu")
    assert st_lu_pes["n_linear_solves"] >= 1
    assert st_lu_pes["max_splu_factor_bytes"] > 0
    assert calls
    calls.clear()

    pi_kr_pes, st_kr_pes = synthesize(pes, "krylov")
    pi_kr_map, st_kr_map = synthesize(map_inputs, "krylov")
    assert calls == []
    assert st_kr_pes["synthesis_splu_calls"] == st_kr_map["synthesis_splu_calls"] == 0
    assert st_kr_pes["splu_factor_ms"] == 0.0
    assert st_kr_pes["max_splu_factor_bytes"] == 0
    assert st_kr_pes["krylov_iters"] > 0

    diff_pes = float(np.max(np.abs((pi_kr_pes - pi_lu_pes).data))) if (pi_kr_pes - pi_lu_pes).nnz else 0.0
    diff_map = float(np.max(np.abs((pi_kr_map - pi_lu_map).data))) if (pi_kr_map - pi_lu_map).nnz else 0.0
    assert diff_pes < 1e-6
    assert diff_map < 1e-6

    synth_ms = st_kr_pes["synth_ms"] + st_kr_map["synth_ms"]
    certified = exp6._certify_and_package_candidates(
        fit, Pi_pes=pi_kr_pes, Pi_map=pi_kr_map, s0=s0, gm=gm, phi_goal=0.0,
        lo_info=lo_pair, synth_ms=synth_ms, extra={},
    )
    assert len(calls) == 2
    assert certified["synthesis_only_s"] == synth_ms / 1000.0
    assert certified["cert_eval_s"] == certified["global_cert_eval_s"] > 0.0
    assert certified["polish_cert_eval_s"] == 0.0

    frozen_polish = mspql.solve_kriging_green_robust_policy(
        fit.tabular_table, fit.kg_row_table, pi_kr_pes, gm, s0, fit.lam, improvement_rounds=1,
    )
    polished, proposals, polish_synth_ms, polish_cert_ms = exp6._polish_one_round(fit, pi_kr_pes, gm, s0)
    assert proposals == frozen_polish["iterations"] == 1
    assert (polished != frozen_polish["Pi_ext_csr"]).nnz == 0
    assert polish_synth_ms > 0.0 and polish_cert_ms > 0.0


def test_exp6_47cubed_scale_geometry_and_witnesses_plus_full_job_spec():
    """Verify full-scale 47^3 3D bottleneck (N ~ 30,000) satisfies SCC and finite-feature witnesses."""
    full_jobs = exp6.build_exp6_scale_jobs(smoke=False, seeds_per_scale=2)
    scale_keys = {j["scale_key"] for j in full_jobs}
    assert scale_keys == {
        "scale1_fulfillment_n2600",
        "scale2_cave3d_38cubed_n15600",
        "scale3_cave3d_47cubed_n30000",
    }

    env47 = build_curved_3d_cave_env(seed=5000, gn=47)
    assert 28000 <= env47.n_states <= 32000
    sup47 = (env47.P_true > 0).astype(float).tocsr()
    sup47.sort_indices()
    n_scc, _ = connected_components(sup47, directed=True, connection="strong")
    assert n_scc == 1

    cb = build_spatial_kriging_basis(env47.coords, n_landmarks=180, kernel_kind="rbf", lengthscale=0.40, c0_sq=0.25)
    cw = verify_finite_feature_cost_contract(
        env47.q_true, 0.5 * (env47.q_min + env47.q_max), cb.Psi, cb.nystrom_tail_sd, 0.50, 0.0
    )
    assert cw["passed"] is True

    db = build_spatial_kriging_basis(env47.coords, n_landmarks=16, kernel_kind="rbf", lengthscale=0.48, c0_sq=0.25)
    h_ref = compute_support_reference_step(env47.coords, sup47)
    et = build_transition_edge_features(sup47, env47.coords, db.Psi, h_med=h_ref, self_base_logit=-1.75)
    tw = verify_finite_feature_transition_contract(env47.P_true, sup47, et, 1.3, 0.028, 0.40, 0.50)
    assert tw["passed"] is True


def test_exp8_struct_row_planner_zero_global_coupling_and_goal_at_start(monkeypatch):
    """Prove StructRowRDPPlanner never invokes global occupancy coupling and passes 0-slack oracle."""
    spec = build_multi_hub_fulfillment_ssp(seed=7000, small_smoke=True)
    env = spec.env
    sup = (env.P_true > 0).astype(float).tocsr()
    sup.sort_indices()
    split = collect_chronological_split_passive(
        env, total_steps=20000, prefix_frac=0.50, episode_len=90, seed=7400
    )
    pl_kg = KrigingGreenSPQLPlanner(
        split.full_dataset, regime="regime_b2_track2a", coords=env.coords, known_support_csr=sup
    )
    pl_sr = exp8.StructRowRDPPlanner(pl_kg)
    s0, gm = sample_fulfillment_od_tasks(spec, n_tasks=1, seed=7800, goal_radius_nodes=4)[0]

    # Forbid evaluate_global_coupled_policy_upper_bound while StructRowRDPPlanner executes
    orig_global = mspql.evaluate_global_coupled_policy_upper_bound

    def _forbid_global(*_args, **_kwargs):
        raise AssertionError("StructRowRDPPlanner must NEVER invoke global coupled occupancy upper bound!")

    monkeypatch.setattr(mspql, "evaluate_global_coupled_policy_upper_bound", _forbid_global)
    lo_pair = pl_sr.certify_lower_bounds_pair(s0, gm, include_row_kl_bound=True)
    r_pq = pl_sr.solve_coarse_spql_policy(
        s0, gm, precomputed_lower=lo_pair, include_row_kl_lower=True, polish_rounds=1, polish_map_anchor=True
    )
    r_fs = pl_sr.solve_full_resolution_policy(
        s0, gm, precomputed_lower=lo_pair, include_row_kl_lower=True, improvement_rounds=1, polish_map_anchor=True
    )
    monkeypatch.setattr(mspql, "evaluate_global_coupled_policy_upper_bound", orig_global)

    for res in (r_pq, r_fs):
        assert res["U_global"] == math.inf
        assert res["U_map_global"] == math.inf
        assert res["global_upper_fallback"] is True
        assert math.isfinite(res["U"]) and res["U"] == res["U_struct_row"] == res["U_row"]
        audit = verify_planner_mode_result_zero_slack(env, sup, s0, gm, res)
        assert audit["zero_slack_violations"] == 0
        assert audit["undecided_checks"] == 0
        assert audit["global_upper_fallback"] is True

    # Also verify goal_at_start edge case
    gm_start = gm.copy()
    gm_start[s0] = True
    lo_g0 = pl_sr.certify_lower_bounds_pair(s0, gm_start, include_row_kl_bound=True)
    for g0_res in (
        pl_sr.solve_coarse_spql_policy(s0, gm_start, precomputed_lower=lo_g0, include_row_kl_lower=True),
        pl_sr.solve_full_resolution_policy(s0, gm_start, precomputed_lower=lo_g0, include_row_kl_lower=True),
    ):
        assert g0_res["selected_candidate"] == "goal_at_start"
        audit_g0 = verify_planner_mode_result_zero_slack(env, sup, s0, gm_start, g0_res)
        assert audit_g0["zero_slack_violations"] == 0
        assert audit_g0["undecided_checks"] == 0


def test_exp8_arms_start_with_independent_cold_caches():
    spec = build_multi_hub_fulfillment_ssp(seed=7000, small_smoke=True)
    env = spec.env
    support = (env.P_true > 0).astype(float).tocsr()
    split = collect_chronological_split_passive(
        env, total_steps=15000, prefix_frac=0.50, episode_len=90, seed=7400
    )
    tabular = KrigingGreenSPQLPlanner(
        split.full_dataset, regime="regime_0_tabular_multistep_known", known_support_csr=support
    )
    kg = KrigingGreenSPQLPlanner(
        split.full_dataset, regime="regime_b2_track2a", coords=env.coords, known_support_csr=support
    )
    matched = exp8.StructRowRDPPlanner(kg)
    bellman_opt = exp8.StructRowRDPPlanner(kg)
    channels = [planner.pes_portal_chan for planner in (tabular, kg, matched, bellman_opt)]
    assert len({id(ch) for ch in channels}) == 4
    assert len({id(ch.node_cache) for ch in channels}) == 4
    assert len({id(ch.lu_Agg) for ch in channels}) == 4
    assert all(set(ch.node_cache) == set(channels[1].node_cache) for ch in channels)
    assert all(ch.local_lu_rhs_solves == ch.init_lu_rhs_solves for ch in channels)
    map_channels = [planner.map_portal_chan for planner in (kg, matched, bellman_opt)]
    assert all(ch is not None for ch in map_channels)
    assert len({id(ch.node_cache) for ch in map_channels}) == 3
    assert len({id(ch.lu_Agg) for ch in map_channels}) == 3
    assert len({id(p._lower_cache) for p in (tabular, kg, matched._base, bellman_opt._base)}) == 4
    s0, gm = sample_fulfillment_od_tasks(spec, n_tasks=1, seed=7800, goal_radius_nodes=4)[0]
    matched.solve_coarse_spql_policy(s0, gm)
    assert matched.pes_portal_chan.local_lu_rhs_solves > matched.pes_portal_chan.init_lu_rhs_solves
    assert all(ch.local_lu_rhs_solves == ch.init_lu_rhs_solves for ch in (channels[0], channels[1], channels[3]))
    assert not kg._lower_cache and not bellman_opt._base._lower_cache and not tabular._lower_cache


def _exp8_network_result(job, n_tasks):
    methods = (exp8.TABULAR_RDP, exp8.STRUCT_ROW_RDP, exp8.STRUCT_ROW_RDP_POLISHED, exp8.KG_GLOBAL)
    task = {"W": 1.0, "oracle_pass_count": 1}
    return {
        **job,
        "n_states": 3,
        "n_tasks": n_tasks,
        "post_seal_witnesses": {"cost_contract": {"passed": True}, "transition_contract": {"passed": True}},
        "methods": {
            arm: {"offline_init_ms": 0.0, "pq": {"tasks": [task] * n_tasks}, "fs": {"tasks": [task] * n_tasks}}
            for arm in methods
        },
    }


@pytest.mark.parametrize("cave_result", [
    {"post_seal_witnesses": {"cost_contract": {"passed": False}, "transition_contract": {"passed": True}}},
    {"post_seal_witnesses": {"cost_contract": {"passed": True}, "transition_contract": None}},
    {"post_seal_witnesses": {}},
    {"seed": 5001},
], ids=["failed-cost", "unavailable-transition", "missing-contracts", "missing-expected-seed"])
def test_exp8_requires_both_witnesses_for_every_expected_network(tmp_path, monkeypatch, cave_result):
    def evaluate(job):
        result = _exp8_network_result(job, job["n_tasks"])
        if job["cohort"] == "cave3d_dev":
            result.update(cave_result)
        return result

    monkeypatch.setattr(exp8, "_evaluate_exp8_instance", evaluate)
    assert exp8.main(["--smoke", "--workers", "1", "--out-dir", str(tmp_path)]) == 1
    summary = json.loads((tmp_path / "exp8_struct_row_planner.json").read_text())
    assert summary["zero_slack_violations"] == summary["undecided_checks"] == 0
    assert summary["all_zero_slack_verified"] is True
    assert summary["all_witnesses_passed"] is False
    assert summary["all_verified"] is False
    manifest = json.loads((tmp_path / "exp8_sha256_manifest.json").read_text())
    assert manifest["status"] == "FAIL_OR_UNDECIDED"


@pytest.mark.parametrize("total_tasks", [8, 160], ids=["one-query-per-network", "offsetting-seed-counts"])
def test_exp8_requires_exact_query_count_for_every_network(tmp_path, monkeypatch, total_tasks):
    def evaluate(job):
        # In the second case, two Fulfillment seeds report 15 and 17 queries.
        count = 1 if total_tasks == 8 else {7000: 15, 7001: 17}.get(job["seed"], job["n_tasks"])
        return _exp8_network_result(job, count)

    monkeypatch.setattr(exp8, "_evaluate_exp8_instance", evaluate)
    assert exp8.main(["--full", "--workers", "1", "--out-dir", str(tmp_path)]) == 1
    summary = json.loads((tmp_path / "exp8_struct_row_planner.json").read_text())
    assert summary["total_tasks"] == total_tasks
    assert summary["expected_total_tasks"] == 160
    assert summary["all_witnesses_passed"] is True
    assert summary["zero_slack_violations"] == summary["undecided_checks"] == 0
    assert summary["all_queries_completed"] is False
    assert summary["all_verified"] is False


def test_exp6_and_exp8_cli_smoke_end_to_end_zero_slack(tmp_path: Path, monkeypatch):
    """Run full CLI --smoke for both Exp 6 and Exp 8, verifying <60s runtime, 0 violations, and manifests."""
    out6 = tmp_path / "exp6_smoke"
    t0 = time.perf_counter()
    rc6 = exp6.main(["--smoke", "--workers", "1", "--out-dir", str(out6)])
    dt6 = time.perf_counter() - t0
    assert rc6 == 0
    assert dt6 < 45.0

    man6 = json.loads((out6 / "exp6_sha256_manifest.json").read_text(encoding="utf-8"))
    assert man6["status"] == "PASS"
    for fname, sha in man6["files_sha256"].items():
        assert sha256_file(out6 / fname) == sha
    led6 = json.loads((out6 / "exp6_pq_scale_crossover.json").read_text(encoding="utf-8"))
    assert led6["zero_slack_violations"] == 0
    assert led6["undecided_checks"] == 0
    assert led6["all_witnesses_passed"] and led6["all_verified"]
    scales = list(led6["scales"].values())
    assert len(scales) == 3
    assert scales[0]["mean_n_states"] < scales[1]["mean_n_states"] < scales[2]["mean_n_states"]
    for sc in scales:
        assert sc["mean_fs_solver_init_s"] < sc["mean_pq_solver_init_s"]
        assert sc["pooled_arms"][exp6.ARM_FS_KRYLOV_0RD]["synthesis_splu_calls"] == 0
        for pair, pq_arm, comp_arm in (
            ("pq0_vs_fs_krylov0", exp6.ARM_PQ_0RD, exp6.ARM_FS_KRYLOV_0RD),
            ("pq0_vs_direct_splu0", exp6.ARM_PQ_0RD, exp6.ARM_DIRECT_SPLU_0RD),
            ("pq1_vs_fs1", exp6.ARM_PQ_1RD, exp6.ARM_FS_1RD),
            ("pq0_vs_fs1_confirmation_pairing", exp6.ARM_PQ_0RD, exp6.ARM_FS_1RD),
        ):
            timings = ("full_query",) if pair.endswith("confirmation_pairing") else ("certified_policy", "synth_only")
            for timing in timings:
                pq = sc["pooled_arms"][pq_arm][f"amortization_{timing}"]["by_K"]
                comp = sc["pooled_arms"][comp_arm][f"amortization_{timing}"]["by_K"]
                ratios = sc["crossovers"][f"{pair}_{timing}"]["speedup_by_K"]
                assert ratios == pytest.approx({k: comp[k]["total_s"] / pq[k]["total_s"] for k in pq})
        for arm_k in exp6.ALL_SOLVER_ARMS:
            arm = sc["pooled_arms"][arm_k]
            assert arm["summary"]["zero_slack_violations"] == 0
            assert arm["synthesis_only_s"] > 0.0 and arm["cert_eval_s"] > 0.0
            if arm_k in (exp6.ARM_PQ_0RD, exp6.ARM_PQ_1RD):
                assert 0.0 < arm["portal_setup_s"] <= arm["solver_init_s"]
            else:
                assert arm["portal_setup_s"] == 0.0
        for instance in sc["per_instance"]:
            for arm_k in (exp6.ARM_PQ_1RD, exp6.ARM_FS_1RD):
                for task in instance["arms"][arm_k]["tasks"]:
                    assert task["cert_eval_s"] > task["global_cert_eval_s"] > 0.0
                    assert task["polish_cert_eval_s"] > 0.0

    # Re-aggregate the same oracle records with one unavailable witness.
    instances = {sc["scale_key"]: sc["per_instance"][0] for sc in scales}
    scales[0]["per_instance"][0]["post_seal_witnesses"]["cost_contract"] = None
    monkeypatch.setattr(exp6, "_evaluate_exp6_instance", lambda job: instances[job["scale_key"]])
    bad6 = tmp_path / "exp6_unavailable_witness"
    assert exp6.main(["--smoke", "--out-dir", str(bad6)]) == 1
    failed = json.loads((bad6 / "exp6_pq_scale_crossover.json").read_text(encoding="utf-8"))
    assert failed["zero_slack_violations"] == failed["undecided_checks"] == 0
    assert failed["all_zero_slack_verified"] and not failed["all_witnesses_passed"] and not failed["all_verified"]

    out8 = tmp_path / "exp8_smoke"
    t1 = time.perf_counter()
    rc8 = exp8.main(["--smoke", "--workers", "2", "--out-dir", str(out8)])
    dt8 = time.perf_counter() - t1
    assert rc8 == 0
    assert dt8 < 45.0

    man8 = json.loads((out8 / "exp8_sha256_manifest.json").read_text(encoding="utf-8"))
    assert man8["status"] == "PASS"
    for fname, sha in man8["files_sha256"].items():
        assert sha256_file(out8 / fname) == sha
    led8 = json.loads((out8 / "exp8_struct_row_planner.json").read_text(encoding="utf-8"))
    report8 = (out8 / "exp8_struct_row_planner.md").read_text(encoding="utf-8")
    assert "Matched-Pool Attribution" in report8 and "Bellman-polished" in report8
    assert "1-round budget" in report8
    assert led8["zero_slack_violations"] == 0
    assert led8["undecided_checks"] == 0
    assert led8["all_witnesses_passed"] is True
    assert led8["all_queries_completed"] is True
    assert led8["cohorts"]["fulfillment_6hub"]["total_tasks"] == 4
    assert led8["cohorts"]["cave3d_dev"]["total_tasks"] == 2
    assert led8["all_verified"] is True

    for c_key in ("fulfillment_6hub", "cave3d_dev"):
        coh = led8["cohorts"][c_key]
        assert coh["zero_slack_violations"] == 0
        for pk in ("progression_pq_matched", "progression_fs_matched"):
            pr = coh[pk]
            # Smooth prior tightens over Tabular-RDP, and non-rectangular coupling tightens further over Struct-Row-RDP!
            assert pr["W_ratio_struct_row_over_tabular"] < 1.0
            assert pr["W_ratio_kg_global_over_struct_row"] < 1.0
            assert pr["W_ratio_kg_global_over_tabular"] < pr["W_ratio_struct_row_over_tabular"]
            assert math.isclose(
                pr["smooth_prior_share_of_total_gain"] + pr["occupancy_coupling_share_of_total_gain"],
                1.0,
                rel_tol=1e-12,
                abs_tol=1e-12,
            )
        for mode in ("pq", "fs"):
            comparison = coh[f"bellman_opt_{mode}_comparison"]
            assert comparison["W_ratio_kg_global_over_bellman_opt"] < 1.0
            assert all("coupling" not in key for key in comparison)
            for network in coh["per_network"]:
                sr = network["methods"][exp8.STRUCT_ROW_RDP][mode]["tasks"]
                kg = network["methods"][exp8.KG_GLOBAL][mode]["tasks"]
                assert [(r["row_sha256"], r["map_sha256"]) for r in sr] == [
                    (r["row_sha256"], r["map_sha256"]) for r in kg
                ]

    frozen_status = verify_frozen_packages_untouched()
    assert frozen_status["option_b_confirmation_source_count"] == 11
