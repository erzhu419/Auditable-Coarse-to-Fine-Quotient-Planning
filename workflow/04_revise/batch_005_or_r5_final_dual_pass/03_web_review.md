# Final Submission Sign-Off — 279be0b

**Verdict: ready_to_submit.** The remaining **R4-P1-01 proof defect and the optional Table EC.5 consistency item are fully closed** in the supplied PDFs. The additional fallback and diagnostic-label refinements are consistent, and I found **no new scientific, reporting, layout, or reference regression** in this focused check.

**Final counts: P0 = 0, P1 = 0, P2 = 0.** All three review tracks are aligned, and no further manuscript revision is requested before initial submission to *Operations Research*.

The review covered the 42-page main manuscript, main_or(6).pdf, and the 17-page electronic companion, ecompanion_or(6).pdf, through mathematical checking, comparison with the preceding PDFs, and rendered-page inspection.

## 1. Resolution audit

| Item | Evidence in the revised PDFs | Final disposition |
| --- | --- | --- |
| **R4-P1-01: precision-factor convention and ellipsoid span** | EC.2.2, pp. 7–8, consistently defines $L_{\mathrm{cand}}^\top L_{\mathrm{cand}}$, uses $L_{\mathrm{cand}}^{-\top}$ in both the logit-span and gradient dual norms, and explains the lower-triangular code-factor convention correctly. | **Closed** |
| **R4-P1-01: integrated curvature argument** | EC p. 8 replaces the false pointwise Hessian assertion with the integrated generalized self-concordance remainder at the first boundary crossing, followed by the valid concavity contradiction. | **Closed** |
| **Optional P2: Table EC.5 logging accounting** | EC p. 15 separates fulfillment’s passive-transition count from the 2D environment-step budget and explicitly reports the active arm’s smaller passive-transition count. This agrees with main p. 29 and EC.6, p. 16. | **Closed** |
| **Value-space fallback: positive and finite guards** | Main p. 24 and EC.3.2, p. 11, require positive, finite optimistic sums and a finite contraction margin below $0.5$; the failed multistep branch returns $-\infty$. | **Closed; no regression** |
| **Optional row-KL planner branch** | Main p. 23 and EC p. 11 disclose the optional flag, its enabled configuration in the reported confirmation and supplementary studies, and automatic activation when no structural row table is available. | **Consistent** |
| **Separate one-step fallback** | Main p. 23 and EC p. 11 retain the base $q_{\mathrm{lo}}(s_0)$ bound and describe an additional certified successor-cost term on non-goal neighbors with positive transition lower bounds. | **Consistent** |
| **Table EC.2 precision labels** | EC p. 13 distinguishes four-decimal rounded row diagnostics from six-decimal recorded maxima. The values and declared caps agree. | **Closed** |
| **Cost-sampling description** | Table EC.5 scopes exact dyadic sampling to confirmation/supplementary runs and identifies standard binary64 sampling for the historical 2D suite. | **Consistent documentation** |

## 2. Mathematical sign-off on the repaired EC.2.2 proof

The correction addresses both parts of the previous finding.

### Factor orientation and support-function geometry

EC p. 7 now uses

$$
L_{\mathrm{cand}}^\top L_{\mathrm{cand}}
=
\Lambda_0+
\sum_i c_i n_T(i)
\operatorname{Cov}_{p_{\tilde\theta,i}}(\phi_i),
$$

with candidate ellipsoid

$$
\|L_{\mathrm{cand}}(\theta-\tilde\theta)\|_2
\le R_{\mathrm{cand}}.
$$

The candidate span is consequently written with the correct dual norm:

$$
\delta_{\mathrm{ell},i}
=
R_{\mathrm{cand}}\max_{j,u}
\left\|
L_{\mathrm{cand}}^{-\top}
\bigl(\phi(i,j)-\phi(i,u)\bigr)
\right\|_2.
$$

The accompanying convention

$$
L_{\mathrm{code}}=L_{\mathrm{cand}}^\top
\quad\Longrightarrow\quad
L_{\mathrm{cand}}^{-\top}=L_{\mathrm{code}}^{-1}
$$

is algebraically correct. The gradient term $a_{L,\mathrm{cand}}$ uses the same inverse-transpose convention, eliminating the former inconsistency.

### Integrated remainder and ray contradiction

At the boundary displacement $d_*$, EC p. 8 correctly establishes both span bounds and applies their minimum. The acceptance condition therefore supplies the curvature coefficient needed for the **integrated remainder**, yielding

$$
\begin{aligned}
g_T(\tilde\theta)-g_T(\theta_*)
&\ge
\frac12\|L_{\mathrm{cand}}d_*\|_2^2-h^\top d_*\\
&\ge
\frac12R_{\mathrm{cand}}^2
-a_{L,\mathrm{cand}}R_{\mathrm{cand}}
=\bar\tau_T.
\end{aligned}
$$

With $0<t_*<1$, concavity then gives

$$
g_T(\hat\theta_{\mathrm{MAP}})-g_T(\theta)
\ge
g_T(\tilde\theta)-g_T(\theta)
\ge
\frac{\bar\tau_T}{t_*}
>
\bar\tau_T,
$$

which contradicts membership in the prior-restricted sublevel.

