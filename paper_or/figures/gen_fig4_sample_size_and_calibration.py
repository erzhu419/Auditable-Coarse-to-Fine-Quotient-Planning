"""Figure 4. Plot verified PQ widths and prefix-holdout calibration."""
import json
from math import isclose, sqrt
from pathlib import Path
from statistics import mean
from typing import NamedTuple

import matplotlib as mpl
from matplotlib.lines import Line2D
from matplotlib.ticker import NullLocator

if __package__:
    from . import _preflight_verify as pf
else:
    import _preflight_verify as pf


class Rung(NamedTuple):
    label: str
    marker: str
    color: str
    size: float


TAB = "tabular_known"
RUNGS = {
    TAB: Rung("Tabular-RDP", "s", "#202429", 3.6),
    "kg2a_p16_eps028": Rung("p16/0.028", "o", pf.BLUE, 4.5),
    "kg2a_p16_eps012": Rung("p16/0.012", "^", "#26755A", 5.0),
    "kg2a_p24_eps0080": Rung("p24/0.0080", "D", pf.ORANGE, 6.2),
    "kg2a_p32_eps0035": Rung("p32/0.0035", "+", "#773E79", 4.8),
    "kg2a_p32_eps0125": Rung("p32/0.0125", "v", "#773E79", 5.0),
}
DOMAINS = (
    ("exp5_fulfillment", "fulfillment_seed_7000", "Fulfillment", 2593,
     (100000, 240000, 500000, 1000000, 2500000, 5000000),
     (TAB, "kg2a_p16_eps028", "kg2a_p16_eps012", "kg2a_p24_eps0080", "kg2a_p32_eps0035")),
    ("exp5_3d", "bottleneck_3d_seed_5000", "3D Bottleneck", 15604,
     (230000, 460000, 1000000, 2500000), (TAB, "kg2a_p16_eps028", "kg2a_p32_eps0125")),
)
ENVS = {
    "smooth_3d_seed_5000": "Smooth 3D",
    "fulfillment_seed_7000": "Fulfillment",
    "adversarial_cliff_seed_9100": "Adversarial Cliff",
}
TRACKS = (
    ("regime_b2_track2a", "tabular_known_100pct_T", "o", pf.BLUE),
    ("regime_b2_track2b", "tabular_radius_100pct_T", "s", pf.ORANGE),
)
KAPPAS = (1.25, 1.50, 2.00)
PAGE = (6.37, 5.25)
TOP = (0.12, 2.46, 6.13, 2.67)
BOTTOM = (0.12, 0.12, 6.13, 2.18)
GRID = "#DCE3E7"
SLOPE = "Ref. slope -0.5"
GUIDE = dict(color="#748491", ls=(0, (3.5, 2.2)), lw=1.25)


def require(condition, message):
    if not condition:
        raise ValueError(message)


def verified_ledger(path):
    data = json.loads(path.read_text())
    require(data["smoke"] is False and data["all_verified"] is True and
            data["zero_slack_violations"] == data["undecided_checks"] == 0,
            f"{path}: expected a fully verified sweep")
    return data


def witness_pass(arm):
    witnesses = arm["post_seal_witnesses"]
    return all(witnesses[key]["passed"] is True for key in ("cost_contract", "transition_contract"))


def read_widths(root, directory, domain, n_states, prefixes, keys):
    path = root / directory / "exp5_sample_scaling.json"
    data = verified_ledger(path)
    require(data["all_witnesses_passed"] is True, f"{path}: witness failure")
    d = data["domains"][domain]
    seeds = set(map(str, d["logging_seeds"]))
    require(d["n_states"] == n_states and tuple(d["T_grid"]) == prefixes and
            set(d["configs"]) == set(keys) and len(seeds) == 2, f"{path}: unexpected design")
    widths, allowances = {}, {}
    for key in keys:
        config = d["configs"][key]
        if key != TAB:
            p, eps = RUNGS[key].label.split("/")
            params = config["planner_kwargs"]
            require((params["n_drift_landmarks"], params["eps_logit_inf"]) ==
                    (int(p[1:]), float(eps)), f"{path}: mislabeled rung {key}")
        streams = config["by_logging_seed"]
        require(set(streams) == seeds, f"{path}: missing logging stream for {key}")
        widths[key] = []
        for t in prefixes:
            summary = config["stream_means_by_T"][str(t)]["coarse_spql"]["summary"]
            cells = [stream["by_T"][str(t)] for stream in streams.values()]
            context = f"{path}: {key} at T={t}"
            require(all(cell["zero_slack_violations"] == cell["undecided_checks"] == 0
                        and (key == TAB or witness_pass(cell)) for cell in cells), context)
            stream_summaries = [cell["coarse_spql"]["summary"] for cell in cells]
            width = summary["mean_W"]
            require(width is not None and 4 <= width <= 320 and
                    isclose(width, mean(s["mean_W"] for s in stream_summaries)), context)
            widths[key].append(width)
            if t == prefixes[-1] and key != TAB:
                allowance = summary["mean_mis_kl_hi"]
                require(allowance is not None and 0 <= allowance <= 9 and
                        isclose(allowance, mean(s["mean_mis_kl_hi"] for s in stream_summaries)),
                        f"{context}: terminal allowance")
                allowances[key] = allowance
    return widths, allowances


