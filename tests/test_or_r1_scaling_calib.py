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
    env, sup_true, tasks, r_max, _, ep_len, traj_seed, amb = exp7._build_env_instance(exp7.FULFILLMENT_ENV, smoke=True)
    bundle = exp7.collect_calibration_trajectory_bundle(
        env, total_steps=20_000, cal_frac=0.25, episode_len=ep_len, seed=traj_seed, ambient_reset_prob=amb
    )
    bundle.verify_zero_overlap()

    def calibrate(track):
        known = track == exp7.TRACK_2A
        return exp7.calibrate_structural_hyperparameters_from_prefix(
            bundle.cal_fit_dataset, bundle.cal_val_dataset, bundle.cal_full_dataset, env.coords,
            support_track="known_local_support" if known else "unknown_support_local_radius",
            known_support_csr=sup_true if known else None,
        )

    def plan(track, hp):
        split = bundle.suffix_split_2b
        known = track == exp7.TRACK_2A
        planner = KrigingGreenSPQLPlanner(
            bundle.suffix_full_dataset if known else split.inference_dataset,
            regime=track, coords=env.coords,
            known_support_csr=sup_true if known else None,
            **({} if known else {"r_max": r_max, "split_dataset": split}),
            n_cost_basis=hp["n_cost_basis"], B_q=hp["B_q_hat"], eps_trunc_q=hp["eps_trunc_q_hat"],
            B_theta=hp["B_theta_hat"], eps_logit_inf=hp["eps_logit_hat"],
        )
        return planner.solve_coarse_spql_policy(*tasks[0], include_row_kl_lower=True)

    cal_2a_ref = calibrate(exp7.TRACK_2A)
    cal_2b_ref = calibrate(exp7.TRACK_2B)
    scaled_2a_ref = exp7.apply_asymmetric_safety_factor(cal_2a_ref, 1.5)
    scaled_2b_ref = exp7.apply_asymmetric_safety_factor(cal_2b_ref, 1.5)
    plan_2a_ref = plan(exp7.TRACK_2A, scaled_2a_ref)
    plan_2b_ref = plan(exp7.TRACK_2B, scaled_2b_ref)

    env.q_true[:] = np.nan
    env.P_true.data[:] = np.nan
    cal_2a_poisoned = calibrate(exp7.TRACK_2A)
    cal_2b_poisoned = calibrate(exp7.TRACK_2B)
    scaled_2a_poisoned = exp7.apply_asymmetric_safety_factor(cal_2a_poisoned, 1.5)
    scaled_2b_poisoned = exp7.apply_asymmetric_safety_factor(cal_2b_poisoned, 1.5)
    assert cal_2a_poisoned == cal_2a_ref
    assert scaled_2a_poisoned == scaled_2a_ref
    assert cal_2b_poisoned == cal_2b_ref
    assert scaled_2b_poisoned == scaled_2b_ref
    for ref, poisoned in (
        (plan_2a_ref, plan(exp7.TRACK_2A, scaled_2a_poisoned)),
        (plan_2b_ref, plan(exp7.TRACK_2B, scaled_2b_poisoned)),
    ):
        assert ref["policy_sha256"] and poisoned["policy_sha256"] == ref["policy_sha256"]
        for key in ("U", "L"):
            assert float(poisoned[key]).hex() == float(ref[key]).hex()

    # Both tracks' raw calibration must also be independent of their inference data.
    for ds in (bundle.suffix_full_dataset, bundle.suffix_split_2b.inference_dataset, bundle.suffix_split_2b.warmup_dataset):
        ds.cost_sums[:] = 999.0
        ds.visit_counts[:] = 12345
    assert calibrate(exp7.TRACK_2A) == cal_2a_ref
    assert calibrate(exp7.TRACK_2B) == cal_2b_ref


def test_exp7_kappa_keys_round_trip_without_collisions():
    kappas = (1.251, 1.254, 1.5, float(np.nextafter(1.5, np.inf)))
    keys = [exp7._kappa_key(kappa) for kappa in kappas]
    assert len(set(keys)) == len(kappas)
    assert tuple(float(key.removeprefix("kappa_")) for key in keys) == kappas


