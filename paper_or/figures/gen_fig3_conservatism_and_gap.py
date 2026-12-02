"""Matched refinement, zero-round synthesis break-even, and upper-bound excess."""
from __future__ import annotations

import json
import math
import pathlib
from fractions import Fraction
from typing import NamedTuple, Optional

import matplotlib as mpl
from matplotlib.lines import Line2D
from matplotlib.ticker import NullLocator
from matplotlib.transforms import ScaledTranslation

if __package__:
    from . import _preflight_verify as pf
else:
    import _preflight_verify as pf


PAGE = (6.37, 5.20)
A = (0.12, 1.91, 2.83, 3.17)
B = (3.09, 1.91, 3.16, 3.17)
C = (0.12, 0.12, 6.13, 1.63)
GRID = "#DEE5EA"
EXP3 = pathlib.Path("retained_evidence/or_supplementary_v1/exp3_conservatism_and_gap.json")
EXP6 = pathlib.Path("retained_evidence/or_r1_upgrades_v1/exp6_timing/exp6_pq_scale_crossover.json")
SCALES = ("scale1_fulfillment_n2600", "scale2_cave3d_38cubed_n15600",
          "scale3_cave3d_47cubed_n30000")
COMPARATORS = (
    ("FS_Krylov_0rd", "pq0_vs_fs_krylov0_synth_only", "FS-Krylov", "o", pf.BLUE),
    ("Direct_SPLU_0rd", "pq0_vs_direct_splu0_synth_only", "Direct-SPLU", "s", pf.ORANGE),
)


class Boundary(NamedTuple):
    regime: str
    first: Optional[int] = None
    last: Optional[int] = None


def timings(arms, name):
    values = []
    for field in ("solver_init_s", "mean_policy_synth_s"):
        value = arms[name][field]
        if type(value) not in (int, float) or not math.isfinite(value) or value < 0:
            raise ValueError(f"pooled_arms.{name}.{field}: invalid timing {value!r}")
        # The producer measures and stores binary floats. Preserve their exact values.
        values.append(Fraction(value))
    return values


def checked_boundary(pq, comp, record, grid):
    setup, query = pq
    other_setup, other_query = comp
    win_at_one = setup + query <= other_setup + other_query
    if pq == comp:
        boundary = Boundary("identical_costs", first=1)
    elif query <= other_query and win_at_one:
        boundary = Boundary("always_faster", first=1)
    elif query < other_query:
        first = math.ceil((setup - other_setup) / (other_query - query))
        boundary = Boundary("overtakes_at_K_star", first=first)
    elif win_at_one:
        last = (other_setup - setup) // (query - other_query)
        boundary = Boundary("wins_up_to_K_max", last=last)
    else:
        boundary = Boundary("never_faster")
    first_on_grid = next((k for k in grid if setup + k * query <= other_setup + k * other_query), None)
    checks = dict(zip(("crossover_regime", "exact_K_star", "exact_K_max"), boundary))
    if "grid_first_K_star" in record:
        checks["grid_first_K_star"] = first_on_grid
    for key, expected in checks.items():
        actual = record[key]
        if type(actual) is not type(expected) or actual != expected:
            raise ValueError(f"{key} is {actual!r}, pooled timings give {expected!r}")
    return boundary


def read_crossovers(path):
    context = str(path)
    try:
        data = json.loads(path.read_text())
        if data["smoke"] is not False:
            raise ValueError("expected smoke=false")
        grid = data["K_grid"]
        if (not isinstance(grid, list) or len(grid) < 2 or
                any(type(k) is not int or k < 1 for k in grid) or
                grid != sorted(set(grid)) or grid[0] != 1):
            raise ValueError("K_grid must contain increasing positive integers starting at 1")
        series = {}
        for scale in SCALES:
            context = f"{path}: scales.{scale}"
            row = data["scales"][scale]
            size = row["mean_n_states"]
            if (type(size) not in (int, float) or not math.isfinite(size)
                    or size <= 0 or size in series):
                raise ValueError(f"invalid or duplicate mean_n_states {size!r}")
            arms = row["pooled_arms"]
            pq = timings(arms, "PQ_0rd")
            series[size] = []
            for name, field, *_ in COMPARATORS:
                context = f"{path}: scales.{scale}"
                comp = timings(arms, name)
                context = f"{path}: scales.{scale}.crossovers.{field}"
                series[size].append(checked_boundary(pq, comp, row["crossovers"][field], grid))
        return grid[-1], series
    except (KeyError, ValueError, TypeError) as exc:
        raise ValueError(f"{context}: {exc}") from exc


