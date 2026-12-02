"""Prior misspecification and six-hub fulfillment, from sealed Exp 4 and Exp 2."""
import json
from pathlib import Path

import matplotlib as mpl
from matplotlib.lines import Line2D
import numpy as np

if __package__:
    from . import _preflight_verify as pf
else:
    import _preflight_verify as pf


def _sweep(regime, gammas, track, reference, cliff=False):
    baseline = regime["tabular_reference"][reference]["coarse_spql"]["summary"]["mean_W"]
    ratio, fallback = [], []
    for gamma in gammas:
        arm = regime["gamma_sweep"][f"{gamma:.2f}"][track]
        ratio.append(arm["coarse_spql"]["summary"]["mean_W"] / baseline)
        cost, transition = arm["cost_gof_fallback"], arm["trans_gof_fallback"]
        # The cliff series identifies the joint cost and transition fallback.
        fallback.append((cost and transition) if cliff else (cost or transition))
    if not np.isfinite(ratio).all():
        raise ValueError(f"{track} vs {reference}: nonfinite width ratio")
    return ratio, fallback


@mpl.rc_context(pf.PRINT_STYLE)
def build_figure_ec1(repo_root, out_dir):
    source = Path(repo_root) / "retained_evidence" / "or_supplementary_v1"
    sweep = json.loads((source / "exp4_prior_misspecification.json").read_text())
    fulfillment = json.loads((source / "exp2_or_fulfillment_network.json").read_text())
    gammas = sweep["gammas"]
    if gammas != [0.25, 0.50, 0.75, 1.00, 1.50, 2.00]:
        raise ValueError(f"exp4_prior_misspecification.json: unexpected gammas {gammas}")
    smooth = sweep["regimes"]["e2_smooth_seed_5000"]
    cliff = sweep["regimes"]["adversarial_cliff_seed_9100"]
    known, radius = "regime_0_tabular_multistep_known", "regime_0_tabular_multistep_radius"
    series = [
        ("Smooth 3D · known", pf.BLUE, "o", "-", _sweep(smooth, gammas, "regime_b2_track2a", known)),
        ("Smooth 3D · radius", pf.ORANGE, "^", "-.", _sweep(smooth, gammas, "regime_b2_track2b", radius)),
        ("Cliff · known", pf.SLATE, "s", "--", _sweep(cliff, gammas, "regime_b2_track2a", known, cliff=True)),
    ]
    pm = fulfillment["pooled_methods"]
    rows = [("KG-Known (PQ)", pm["Track2A_Known"]["coarse_spql"], pf.BLUE),
            ("KG-Radius (50/50 PQ)", pm["Track2B_5050_Radius"]["coarse_spql"], pf.ORANGE),
            ("Tabular known (PQ)", pm["Tabular_Multistep_Known"]["coarse_spql"], pf.SLATE),
            ("Tabular radius (PQ)", pm["Tabular_Multistep_Radius"]["coarse_spql"], pf.SLATE),
            ("Row-KL (s-rect. FS)", pm["RowKL_OptionA"]["summary"], pf.SLATE)]
    optimal = pm["Track2A_Known"]["coarse_spql"]["mean_V_star"]
    plug_in = pm["PlugIn_CE"]["mean_J"]

    width, height = 6.37, 5.25
    stem = "fig_ec1_misspec_and_transfer"
    fig = pf.print_figure(stem, width, height)
    a = pf.axes_in(fig, 0.78, 2.96, 5.40, 1.42)
    b = pf.axes_in(fig, 1.84, 0.57, 3.14, 1.22)
    panels = {a: (0.12, 2.46, 6.13, 2.67), b: (0.12, 0.12, 6.13, 2.18)}
    titles = ["(a) Prior misspecification", f"(b) Six-hub fulfillment ({fulfillment['total_tasks']} queries)"]
    for ax, title in zip(panels, titles):
        pf.panel_heading(ax, panels[ax], title)

    a.grid(axis="y", color="#DDE5EA", lw=0.55)
    a.axvline(1, ls=":", lw=0.8, color="#92A4AE")
    a.axhline(1, ls=":", lw=0.8, color="#92A4AE")
    keys = []
    for name, color, marker, style, (ratios, fallback) in series:
        line, = a.plot(gammas, ratios, color=color, ls=style, lw=1.35)
        keys.append(Line2D([], [], color=color, ls=line.get_linestyle(), marker=marker,
                           markerfacecolor="white" if all(fallback) else color, markersize=5, label=name))
        for gamma, value, fell_back in zip(gammas, ratios, fallback):
            a.plot(gamma, value, color=color, marker=marker, ls="none", markersize=5.4,
                   markerfacecolor="white" if fell_back else color, markeredgewidth=1.1)
    passed, fallback = [Line2D([], [], marker="o", ls="none", color=pf.INK, markersize=5.4,
                               markerfacecolor=fill, label=label)
                        for fill, label in [(pf.INK, "GoF passed"), ("white", "GoF fallback")]]
    pf.panel_key(a, panels[a], [keys[0], passed, keys[1], fallback, keys[2]], 3)
    gamma_labels = [f"{g:.2f}" for g in gammas]
    a.set(xticks=gammas, xticklabels=gamma_labels, xlim=(0.16, 2.09), ylim=(0, 1.12),
          yticks=(0, 0.25, 0.50, 0.75, 1.00), xlabel="Prior multiplier", ylabel="Width ratio")

    # Pale bands leave both closely spaced reference lines visible through every interval.
    b.grid(axis="x", color="#DEE5EA", lw=0.55)
    ref = b.axvline(optimal, color=pf.BLUE, ls=":", lw=1.15, zorder=3,
                    label=f"Optimal cost {optimal:.2f}")
    ce = b.axvline(plug_in, color=pf.ORANGE, ls="--", lw=1.15, zorder=3,
                   label=f"Plug-in CE {plug_in:.2f}")
    deployed = Line2D([], [], color=pf.INK, marker="D", ls="none", markersize=5, label="Deployed cost")
    pf.panel_key(b, panels[b], [ref, ce, deployed], 3)
    values = []
    for i, (label, record, color) in enumerate(rows):
        y = len(rows) - 1 - i
        lower, upper, cost, interval = [record[k] for k in ("mean_L", "mean_U", "mean_J", "mean_W")]
        if not (lower <= cost <= upper and np.isclose(upper - lower, interval)):
            raise ValueError(f"exp2_or_fulfillment_network.json: inconsistent interval for {label}")
        b.barh(y, upper - lower, left=lower, height=0.38, edgecolor=color,
               facecolor=mpl.colors.to_rgba(color, 0.17), lw=0.85)
        b.plot(cost, y, marker="D", ms=5.3, color=pf.INK, markeredgewidth=0.5,
               markeredgecolor="white", zorder=4)
        for column, value in [(1.115, f"{cost:.2f}"), (1.32, f"{interval:.1f}")]:
            values.append(value)
            b.text(column, y, value, transform=b.get_yaxis_transform(), va="center", ha="center")
    for column, heading in [(1.115, "Deployed"), (1.32, "Width")]:
        b.text(column, 1.01, heading, transform=b.transAxes, va="bottom", ha="center", weight="bold")
    b.set(yticks=range(len(rows)), yticklabels=[r[0] for r in reversed(rows)], xlim=(-1.2, 64),
          ylim=(-0.54, 4.54), xticks=(0, 20, 40, 60), xlabel="Cost")
    b.tick_params(axis="y", length=0, pad=6)
    b.spines["left"].set_visible(False)

    expected = [*titles, *gamma_labels, *values, "Prior multiplier", "Width ratio", "Width",
                *(k.get_label() for k in [*keys, passed, fallback, ref, ce, deployed]),
                *(r[0] for r in rows)]
    pf.verify_figure_geometry(fig, width, height, panel_boxes_in=panels)
    return pf.export_figure_assets(fig, out_dir, stem, width, height, 8.2, expected)


if __name__ == "__main__":
    directory = Path(__file__).resolve().parent
    build_figure_ec1(directory.parents[1], directory)
