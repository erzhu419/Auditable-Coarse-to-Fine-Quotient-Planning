Rebuilt Figures 1, 2, and EC.1 as fixed-page vector PDFs and 150-DPI PNGs. All three passed the [shared pre-flight verifier](</home/erzhu419/mine_code/Auditable Coarse-to-Fine Quotient Planning/paper_or/figures/_preflight_verify.py>).

| Figure | Measured PDF page | Smallest rendered glyph | Text collisions | Assets |
|---|---:|---:|---:|---|
| 1 | 458.64 × 349.20 pt | 9.25 pt | 0 of 300 pairs | [PDF](</home/erzhu419/mine_code/Auditable Coarse-to-Fine Quotient Planning/paper_or/figures/fig1_framework.pdf>) · [PNG](</home/erzhu419/mine_code/Auditable Coarse-to-Fine Quotient Planning/paper_or/figures/fig1_framework.png>) |
| 2 | 458.64 × 356.40 pt | 9.25 pt | 0 of 946 pairs | [PDF](</home/erzhu419/mine_code/Auditable Coarse-to-Fine Quotient Planning/paper_or/figures/fig2_confirmation.pdf>) · [PNG](</home/erzhu419/mine_code/Auditable Coarse-to-Fine Quotient Planning/paper_or/figures/fig2_confirmation.png>) |
| EC.1 | 458.64 × 378.00 pt | 9.25 pt | 0 of 990 pairs | [PDF](</home/erzhu419/mine_code/Auditable Coarse-to-Fine Quotient Planning/paper_or/figures/fig_ec1_misspec_and_transfer.pdf>) · [PNG](</home/erzhu419/mine_code/Auditable Coarse-to-Fine Quotient Planning/paper_or/figures/fig_ec1_misspec_and_transfer.png>) |

`pdffonts` confirmed both CID TrueType fonts had `emb=yes` in every PDF, with zero Type 3 fonts. PyMuPDF verified that every nonblank character lay strictly inside its page. Panel containment, boxed-text clearance, sibling boxes, and connectors also passed.

Figure 2 reproduced the frozen results: all eight known-support ratios were below 0.50, and the same-policy upper bounds fell from 69.68 to 43.87 for PQ and from 54.39 to 41.50 for FS.

Verification covers the standalone assets. Compiled manuscript placement remains unverified.