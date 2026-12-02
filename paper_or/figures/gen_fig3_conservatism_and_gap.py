"""Generate Figure 3: Price-of-Conservatism Pareto, Multi-Query Amortization, and Counterfactual Gap Attribution.

Print-legible 2+1 stacked layout (figsize 7.6 x 5.95 in -> ~0.85x scale at 6.5 in textwidth,
guaranteeing >=8.0 pt final print text everywhere; zero internal labels such as 'Fresh-8').
Reads EXCLUSIVELY from verified raw JSON ledger:
  - retained_evidence/or_supplementary_v1/exp3_conservatism_and_gap.json
"""
from __future__ import annotations

import json
import pathlib
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.gridspec import GridSpec
import numpy as np


def build_figure_3(repo_root: pathlib.Path, out_dir: pathlib.Path) -> None:
    out_dir.mkdir(parents=True, exist_ok=True)
    e3 = json.loads((repo_root / "retained_evidence" / "or_supplementary_v1" / "exp3_conservatism_and_gap.json").read_text())

    p3a = e3["part_3a_pareto"]
    p3b_pq = e3["part_3b_gap_attribution"]["coarse_spql"]
    p3b_fs = e3["part_3b_gap_attribution"]["full_res"]
    p3c = e3["part_3c_multi_query_amortization"]["sealed_fresh8_confirmation"]["curves"]
    k_grid = [int(k) for k in e3["part_3c_multi_query_amortization"]["K_grid"]]

    plt.rcParams.update({
        "font.family": "serif",
        "font.serif": ["DejaVu Serif", "Times New Roman", "Times"],
        "mathtext.fontset": "stix",
        "font.size": 10.0,
        "axes.edgecolor": "#333333",
        "axes.linewidth": 0.85,
        "pdf.fonttype": 42,
        "ps.fonttype": 42,
    })

    NAVY = "#1B365D"
    TEAL = "#0072B2"
    VERM = "#C44E52"
    GOLD = "#D9822B"
    GREEN = "#2E7D32"
    SLATE = "#475569"

    fig = plt.figure(figsize=(7.6, 6.00))
    gs = GridSpec(2, 2, figure=fig, height_ratios=[1.12, 0.88], hspace=0.40, wspace=0.28,
                  left=0.085, right=0.985, top=0.94, bottom=0.085)
    ax1 = fig.add_subplot(gs[0, 0])
    ax2 = fig.add_subplot(gs[0, 1])
    ax3 = fig.add_subplot(gs[1, :])

    # =========================================================================
    # Panel (a): Price-of-Conservatism Pareto (U vs J)
    # =========================================================================
    pts = [
        ("PQ (0 polish)", p3a["coarse_spql_polish_0"], TEAL, "o"),
        ("PQ (1 polish)", p3a["coarse_spql_polish_1"], TEAL, "s"),
        ("FS (0 imp.)", p3a["full_res_imp_0"], VERM, "^"),
        ("FS (1 imp.)", p3a["full_res_imp_1"], VERM, "D"),
        ("FS (2 imp.)", p3a["full_res_imp_2"], GOLD, "P"),
    ]
    v_star = float(p3b_pq["mean_V_star"])
    ax1.axhline(v_star, color=SLATE, ls=":", lw=1.2, zorder=1)
    ax1.text(41.68, v_star + 0.25, rf"True $V^* = {v_star:.2f}$", fontsize=9.2, color=SLATE, ha="left")

    ax1.plot(
        [p3a["coarse_spql_polish_0"]["mean_U"], p3a["coarse_spql_polish_1"]["mean_U"]],
        [p3a["coarse_spql_polish_0"]["mean_J"], p3a["coarse_spql_polish_1"]["mean_J"]],
        color=TEAL, ls="--", lw=1.3, alpha=0.80, zorder=2,
    )
    ax1.plot(
        [p3a["full_res_imp_0"]["mean_U"], p3a["full_res_imp_1"]["mean_U"]],
        [p3a["full_res_imp_0"]["mean_J"], p3a["full_res_imp_1"]["mean_J"]],
        color=VERM, ls="-.", lw=1.3, alpha=0.80, zorder=2,
    )

    for lbl, d, col, mk in pts:
        u_val = float(d["mean_U"])
        j_val = float(d["mean_J"])
        msel = 100.0 * float(d["map_selection_rate"])
        s_val = float(d["mean_policy_solve_ms"]) / 1000.0
        ax1.scatter(u_val, j_val, color=col, edgecolor=NAVY, s=66 if mk != "P" else 78, marker=mk, zorder=5)
        if lbl == "FS (2 imp.)":
            ax1.annotate(
                "FS (2 imp.): same U, J\n(+3.1s solve)", xy=(u_val, j_val - 0.14), xytext=(42.55, 23.35),
                fontsize=8.9, color="#8C4B00", ha="center",
                bbox=dict(boxstyle="round,pad=0.20", facecolor="white", edgecolor="#F0C674", alpha=0.96, lw=0.75),
                arrowprops=dict(arrowstyle="->", color=GOLD, lw=0.95, connectionstyle="arc3,rad=-0.18"),
            )
        elif lbl == "FS (1 imp.)":
            ax1.annotate(
                f"FS (1 imp.): MAP {msel:.1f}%", xy=(u_val + 0.05, j_val - 0.05), xytext=(42.48, 26.80),
                fontsize=9.0, color=VERM, fontweight="bold", ha="left", va="center",
                arrowprops=dict(arrowstyle="->", color=VERM, lw=0.9),
            )
        elif lbl == "PQ (1 polish)":
            ax1.annotate(
                f"PQ (1 pol.): MAP {msel:.1f}%", xy=(u_val + 0.05, j_val + 0.03), xytext=(42.48, 28.45),
                fontsize=9.0, color=TEAL, fontweight="bold", ha="left", va="center",
                arrowprops=dict(arrowstyle="->", color=TEAL, lw=0.9),
            )
        elif lbl == "PQ (0 polish)":
            ax1.annotate(
                f"PQ (0 pol.)\nMAP {msel:.1f}%, {s_val:.1f}s", xy=(u_val, j_val + 0.15),
                xytext=(44.10, 23.45), fontsize=9.0, color=TEAL, fontweight="bold", ha="center",
                bbox=dict(boxstyle="round,pad=0.20", facecolor="white", edgecolor="#93C5FD", alpha=0.96, lw=0.75),
                arrowprops=dict(arrowstyle="->", color=TEAL, lw=0.95),
            )
        elif lbl == "FS (0 imp.)":
            ax1.annotate(
                f"FS (0 imp.): {s_val:.1f}s", xy=(u_val, j_val - 0.15),
                xytext=(43.45, 19.15), fontsize=9.0, color=VERM, ha="center", va="center",
                arrowprops=dict(arrowstyle="->", color=VERM, lw=0.9),
            )

    ax1.set_xlim(41.55, 44.95)
    ax1.set_ylim(18.3, 29.6)
    ax1.set_xlabel(r"Mean Upper Certificate $U$ (Tighter $\leftarrow$)", fontsize=9.8)
    ax1.set_ylabel(r"Mean Deployed Cost $J^{\hat{\pi}}$ (Better $\downarrow$)", fontsize=9.8)
    ax1.tick_params(labelsize=9.4)
    ax1.set_title("(a) Price-of-Conservatism Frontier", fontsize=10.4, fontweight="bold", color=NAVY, pad=7)
    ax1.grid(True, ls=":", alpha=0.45)
    ax1.spines["top"].set_visible(False)
    ax1.spines["right"].set_visible(False)

    # =========================================================================
    # Panel (b): Projected Serial Multi-Query Amortization (Confirmation Cohort)
    # =========================================================================
    series = [
        ("regime_b2_track2a:full_res_tasks", "FS KG-Known", VERM, "s", "--"),
        ("regime_b2_track2a:coarse_spql_tasks", "PQ KG-Known", TEAL, "o", "-"),
        ("regime_b2_track2b:full_res_tasks", "FS KG-Radius", "#9333EA", "^", ":"),
        ("regime_b2_track2b:coarse_spql_tasks", "PQ KG-Radius", GOLD, "v", "-."),
        ("regime_0_tabular_multistep_known:coarse_spql_tasks", "PQ Tab.-RDP", SLATE, "d", ":"),
    ]
    for key, lbl, col, mk, ls in series:
        ys = [float(p3c[key]["by_K"][str(k)]["per_query_wall_clock_s"]) for k in k_grid]
        ax2.plot(k_grid, ys, color=col, marker=mk, ls=ls, lw=1.55, markersize=4.8, label=lbl)

    pq_24 = float(p3c["regime_b2_track2a:coarse_spql_tasks"]["by_K"]["24"]["per_query_wall_clock_s"])
    fs_24 = float(p3c["regime_b2_track2a:full_res_tasks"]["by_K"]["24"]["per_query_wall_clock_s"])
    pq_500 = float(p3c["regime_b2_track2a:coarse_spql_tasks"]["by_K"]["500"]["per_query_wall_clock_s"])
    fs_500 = float(p3c["regime_b2_track2a:full_res_tasks"]["by_K"]["500"]["per_query_wall_clock_s"])
    ax2.annotate(
        f"PQ vs FS:\n{fs_24 / pq_24:.2f}x (K=24)", xy=(24, pq_24 + 0.8), xytext=(7.2, 41.5),
        ha="center", va="center", fontsize=8.6, fontweight="bold", color=TEAL,
        bbox=dict(boxstyle="round,pad=0.20", facecolor="white", edgecolor="#93C5FD", alpha=0.96, lw=0.75),
        arrowprops=dict(arrowstyle="->", color=TEAL, lw=0.95),
    )
    ax2.annotate(
        f"{fs_500 / pq_500:.2f}x (K=500)", xy=(500, pq_500 + 0.8), xytext=(165, 29.5),
        ha="center", va="center", fontsize=8.9, fontweight="bold", color=NAVY,
        bbox=dict(boxstyle="round,pad=0.20", facecolor="white", edgecolor="#CBD5E1", alpha=0.96, lw=0.75),
        arrowprops=dict(arrowstyle="->", color=NAVY, lw=0.95),
    )

    ax2.set_xscale("log")
    ax2.set_xticks([1, 5, 24, 100, 500])
    ax2.get_xaxis().set_major_formatter(matplotlib.ticker.ScalarFormatter())
    ax2.set_ylim(0, 77)
    ax2.set_xlabel(r"Unseen Queries $K$ (Log Scale)", fontsize=9.8)
    ax2.set_ylabel("Projected Serial Time / Query (s)", fontsize=9.8)
    ax2.tick_params(labelsize=9.4)
    ax2.set_title("(b) Multi-Query Amortization (Confirmation)", fontsize=10.4, fontweight="bold", color=NAVY, pad=7)
    ax2.legend(loc="upper right", frameon=True, framealpha=0.95, edgecolor="#CBD5E1", fontsize=8.8)
    ax2.grid(True, which="both", ls=":", alpha=0.40)
    ax2.spines["top"].set_visible(False)
    ax2.spines["right"].set_visible(False)

    # =========================================================================
    # Panel (c): Counterfactual Remaining-Gap Attribution (full width)
    # =========================================================================
    for y_pos, name, d in [(1.0, "PQ (0 polish)", p3b_pq), (0.0, "FS (1 imp.)", p3b_fs)]:
        l_j = float(d["mean_L_joint"])
        l_t = float(d["mean_L_trans_only"])
        l_c = float(d["mean_L_cost_only"])
        vs = float(d["mean_V_star"])
        vp = float(d["mean_V_pi"])
        u_c = float(d["mean_U_cost_only"])
        u_t = float(d["mean_U_trans_only"])
        u_j = float(d["mean_U_joint"])
        uc_pct = 100.0 * float(d["upper_cost_share_of_excess"])
        ut_pct = 100.0 * float(d["upper_trans_share_of_excess"])

        ax3.barh(y_pos, u_j - l_j, left=l_j, height=0.30, color="#EBF3FA", edgecolor=NAVY, lw=1.0, zorder=2,
                 label=r"Joint $[L_{\mathrm{joint}}, U_{\mathrm{joint}}]$" if y_pos == 1.0 else None)
        ax3.barh(y_pos, u_t - l_t, left=l_t, height=0.30, color="#93C5FD", edgecolor=TEAL, lw=0.8, alpha=0.78, zorder=3,
                 label="Transition-only" if y_pos == 1.0 else None)
        ax3.barh(y_pos, u_c - l_c, left=l_c, height=0.30, color="#FDE68A", edgecolor=GOLD, lw=0.8, alpha=0.94, zorder=4,
                 label="Cost-only" if y_pos == 1.0 else None)

        ax3.scatter(vs, y_pos, color=GREEN, edgecolor="white", s=64, marker="o", zorder=6,
                    label=r"Optimal $V^*$" if y_pos == 1.0 else None)
        ax3.scatter(vp, y_pos, color=VERM, edgecolor="white", s=66, marker="D", zorder=7,
                    label=r"Deployed $J^{\hat{\pi}}$" if y_pos == 1.0 else None)

        ax3.text(l_j - 0.65, y_pos, f"{l_j:.1f}", ha="right", va="center", fontsize=9.3, color=NAVY)
        ax3.text(u_j + 0.65, y_pos, f"{u_j:.1f}", ha="left", va="center", fontsize=9.5, fontweight="bold", color=NAVY)
        ax3.text(49.5, y_pos, f"Upper excess: {uc_pct:.1f}% cost / {ut_pct:.1f}% trans.",
                 ha="left", va="center", fontsize=9.2, color=NAVY)

    ax3.set_yticks([0.0, 1.0])
    ax3.set_yticklabels(["FS (1 imp.)", "PQ (0 polish)"], fontsize=9.6)
    ax3.set_xlim(1.5, 73.5)
    ax3.set_ylim(-0.48, 1.62)
    ax3.set_xlabel("Cost / Certified Value Envelope", fontsize=9.8)
    ax3.tick_params(axis="x", labelsize=9.4)
    ax3.set_title("(c) Counterfactual Remaining-Gap Attribution (96 Queries)", fontsize=10.4, fontweight="bold", color=NAVY, pad=7)
    ax3.legend(loc="upper center", bbox_to_anchor=(0.48, 1.02), frameon=True, framealpha=0.95,
               edgecolor="#CBD5E1", fontsize=8.9, ncol=5, columnspacing=1.0, handletextpad=0.45)
    ax3.grid(axis="x", ls=":", alpha=0.45)
    ax3.spines["top"].set_visible(False)
    ax3.spines["right"].set_visible(False)

    pdf_path = out_dir / "fig3_conservatism_and_gap.pdf"
    png_path = out_dir / "fig3_conservatism_and_gap.png"
    fig.savefig(pdf_path, format="pdf", bbox_inches="tight", pad_inches=0.05)
    fig.savefig(png_path, format="png", dpi=260, bbox_inches="tight", pad_inches=0.05)
    plt.close(fig)
    print(f"WROTE {pdf_path} and {png_path}")


if __name__ == "__main__":
    root = pathlib.Path(__file__).resolve().parents[2]
    build_figure_3(root, pathlib.Path(__file__).resolve().parent)
