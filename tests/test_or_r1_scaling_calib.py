"""Unit, Prefix-Nesting, Floor-Attribution, Zero-Leakage, GoF-Fallback, Resumability,
and Zero-Slack Interval Oracle Tests for Workstream 2 (`exp5_sample_scaling` & `exp7_nonoracle_calibration`)
(`tests/test_or_r1_scaling_calib.py`).
"""
from __future__ import annotations

import os
for _k in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "VECLIB_MAXIMUM_THREADS", "NUMEXPR_NUM_THREADS"):
    os.environ[_k] = "1"

import json
import math
from pathlib import Path

import numpy as np
import pytest

from learned_portal_phase3.kriging_green_certificates import (
    KrigingGreenSPQLPlanner,
    build_spatial_kriging_basis,
    build_transition_edge_features,
    compute_support_reference_step,
    run_option_b_confirmation as conf_mod,
    verify_finite_feature_cost_contract,
    verify_finite_feature_transition_contract,
)
from learned_portal_phase3.kriging_green_certificates.basis_and_priors import (
    collect_chronological_split_passive,
)
from learned_portal_phase3.or_r1_upgrades import exp5_sample_scaling as exp5
from learned_portal_phase3.or_r1_upgrades import exp7_nonoracle_calibration as exp7
from learned_portal_phase3.or_supplementary.oracle_and_utils import (
    verify_frozen_packages_untouched,
)


def test_frozen_packages_and_confirmation_manifest_untouched():
    manifest = verify_frozen_packages_untouched()
    conf = conf_mod._configuration()
    assert manifest["option_b_confirmation_source_count"] == len(conf["source_sha256"])
    assert manifest["phase3_package_py_sha256"] == "ea0a30102cec70ee198581aed882cad634b73a12579de5a64ef73c6c03a5ec04"


def test_exp5_nested_prefix_trajectory_invariance():
    """Verify `collect_chronological_split_passive` at `T1 < T2` produces exact nested sample-path prefixes."""
    env, _, _, traj_seed, ep_len = exp5._build_domain_problem(exp5.FULFILLMENT_DOMAIN, smoke=True)
    ds_t1 = collect_chronological_split_passive(
        env, total_steps=8_000, prefix_frac=0.50, episode_len=ep_len, seed=traj_seed
    ).full_dataset
    ds_t2 = collect_chronological_split_passive(
        env, total_steps=16_000, prefix_frac=0.50, episode_len=ep_len, seed=traj_seed
    ).full_dataset

    assert int(np.sum(ds_t1.visit_counts)) == 8_000
    assert int(np.sum(ds_t2.visit_counts)) == 16_000
    assert np.all(ds_t1.visit_counts <= ds_t2.visit_counts)
    diff_trans = (ds_t2.trans_counts - ds_t1.trans_counts).tocsr()
    assert np.all(diff_trans.data >= 0.0)


@pytest.mark.parametrize(
    "domain_key,cfgs",
    [
        (exp5.FULFILLMENT_DOMAIN, exp5.FULFILLMENT_CONFIGS),
        (exp5.BOTTLENECK_3D_DOMAIN, exp5.BOTTLENECK_3D_CONFIGS),
    ],
)
def test_exp5_all_structural_arms_pass_exact_witnesses(domain_key, cfgs):
    """Every structural arm in `exp5_sample_scaling` must honestly satisfy the post-seal finite-feature contracts."""
    env, sup_true, _, _, _ = exp5._build_domain_problem(domain_key, smoke=True)
    h_ref = compute_support_reference_step(env.coords, sup_true)
    q_mid = 0.5 * (env.q_min + env.q_max)

    for cfg in cfgs:
        if str(cfg["regime"]).startswith("regime_0_tabular"):
            continue
        kw = cfg["planner_kwargs"]
        cb = build_spatial_kriging_basis(
            env.coords, n_landmarks=int(kw["n_cost_basis"]), kernel_kind="rbf", lengthscale=0.40, c0_sq=0.25
        )
        cw = verify_finite_feature_cost_contract(
            env.q_true, q_mid, cb.Psi, cb.nystrom_tail_sd, float(kw["B_q"]), 0.0
        )
        assert cw["passed"] is True, f"{domain_key}/{cfg['config_key']} failed cost witness: {cw}"

        tb = build_spatial_kriging_basis(
            env.coords, n_landmarks=int(kw["n_drift_landmarks"]), kernel_kind="rbf", lengthscale=0.48, c0_sq=0.25
        )
        et = build_transition_edge_features(sup_true, env.coords, tb.Psi, h_med=h_ref, self_base_logit=-1.75)
        tw = verify_finite_feature_transition_contract(
            env.P_true, sup_true, et, float(kw["B_theta"]), float(kw["eps_logit_inf"]), 0.40, 0.50
        )
        assert tw["passed"] is True, f"{domain_key}/{cfg['config_key']} failed transition witness: {tw}"


