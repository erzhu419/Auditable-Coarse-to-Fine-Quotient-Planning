"""Unit, Convex-Dual Soundness, Optional-Stopping Martingale, Single-Edge KL Concentration Counterexample,
& Immutability Regression Tests for `learned_portal_phase3.row_confidence_study` (`Step 3`).
"""
from __future__ import annotations

import math
import json
from types import SimpleNamespace

import numpy as np
import pytest
import scipy.sparse as sp
from scipy.optimize import minimize
from scipy.special import gammaln

from learned_portal_phase3 import compute_phase3_manifest
from learned_portal_phase3.baselines_and_contracts import (
    PlugInCEFullGraphPlanner,
    UncompressedSpectralSchurPACPlanner,
    evaluate_posterior_pac_policy_upper_bound,
    evaluate_row_stochastic_simplex_posterior_diagnostic,
)
from learned_portal_phase3.row_confidence_study.row_kl_certificates import (
    build_row_kl_confidence_table,
    compute_continuous_kt_cost_bounds,
    evaluate_row_kl_policy_upper_bound,
    solve_single_row_kl_worst_case_dual,
)
from learned_portal_phase3.spql_core import (
    EmpiricalTrajectoryDataset,
    SPQLPlanner,
    build_rotated_multiroom_2d_env,
    collect_exploration_trajectories,
    sample_unbiased_bounded_cost,
    sample_unseen_goal_tasks,
)


FROZEN_PHASE3_TOPLEVEL_PY_SHA256 = "ea0a30102cec70ee198581aed882cad634b73a12579de5a64ef73c6c03a5ec04"


def test_phase3_toplevel_manifest_remains_untouched():
    manifest = compute_phase3_manifest()
    assert manifest["phase3_package_py_sha256"] == FROZEN_PHASE3_TOPLEVEL_PY_SHA256


def test_protocol_binds_frozen_policy_and_refuses_evidence_overwrite(tmp_path, monkeypatch):
    from learned_portal_phase3.row_confidence_study import run_fixed_data_row_confidence_study as run

    monkeypatch.setattr(run, "ROOT", tmp_path)
    assert run._study_output_directory(None) != run._study_output_directory(None)
    evidence = tmp_path / "retained_evidence" / "green_row_confidence_20261128"
    evidence.mkdir(parents=True)
    alias = tmp_path / "alias"
    alias.symlink_to(evidence, target_is_directory=True)
    with pytest.raises(ValueError):
        run._study_output_directory(alias)
    with pytest.raises(FileExistsError):
        run._study_output_directory(tmp_path)

    policy = sp.csr_matrix([[0.25, 0.75]])
    ref = dict(seed=4000, task_index=1, method_id="PlugIn_CE_Passive", start_state=0,
               goal_sha1="g", deployed_policy_J=1.0, policy_sha256="")
    digest = run.validate_frozen_policy(ref, 0, "g", policy, 1.0)
    ref.update(method_id="SPQL_Active", policy_sha256=digest)
    assert run.validate_frozen_policy(ref, 0, "g", policy, 1.0) == digest
    with pytest.raises(RuntimeError, match="SHA-256"):
        run.validate_frozen_policy(ref, 0, "g", sp.csr_matrix([[0.75, 0.25]]), 1.0)
    with pytest.raises(RuntimeError, match="cost"):
        run.validate_frozen_policy(ref, 0, "g", policy, 1.1)
    with pytest.raises(RuntimeError, match="task"):
        run.validate_frozen_policy(ref, 0, "other", policy, 1.0)