@pytest.fixture
def verified_exp7_arm():
    counts = {"oracle_pass_count": 1, "zero_slack_violations": 0, "undecided_checks": 0}
    task = {"L": 1.0, "U": 2.0, "W": 1.0, "deployed_sha256": "a" * 64, **counts}
    mode = {"tasks": [task], "summary": {"n_tasks": 1, "mean_W": 1.0, **counts}}
    return {
        **counts, "oracle_pass_count": 2, "coarse_spql": mode, "full_res": mode,
        "arm_id": "cal_2b_kappa_1.5", "calibrated_hyperparameters": {"kappa_safe": 1.5},
        "regime": exp7.TRACK_2B, "cost_gof_passed": True, "cost_gof_fallback": False,
        "trans_gof_passed": True, "trans_gof_fallback": False,
        "post_seal_witnesses": {"cost_contract": {"passed": True}, "transition_contract": {"passed": True}},
    }


def test_exp7_post_seal_status_distinguishes_fallback_and_active_premises(verified_exp7_arm):
    arm = verified_exp7_arm
    assert exp7._post_seal_status(arm, 1) == "assumption_verified_structural"
    arm["post_seal_witnesses"]["cost_contract"]["passed"] = False
    assert exp7._post_seal_status(arm, 1) == "empirical_unverified_premises"
    arm.update(cost_gof_passed=False, cost_gof_fallback=True)
    assert exp7._post_seal_status(arm, 1) == "verified_fallback"
    arm["post_seal_witnesses"]["transition_contract"]["passed"] = False
    assert exp7._post_seal_status(arm, 1) == "execution_incomplete"
    arm.update(trans_gof_passed=False, trans_gof_fallback=True)
    assert exp7._post_seal_status(arm, 1) == "verified_fallback"
    assert exp7._post_seal_status({**arm, "zero_slack_violations": 1}, 1) == "invalid_bound_detected"
    assert exp7._post_seal_status({**arm, "regime": exp7.TABULAR_RADIUS}, 1) == "execution_incomplete"
    assert exp7._post_seal_status({}, 1) == "execution_incomplete"
    assert exp7._post_seal_status(arm, 2) == "execution_incomplete"
    assert exp7._post_seal_status({**arm, "full_res": {}}, 1) == "execution_incomplete"
    assert exp7._post_seal_status({**arm, "post_seal_witnesses": {}}, 1) == "execution_incomplete"


def test_exp7_oracle_undecided_blocks_verification(monkeypatch, verified_exp7_arm):
    def sealed_arm(job):
        arm_id = job["arm_id"]
        regime = exp7.REFERENCE_REGIMES.get(arm_id)
        if regime is None:
            regime = exp7.TRACK_2A if arm_id.startswith("cal_2a_") else exp7.TRACK_2B
        arm = {**verified_exp7_arm, "regime": regime, "calibrated_hyperparameters": job["scaled_hp"]}
        if arm_id == "tabular_known_100pct_T":
            mode = arm["full_res"]
            counts = {"oracle_pass_count": 0, "undecided_checks": 1}
            arm["full_res"] = {
                "tasks": [{**mode["tasks"][0], **counts}],
                "summary": {**mode["summary"], **counts},
            }
            arm.update(oracle_pass_count=1, undecided_checks=1)
        return arm

    monkeypatch.setattr(exp7, "_evaluate_arm_certification_job", sealed_arm)
    monkeypatch.setattr(exp7, "_evaluate_prefix_calibration_job", lambda job: {
        "n_tasks": 1, "dataset_digests": {}, "prefix_calibration_raw": {exp7.TRACK_2A: {}, exp7.TRACK_2B: {}},
    })
    monkeypatch.setattr(exp7, "apply_asymmetric_safety_factor", lambda raw, kappa: {"kappa_safe": kappa})
    report = exp7.run_exp7_nonoracle_calibration(smoke=True, envs=[exp7.SMOOTH_3D_ENV], kappas=[1.5], max_workers=1)
    reference = report["environments"][exp7.SMOOTH_3D_ENV]["references"]["tabular_known_100pct_T"]
    assert reference["status"] == "oracle_undecided"
    assert report["zero_slack_violations"] == 0 and report["undecided_checks"] == 1
    assert report["status_counts"]["invalid_bound_detected"] == report["status_counts"]["execution_incomplete"] == 0
    assert report["status_counts"]["oracle_undecided"] == 1
    assert report["calibration_target_failures"] == []
    assert report["all_verified"] is False
    assert "| `oracle_undecided` | 1 |" in exp7.format_exp7_markdown(report)

    # A task-level violation takes precedence over the arm's undecided count.
    reference["full_res"]["tasks"][0]["zero_slack_violations"] = 1
    assert exp7._post_seal_status(reference, 1) == "invalid_bound_detected"


