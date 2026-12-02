"""Build selected OR figures, or audit their placements in the compiled papers."""
import argparse
import hashlib
from pathlib import Path
from tempfile import TemporaryDirectory

if __package__:
    from .figures import gen_fig1_framework as fig1, gen_fig2_confirmation as fig2
    from .figures import gen_fig3_conservatism_and_gap as fig3
    from .figures import gen_fig4_sample_size_and_calibration as fig4
    from .figures import gen_fig_ec1_misspec_and_transfer as ec1
else:
    from figures import gen_fig1_framework as fig1, gen_fig2_confirmation as fig2
    from figures import gen_fig3_conservatism_and_gap as fig3
    from figures import gen_fig4_sample_size_and_calibration as fig4
    from figures import gen_fig_ec1_misspec_and_transfer as ec1


PAPER = Path(__file__).resolve().parent
ROOT = PAPER.parent
EVIDENCE = ROOT / "retained_evidence"
SUPP = EVIDENCE / "or_supplementary_v1"
R1 = EVIDENCE / "or_r1_upgrades_v1"
FIGURES = {
    "fig1": ("fig1_framework", 9.0, fig1.build_figure_1, ()),
    "fig2": ("fig2_confirmation", 8.5, fig2.build_figure_2, (
        EVIDENCE / "green_kriging_option_b_e2_confirmation_fresh8/summary_verified.json",
        SUPP / "exp1_radius_false_positives.json")),
    "fig3": ("fig3_conservatism_and_gap", 8.2, fig3.build_figure_3, (ROOT / fig3.EXP3, ROOT / fig3.EXP6)),
    "fig4": ("fig4_sample_size_and_calibration", 8.2, fig4.build_figure_4, (
        R1 / "exp5_fulfillment/exp5_sample_scaling.json", R1 / "exp5_3d/exp5_sample_scaling.json",
        R1 / "exp7_all/exp7_nonoracle_calibration.json")),
    "fig_ec1": ("fig_ec1_misspec_and_transfer", 8.2, ec1.build_figure_ec1, (
        SUPP / "exp4_prior_misspecification.json", SUPP / "exp2_or_fulfillment_network.json")),
}


def build(selected):
    out = PAPER / "figures"
    for key in selected:
        for path in FIGURES[key][3]:
            if not path.is_file():
                raise FileNotFoundError(f"{key}: missing input {path}")
    # Builders validate the actual series, including Fig 2's per-map JSONs.
    # Publish only after every selected builder and standalone preflight succeeds.
    with TemporaryDirectory(dir=out) as directory:
        stage = Path(directory)
        for key in selected:
            _, _, builder, _ = FIGURES[key]
            if key == "fig1":
                builder(stage)
            else:
                builder(ROOT, stage)
        for asset in stage.iterdir():
            asset.replace(out / asset.name)


def glyphs(fitz, page):
    flags = fitz.TEXTFLAGS_RAWDICT & ~fitz.TEXT_MEDIABOX_CLIP & ~fitz.TEXT_PRESERVE_IMAGES
    raw = page.get_text("rawdict", clip=fitz.INFINITE_RECT(), flags=flags)
    for block in raw["blocks"]:
        for line in block.get("lines", ()):
            for span in line["spans"]:
                for char in span["chars"]:
                    if char["c"].strip():
                        yield char["c"], span["size"], span["font"], char["origin"], fitz.Rect(char["bbox"])


def mark_form(doc, xref):
    """Prepend a BBox-sized inline image to the Form in an unsaved PDF handle.

    MuPDF places this image using the actual Do, cm, q/Q and enclosing Form
    matrices. Its image info gives a page-space rect for each painted instance.
    """
    kind, value = doc.xref_get_key(xref, "BBox")
    if kind == "xref":
        value = doc.xref_object(int(value.split()[0]))
    x0, y0, x1, y1 = map(float, value.strip("[] \n").split())
    if x1 <= x0 or y1 <= y0:
        raise ValueError(f"Form xref {xref}: invalid BBox {value}")
    pixels = f"OR-FORM-{xref:010d}".encode("ascii")
    prefix = (f"q {x1-x0:.12f} 0 0 {y1-y0:.12f} {x0:.12f} {y0:.12f} cm "
              f"BI /W {len(pixels)//3} /H 1 /CS /RGB /BPC 8 ID ").encode("ascii")
    doc.update_stream(xref, prefix + pixels + b" EI Q\n" + doc.xref_stream(xref))
    return hashlib.md5(pixels).digest()