class Calibration(NamedTuple):
    ratio: float
    passes: int
    fallbacks: int


def read_calibration(root):
    path = root / "exp7_all/exp7_nonoracle_calibration.json"
    data = verified_ledger(path)
    require(data["oracle_pass_count"] == 109824 and data["cal_frac"] == 0.2 and
            tuple(data["kappas"]) == KAPPAS and set(data["environments"]) == set(ENVS),
            f"{path}: unexpected calibration design or oracle count")
    points = {}
    for env in ENVS:
        streams = data["environments"][env]["logging_streams"]
        require(len(streams) == 4, f"{path}: expected four streams in {env}")
        for kappa in KAPPAS:
            for track, ref, _, _ in TRACKS:
                ratios, passes, fallbacks = [], 0, 0
                for seed, stream in streams.items():
                    arm = stream["calibrated_by_kappa"][f"kappa_{kappa}"][track]
                    baseline = stream["references"][ref]["coarse_spql"]["summary"]["mean_W"]
                    ratio = arm["W_ratio_coarse_vs_tabular_100pct_T"]
                    require(isclose(ratio, arm["coarse_spql"]["summary"]["mean_W"] / baseline,
                                    rel_tol=1e-12), f"{path}: ratio mismatch {env}/{seed}/{kappa}/{track}")
                    ratios.append(ratio)
                    passes += witness_pass(arm)
                    fallbacks += arm["cost_gof_fallback"] or arm["trans_gof_fallback"]
                point = Calibration(mean(ratios), passes, fallbacks)
                require(0 <= point.ratio <= 1.25 and passes in (0, 3, 4) and fallbacks in (0, 4),
                        f"{path}: unrepresentable calibration result {env}/{kappa}/{track}: {point}")
                points[env, kappa, track] = point
    return points


def width_style(key):
    rung = RUNGS[key]
    return dict(color=rung.color, marker=rung.marker, ms=rung.size, lw=1.05,
                # The open diamond keeps the nearly coincident p32 plus visible.
                mfc="none" if rung.marker == "D" else rung.color, mew=0.95)


def top_panel(fig, root, panels):
    axes, strip_labels = [], []
    for i, (directory, domain, name, n, prefixes, keys) in enumerate(DOMAINS):
        widths, allowances = read_widths(root, directory, domain, n, prefixes, keys)
        x = (0.47, 3.40)[i]
        ax = pf.axes_in(fig, x, 3.15, 2.80, 1.18)
        panels[ax] = TOP
        axes.append(ax)
        ax.set(xscale="log", yscale="log", ylim=(4, 320), xlim=(74000, 6850000))
        ax.set_xticks([100000, 500000, 1000000, 5000000], ["0.1M", "0.5M", "1M", "5M"])
        ticks = [5, 10, 25, 50, 100, 250]
        ax.set_yticks(ticks, [str(t) for t in ticks])
        ax.tick_params(axis="y", left=i == 0, labelleft=i == 0)
        ax.xaxis.set_minor_locator(NullLocator())
        ax.yaxis.set_minor_locator(NullLocator())
        ax.grid(axis="y", color=GRID, lw=0.55)
        ax.set_title(f"{name} (N = {n:,})", fontsize=9.5, pad=3)
        for key in keys:
            ax.plot(prefixes, widths[key], **width_style(key))
        # Draw above the tabular line so the guide survives near-coincidence in 3D.
        ax.plot(prefixes, [widths[TAB][0] * sqrt(prefixes[0] / t) for t in prefixes],
                **GUIDE, zorder=2.1)

        strip = pf.axes_in(fig, x, 2.65, 2.80, 0.30)
        panels[strip] = TOP
        strip.set(xlim=(0, 9), ylim=(0, 1), yticks=[], xticks=[0, 9])
        strip.spines["left"].set_visible(False)
        strip.spines["bottom"].set_position(("axes", 0.23))
        # Stagger close markers vertically while keeping exact cost coordinates.
        for key, allowance in allowances.items():
            level = 0.71 if key == "kg2a_p24_eps0080" else 0.38
            strip.plot(allowance, level, ls="none", **width_style(key))
        strip.set_xticks([3, 6], minor=True)
        strip.tick_params(axis="x", which="minor", direction="in", length=2)
        strip_labels.append(f"{prefixes[-1] / 1e6:g}M direct logit allowance (cost units)")
        strip.text(0.50, 0.02, strip_labels[-1], ha="center", va="top",
                   transform=strip.transAxes, fontsize=9.5)
        print(f"{name} T={prefixes[-1]}:")
        for key in keys:
            extra = f", allowance {allowances[key]:.6f}" if key in allowances else ""
            print(f"  {RUNGS[key].label}: width {widths[key][-1]:.6f}{extra}")

    title = "(a) Mean PQ width (cost units) by nested-prefix sample size"
    pf.panel_heading(axes[0], TOP, title)
    handles = [Line2D([], [], label=rung.label, **width_style(key)) for key, rung in RUNGS.items()]
    handles.insert(1, Line2D([], [], label=SLOPE, **GUIDE))
    pf.panel_key(axes[0], TOP, handles, 4)
    return [title, *(h.get_label() for h in handles), *(a.get_title() for a in axes),
            "0.1M", "0.5M", "1M", "5M", *map(str, ticks), *strip_labels, "0", "9"]