def refinement_panel(ax, pareto):
    title = "(a) Matched refinement frontier"
    pf.panel_heading(ax, A, title)
    ax.set(xlabel="Upper certificate", ylabel="Deployed cost", xlim=(41.8, 44.8),
           ylim=(20, 28.5), xticks=[42, 43, 44], yticks=[20, 22, 24, 26, 28])
    ax.grid(axis="y", color=GRID, lw=0.55)
    handles, labels = [], []
    for prefix, method, rounds, style in [
        ("full_res_imp_", "FS", 3, dict(marker="s", color=pf.ORANGE, mfc="white", ms=8, ls="--")),
        ("coarse_spql_polish_", "PQ", 2, dict(marker="o", color=pf.BLUE, ms=4, ls="-")),
    ]:
        points = [(pareto[prefix + str(i)]["mean_U"], pareto[prefix + str(i)]["mean_J"])
                  for i in range(rounds)]
        if method == "FS" and points[1] != points[2]:
            raise ValueError(f"{EXP3}: FS rounds 1 and 2 differ at {points[1:]}")
        # Draw both connecting paths beneath the nested endpoint markers.
        ax.plot(*zip(*points), ls=style["ls"], color=style["color"], lw=1.15)
        ax.plot(*zip(*points[:2]), **(style | {"ls": "none"}), zorder=3)
        handles.append(Line2D([], [], label=method, lw=1.15, **style))
        offsets = {"PQ 0": (0, 8, "left", "bottom"), "FS 0": (-6, -6, "right", "top"),
                   "PQ 1": (2, 9, "left", "bottom"), "FS 1, 2": (14, -2, "left", "center")}
        for i, (x, y) in enumerate(points[:2]):
            label = f"{method} {i}" + (", 2" if method == "FS" and i == 1 else "")
            dx, dy, ha, va = offsets[label]
            ax.annotate(label, (x, y), xytext=(dx, dy), textcoords="offset points",
                        ha=ha, va=va, color=style["color"])
            labels.append(label)
    pf.panel_key(ax, A, handles[::-1], 2)
    return [title, "Upper certificate", "Deployed cost", *labels]


def crossover_panel(fig, panels, limit, series):
    title = "(b) Zero-round synthesis crossover"
    # Keep edge labels outside the continuous K scale, with a lane per comparator.
    statuses = {"always_faster": "All K", "identical_costs": "Tie"}
    top_lanes = set()
    bottom_lanes = set()
    for pair in series.values():
        for j, boundary in enumerate(pair):
            if (boundary.first or boundary.last or 0) > limit:
                top_lanes.add(j)
            elif boundary.regime in statuses:
                bottom_lanes.add(j)
    bottom = 2.87 + 0.19 * len(bottom_lanes)
    top = 4.48 - 0.19 * len(top_lanes)
    ax = pf.axes_in(fig, 3.75, bottom, 2.46, top - bottom)
    strip = pf.axes_in(fig, 3.75, 2.43, 2.46, 0.25)
    panels.update({ax: B, strip: B})
    pf.panel_heading(ax, B, title)
    handles = [Line2D([], [], ls="none", marker=mk, color=color, label=name, ms=5.5)
               for _, _, name, mk, color in COMPARATORS]
    pf.panel_key(ax, B, handles, 2)
    sizes = sorted(series)
    margin = (sizes[-1] - sizes[0]) * 0.22
    xlim = sizes[0] - margin, sizes[-1] + margin
    ticks = sorted({1, limit, *(k for k in (10, 100) if k < limit)})
    ax.set(xlim=xlim, yscale="log", ylim=(1, limit), ylabel="Query count K", xticks=[])
    ax.set_yticks(ticks, [str(k) for k in ticks])
    ax.yaxis.set_minor_locator(NullLocator())
    ax.grid(axis="y", color=GRID, lw=0.55)
    strip.set(xlim=xlim, ylim=(0, 1), yticks=[], xlabel="Mean network states")
    size_labels = [f"{s:,}".removesuffix(".0") for s in sizes]
    strip.set_xticks(sizes, size_labels)
    strip.spines["left"].set_visible(False)
    strip.set_facecolor("#F1F5F7")
    strip.text(0.018, 0.5, "No PQ win", transform=strip.transAxes, ha="right", va="center")
    labels = [title, "Query count K", "Mean network states", "No PQ win",
              *size_labels, *(h.get_label() for h in handles)]
    for size, pair in series.items():
        for j, boundary in enumerate(pair):
            _, _, name, marker, color = COMPARATORS[j]
            shift = ScaledTranslation((-4, 4)[j] / 72, 0, fig.dpi_scale_trans)
            symbol = dict(marker=marker, color=color, ms=6, ls="none", clip_on=False)
            k = boundary.first or boundary.last
            print(f"{size:,} states, {name}: {boundary.regime}" + (f", K={k}" if k else ""))
            if k is None:
                transform = strip.transData + shift
                strip.plot(size, 0.5, **symbol, mfc="white", transform=transform)
                strip.plot(size, 0.5, marker="x", ms=3.5, mew=0.9, color=color, transform=transform)
                continue
            transform = ax.transData + shift
            ax.plot(size, min(k, limit), **symbol, transform=transform,
                    mfc="white" if boundary.last is not None else color, zorder=3)
            if k > limit or boundary.regime in statuses:
                above = k > limit
                lane = sorted(top_lanes if above else bottom_lanes).index(j)
                label = (("First" if boundary.first else "Last") + f" >{limit}"
                         if above else statuses[boundary.regime])
                ax.annotate(label, (size, min(k, limit)), xycoords=transform,
                            xytext=(0, (9 + 14 * lane) * (1 if above else -1)),
                            textcoords="offset points", ha="center", va="bottom" if above else "top",
                            color=color)
                labels.append(label)
            else:
                end = limit if boundary.first is not None else 1
                ax.plot([size, size], [k, end], transform=transform, color=color, lw=1.15)
                if k == end:  # The winning side starts at the edge of the displayed grid.
                    ax.plot(size, k, marker=2 if boundary.first else 3, ms=8,
                            transform=transform, color=color, clip_on=False)
                ax.annotate(str(k), (size, k), xycoords=transform, xytext=((-6, 6)[j], 0),
                            textcoords="offset points", va="center",
                            ha=("right", "left")[j], color=color)
                labels.append(str(k))
    return labels


