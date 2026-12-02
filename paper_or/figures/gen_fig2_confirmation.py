"""Eight-network confirmation, paired upper bounds, and radius stress (Figure 2)."""
import json
from pathlib import Path

import matplotlib as mpl
from matplotlib.lines import Line2D
from matplotlib.patches import Patch
import numpy as np

if __package__:
    from . import _preflight_verify as pf
else:
    import _preflight_verify as pf


def _attribution(directory, maps, pooled):
    groups = ("coarse_spql_tasks", "full_res_tasks")
    observations = {group: [] for group in groups}
    for m in maps:
        path = directory / f"map_{m['map_seed']}_sealed.json"
        methods = json.loads(path.read_text())["methods"]["regime_b2_track2a"]
        for group in groups:
            tasks = methods[group]
            if len(tasks) != 24:
                raise ValueError(f"{path}: expected 24 {group}")
            for i, task in enumerate(tasks):
                # A present null encodes an unbounded row. A missing field is an error.
                tab = task["U_tabular_row"]
                if tab is not None and float(tab) != np.inf:
                    raise ValueError(f"{path}: {group}[{i}].U_tabular_row = {tab}")
                observations[group].append((task["U_struct_row"], task["U_global"]))
    result = []
    for group, acceptance in zip(groups, [(69.68, 43.87), (54.39, 41.50)]):
        row, glob = np.mean(observations[group], axis=0)
        cost = pooled[group]["J"]
        if (round(row, 2), round(glob, 2)) != acceptance or not np.isfinite(cost):
            raise ValueError(f"{group}: unexpected same-policy attribution {(row, glob, cost)}")
        result.append((row, glob, cost))
    return result


