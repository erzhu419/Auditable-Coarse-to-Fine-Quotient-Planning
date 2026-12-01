"""The unit of inference is a map, and failed paired tasks cannot disappear."""
import json

import pytest
from learned_portal_phase3.row_confidence_study.run_holdout_replanning import SEEDS, _finalize


@pytest.mark.parametrize("last_effect, missing, status", [(4.0, False, "FAIL"), (-1.0, False, "PASS"),
                                                          (-1.0, True, "FAIL")])
def test_gate_uses_whole_map_means_and_all_tasks(tmp_path, last_effect, missing, status):
    protocol = {"steps_per_map": 460000}
    (tmp_path / "protocol.json").write_text(json.dumps(protocol))
    maps = []
    for seed in SEEDS:
        methods = {}
        for method in ("Full_PAC", "CE", "Coarse_SPQL", "Row_replan"):
            is_row = method == "Row_replan"
            cost = 10 + (last_effect if seed == SEEDS[-1] else -1) if is_row else 10
            upper = 39. if is_row else 40.
            methods[method] = dict(J=cost, U=upper, width=upper, upper_excess=upper-cost, regret=cost-1,
                                   query_ms=1., post_eval_ms=1.)
        methods["Row_replan"].update(selected_hi=39., anchor_hi=40., fallback_used=False)
        tasks = [dict(task_index=i, errors=[], L=0., V_star=1., methods=methods) for i in range(24)]
        if missing and seed == SEEDS[-1]:
            tasks[-1]["errors"].append("No finite policy")
        maps.append(dict(seed=seed, acquisition_seed=seed+300, task_seed=seed+600, total_steps=460000,
                         complete=True, geometry_sha256=str(seed), dataset_sha256=str(seed),
                         task_roster_sha256=str(seed), tasks=tasks, acquisition_ms=1., table_build_ms=1.,
                         init_ms={m: 1. for m in ("Full_PAC", "CE", "Coarse_SPQL")}))
        (tmp_path / f"map_{seed}.json").write_text(json.dumps(maps[-1]))
    result = _finalize(tmp_path, protocol, maps, 1.)
    assert result["confirmation"]["status"] == status
    assert result["confirmation"]["full_roster_valid"] == (not missing)
    if missing:
        assert "methods" not in result
        assert result["confirmation"]["holdout_relative_saving"] is None
    elif last_effect > 0:
        paired = result["paired_row_minus_comparator"]["Full_PAC"]["J"]
        assert paired["mean_difference"] < 0 < paired["paired_map_t95"][1]