def test_exp7_full_roster_counts_missing_outputs(monkeypatch, tmp_path):
    # Simulate a missing prefix result for every stream, including their dependent arms.
    monkeypatch.setattr(exp7, "_evaluate_prefix_calibration_job", lambda job: None)
    assert exp7.main(["--full", "--out-dir", str(tmp_path), "--workers", "1"]) == 1
    report = json.loads((tmp_path / "exp7_nonoracle_calibration.json").read_text())
    assert report["n_logging_streams"] == 12
    expected = {
        exp7.SMOOTH_3D_ENV: (15301, 15302, 15303, 15304),
        exp7.FULFILLMENT_ENV: (17401, 17402, 17403, 17404),
        exp7.CLIFF_ENV: (19201, 19202, 19203, 19204),
    }
    for env, seeds in expected.items():
        actual = tuple(map(int, report["environments"][env]["logging_streams"]))
        assert actual == seeds
        assert set(actual).isdisjoint({5300, 5301, 7400, 7401, 9200})
    assert report["status_counts"]["execution_incomplete"] == report["total_arm_jobs"] == 132
    assert report["all_verified"] is False
    assert report["calibrated_pass_rates_by_kappa"]["kappa_1.5"]["empirical_witness_pass_rate"] is None


def test_exp7_cli_independent_logging_streams(tmp_path):
    env = exp7.CLIFF_ENV
    args = ["--smoke", "--out-dir", str(tmp_path), "--envs", env, "--kappas", "1.5",
            "--logging-seeds-per-env", "2", "--workers", "4"]
    assert exp7.main(args) == 0
    report = json.loads((tmp_path / "exp7_nonoracle_calibration.json").read_text())
    group = report["environments"][env]
    seeds = (19201, 19202)
    streams = [group["logging_streams"][str(seed)] for seed in seeds]
    key = exp7._kappa_key(1.5)
    checkpoints = tmp_path / "checkpoints_exp7"
    assert len(list(checkpoints.glob("*.json"))) == 16
    assert streams[0]["dataset_digests"]["total_dataset_sha256"] != streams[1]["dataset_digests"]["total_dataset_sha256"]
    def records(stream):
        pair = stream["calibrated_by_kappa"][key]
        return [stream, *stream["references"].values(), pair[exp7.TRACK_2A], pair[exp7.TRACK_2B]]

    for first, second in zip(records(streams[0]), records(streams[1])):
        assert first["job_spec_sha256"] != second["job_spec_sha256"]
        for rec, seed in zip((first, second), seeds):
            assert rec["logging_seed"] == seed
            assert f"logging_{seed}" in rec["job_id"]
            checkpoint = json.loads((checkpoints / (rec["job_id"] + ".json")).read_text())
            assert checkpoint["logging_seed"] == seed and checkpoint["dataset_digests"] == rec["dataset_digests"]
        other_seed_binding = {k: second[k] for k in ("job_id", "logging_seed", "job_spec_sha256", "dataset_digests")}
        assert exp7._load_matching_checkpoint(checkpoints / (first["job_id"] + ".json"), other_seed_binding) is None
    metrics = group["calibrated_pass_rates_by_kappa"][key]
    assert metrics["n_logging_streams"] == 2
    widths = [np.mean([row["calibrated_by_kappa"][key][tr]["coarse_spql"]["summary"]["mean_W"]
                       for tr in (exp7.TRACK_2A, exp7.TRACK_2B)]) for row in streams]
    assert metrics["mean_coarse_W"] == pytest.approx(np.mean(widths))
    assert metrics["mean_coarse_W_std"] == pytest.approx(np.std(widths, ddof=1))
    assert metrics["fallback_rate"] == 1 and metrics["fallback_rate_std"] == 0