def check_placement(fitz, context, rect, placed, source, floor):
    chars = []
    for char, size, font, origin, bbox in placed:
        if not rect.contains(fitz.Point(origin)):
            continue
        detail = f"{context}: {char!r} in {font} at {size:.6f} pt"
        if size < floor - 0.01:
            raise ValueError(f"{detail}, floor {floor:.1f} pt")
        if not rect.contains(bbox):
            raise ValueError(f"{detail}, glyph bbox {tuple(bbox)} outside Form {tuple(rect)}")
        chars.append((char, size))
    # Match the entire nonblank label stream, including repeats and rotated text.
    for i in range(max(len(chars), len(source))):
        if i < len(chars) and i < len(source) and chars[i][0] == source[i][0]:
            continue
        actual = f"{chars[i][0]!r} at {chars[i][1]:.6f} pt" if i < len(chars) else "end of Form"
        expected = (f"{source[i][0]!r} at {source[i][1]:.6f} pt in standalone"
                    if i < len(source) else "end of standalone")
        raise ValueError(f"{context}: glyph {i+1}: found {actual}, expected {expected} "
                         f"({len(chars)}/{len(source)} glyphs)")
    print(f"{context}: {len(chars)} nonblank glyphs, minimum {min(s for _, s in chars):.6f} pt, "
          f"floor {floor:.1f} pt, labels and containment passed")


def check_compiled(selected):
    import fitz

    pending = set(selected)
    for name, group in [("main_or.pdf", [k for k in selected if k != "fig_ec1"]),
                        ("ecompanion_or.pdf", [k for k in selected if k == "fig_ec1"])]:
        if not group:
            continue
        files = {FIGURES[k][0] + ".pdf": k for k in group}
        sources = {}
        for filename, key in files.items():
            with fitz.open(PAPER / "figures" / filename) as source:
                chars = list(glyphs(fitz, source[0]))
                if len(source) != 1 or not chars:
                    raise ValueError(f"{filename}: expected a single page with extractable glyphs")
                sources[key] = chars
        with fitz.open(PAPER / name) as original, fitz.open(PAPER / name) as marked:
            tags = {}
            for page in original:
                page_tags = {}
                for xref, _, _, _ in page.get_xobjects():
                    filename = Path(original.xref_get_key(xref, "PTEX.FileName")[1]).name
                    if filename in files:
                        if xref not in tags:
                            tags[xref] = mark_form(marked, xref)
                        page_tags[tags[xref]] = files[filename]
                if not page_tags:
                    continue
                placed = list(glyphs(fitz, page))
                for image in marked[page.number].get_image_info(hashes=True):
                    key = page_tags.get(image["digest"])
                    if key is None:
                        continue
                    rect = fitz.Rect(image["bbox"])
                    context = f"{name} p.{page.number+1} {key}"
                    if not (page.rect * page.derotation_matrix).contains(rect):
                        raise ValueError(f"{context}: Form {tuple(rect)} outside page")
                    check_placement(fitz, context, rect, placed, sources[key], FIGURES[key][1])
                    pending.discard(key)
    if pending:
        raise ValueError(f"missing compiled figure placement: {', '.join(sorted(pending))}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--only", metavar="FIGURES", help="comma-separated subset of " + ", ".join(FIGURES))
    parser.add_argument("--check-compiled", action="store_true", help="inspect placed PDF glyphs")
    args = parser.parse_args()
    requested = set(FIGURES) if args.only is None else {k.strip() for k in args.only.split(",")}
    if requested - FIGURES.keys():
        parser.error(f"unknown figure selection {sorted(requested - FIGURES.keys())}")
    selected = [key for key in FIGURES if key in requested]
    try:
        if args.check_compiled:
            check_compiled(selected)
        else:
            build(selected)
    except (ImportError, OSError, ValueError, KeyError) as exc:
        parser.exit(1, f"{parser.prog}: {exc}\n")


if __name__ == "__main__":
    main()
