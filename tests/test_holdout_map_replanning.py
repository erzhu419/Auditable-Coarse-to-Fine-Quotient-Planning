"""Keep errors and policy identity in a held-out task even when a method fails."""
from types import SimpleNamespace

import numpy as np
from scipy import sparse

from learned_portal_phase3.row_confidence_study import holdout_map as panel


def test_unavailable_method_keeps_its_pair_and_truth_is_only_read_after_all_decisions(monkeypatch, tmp_path):
    trace = []
    pi = sparse.csr_matrix([[0.0, 1.0]])

    class Planner:
        def __init__(self, method):
            self.method = method

        def solve_unseen_goal(self, start, goal, materialize_policy):
            trace.append(self.method)
            if self.method == "CE":
                raise ArithmeticError("fixture unavailable")
            return {"Pi_ext_csr": pi, "solver_status": "finite"}

    class Env:
        def true_desirability_and_value(self, goal, terminal):
            trace.append("truth")
            return np.ones(2), np.array([1.0, 0.0])

        def evaluate_deployed_policy_true_cost(self, policy, goal, terminal, start):
            return 2.0 if policy is not None else float("inf")

    def replan(*args):
        trace.append("Row_replan")
        return {"Pi_ext_csr": pi, "solver_status": "retained_anchor", "fallback_used": True,
                "iterations": 0, "accepted_iterations": 0, "active_rows": 1, "certificate_ms": 1.0,
                "policy_evaluation_ms": 0.0, "greedy_ms": 0.0, "certificate_evaluations": 1,
                "candidate_uppers": [], "hi": 3.0, "anchor_hi": 3.0}

    monkeypatch.setattr(panel, "solve_row_robust_policy", replan)
    monkeypatch.setattr(panel, "same_event_value_lower_bound", lambda *args: 0.5)
    monkeypatch.setattr(panel, "evaluate_row_kl_policy_upper_bound",
                        lambda _, p, *args, **kwargs: (3.0 if p is not None else float("inf"), 0.1))
    row = panel._evaluate_task(
        Env(), SimpleNamespace(lam=1.0), object(), {m: Planner(m) for m in panel.METHODS},
        0, np.array([False, True]), 3, tmp_path,
    )
    assert trace == ["CE", "Full_PAC", "Coarse_SPQL", "Row_replan", "truth"]
    assert row["errors"] and row["task_index"] == 3
    assert set(row["methods"]) == {"CE", "Full_PAC", "Coarse_SPQL", "Row_replan"}
    assert row["methods"]["CE"]["J"] is None and row["methods"]["CE"]["U"] is None
    assert row["methods"]["Row_replan"]["U"] == 3.0
    assert row["methods"]["Full_PAC"]["policy_sha256"] == panel._policy_id(
        sparse.load_npz(tmp_path / "3_Row_replan.npz"))
