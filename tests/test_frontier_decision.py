from copy import deepcopy
from math import nextafter, inf

from learned_portal_phase3.row_confidence_study.run_frontier import METHODS, SEEDS, summarize_frontier


def _panel():
    maps = []
    for seed in SEEDS:
        methods = {}
        for name in METHODS:
            u = {"Full_PAC": 30., "Row_replan": 20., "KeepHalf": 25.}.get(name, 19.)
            j = {"CE": 5., "Row_replan": 10., "KeepAll": 9.}.get(name, 8.)
            methods[name] = dict(J=j,U=u,regret=j-1,width=u,upper_excess=u-j,deployment_ms=1.)
        for name in ("KeepAll", "KeepHalf"):
            methods[name].update(ce_weight=.1, fallback_used=False)
        task = dict(methods=methods, L=0., V_star=1., errors=[])
        tasks = [dict(deepcopy(task), task_index=i) for i in range(24)]
        maps.append(dict(seed=seed, tasks=tasks, complete=True, total_steps=460000))
    return maps


def test_primary_requires_strict_certificate_per_task_even_if_mean_improves():
    maps = _panel()
    assert summarize_frontier(maps)["decision"]["status"] == "PASS"
    maps[-1]["tasks"][-1]["methods"]["KeepAll"]["U"] = nextafter(20., inf)
    result = summarize_frontier(maps)
    assert result["decision"] == {"status":"FAIL", "valid_panel":False, "strict_map_ci_below_zero":False}
    assert "methods" not in result


def test_significant_secondary_arm_cannot_promote_primary():
    maps = _panel()
    for r in maps[-1]["tasks"]:
        r["methods"]["KeepAll"]["J"] = 14.
    result = summarize_frontier(maps)
    assert result["decision"]["valid_panel"]
    assert result["decision"]["status"] == "FAIL"
    assert result["arms"]["KeepHalf"]["paired_J_vs_Row_replan"]["paired_map_t95"][1] < 0
