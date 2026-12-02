Upgraded the Figure 3 generator and added the unified driver. The diagnostic Figure 3 passed with **zero detected collisions**, a **9.250 pt** minimum glyph size, and `emb=yes` for both CID TrueType fonts. The repository Figure 3 PDF still matches its committed hash. [Diagnostic PDF](/tmp/test_fig3_out/fig3_conservatism_and_gap.pdf) · [PNG preview](/tmp/test_fig3_out/fig3_conservatism_and_gap.png)

```text
fig3_conservatism_and_gap: 44 text artists, 946 text pairs, geometry passed
fig3_conservatism_and_gap.pdf: 458.64001 x 374.39999 pt, 327 nonblank glyphs, minimum 9.250 pt, 2 embedded fonts, no Type 3
```

Exact arithmetic confirmed **K = 129** as the first PQ win against Direct-SPLU at **29,973.5 mean states**. The other five diagnostic comparisons had no PQ win. Panel c reproduced the independent cost and transition shares of **27.2% / 72.5%** for PQ and **27.1% / 72.9%** for FS.

The requested `--check-compiled --only fig1,fig2,fig4,fig_ec1` run exited **0**.

```text
main_or.pdf p.11 fig1: 346 nonblank glyphs, minimum 9.250278 pt, floor 9.0 pt, labels and containment passed
main_or.pdf p.28 fig2: 308 nonblank glyphs, minimum 9.250278 pt, floor 8.5 pt, labels and containment passed
main_or.pdf p.34 fig4: 503 nonblank glyphs, minimum 9.250278 pt, floor 8.2 pt, labels and containment passed
ecompanion_or.pdf p.23 fig_ec1: 376 nonblank glyphs, minimum 9.250278 pt, floor 8.2 pt, labels and containment passed
```

All five builders also passed together in a temporary checkout using the diagnostic ledger. Five synthetic Figure 3 renders exercised every crossover regime and both above-grid boundaries. Twelve invalid-input cases were rejected. The compiled checker passed nested, repeated Form placements and detected an undersized glyph, a glyph crossing its Form boundary, and a changed label.

Production Figure 3 and its compiled verification remain pending the clean SciPy 1.15.3 ledger.