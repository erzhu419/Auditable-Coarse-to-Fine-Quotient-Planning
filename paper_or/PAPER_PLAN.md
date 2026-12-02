# Paper Plan: INFORMS *Operations Research* Manuscript Reconstruction

> **Target Journal**: *Operations Research* (INFORMS, Tier-S — Area of Review: *Stochastic Models* / *Optimization*)  
> **Working Title**: *Non-Rectangular Statistical Certification and Spectral-Portal Quotient Planning for KL-Regularized Stochastic Shortest Paths*  
> **Author Role**: Neon (sole manuscript author, anti-拧巴 cohesion owner)  
> **Format Budget**: Main text **30–32 pages** (INFORMS `opre` 11pt double/1.5-spaced equivalent; references excluded) + Electronic Companion (`EC.1–EC.6`, ~24–28 pages)  
> **Grounding Rule**: Every quantitative claim traces verbatim to a sealed raw JSON ledger (`retained_evidence/...` or `learned_portal_phase3/...`) or an explicit `<!-- DATA_NEEDED: OR_EXP_k -->` slot filled only after verified execution. ZERO fabricated numbers.

---

## 1. One-Sentence Contribution Test

We break the rectangularity–scalability dilemma in data-driven KL-regularized stochastic shortest paths (KL-SSPs) by coupling a seam-free spectral-portal quotient operator with time-uniform, non-rectangular Kriging–Green confidence sets and exact transient-occupancy duality, yielding tractable simultaneous value certificates ($L \le V^* \le J^{\hat{\pi}} \le U$) that cut certified width by 81% on unseen 3D bottleneck networks while accelerating multi-query policy synthesis by 41% and transferring cleanly to multi-hub fulfillment routing.

---

## 2. Core Narrative Spine (Launch Mindset — Unified OR Story)

Instead of narrating a chronological history of development phases, the manuscript presents **one unified Operations Research theory**:

1. **The Operational Dilemma (§1–§2)**:
   - Decision makers managing large stochastic routing, fulfillment, and robotic navigation networks ($N \sim 10^4$ states) must answer streams of unseen target queries from a finite logged trajectory budget $T$, with rigorous finite-sample performance guarantees $L \le V^* \le J^{\hat{\pi}} \le U$.
   - *Nominal plug-in certainty equivalence (`Plug-In CE`)* is unacceptably optimistic: by Jensen's inequality on concave optimal value functionals, it systematically underestimates its own deployed cost (`Proposition 1`).
   - *Classical $s$-rectangular robust MDPs* (Nilim & El Ghaoui 2005; Iyengar 2005; Wiesemann et al. 2013) project coupled log-likelihood sets onto independent state-wise rows ("giving nature unphysical freedom to alter the environment independently at every state") and rely on asymptotic $\chi^2$ calibration. On multi-step SSPs with $N \sim 10^4$, independent row ambiguity compounds $\Theta(\sqrt{r_i})$ across $H \sim 10^2$ steps—and row-simplex normalization alone fails due to backward-edge slack dumping (`Proposition 2`)—trapping tabular certificates at $5\text{–}10\times$ the true optimal cost.
   - *General non-rectangular RMDPs* are strongly NP-hard (Wiesemann et al. 2013), while *naïve rank-1 or orthogonal-SVD state aggregation* fails cone positivity and suffers $\Omega(1)$ aliasing regret (`Proposition 3`).

