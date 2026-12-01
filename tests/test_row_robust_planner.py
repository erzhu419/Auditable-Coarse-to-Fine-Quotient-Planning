from types import SimpleNamespace

import numpy as np
import pytest
from scipy import optimize, sparse

from learned_portal_phase3.row_confidence_study.row_kl_certificates import (
    build_row_kl_confidence_table,
    evaluate_row_kl_policy_upper_bound,
    solve_single_row_kl_worst_case_dual,
)
from learned_portal_phase3.row_confidence_study.row_robust_planner import (
    _greedy_rows,
    solve_row_robust_policy,
)


@pytest.mark.parametrize("floor, radius, values", [
    ([0.0, 0.0, 0.0], .3, [.1, .1, .1]),
    ([.02, .01, .04], .4, [2., .1, .5]),
    ([.02, 0., .04], .08, [2., .1, .5]),
    ([.03, .04, .02], .2, [0., 8., np.inf]),
    ([.198, .495, .297], .2, [.1, 1., 2.]),
    ([.02, .01, .04], 0., [2., .1, .5]),
])
def test_greedy_rows_match_independent_primal_saddle(floor, radius, values):
    ph = np.array([.2, .5, .3])
    radius = float(radius)
    vals = np.asarray(values)
    floor = np.asarray(floor)
    empirical = sparse.csr_matrix(ph[None, :])
    floors = sparse.csr_matrix((floor, empirical.indices, empirical.indptr), shape=(1, 3))
    pi = _greedy_rows(empirical, floors, np.array([radius]), vals, .8).toarray()[0]
    assert pi.sum() == pytest.approx(1.)
    assert np.all(pi[~np.isfinite(vals)] == 0)
    finite = np.isfinite(vals)
    w = np.exp(-vals/.8)
    # Solve the adversary in ordinary p coordinates with an unrelated solver.
    constraints = [
        {"type": "ineq", "fun": lambda p: 1. - p.sum(), "jac": lambda p: -np.ones_like(p)},
        {"type": "ineq", "fun": lambda p: radius - ph @ (np.log(ph) - np.log(p)),
         "jac": lambda p: ph / p},
    ]
    if radius == 0:
        ref = ph
    else:
        res = optimize.minimize(lambda p: p @ w, .999999 * ph, jac=lambda p: w,
                                bounds=[(max(x, 1e-12), 1.) for x in floor],
                                constraints=constraints, method="SLSQP",
                                options={"ftol": 2e-13, "maxiter": 500})
        assert res.success, res.message
        ref = res.x
    worst, _ = solve_single_row_kl_worst_case_dual(pi, ph, radius, p_lo_row=floor)
    assert pi[finite] @ vals[finite] + .8 * worst == pytest.approx(-.8 * np.log(ref @ w), abs=1e-7)


def _fixture():
    counts = sparse.csr_matrix([[0, 450, 50], [0, 0, 300], [0, 0, 0]])
    visits = np.asarray(counts.sum(axis=1)).ravel()
    data = SimpleNamespace(n_states=3, visit_counts=visits, trans_counts=counts,
                           q_min=.2, q_max=.2, cost_sums=visits * .2)
    table = build_row_kl_confidence_table(data, max_degree_bound=2,
                                          intersect_clopper_pearson=True)
    return table, np.array([False, False, True])


def test_row_robust_planner_improves_continuous_policy_and_verifies_bound():
    table, goals = _fixture()
    anchor = sparse.csr_matrix([[0., .1, .9], [0., 0., 1.]])
    result = solve_row_robust_policy(table, anchor, goals, 0, .7, 3.)
    pi = result["Pi_ext_csr"]
    assert result["accepted_iterations"] >= 1
    assert not result["fallback_used"] and result["hi"] < result["anchor_hi"] - .05
    assert 0.1 < pi[0, 1] < 1.
    assert np.allclose(np.asarray(pi.sum(axis=1)).ravel(), 1.)
    independent, _ = evaluate_row_kl_policy_upper_bound(table, pi, goals, 3., 0, .7, True)
    assert independent == pytest.approx(result["hi"], abs=1e-11)
    assert result["certificate_evaluations"] == result["iterations"] + 1


def test_invalid_anchor_and_goal_at_start():
    table, goals = _fixture()
    bad = sparse.csr_matrix([[1., 0., 0.], [0., 0., 1.]])
    result = solve_row_robust_policy(table, bad, goals, 0, .7)
    assert result["Pi_ext_csr"] is None and np.isinf(result["hi"])
    trivial = solve_row_robust_policy(table, None, goals, 2, .7, phi_goal=4.)
    assert trivial["hi"] == 4. and trivial["iterations"] == 0


def test_anchor_kept_on_identical_greedy_candidate():
    table, goals = _fixture()
    anchor = sparse.csr_matrix([[0., .1, .9], [0., 0., 1.]])
    result = solve_row_robust_policy(table, anchor, goals, 1, .7)
    assert result["fallback_used"] and result["active_rows"] == 1
    assert np.array_equal(anchor.toarray(), result["Pi_ext_csr"].toarray())
