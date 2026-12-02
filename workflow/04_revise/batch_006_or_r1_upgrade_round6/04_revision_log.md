# Paper Loop Round 6 Revision Log (`batch_006_or_r1_upgrade_round6`)

## Sources Triaged
1. **Track A (`03_web_review.md`, Gemini Web `Neon 高` Max)**: `P0=1, P1=6, P2=2` (`major_revision`)
2. **Track B (`02_codex_verify.md`, Codex `gpt-6.2-sol xhigh`, read-only)**: `P0=0, P1=6, P2=26` (`NEEDS_FIX`)
3. **Code Hub Sign-Off Reporting Precision (`04_web_code_signoff.md`, ChatGPT `6 Pro`)**: 6 Code-P2 reporting precision items

## Complete Closure Matrix

### P0 Fixes
- **`P0-1` (Internal Process / Code Leakage / Broken LaTeX — CLOSED)**:
  - Removed all internal revision labels (`Revision-1`, `migrated detailed tables`) across `sec5`, `sec6`, `ecompanion_or.tex`, and `gen_fig4_sample_size_and_calibration.py`.
  - Fixed broken Markdown backticks `` `15302` `` -> `stream~15302` in `sec6_computational_study.tex`.
  - Replaced all undefined codenames (`Track 2A/2B` -> `\texttt{KG-Known}` / `\texttt{KG-Radius}` in `sec6`, `Table 5`, `Table EC.13`, and `fig4_sample_size_and_calibration.pdf`; `SPQL` -> `portal-quotient` in `EC.3`).
  - Replaced all raw `snake_case` script/JSON tokens (`mis_kl_hi` -> `$\Delta_{\mathrm{logit}}^\pi$`; `PQ_0rd`/`FS_Krylov_0rd`/`Direct_SPLU_0rd`/`PQ_1rd`/`FS_1rd` -> clean hyphenated arm labels; `overtakes_at_K_star`/`never_faster`/`always_faster` -> English; `assumption_verified_structural`/`verified_fallback`/`empirical_unverified_premises` -> clean prose; removed `L_direct`/`L_row`/`L_sub <-> L_poly in JSON` mappings from `sec5` and `Table EC.0`).

### P1 Fixes (Track A `P1-1..P1-6` + Track B `P1-1..P1-6`)
- **`TrackB-P1-1` (Prop 5 Terminal Offset $\phi_{\mathrm{goal}}$ — CLOSED)**: Added explicit $+\phi_{\mathrm{goal}}$ into Theorem 6 (`eq:u-global-def`), Proposition 5 (`sec5`), and their proofs in `EC.3`.
- **`TrackB-P1-2` (Reachable Block Inverse — CLOSED)**: Replaced unrestricted exterior inverse $(I - \Pi_{\Xext\Xext}^\top)^{-1}$ with the reachable transient block $(I - \Pi_{\mathcal{R}^\pi\mathcal{R}^\pi}^\top)^{-1}$ in `Table EC.0` and `EC.4`.
- **`TrackB-P1-3` (Oracle Protocol Precision — CLOSED)**: Distinguished snapshot replay (confirmation), serialized/deserialized candidate verification (supplementary/scaling/timing/calibration/structural-row/Sioux Falls), and direct in-memory interval verification (coupled lower-bound and constrained-policy suite) in `sec6` and `EC.4`.
- **`TrackB-P1-4` & `TrackA-P1-1` (Timing Reconciliations & Honest Speed Framing — CLOSED)**:
  - Qualified 0-polish `PQ` vs 1-round `FS` comparisons explicitly in `sec6.1`, `sec6.2`, and `Table EC.4`.
  - Labeled confirmation `14.11 -> 8.35 s` (`1.689x`) and `Table EC.10` `6.76 -> 5.66 s` accurately as *certified policy-solve latency* (including upper certification & candidate selection).
  - Reconciled `Table EC.10` vs `Table EC.14` at $N\approx 15.6\text{k}$ (the baseline zero-round `FS` wrapper executes an initial `~1.10 s` row-KL Bellman pass stripped out in `Table EC.14`), Fulfillment `2.09%` architectural dock portals vs `8.89%` flux-graph spectral separator, and `Table 3` vs `Table EC.6` (single-threaded cluster runtime + `0.3%` LAPACK Nyström shift at identical `V*=21.036`).
