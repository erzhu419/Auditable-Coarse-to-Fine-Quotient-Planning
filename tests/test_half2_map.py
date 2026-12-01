"""The one-budget selector must deliver the frozen half arm while doing only its work."""
from fractions import Fraction
import hashlib
from math import inf, nextafter
from types import SimpleNamespace

import numpy as np
import pytest
from scipy import sparse

from learned_portal_phase3.row_confidence_study import half2_map, upper_budget_policy
from learned_portal_phase3.row_confidence_study.row_kl_certificates import (
    build_row_kl_confidence_table, evaluate_row_kl_policy_upper_bound,
)


@pytest.fixture
def endpoints():
    row2 = sparse.csr_matrix([[.24, .55, .21], [0., .6, .4]])
    row4 = sparse.csr_matrix([[.1, .8, .1], [0., .4, .6]])
    ce = sparse.csr_matrix([[.5, .05, .45], [0., .9, .1]])
    return row2, row4, ce, np.array([False, False, True])


def _actual_table():
    visits = np.array([1000, 1000, 0])
    dataset = SimpleNamespace(n_states=3, visit_counts=visits, cost_sums=.2*visits,
                              q_min=.2, q_max=.2,
                              trans_counts=sparse.csr_matrix([[100, 800, 100], [0, 400, 600], [0, 0, 0]]))
    return build_row_kl_confidence_table(dataset, max_degree_bound=3,
                                         intersect_clopper_pearson=True, cost_bound_mode="continuous_kt")


@pytest.mark.parametrize("anchor_name", ["Row2", "Row4"])
def test_half_only_matches_legacy_proposals_policy_and_actual_upper(monkeypatch, endpoints, anchor_name):
    row2, row4, ce, goal = endpoints
    table = _actual_table()
    anchor = row2 if anchor_name == "Row2" else row4

    def upper(pi):
        return evaluate_row_kl_policy_upper_bound(table, pi, goal, 0., 0, .6, True)[0]

    row2_u, ce_u = upper(row2), upper(ce)
    bounds = dict(row_u=upper(anchor), ce_u=ce_u, row2_u=row2_u, full_u=(ce_u+row2_u)/2)
    legacy = upper_budget_policy.solve_upper_budget_policies(table, anchor, ce, goal, 0, .6, **bounds)["half"]
    audited_values = []

    def counter(*args, **kwargs):
        value, elapsed = evaluate_row_kl_policy_upper_bound(*args, **kwargs)
        audited_values.append(value)
        return value, elapsed

    monkeypatch.setattr(half2_map, "evaluate_row_kl_policy_upper_bound", counter)
    new = half2_map.solve_half_budget(table, anchor, ce, goal, 0, .6, **bounds)
    assert new["attempts"] == legacy["attempts"]
    assert audited_values == [proposal["upper"] for proposal in legacy["attempts"]]
    assert 0 < new["ce_weight"] == legacy["ce_share"] < 1
    assert new["cap"] == legacy["budget"]
    assert new["selected_u"] == legacy["selected_u"] == upper(new["Pi_ext_csr"])
    assert Fraction(new["selected_u"]) <= (Fraction(row2_u)+Fraction(bounds["full_u"]))/2
    np.testing.assert_array_equal(new["Pi_ext_csr"].toarray(), legacy["Pi_ext_csr"].toarray())


@pytest.mark.parametrize("case", ["unavailable_ce", "ce_endpoint", "occupancy_failure", "terminal_start"])
def test_half_only_endpoint_fallbacks_and_inward_rounding(monkeypatch, endpoints, case):
    row2, _, ce, goal = endpoints
    table = SimpleNamespace(n_states=3)
    row2_u = nextafter(1., inf)
    full_u = nextafter(row2_u, inf)
    ce_u = .8 if case == "ce_endpoint" else 5.
    start = 2 if case == "terminal_start" else 0
    if case == "unavailable_ce":
        ce, ce_u = None, inf
    if case == "occupancy_failure":
        ce = sparse.csr_matrix([[1., 0., 0.], [0., 0., 1.]])

    def unexpected_check(*args, **kwargs):
        pytest.fail("Endpoint selection or fallback evaluated a candidate")

    monkeypatch.setattr(half2_map, "evaluate_row_kl_policy_upper_bound", unexpected_check)
    bounds = dict(row_u=row2_u, row2_u=row2_u, full_u=full_u, ce_u=ce_u)
    legacy = upper_budget_policy.solve_upper_budget_policies(table, row2, ce, goal, start, .6, **bounds)["half"]
    new = half2_map.solve_half_budget(table, row2, ce, goal, start, .6, **bounds)
    assert new["cap"] == legacy["budget"] == row2_u
    assert new["solver_status"] == legacy["solver_status"] == case
    assert new["Pi_ext_csr"] is legacy["Pi_ext_csr"]
    assert new["fallback_used"] == legacy["fallback_used"]
    assert new["ce_weight"] == legacy["ce_share"]
    assert new["attempts"] == legacy["attempts"] == []