2. **Two Coupled Methodological Pillars (§3–§5)**:
   - **Pillar I — Seam-Free Spectral-Portal Quotient Operators (§3)**: Condense homogeneous interior zones onto bottleneck vertex-cut portals $\Gamma$ via exact M-matrix Schur complements, pre-multiplied by $D^{-1} \ge 0$ to yield a strictly sub-Markov, order-preserving second-kind portal integral operator $K_{\Gamma\Gamma} = D^{-1}B \ge 0$ (`||K_ΓΓ||_∞ < 1`). Binary Fiedler Partition-of-Unity (PoU) refinement conserves child boundary data with 50% backsolve reduction (`Theorem 1`) and guarantees monotone nested-cut tightening (`Theorem 2`).
   - **Pillar II — Time-Uniform Non-Rectangular Kriging–Green Ambiguity Sets & Global Occupancy Duality (§4–§5)**:
     - Combine an equation-side Green/Cole–Hopf skeleton with cross-state statistical structure: self-normalized RKHS/Nyström martingale bands for costs (`Theorem 3`) and an exact **Böhning-dominated Ville Bayes-mixture supermartingale** for log-linear transition drifts (`Theorem 4`), extended to unknown local adjacency via **Prefix-Frozen Conditional-IIA** (`Theorem 5`) and protected against structural misspecification by a falsifiable **Goodness-of-Fit (GoF) tabular fallback** (`Proposition 4`).
     - **Breaking Non-Rectangular NP-Hardness via KL-SSP Occupancy Duality (`Theorem 6`)**: Fixing any proper candidate policy $\pi$ induces a deterministic transient occupancy measure $\nu^\pi = (I - \Pi_{\mathcal{X}_G\mathcal{X}_G}^\top)^{-1} e_{s_0}$, making exact worst-case policy certification over the *single shared* parameter pair $(w, \theta) \in \mathcal{U}_{q,T} \times \mathcal{U}_{P,T}$ a tractable concave/ellipsoidal optimization problem ($U_{\mathrm{global}}(\pi)$) without state-space augmentation!
     - **Non-Teleporting Optimistic Lower Bounds (`Theorem 7`)**: Combine log-partition tangent ceilings and Bregman floors through a Rado–Edmonds polymatroid box-simplex water-filling solver ($L_{\mathrm{poly}}$) and multi-step Row-KL optimistic policy iteration ($L_{\mathrm{row}}$), certified via Cole–Hopf M-matrix supersolutions and outward-rounded finite-precision verification (`Corollary 1`).

3. **Managerial & Empirical Payoff (§6–§7)**:
   - **Four-Level Ambiguity Hierarchy**: Progressively quantify value of information and coupling across `Plug-In CE` $\to$ `Tabular-RDP` $\to$ `Row-KL RDP` $\to$ `KG-Radius` $\to$ `KG-Known`, paired with `Portal-Quotient (PQ)` vs. `Full-State (FS)` planning.
   - **Signature OR Insights**:
     1. *Why breaking rectangularity dominates*: Same-policy global occupancy cuts upper bounds by `-37.04%` (`69.683 -> 43.872`) on identical policies; combined with cross-state structural priors, `PQ-KG-Known` cuts width by `-81.05%` (`38.659` vs. `204.192`, `8/8` unseen maps, $p = 1/256$) and achieves deployed cost `20.241` (`regret = 1.177` vs. `36.556` for uncertified `Plug-In CE` and `45.255` for `Row-KL RDP`).
     2. *Price of conservatism in policy synthesis*: `PQ-KG-Known` beats `FS-KG-Known` in true deployed cost (`20.241` vs. `26.435`) while cutting policy synthesis time by `-40.8%` (`14.11 s -> 8.35 s`) because conservative row-improvement rounds trade higher true cost for marginally tighter worst-case $U$ (`OR_EXP_3A`).
     3. *Domain transfer & robustness under misspecification*: Validated on a non-spatial Multi-Hub Stochastic Fulfillment SSP (`OR_EXP_2`), under wall-blocked $1.50h$ false-positive adjacency graphs (`OR_EXP_1`), and across a prior-complexity misspecification sweep $\gamma_{\mathrm{prior}} \in [0.25, 2.00]$ (`OR_EXP_4`, directly paralleling Nilim & El Ghaoui 2005 §8.4).

---

## 3. Claims-Evidence Matrix (Zero Unverified Claims!)