- **`TrackB-P1-5` (Exp 6 Upper vs Total Certification Denominators — CLOSED)**: Clarified `7.86 s` / `16.08 s` as upper-certificate evaluation alone (`90.5%`–`93.8%` of certified-policy time, `92.54%` at $30\text{k}$; adding lower-bound solves `3.28 s` / `8.72 s` gives `11.14 s` / `24.80 s` total certification, `95.0%` of full-query time at $30\text{k}$) in `sec6.3`, `sec7.1`, and `Table EC.14`.
- **`TrackB-P1-6` (Exp 5 Caption — CLOSED)**: Changed "eliminates the logit-misspecification floor" to "sharply reduces the deterministic logit-misspecification floor".
- **`TrackA-P1-2` (Missing Specs + Conditional Coverage Lemma — CLOSED)**: Added full zero-oracle prefix/suffix calibration equations (including smooth-regime ceilings binding in `8/24`, `12/24`, `20/24` arms) + formal **Lemma EC.6.1** ($\Prob(E_{\mathrm{cert}}^c \mid C_{\mathrm{cal}}) \le \delta$ whenever $\Prob(C_{\mathrm{cal}}) > 0$), full Sioux Falls 24-node/76-link $\to N=2{,}498$ state lifting specification, and expanded `Table EC.5` to cover Sioux Falls, U-Corridor, $47^3$, Exp 5 ladder, and Exp 7 calibration.
- **`TrackA-P1-3` (Missing Math Definitions — CLOSED)**: Printed closed-form Robbins normal-mixture $\Delta_{\mathrm{mis}}$ in `EC.2.2` (`eq:ec-delta-mis`), defined $\widehat{d}_{ij}$ in Prop 6(b) (`sec5.2`), and printed exact participation-ratio $d_{\mathrm{eff}}(P)$ and top-$k$ spectral energy $E_k(P)$ in `sec5.2` (`eq:eff-rank`) and `Table EC.0`.
- **`TrackA-P1-4` (Prop 5 / Exp 5 / Exp 8 Analytical Clarity — CLOSED)**: Added `L_base` column and unconstrained-lower / data-dependent $\hat{p}$-class scope notes for Prop 5 (`sec5.1`, `sec6.2`, `Table EC.7`); added bias-variance crossover remark and disclosed mid-sweep `0.0080` tolerance adjustment for Exp 5 (`sec6.3`); defined `matched` vs `polished` candidate pools explaining Fulfillment `FS` `0.0% -> 59.4%` MAP jump (`sec6.1`, `Table EC.6`).
- **`TrackA-P1-5` (Rebuilt Table 5 — CLOSED)**: Split `Table 5` cleanly into separated `KG-Known / KG-Radius` paired widths (equal-weight stream means $\pm$ sample SD across 4 streams) and reconciled `64,704` tabulated structural passes + `45,120` full-horizon tabular reference passes `= 109,824` total passes.
- **`TrackA-P1-6` (De-AI & Forensic Scrub — CLOSED)**: Scrubbed `post-seal`, `64/64 structural jobs`, `frozen baseline`, `576 method-tagged`, `cryptographic`, `historical 2D ledger`, `np.exp`, `nextafter`, `libm`, `mpmath.iv`, `ftol`/`gtol`, `L_code`, `C_P`, and repetitive oracle boilerplate.

### P2 Fixes (Track A `P2-1..P2-2` + All 26 Track B P2s + Code-P2s)
- Fixed all 10 rounding discrepancies (`40.506`, `11.608` × 2, `+0.014`, `1.356`, `14.49`, `10.74`, `272.70`, plus exact rebuilt Table 5 values).
- Fixed all notation collisions and math precision items: $G \to g_{\mathrm{norm}}$ in `EC.2.2`, $m \to p_q$ in `§4.1`, $\mathcal{R} \to \mathcal{R}^\pi$ in `EC.3`, $K_i(\mu) \to \kappa_i(\mu)$ in `EC.3`, $L_{\mathrm{low}}$ vs $L_{\mathrm{base}}$, Prop 6 $R_T = 0$ and $U_k = I_{d_\theta}$ for $k = d_\theta$, 2D vs 3D/4D polytope verification wording in `EC.3`, Prop 5 admissible-class inclusion in `EC.3`, $\sigma_{\mathrm{noise}}$ vs certified $\sigma_q$ in `Table EC.5`, removed unused $d_{\mathrm{eff}}(q)$ and $K_{\max}(N)$ from `Table EC.0`, fixed `EC.0--EC.6` -> `EC.1--EC.6`, moved `18` unseparated edges note from `§3.1` to `§6.1`, updated `"prior cohort"` pointers, cited exact `Table EC.1`–`EC.14`, explained Sioux Falls `KG-Radius` $L = 3.078$ and `Table EC.8` $U = \min\{\Uglob, \Urow\}$, fixed Fig 3(b) 3D-scales Krylov qualification, fixed `K=1` (`1.033x–1.074x`) vs `K>=24` (`1.45x–1.58x`) and `3.33 s` solver init vs `3.32 s` portal setup, fixed Exp 7 witness denominators (`56/84`, `55/84`, `55/84`, "all prespecified acceptance targets passed"), credited Transportation Networks for Research (Core Team, TNTP format), moved stray sentence out of `§7.3`, and stripped curator comments from `references.bib`.

## Post-Edit Verification Results
- `pdflatex` + `bibtex` on `main_or.tex` & `ecompanion_or.tex`: **0 errors, 0 warnings, 0 overfull hboxes**.
- `main_or.pdf`: **44 total pages (`pp. 39–42` References = 4 pages -> $\le 40$ chargeable pages)**; `ecompanion_or.pdf`: **28 pages**.
- `sec1_introduction.tex`: **0 `$` signs / math delimiters**; Abstract: **194 words**.
- `paper_or/generate_or_figures.py --check-compiled`: **5/5 figures PASS** (`min glyph 9.250278 pt`, 0 collisions; `fig4` legend updated to `KG-Known` / `KG-Radius`).
- Forbidden-token scan across `main_or_flat.tex`, `ecompanion_or.tex`, `references.bib`: **0 hits**.