def test_exp5_cli_independent_logging_streams(tmp_path, monkeypatch):
    # Retain nested budgets and a matched pair of arms on two actual streams.
    monkeypatch.setattr(exp5, "FULFILLMENT_CONFIGS", exp5.FULFILLMENT_CONFIGS[:2])
    monkeypatch.setattr(exp5, "SMOKE_T_FULFILLMENT", (12_000, 16_000))
    args = ["--smoke", "--out-dir", str(tmp_path), "--domains", exp5.FULFILLMENT_DOMAIN,
            "--logging-seeds-per-domain", "2", "--workers", "4"]
    assert exp5.main(args) == 0
    report = json.loads((tmp_path / "exp5_sample_scaling.json").read_text())
    domain = report["domains"][exp5.FULFILLMENT_DOMAIN]
    assert domain["logging_seeds"] == [7400, 7401]
    assert report["n_logging_streams"] == domain["n_logging_streams"] == 2
    checkpoints = tmp_path / "checkpoints_exp5"
    assert len(list(checkpoints.glob("*.json"))) == report["total_jobs"] == 8
    for cfg in domain["configs"].values():
        for t in ("12000", "16000"):
            traces = cfg["by_logging_seed"]
            rows = [traces[str(seed)]["by_T"][t] for seed in domain["logging_seeds"]]
            assert rows[0]["full_dataset_sha256"] != rows[1]["full_dataset_sha256"]
            assert rows[0]["job_spec_sha256"] != rows[1]["job_spec_sha256"]
            for rec, seed in zip(rows, domain["logging_seeds"]):
                assert rec["logging_seed"] == seed
                assert f"logging_{seed}" in rec["job_id"] and (checkpoints / (rec["job_id"] + ".json")).is_file()
            for mode in ("coarse_spql", "full_res"):
                assert cfg["stream_means_by_T"][t][mode]["summary"]["mean_W"] == np.mean(
                    [rec[mode]["summary"]["mean_W"] for rec in rows]
                )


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
    assert summary["all_verified"] is True
    assert summary["n_logging_streams"] == 3
    for env, seed in ((exp7.SMOOTH_3D_ENV, 15301), (exp7.FULFILLMENT_ENV, 17401), (exp7.CLIFF_ENV, 19201)):
        assert set(summary["environments"][env]["logging_streams"]) == {str(seed)}
    assert sum(summary["status_counts"].values()) == summary["total_arm_jobs"]
    assert all(key in md_path.read_text() for key in exp7.ARM_STATUSES)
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
            assert all(arms[track]["status"] == "assumption_verified_structural" for track in (exp7.TRACK_2A, exp7.TRACK_2B))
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
            assert td["status"] == "verified_fallback"
            assert td["cost_gof_fallback"] is True
            assert td["trans_gof_fallback"] is True
            assert td["coarse_spql"]["summary"]["zero_slack_violations"] == 0
            assert td["full_res"]["summary"]["zero_slack_violations"] == 0

    # Tamper with both checkpoint phases and each kind of arm provenance.
    checkpoint_dir = out_dir / "checkpoints_exp7"
    prefix_file = checkpoint_dir / (cliff_ed["job_id"] + ".json")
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

    # Keep the same clean oracle counts. A failed positive-target witness must change the exit.
    for kap in (1.25, 1.50):
        path = checkpoint_dir / f"arm__{exp7.SMOOTH_3D_ENV}__logging_15301__cal_2b_{exp7._kappa_key(kap)}.json"
        cached = json.loads(path.read_text())
        cached["post_seal_witnesses"]["transition_contract"]["passed"] = False
        path.write_text(json.dumps(cached))
    rc2 = exp7.main(["--smoke", "--out-dir", str(out_dir), "--workers", "8"])
    assert rc2 == 1
    summary2 = json.loads(json_path.read_text(encoding="utf-8"))
    assert summary2["all_zero_slack_verified"] and not summary2["all_verified"]
    assert summary2["status_counts"]["empirical_unverified_premises"] >= 2
    assert summary2["calibration_target_failures"] == [f"arm__{exp7.SMOOTH_3D_ENV}__logging_15301__cal_2b_kappa_1.5"]
    assert summary2["total_arm_jobs"] == 33
    assert summary2["resumed_arm_jobs_from_checkpoint"] == summary2["total_arm_jobs"] - len(digest_paths)
    assert summary2["environments"][exp7.CLIFF_ENV]["loaded_from_checkpoint"] is False
    assert summary2["zero_slack_violations"] == 0