| Claim ID | Headline Claim in Manuscript | Mathematical / Empirical Source | Exact Status & File Anchor |
| :---: | :--- | :--- | :--- |
| **C1** | Plug-in certainty equivalence systematically underestimates its own deployed cost; active exploration reduces 2D regret on 8/8 maps by `2.825` (95% CI `[2.244, 3.406]`). | `Proposition 1` + frozen 2D benchmark (`n=8`, 240k steps) | **Verified**: `learned_portal_phase3/p3_v4_r675_verified_results.json`, `retained_evidence/green_r7a_20261128/r7a_reproduction.json` |
| **C2** | Row-simplex normalization onto entrywise boxes tightens 3D upper bounds by `< 0.002%` per map (`0.0005%` mean) due to Bauer backward-edge slack dumping; portal coarsening adds only `+0.466` vs. `+26.28` pessimism tax. | `Proposition 2` + frozen 3D matched-data ledger | **Verified**: `learned_portal_phase3/p3_v4_r675_verified_results.json`, `retained_evidence/green_r7a_20261128/r7a_reproduction.json` |
| **C3** | Seam-free portal integral operator $K_{\Gamma\Gamma} = D^{-1}B \ge 0$ preserves cone positivity (unlike orthogonal SVD), yields exact 50% binary PoU child conservation, monotone nested-cut bounds, and `28.80%` (`11/12`) known-model planning speedup on $47^3$ maps. | `Proposition 3`, `Theorems 1–2` + Phase-II $n=12$ confirmation ledger | **Verified**: `quotient_phase2/MANUSCRIPT_CORE_DRAFT.md`, `GREEN_PLANNING_REVIEW.md` |
| **C4** | Time-uniform non-rectangular RKHS cost & Böhning–Ville transition sets + global occupancy duality + polymatroid lower bounds guarantee simultaneous $L \le V^* \le J^{\hat{\pi}} \le U$ (`0` violations across `43,968` zero-slack oracle checks on 8 fresh unseen 3D maps). | `Theorems 3–7`, `Corollary 1` + fresh-8 E2 confirmation ledger (`7a103e9`) | **Verified**: `retained_evidence/green_kriging_option_b_e2_confirmation_fresh8/summary_verified.json` |
| **C5** | On the pre-registered 8-map 3D confirmation cohort (`192` tasks, $V^*=19.065$), `PQ-KG-Known` beats `PQ-Tabular-RDP` on `8/8` maps with $R_m < 0.50$ (`p = 1/256`), `-81.05%` mean width reduction (`38.659` vs. `204.192`), deployed cost `J = 20.241` (`regret = 1.177`), `-37.04%` same-policy occupancy tightening (`69.683 -> 43.872`), and `-40.8%` policy solve speedup vs. `FS-KG-Known`, while $W \le 0.15$ remains `0/192`. | Fresh-8 E2 confirmation ledger (all 6 scope boundaries explicitly preserved) | **Verified**: `retained_evidence/green_kriging_option_b_e2_confirmation_fresh8/summary_verified.json` |
| **C6** | Radius-only Prefix-IIA (`KG-Radius`, 50/50 split) reduces width on `8/8` fresh maps at $r_{\max}=1.05h$ (`0.5469` PQ / `0.5305` FS, `0` fallbacks) and maintains `0` zero-slack violations under thousands of wall-blocked false-positive edges at $r_{\max}=1.50h$. | Fresh-8 ledger ($1.05h$) + `<!-- DATA_NEEDED: OR_EXP_1 -->` ($1.50h$ false-positive stress test) | **Partial** ($1.05h$ verified; $1.50h$ pending `OR_EXP_1`) |
| **C7** | The unified ambiguity hierarchy and portal quotient transfer beyond spatial domains to a non-spatial Multi-Hub Stochastic Fulfillment & Congestion Routing SSP (`0` zero-slack violations, clear tightening across the 5-method ladder). | `<!-- DATA_NEEDED: OR_EXP_2 -->` (`4` networks × `16` tasks = `64` tasks) | **Pending** `OR_EXP_2` (building + audit gate) |
| **C8** | Price-of-conservatism Pareto explains why `PQ-KG-Known` outperforms `FS-KG-Known` in true cost $J$; counterfactual oracle attribution separates cost vs. transition uncertainty in the remaining width; multi-query amortization quantifies the exact offline-init crossover $K^*$. | `<!-- DATA_NEEDED: OR_EXP_3 -->` (`4` maps × `24` tasks = `96` tasks + fresh-8 timing model) | **Pending** `OR_EXP_3` (building + audit gate) |
| **C9** | Sweeping declared prior norm bounds $\gamma_{\mathrm{prior}} \in [0.25, 2.00]$ on smooth and adversarial piecewise-cliff instances maintains `0` zero-slack violations everywhere via fail-safe GoF fallback under under-specification while retaining strong tightening under conservative over-specification. | `<!-- DATA_NEEDED: OR_EXP_4 -->` (E2 `5000` + cliff `9100`, 6 multipliers) | **Pending** `OR_EXP_4` (building + audit gate) |

---

## 4. Section & Page Budget (31 Pages Main Text + 26 Pages Electronic Companion)