def track_symbol(marker, color, passes):
    return dict(marker=marker, color=color, mec=color, mfc=color, mfcalt="white",
                fillstyle={0: "none", 3: "left", 4: "full"}[passes],
                ms=7.1, mew=1.15, ls="none")


def bottom_panel(fig, root, panels):
    points = read_calibration(root)
    axes = []
    for i, (env, name) in enumerate(ENVS.items()):
        ax = pf.axes_in(fig, 0.91 + 1.84 * i, 0.56, 1.63, 1.05)
        panels[ax] = BOTTOM
        axes.append(ax)
        ax.set(xlim=(1.10, 2.15), ylim=(0, 1.25))
        ax.set_xticks(KAPPAS, [f"{k:.2f}" for k in KAPPAS])
        ax.set_yticks([0, 0.5, 1, 1.25], ["0", "0.50", "1.00", "1.25"])
        ax.tick_params(axis="y", labelleft=i == 0, left=i == 0)
        ax.grid(axis="y", color=GRID, lw=0.55)
        ax.axhline(1, color=pf.SLATE, lw=0.95, ls=(0, (4, 3)))
        ax.set_title(name, fontsize=9.5, pad=4)
        for kappa in KAPPAS:
            for offset, (track, _, marker, color) in zip((-0.046, 0.046), TRACKS):
                ratio, passes, fallbacks = points[env, kappa, track]
                x = kappa + offset
                ax.plot(x, ratio, **track_symbol(marker, color, passes))
                if fallbacks:
                    ax.plot(x, ratio, marker="x", color=color, ms=4.2, mew=1.0, ls="none")
                if passes == 3:
                    ax.annotate("3/4", (x, ratio), xytext=(0, 7), textcoords="offset points",
                                ha="center", va="bottom", color=color)
        print(f"{name}, 2A / 2B: " + ", ".join(
            f"{k:.2f} = " + " / ".join(f"{points[env, k, t].ratio:.6f}" for t, *_ in TRACKS)
            for k in KAPPAS))
    axes[0].set_ylabel("PQ width ratio\nvs. 100%-T tabular", labelpad=2)
    axes[1].set_xlabel("Safety multiplier κ", labelpad=2)
    title = "(b) Zero-oracle prefix-holdout calibration and safeguards"
    pf.panel_heading(axes[0], BOTTOM, title)
    handles = [Line2D([], [], label=label, **track_symbol(marker, color, 0))
               for label, (_, _, marker, color) in zip(("KG-Known", "KG-Radius"), TRACKS)]
    handles.extend(Line2D([], [], label=f"{n}/4 pass", **track_symbol("o", pf.INK, n))
                   for n in (4, 3, 0))
    handles.append(Line2D([], [], label="GoF fallback", ls="none", marker="x", ms=5, color=pf.INK))
    pf.panel_key(axes[0], BOTTOM, handles, 6)
    return [title, *ENVS.values(), "PQ width ratio", "vs. 100%-T tabular", "Safety multiplier κ",
            "0.50", "1.00", "1.25", "1.50", "2.00", "3/4", *(h.get_label() for h in handles)]


@mpl.rc_context(pf.PRINT_STYLE)
def build_figure_4(repo_root, out_dir):
    root = Path(repo_root) / "retained_evidence/or_r1_upgrades_v1"
    stem = "fig4_sample_size_and_calibration"
    fig = pf.print_figure(stem, *PAGE)
    panels = {}
    labels = top_panel(fig, root, panels) + bottom_panel(fig, root, panels)
    pf.verify_figure_geometry(fig, *PAGE, panel_boxes_in=panels)
    return pf.export_figure_assets(fig, out_dir, stem, *PAGE, 8.2, labels)


if __name__ == "__main__":
    directory = Path(__file__).resolve().parent
    build_figure_4(directory.parents[1], directory)
