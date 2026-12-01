from types import SimpleNamespace

import numpy as np
import pytest
from scipy import sparse
from scipy.special import rel_entr

from learned_portal_phase3.row_confidence_study import upper_budget_policy as mix
from learned_portal_phase3.row_confidence_study.row_kl_certificates import (
    build_row_kl_confidence_table, evaluate_row_kl_policy_upper_bound,
)


def _policies():
    anchor = sparse.csr_matrix([[.1, .8, .1], [0., .4, .6]])
    ce = sparse.csr_matrix([[.5, .05, .45], [0., .9, .1]])
    goal = np.array([False, False, True])
    return anchor, ce, goal


@pytest.mark.parametrize("share", [.001, .3, .95])
def test_mixed_flows_and_kl_entropy_identity(share):
    a, c, goal = _policies()
    line = mix._OccupancyLine(a, c, goal, 0)
    passive = np.array([[.15, .6, .25], [0., .8, .2]])
    costs = np.array([2., .1])
    lam = .6

    def flows_and_value(pi):
        p = pi.toarray()
        system = np.eye(2)-p[:, :2]
        d = np.linalg.solve(system.T, [1., 0.])
        j = np.linalg.solve(system, costs + lam*rel_entr(p, passive).sum(axis=1))[0]
        return d[:, None] * p, j

    fa, ja = flows_and_value(a)
    fc, jc = flows_and_value(c)
    fm, jm = flows_and_value(line.policy(share))
    np.testing.assert_allclose(fm, (1-share)*fa + share*fc)
    assert jm == pytest.approx((1-share)*ja + share*jc - lam*line.entropy_gain(share), abs=1e-12)
    assert line.entropy_gain(share) > 0


def test_unreachable_closed_class_does_not_enter_occupancy_solve():
    pi = sparse.csr_matrix([[0., 0., 1.], [0., 1., 0.]])
    goal = np.array([False, False, True])
    _, counts = mix._policy_visits(pi, goal, 0)
    np.testing.assert_equal(counts, [1., 0.])
    other = sparse.csr_matrix([[0., 1., 0.], [0., .5, .5]])
    line = mix._OccupancyLine(pi, other, goal, 0)
    np.testing.assert_allclose(line.policy(.25).toarray(), [[0., .25, .75], [0., .5, .5]])


def test_both_guards_bind_actual_policy_certificates():
    a, c, goal = _policies()
    counts = sparse.csr_matrix([[100, 800, 100], [0, 400, 600], [0, 0, 0]])
    n = np.array([1000, 1000, 0])
    ds = SimpleNamespace(n_states=3, visit_counts=n, trans_counts=counts,
                         q_min=.2, q_max=.2, cost_sums=n*.2)
    table = build_row_kl_confidence_table(ds, max_degree_bound=3, intersect_clopper_pearson=True,
                                          cost_bound_mode="continuous_kt")
    def evaluate(pi):
        return evaluate_row_kl_policy_upper_bound(table, pi, goal, .3, 0, .6, True)[0]
    a_u, c_u = evaluate(a), evaluate(c)
    assert c_u > a_u
    row2 = a_u+.1*(c_u-a_u)
    full = a_u+.6*(c_u-a_u)
    result = mix.solve_upper_budget_policies(table, a, c, goal, 0, .6, phi_goal=.3,
                                              row_u=a_u, ce_u=c_u, row2_u=row2, full_u=full)
    for key, cap in (("strict", row2), ("half", row2+.5*(full-row2))):
        rec = result[key]
        assert rec["ce_share"] > 0
        assert rec["selected_u"] == evaluate(rec["Pi_ext_csr"]) <= rec["budget"] == cap
        assert 1 <= rec["certificate_evaluations"] <= 2
    assert result["half"]["ce_share"] >= result["strict"]["ce_share"]


def test_failed_second_probe_keeps_first_certified_share(monkeypatch):
    a, c, goal = _policies()
    checks = iter([2., np.inf, 2., np.inf])
    monkeypatch.setattr(mix, "evaluate_row_kl_policy_upper_bound", lambda *args, **kw: (next(checks), 1.))
    result = mix.solve_upper_budget_policies(SimpleNamespace(n_states=3), a, c, goal, 0, .6,
                                              row_u=2., ce_u=10., row2_u=3., full_u=5.)
    for key in ("strict", "half"):
        r = result[key]
        assert not r["fallback_used"]
        assert r["selected_u"] == 2.
        assert r["ce_share"] == r["attempts"][0]["ce_share"] < r["proposed_ce_share"]
        assert r["candidate_u"] == np.inf and r["certificate_evaluations"] == 2


def test_missing_ce_and_unavailable_occupancy_fall_back():
    a, c, goal = _policies()
    table = SimpleNamespace(n_states=3)
    for pi, u, status in [(None, np.inf, "unavailable_ce"),
                          (sparse.csr_matrix([[1., 0., 0.], [0., 0., 1.]]), 10., "occupancy_failure")]:
        result = mix.solve_upper_budget_policies(table, a, pi, goal, 0, .6, row_u=2., ce_u=u,
                                                  row2_u=3., full_u=4.)
        for key in ("strict", "half"):
            r = result[key]
            assert r["Pi_ext_csr"] is a and r["selected_u"] == 2.
            assert r["fallback_used"] and r["certificate_evaluations"] == 0
            assert r["solver_status"] == status


def test_half_budget_rounds_inside_exact_midpoint():
    a, _, goal = _policies()
    row2 = np.nextafter(1., np.inf)
    full = np.nextafter(row2, np.inf)
    assert row2 + .5*(full-row2) == full
    result = mix.solve_upper_budget_policies(SimpleNamespace(n_states=3), a, None, goal, 0, .6,
                                              row_u=1., row2_u=row2, full_u=full, ce_u=np.inf)
    assert result["half"]["budget"] == row2