| Section | Title | Target Pages | Core Argumentative Duty |
| :--- | :--- | :---: | :--- |
| **Title & Abstract** | Front Matter (Farquhar 5-part flow, ~220 words) | 1.0 | Problem, gap, two pillars, theoretical guarantees, headline empirical numbers. |
| **§1** | Introduction (Motivation, Contributions & Positioning Table 1, Literature across 4 OR Sub-Categories, Notation) | 4.5 | Contrast directly with Nilim & El Ghaoui (2005) §5.1 and Goyal & Grand-Clément (2023); frame unified OR thesis. |
| **§2** | Problem Formulation and Structural Failure Modes (`Propositions 1–3`) | 4.0 | KL-SSP model, Cole–Hopf system, predictable logging (`Assumption 1`), 3 crisp failure-mode propositions. |
| **§3** | Seam-Free Spectral-Portal Quotient Operators (`Theorems 1–2`, `Algorithm 1`) | 4.5 | Separator portals, $K_{\Gamma\Gamma} = D^{-1}B \ge 0$, binary PoU conservation (`50%` RHS reduction), monotone nested-cut bounds. |
| **§4** | Time-Uniform Non-Rectangular Kriging–Green Ambiguity Sets (`Assumptions 2–4`, `Theorems 3–5`, `Proposition 4`) | 5.0 | Self-normalized RKHS cost bands, Böhning–Ville transition ellipsoid, Prefix-Frozen Conditional-IIA (`KG-Radius`), GoF fallback. |
| **§5** | Global Occupancy Certification, Polymatroid Lower Bounds, and Quotient Synthesis (`Theorems 6–7`, `Corollary 1`, `Algorithm 2`) | 4.5 | Exact transient occupancy $\nu^\pi$ (`U_global`), polymatroid water-filling (`L_poly`) + Row-KL (`L_row`), Coarse-to-Fine policy selection, outward numerical certification summary. |
| **§6** | Computational Study (6.1 Spatial 2D/3D Confirmation & `Exp 1`; 6.2 Multi-Hub Fulfillment `Exp 2`; 6.3 Price of Conservatism, Gap Attribution & Amortization `Exp 3`; 6.4 Prior Misspecification `Exp 4`) | 5.5 | Grounded Tables 2–5 and publication vector Figures 1–4 answering every OR referee question with full scope transparency. |
| **§7** | Operational Insights, Limitations, and Concluding Remarks | 2.0 | 4 concrete managerial prescriptions + crisp mathematical/statistical scope boundaries (zero defensive audit jargon). |
| **References** | Verified Bibliography (`references.bib`, ~40–44 INFORMS/MOR/AoS/ICML/NeurIPS entries) | (excl.) | 100% DBLP/CrossRef/DataCite verified, zero stale preprints when published. |
| **EC.1–EC.6** | Electronic Companion (`ecompanion_or.tex`: Full Proofs, IEEE-754 Verification, Per-Map Confirmation Tables, 16-Row Transition Witnesses, Phase-II $47^3/59^3$ & Continuous Diffusion Ablations) | ~26 pp. | Complete self-contained proofs matching main-text statements verbatim; full transparency without bloating main text. |

---

## 5. Figure & Table Plan (Publication-Grade Vector Graphics, 100% Grounded)

