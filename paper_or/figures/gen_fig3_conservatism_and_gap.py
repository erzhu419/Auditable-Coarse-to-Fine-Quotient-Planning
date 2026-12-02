"""Generate Figure 3: Price-of-Conservatism Pareto, Counterfactual Gap Attribution, and Amortization.

Reads EXCLUSIVELY from verified raw JSON ledger:
  - retained_evidence/or_supplementary_v1/exp3_conservatism_and_gap.json
"""
from __future__ import annotations

import json
import pathlib
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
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
        "font.size": 9.0,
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
    SLATE = "#64748B"

    fig, (ax1, ax2, ax3) = plt.subplots(
        1, 3, figsize=(12.6, 3.70), gridspec_kw={"width_ratios": [1.05, 1.15, 1.05]}
    )
    fig.subplots_adjust(left=0.055, right=0.985, top=0.84, bottom=0.17, wspace=0.31)

    # --- Panel (a): Price-of-Conservatism Pareto (U vs J) ---
    pts = [
        ("PQ (0 polish)", p3a["coarse_spql_polish_0"], TEAL, "o", (-4, 10)),
        ("PQ (1 polish)", p3a["coarse_spql_polish_1"], TEAL, "s", (6, 8)),
        ("FS (0 imp.)", p3a["full_res_imp_0"], VERM, "^", (-2, -16)),
        ("FS (1 imp.)", p3a["full_res_imp_1"], VERM, "D", (8, -14)),
        ("FS (2 imp.)", p3a["full_res_imp_2"], GOLD, "P", (8, -28)),
    ]
    v_star = float(p3b_pq["mean_V_star"])
    ax1.axhline(v_star, color=SLATE, ls=":", lw=1.1, zorder=1)
    ax1.text(41.68, v_star + 0.22, rf"True $V^* = {v_star:.2f}$", fontsize=7.6, color=SLATE, ha="left")

    # Connecting arrows showing 0 -> 1 refinement jump
    ax1.plot(
        [p3a["coarse_spql_polish_0"]["mean_U"], p3a["coarse_spql_polish_1"]["mean_U"]],
        [p3a["coarse_spql_polish_0"]["mean_J"], p3a["coarse_spql_polish_1"]["mean_J"]],
        color=TEAL, ls="--", lw=1.15, alpha=0.75, zorder=2,
    )
    ax1.plot(
        [p3a["full_res_imp_0"]["mean_U"], p3a["full_res_imp_1"]["mean_U"]],
        [p3a["full_res_imp_0"]["mean_J"], p3a["full_res_imp_1"]["mean_J"]],
        color=VERM, ls="-.", lw=1.15, alpha=0.75, zorder=2,
    )

    for lbl, d, col, mk, (dx, dy) in pts:
        u_val = float(d["mean_U"])
        j_val = float(d["mean_J"])
        msel = 100.0 * float(d["map_selection_rate"])
        s_val = float(d["mean_policy_solve_ms"]) / 1000.0
        ax1.scatter(u_val, j_val, color=col, edgecolor=NAVY, s=62 if mk != "P" else 74, marker=mk, zorder=5)
        if lbl == "FS (2 imp.)":
            txt = "FS (2 imp.): identical U, J\n(+3.1s solve)"
            ax1.annotate(txt, xy=(u_val, j_val - 0.12), xytext=(42.45, 24.35),
                         fontsize=7.1, color="#8C4B00", ha="center",
                         bbox=dict(boxstyle="round,pad=0.20", facecolor="white", edgecolor="#F0C674", alpha=0.95, lw=0.7),
                         arrowprops=dict(arrowstyle="->", color=GOLD, lw=0.9, connectionstyle="arc3,rad=-0.15"))
        elif lbl == "FS (1 imp.)":
            ax1.annotate(f"FS (1 imp.): MAP {msel:.1f}%", xy=(u_val + 0.05, j_val), xytext=(42.72, 26.85),
                         fontsize=7.3, color=VERM, fontweight="bold", ha="left", va="center",
                         arrowprops=dict(arrowstyle="->", color=VERM, lw=0.85))
        elif lbl == "PQ (1 polish)":
            ax1.annotate(f"PQ (1 polish): MAP {msel:.1f}%", xy=(u_val + 0.05, j_val), xytext=(42.72, 28.25),
                         fontsize=7.3, color=TEAL, fontweight="bold", ha="left", va="center",
                         arrowprops=dict(arrowstyle="->", color=TEAL, lw=0.85))
        elif lbl == "PQ (0 polish)":
            ax1.annotate(f"PQ (0 polish)\nMAP {msel:.1f}%, {s_val:.1f}s", xy=(u_val, j_val + 0.12),
                         xytext=(44.08, 23.35), fontsize=7.3, color=TEAL, fontweight="bold", ha="center",
                         bbox=dict(boxstyle="round,pad=0.20", facecolor="white", edgecolor="#93C5FD", alpha=0.95, lw=0.7),
                         arrowprops=dict(arrowstyle="->", color=TEAL, lw=0.9))
        elif lbl == "FS (0 imp.)":
            ax1.annotate(f"FS (0 imp.): MAP {msel:.1f}%, {s_val:.1f}s", xy=(u_val, j_val - 0.12),
                         xytext=(43.25, 19.05), fontsize=7.1, color=VERM, ha="center", va="center",
                         arrowprops=dict(arrowstyle="->", color=VERM, lw=0.85))

    ax1.set_xlim(41.55, 44.88)
    ax1.set_ylim(18.4, 29.4)
    ax1.set_xlabel(r"Mean Upper Certificate $U$ (Tighter $\leftarrow$)", fontsize=8.8)
    ax1.set_ylabel(r"Mean Deployed Cost $J^{\hat{\pi}}$ (Better $\downarrow$)", fontsize=8.8)
    ax1.set_title("(a) Price-of-Conservatism Frontier", fontsize=9.5, fontweight="bold", color=NAVY, pad=8)
    ax1.grid(True, ls=":", alpha=0.45)
    ax1.spines["top"].set_visible(False)
    ax1.spines["right"].set_visible(False)

    # --- Panel (b): Counterfactual Remaining-Gap Attribution ---
    # Two rows: PQ (top, y=1.0) and FS (bottom, y=0.0)
    for y_pos, name, d in [(1.0, "PQ\n(Primary)", p3b_pq), (0.0, "FS\n(1 imp.)", p3b_fs)]:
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

        # Background joint span [L_joint, U_joint]
        ax2.barh(y_pos, u_j - l_j, left=l_j, height=0.22, color="#EBF3FA", edgecolor=NAVY, lw=0.9, zorder=2,
                 label=r"Joint $[L_{\mathrm{joint}}, U_{\mathrm{joint}}]$" if y_pos == 1.0 else None)
        # Transition-only span [L_trans, U_trans]
        ax2.barh(y_pos, u_t - l_t, left=l_t, height=0.22, color="#93C5FD", edgecolor=TEAL, lw=0.7, alpha=0.75, zorder=3,
                 label="Transition-only uncertainty" if y_pos == 1.0 else None)
        # Cost-only span [L_cost, U_cost]
        ax2.barh(y_pos, u_c - l_c, left=l_c, height=0.22, color="#FDE68A", edgecolor=GOLD, lw=0.7, alpha=0.92, zorder=4,
                 label="Cost-only uncertainty" if y_pos == 1.0 else None)

        # Markers for V* and J^pi
        ax2.scatter(vs, y_pos, color=GREEN, edgecolor="white", s=54, marker="o", zorder=6,
                    label=r"Optimal $V^*$" if y_pos == 1.0 else None)
        ax2.scatter(vp, y_pos, color=VERM, edgecolor="white", s=56, marker="D", zorder=7,
                    label=r"Deployed $J^{\hat{\pi}}$" if y_pos == 1.0 else None)

        # Crisp endpoint & share labels
        ax2.text(l_j, y_pos + 0.17, f"{l_j:.1f}", ha="center", va="bottom", fontsize=7.3, color=NAVY)
        ax2.text(u_j + 0.6, y_pos, f"{u_j:.1f}", ha="left", va="center", fontsize=7.7, fontweight="bold", color=NAVY)
        ax2.text(29.5, y_pos - 0.25, f"Upper excess: {uc_pct:.1f}% cost / {ut_pct:.1f}% trans.",
                 ha="center", va="top", fontsize=7.2, color=NAVY)

    ax2.set_yticks([0.0, 1.0])
    ax2.set_yticklabels(["FS\n(1 imp.)", "PQ\n(Primary)"], fontsize=8.5)
    ax2.set_xlim(2.0, 50.5)
    ax2.set_ylim(-0.52, 1.72)
    ax2.set_xlabel("Cost / Certified Value Envelope", fontsize=8.8)
    ax2.set_title("(b) Counterfactual Gap Attribution", fontsize=9.5, fontweight="bold", color=NAVY, pad=8)
    ax2.legend(loc="upper center", bbox_to_anchor=(0.50, 1.01), frameon=True, framealpha=0.94,
               edgecolor="#CBD5E0", fontsize=6.7, ncol=2)
    ax2.grid(axis="x", ls=":", alpha=0.45)
    ax2.spines["top"].set_visible(False)
    ax2.spines["right"].set_visible(False)

    # --- Panel (c): Projected Serial Multi-Query Amortization ---
    series = [
        ("regime_b2_track2a:full_res_tasks", "FS KG-Known", VERM, "s", "--"),
        ("regime_b2_track2a:coarse_spql_tasks", "PQ KG-Known", TEAL, "o", "-"),
        ("regime_b2_track2b:full_res_tasks", "FS KG-Radius", "#A855F7", "^", ":"),
        ("regime_b2_track2b:coarse_spql_tasks", "PQ KG-Radius", GOLD, "v", "-."),
        ("regime_0_tabular_multistep_known:coarse_spql_tasks", "PQ Tab.-RDP", SLATE, "d", ":"),
    ]
    for key, lbl, col, mk, ls in series:
        ys = [float(p3c[key]["by_K"][str(k)]["per_query_wall_clock_s"]) for k in k_grid]
        ax3.plot(k_grid, ys, color=col, marker=mk, ls=ls, lw=1.45, markersize=4.3, label=lbl)

    # Annotate speedup at K=24 and K=500 for PQ vs FS KG-Known
    pq_24 = float(p3c["regime_b2_track2a:coarse_spql_tasks"]["by_K"]["24"]["per_query_wall_clock_s"])
    fs_24 = float(p3c["regime_b2_track2a:full_res_tasks"]["by_K"]["24"]["per_query_wall_clock_s"])
    pq_500 = float(p3c["regime_b2_track2a:coarse_spql_tasks"]["by_K"]["500"]["per_query_wall_clock_s"])
    fs_500 = float(p3c["regime_b2_track2a:full_res_tasks"]["by_K"]["500"]["per_query_wall_clock_s"])
    ax3.annotate(
        f"PQ vs FS:\n{fs_24 / pq_24:.2f}x (K=24)", xy=(24, pq_24 + 0.6), xytext=(15, 37.5),
        ha="center", va="center", fontsize=7.1, fontweight="bold", color=TEAL,
        bbox=dict(boxstyle="round,pad=0.20", facecolor="white", edgecolor="#93C5FD", alpha=0.95, lw=0.7),
        arrowprops=dict(arrowstyle="->", color=TEAL, lw=0.9),
    )
    ax3.annotate(
        f"{fs_500 / pq_500:.2f}x (K=500)", xy=(500, pq_500 + 0.6), xytext=(220, 31.5),
        ha="center", va="center", fontsize=7.1, fontweight="bold", color=NAVY,
        bbox=dict(boxstyle="round,pad=0.20", facecolor="white", edgecolor="#CBD5E0", alpha=0.95, lw=0.7),
        arrowprops=dict(arrowstyle="->", color=NAVY, lw=0.9),
    )

    ax3.set_xscale("log")
    ax3.set_xticks([1, 5, 24, 100, 500])
    ax3.get_xaxis().set_major_formatter(matplotlib.ticker.ScalarFormatter())
    ax3.set_ylim(0, 76)
    ax3.set_xlabel(r"Number of Unseen Queries $K$ (Log Scale)", fontsize=8.8)
    ax3.set_ylabel("Projected Serial Time / Query (s)", fontsize=8.8)
    ax3.set_title("(c) Multi-Query Amortization (Fresh-8)", fontsize=9.5, fontweight="bold", color=NAVY, pad=8)
    ax3.legend(loc="upper right", frameon=True, framealpha=0.92, edgecolor="#CBD5E0", fontsize=7.0)
    ax3.grid(True, which="both", ls=":", alpha=0.40)
    ax3.spines["top"].set_visible(False)
    ax3.spines["right"].set_visible(False)

    pdf_path = out_dir / "fig3_conservatism_and_gap.pdf"
    png_path = out_dir / "fig3_conservatism_and_gap.png"
    fig.savefig(pdf_path, format="pdf", bbox_inches="tight", pad_inches=0.06)
    fig.savefig(png_path, format="png", dpi=260, bbox_inches="tight", pad_inches=0.06)
    plt.close(fig)
    print(f"WROTE {pdf_path} and {png_path}")


if __name__ == "__main__":
    root = pathlib.Path(__file__).resolve().parents[2]
    build_figure_3(root, pathlib.Path(__file__).resolve().parent)