@mpl.rc_context(pf.PRINT_STYLE)
def build_figure_2(repo_root, out_dir):
    evidence = Path(repo_root) / "retained_evidence"
    directory = evidence / "green_kriging_option_b_e2_confirmation_fresh8"
    summary = json.loads((directory / "summary_verified.json").read_text())
    maps = sorted(summary["per_map"], key=lambda m: m["map_index"])
    if [m["map_index"] for m in maps] != list(range(8)) or len({m["map_seed"] for m in maps}) != 8:
        raise ValueError("summary_verified.json: expected eight distinct maps in per_map")
    known = np.array([m["primary_ratio"] for m in maps])
    radius = np.array([m["track2b_vs_radius"]["coarse_spql_tasks"]["width_ratio"] for m in maps])
    endpoint = summary["primary_endpoint"]
    mean = endpoint["equal_weight_mean_R_m"]
    if not (np.all(known < 0.50) and np.all(np.isfinite(radius)) and
            np.isclose(known.mean(), mean) and endpoint["p_value"] == 1/256):
        raise ValueError("summary_verified.json: inconsistent primary endpoint or radius series")
    bounds = _attribution(directory, maps, summary["pooled"]["regime_b2_track2a"])
    stress = json.loads((evidence / "or_supplementary_v1" /
                         "exp1_radius_false_positives.json").read_text())["pooled_by_radius"]
    radii = ("1.05h", "1.50h")
    modes = ("coarse_spql", "full_res")
    methods = ("regime_0_tabular_multistep_radius", "regime_b2_track2b")
    widths = {(mode, method): np.array([stress[f"r_{r}"]["methods"][method][mode]["mean_W"]
                                        for r in radii]) for mode in modes for method in methods}
    if not all(np.isfinite(v).all() for v in widths.values()):
        raise ValueError("exp1_radius_false_positives.json: nonfinite pooled mean_W")
    reductions = [1 - widths[mode, methods[1]][1] / widths[mode, methods[0]][1] for mode in modes]
    fp = stress["r_1.50h"]["mean_false_positive_fraction"]
    print(f"Known support: 8/8 below 0.50, p = 1/256. Tabular row upper unbounded "
          f"on 192/192 queries per mode. At 1.50h: {fp:.1%} false-positive edges; "
          f"width reductions {reductions[0]:.1%} PQ and {reductions[1]:.1%} FS.")

    width, height = 6.37, 4.95
    stem = "fig2_confirmation"
    fig = pf.print_figure(stem, width, height)
    a = pf.axes_in(fig, 0.75, 2.98, 5.44, 1.30)
    b = pf.axes_in(fig, 0.24, 0.58, 2.77, 1.15)
    c = pf.axes_in(fig, 3.97, 0.58, 2.22, 1.15)
    panels = {a: (0.12, 2.68, 6.13, 2.15), b: (0.12, 0.12, 2.98, 2.40),
              c: (3.27, 0.12, 2.98, 2.40)}
    titles = ("(a) Eight-network confirmation", "(b) Same-policy attribution", "(c) Radius stress")
    for ax, title in zip(panels, titles):
        pf.panel_heading(ax, panels[ax], title)
        ax.grid(axis="x" if ax is b else "y", color="#DEE5EA", linewidth=0.55)

    x = np.arange(len(maps))
    labels = [f"M{m['map_index'] + 1}" for m in maps]
    a.bar(x - 0.17, known, 0.31, color=pf.BLUE)
    a.bar(x + 0.17, radius, 0.31, color=pf.PALE, edgecolor="#648EA4", linewidth=0.65)
    threshold = a.axhline(0.5, color=pf.ORANGE, ls="--", lw=1.25, label="Threshold 0.50")
    average = a.axhline(mean, color=pf.INK, ls=":", lw=1.35, label=f"Known mean {mean:.4f}")
    a.set(xticks=x, xticklabels=labels, ylabel="Width ratio", xlim=(-0.55, 7.55),
          ylim=(0, 0.64), yticks=(0, 0.2, 0.4, 0.6))
    pf.panel_key(a, panels[a], [Patch(fc=pf.BLUE, label="Known support"),
                                Patch(fc=pf.PALE, ec="#648EA4", label="Radius"),
                                threshold, average], 4)

    keys = [Line2D([], [], ls="none", marker=marker, color=color, markerfacecolor=face,
                   markersize=5.5, label=word)
            for word, marker, color, face in [("Row upper", "o", pf.ORANGE, "white"),
                                               ("Global upper", "o", pf.BLUE, pf.BLUE),
                                               ("Deployed cost", "D", pf.INK, pf.INK)]]
    pf.panel_key(b, panels[b], [keys[0], keys[2], keys[1]], 2)
    row_names = ("PQ · 0 rounds", "FS · 1 round")
    printed_bounds = []
    for y, name, (row, glob, cost) in zip((1, 0), row_names, bounds):
        b.plot([glob, row], [y, y], color="#7E939F", lw=1.8)
        for key, value in zip(keys, (row, glob, cost)):
            b.plot(value, y, marker=key.get_marker(), color=key.get_color(),
                   markerfacecolor=key.get_markerfacecolor(), markersize=5.5, zorder=3)
        b.text(15, y + 0.17, name, va="bottom", weight="bold")
        for value, color in [(row, pf.ORANGE), (glob, pf.BLUE)]:
            printed_bounds.append(f"{value:.2f}")
            b.annotate(printed_bounds[-1], (value, y), xytext=(0, 6.2),
                       textcoords="offset points", ha="center", va="bottom", color=color)
    b.set(xlim=(14, 76), ylim=(-0.34, 1.50), yticks=[], xticks=(20, 40, 60),
          xlabel="Mean cost")
    b.spines["left"].set_visible(False)

    fills = ("#CFD8DD", pf.BLUE)
    edges = (pf.SLATE, pf.INK)
    keys_c = []
    for m, (method, fill, edge, label) in enumerate(zip(methods, fills, edges, ("Tabular", "KG-radius"))):
        for i, (mode, suffix) in enumerate(zip(modes, ("PQ", "FS"))):
            offset = (2 * i + m - 1.5) * 0.16
            hatch = "////" if i else ""
            c.bar(np.arange(2) + offset, widths[mode, method], 0.145, fc=fill, ec=edge,
                  hatch=hatch, lw=0.55)
            keys_c.append(Patch(fc=fill, ec=edge, hatch=hatch, lw=0.55, label=f"{label} {suffix}"))
    pf.panel_key(c, panels[c], keys_c, 2)
    c.set(xticks=(0, 1), xticklabels=radii, xlim=(-0.48, 1.48), ylim=(0, 225),
          yticks=(0, 100, 200), xlabel="Radius", ylabel="Mean width")

    expected = [*titles, *labels, *row_names, *printed_bounds, *radii, "Width ratio", "Mean cost",
                "Mean width", "Known support", threshold.get_label(), average.get_label(),
                *(k.get_label() for k in keys + keys_c)]
    pf.verify_figure_geometry(fig, width, height, panel_boxes_in=panels)
    return pf.export_figure_assets(fig, out_dir, stem, width, height, 8.5, expected)


if __name__ == "__main__":
    directory = Path(__file__).resolve().parent
    build_figure_2(directory.parents[1], directory)