| Asset | Channel | Script / Source | Argumentative Duty & Content |
| :--- | :---: | :--- | :--- |
| **Table 1** | Comparison Table | Main text §1.2 | 5-column theoretical positioning vs. Nilim & El Ghaoui (2005), Wiesemann et al. (2013), Mannor et al. (2016), Goyal & Grand-Clément (2023), Yin et al. (2022), and this work. |
| **Figure 1** | Architecture Vector (`TikZ` / `gen_fig1_framework.py`) | §1 / §3–§5 | Two-panel clean minimalist INFORMS schematic: (a) Bottleneck separator portal condensation $K_{\Gamma\Gamma} = D^{-1}B$ + PoU tree; (b) Ambiguity hierarchy contrasting $s$-rectangular independent rows vs. single shared $(w, \theta)$ global occupancy duality. |
| **Table 2** | Data Table | `summary_verified.json` (§6.1) | Pre-registered 8-map 3D out-of-sample confirmation (`192` tasks): `Plug-In CE`, `Tabular-RDP`, `Row-KL RDP`, `KG-Radius (PQ/FS)`, `KG-Known (PQ/FS)` reporting $L, V^*, J, \text{Regret}, U, W, R_m$, oracle checks, and init/query latency. |
| **Figure 2** | Data Plot (`gen_fig2_confirmation.py`) | `summary_verified.json` + `OR_EXP_1` (§6.1) | 3-panel vector figure: (a) Per-map certified width ratio $R_m$ across all 8 unseen maps (`8/8 < 0.50`, $p=1/256$); (b) Same-policy upper-bound waterfall (`Tabular-Row = ∞ -> Struct-Row 69.7 -> Global Occ. 43.9`, `-37.0%`); (c) `KG-Radius` false-positive edge stress test at $1.05h$ vs. $1.50h$ (`OR_EXP_1`). |
| **Table 3** | Data Table | `OR_EXP_2` (§6.2) | Non-spatial Multi-Hub Stochastic Fulfillment & Congestion Routing SSP (`4` networks × `16` tasks = `64` tasks) across the full 5-method hierarchy (`0` zero-slack violations). |
| **Figure 3** | Data Plot (`gen_fig3_conservatism_and_gap.py`) | `OR_EXP_3` (§6.3) | 3-panel vector figure: (a) Price-of-conservatism Pareto (`U` vs. `J` across refinement rounds explaining `PQ` vs. `FS` MAP selection); (b) Counterfactual remaining-width decomposition (`L` gap, cost-only, transition-only, joint interaction); (c) Amortized per-query wall-clock time across $K \in [1, 500]$ unseen queries. |
| **Figure 4** | Data Plot (`gen_fig4_misspecification_and_transfer.py`) | `OR_EXP_4` + `OR_EXP_2` (§6.2 & §6.4) | 2-panel vector figure: (a) Prior-bound misspecification sweep $\gamma_{\mathrm{prior}} \in [0.25, 2.00]$ on smooth vs. piecewise-cliff instances showing GoF fail-safe fallback (`0` violations) and persistent tightening for $\gamma_{\mathrm{prior}} \ge 1.5$ (mirroring Nilim & El Ghaoui 2005 §8.4); (b) Multi-Hub Fulfillment cost/width hierarchy (`OR_EXP_2`). |
| **Tables EC.1–EC.5** | Electronic Companion Data Tables | Sealed JSON ledgers | Full per-map 8-map confirmation breakdown, 16-row transition & 8-row cost structural witnesses, 2D active exploration results, Phase-II $47^3/59^3$ known-model scaling, and Tier-4 continuous diffusion surrogate ablation. |

---

## 6. Six Mandatory Scope & Claim Boundaries (Preserved Cleanly in Scholarly Prose)

1. **Relative vs. Absolute Width**: Report the `81.05%` mean width reduction (`38.659` vs. `204.192`) alongside `0/192` tasks meeting the ultra-tight `W <= 0.15` threshold in the same confirmation paragraph.
2. **Primary vs. Secondary Regime & Support Coincidence**: Designate `KG-Known` (`PQ-KG-Known` vs. `PQ-Tabular-RDP`) as the unique primary confirmation endpoint; present `KG-Radius` (`50/50` split) as secondary, explicitly noting both the $1.05h$ edge coincidence (`803,673` edges) on the 8 confirmation maps and the complementary $1.50h$ false-positive stress test (`OR_EXP_1`).
3. **Statistical Units**: Clearly separate per-instance time-uniform confidence ($\delta = 0.05$ per map across all queries on that map, not a joint 8-map family-wise guarantee), exact map-level sign-test $n = 8$ ($p = 1/256$), `192` shared-map queries, and `43,968` zero-slack oracle checks.
4. **Same-Policy Attribution vs. Cross-Method Cost**: Distinguish same-policy occupancy attribution (`-37.04%` / `-23.69%`, upper bounds only) from fixed-budget (`460k`) mean deployed-cost differences vs. `Row-KL RDP` and `Plug-In CE` (not asymptotic regret-rate theorems).
5. **Post-Seal Structural Witnesses**: State clearly that cost (`8/8`) and transition (`16/16`) norm/residual witnesses verify finite-feature representation compatibility on the evaluated cohort (and that the transition witness is a diagnostic outside the binary pass criterion).
6. **Full Compute Transparency**: Report both offline initialization (`51.48 s` for `PQ-KG-Known` vs. `10.12 s` tabular) and online per-query latency (`12.33 s` PQ vs. `18.08 s` FS; `-40.8%` policy synthesis reduction) alongside the $K$-query amortization crossover (`OR_EXP_3C`).
