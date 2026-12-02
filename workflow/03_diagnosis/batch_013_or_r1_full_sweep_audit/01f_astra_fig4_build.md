Built Revision-1 Figure 4 and ran the generator end to end. All standalone preflight checks passed. [PDF](</home/erzhu419/mine_code/Auditable Coarse-to-Fine Quotient Planning/paper_or/figures/fig4_sample_size_and_calibration.pdf>) · [PNG](</home/erzhu419/mine_code/Auditable Coarse-to-Fine Quotient Planning/paper_or/figures/fig4_sample_size_and_calibration.png>) · [Generator](</home/erzhu419/mine_code/Auditable Coarse-to-Fine Quotient Planning/paper_or/figures/gen_fig4_sample_size_and_calibration.py>)

The PDF measures **458.64 × 378.00 pt**. PyMuPDF measured a minimum glyph size of **9.250 pt**. The geometry check found **0 collisions across 1,540 text pairs**. Both fonts are embedded CID TrueType, with zero Type 3 fonts.

**Experiment 5** plots all 42 verified widths. The terminal PQ widths, in cost units, are:

| Domain and terminal prefix | Tabular | p16/0.028 | p16/0.012 | p24/0.0080 | p32/0.0035 | p32/0.0125 |
|---|---:|---:|---:|---:|---:|---:|
| Fulfillment, 5M | 15.929 | 10.968 | 6.432 | **5.681** | 4.964 | — |
| 3D Bottleneck, 2.5M | 79.828 | 28.098 | — | — | — | 22.252 |

The fulfillment p24/0.0080 terminal direct logit allowance is **0.632862** cost units.

**Experiment 7** passed all **109,824 checks**, with zero violations and zero undecided. At κ = 2.00, the Track 2A / 2B width ratios are **0.225 / 0.840** for Smooth 3D, **0.330 / 0.668** for Fulfillment, and **1.132 / 1.139** for Adversarial Cliff. Smooth 3D Track 2A at κ = 1.25 is the sole 3/4 witness pass. Every cliff point has 0/4 witness passes and 4/4 GoF fallbacks.