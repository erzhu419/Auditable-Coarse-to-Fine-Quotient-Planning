"""Generate Figure 1: Unified Conceptual Mechanism (INFORMS Operations Research Style).

Outputs crisp publication-grade vector PDF (`paper_or/figures/fig1_framework.pdf`)
and high-res preview PNG (`paper_or/figures/fig1_framework.png`) for visual inspection.
Zero fabricated numbers: cites only verified architectural identities and the sealed
same-policy occupancy reduction (-37.04% from summary_verified.json).
"""
from __future__ import annotations

import pathlib
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch, FancyArrowPatch, Circle, Rectangle
import numpy as np


def build_figure_1(out_dir: pathlib.Path) -> None:
    out_dir.mkdir(parents=True, exist_ok=True)

    plt.rcParams.update({
        "font.family": "serif",
        "font.serif": ["DejaVu Serif", "Times New Roman", "Times"],
        "mathtext.fontset": "stix",
        "font.size": 9.5,
        "axes.edgecolor": "#333333",
        "pdf.fonttype": 42,
        "ps.fonttype": 42,
    })

    fig, (ax1, ax2) = plt.subplots(
        1, 2, figsize=(11.2, 4.15), gridspec_kw={"width_ratios": [1.0, 1.08]}
    )
    fig.subplots_adjust(left=0.02, right=0.98, top=0.89, bottom=0.04, wspace=0.08)

    NAVY = "#1B365D"
    TEAL = "#0072B2"
    VERM = "#C44E52"
    GOLD = "#D9822B"
    SLATE = "#4A5568"
    LIGHT_BG = "#F7F9FC"
    ZONE_BG = "#EDF2F7"
    PORTAL_BG = "#D6EAF8"

    # =========================================================================
    # PANEL (a): Seam-Free Spectral-Portal Quotient & Binary PoU Conservation
    # =========================================================================
    ax1.set_xlim(0, 10)
    ax1.set_ylim(0, 6.2)
    ax1.axis("off")
    ax1.set_title(
        r"(a) Seam-Free Portal Quotient ($K_{\Gamma\Gamma} = D^{-1}B \geq 0$) & Binary PoU",
        fontsize=10.2, fontweight="bold", color=NAVY, pad=8, loc="left",
    )

    # Outer frame
    ax1.add_patch(FancyBboxPatch(
        (0.15, 0.15), 9.7, 5.85, boxstyle="round,pad=0.08,rounding_size=0.18",
        facecolor=LIGHT_BG, edgecolor="#CBD5E0", linewidth=0.9, zorder=0,
    ))

    # Three interior zones separated by bottleneck portals
    zones = [
        (0.55, 3.35, 2.35, 2.25, r"Interior Zone $\mathcal{R}_1$", r"Cached $A_{\mathcal{R}_1}^{-1}$"),
        (3.85, 3.35, 2.30, 2.25, r"Interior Zone $\mathcal{R}_2$", r"Cached $A_{\mathcal{R}_2}^{-1}$"),
        (7.10, 3.35, 2.35, 2.25, r"Target Zone $\mathcal{R}_3$", r"Active $G \subset \mathcal{R}_3$"),
    ]
    for x, y, w, h, title, sub in zones:
        ax1.add_patch(FancyBboxPatch(
            (x, y), w, h, boxstyle="round,pad=0.04,rounding_size=0.14",
            facecolor=ZONE_BG, edgecolor=SLATE, linewidth=1.0, zorder=2,
        ))
        ax1.text(x + w / 2, y + h - 0.38, title, ha="center", va="center",
                 fontsize=8.8, fontweight="bold", color=NAVY)
        ax1.text(x + w / 2, y + 0.36, sub, ha="center", va="center",
                 fontsize=8.0, color=SLATE)

    # Start and Target markers inside R1 and R3
    ax1.add_patch(Circle((1.35, 4.45), 0.22, facecolor=TEAL, edgecolor="white", lw=1.2, zorder=4))
    ax1.text(1.35, 4.45, r"$s_0$", ha="center", va="center", color="white", fontsize=8.5, fontweight="bold", zorder=5)
    ax1.add_patch(FancyBboxPatch((7.95, 4.18), 0.65, 0.54, boxstyle="round,pad=0.02,rounding_size=0.08",
                                 facecolor=VERM, edgecolor="white", lw=1.2, zorder=4))
    ax1.text(8.275, 4.45, r"$G$", ha="center", va="center", color="white", fontsize=8.8, fontweight="bold", zorder=5)

    # Bottleneck separator portals Gamma_1 and Gamma_2
    for px, lbl in [(3.08, r"$\Gamma_1$"), (6.33, r"$\Gamma_2$")]:
        ax1.add_patch(FancyBboxPatch(
            (px, 3.55), 0.58, 1.85, boxstyle="round,pad=0.02,rounding_size=0.08",
            facecolor=PORTAL_BG, edgecolor=TEAL, linewidth=1.35, zorder=3,
        ))
        ax1.text(px + 0.29, 5.10, lbl, ha="center", va="center", fontsize=8.8, fontweight="bold", color=TEAL)
        # Sub-portal partition ticks
        ax1.plot([px + 0.06, px + 0.52], [4.47, 4.47], color=TEAL, ls="--", lw=1.0, zorder=4)
        ax1.text(px + 0.29, 4.72, r"$B_1$", ha="center", va="center", fontsize=7.6, color=NAVY, zorder=4)
        ax1.text(px + 0.29, 4.02, r"$B_2$", ha="center", va="center", fontsize=7.6, color=NAVY, zorder=4)

    # Connecting harmonic transmission arrows across portals
    for x0, x1 in [(1.62, 3.04), (3.70, 6.29), (6.95, 7.90)]:
        ax1.add_patch(FancyArrowPatch(
            (x0, 4.45), (x1, 4.45), arrowstyle="-|>", mutation_scale=11,
            color=NAVY, lw=1.35, zorder=4,
        ))

    # Lower box 1: Schur Condensation -> Seam-Free Operator
    ax1.add_patch(FancyBboxPatch(
        (0.45, 0.50), 4.42, 2.20, boxstyle="round,pad=0.05,rounding_size=0.14",
        facecolor="white", edgecolor=TEAL, linewidth=1.15, zorder=2,
    ))
    ax1.text(2.66, 2.40, "M-Matrix Portal Condensation", ha="center", va="center",
             fontsize=8.3, fontweight="bold", color=TEAL)
    ax1.text(2.66, 1.82, r"$S_{\Gamma\Gamma} = D - B \;\Longrightarrow\; K_{\Gamma\Gamma} = D^{-1}B \geq 0$",
             ha="center", va="center", fontsize=8.1, color="#111111")
    ax1.text(2.66, 1.12, r"$\|K_{\Gamma\Gamma}\|_\infty < 1$ (cone-positive, seam-free)" + "\n" +
             r"$(I - K_{\Gamma\Gamma})z_{E_\Gamma} = D^{-1}\tilde{r}_{E_\Gamma}$",
             ha="center", va="center", fontsize=7.6, color=SLATE)

    # Lower box 2: Binary PoU Conservation Tree
    ax1.add_patch(FancyBboxPatch(
        (5.13, 0.50), 4.42, 2.20, boxstyle="round,pad=0.05,rounding_size=0.14",
        facecolor="white", edgecolor=GOLD, linewidth=1.15, zorder=2,
    ))
    ax1.text(7.34, 2.40, "Binary PoU Child Conservation", ha="center", va="center",
             fontsize=8.3, fontweight="bold", color="#9C5610")
    ax1.text(7.34, 1.82, r"$\mathbf{1}_{B_{\mathrm{par}}} = \mathbf{1}_{B_{\mathrm{ch},1}} + \mathbf{1}_{B_{\mathrm{ch},2}}$",
             ha="center", va="center", fontsize=8.4, color="#111111")
    ax1.text(7.34, 1.12, r"Solve 1 child $\Rightarrow$ 2nd by subtraction" + "\n" +
             r"50% fewer solves; monotone cuts",
             ha="center", va="center", fontsize=7.6, color=SLATE)

    # Arrow from portals down to condensation & PoU
    ax1.add_patch(FancyArrowPatch((3.37, 3.50), (2.75, 2.75), arrowstyle="-|>", mutation_scale=10,
                                  color=TEAL, lw=1.2, zorder=4))
    ax1.add_patch(FancyArrowPatch((6.62, 3.50), (7.25, 2.75), arrowstyle="-|>", mutation_scale=10,
                                  color=GOLD, lw=1.2, zorder=4))

    # =========================================================================
    # PANEL (b): Breaking s-Rectangularity via Global Occupancy Duality
    # =========================================================================
    ax2.set_xlim(0, 10.6)
    ax2.set_ylim(0, 6.2)
    ax2.axis("off")
    ax2.set_title(
        r"(b) $s$-Rectangular Row Projection vs. Global Coupled Occupancy ($\nu^\pi$)",
        fontsize=10.2, fontweight="bold", color=NAVY, pad=8, loc="left",
    )

    ax2.add_patch(FancyBboxPatch(
        (0.15, 0.15), 10.3, 5.85, boxstyle="round,pad=0.08,rounding_size=0.18",
        facecolor=LIGHT_BG, edgecolor="#CBD5E0", linewidth=0.9, zorder=0,
    ))

    # Top strip: Classical s-Rectangular (Row-wise adversary at every state)
    ax2.add_patch(FancyBboxPatch(
        (0.45, 3.30), 9.70, 2.40, boxstyle="round,pad=0.05,rounding_size=0.14",
        facecolor="#FFF5F5", edgecolor=VERM, linewidth=1.15, zorder=2,
    ))
    ax2.text(0.70, 5.42, r"Classical $s$-Rectangular Projection (Independent Row Adversaries)",
             ha="left", va="center", fontsize=8.8, fontweight="bold", color=VERM)

    # Draw 4 trajectory states with opposing worst-case theta_i at each state
    xs = [1.25, 3.05, 4.85, 6.65]
    for idx, sx in enumerate(xs):
        ax2.add_patch(Circle((sx, 4.48), 0.28, facecolor="white", edgecolor=VERM, lw=1.2, zorder=4))
        ax2.text(sx, 4.48, rf"$s_{idx}$", ha="center", va="center", fontsize=8.4, color=NAVY, zorder=5)
        # Adversarial perturbation arrow pointing backward against trajectory
        ax2.add_patch(FancyArrowPatch((sx + 0.05, 4.82), (sx - 0.35, 5.05), arrowstyle="-|>",
                                      mutation_scale=9, color=VERM, lw=1.1, zorder=5))
        ax2.text(sx + 0.18, 5.02, rf"$\theta_{idx}$", ha="left", va="center", fontsize=7.8, color=VERM, zorder=5)
        if idx < 3:
            ax2.add_patch(FancyArrowPatch((sx + 0.32, 4.48), (xs[idx + 1] - 0.32, 4.48),
                                          arrowstyle="-|>", mutation_scale=10, color=SLATE, lw=1.1, zorder=4))

    ax2.text(8.55, 4.65, r"$\sum_i \nu^\pi_i \|L_P^{-\top}\Delta\phi_i\|_2$",
             ha="center", va="center", fontsize=8.6, color=VERM, fontweight="bold")
    ax2.text(8.55, 4.02, "Local norms sum linearly\nover horizon " + r"$H \sim 10^2$",
             ha="center", va="center", fontsize=7.8, color=SLATE)
    ax2.text(5.30, 3.60, r"Nature chooses a different worst-case $\theta_i \in \Theta_T$ at every state $i$  $\Rightarrow$  $U_{\mathrm{struct\text{-}row}} = 69.68$",
             ha="center", va="center", fontsize=8.0, color="#7B241C")

    # Bottom strip: Our Non-Rectangular Global Coupled Occupancy Duality
    ax2.add_patch(FancyBboxPatch(
        (0.42, 0.45), 9.76, 2.55, boxstyle="round,pad=0.05,rounding_size=0.14",
        facecolor="#F0F8FF", edgecolor=TEAL, linewidth=1.35, zorder=2,
    ))
    ax2.text(5.30, 2.74, r"Global Coupled Occupancy Duality (Single Shared Parameter $(\theta, w)$)",
             ha="center", va="center", fontsize=8.4, fontweight="bold", color=TEAL)

    # Single shared ellipsoid node on left
    ax2.add_patch(FancyBboxPatch(
        (0.62, 1.14), 2.38, 1.24, boxstyle="round,pad=0.04,rounding_size=0.12",
        facecolor=PORTAL_BG, edgecolor=TEAL, lw=1.25, zorder=3,
    ))
    ax2.text(1.81, 2.02, r"Shared $(\theta, w)$", ha="center", va="center",
             fontsize=8.2, fontweight="bold", color=NAVY)
    ax2.text(1.81, 1.48, r"$\|L_P(\theta-\hat{\theta})\|_2 \leq R_T$", ha="center", va="center",
             fontsize=7.6, color=TEAL)

    # Middle box: Exact transient occupancy aggregation
    ax2.add_patch(FancyBboxPatch(
        (3.38, 1.14), 3.62, 1.24, boxstyle="round,pad=0.04,rounding_size=0.12",
        facecolor="white", edgecolor=NAVY, lw=1.1, zorder=3,
    ))
    ax2.text(5.19, 2.04, r"$\nu^\pi = (I - \Pi_{\mathcal{X}_G}^\top)^{-1} e_{s_0}$",
             ha="center", va="center", fontsize=8.0, fontweight="bold", color=NAVY)
    ax2.text(5.19, 1.46, r"$g^\pi = \sum_i \nu^\pi_i (\bar{\phi}_{\hat{\theta}, i} - \bar{\phi}_{\pi, i})$  (drifts cancel)",
             ha="center", va="center", fontsize=7.3, color=SLATE)

    # Right box: Tractable closed-form dual + payoff
    ax2.add_patch(FancyBboxPatch(
        (7.38, 1.14), 2.60, 1.24, boxstyle="round,pad=0.04,rounding_size=0.12",
        facecolor="white", edgecolor=TEAL, lw=1.25, zorder=3,
    ))
    ax2.text(8.68, 2.02, r"$R_T \|L_P^{-\top} g^\pi\|_2$  ($O(d_\theta^2)$)",
             ha="center", va="center", fontsize=7.9, fontweight="bold", color=TEAL)
    ax2.text(8.68, 1.48, r"$U_{\mathrm{global}} = 43.87$  ($-37.0\%$)",
             ha="center", va="center", fontsize=7.8, fontweight="bold", color=NAVY)

    ax2.add_patch(FancyArrowPatch((3.04, 1.76), (3.35, 1.76), arrowstyle="-|>", mutation_scale=10, color=TEAL, lw=1.3, zorder=4))
    ax2.add_patch(FancyArrowPatch((7.04, 1.76), (7.35, 1.76), arrowstyle="-|>", mutation_scale=10, color=TEAL, lw=1.3, zorder=4))

    ax2.text(5.30, 0.74, r"Paired with polymatroid $L_{\mathrm{poly}}$ & Row-KL $L_{\mathrm{row}}$  $\Rightarrow$  $L \leq V^* \leq J^{\hat{\pi}} \leq U_{\mathrm{global}}$",
             ha="center", va="center", fontsize=7.8, color=NAVY)

    pdf_path = out_dir / "fig1_framework.pdf"
    png_path = out_dir / "fig1_framework.png"
    fig.savefig(pdf_path, format="pdf", bbox_inches="tight", pad_inches=0.06)
    fig.savefig(png_path, format="png", dpi=260, bbox_inches="tight", pad_inches=0.06)
    plt.close(fig)
    print(f"WROTE {pdf_path} and {png_path}")


if __name__ == "__main__":
    build_figure_1(pathlib.Path(__file__).resolve().parent)