def test_joint_lower_uses_only_matched_cost_event_and_optional_transition_floors():
    from learned_portal_phase3.row_confidence_study.run_fixed_data_row_confidence_study import same_event_value_lower_bound

    # State 0 reaches state 1 or the terminal; state 1 always reaches the terminal.
    gm = np.array([False, False, True])
    table = SimpleNamespace(n_states=3, q_lo=np.array([0.2, 0.4, 0.0]), P_lo_csr=None)
    phi, lam = -0.125, 1.5
    assert same_event_value_lower_bound(table, gm, 2, lam, phi) == phi
    cost_only = same_event_value_lower_bound(table, gm, 0, lam, phi)
    assert cost_only <= phi + 0.2
    table.P_lo_csr = sp.csr_matrix([[0.0, 0.3, 0.4], [0, 0, 1], [0, 0, 1]])
    hybrid = same_event_value_lower_bound(table, gm, 0, lam, phi)
    assert cost_only < hybrid <= phi + 0.2 + 0.3 * lam * 0.4 / (lam + 0.4)
    for p in np.linspace(0.3, 0.6, 31):
        exact = phi + 0.2 - lam * math.log(p * math.exp(-0.4 / lam) + (1 - p))
        assert hybrid <= exact


def test_first_e1_active_task_replays_frozen_r675_identity():
    from learned_portal_phase3.row_confidence_study import run_fixed_data_row_confidence_study as run

    archive = run.ROOT / "learned_portal_phase3" / "p3_v4_r675_verified_results.json"
    rows = json.loads(archive.read_bytes())["block_e1_240k_full_ledger_and_v2_reanalysis"]["v4_240k_full_repair_ledger"]["task_events"]
    ref = next(r for r in rows if (r["seed"], r["task_index"], r["method_id"]) == (4000, 0, "SPQL_Active"))
    env = build_rotated_multiroom_2d_env(seed=4000, grid_n=40, angle_deg=37.0, door_half_width=0.10, add_baffles=True)
    entry = np.flatnonzero(env.true_room_hint_for_eval == np.bincount(env.true_room_hint_for_eval).argmax())
    data, _ = run._frozen_e1_active_data(env, entry, 4000)
    s0, gm = sample_unseen_goal_tasks(env, n_tasks=16, seed=5000, goal_radius_nodes=6)[0]
    planner = SPQLPlanner(data, delta=0.05, eps_tol=0.18, max_rooms=10, max_degree_bound=8)
    policy = planner.solve_unseen_goal(s0, gm, materialize_policy=True)["Pi_ext_csr"]
    j = env.evaluate_deployed_policy_true_cost(policy, gm, 0.0, s0)
    assert run.validate_frozen_policy(ref, s0, run._goal_sha1(gm), policy, j) == ref["policy_sha256"]


def test_convex_dual_matches_primal_supremum_with_and_without_cp_box():
    rng = np.random.default_rng(20261128)
    for trial in range(30):
        k = int(rng.integers(2, 7))
        p_hat = rng.dirichlet(np.ones(k))
        pi = p_hat.copy() if trial % 6 == 0 else rng.dirichlet(np.ones(k))
        r_kl = float(rng.uniform(0.002, 0.45))
        use_box = (trial % 2 == 1)
        p_lo = 0.35 * p_hat if use_box else None

        dual_f64, _ = solve_single_row_kl_worst_case_dual(pi, p_hat, r_kl, p_lo_row=p_lo, outward_round=False)
        dual_hi, _ = solve_single_row_kl_worst_case_dual(pi, p_hat, r_kl, p_lo_row=p_lo, outward_round=True)
        assert dual_hi >= dual_f64

        if (not use_box) and (trial % 6 == 0):
            assert dual_f64 == pytest.approx(r_kl, rel=1e-9, abs=1e-10)

        def neg_obj(y):
            return -float(np.sum(pi * (np.log(pi) + y)))

        cons = [
            {"type": "ineq", "fun": lambda y: r_kl - float(np.sum(p_hat * (y + np.log(p_hat)))), "jac": lambda y: -p_hat},
            {"type": "ineq", "fun": lambda y: 1.0 - float(np.sum(np.exp(-y))), "jac": lambda y: np.exp(-y)},
        ]
        # True analytical upper bound on `y_j = -log p_j` inside the KL ball is `r_kl / p_hat_j - log p_hat_j`!
        y_ub = [
            float(-math.log(p_lo[j])) if use_box else float(r_kl / p_hat[j] - math.log(p_hat[j]) + 15.0)
            for j in range(k)
        ]
        y0 = np.minimum(-np.log(p_hat) + 0.05 * r_kl, np.array(y_ub) * 0.90)
        res = minimize(
            neg_obj, y0, jac=lambda y: -pi, method="SLSQP",
            bounds=[(0.0, ub) for ub in y_ub],
            constraints=cons, options={"ftol": 1e-11, "maxiter": 500},
        )
        assert res.success
        primal_val = -float(res.fun)
        assert dual_f64 == pytest.approx(primal_val, rel=1e-5, abs=1e-6)
        assert dual_hi >= primal_val - 1e-11


