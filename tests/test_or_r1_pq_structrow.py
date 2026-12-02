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
    """Verify exact integer break-even query count K*(N) across all 3 crossover regimes."""
    # 1) Finite crossover: PQ init excess = 2.5s, per-query saving = 0.3s -> 2.5 / 0.3 = 8.333 -> K* = 9
    c_fin = exp6.compute_exact_crossover_k(
        pq_init_s=3.0, pq_per_query_s=0.4, comp_init_s=0.5, comp_per_query_s=0.7
    )
    assert c_fin["crossover_regime"] == "finite_crossover"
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
    assert c_dom["crossover_regime"] == "pq_dominates_from_k1"
    assert c_dom["exact_K_star"] == 1
    assert c_dom["grid_first_K_star"] == 1

    # 3) Comparator faster per query -> never crosses over
    c_never = exp6.compute_exact_crossover_k(
        pq_init_s=2.0, pq_per_query_s=0.6, comp_init_s=0.1, comp_per_query_s=0.4
    )
    assert c_never["crossover_regime"] == "no_crossover_comparator_faster_per_query"
    assert c_never["exact_K_star"] is None
    assert c_never["grid_first_K_star"] is None

    # 4) Amortization curve strict monotonicity in K when init_s > 0
    curve = exp6._build_amortization_curve(init_s=4.0, query_s=0.5)["by_K"]
    amort = [curve[str(k)]["amortized_per_query_s"] for k in exp6.THROUGHPUT_KS]
    assert all(amort[i] > amort[i + 1] for i in range(len(amort) - 1))


def test_exp6_krylov_synthesis_uses_zero_splu_and_matches_direct_splu(monkeypatch):
    """Prove mathematically via monkeypatch that FS_Krylov calls splu 0 times and matches Direct_SPLU."""
    spec = build_multi_hub_fulfillment_ssp(seed=7000, small_smoke=True)
    env = spec.env
    sup = (env.P_true > 0).astype(float).tocsr()
    sup.sort_indices()
    split = collect_chronological_split_passive(
        env, total_steps=15000, prefix_frac=0.50, episode_len=90, seed=7400
    )
    pl = KrigingGreenSPQLPlanner(
        split.full_dataset, regime="regime_b2_track2a", coords=env.coords, known_support_csr=sup
    )
    s0, gm = sample_fulfillment_od_tasks(spec, n_tasks=1, seed=7800, goal_radius_nodes=4)[0]

    pi_lu_pes, st_lu_pes = exp6.synthesize_full_state_cole_hopf_policy(
        pl.P_lo_policy_csr, pl.q_hi, pl.lam, gm, s0, linear_solver="splu"
    )
    pi_lu_map, st_lu_map = exp6.synthesize_full_state_cole_hopf_policy(
        pl.P_map_safe_csr, pl.q_map_safe, pl.lam, gm, s0, linear_solver="splu"
    )
    assert st_lu_pes["n_linear_solves"] >= 1
    assert st_lu_pes["max_splu_factor_bytes"] > 0

    def _forbid_splu(*_args, **_kwargs):
        raise AssertionError("FS_Krylov synthesis must NEVER invoke scipy.sparse.linalg.splu!")

    monkeypatch.setattr(exp6.spla, "splu", _forbid_splu)
    pi_kr_pes, st_kr_pes = exp6.synthesize_full_state_cole_hopf_policy(
        pl.P_lo_policy_csr, pl.q_hi, pl.lam, gm, s0, linear_solver="krylov"
    )
    pi_kr_map, st_kr_map = exp6.synthesize_full_state_cole_hopf_policy(
        pl.P_map_safe_csr, pl.q_map_safe, pl.lam, gm, s0, linear_solver="krylov"
    )
    assert st_kr_pes["splu_factor_ms"] == 0.0
    assert st_kr_pes["max_splu_factor_bytes"] == 0
    assert st_kr_pes["krylov_iters"] > 0

    diff_pes = float(np.max(np.abs((pi_kr_pes - pi_lu_pes).data))) if (pi_kr_pes - pi_lu_pes).nnz else 0.0
    diff_map = float(np.max(np.abs((pi_kr_map - pi_lu_map).data))) if (pi_kr_map - pi_lu_map).nnz else 0.0
    assert diff_pes < 1e-6
    assert diff_map < 1e-6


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


def test_exp6_and_exp8_cli_smoke_end_to_end_zero_slack(tmp_path: Path):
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
    scales = list(led6["scales"].values())
    assert len(scales) == 3
    assert scales[0]["mean_n_states"] < scales[1]["mean_n_states"] < scales[2]["mean_n_states"]
    for sc in scales:
        assert sc["mean_fs_solver_init_s"] < sc["mean_pq_solver_init_s"]
        for arm_k in exp6.ALL_SOLVER_ARMS:
            assert sc["pooled_arms"][arm_k]["summary"]["zero_slack_violations"] == 0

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
    assert led8["zero_slack_violations"] == 0
    assert led8["undecided_checks"] == 0

    for c_key in ("fulfillment_6hub", "cave3d_dev"):
        coh = led8["cohorts"][c_key]
        assert coh["zero_slack_violations"] == 0
        for pk in ("progression_pq_matched", "progression_pq_bellman_opt", "progression_fs_matched", "progression_fs_bellman_opt"):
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

    frozen_status = verify_frozen_packages_untouched()
    assert frozen_status["option_b_confirmation_source_count"] == 11