def excess_panel(ax, attribution):
    title = "(c) Remaining upper-bound excess"
    pf.panel_heading(ax, C, title)
    ax.set(xlim=(0, 100), ylim=(-0.5, 1.5), xlabel="Share of upper-bound excess (%)",
           xticks=[0, 25, 50, 75, 100], yticks=[1, 0], yticklabels=["PQ", "FS"])
    ax.tick_params(axis="y", length=0)
    ax.spines["left"].set_visible(False)
    ax.grid(axis="x", color=GRID, lw=0.55)
    labels = [title, ax.get_xlabel(), "PQ", "FS"]
    for y, key in [(1, "coarse_spql"), (0, "full_res")]:
        row = attribution[key]
        cost = 100 * row["upper_cost_share_of_excess"]
        transition = 100 * row["upper_trans_share_of_excess"]
        ax.plot([cost, transition], [y, y], color="#899CA8", lw=1.2)
        for value, word, dx, color, marker in [(cost, "cost", -6, pf.ORANGE, "s"),
                                               (transition, "transition", 6, pf.BLUE, "o")]:
            ax.plot(value, y, ls="none", marker=marker, color=color, ms=5)
            label = f"{value:.1f}% {word}"
            ax.annotate(label, (value, y), xytext=(dx, 0), textcoords="offset points",
                        va="center", ha="left" if dx > 0 else "right", color=color)
            labels.append(label)
    return labels


@mpl.rc_context(pf.PRINT_STYLE)
def build_figure_3(repo_root: pathlib.Path, out_dir: pathlib.Path,
                   exp6_json_path: Optional[pathlib.Path] = None):
    limit, series = read_crossovers(exp6_json_path or repo_root / EXP6)
    data = json.loads((repo_root / EXP3).read_text())
    stem = "fig3_conservatism_and_gap"
    fig = pf.print_figure(stem, *PAGE)
    a = pf.axes_in(fig, 0.66, 2.41, 2.20, 2.07)
    c = pf.axes_in(fig, 0.57, 0.61, 5.48, 0.79)
    panels = {a: A, c: C}
    labels = refinement_panel(a, data["part_3a_pareto"])
    labels += crossover_panel(fig, panels, limit, series)
    labels += excess_panel(c, data["part_3b_gap_attribution"])
    pf.verify_figure_geometry(fig, *PAGE, panel_boxes_in=panels)
    return pf.export_figure_assets(fig, out_dir, stem, *PAGE, 9.25, labels)


if __name__ == "__main__":
    directory = pathlib.Path(__file__).resolve().parent
    build_figure_3(directory.parents[1], directory)