def test_rejected_second_proposal_keeps_first_delivered_policy(monkeypatch, endpoints):
    row2, _, ce, goal = endpoints
    table = SimpleNamespace(n_states=3)
    checks = iter([2., inf])
    monkeypatch.setattr(half2_map, "evaluate_row_kl_policy_upper_bound",
                        lambda *args, **kw: (next(checks), .01))
    new = half2_map.solve_half_budget(table, row2, ce, goal, 0, .6,
                                      row_u=2., row2_u=2., ce_u=12., full_u=4.)
    first, second = new["attempts"]
    assert 0 < new["ce_weight"] == first["ce_share"] < second["ce_share"]
    assert new["selected_u"] == first["upper"] == 2.
    assert not new["fallback_used"]
    expected = upper_budget_policy._OccupancyLine(row2, ce, goal, 0).policy(first["ce_share"])
    np.testing.assert_array_equal(new["Pi_ext_csr"].toarray(), expected.toarray())


def test_timing_order_is_balanced_within_each_map():
    for seed in range(5000, 5008):
        orders = [tuple(half2_map.mixture_order(seed, i)) for i in range(24)]
        assert all(set(order) == {"Row2KeepHalf", "KeepHalf"} for order in orders)
        assert all(orders[i] == orders[i-1][::-1] for i in range(1, 24))


@pytest.mark.parametrize("seed", [5000, 5001])
def test_task_charges_only_its_endpoint_and_scores_after_both_choices(tmp_path, monkeypatch, endpoints, seed):
    row2, row4, ce, goal = endpoints
    table = _actual_table()
    def upper(pi):
        return evaluate_row_kl_policy_upper_bound(table, pi, goal, 0., 0, .6, True)[0]

    two_u, four_u, ce_u = map(upper, (row2, row4, ce))
    full_u = (two_u+ce_u)/2
    bounds = dict(row_u=four_u, ce_u=ce_u, full_u=full_u, row2_u=two_u)
    prior_mix = upper_budget_policy.solve_upper_budget_policies(table, row4, ce, goal, 0, .6, **bounds)["half"]
    policy_id = half2_map._policy_id
    prior = dict(task_index=0, start=0, goal_sha1=half2_map._goal_sha1(goal),
                 goal_sha256=hashlib.sha256(goal.astype("u1").tobytes()).hexdigest(), L=0., V_star=.1,
                 methods={
                     "CE": dict(U=ce_u, query_ms=3., post_eval_ms=5., policy_sha256=policy_id(ce)),
                     "Full_PAC": dict(U=full_u),
                     "Row_replan": dict(U=two_u, deployment_ms=11., policy_sha256=policy_id(row2)),
                     "Row4": dict(U=four_u, policy_sha256=policy_id(row4)),
                     "KeepHalf": dict(J=.2, U=prior_mix["selected_u"], cap=prior_mix["budget"],
                                      ce_weight=prior_mix["ce_share"], attempts=prior_mix["attempts"],
                                      policy_sha256=policy_id(prior_mix["Pi_ext_csr"])),
                 })
    target = tmp_path/"delivery"
    target.mkdir()
    for name, pi in (("Row_replan", row2), ("CE", ce)):
        sparse.save_npz(tmp_path/f"0_{name}.npz", pi)
    order, replans = [], []

    def extra_steps(table_arg, anchor, *args):
        replans.append(policy_id(anchor))
        return row4, dict(anchor_hi=two_u, selected_hi=four_u, query_ms=17.)

    solve = half2_map.solve_half_budget
    def timed_selection(table_arg, anchor, *args, **kwargs):
        name = "Row2KeepHalf" if policy_id(anchor) == policy_id(row2) else "KeepHalf"
        order.append(name)
        result = solve(table_arg, anchor, *args, **kwargs)
        result["query_ms"] = 7. if name == "Row2KeepHalf" else 13.
        return result

    def oracle(*args):
        # The true cost cannot help the second arm to select its candidate.
        assert order == half2_map.mixture_order(seed, 0)
        return .2

    monkeypatch.setattr(half2_map, "_replan", extra_steps)
    monkeypatch.setattr(half2_map, "solve_half_budget", timed_selection)
    result = half2_map._task(seed, 0, 0, goal, SimpleNamespace(evaluate_deployed_policy_true_cost=oracle),
                            SimpleNamespace(lam=.6), table, tmp_path, target, prior, 48.)
    assert result["errors"] == []
    assert replans == [policy_id(row2)]
    assert result["ce_increment_ms"] == 10.  # 48/24 + 3 + 5
    assert result["methods"]["Row2KeepHalf"]["deployment_ms"] == 28.  # 11 + 10 + 7
    assert result["methods"]["KeepHalf"]["deployment_ms"] == 51.  # 11 + 17 + 10 + 13
    for name in order:
        assert policy_id(sparse.load_npz(target/f"0_{name}.npz")) == result["methods"][name]["policy_sha256"]
