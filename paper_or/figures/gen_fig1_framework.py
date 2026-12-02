"""Generate Figure 1: Unified Conceptual Mechanism (INFORMS Operations Research Style).

Print-legible stacked 2-row layout (figsize 7.6 x 5.5 in -> ~0.85x scale at 6.5 in textwidth,
so every text label renders at >=8.0 pt in final print).
Outputs vector PDF (`paper_or/figures/fig1_framework.pdf`) and preview PNG.
"""
from __future__ import annotations

import pathlib
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch, FancyArrowPatch, Circle


def build_figure_1(out_dir: pathlib.Path) -> None:
    out_dir.mkdir(parents=True, exist_ok=True)

    plt.rcParams.update({
        "font.family": "serif",
        "font.serif": ["DejaVu Serif", "Times New Roman", "Times"],
        "mathtext.fontset": "stix",
        "font.size": 10.0,
        "axes.edgecolor": "#333333",
        "pdf.fonttype": 42,
        "ps.fonttype": 42,
    })

    fig, (ax1, ax2) = plt.subplots(
        2, 1, figsize=(7.5, 5.95), gridspec_kw={"height_ratios": [1.0, 1.06]}
    )
    fig.subplots_adjust(left=0.015, right=0.985, top=0.955, bottom=0.02, hspace=0.16)

    NAVY = "#1B365D"
    TEAL = "#0072B2"
    VERM = "#B91C1C"
    GOLD = "#B45309"
    SLATE = "#334155"
    LIGHT_BG = "#F8FAFC"
    ZONE_BG = "#EDF2F7"
    PORTAL_BG = "#DBEAFE"

    # =========================================================================
    # PANEL (a): Seam-Free Portal Quotient & Binary PoU Conservation
    # =========================================================================
    ax1.set_xlim(0, 10.0)
    ax1.set_ylim(0, 4.05)
    ax1.axis("off")
    ax1.set_title(
        r"(a) Seam-Free Portal Quotient ($K_{\Gamma\Gamma} = D^{-1}B \geq 0$) and Binary Partition-of-Unity Tree",
        fontsize=11.4, fontweight="bold", color=NAVY, pad=6, loc="left",
    )

    ax1.add_patch(FancyBboxPatch(
        (0.08, 0.08), 9.84, 3.88, boxstyle="round,pad=0.05,rounding_size=0.14",
        facecolor=LIGHT_BG, edgecolor="#CBD5E1", linewidth=0.9, zorder=0,
    ))

    # Three interior zones separated by bottleneck portals
    zones = [
        (0.32, 2.22, 2.38, 1.52, r"Interior Zone $\mathcal{R}_1$", r"Cached $A_{\mathcal{R}_1}^{-1}$"),
        (3.81, 2.22, 2.38, 1.52, r"Interior Zone $\mathcal{R}_2$", r"Cached $A_{\mathcal{R}_2}^{-1}$"),
        (7.30, 2.22, 2.38, 1.52, r"Target Zone $\mathcal{R}_3$", r"Active $G \subset \mathcal{R}_3$"),
    ]
    for x, y, w, h, title, sub in zones:
        ax1.add_patch(FancyBboxPatch(
            (x, y), w, h, boxstyle="round,pad=0.03,rounding_size=0.12",
            facecolor=ZONE_BG, edgecolor=SLATE, linewidth=1.0, zorder=2,
        ))
        ax1.text(x + w / 2, y + h - 0.30, title, ha="center", va="center",
                 fontsize=10.4, fontweight="bold", color=NAVY)
        ax1.text(x + w / 2, y + 0.28, sub, ha="center", va="center",
                 fontsize=10.1, color=SLATE)

    # Start and Target markers inside R1 and R3
    ax1.add_patch(Circle((1.51, 2.98), 0.24, facecolor=TEAL, edgecolor="white", lw=1.2, zorder=4))
    ax1.text(1.51, 2.98, r"$s_0$", ha="center", va="center", color="white", fontsize=10.4, fontweight="bold", zorder=5)
    ax1.add_patch(FancyBboxPatch((8.16, 2.75), 0.66, 0.46, boxstyle="round,pad=0.02,rounding_size=0.08",
                                 facecolor=VERM, edgecolor="white", lw=1.2, zorder=4))
    ax1.text(8.49, 2.98, r"$G$", ha="center", va="center", color="white", fontsize=10.6, fontweight="bold", zorder=5)

    # Bottleneck separator portals Gamma_1 and Gamma_2
    for px, lbl in [(2.96, r"$\Gamma_1$"), (6.45, r"$\Gamma_2$")]:
        ax1.add_patch(FancyBboxPatch(
            (px, 2.30), 0.60, 1.38, boxstyle="round,pad=0.02,rounding_size=0.08",
            facecolor=PORTAL_BG, edgecolor=TEAL, linewidth=1.35, zorder=3,
        ))
        ax1.text(px + 0.30, 3.46, lbl, ha="center", va="center", fontsize=10.3, fontweight="bold", color=TEAL)
        ax1.plot([px + 0.06, px + 0.54], [2.90, 2.90], color=TEAL, ls="--", lw=1.0, zorder=4)
        ax1.text(px + 0.30, 3.12, r"$B_1$", ha="center", va="center", fontsize=10.0, color=NAVY, zorder=4)
        ax1.text(px + 0.30, 2.58, r"$B_2$", ha="center", va="center", fontsize=10.0, color=NAVY, zorder=4)

    # Transmission arrows across zones and portals
    for x0, x1 in [(1.80, 2.92), (3.60, 6.40), (7.09, 8.11)]:
        ax1.add_patch(FancyArrowPatch(
            (x0, 2.98), (x1, 2.98), arrowstyle="-|>", mutation_scale=11,
            color=NAVY, lw=1.35, zorder=4,
        ))

    # Lower box 1: Schur Condensation -> Row-Coupled Block Bellman Operators
    ax1.add_patch(FancyBboxPatch(
        (0.32, 0.28), 4.55, 1.56, boxstyle="round,pad=0.04,rounding_size=0.12",
        facecolor="white", edgecolor=TEAL, linewidth=1.15, zorder=2,
    ))
    ax1.text(2.595, 1.58, "M-Matrix Portal Condensation", ha="center", va="center",
             fontsize=10.4, fontweight="bold", color=TEAL)
    ax1.text(2.595, 1.15, r"$S_{\Gamma\Gamma} = D - B \;\Rightarrow\; K_{\Gamma\Gamma} = D^{-1}B \geq 0,\; \|K_{\Gamma\Gamma}\|_\infty < 1$",
             ha="center", va="center", fontsize=9.9, color="#111111")
    ax1.text(2.595, 0.58, "Row-coupled block Bellman\noperators (monotone nested cuts)",
             ha="center", va="center", fontsize=9.9, color=SLATE, linespacing=1.18)

    # Lower box 2: Binary PoU Conservation Tree
    ax1.add_patch(FancyBboxPatch(
        (5.13, 0.28), 4.55, 1.56, boxstyle="round,pad=0.04,rounding_size=0.12",
        facecolor="white", edgecolor=GOLD, linewidth=1.15, zorder=2,
    ))
    ax1.text(7.405, 1.58, "Binary PoU Child Conservation", ha="center", va="center",
             fontsize=10.4, fontweight="bold", color=GOLD)
    ax1.text(7.405, 1.15, r"$\mathbf{1}_{B_{\mathrm{par}}} = \mathbf{1}_{B_{\mathrm{ch},1}} + \mathbf{1}_{B_{\mathrm{ch},2}}$",
             ha="center", va="center", fontsize=10.6, color="#111111")
    ax1.text(7.405, 0.58, "Solve 1 child, subtract for 2nd\n(50% fewer RHS; cached parent)",
             ha="center", va="center", fontsize=9.9, color=SLATE, linespacing=1.18)

    ax1.add_patch(FancyArrowPatch((3.26, 2.26), (2.70, 1.88), arrowstyle="-|>", mutation_scale=10,
                                  color=TEAL, lw=1.25, zorder=4))
    ax1.add_patch(FancyArrowPatch((6.75, 2.26), (7.30, 1.88), arrowstyle="-|>", mutation_scale=10,
                                  color=GOLD, lw=1.25, zorder=4))

    # =========================================================================
    # PANEL (b): Breaking s-Rectangularity via Global Occupancy Duality
    # =========================================================================
    ax2.set_xlim(0, 10.0)
    ax2.set_ylim(0, 4.30)
    ax2.axis("off")
    ax2.set_title(
        r"(b) $s$-Rectangular Row Projection vs. Global Coupled Occupancy Relaxation ($\nu^\pi$)",
        fontsize=11.4, fontweight="bold", color=NAVY, pad=6, loc="left",
    )

    ax2.add_patch(FancyBboxPatch(
        (0.08, 0.08), 9.84, 4.14, boxstyle="round,pad=0.05,rounding_size=0.14",
        facecolor=LIGHT_BG, edgecolor="#CBD5E1", linewidth=0.9, zorder=0,
    ))

    # Top strip: Classical s-Rectangular Projection
    ax2.add_patch(FancyBboxPatch(
        (0.30, 2.34), 9.40, 1.72, boxstyle="round,pad=0.04,rounding_size=0.12",
        facecolor="#FFF5F5", edgecolor=VERM, linewidth=1.15, zorder=2,
    ))
    ax2.text(0.54, 3.82, r"Classical $s$-Rectangular Row Projection (Independent Adversaries per State)",
             ha="left", va="center", fontsize=10.4, fontweight="bold", color=VERM)

    xs = [1.05, 2.55, 4.05, 5.55]
    for idx, sx in enumerate(xs):
        ax2.add_patch(Circle((sx, 3.12), 0.24, facecolor="white", edgecolor=VERM, lw=1.2, zorder=4))
        ax2.text(sx, 3.12, rf"$s_{idx}$", ha="center", va="center", fontsize=10.2, color=NAVY, zorder=5)
        ax2.add_patch(FancyArrowPatch((sx + 0.06, 3.38), (sx - 0.30, 3.58), arrowstyle="-|>",
                                      mutation_scale=9, color=VERM, lw=1.1, zorder=5))
        ax2.text(sx + 0.14, 3.50, rf"$\theta_{idx}$", ha="left", va="center", fontsize=10.0, color=VERM, zorder=5)
        if idx < 3:
            ax2.add_patch(FancyArrowPatch((sx + 0.28, 3.12), (xs[idx + 1] - 0.28, 3.12),
                                          arrowstyle="-|>", mutation_scale=10, color=SLATE, lw=1.1, zorder=4))

    ax2.text(7.90, 3.35, r"$R_T \sum_i \nu^\pi_i \|L_P^{-\top}\Delta\phi_i\|_2$",
             ha="center", va="center", fontsize=10.4, color=VERM, fontweight="bold")
    ax2.text(7.90, 2.94, "Local norms sum linearly", ha="center", va="center", fontsize=10.0, color=SLATE)
    ax2.text(5.00, 2.56, r"Distinct worst-case $\theta_i \in \Theta_T$ at each state $i$  $\Rightarrow$  Mean $U_{\mathrm{struct\text{-}row}} = 69.68$",
             ha="center", va="center", fontsize=10.2, color="#7F1D1D")

    # Bottom strip: Global Coupled Occupancy Relaxation
    ax2.add_patch(FancyBboxPatch(
        (0.30, 0.26), 9.40, 1.92, boxstyle="round,pad=0.04,rounding_size=0.12",
        facecolor="#F0F8FF", edgecolor=TEAL, linewidth=1.35, zorder=2,
    ))
    ax2.text(0.54, 1.96, r"Global Coupled Occupancy Relaxation (Single Shared $(\theta, w)$ Under Direct Control)",
             ha="left", va="center", fontsize=10.4, fontweight="bold", color=TEAL)

    # Box 1: Shared ellipsoid
    ax2.add_patch(FancyBboxPatch(
        (0.48, 0.80), 2.58, 0.92, boxstyle="round,pad=0.03,rounding_size=0.10",
        facecolor=PORTAL_BG, edgecolor=TEAL, lw=1.2, zorder=3,
    ))
    ax2.text(1.77, 1.46, r"Shared $(\theta, w)$", ha="center", va="center", fontsize=10.3, fontweight="bold", color=NAVY)
    ax2.text(1.77, 1.04, r"$\|L_P(\theta-\hat{\theta})\|_2 \leq R_T$", ha="center", va="center", fontsize=10.0, color=TEAL)

    # Box 2: Occupancy aggregation
    ax2.add_patch(FancyBboxPatch(
        (3.40, 0.80), 3.32, 0.92, boxstyle="round,pad=0.03,rounding_size=0.10",
        facecolor="white", edgecolor=NAVY, lw=1.1, zorder=3,
    ))
    ax2.text(5.06, 1.46, r"$\nu^\pi = (I - \Pi_{\mathcal{X}_G}^\top)^{-1} e_{s_0}$",
             ha="center", va="center", fontsize=10.2, fontweight="bold", color=NAVY)
    ax2.text(5.06, 1.04, r"$g^\pi = \sum_i \nu^\pi_i(\bar{\phi}_{\hat{\theta}, i} - \bar{\phi}_{\pi, i})$",
             ha="center", va="center", fontsize=10.0, color=SLATE)

    # Box 3: Closed-form convex-majorant upper bound
    ax2.add_patch(FancyBboxPatch(
        (7.06, 0.80), 2.46, 0.92, boxstyle="round,pad=0.03,rounding_size=0.10",
        facecolor="white", edgecolor=TEAL, lw=1.2, zorder=3,
    ))
    ax2.text(8.29, 1.46, r"$R_T\|L_P^{-\top}g^\pi\|_2$ + cap", ha="center", va="center", fontsize=10.1, fontweight="bold", color=TEAL)
    ax2.text(8.29, 1.04, r"$U_{\mathrm{global}} = 43.87$ ($-37.0\%$)", ha="center", va="center", fontsize=10.1, fontweight="bold", color=NAVY)

    ax2.add_patch(FancyArrowPatch((3.10, 1.26), (3.37, 1.26), arrowstyle="-|>", mutation_scale=10, color=TEAL, lw=1.3, zorder=4))
    ax2.add_patch(FancyArrowPatch((6.76, 1.26), (7.03, 1.26), arrowstyle="-|>", mutation_scale=10, color=TEAL, lw=1.3, zorder=4))

    ax2.text(5.00, 0.48, r"Paired with polymatroid $L_{\mathrm{poly}}$ & Row-KL $L_{\mathrm{row}}$  $\Rightarrow$  $L \leq V^* \leq J^{\hat{\pi}} \leq U_{\mathrm{global}}$",
             ha="center", va="center", fontsize=10.2, color=NAVY)

    pdf_path = out_dir / "fig1_framework.pdf"
    png_path = out_dir / "fig1_framework.png"
    fig.savefig(pdf_path, format="pdf", bbox_inches="tight", pad_inches=0.05)
    fig.savefig(png_path, format="png", dpi=260, bbox_inches="tight", pad_inches=0.05)
    plt.close(fig)
    print(f"WROTE {pdf_path} and {png_path}")


if __name__ == "__main__":
    build_figure_1(pathlib.Path(__file__).resolve().parent)
