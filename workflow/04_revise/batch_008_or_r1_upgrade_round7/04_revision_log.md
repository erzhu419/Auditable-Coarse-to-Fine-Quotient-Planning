# Paper Loop Round 7 Revision Log (`batch_008_or_r1_upgrade_round7`)

## Summary of Round 7 Audits
- **Track A (`03_web_review.md`, Gemini Web `Neon 高`)**: `P0=0, P1=2, P2=6` (`VERDICT: minor_revision`)
- **Tier-S Kill-Argument (`03b_gpt6pro_kill_argument.md`, ChatGPT `6 Pro`)**: `P0=0, P1=2, P2=6` (`VERDICT: minor_revision`)
- **Track B (`02_codex_verify.md`, local read-only Codex `gpt-6.2-sol xhigh`)**: `P0=0, P1=1, P2=1` (`VERDICT: NEEDS_FIX`)
- **Union of Blocking P1 Defects**: 3 tiny text/proof repairs (0 experiments needed, 0 core theorem failures).

## Blocking P1 Closures
1. **`R7-P1-1` (`Lemma EC.6.1(b)` Filtration Split — Triple-Model Catch)**:
   - Updated `paper_or/ecompanion_or.tex` (`Lemma EC.6.1` statement & proof) and aligned `paper_or/sections/sec6_computational_study.tex` (§6.4).
   - Explicitly decomposed $E_{P,\mathrm{cert}} = E_{P,\mathrm{post}} \cap E_{P,\mathrm{early}}$ under `KG-Radius` into post-warm-up processes ($t > T_1$, budget $\delta_{\mathrm{KG}} + \delta_{\mathrm{unobs}, 1}$, conditioned on $\mathcal{F}_{T_1}$) and full-suffix tabular safeguards ($t > T_{\mathrm{cal}}$, budget $\delta_{\mathrm{row\text{-}KL}} + \delta_{\mathrm{CP}} + \delta_{\mathrm{unobs}, 0}$, conditioned on $\mathcal{F}_{T_{\mathrm{cal}}}$), yielding the exact counterexample-proof bound:
     $$\Prob(C_{\mathrm{cal}} \cap E_{\mathrm{cert}}^c) \le \delta_q\Prob(C_{q,\mathrm{cal}}) + (\delta_{\mathrm{KG}} + \delta_{\mathrm{unobs}, 1})\Prob(C_{P,\mathrm{cal}}) + (\delta_{\mathrm{row\text{-}KL}} + \delta_{\mathrm{CP}} + \delta_{\mathrm{unobs}, 0}) \le \delta.$$
2. **`R7-P1-2` (Theorem 2(a)/(c) Sub-Stochasticity, Survival-Weight, and Extended-Value Hypotheses)**:
   - Updated `paper_or/sections/sec3_portal_quotient.tex` (Theorem 2(a, c)) and `paper_or/ecompanion_or.tex` (`EC.1.5`) with the extended-value convention $-\lambda \log 0 := +\infty$ and the explicit hypothesis *"with sub-stochastic row $\underline{p}_i$ ($\sum_{j \in \mathcal{D} \cup G} \underline{p}_{ij} \le 1$) supported on certified transitions satisfying $\underline{p}_{ij} \ge \underline{M}_{ij}/\underline{\beta}_i$ and $\underline{\beta}_i \le e^{-q_{\min}/\lambda}$"*, explicitly invoking Gibbs' inequality for sub-stochastic rows ($\DKL(\hat{\pi}_i \,\|\, \underline{p}_i) \ge 0$).
3. **`R7-P1-3` (Remove Fixed-Basis Necessity Overstatement in Sample-Size Scaling)**:
   - Updated `paper_or/sections/sec6_computational_study.tex` (§6.3) and `paper_or/sections/sec7_insights_and_conclusion.tex` (§7.1 Insight 2) to report the exact empirical/structural mechanism: fixed-basis width still shrinks substantially with $T$ ($24.98 \to 10.97$ in fulfillment; $38.80 \to 28.10$ in 3D), while $\Delta_{\mathrm{logit}}^\pi$ contributes a persistent additive floor inside $\Uglob$ that flattens observed log-log decay and is sharply reduced by co-refining structural basis resolution and certified tolerance.