def test_vectorized_csr_step_costs_match_scalar_row_solver():
    from learned_portal_phase3.row_confidence_study.row_kl_certificates import (
        _vectorized_box_row_kl_step_costs,
        _vectorized_pure_row_kl_step_costs,
    )
    rng = np.random.default_rng(4242)
    n_rows, n_cols = 12, 8
    P_dense = rng.dirichlet(np.ones(n_cols), size=n_rows)
    Pi_dense = rng.dirichlet(np.ones(n_cols), size=n_rows)
    Pi_dense[0] = P_dense[0].copy()
    P_lo_dense = 0.30 * P_dense
    r_vec = rng.uniform(0.01, 0.35, size=n_rows)
    q_hi = rng.uniform(0.05, 0.40, size=n_rows)
    lam = 1.25

    P_csr = sp.csr_matrix(P_dense)
    P_lo_csr = sp.csr_matrix(P_lo_dense)
    Pi_csr = sp.csr_matrix(Pi_dense)

    for outward in (False, True):
        c_pure = _vectorized_pure_row_kl_step_costs(P_csr, Pi_csr, r_vec, q_hi, lam, outward_round=outward)
        c_box = _vectorized_box_row_kl_step_costs(P_csr, P_lo_csr, Pi_csr, r_vec, q_hi, lam, outward_round=outward)
        for r in range(n_rows):
            s_pure, _ = solve_single_row_kl_worst_case_dual(Pi_dense[r], P_dense[r], float(r_vec[r]), outward_round=outward)
            s_box, _ = solve_single_row_kl_worst_case_dual(
                Pi_dense[r], P_dense[r], float(r_vec[r]), p_lo_row=P_lo_dense[r], outward_round=outward
            )
            assert c_pure[r] == pytest.approx(q_hi[r] + lam * s_pure, rel=1e-6, abs=1e-7)
            assert c_box[r] == pytest.approx(q_hi[r] + lam * s_box, rel=1e-5, abs=1e-6)


def test_single_visit_edge_kl_dumping_vs_intersection_cure():
    """Analytic demonstration of why pure `Row_KL` can exceed `Coord_CP` when `k_{ij*} = 1` and `pi_{ij*} -> 1`,
    and how `Row_KL cap Clopper-Pearson` (`delta/4 + delta/4`) cures it!
    """
    N = 1000
    d_max = 8
    m = 30
    # 1 visit to goal-directed edge 0, 29 visits to self/other edges 1..4
    counts = np.array([1.0, 8.0, 7.0, 7.0, 7.0])
    T = sp.csr_matrix((counts, ([0] * 5, [0, 1, 2, 3, 4])), shape=(N, N))
    v_cnt = np.zeros(N, dtype=np.int64)
    v_cnt[0] = m
    ds = EmpiricalTrajectoryDataset(N, m, v_cnt, T, np.zeros(N), 0.1, 0.1, 1.0)

    # Policy concentrates 98% mass on the k=1 edge 0 (leading to goal state 0? put goal at state 5? let edge 0->1 be k=1!)
    T2 = sp.csr_matrix((counts, ([0] * 5, [1, 2, 3, 4, 5])), shape=(N, N))
    ds2 = EmpiricalTrajectoryDataset(N, m, v_cnt, T2, np.zeros(N), 0.1, 0.1, 1.0)
    gm = np.zeros(N, dtype=bool)
    gm[1:6] = True
    ext = np.flatnonzero(~gm)
    pi_row = np.zeros((len(ext), N))
    pi_row[0, [1, 2, 3, 4, 5]] = [0.98, 0.005, 0.005, 0.005, 0.005]
    Pi_csr = sp.csr_matrix(pi_row)

    pl_uc = UncompressedSpectralSchurPACPlanner(ds2, delta=0.05, max_rooms=2, max_degree_bound=d_max)
    tbl_pure_kt = build_row_kl_confidence_table(ds2, delta=0.05, alpha0=0.5, max_degree_bound=d_max, intersect_clopper_pearson=False)
    tbl_cap_cp = build_row_kl_confidence_table(ds2, delta=0.05, alpha0=0.5, max_degree_bound=d_max, intersect_clopper_pearson=True)

    u_cp = evaluate_posterior_pac_policy_upper_bound(pl_uc.pac_pair, Pi_csr, gm, 0.0, 0, 1.0)
    u_pure_kt, _ = evaluate_row_kl_policy_upper_bound(tbl_pure_kt, Pi_csr, gm, 0.0, 0, 1.0, outward_higham_certify=True)
    u_cap_cp, _ = evaluate_row_kl_policy_upper_bound(tbl_cap_cp, Pi_csr, gm, 0.0, 0, 1.0, outward_higham_certify=True)

    # Pure Row-KL dumps O(d_max/2 * log m) onto the k=1 edge, exceeding CP, whereas Row-KL cap CP beats pure Row-KL!
    assert u_pure_kt > u_cp
    assert u_cap_cp < u_pure_kt
    assert abs(u_cap_cp - u_cp) < 0.8  # pays at most ~log(2) = 0.693 on the k=1 edge!
    _ = ds


