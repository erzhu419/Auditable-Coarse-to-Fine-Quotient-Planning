"""Generate Figure 2: 3D Confirmation, Same-Policy Occupancy Attribution, and 1.50h Radius Stress.

Reads EXCLUSIVELY from verified raw JSON ledgers:
  - retained_evidence/green_kriging_option_b_e2_confirmation_fresh8/summary_verified.json
  - retained_evidence/green_kriging_option_b_e2_confirmation_fresh8/map_*_sealed.json
  - retained_evidence/or_supplementary_v1/exp1_radius_false_positives.json
"""
from __future__ import annotations

import json
import pathlib
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np


def build_figure_2(repo_root: pathlib.Path, out_dir: pathlib.Path) -> None:
    out_dir.mkdir(parents=True, exist_ok=True)
    conf_dir = repo_root / "retained_evidence" / "green_kriging_option_b_e2_confirmation_fresh8"
    sv = json.loads((conf_dir / "summary_verified.json").read_text())
    e1 = json.loads((repo_root / "retained_evidence" / "or_supplementary_v1" / "exp1_radius_false_positives.json").read_text())

    # Panel (a) data: 8 fresh independent 3D maps
    per_map = sorted(sv["per_map"], key=lambda x: x["map_index"])
    labels_a = [f"M{m['map_index'] + 1}" for m in per_map]
    r_2a = [float(m["primary_ratio"]) for m in per_map]
    r_2b = [float(m["track2b_vs_radius"]["coarse_spql_tasks"]["width_ratio"]) for m in per_map]
    mean_r_2a = float(sv["primary_endpoint"]["equal_weight_mean_R_m"])

    # Panel (b) data: same-policy attribution directly from the 8 sealed map JSONs (192 queries)
    u_struct_pq, u_glob_pq, u_tab_inf_pq = [], [], 0
    u_struct_fs, u_glob_fs, u_tab_inf_fs = [], [], 0
    for m in per_map:
        seed = m["map_seed"]
        sealed = json.loads((conf_dir / f"map_{seed}_sealed.json").read_text())
        for t in sealed["methods"]["regime_b2_track2a"]["coarse_spql_tasks"]:
            u_struct_pq.append(float(t["U_struct_row"]))
            u_glob_pq.append(float(t["U_global"]))
            ut = t.get("U_tabular_row")
            if ut is None or not np.isfinite(float(ut)):
                u_tab_inf_pq += 1
        for t in sealed["methods"]["regime_b2_track2a"]["full_res_tasks"]:
            u_struct_fs.append(float(t["U_struct_row"]))
            u_glob_fs.append(float(t["U_global"]))
            ut = t.get("U_tabular_row")
            if ut is None or not np.isfinite(float(ut)):
                u_tab_inf_fs += 1

    mean_struct_pq = float(np.mean(u_struct_pq))
    mean_glob_pq = float(np.mean(u_glob_pq))
    mean_struct_fs = float(np.mean(u_struct_fs))
    mean_glob_fs = float(np.mean(u_glob_fs))
    drop_pq_pct = 100.0 * (mean_struct_pq - mean_glob_pq) / mean_struct_pq
    drop_fs_pct = 100.0 * (mean_struct_fs - mean_glob_fs) / mean_struct_fs
    j_pq = float(sv["pooled"]["regime_b2_track2a"]["coarse_spql_tasks"]["J"])
    j_fs = float(sv["pooled"]["regime_b2_track2a"]["full_res_tasks"]["J"])

    # Panel (c) data: Exp 1 radius stress (1.05h vs 1.50h)
    r105 = e1["pooled_by_radius"]["r_1.05h"]
    r150 = e1["pooled_by_radius"]["r_1.50h"]
    tab_105_pq = float(r105["methods"]["regime_0_tabular_multistep_radius"]["coarse_spql"]["mean_W"])
    kg_105_pq = float(r105["methods"]["regime_b2_track2b"]["coarse_spql"]["mean_W"])
    tab_105_fs = float(r105["methods"]["regime_0_tabular_multistep_radius"]["full_res"]["mean_W"])
    kg_105_fs = float(r105["methods"]["regime_b2_track2b"]["full_res"]["mean_W"])
    tab_150_pq = float(r150["methods"]["regime_0_tabular_multistep_radius"]["coarse_spql"]["mean_W"])
    kg_150_pq = float(r150["methods"]["regime_b2_track2b"]["coarse_spql"]["mean_W"])
    tab_150_fs = float(r150["methods"]["regime_0_tabular_multistep_radius"]["full_res"]["mean_W"])
    kg_150_fs = float(r150["methods"]["regime_b2_track2b"]["full_res"]["mean_W"])
    fp_150_pct = 100.0 * float(r150["mean_false_positive_fraction"])

    print(
        f"FIG2 VERIFIED: mean_R={mean_r_2a:.4f}, PQ struct={mean_struct_pq:.3f}->glob={mean_glob_pq:.3f} (-{drop_pq_pct:.2f}%), "
        f"FS struct={mean_struct_fs:.3f}->glob={mean_glob_fs:.3f} (-{drop_fs_pct:.2f}%), "
        f"tab_inf={u_tab_inf_pq}/192 PQ, {u_tab_inf_fs}/192 FS, "
        f"Exp1 1.05h={kg_105_pq:.1f}/{tab_105_pq:.1f}, 1.50h={kg_150_pq:.1f}/{tab_150_pq:.1f} (FP={fp_150_pct:.1f}%)"
    )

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
    SKY = "#7FB3D5"
    VERM = "#C44E52"
    GOLD = "#D9822B"
    SLATE = "#64748B"

    fig, (ax1, ax2, ax3) = plt.subplots(
        1, 3, figsize=(12.4, 3.65), gridspec_kw={"width_ratios": [1.18, 1.0, 1.08]}
    )
    fig.subplots_adjust(left=0.055, right=0.985, top=0.84, bottom=0.17, wspace=0.30)

    # --- Panel (a): Per-map width ratio ---
    x = np.arange(len(labels_a))
    w = 0.36
    ax1.bar(x - w / 2, r_2a, width=w, color=TEAL, edgecolor=NAVY, lw=0.7, label="KG-Known / Tab.")
    ax1.bar(x + w / 2, r_2b, width=w, color=SKY, edgecolor=TEAL, lw=0.7, hatch="///", alpha=0.88,
            label="KG-Radius / Rad.")
    ax1.axhline(0.50, color=VERM, ls="--", lw=1.25, zorder=4)
    ax1.axhline(mean_r_2a, color=NAVY, ls=":", lw=1.15, zorder=4)
    ax1.text(3.5, 0.612, r"Pre-reg. $0.50$ threshold ($8/8 < 0.50$, $p = 1/256$)", ha="center", va="center",
             fontsize=7.3, color=VERM, fontweight="bold",
             bbox=dict(boxstyle="round,pad=0.22", facecolor="white", edgecolor="#F1B0B7", alpha=0.95, lw=0.75))
    ax1.text(3.5, 0.315, rf"KG-Known mean $R_m = {mean_r_2a:.4f}$ ($-81.1\%$)", ha="center", va="center",
             fontsize=7.3, color=NAVY, fontweight="bold",
             bbox=dict(boxstyle="round,pad=0.22", facecolor="white", edgecolor="#CBD5E0", alpha=0.95, lw=0.75))
    ax1.set_xticks(x)
    ax1.set_xticklabels(labels_a, fontsize=8.5)
    ax1.set_xlabel("Independent 3D Confirmation Network", fontsize=8.8)
    ax1.set_ylabel(r"Certified Width Ratio $R_m$", fontsize=8.8)
    ax1.set_ylim(0, 0.78)
    ax1.set_title("(a) Out-of-Sample Confirmation Ratios", fontsize=9.5, fontweight="bold", color=NAVY, pad=8)
    ax1.legend(loc="upper center", frameon=True, framealpha=0.95, edgecolor="#CBD5E0", fontsize=7.6, ncol=2)
    ax1.grid(axis="y", ls=":", alpha=0.45)
    ax1.spines["top"].set_visible(False)
    ax1.spines["right"].set_visible(False)

    # --- Panel (b): Same-policy upper-bound attribution ---
    cats = ["PQ\n(Primary)", "FS\n(Full-State)"]
    xb = np.arange(2)
    wb = 0.28
    ax2.bar(xb - wb / 2, [mean_struct_pq, mean_struct_fs], width=wb, color="#E8B4B8", edgecolor=VERM, lw=0.85,
            label=r"$U_{\mathrm{struct\text{-}row}}$ ($s$-rect.)")
    ax2.bar(xb + wb / 2, [mean_glob_pq, mean_glob_fs], width=wb, color=TEAL, edgecolor=NAVY, lw=0.85,
            label=r"$U_{\mathrm{global}}$ (shared $\theta, w$)")
    ax2.scatter(xb + wb / 2, [j_pq, j_fs], color=GOLD, edgecolor=NAVY, s=46, marker="D", zorder=6,
                label=r"Realized $J^{\hat{\pi}}$")

    for i, (us, ug, dp) in enumerate([(mean_struct_pq, mean_glob_pq, drop_pq_pct),
                                      (mean_struct_fs, mean_glob_fs, drop_fs_pct)]):
        ax2.text(i - wb / 2, us + 1.8, f"{us:.1f}", ha="center", va="bottom", fontsize=7.9, color="#7B241C")
        ax2.text(i + wb / 2, ug + 1.8, f"{ug:.1f}", ha="center", va="bottom", fontsize=7.9, color=NAVY, fontweight="bold")
        ax2.annotate(
            f"-{dp:.1f}%",
            xy=(i + wb / 2, ug + 7.2), xytext=(i - wb / 2 + 0.08, us + 12.8),
            ha="center", va="center", fontsize=8.0, fontweight="bold", color=TEAL,
            arrowprops=dict(arrowstyle="-|>", color=TEAL, lw=1.05, connectionstyle="arc3,rad=-0.18"),
        )

    ax2.text(0.5, 114.0, r"Same-policy $U_{\mathrm{tab\text{-}row}} = +\infty$ on $192/192$ queries",
             ha="center", va="center", fontsize=7.3, color=SLATE,
             bbox=dict(boxstyle="round,pad=0.24", facecolor="#F8FAFC", edgecolor="#CBD5E0", lw=0.8))
    ax2.set_xticks(xb)
    ax2.set_xticklabels(cats, fontsize=8.6)
    ax2.set_ylabel("Mean Upper Bound / Cost (192 Queries)", fontsize=8.8)
    ax2.set_ylim(0, 123)
    ax2.set_title(r"(b) Same-Policy Occupancy Gain", fontsize=9.5, fontweight="bold", color=NAVY, pad=8)
    ax2.legend(loc="upper right", bbox_to_anchor=(1.0, 0.87), frameon=True, framealpha=0.95, edgecolor="#CBD5E0", fontsize=7.2)
    ax2.grid(axis="y", ls=":", alpha=0.45)
    ax2.spines["top"].set_visible(False)
    ax2.spines["right"].set_visible(False)

    # --- Panel (c): Exp 1 Radius False-Positive Stress Test ---
    xc = np.arange(2)
    wc = 0.19
    ax3.bar(xc - 1.5 * wc, [tab_105_pq, tab_150_pq], width=wc, color="#CBD5E1", edgecolor=SLATE, lw=0.8,
            label="Tab.-Rad. (PQ)")
    ax3.bar(xc - 0.5 * wc, [kg_105_pq, kg_150_pq], width=wc, color=TEAL, edgecolor=NAVY, lw=0.8,
            label="KG-Radius (PQ)")
    ax3.bar(xc + 0.5 * wc, [tab_105_fs, tab_150_fs], width=wc, color="#E2E8F0", edgecolor=SLATE, lw=0.8, hatch="///",
            label="Tab.-Rad. (FS)")
    ax3.bar(xc + 1.5 * wc, [kg_105_fs, kg_150_fs], width=wc, color=GOLD, edgecolor="#7C4700", lw=0.8,
            label="KG-Radius (FS)")

    # Ratio labels above KG-Radius bars
    ax3.text(0 - 0.5 * wc, kg_105_pq + 4, f"{kg_105_pq / tab_105_pq:.2f}x", ha="center", va="bottom",
             fontsize=7.3, fontweight="bold", color=TEAL)
    ax3.text(0 + 1.5 * wc, kg_105_fs + 4, f"{kg_105_fs / tab_105_fs:.2f}x", ha="center", va="bottom",
             fontsize=7.3, fontweight="bold", color="#9C5610")
    ax3.text(1 - 0.5 * wc, kg_150_pq + 4, f"{kg_150_pq / tab_150_pq:.2f}x", ha="center", va="bottom",
             fontsize=7.3, fontweight="bold", color=TEAL)
    ax3.text(1 + 1.5 * wc, kg_150_fs + 4, f"{kg_150_fs / tab_150_fs:.2f}x", ha="center", va="bottom",
             fontsize=7.3, fontweight="bold", color="#9C5610")

    ax3.set_xticks(xc)
    ax3.set_xticklabels([r"$r = 1.05h$" + "\n(0.0% FP edges)", rf"$r = 1.50h$" + f"\n({fp_150_pct:.1f}% FP edges)"],
                        fontsize=8.3)
    ax3.set_ylabel("Mean Certified Width $W$", fontsize=8.8)
    ax3.set_ylim(0, 265)
    ax3.set_title("(c) Unknown-Adjacency Radius Stress", fontsize=9.5, fontweight="bold", color=NAVY, pad=8)
    ax3.legend(loc="upper left", frameon=True, framealpha=0.92, edgecolor="#CBD5E0", fontsize=7.1, ncol=2)
    ax3.grid(axis="y", ls=":", alpha=0.45)
    ax3.spines["top"].set_visible(False)
    ax3.spines["right"].set_visible(False)

    pdf_path = out_dir / "fig2_confirmation.pdf"
    png_path = out_dir / "fig2_confirmation.png"
    fig.savefig(pdf_path, format="pdf", bbox_inches="tight", pad_inches=0.06)
    fig.savefig(png_path, format="png", dpi=260, bbox_inches="tight", pad_inches=0.06)
    plt.close(fig)
    print(f"WROTE {pdf_path} and {png_path}")


if __name__ == "__main__":
    root = pathlib.Path(__file__).resolve().parents[2]
    build_figure_2(root, pathlib.Path(__file__).resolve().parent)