def test_exp7_zero_oracle_and_zero_suffix_leakage_invariance():
    """Verify calibration & planning are bit-identical when `q_true`/`P_true` are poisoned with NaN,
    and calibration is bit-identical when the inference suffix is scrambled (`F_{T_cal}` measurability).
    """
    env, sup_true, tasks, _, _, ep_len, traj_seed, amb = exp7._build_env_instance(exp7.FULFILLMENT_ENV, smoke=True)
    bundle = exp7.collect_calibration_trajectory_bundle(
        env, total_steps=20_000, cal_frac=0.25, episode_len=ep_len, seed=traj_seed, ambient_reset_prob=amb
    )
    bundle.verify_zero_overlap()

    # Baseline calibration + Track 2A planning
    cal_ref = exp7.calibrate_structural_hyperparameters_from_prefix(
        bundle.cal_fit_dataset,
        bundle.cal_val_dataset,
        bundle.cal_full_dataset,
        env.coords,
        support_track="known_local_support",
        known_support_csr=sup_true,
    )
    scaled_ref = exp7.apply_asymmetric_safety_factor(cal_ref, 1.5)
    s0, gm = tasks[0]
    pl_ref = KrigingGreenSPQLPlanner(
        bundle.suffix_full_dataset,
        regime=exp7.TRACK_2A,
        coords=env.coords,
        known_support_csr=sup_true,
        n_cost_basis=scaled_ref["n_cost_basis"],
        B_q=scaled_ref["B_q_hat"],
        B_theta=scaled_ref["B_theta_hat"],
        eps_logit_inf=scaled_ref["eps_logit_hat"],
    )
    res_ref = pl_ref.solve_coarse_spql_policy(s0, gm, include_row_kl_lower=True)

    # 1. Poison `env.q_true` and `env.P_true` with NaNs in-memory and re-run calibration + planning
    env.q_true[:] = np.nan
    env.P_true.data[:] = np.nan
    cal_poisoned = exp7.calibrate_structural_hyperparameters_from_prefix(
        bundle.cal_fit_dataset,
        bundle.cal_val_dataset,
        bundle.cal_full_dataset,
        env.coords,
        support_track="known_local_support",
        known_support_csr=sup_true,
    )
    scaled_poisoned = exp7.apply_asymmetric_safety_factor(cal_poisoned, 1.5)
    assert scaled_poisoned == scaled_ref

    pl_poisoned = KrigingGreenSPQLPlanner(
        bundle.suffix_full_dataset,
        regime=exp7.TRACK_2A,
        coords=env.coords,
        known_support_csr=sup_true,
        n_cost_basis=scaled_poisoned["n_cost_basis"],
        B_q=scaled_poisoned["B_q_hat"],
        B_theta=scaled_poisoned["B_theta_hat"],
        eps_logit_inf=scaled_poisoned["eps_logit_hat"],
    )
    res_poisoned = pl_poisoned.solve_coarse_spql_policy(s0, gm, include_row_kl_lower=True)
    assert res_poisoned["policy_sha256"] == res_ref["policy_sha256"]
    assert res_poisoned["L"] == res_ref["L"]
    assert res_poisoned["U"] == res_ref["U"]

    # 2. Mutate suffix counts arbitrarily and verify prefix calibration outputs remain bit-for-bit identical
    bundle.suffix_full_dataset.cost_sums[:] = 999.0
    bundle.suffix_full_dataset.visit_counts[:] = 12345
    cal_after_suffix_tamper = exp7.calibrate_structural_hyperparameters_from_prefix(
        bundle.cal_fit_dataset,
        bundle.cal_val_dataset,
        bundle.cal_full_dataset,
        env.coords,
        support_track="known_local_support",
        known_support_csr=sup_true,
    )
    for k in ("n_cost_basis_selected", "B_q_raw", "B_theta_raw", "eps_logit_raw", "prefix_roughness_warning"):
        assert cal_after_suffix_tamper[k] == cal_ref[k]


