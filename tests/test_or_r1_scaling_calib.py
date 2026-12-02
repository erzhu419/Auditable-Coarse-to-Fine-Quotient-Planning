"""Unit, Prefix-Nesting, Certified Upper-Bound, Zero-Leakage, GoF-Fallback, Resumability,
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
    split_t2 = collect_chronological_split_passive(
        env, total_steps=16_000, prefix_frac=0.50, episode_len=ep_len, seed=traj_seed
    )
    prefix_t2 = split_t2.warmup_dataset

    assert int(np.sum(ds_t1.visit_counts)) == 8_000
    assert int(np.sum(split_t2.full_dataset.visit_counts)) == 16_000
    assert prefix_t2.total_steps == ds_t1.total_steps
    assert (prefix_t2.trans_counts != ds_t1.trans_counts).nnz == 0
    np.testing.assert_array_equal(prefix_t2.visit_counts, ds_t1.visit_counts)
    np.testing.assert_array_equal(prefix_t2.cost_sums, ds_t1.cost_sums)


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
        eps_trunc_q=scaled_ref["eps_trunc_q_hat"],
        B_theta=scaled_ref["B_theta_hat"],
        eps_logit_inf=scaled_ref["eps_logit_hat"],
    )
    res_ref = pl_ref.solve_coarse_spql_policy(s0, gm, include_row_kl_lower=True)

    # 1. Poison `env.q_true` and `env.P_true` with NaNs in-memory and re-run BOTH Track 2A and Track 2B
    # (Track 2B uses zero support derived from P_true — only public coords + r_max!)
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

    cal_2b_poisoned = exp7.calibrate_structural_hyperparameters_from_prefix(
        bundle.cal_fit_dataset,
        bundle.cal_val_dataset,
        bundle.cal_full_dataset,
        env.coords,
        support_track="unknown_support_local_radius",
        known_support_csr=None,
    )
    assert all(np.isfinite(float(cal_2b_poisoned[k])) for k in ("B_q_raw", "eps_trunc_q_raw", "B_theta_raw", "eps_logit_raw"))

    pl_poisoned = KrigingGreenSPQLPlanner(
        bundle.suffix_full_dataset,
        regime=exp7.TRACK_2A,
        coords=env.coords,
        known_support_csr=sup_true,
        n_cost_basis=scaled_poisoned["n_cost_basis"],
        B_q=scaled_poisoned["B_q_hat"],
        eps_trunc_q=scaled_poisoned["eps_trunc_q_hat"],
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
    for k in ("n_cost_basis_selected", "B_q_raw", "eps_trunc_q_raw", "B_theta_raw", "eps_logit_raw", "prefix_roughness_warning"):
        assert cal_after_suffix_tamper[k] == cal_ref[k]


def test_exp7_kappa_keys_round_trip_without_collisions():
    kappas = (1.251, 1.254, 1.5, float(np.nextafter(1.5, np.inf)))
    keys = [exp7._kappa_key(kappa) for kappa in kappas]
    assert len(set(keys)) == len(kappas)
    assert tuple(float(key.removeprefix("kappa_")) for key in keys) == kappas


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
    assert summary["all_witnesses_passed"] is True
    assert summary["all_verified"] is True
    assert summary["resumed_jobs_from_checkpoint"] == 0

    # The coupled upper is the outward-rounded sum of the verifier's reported terms.
    for dom_key in exp5.VALID_DOMAINS:
        dom = summary["domains"][dom_key]
        cfg_d = dom["configs"]["kg2a_p16_eps028"]
        full = cfg_d["by_T"][str(dom["T_grid"][-1])]["full_res"]
        for task in full["tasks"]:
            terms = [task[key] for key in exp5.GLOBAL_UPPER_FIELDS if key != "sum_nu"]
            term_total = math.fsum(terms)
            assert term_total <= task["U_global"] <= term_total + 4 * math.ulp(term_total)
            assert task["sum_nu"] > 0.0 and task["mis_kl_hi"] > 0.0
        for key in exp5.GLOBAL_UPPER_FIELDS:
            assert full["summary"][f"mean_{key}"] == np.mean([task[key] for task in full["tasks"]])
            assert key in md_path.read_text(encoding="utf-8")

    # Resume matching checkpoints, recompute all mismatches, and gate on the failed witness.
    checkpoint_dir = out_dir / "checkpoints_exp5"
    checkpoint_files = sorted(checkpoint_dir.glob("*.json"))
    mismatch_fields = ("source_sha256", "full_dataset_sha256", "job_spec_sha256")
    for path, field in zip(checkpoint_files[:3], mismatch_fields):
        cached = json.loads(path.read_text(encoding="utf-8"))
        cached[field] = "stale"
        path.write_text(json.dumps(cached), encoding="utf-8")
    failed_witness_file = checkpoint_files[3]
    cached = json.loads(failed_witness_file.read_text(encoding="utf-8"))
    assert cached["post_seal_witnesses"]["cost_contract"]["passed"]
    cached["post_seal_witnesses"]["cost_contract"]["passed"] = False
    failed_witness_file.write_text(json.dumps(cached), encoding="utf-8")

    rc2 = exp5.main(["--smoke", "--out-dir", str(out_dir), "--workers", "8"])
    assert rc2 == 1
    summary2 = json.loads(json_path.read_text(encoding="utf-8"))
    assert summary2["resumed_jobs_from_checkpoint"] == summary2["total_jobs"] - len(mismatch_fields)
    assert summary2["all_zero_slack_verified"] is True
    assert summary2["all_witnesses_passed"] is False
    assert summary2["all_verified"] is False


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
    assert tuple(summary["kappas"]) == exp7.DEFAULT_KAPPAS == (1.25, 1.50, 2.00)
    assert summary["calibration_guarantee_scope"] == (
        "empirical_prefix_heuristic_conditional_on_calibrated_prior_plus_gof_guard"
    )

    # Smooth environments pass true structural witnesses and GoF without fallback
    for smooth_key in (exp7.SMOOTH_3D_ENV, exp7.FULFILLMENT_ENV):
        ed = summary["environments"][smooth_key]
        prefix = ed["prefix_calibration_raw"][exp7.TRACK_2A]
        assert prefix["prefix_roughness_warning"] is False
        for kappa in exp7.DEFAULT_KAPPAS:
            arms = ed["calibrated_by_kappa"][exp7._kappa_key(kappa)]
            t2a = arms[exp7.TRACK_2A]
            assert t2a["cost_gof_fallback"] is False
            assert t2a["trans_gof_fallback"] is False
            assert t2a["post_seal_witnesses"]["cost_contract"]["passed"] is True
            assert t2a["post_seal_witnesses"]["transition_contract"]["passed"] is True
            assert arms["pass_rates"]["empirical_witness_pass_rate"] == 1.0
            assert arms["pass_rates"]["gof_pass_rate"] == 1.0
            assert arms["pass_rates"]["zero_slack_oracle_pass_rate"] == 1.0
            assert t2a["effective_config"]["eps_trunc_q"] == t2a["calibrated_hyperparameters"]["eps_trunc_q_hat"]
            assert 0.0 < t2a["effective_config"]["eps_trunc_q"] == min(
                kappa * prefix["eps_trunc_q_raw"], prefix["eps_trunc_q_smooth_ceiling"]
            )
            assert math.isfinite(t2a["W_ratio_coarse_vs_tabular_100pct_T"])
            assert t2a["W_ratio_coarse_vs_tabular_100pct_T"] < 0.75

    # Adversarial cliff flags prefix roughness AND triggers GoF tabular fallback with 0 violations
    cliff_ed = summary["environments"][exp7.CLIFF_ENV]
    assert cliff_ed["prefix_calibration_raw"][exp7.TRACK_2A]["prefix_roughness_warning"] is True
    for kappa in exp7.DEFAULT_KAPPAS:
        arms = cliff_ed["calibrated_by_kappa"][exp7._kappa_key(kappa)]
        assert arms["pass_rates"]["empirical_witness_pass_rate"] == 0.0
        assert arms["pass_rates"]["gof_pass_rate"] == 0.0
        assert arms["pass_rates"]["zero_slack_oracle_pass_rate"] == 1.0
        for tr_key in (exp7.TRACK_2A, exp7.TRACK_2B):
            td = arms[tr_key]
            assert td["cost_gof_fallback"] is True
            assert td["trans_gof_fallback"] is True
            assert td["coarse_spql"]["summary"]["zero_slack_violations"] == 0
            assert td["full_res"]["summary"]["zero_slack_violations"] == 0

    # Tamper with both checkpoint phases and each kind of arm provenance.
    checkpoint_dir = out_dir / "checkpoints_exp7"
    prefix_file = checkpoint_dir / f"prefix__{exp7.CLIFF_ENV}.json"
    prefix_checkpoint = json.loads(prefix_file.read_text(encoding="utf-8"))
    changed_prefix_checkpoint = {**prefix_checkpoint, "source_sha256": "stale"}
    prefix_file.write_text(json.dumps(changed_prefix_checkpoint), encoding="utf-8")

    arm_files = sorted(checkpoint_dir.glob(f"arm__{exp7.CLIFF_ENV}__*.json"))
    digest_paths = (
        ("source_sha256",), ("job_spec_sha256",),
        ("dataset_digests", "prefix_dataset_sha256"),
        ("dataset_digests", "suffix_dataset_sha256"),
    )
    for path, field_path in zip(arm_files, digest_paths):
        cached = json.loads(path.read_text(encoding="utf-8"))
        fields = cached if len(field_path) == 1 else cached[field_path[0]]
        fields[field_path[-1]] = "stale"
        path.write_text(json.dumps(cached), encoding="utf-8")

    rc2 = exp7.main(["--smoke", "--out-dir", str(out_dir), "--workers", "8"])
    assert rc2 == 0
    summary2 = json.loads(json_path.read_text(encoding="utf-8"))
    assert summary2["total_arm_jobs"] == 33
    assert summary2["resumed_arm_jobs_from_checkpoint"] == summary2["total_arm_jobs"] - len(digest_paths)
    assert summary2["environments"][exp7.CLIFF_ENV]["loaded_from_checkpoint"] is False
    assert summary2["zero_slack_violations"] == 0
