# Round 3 editorial decision: **Minor revision**

**The mathematical and empirical blockers are resolved. I cannot give an unconditional submission sign-off to the supplied d96935a PDFs because the existing submission-format item R3-P1-1 is only partially closed.** The Introduction still contains substantial mathematical notation, and the main-table placement has not been reconciled with the journal’s table-specific instruction.

The remaining required work is a bounded document-organization pass. **No new experiment, methodological redesign, or additional confirmation run is warranted by this review.**

| Review track | Final assessment |
| --- | --- |
| **Methodology / Theory** | Sign off the repaired mathematical claims under their stated assumptions. No confirmed P0 or scientific P1 remains. |
| **Empirical / Computational OR** | Sign off the corrected comparisons, aggregation definitions, numerical witnesses, and operational scope. No confirmed empirical P1 remains. |
| **Exposition / Format / Visuals** | Abstract, major figure-legibility problems, bibliography, and EC float defects are repaired. One existing format P1 remains; three optional P2 polish groups are listed below. |
| **Area Editor** | **Minor revision**, limited to closing R3-P1-1 and recompiling the submission PDF. |

**Counting convention:** counts refer to distinct issue groups. The Introduction and table-placement corrections belong to the existing **single** R3-P1-1 group. D- and V-register entries are not counted again as independent defects.

## Review scope and source inventory

The review covered all **41 rendered main-paper pages and 16 rendered companion pages**, with detailed inspection of the disputed equations, title page, figures, tables, and reference sections. I also re-derived the principal repaired inequalities and recalculated the important comparisons from the displayed numbers.

The reviewed PDFs are main_or(4).pdf and ecompanion_or(4).pdf. The resolution audit uses the supplied Round 1 critique and Round 3 revision ledger.

This is a manuscript and rendered-PDF audit. It does not independently reproduce the archived experiments or verify the authors’ reported clean compilation logs.

One inventory correction matters: the supplied documents contain **main Tables 1–5 and Tables EC.1–EC.5**. **EC.6 is a section, not a table.** I found no dangling reference to a nonexistent Table EC.6, so the discrepancy in the request does not constitute a manuscript defect.

# 1. The one remaining required correction

## R3-P1-1 — Partially open: Introduction organization and main-table placement

The title-page and abstract portions of this item are closed. The claim in the handoff that **§1 is now nonmathematical** is not supported by the compiled PDF.