def test_exp5_smoke_cli_zero_slack_and_checkpoint_resume(tmp_path: Path):
    """End-to-end smoke execution + checkpoint resume test for `exp5_sample_scaling`."""
    out_dir = tmp_path / "exp5_smoke"
    rc1 = exp5.main(["--smoke", "--out-dir", str(out_dir), "--workers", "8"])
    assert rc1 == 0

    json_path = out_dir / "exp5_sample_scaling.json"
    md_path = out_dir / "exp5_sample_scaling.md"
    assert json_path.is_file() and md_path.is_file()
    summary = json.loads(json_path.read_text(encoding="utf-8"))
    assert summary["zero_slack_violations"] == 0
    assert summary["undecided_checks"] == 0
    assert summary["all_zero_slack_verified"] is True
    assert summary["resumed_jobs_from_checkpoint"] == 0

    # Statistical uncertainty shrinks strictly from T=25k -> T=60k on both domains
    for dom_key in exp5.VALID_DOMAINS:
        dom = summary["domains"][dom_key]
        t0, t1 = str(dom["T_grid"][0]), str(dom["T_grid"][1])
        cfg_d = dom["configs"]["kg2a_p16_eps028"]
        stat0 = cfg_d["by_T"][t0]["full_res"]["summary"]["mean_total_statistical_uncertainty_hi"]
        stat1 = cfg_d["by_T"][t1]["full_res"]["summary"]["mean_total_statistical_uncertainty_hi"]
        assert stat0 is not None and stat1 is not None and stat1 < stat0

        # Exact floor is positive and bounded by certified direct floor on full-coupled Track 2A
        fl_exact = cfg_d["by_T"][t1]["full_res"]["summary"]["mean_exact_irreducible_logit_floor"]
        fl_cert = cfg_d["by_T"][t1]["full_res"]["summary"]["mean_certified_direct_logit_floor_hi"]
        assert fl_exact is not None and fl_cert is not None and 0.0 < fl_exact <= fl_cert + 1e-9

    # Second run resumes 100% of jobs from disk checkpoints
    rc2 = exp5.main(["--smoke", "--out-dir", str(out_dir), "--workers", "2"])
    assert rc2 == 0
    summary2 = json.loads(json_path.read_text(encoding="utf-8"))
    assert summary2["resumed_jobs_from_checkpoint"] == summary2["total_jobs"]
    assert summary2["zero_slack_violations"] == 0


def test_exp7_smoke_cli_witnesses_cliff_fallback_and_resume(tmp_path: Path):
    """End-to-end smoke execution, smooth witness pass, cliff GoF fallback, and resume test for `exp7`."""
    out_dir = tmp_path / "exp7_smoke"
    rc1 = exp7.main(["--smoke", "--out-dir", str(out_dir), "--workers", "8"])
    assert rc1 == 0

    json_path = out_dir / "exp7_nonoracle_calibration.json"
    md_path = out_dir / "exp7_nonoracle_calibration.md"
    assert json_path.is_file() and md_path.is_file()
    summary = json.loads(json_path.read_text(encoding="utf-8"))
    assert summary["zero_slack_violations"] == 0
    assert summary["undecided_checks"] == 0
    assert summary["all_zero_slack_verified"] is True

    # Smooth environments pass true structural witnesses and GoF without fallback
    for smooth_key in (exp7.SMOOTH_3D_ENV, exp7.FULFILLMENT_ENV):
        ed = summary["environments"][smooth_key]
        assert ed["prefix_calibration_raw"][exp7.TRACK_2A]["prefix_roughness_warning"] is False
        for kap_str in ("1.50", "2.00"):
            t2a = ed["calibrated_by_kappa"][kap_str][exp7.TRACK_2A]
            assert t2a["cost_gof_fallback"] is False
            assert t2a["trans_gof_fallback"] is False
            assert t2a["post_seal_witnesses"]["cost_contract"]["passed"] is True
            assert t2a["post_seal_witnesses"]["transition_contract"]["passed"] is True
            assert math.isfinite(t2a["W_ratio_coarse_vs_tabular_100pct_T"])
            assert t2a["W_ratio_coarse_vs_tabular_100pct_T"] < 0.75

    # Adversarial cliff flags prefix roughness AND triggers GoF tabular fallback with 0 violations
    cliff_ed = summary["environments"][exp7.CLIFF_ENV]
    assert cliff_ed["prefix_calibration_raw"][exp7.TRACK_2A]["prefix_roughness_warning"] is True
    for kap_str in ("1.50", "2.00"):
        for tr_key in (exp7.TRACK_2A, exp7.TRACK_2B):
            td = cliff_ed["calibrated_by_kappa"][kap_str][tr_key]
            assert td["cost_gof_fallback"] is True
            assert td["trans_gof_fallback"] is True
            assert td["coarse_spql"]["summary"]["zero_slack_violations"] == 0
            assert td["full_res"]["summary"]["zero_slack_violations"] == 0

    # Second run resumes all 27 planner arm jobs from checkpoints
    rc2 = exp7.main(["--smoke", "--out-dir", str(out_dir), "--workers", "2"])
    assert rc2 == 0
    summary2 = json.loads(json_path.read_text(encoding="utf-8"))
    assert summary2["resumed_arm_jobs_from_checkpoint"] == summary2["total_arm_jobs"] == 27
    assert summary2["zero_slack_violations"] == 0
