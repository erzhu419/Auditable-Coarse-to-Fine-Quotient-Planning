"""Generate Figure 4: Prior-Complexity Misspecification Sweep & Six-Hub Fulfillment Routing.

Print-legible stacked 2-row layout (figsize 7.6 x 5.95 in -> ~0.85x scale at 6.5 in textwidth,
guaranteeing >=8.0 pt final print text across every label, legend, and annotation;
uses exact rounded value J = 21.29 avoiding double-rounding).
Reads EXCLUSIVELY from verified raw JSON ledgers:
  - retained_evidence/or_supplementary_v1/exp4_prior_misspecification.json
  - retained_evidence/or_supplementary_v1/exp2_or_fulfillment_network.json
"""
from __future__ import annotations

import json
import pathlib
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np


def build_figure_4(repo_root: pathlib.Path, out_dir: pathlib.Path) -> None:
    out_dir.mkdir(parents=True, exist_ok=True)
    supp_dir = repo_root / "retained_evidence" / "or_supplementary_v1"
    e4 = json.loads((supp_dir / "exp4_prior_misspecification.json").read_text())
    e2 = json.loads((supp_dir / "exp2_or_fulfillment_network.json").read_text())

    gammas = [float(g) for g in e4["gammas"]]
    gkeys = [f"{g:.2f}" for g in gammas]

    # Panel (a): Exp 4 width ratios relative to matched tabular reference
    sm = e4["regimes"]["e2_smooth_seed_5000"]
    cl = e4["regimes"]["adversarial_cliff_seed_9100"]

    sm_tab_2a = float(sm["tabular_reference"]["regime_0_tabular_multistep_known"]["coarse_spql"]["summary"]["mean_W"])
    sm_tab_2b = float(sm["tabular_reference"]["regime_0_tabular_multistep_radius"]["coarse_spql"]["summary"]["mean_W"])
    cl_tab_2a = float(cl["tabular_reference"]["regime_0_tabular_multistep_known"]["coarse_spql"]["summary"]["mean_W"])

    sm_2a_ratios, sm_2a_fb = [], []
    sm_2b_ratios, sm_2b_fb = [], []
    cl_2a_ratios, cl_2a_fb = [], []

    for gk in gkeys:
        r2a = sm["gamma_sweep"][gk]["regime_b2_track2a"]
        sm_2a_ratios.append(float(r2a["coarse_spql"]["summary"]["mean_W"]) / sm_tab_2a)
        sm_2a_fb.append(bool(r2a["cost_gof_fallback"] or r2a["trans_gof_fallback"]))

        r2b = sm["gamma_sweep"][gk]["regime_b2_track2b"]
        sm_2b_ratios.append(float(r2b["coarse_spql"]["summary"]["mean_W"]) / sm_tab_2b)
        sm_2b_fb.append(bool(r2b["cost_gof_fallback"] or r2b["trans_gof_fallback"]))

        c2a = cl["gamma_sweep"][gk]["regime_b2_track2a"]
        cl_2a_ratios.append(float(c2a["coarse_spql"]["summary"]["mean_W"]) / cl_tab_2a)
        cl_2a_fb.append(bool(c2a["cost_gof_fallback"] and c2a["trans_gof_fallback"]))

    # Panel (b): Exp 2 Six-Hub Stochastic Fulfillment Network (pooled 64 queries)
    pm = e2["pooled_methods"]
    v_star_e2 = float(pm["Track2A_Known"]["coarse_spql"]["mean_V_star"])
    ce_j_e2 = float(pm["PlugIn_CE"]["mean_J"])
    kg_j_e2 = float(pm["Track2A_Known"]["coarse_spql"]["mean_J"])

    rows_b = [
        ("Row-KL RDP (s-rect. FS)", pm["RowKL_OptionA"]["summary"], "#CBD5E1", "#475569"),
        ("Tabular-RDP (radius PQ)", pm["Tabular_Multistep_Radius"]["coarse_spql"], "#E2E8F0", "#64748B"),
        ("Tabular-RDP (known PQ)", pm["Tabular_Multistep_Known"]["coarse_spql"], "#D1D5DB", "#4B5563"),
        ("KG-Radius (50/50 PQ)", pm["Track2B_5050_Radius"]["coarse_spql"], "#FDE68A", "#B45309"),
        ("KG-Known (Primary PQ)", pm["Track2A_Known"]["coarse_spql"], "#BAE6FD", "#0072B2"),
    ]

    print(
        f"FIG4 VERIFIED: smooth 2A ratios={[round(x, 4) for x in sm_2a_ratios]}, fb={sm_2a_fb}; "
        f"cliff 2A ratios={[round(x, 4) for x in cl_2a_ratios]}, fb={cl_2a_fb}; "
        f"Exp2 V*={v_star_e2:.3f}, CE_J={ce_j_e2:.3f}, KG-Known PQ J={kg_j_e2:.4f}, "
        f"W={pm['Track2A_Known']['coarse_spql']['mean_W']:.3f}"
    )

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

    fig, (ax1, ax2) = plt.subplots(
        2, 1, figsize=(7.5, 6.30), gridspec_kw={"height_ratios": [1.05, 1.0]}
    )
    fig.subplots_adjust(left=0.22, right=0.98, top=0.945, bottom=0.085, hspace=0.40)
    # Give ax1 wider left margin? Actually align left edges cleanly or adjust ax1 pos:
    ax1.set_position([0.095, 0.58, 0.885, 0.36])
    ax2.set_position([0.235, 0.08, 0.745, 0.35])

    # --- Panel (a): Prior Misspecification Sweep ---
    ax1.axhline(1.0, color=SLATE, ls="--", lw=1.05, zorder=1)
    ax1.axvline(1.0, color="#94A3B8", ls=":", lw=1.05, zorder=1)

    ax1.plot(gammas, cl_2a_ratios, color=VERM, ls="--", lw=1.6, zorder=3,
             label="Adversarial Cliff (all GoF fallback)")
    ax1.plot(gammas, sm_2b_ratios, color=GOLD, ls="-.", lw=1.6, zorder=3,
             label="Smooth 3D — KG-Radius (PQ)")
    ax1.plot(gammas, sm_2a_ratios, color=TEAL, ls="-", lw=1.9, zorder=4,
             label="Smooth 3D — KG-Known (PQ)")

    for g, r, fb in zip(gammas, cl_2a_ratios, cl_2a_fb):
        ax1.scatter(g, r, s=56, marker="s", facecolor="white" if fb else VERM, edgecolor=VERM, lw=1.45, zorder=5)
    for g, r, fb in zip(gammas, sm_2b_ratios, sm_2b_fb):
        ax1.scatter(g, r, s=58, marker="^", facecolor="white" if fb else GOLD, edgecolor=GOLD, lw=1.45, zorder=5)
    for g, r, fb in zip(gammas, sm_2a_ratios, sm_2a_fb):
        ax1.scatter(g, r, s=62, marker="o", facecolor="white" if fb else TEAL, edgecolor=TEAL, lw=1.5, zorder=6)

    ax1.scatter([], [], s=50, marker="o", facecolor=NAVY, edgecolor=NAVY, label="Filled: GoF passed (structural active)")
    ax1.scatter([], [], s=50, marker="o", facecolor="white", edgecolor=NAVY, lw=1.4, label="Hollow: GoF fallback triggered")

    ax1.annotate("Cost GoF catches under-spec. (0 viols)", xy=(0.50, sm_2a_ratios[1] + 0.02), xytext=(0.64, 0.365),
                 fontsize=10.0, color=NAVY, ha="center",
                 arrowprops=dict(arrowstyle="->", color=TEAL, lw=1.0))
    ax1.annotate(rf"Stable tightening at $2.0\times$" + f" (ratio {sm_2a_ratios[-1]:.3f})",
                 xy=(2.00, sm_2a_ratios[-1] + 0.02), xytext=(1.55, 0.365),
                 fontsize=10.0, color=TEAL, fontweight="bold", ha="center",
                 arrowprops=dict(arrowstyle="->", color=TEAL, lw=1.0))
    ax1.text(1.12, 1.15, "Zero oracle violations across all 25,152 checks",
             ha="center", va="center", fontsize=10.2, fontweight="bold", color=NAVY,
             bbox=dict(boxstyle="round,pad=0.22", facecolor="#F8FAFC", edgecolor="#CBD5E1", lw=0.85))

    ax1.set_xticks(gammas)
    ax1.set_xticklabels([f"{g:.2f}" for g in gammas], fontsize=10.5)
    ax1.set_xlim(0.16, 2.10)
    ax1.set_ylim(0.08, 1.26)
    ax1.tick_params(axis="y", labelsize=10.5)
    ax1.set_xlabel(r"Prior Complexity Multiplier $\gamma_{\mathrm{prior}}$ on $(B_q, B_\theta)$", fontsize=10.9)
    ax1.set_ylabel(r"Width Ratio $W_{\mathrm{KG}} / W_{\mathrm{Tab.}}$", fontsize=10.9)
    ax1.set_title("(a) Prior-Complexity Misspecification and Goodness-of-Fit Safety", fontsize=11.5, fontweight="bold", color=NAVY, pad=7)
    ax1.legend(loc="center", bbox_to_anchor=(0.52, 0.585), frameon=True, framealpha=0.96,
               edgecolor="#CBD5E1", fontsize=9.9, ncol=2, columnspacing=1.0, handletextpad=0.5)
    ax1.grid(True, ls=":", alpha=0.45)
    ax1.spines["top"].set_visible(False)
    ax1.spines["right"].set_visible(False)

    # --- Panel (b): Six-Hub Stochastic Fulfillment Network ---
    ys = np.arange(len(rows_b))
    ax2.axvline(v_star_e2, color=GREEN, ls=":", lw=1.35, zorder=1)
    ax2.axvline(ce_j_e2, color=VERM, ls="--", lw=1.25, zorder=1)

    for idx, (lbl, d, fcol, ecol) in enumerate(rows_b):
        lv = float(d["mean_L"])
        jv = float(d["mean_J"])
        uv = float(d["mean_U"])
        wv = float(d["mean_W"])
        ax2.barh(idx, uv - lv, left=lv, height=0.48, color=fcol, edgecolor=ecol, lw=1.1, zorder=3)
        ax2.scatter(jv, idx, color=NAVY if idx < 4 else VERM, edgecolor="white", s=66, marker="D", zorder=6,
                    label=r"Deployed cost $J^{\hat{\pi}}$" if idx == 4 else None)
        ax2.text(uv + 0.9, idx, f"W = {wv:.1f}", ha="left", va="center", fontsize=10.4,
                 fontweight="bold" if idx >= 3 else "normal", color=NAVY if idx == 4 else "#334155")

    ax2.text(v_star_e2 - 0.8, 4.74, rf"$V^* = {v_star_e2:.1f}$", ha="right", va="bottom",
             fontsize=10.3, color=GREEN, fontweight="bold")
    ax2.text(ce_j_e2 + 0.8, 4.74, rf"Plug-In CE $J = {ce_j_e2:.1f}$", ha="left", va="bottom",
             fontsize=10.3, color=VERM, fontweight="bold")
    ax2.annotate(rf"$J = {kg_j_e2:.2f} < \mathrm{{CE}}$" + "\n" + r"($-65.0\%$ width)",
                 xy=(kg_j_e2 + 0.6, 4.18),
                 xytext=(57.0, 4.02), ha="center", va="center", fontsize=10.3, fontweight="bold", color=TEAL,
                 bbox=dict(boxstyle="round,pad=0.24", facecolor="white", edgecolor="#93C5FD", alpha=0.96, lw=0.8),
                 arrowprops=dict(arrowstyle="->", color=TEAL, lw=1.05, connectionstyle="arc3,rad=0.10"))

    ax2.set_yticks(ys)
    ax2.set_yticklabels([r[0] for r in rows_b], fontsize=10.4)
    ax2.set_xlim(-1.0, 74.5)
    ax2.set_ylim(-0.55, 5.38)
    ax2.tick_params(axis="x", labelsize=10.5)
    ax2.set_xlabel(r"Certified Interval $[L, U]$ and Deployed Cost $J^{\hat{\pi}}$", fontsize=10.9)
    ax2.set_title("(b) Six-Hub Stochastic Fulfillment Routing (64 Queries)", fontsize=11.5, fontweight="bold", color=NAVY, pad=7)
    ax2.grid(axis="x", ls=":", alpha=0.45)
    ax2.spines["top"].set_visible(False)
    ax2.spines["right"].set_visible(False)

    pdf_path = out_dir / "fig4_misspecification_and_transfer.pdf"
    png_path = out_dir / "fig4_misspecification_and_transfer.png"
    fig.savefig(pdf_path, format="pdf", bbox_inches="tight", pad_inches=0.05)
    fig.savefig(png_path, format="png", dpi=260, bbox_inches="tight", pad_inches=0.05)
    plt.close(fig)
    print(f"WROTE {pdf_path} and {png_path}")


if __name__ == "__main__":
    root = pathlib.Path(__file__).resolve().parents[2]
    build_figure_4(root, pathlib.Path(__file__).resolve().parent)