def test_dirichlet_kt_martingale_optional_stopping_with_unobserved_edges():
    rng = np.random.default_rng(7711)
    p_true = np.array([0.48, 0.31, 0.19, 0.0198, 0.0001, 0.0001], dtype=float)
    d_max = 8
    alpha0 = 0.5
    delta_trans = 0.05
    thresh = math.log(1.0 / delta_trans)
    looks = np.unique(np.geomspace(1, 512, num=28).astype(int))
    max_m = int(looks[-1])
    n_mc = 6000

    draws = rng.choice(len(p_true), size=(n_mc, max_m), p=p_true)
    ever_violated = np.zeros(n_mc, dtype=bool)
    lg_a0 = float(gammaln(alpha0))
    log_p_true = np.log(p_true)

    counts = np.zeros((n_mc, len(p_true)), dtype=float)
    cur_m = 0
    for m_target in looks:
        for t in range(cur_m, int(m_target)):
            np.add.at(counts, (np.arange(n_mc), draws[:, t]), 1.0)
        cur_m = int(m_target)
        m_f = float(cur_m)
        obs = counts > 0.0
        p_hat = np.where(obs, counts / m_f, 1.0)
        emp_kl = np.sum(np.where(obs, p_hat * (np.log(p_hat) - log_p_true[None, :]), 0.0), axis=1)
        edge_c = np.sum(
            np.where(obs, gammaln(counts + alpha0) - lg_a0 - counts * np.log(p_hat), 0.0),
            axis=1,
        )
        r_kt = np.maximum(0.0, (thresh + float(gammaln(m_f + d_max * alpha0) - gammaln(d_max * alpha0)) - edge_c) / m_f)
        ever_violated |= emp_kl > r_kt + 1e-14

    assert float(np.mean(ever_violated)) <= delta_trans + 0.008


def test_continuous_kt_cost_supermartingale_optional_stopping():
    rng = np.random.default_rng(9913)
    q_min, q_max, q_true, noise_std = 0.025, 0.45, 0.035, 0.03
    delta_cost = 0.05
    looks = np.unique(np.geomspace(1, 400, num=25).astype(int))
    n_mc = 3000
    ever_viol = np.zeros(n_mc, dtype=bool)
    c_sums = np.zeros(n_mc, dtype=float)
    cur_m = 0

    for m_target in looks:
        for _ in range(cur_m, int(m_target)):
            for i in range(n_mc):
                c_sums[i] += sample_unbiased_bounded_cost(q_true, q_min, q_max, noise_std, rng)
        cur_m = int(m_target)
        ds = EmpiricalTrajectoryDataset(
            n_states=n_mc,
            total_steps=cur_m * n_mc,
            visit_counts=np.full(n_mc, cur_m, dtype=np.int64),
            trans_counts=sp.diags(np.full(n_mc, float(cur_m)), format="csr"),
            cost_sums=c_sums.copy(),
            q_min=q_min,
            q_max=q_max,
            lam=1.0,
        )
        q_lo, q_hi = compute_continuous_kt_cost_bounds(ds, delta_cost=delta_cost, union_bound_n=1)
        ever_viol |= (q_true < q_lo - 1e-14) | (q_true > q_hi + 1e-14)

    assert float(np.mean(ever_viol)) <= delta_cost + 0.012