The current journal instructions say that the Introduction should contain neither equations nor mathematical notation. They also specifically request that tables be collected after the reference list. The same page’s general organization list permits tables in main sections, so there is an inconsistency in the journal’s wording; for submission preparation, I would follow the more specific table instruction. The Introduction issue independently prevents full closure of this item. [Operations Research](https://pubsonline.informs.org/page/opre/submission-guidelines?utm_source=chatgpt.com)

### Direct evidence in the revised PDF

| Location | Remaining content |
| --- | --- |
| **Main p. 4, contribution 4** | Symbolic expressions including $p=1/256$ and $W\le0.15$. |
| **Main p. 5, Figure 1** | Portal-operator equations, matrix norms, an ellipsoid constraint, an occupancy formula, and certificate inequalities, all placed within §1. |
| **Main p. 7, §1.4 “Notation and Organization”** | Formal definitions of the simplex, spectral radius, matrix infinity norm, weighted norm, and survival weight $\beta_i=e^{-q_i/\lambda}$. |
| **Main pp. 6, 27, 30, 31, 35** | Tables 1–5 remain embedded before References, which begin on p. 37. |

Removing numbered displayed equations from the Introduction did not complete the broader requirement.

### Bounded repair sufficient to close the item

1. **Move the notation paragraph from §1.4 to the beginning of §2.** Keep the organizational paragraph at the end of §1.
2. **Move the formula-bearing Figure 1 into the technical sections**, or use a genuinely nonmathematical overview in the Introduction.
3. **Express the introductory statistical statements in prose**, such as “an exact one-sided sign-test probability of 0.0039” and “no query attained a certificate width of 0.15 or less.”
4. **Collect main Tables 1–5 after References**, following the specific table instruction. The repaired EC float order can remain as it is.
5. Update the EC opening’s notation-section pointer, recompile, and check the final page count and cross-references.

The existing document is comfortably within the Lengthy Manuscript allowance: it has 41 physical pages, with main content ending on p. 37 and References continuing through p. 41. The title page’s category selection and the 16-page EC are consistent with the journal’s stated length framework. [Operations Research](https://pubsonline.informs.org/page/opre/submission-guidelines?utm_source=chatgpt.com)

# 2. Item-by-item P0/P1 resolution audit

| Item | Disposition | Evidence in the revised PDFs |
| --- | --- | --- |
| **R1-P0-1 — Block-envelope monotonicity and global enclosure** | **Closed** | Main pp. 13–14, eqs. (15)–(16), Theorem 2; EC pp. 3–5, EC.1.5. The operator takes extrema after evaluating each complete row action. The proof handles arbitrary nested refinements, and one-step smoothing establishes the original-coordinate subsolution. |
| **R1-P1-1 — Exact concavity, horizon cancellation, and complexity overclaims** | **Closed** | Main pp. 21–22 and EC p. 9. Theorem 6 is explicitly a convex-majorant upper relaxation. Direct-control occupancy independence is stated early. Aligned discrepancies need not cancel, the minimum-bound statement is correct, and evaluation complexity includes occupancy solving, assembly, and the cubic eigensolve. |
| **R1-P1-2 — Changing prefix and anytime calibration** | **Closed on the substantive validity issue** | Main pp. 18–19; EC pp. 7–8. The prefix is predeclared and frozen, the likelihood argument conditions on the appropriate filtration, and escape-mass Clopper–Pearson spending is explicitly summable. |
| **R1-P1-3 — Componentwise fallback coverage** | **Closed** | Main p. 20, Proposition 4; pp. 24–25, Corollary 1; EC pp. 8 and 11. Structural assumptions remain necessary for retained structural components. Complete fallback receives the correct joint-event guarantee. |
| **R1-P1-4 — Coupled cost set, curvature radius, row-KL construction** | **Closed** | Main pp. 15–18 and 23; EC pp. 5–7 and 10. The cost set retains simultaneous functional inequalities. Curvature radii and norms are defined, and the row-KL radius includes the misspecification cross term and escape correction. |
| **R1-P1-5 — Reachability, properness, and failure to certify** | **Closed** | Main pp. 8–9 and 24–25; EC pp. 4–5 and 11. Certified-support reachability, reachable-domain occupancy, shortest-path fallback, MAP eligibility, and explicit infinite-upper-bound return branches are present. |
| **R1-P1-6 — Universal floating-point certification overclaim** | **Closed by narrowing the claim** | Main p. 25, Corollary 1 and Remark 2; EC pp. 11–12. The theorem concerns exact real arithmetic. Numerical guards and empirical oracle verification are separate, and the limitations of frozen subtraction-based routines are expressly disclosed. |
| **R1-P1-7 — Propositions 1–3 and qualifiers in Theorem 1** | **Closed** | Main pp. 10–13; EC pp. 1–3. Strict Jensen is appropriately qualified; the rare-success probability is $\eta^n$; Proposition 2 gives a feasible adverse-row lower bound with positive floors; Proposition 3 supplies an actual negative SVD entry; separator and cached-parent conditions are explicit. |
| **R2-P1-1 — Unequal refinement budgets in the headline comparison** | **Closed** | Main pp. 4, 24, 27, 29, 31–33. The 16.3% matched zero-round comparison is distinguished from the 40.8% unequal-round confirmation comparison. Table 4 also discloses the slightly slower matched one-round PQ result. |
| **R2-P1-2 — Protocol, numerical witnesses, operational semantics** | **Substantively closed** | Main pp. 26 and 30; EC pp. 13–14. Numerical transition witnesses are supplied for both adjacency regimes. Table EC.5 specifies features, priors, episode horizons, budgets, software, threading, and timing scope. Fulfillment is explicitly a stylized direct-control illustration. Optional replication particulars remain below. |
| **R3-P1-1 — Submission format** | **Partially open** | The abstract, category, metadata, and accessibility statement are repaired. Mathematical notation remains inside §1, and the main tables remain embedded. See §1 of this report. |
| **R3-P1-2 — Figure legibility** | **P1 closed** | Figures 1–4, main pp. 5, 28, 32, 34, are substantially enlarged and readable, without label collisions. Some ordinary labels remain below the handoff’s claimed 8-point minimum; this is optional P2 polish. |
| **OR-P1-01 / X01 — Adjoint heuristic** | **Closed** | Main p. 14 and EC p. 5. The score is explicitly a fixed-channel refinement-scheduling heuristic. Enclosure and properness no longer depend on the false cross-channel width bound. |
| **OR-P1-02 / T07 — Approximate-MAP enclosure** | **Closed** | Main p. 18 and EC p. 7. Both shifted quadratic inequalities are solved correctly, with curvature evaluated on a certified outer region. |
| **Executed row-KL / weak-dual proof** | **Closed mathematically** | Main pp. 23–24; EC pp. 9–10. Reverse-KL orientation, Pinsker/Hoeffding terms, unconditional observed-support mass, local escape value, and weak-dual upper certification are consistent. |

# 3. Verification of the critical mathematical repairs

## 3.1 The original Theorem 2 counterexample no longer defeats the construction

The replacement is a substantive repair.

For the lower operator, let the fine-cut vector $\widetilde u$ replicate the coarse fixed-point value on every child block. Then

$$
L_{\mathcal B'}\widetilde u=L_{\mathcal B}u_{\mathcal B}.
$$

Because each child minimizes the **same complete row action** over a smaller set of source states,

$$
\underline{\mathcal T}_{\mathcal B'}\widetilde u
\ge \widetilde u.
$$

Order preservation and contraction yield the finer lower fixed point above this lifted coarse vector. The upper construction reverses the inequalities. Destination splitting no longer changes a maximum of a sum into a sum of unrelated maxima. This is the argument actually given in **EC.1.5(b), EC p. 4**.

I also applied the revised operators to the explicit Round 1 counterexample. Both the coarse partition and the destination-refined partition return

$$
\underline z=\overline z=(0.3,\,0.3,\,0.5,\,0.5)^\top.
$$

The old widening disappears.

The original-coordinate lifting repair also checks out. With $v=L_{\mathcal B}\underline u_{\mathcal B}$ and $W=\underline K v+\underline f$,

$$
\underline S W-\underline{\widetilde r}
=
-\underline B(W-v)\le0.
$$

This identity avoids multiplying a componentwise inequality through a matrix with negative off-diagonal entries. The harmonic interior lift then gives the claimed full-state subsolution. **R1-P0-1 is closed.**

## 3.2 The adjoint score now has the correct status

The revised **EC.1.5, p. 5**, confines adjoint-weighted oscillation to scheduling refinement within a fixed synthesis channel. It explicitly recognizes that lower and upper channels can differ through interior transitions even when portal values coincide.

The guarantees now rest on the verified fixed-point bounds, smoothing, and full-state residual checks. **The deleted cross-channel inequality has not reappeared as an asserted guarantee.**

## 3.3 The approximate-MAP proof correctly retains the gradient shift

Let $h=\nabla g_T(\widetilde\theta)$, $G=\lVert h\rVert_2$, and $m=\lambda_{\min}(\Lambda_0)>0$. The revised proof first uses

$$
\frac m2r^2-Gr\le\bar\tau_T
$$

to obtain

$$
r_E=\frac{G+\sqrt{G^2+2m\bar\tau_T}}{m}.
$$

After evaluating curvature on that enclosing region, it obtains

$$
\frac12s^2-a_Ls\le\bar\tau_T,
\qquad
a_L=\lVert L_P^{-\top}h\rVert_2,
$$

and hence

$$
s\le a_L+\sqrt{a_L^2+2\bar\tau_T}.
$$

The signs, denominators, square roots, and whitening orientation in **main p. 18 / EC p. 7** are correct. The nonzero-gradient term is retained at both stages.

The adjacent misspecification identity is also correctly oriented:

$$
D_{\mathrm{KL}}(p_1\Vert p_0)
=
\int_0^1 s\,\operatorname{Var}_{p_s}(\varepsilon)\,ds
\le \frac{\varepsilon_{\mathrm{logit}}^2}{2}.
$$

This supports the stated drift allowance and the accompanying martingale calibration.

## 3.4 The row-KL radius and escape correction have the right directions

The executed radius in **main eq. (40), p. 23**, is

$$
r_i^{\mathrm{KG}}
=
r_i^{\mathrm{param}}
+\varepsilon_{\mathrm{logit}}\sqrt{2r_i^{\mathrm{param}}}
+\frac12\varepsilon_{\mathrm{logit}}^2.
$$

The middle term follows from Pinsker applied to the difference in expectations of the bounded logit perturbation; the final term follows from Hoeffding’s lemma.

In the radius regime, the structural reference is normalized on the observed prefix support, while the true row may place mass outside it. The proof correctly adds

$$
-\log(1-\bar\rho_i)
$$

and allows observed-support mass to range over $[1-\bar\rho_i,1]$. Escape value is bounded using local candidate successors.

The resulting weak dual bounds the inner desirability maximization **from above**. That direction supports a desirability supersolution and therefore a **lower** value bound after the negative logarithm. I found no reversed inequality or hidden strong-duality assumption.

## 3.5 Two scope qualifications must remain intact

**Fallback:** the repaired guarantee is

$$
\Pr(F_q=1,F_P=1,\text{certificate failure})
\le\delta_{\mathrm{tab}},
$$

with structural assumptions still required for components that remain structural. It is not a conditional coverage guarantee given GoF rejection.

**Finite precision:** the repaired result is an exact-arithmetic statistical theorem plus numerical guards and independent empirical verification. The manuscript now acknowledges that the frozen subtraction-based routines do not establish universal binary64 outwardness. This is a valid resolution through accurate scope, and should remain explicit in subsequent versions.

# 4. Empirical and computational audit

## 4.1 Headline comparisons now refer to identifiable effects

The revised paper distinguishes:

- **Complete-method width reduction:** structural modeling, certification, and candidate construction together.
- **Same-policy certification gain:** global coupling versus structural row projection on identical deployed policies.
- **Matched portal computation gain:** PQ versus FS at the same refinement budget.
- **Confirmation configuration difference:** zero-polish PQ versus one-improvement FS.

This resolves the principal attribution defect. The one-round matched comparison is also disclosed: **9.75 seconds for PQ versus 9.65 seconds for FS**. The manuscript therefore does not support a universal claim that portal synthesis is faster at every matched refinement level, and now provides the reader the evidence needed to see that limitation.

### Recalculated checks

| Quantity | Recalculation from displayed values | Reported value | Assessment |
| --- | --- | --- | --- |
| Primary equal-weight ratio | Mean of eight printed ratios $=0.189475$ | 0.1895; 81.05% reduction | Consistent |
| Primary pooled reduction | $1-38.659/204.192=81.0673\%$ | 81.07% | Consistent |
| Same-policy pooled upper reduction | $1-43.872/69.683=37.0406\%$ | 37.04% | Consistent |
| Matched zero-round synthesis reduction | $1-5.66/6.76=16.2722\%$ | 16.3% | Consistent |
| Unequal-round confirmation reduction | $1-8.35/14.11=40.8221\%$ | 40.8% | Consistent |
| Fulfillment width reduction | $1-19.486/55.639=64.9778\%$ | 65.0% | Consistent |
| Radius-stress PQ ratio | $153.001/210.445=0.727036$ | 0.7270 | Consistent |
| Radius-stress FS ratio | $127.485/185.281=0.688063$ | 0.6881 | Consistent |
| Exact one-sided sign probability | $2^{-8}=1/256$ | $1/256$ | Correct |

The formerly ambiguous fulfillment reductions now distinguish mean per-query percentages from pooled reductions. The four pooled reductions recompute as **9.97%, 10.92%, 9.52%, and 8.94%**, alongside the separately identified query-mean values **9.56%, 10.49%, 9.05%, and 8.55%**.

The verification accounting also reconciles:

$$
43{,}968+16{,}128+10{,}816+12{,}096+25{,}152
=108{,}160.
$$

Main p. 26 explains that this count includes admissibility and integrity checks as well as endpoint comparisons. It should continue to be described as a verification-check count.

## 4.2 Numerical structural witnesses are now supplied

**Table EC.2, EC p. 13**, now reports numerical quantities for all eight networks and both transition regimes, rather than only pass/fail labels.

The displayed values are consistent with the stated envelopes:

- Maximum printed cost coefficient norm: **0.4385**, below the declared **0.50**.
- Maximum transition whitened norm: **0.6110**, below **1.30**.
- Maximum printed logit residual: **0.0255**, below **0.028**.
- Maximum cost-tail ratio: **0.0782**, matching the reported **7.82%**.

The caption appropriately identifies these as fitted-witness diagnostics and distinguishes conditional support in KG-Radius.

The disclosure of **18 omitted cross-interior edges across 5/8 networks**, main pp. 11–12, is also correctly scoped to heuristic MAP candidate generation. The exact quotient theorem retains its separator assumption, while final certification is stated to use the full certified support.

## 4.3 Practical scope is now calibrated

The revised manuscript acknowledges that no confirmation query attains the width target of 0.15. The reported primary mean width remains approximately

$$
38.659/19.065\approx2.03
$$

times the optimal value. The paper therefore demonstrates a substantial reduction in conservatism, while leaving materially tighter finite-sample certification unresolved.

The six-hub example is now labeled and explained as a **stylized synthetic operational illustration**. These disclosures resolve the previous overstatements. They do not create a requirement for a new industrial-data study in this revision.

# 5. P2 and De-AI/OOD resolution audit

## 5.1 Original P2 groups

| Original item | Disposition |
| --- | --- |
| **R2-P2-1 — Aggregation definitions** | **Closed.** Table EC.1 separates equal-weight and pooled rows; the main text names the corresponding percentage estimands. |
| **R3-P2-1 — Register and repetition** | **The original D01–D20 passages are removed or substantively repaired.** A few residual process-oriented phrases remain as optional polish below. |
| **R3-P2-2 — Symbols and terminology** | **Closed.** The rendered infinity norm contains absolute values; the MAP wording, scaled-cap terminology, and ordering-violation phrasing are corrected. |
| **R3-P2-3 — Bibliographic completion** | **Closed.** The missing identifiers and venue details are present, and citation destinations reconcile. |
| **V-P2-1 — Table 1 wrapping** | **Closed.** Columns and headings are readable. |
| **V-P2-2 — Split display** | **Closed.** No additive tail is stranded across the page boundary. |
| **V-P2-3 — EC float order** | **Closed.** EC tables precede EC.6 and no longer interrupt References. |

A verification detail is worth recording: text extraction dropped the absolute-value bars from the infinity-norm definition. **The rendered main p. 7 visibly contains the correct formula. There is no remaining norm-definition defect.**

For bibliography verification, the previously incomplete arXiv and PMLR records agree with their primary records. The Schnitzer–Abate–Parker citation’s **2027** publication year with a **2026 first-online note** is also supported by Springer’s own citation metadata; it is not a future-date error. [arxiv.org](https://arxiv.org/abs/2602.11387?utm_source=chatgpt.com)

## 5.2 D01–D20 checklist

“Closed” here means the previously identified passage has been removed or substantively corrected.

| ID | Revised anchor | Resolution |
| --- | --- | --- |
| **D01** | Main p. 19 | Conditional-normalizer cancellation is stated neutrally; the exclamation is gone. **Closed.** |
| **D02** | Main p. 21 | Occupancy independence is explained within direct control without promotional punctuation. **Closed.** |
| **D03** | Main p. 22 | The statement correctly concerns the reported minimum bound. **Closed.** |
| **D04** | Main p. 29 | Candidate-edge expansion is reported factually. **Closed.** |
| **D05** | Main p. 25 | Defensive “do not trust blindly” language is removed; numerical scope is explicit. **Closed.** |
| **D06** | Main p. 26; EC pp. 11–12 | Oracle procedure, accounting, and zero-tolerance meaning are specified. **Closed.** |
| **D07** | Main p. 26 | Experimental-design prose uses independently generated networks held out from development. **Original passage closed; minor “Fresh” residue remains in Figure 2.** |
| **D08** | Main p. 27 | Failure to attain the width target is stated directly. **Closed.** |
| **D09** | EC pp. 12–13 | Numerical finite-feature witnesses replace “post-seal contracts.” **Closed.** |
| **D10** | Main p. 32 | Figure 3 uses “Confirmation,” not “Fresh-8.” **Closed.** |
| **D11** | Main pp. 31–33 | Recorded confirmation timings replace “pinned” cohort language. **Closed.** |
| **D12** | Main p. 31 | The ablation is described by its controlled factors. **Closed.** |
| **D13** | Main p. 33 | Sensitivity findings are introduced directly. **Closed.** |
| **D14** | Main p. 35 | Experimental factors are named instead of relying on undefined tracks and modes. **Closed.** |
| **D15** | Main p. 35 | GoF acceptance is explicitly separated from structural validity; zero violations remain empirical evidence. **Closed.** |
| **D16** | Main p. 35 | Conclusion opening states implications without ceremonial signposting. **Closed.** |
| **D17** | Main p. 37 | Final sentence gives the scoped contribution. **Closed.** |
| **D18** | EC p. 1 | The nonexistent symbol-table reference is replaced by an actual section pointer. **Closed; update this pointer when moving notation.** |
| **D19** | EC p. 11 | “Hardened” is removed and exact arithmetic is distinguished from numerical guards. **Closed.** |
| **D20** | EC p. 11 | The implementation distinction now explains a material numerical limitation. **Closed in substance.** |

# 6. Rendered-PDF visual and editorial findings

## 6.1 Title page and general integrity

The title page contains a **195-word, single-paragraph abstract**, entirely on p. 1, followed by the Lengthy Manuscript category, review area, subject classifications, keywords, and EC pointer. The Introduction starts on p. 2.

The body uses approximately 11-point text, the expected single-column layout, and approximately one-inch margins. I found:

- No identifying author names, affiliations, email addresses, or repository links.
- No identity-bearing PDF author metadata.
- No rendered ?? references or conspicuous missing glyphs.
- No TODO/FIXME/TBD drafting placeholders.
- **43 main bibliography destinations, all cited**, and **9 EC bibliography destinations, all cited**.
- No missing citation destinations or invalid internal-link targets in the inspected PDFs.

These observations support PDF-level integrity. They do not independently establish the authors’ reported absence of every LaTeX or BibTeX warning.

## 6.2 V1–V8 checklist

| ID | Revised location | Result |
| --- | --- | --- |
| **V1** | Main p. 1 | Abstract spill and empty continuation page eliminated. **Closed.** |
| **V2** | Figure 1, main p. 5 | Stacked schematic is readable; cached-parent/RHS qualification and $R_T$ are present. **P1 closed.** |
| **V3** | Table 1, main p. 6 | Heading and column wrapping repaired. **Closed.** |
| **V4** | Main pp. 21–22 | Theorem 6 continues across pages at a clause boundary; individual expressions remain intact. **Closed.** |
| **V5** | Figure 2, main p. 28 | Larger panels, readable method legends, and explicit refinement distinctions. **P1 closed.** |
| **V6** | Figure 3, main p. 32 | No annotation collisions; confirmation title corrected. Smallest typography remains optional polish. **P1 closed.** |
| **V7** | Figure 4, main p. 34 | Filled/hollow markers are explained, and the caption states that GoF acceptance does not prove structural validity. **P1 closed.** |
| **V8** | EC pp. 12–16 | All five EC tables precede EC.6; References continue without float interruption. **Closed.** |

## 6.3 Complete-page scan coverage

| Pages | Assessment |
| --- | --- |
| **Main 1** | Title, abstract, and metadata contained and readable. |
| **Main 2–7** | Prose, Figure 1, Table 1, and notation render cleanly; the remaining problem is Introduction organization. |
| **Main 8–14** | Formulation, propositions, matrices, condensation, and block-envelope equations render cleanly. |
| **Main 15–20** | Statistical statements, long expressions, and fallback conditions remain readable and within the text area. |
| **Main 21–25** | Upper/lower certification displays and Algorithm 1 fit; no split-expression defect. |
| **Main 26–35** | All empirical tables and Figures 2–4 fit without clipping or overlapping annotations. |
| **Main 36–37** | Limitations and accessibility statement are clear; References begin normally. |
| **Main 38–41** | References and wrapped URLs/DOIs are intact. |
| **EC 1–5** | Structural proofs, smoothing, and adjoint-heuristic discussion render cleanly. |
| **EC 6–10** | Statistical and duality proof displays are readable. |
| **EC 11–14** | Numerical-scope discussion and Tables EC.1–EC.5 are intact; no table rows are split across pages. |
| **EC 15–16** | EC.6 follows the tables; bibliography is uninterrupted. |

# 7. Three optional P2 polish groups

These are the **three P2 groups counted in the final block**.

### P2-01 — Final-size figure typography is below the handoff’s stated minimum

The handoff says ordinary figure typography is at least 8 points. The compiled PDF does not literally meet that claim.

| Figure | Examples of smaller ordinary-text sizes |
| --- | --- |
| Figure 1 | Approximately 7.36–7.93 pt |
| Figure 2 | Legends approximately 7.22–7.47 pt |
| Figure 3 | Legend approximately **6.57 pt**; annotations approximately 6.65–6.87 pt |
| Figure 4 | Legends approximately **6.91 pt** |

These are ordinary words, not only subscripts. The redesigned figures are sufficiently clearer that I would **not reopen the original P1 legibility blocker**. Increasing final included text size, especially Figure 3’s legend, would improve print readability.

### P2-02 — Give a precise replication-configuration pointer

Table EC.5 is substantially improved, but is not a complete stand-alone executable specification. A concise addition could identify:

- CPU model and RAM.
- Numerical cost bounds, observation-noise law, and episode-reset distribution.
- The generator/configuration files containing exact constants and seeds.
- Numerical solver stopping tolerances, distinguished from the certificate-width target.

An exact pointer into the anonymized archive would be sufficient for much of this. Printing the remaining tabular confidence-sequence definitions and the final row-KL dual expression would further reduce reconstruction effort, but I found no invalid theorem merely because these standard components are specified tersely.

### P2-03 — Remove the last traces of revision-process language

A few phrases still sound like responses to an audit:

- **Main p. 21:** “Rather than claiming an exact concave reformulation…”
- **Figure 2(a), p. 28:** “8 Fresh 3D Networks.”
- **EC p. 11:** “Implementation transparency note.”
- **Table EC.5, p. 14:** “sealed run.”
- **EC p. 15:** “fresh confirmation width reduction.”

Use direct scientific descriptions: state what the relaxation does, call the networks independent confirmation networks, label the numerical limitation directly, and describe the recorded runs. The material numerical disclosure in EC.4 should remain.

# 8. Final Area Editor determination

The revised manuscript has crossed the scientific repair threshold established in Round 1:

- The demonstrated false nesting result has been replaced by a valid row-coupled construction.
- Both Round 2 proof repairs survive independent re-derivation.
- Fixed-prefix validity, componentwise fallback, support failure, and exact-arithmetic scope are now coherent.
- The numerical comparisons distinguish matched controls, unequal-round configurations, and different aggregation estimands.
- The major abstract, figure, display, and EC float defects are repaired.

**The outstanding required action is closure of the existing R3-P1-1 submission-format group.** Move formal notation and the formula-bearing introductory material into the technical sections, resolve main-table placement, update the affected references, and check the recompiled PDF. The three P2 groups can be handled during that pass.

The supplied d96935a package therefore merits **minor revision**, with the scientific findings signed off and final submission readiness awaiting that bounded formatting correction.

YAML

`verdict: minor_revision
P0_count: 0
P1_count: 1
P2_count: 3
new_direction_proposed: no
disagreement_status: aligned
goal_achieved: no`
