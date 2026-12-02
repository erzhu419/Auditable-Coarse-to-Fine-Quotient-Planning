"""Portal quotient, binary partition, and same-policy upper bounds (Figure 1)."""
from pathlib import Path

import matplotlib as mpl
from matplotlib.patches import Circle, FancyArrowPatch, FancyBboxPatch

if __package__:
    from . import _preflight_verify as pf
else:
    import _preflight_verify as pf


@mpl.rc_context(pf.PRINT_STYLE)
def build_figure_1(out_dir):
    width, height = 6.37, 4.85
    stem = "fig1_framework"
    fig = pf.print_figure(stem, width, height)
    panels, containers, nesting = {}, {}, []
    expected = []

    def panel(bounds, heading):
        ax = pf.axes_in(fig, *bounds)
        x, y, w, h = bounds
        ax.set(xlim=(x, x + w), ylim=(y, y + h))
        ax.set_axis_off()
        panels[ax] = bounds
        pf.panel_heading(ax, bounds, heading)
        expected.append(heading)
        return ax

    def box(ax, x, y, w, h, face, edge, parent=None):
        patch = FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0,rounding_size=0.045",
                               fc=face, ec=edge, lw=0.85)
        ax.add_patch(patch)
        if parent is not None:
            nesting.append((patch, parent))
        return patch

    def label(ax, x, y, words, container=None, parent=None, **style):
        artist = ax.text(x, y, words, va="center", ha="center", **style)
        expected.append(words)
        if container is not None:
            containers[artist] = container
        if parent is not None:
            nesting.append((artist, parent))
        return artist

    def arrow(ax, start, end, color, parent=None, head=6):
        # Input points are on the nominal box edges. Allow 2 pt plus half
        # the adjacent strokes at each end, including in the 0.15 in gutters.
        patch = FancyArrowPatch(start, end, shrinkA=3, shrinkB=3,
                                arrowstyle="-|>", mutation_scale=head,
                                lw=0.9, color=color)
        ax.add_patch(patch)
        if parent is not None:
            nesting.append((patch, parent))

    a = panel((0.12, 2.53, 6.13, 2.20), "(a) Portal quotient and binary partition")
    specs = [("Start zone", "cached solve", 1.31), ("Portal 1", "", 0.70),
             ("Interior zone", "cached solve", 1.31), ("Portal 2", "", 0.70),
             ("Target zone", "active goal", 1.31)]
    gap, y, h = 0.15, 3.63, 0.68
    x = (width - sum(w for _, _, w in specs) - 4 * gap) / 2
    for i, (title, detail, w) in enumerate(specs):
        cx, cy = x + w / 2, y + h / 2
        if detail:
            frame = box(a, x, y, w, h, "#F4F7F8", "#8498A5")
            label(a, cx, cy + 0.115, title, frame, weight="bold", fontsize=9.75)
            label(a, cx, cy - 0.115, detail, frame)
        else:
            frame = box(a, x, y, w, h, "#DFEFF5", pf.BLUE)
            label(a, cx, cy, title, frame, color=pf.BLUE, weight="bold")
        if i < len(specs) - 1:
            arrow(a, (x + w, cy), (x + w + gap, cy), pf.SLATE, head=5.2)
        x += w + gap

    x = (width - 2 * 2.88 - 0.20) / 2
    frame = box(a, x, 2.62, 2.88, 0.80, "#EDF5F8", "#88AEBF")
    label(a, x + 1.44, 3.15, "Portal condensation", frame, weight="bold", fontsize=10)
    label(a, x + 1.44, 2.91, "Row-coupled Bellman updates", frame)
    x += 3.08
    frame = box(a, x, 2.62, 2.88, 0.80, "#EDF5F8", "#88AEBF")
    label(a, x + 1.44, 3.22, "Parent response", frame, weight="bold", fontsize=10)
    label(a, x + 1.44, 3.00, "Solve for one child", frame)
    label(a, x + 1.44, 2.80, "Subtract to recover the other", frame)

    b = panel((0.12, 0.12, 6.13, 2.27), "(b) Row and global upper bounds")
    lane_x = (width - 5.95) / 2
    row = box(b, lane_x, 1.34, 5.95, 0.76, "#FCF5EF", "#D8B8A6")
    label(b, 1.00, 1.72, "Independent\ndrift", row, color=pf.ORANGE, weight="bold")
    cy, radius = 1.68, 0.15
    centers = (1.94, 2.52, 3.10, 3.68)
    for i, cx in enumerate(centers):
        node = Circle((cx, cy), radius, facecolor="white", edgecolor=pf.ORANGE, lw=0.85)
        b.add_patch(node)
        nesting.append((node, row))
        label(b, cx, cy, str(i + 1), node, row, color=pf.ORANGE, weight="bold")
        dx = (-1 if i % 2 == 0 else 1) * 0.08
        arrow(b, (cx, cy + radius), (cx + dx, 2.055), pf.ORANGE, row)
        end = centers[i + 1] - radius if i + 1 < len(centers) else 4.19
        arrow(b, (cx + radius, cy), (end, cy), pf.ORANGE, row)
    result = box(b, 4.19, 1.47, 1.82, 0.50, "white", pf.ORANGE, row)
    label(b, 5.10, 1.72, "Row upper 69.68", result, row, color=pf.ORANGE, weight="bold")

    lower = box(b, lane_x, 0.45, 5.95, 0.76, "#EDF5F8", "#9CBFCE")
    segments = [(0.36, 1.18, "Shared drift"), (1.82, 2.09, "Occupancy-weighted sum"),
                (4.19, 1.82, "Global upper 43.87")]
    for i, (x, w, words) in enumerate(segments):
        frame = box(b, x, 0.58, w, 0.50, "white", pf.BLUE, lower)
        label(b, x + w / 2, 0.83, words, frame, lower,
              color=pf.BLUE, weight="normal" if i == 1 else "bold")
        if i + 1 < len(segments):
            arrow(b, (x + w, 0.83), (segments[i + 1][0], 0.83), pf.BLUE, lower)
    label(b, width / 2, 0.245, "37.0% lower on the same PQ policies", weight="bold", color=pf.BLUE)

    pf.verify_figure_geometry(fig, width, height, intentional_pairs=nesting,
                              panel_boxes_in=panels, text_containers=containers)
    return pf.export_figure_assets(fig, out_dir, stem, width, height, 9.0, expected)


if __name__ == "__main__":
    build_figure_1(Path(__file__).resolve().parent)