The argument remains valid when the approximate center lies outside the declared prior ball: the prior-ball span bounds the displacement using $B_\theta+\|\tilde\theta\|_{\Lambda_0}$. The proof also preserves the intended distinction between the earlier **full-sublevel enclosure** and the **prior-restricted iterative refinement**.

**The false pointwise Hessian implication is gone. The replacement proof is valid, and the two-line display renders cleanly. R4-P1-01 requires no further correction.**

## 3. Protocol and precision updates

### Table EC.5: the logging distinction is now complete

The revised table states the three quantities separately:

| Study or arm | Verified description |
| --- | --- |
| Fulfillment | **240,000 passive transitions per network** |
| Each 2D arm | **240,000 environment steps per arm per network** |
| Active 2D arm | **213,244–225,889 passive transitions logged after exploration overhead** |

The EC.6 pointer leads to the corresponding explanation on EC p. 16. The earlier ambiguity about treating the active arm’s environment-step budget as its logged passive-transition count is resolved.

The additional sampling sentence also improves precision: the PDF now distinguishes the implementation used for confirmation/supplementary experiments from that used in the historical 2D suite. The previously added cost ranges, noise scales, reset distributions, numerical tolerances, software/threading information, hardware-record qualification, and archive pointer remain intact.

### Table EC.2: recorded maxima and rounded rows agree

| Quantity | Six-decimal recorded maximum | Corresponding four-decimal value | Declared cap |
| --- | --- | --- | --- |
| Cost norm | 0.438516 | 0.4385 | 0.50 |
| Transition whitened norm | 0.610991 | 0.6110 | 1.30 |
| Logit residual | 0.025539 | 0.0255 | 0.028 |

The caption now distinguishes the precision of the recorded maxima from the precision of the displayed row diagnostics. All three reported maxima remain below their declared caps and agree with the main-text summaries. The additional digits do not change a pass/fail conclusion.

### Fallback alignment remains mathematically sound

The positive/finite qualifications in main §5.2 and EC.3.2 make the domain of the logarithm and the admissible contraction margin explicit. The companion now cites the correct basis for the multiplicative fallback: concavity of the true KL Bellman operator and $T^*0=q^*\ge q_{\min}\mathbf1$.

The optional row-KL branch is also distinguished from the configuration used in the reported studies. Algorithm 1 remains consistent with that enabled configuration. The separate one-step fallback preserves the base cost lower bound and restricts its additional certified term to non-goal successors.

These are manuscript and mathematical-consistency checks; the statements about code configuration and sampling implementations were reviewed as descriptions in the supplied PDFs.

## 4. Rendered-PDF and submission-format check

The review covered **all 59 rendered pages**, with full-size inspection of the title page, notation transition, Figures 1–4, end-placed main tables, repaired proof, and expanded protocol table.

### Pagination and page allowance

| Component | Verified placement |
| --- | --- |
| Title page and abstract | Main p. 1; **196-word, single-paragraph abstract** |
| Introduction and notation transition | Introduction ends above §2 on p. 6; notation begins under §2 |
| Figure 1 | Main p. 11, within §3 |
| Figures 2–4 | Main pp. **28, 32, and 34** |
| Final prose and References | §7.3 appears on p. 36; References begin on that page and end on p. 40 |
| Main Tables 1–2 | Main p. **41** |
| Main Tables 3–5 | Main p. **42** |
| Tables EC.1–EC.2 | EC p. **13** |
| Tables EC.3–EC.4 | EC p. **14** |
| Table EC.5 | EC p. **15** |
| EC.6 | Begins EC p. **16** |

Counting the mixed prose/reference page in full, the main manuscript has a conservative **38 pages containing non-reference content**, including the two table pages. It remains within the stated 40-page Lengthy Manuscript limit. The companion is **17 pages**.

The earlier format closure is preserved: the Introduction remains prose-only, the EC notation pointer still directs readers to §2, Figure 1 remains outside the Introduction, and all five main tables follow References.

### Figure typography and layout

The smallest ordinary labels, legends, and annotations retain their previously verified final sizes:

| Figure | Minimum ordinary text size |
| --- | --- |
| Figure 1 | **8.551 pt** |
| Figure 2 | **8.244 pt** |
| Figure 3 | **8.511 pt** |
| Figure 4 | **8.283 pt** |

All meet the **8.2 pt** threshold. Mathematical subscripts and superscripts remain appropriately smaller. No clipped or obscured labels, text collisions, broken table rows, or detached captions were found. The repaired EC p. 8 display and the expanded Table EC.5 fit cleanly within their pages.

### References, anonymity, and numerical regression

Internal-reference checks found **no invalid destinations** among the inspected links. All **43 main-paper** and **9 companion** bibliography destinations are used. No unresolved-reference markers or obvious drafting/code-agent placeholders were found, and anonymous title pages and inspected PDF metadata remain clean.

The numerical contents of **Main Tables 2–5 and Tables EC.1–EC.4 are unchanged** from the preceding revision. The updated witness-maxima caption adds recorded precision without changing the underlying displayed rows or empirical conclusions.

**The final theory, empirical, and exposition/format/visual review tracks all pass. The supplied 279be0b PDFs are ready for initial submission.**

YAML

`verdict: ready_to_submit
P0_count: 0
P1_count: 0
P2_count: 0
new_direction_proposed: no
disagreement_status: aligned
goal_achieved: yes`
