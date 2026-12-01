# SIAM SISC LaTeX Submission Package

Self-contained LaTeX conversion of [`../MANUSCRIPT_CORE_DRAFT.md`](../MANUSCRIPT_CORE_DRAFT.md) (including all `R675`, `R7A/v14`, and GPT 6.2 Astra numerical, citation, and scoping updates).

## Files

- `main_sisc.tex` — Complete manuscript source (Theorems 1–2, Propositions 1–4, Lemma 1, Remark 1, Algorithm 1, Tables 1–6, Figures 1–2, Appendices A–C). Compiles out-of-the-box on standard TeX Live via `article`, with a 3-step header block for swapping in official `siamart220329.cls` + `siamplain.bst` when uploading to SIAM SISC.
- `references.bib` — All 38 BibTeX entries cited in the manuscript.
- `figures/` — Exact published figures (`m233_fig1_mechanism_and_counterexamples.png`, `m233_clean_isolation_summary.png`).
- `Makefile` — Automated `latexmk -pdf -bibtex` build + `main_sisc.log` zero-warning/error gate.
- `main_sisc.pdf` — Compiled PDF output.

## Build & Verify

```bash
make all
```

Also keeps `../quotient_phase2/*.py` (`e6ea565b...`) and all 13 `../quotient_phase2/*.json` archives 100% untouched:

```bash
python3 -B ../reproduce/run.py check
```
