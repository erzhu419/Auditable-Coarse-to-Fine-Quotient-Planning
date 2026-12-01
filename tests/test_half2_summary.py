from copy import deepcopy
from math import inf, nextafter

from learned_portal_phase3.row_confidence_study.run_half2 import METHODS, SEEDS, summarize


def panel():
    costs = dict(Row_replan=10, Row4=9, CE=3, Full_PAC=14, KeepHalf=5, Row2KeepHalf=6)
    upper = dict(Row_replan=20, Row4=19, CE=50, Full_PAC=30, KeepHalf=25, Row2KeepHalf=25)
    times = dict(Row_replan=3, Row4=5, CE=1, Full_PAC=2, KeepHalf=10, Row2KeepHalf=6)
    task = {"L": 0, "V_star": 1, "errors": [], "methods": {
        n: dict(J=costs[n], U=upper[n], width=upper[n], deployment_ms=times[n]) for n in METHODS}}
    for arm in ("Row2KeepHalf", "KeepHalf"):
        task["methods"][arm]["cap"] = 25
    return [dict(seed=s, complete=True, total_steps=460000,
                 tasks=[dict(deepcopy(task), task_index=i) for i in range(24)]) for s in SEEDS]


def test_retention_divides_paired_mean_gains_and_savings_charge_the_long_arm():
    maps = panel()
    for row in maps[-1]["tasks"]:
        row["methods"]["KeepHalf"]["J"] = 9
    summary = summarize(maps)
    assert summary["decision"]["valid_panel"]
    effects = summary["effects"]
    assert effects["gain_retention"] == 4/4.5
    assert effects["time_saved_fraction"] == .4
    assert effects["time_speedup"] == 10/6
    assert effects["paired_J_new_minus_four_mix"]["maps_lower"] == 1


def test_one_ulp_over_half_cap_invalidates_whole_panel():
    maps = panel()
    arm = maps[-1]["tasks"][-1]["methods"]["Row2KeepHalf"]
    arm["U"] = nextafter(25, inf)
    assert summarize(maps) == {"decision": {"valid_panel": False}}


def test_arms_sharing_wrong_tighter_cap_are_not_the_half_budget():
    maps = panel()
    for name in ("KeepHalf", "Row2KeepHalf"):
        arm = maps[0]["tasks"][0]["methods"][name]
        arm["cap"] = arm["U"] = 24
    assert summarize(maps) == {"decision": {"valid_panel": False}}
