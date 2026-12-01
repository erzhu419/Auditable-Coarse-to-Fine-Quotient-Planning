"""The budget-policy driver must bind each new policy to its own score and full costs."""
from types import SimpleNamespace

import numpy as np
import pytest
from scipy import sparse

from learned_portal_phase3.row_confidence_study import frontier_map as panel, upper_budget_policy


@pytest.mark.parametrize("fail_budget", [False, True])
def test_frontier_scores_only_after_selection_and_retains_failures(tmp_path, monkeypatch, fail_budget):
    goal = np.array([False, True, True])
    start = 0
    selected = False
    names = (*panel.METHODS, "Row_replan", "Row4", "KeepAll", "KeepHalf")
    policies = {name: sparse.csr_matrix([[0., (i+1)/8, 1-(i+1)/8]]) for i, name in enumerate(names)}
    ids = {panel._policy_id(pi): name for name, pi in policies.items()}
    upper = dict(zip(names, [30., 25., 27., 23., 20., 22., 24.]))
    cost = dict(zip(names, [6., 10., 11., 9., 8., 7.5, 7.]))
    method = lambda pi: ids[panel._policy_id(pi)]
    prepared = dict(task_index=0, start=start, goal_sha1=panel._goal_sha1(goal), methods={})
    prior = {**prepared, "methods": {}, "V_star": 3., "L": 2.}
    for name in panel.METHODS:
        path = tmp_path / f"0_{name}.npz"
        sparse.save_npz(path, policies[name])
        prepared["methods"][name] = {"npz_sha256": panel._sha(path)}
    for name in (*panel.METHODS, "Row_replan"):
        prior["methods"][name] = dict(policy_sha256=panel._policy_id(policies[name]),
                                       J=cost[name], U=upper[name], query_ms=2.)
    def replan(table, pi, *args):
        anchor = method(pi)
        name = "Row_replan" if anchor == "Full_PAC" else "Row4"
        return dict(Pi_ext_csr=policies[name], hi=upper[name], anchor_hi=upper[anchor],
                    iterations=2, accepted_iterations=2, active_rows=1, fallback_used=False,
                    certificate_evaluations=3, certificate_ms=1., policy_evaluation_ms=1.,
                    greedy_ms=1., solver_status="accepted", candidate_uppers=[upper[name]+1, upper[name]])

    def mix(table, row, ce, goal, s0, lam, *, row_u, ce_u, full_u, row2_u):
        nonlocal selected
        assert method(row) == "Row4" and method(ce) == "CE"
        assert (row_u, ce_u, full_u, row2_u) == (20., 30., 25., 23.)
        selected = True
        if fail_budget:
            raise ArithmeticError("Synthetic selection failure")
        out = {"shared_ms": 4.}
        for name, label in panel.ARMS.items():
            out[label] = dict(Pi_ext_csr=policies[name], selected_u=upper[name], arm_ms=5., ce_share=.1,
                              budget=23. if name == "KeepAll" else 24., fallback_used=False)
        return out

    def oracle(pi, *_):
        assert selected
        return cost[method(pi)] if pi is not None else float("inf")

    monkeypatch.setattr(panel, "solve_row_robust_policy", replan)
    monkeypatch.setattr(upper_budget_policy, "solve_upper_budget_policies", mix)
    monkeypatch.setattr(panel, "_bound", lambda t,p,*a: upper[method(p)] if p is not None else float("inf"))
    monkeypatch.setattr(panel, "same_event_value_lower_bound", lambda *a: 2.)
    env = SimpleNamespace(evaluate_deployed_policy_true_cost=oracle,
                          true_desirability_and_value=lambda g: (None,[3.]))
    result = panel._task(0, start, goal, env, SimpleNamespace(lam=1.), None, tmp_path,
                         prepared, prior, None, 24., {name: 48. for name in panel.METHODS})
    rows = result["methods"]
    assert set(rows) == set(names)
    assert bool(result["errors"]) == fail_budget
    for name in panel.ARMS:
        if fail_budget:
            assert rows[name]["policy_sha256"] is None and rows[name]["J"] is None
        else:
            assert rows[name]["policy_sha256"] == panel._policy_id(policies[name])
            assert rows[name]["query_ms"] == 9.
            total = rows["Row4"]["deployment_ms"] + 2. + rows["CE"]["query_ms"] + rows["CE"]["post_eval_ms"] + 9.
            assert rows[name]["deployment_ms"] == pytest.approx(total)