## Nonblocking P2 Polish Closures
- **Codex P2-1**: Updated Sioux Falls `KG-Known` transition whitened norm bound in §6.2 from $\le 0.6460$ to strictly outward-rounded $\le 0.6461$ ($0.6460$ rounded; ledger exact `0.6460289...`) and $\le 0.1831$ / $\le 0.0045$.
- **6 Pro P2-2**: Added explicit full-log symmetric $\mathrm{Dirichlet}(\alpha_0 = 0.5)$-multinomial row-KL radius formula and one-sided Clopper--Pearson summable spending schedule $\alpha^{\mathrm{CP}}_{i,j,n} = \delta_{\mathrm{CP}}/[N d_{\mathrm{ub}} n(n+1)]$ in `EC.2.4`, plus the trivial $p^*_{ij} = 1$ boundary convention in `EC.2.3`.
- **6 Pro P2-3**: Made the positive-floor ($l_{ij} > 0$) simple shortest-path fallback and its finite upper endpoint $\phi_{\mathrm{goal}} + \sum_{(i,j)\text{ on path}}(q_{\mathrm{hi}, i} - \lambda\log l_{ij}) < \infty$ explicit in Algorithm 1 (§5.3) and `EC.3.5` (Proof of Corollary 1).
- **6 Pro P2-4**: Disclosed the exact common offline statistical initialization time (`6.47 s`, `31.50 s`, `86.97 s` at $N = 2{,}583$, $15{,}587$, $29{,}974$ from `exp6_pq_scale_crossover.json`) in `Table EC.14` caption, reconciling Panel A solver-only `Setup` with Panel B `[Full Query]` finite-batch speedups (`1.451x` at $K=24$, `1.514x` at $K=100$) to 3 decimals.
- **6 Pro P2-5 & P2-6**: Qualified `"empirical spectral-rank barrier for low-dimensional active-subspace relaxations"` and `"tested constrained operational rules (while providing simultaneous coverage for arbitrary feasible policies)"` in §7.1.
- **Neon 高 P2-1..P2-6**: Replaced residual harness/pipeline phrasing (`Table EC.5`, `Table EC.2`, §6, §7.3); aligned $\lambda_q \to \kappa_q$ and defined $(G_c, V_c, b_c)$ (`EC.6`) and $h$ (§6); replaced `"exact rational"` with `"integer break-even query threshold"` (`Table EC.0`, `Table EC.14`); aligned `23.4--23.5%` / `23.5% (PQ) / 23.4% (FS)` across Abstract, §1, Fig 4, and §7.2; broke marathon parenthetical sentences in §6.3–§6.4; replaced `\texttt{not\_certifiable}`/`\texttt{certificate\_unavailable}` with `\textsc{NotCertifiable}`/`\textsc{CertificateUnavailable}`; renamed internal labels (`eq:prefix-iia-*`, `tab:zero-oracle-calib`, `tab:ec-struct-row/sample-scaling/calib-ratios/scale-crossover`); cleaned `% Verified via` comments and stale counts from `references.bib`.

## Compiled Verification Gates (All PASS)
- `paper_or/main_or.pdf`: **44 pages (40.0 chargeable pages; pp. 39–42 pure References, pp. 43–44 Tables 1–5)**, `604.4 KB`, **0 errors, 0 warnings, 0 overfull hboxes**.
- `paper_or/ecompanion_or.pdf`: **29 pages**, `457.0 KB`, **0 errors, 0 warnings, 0 overfull hboxes**, `Table EC.0`–`EC.14`, `Figure EC.1`, `Lemma EC.6.1` all verified.
- Abstract: **193 whitespace / 199 alpha-math1 words** ($\le 200$); `sec1_introduction.tex`: **0 `$` signs / math environments**; BibTeX: **44/44 cited, 0 missing/uncited**; Forbidden-token scan: **0 hits**; `generate_or_figures.py --check-compiled`: **5/5 PASS** (`min glyph 9.250278 pt`).