def test_end_to_end_fixed_policy_tightening_and_soundness_on_mini_2d_map():
    env = build_rotated_multiroom_2d_env(seed=4000, grid_n=28, angle_deg=37.0, door_half_width=0.11, add_baffles=True)
    ds = collect_exploration_trajectories(env, total_steps=60000, episode_len=90, seed=4099)
    tasks = sample_unseen_goal_tasks(env, n_tasks=4, seed=5000, goal_radius_nodes=5)

    pl_ce = PlugInCEFullGraphPlanner(ds)
    pl_uc = UncompressedSpectralSchurPACPlanner(ds, delta=0.05, max_rooms=8, max_degree_bound=8)
    pl_sp = SPQLPlanner(ds, delta=0.05, eps_tol=0.18, max_rooms=8, max_degree_bound=8)
    tbl_kt8 = build_row_kl_confidence_table(ds, delta=0.05, alpha0=0.5, max_degree_bound=8, intersect_clopper_pearson=False)
    tbl_hyb = build_row_kl_confidence_table(ds, delta=0.05, alpha0=0.5, max_degree_bound=8, intersect_clopper_pearson=True)

    mean_coord, mean_simp, mean_kt, mean_hyb = [], [], [], []
    for s0, gm in tasks:
        _, v_true = env.true_desirability_and_value(gm, 0.0)
        rc = pl_ce.solve_unseen_goal(s0, gm)
        ru = pl_uc.solve_unseen_goal(s0, gm, materialize_policy=True)
        rs = pl_sp.solve_unseen_goal(s0, gm, materialize_policy=True)
        for pol in (rc["Pi_ext_csr"], ru["Pi_ext_csr"], rs["Pi_ext_csr"]):
            j_true = env.evaluate_deployed_policy_true_cost(pol, gm, 0.0, s0)
            u_coord = evaluate_posterior_pac_policy_upper_bound(pl_uc.pac_pair, pol, gm, 0.0, s0, env.lam)
            u_simp = evaluate_row_stochastic_simplex_posterior_diagnostic(
                pl_uc.pac_pair, pol, gm, 0.0, s0, env.lam, known_observed_support=True, max_degree_bound=8
            )
            u_kt_f64, _ = evaluate_row_kl_policy_upper_bound(tbl_kt8, pol, gm, 0.0, s0, env.lam, outward_higham_certify=False)
            u_kt_hi, _ = evaluate_row_kl_policy_upper_bound(tbl_kt8, pol, gm, 0.0, s0, env.lam, outward_higham_certify=True)
            u_hyb_f64, _ = evaluate_row_kl_policy_upper_bound(tbl_hyb, pol, gm, 0.0, s0, env.lam, outward_higham_certify=False)
            u_hyb_hi, _ = evaluate_row_kl_policy_upper_bound(tbl_hyb, pol, gm, 0.0, s0, env.lam, outward_higham_certify=True)

            assert float(v_true[s0]) <= j_true <= u_kt_f64 <= u_kt_hi
            assert float(v_true[s0]) <= j_true <= u_hyb_f64 <= u_hyb_hi
            assert u_simp <= u_coord + 1e-9
            mean_coord.append(u_coord)
            mean_simp.append(u_simp)
            mean_kt.append(u_kt_hi)
            mean_hyb.append(u_hyb_hi)

    # Mean upper bound across tasks/policies drops substantially under both Row-KL and Hybrid Row-KL cap CP!
    assert float(np.mean(mean_hyb)) < float(np.mean(mean_kt)) < float(np.mean(mean_simp))
