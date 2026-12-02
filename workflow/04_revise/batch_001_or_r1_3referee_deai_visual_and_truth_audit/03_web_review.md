# Round 1 editorial decision: **Major Revision**

**The submission is not ready for *Operations Research* as written.** The most serious finding is an explicit counterexample to **Theorem 2(b)**: the proposed blockwise envelopes can become wider after refinement. Several other statements overreach their proofs, particularly the claimed concave reformulation, anytime validity of the changing-prefix construction, and validity after componentwise fallback.

The project appears repairable without changing its research direction. The Schur-complement construction, shared-parameter statistical modeling, and occupancy-based upper certificate can support a coherent contribution. However, correcting the current draft requires mathematical revision and claim recalibration before copy-editing and layout repairs will be sufficient.

I reviewed all **36 rendered main-paper pages and 11 rendered EC pages**, including all four figures, nine tables, stated results, and accompanying proofs. I also independently checked the principal counterexample, selected numerical comparisons, the six requested literature boundaries, and current journal instructions. This is a manuscript and rendered-PDF review; the experimental code and underlying logs were not supplied, so I do not characterize the reported experiments as independently reproduced.

Sources: main_or.pdf and ecompanion_or.pdf. All page anchors below refer to those PDFs.

**Counting convention:** severity counts refer to distinct *issue groups*. The visual and copy-edit registers cross-reference those groups; their counts are not additional scientific defects.

---

# Mode A1 — Three-referee panel and Associate Editor synthesis

## Panel recommendations

| Role | Recommendation | Principal assessment |
| --- | --- | --- |
| **Referee 1: Theory and methodology** | **Reject in its present form**, with a credible revision path | A central nesting theorem is false. Several other guarantees need corrected quantifiers, constructions, or assumptions. |
| **Referee 2: Empirical rigor and operational transfer** | **Major Revision** | Useful controls are present, but the headline portal comparison changes the refinement budget. Essential replication details and numerical witnesses are missing. |
| **Referee 3: Narrative and positioning** | **Major Revision** | The paper has a coherent organizing idea, but repeatedly promotes conservative or conditional results into stronger claims. The abstract and figures are not submission-ready. |
| **Associate Editor** | **Major Revision** | Prioritize mathematical correctness, then empirical attribution and reproducibility, then front matter and presentation. No new research direction is required to address this review. |

## Referee 1 — Theory and methodology

### R1-P0-1 — Theorem 2(b) is false: refinement need not tighten the raw envelopes

**Anchors:** main pp. 13–14, equation (15), Theorem 2(b); EC p. 3, EC.1.5(b). The claim also propagates into the abstract, contribution 1, and Figure 1.

The claimed nesting is

$$
\underline z_{\mathcal B}
\le \underline z_{\mathcal B'}
\le z^*
\le \overline z_{\mathcal B'}
\le \overline z_{\mathcal B}
\qquad
(\mathcal B'\prec\mathcal B).
$$

The proof considers smaller **source** blocks but overlooks subdivision of **destination** blocks. The relevant operation can change from a maximum of a sum to a sum of separate maxima:

$$
\max_i(a_i+b_i)\le \max_i a_i+\max_i b_i.
$$

That change can worsen the upper envelope; the corresponding minimum operation can worsen the lower envelope.

#### A concrete counterexample

Take

$$
K=
\begin{pmatrix}
0&0&0.4&0\\
0&0&0&0.4\\
0&0&0&0\\
0&0&0&0
\end{pmatrix},
\qquad
f=
\begin{pmatrix}
0.1\\0.1\\0.5\\0.5
\end{pmatrix}.
$$

Then

$$
z^*=(I-K)^{-1}f=(0.3,0.3,0.5,0.5)^\top.
$$

For the coarse partition

$$
\mathcal B=\{\{1,2\},\{3,4\}\},
$$

equation (15) gives identical lower and upper operators,

$$
\underline K_{\mathcal B}
=\overline K_{\mathcal B}
=
\begin{pmatrix}0&0.4\\0&0\end{pmatrix},
\qquad
\underline f_{\mathcal B}
=\overline f_{\mathcal B}
=(0.1,0.5)^\top.
$$

Both lifted envelopes equal $z^*$.

Now split only the destination block:

$$
\mathcal B'=\{\{1,2\},\{3\},\{4\}\}.
$$

For each singleton destination, one source state has coefficient $0.4$ and the other has coefficient zero. Consequently,

$$
\underline z_{\mathcal B'}=(0.1,0.1,0.5,0.5)^\top,
\qquad
\overline z_{\mathcal B'}=(0.5,0.5,0.5,0.5)^\top.
$$

The interval widens. All relevant spectral radii are zero, and the refined upper operator has maximum row sum $0.8<1$.

At $s_0=1,\lambda=1$, the value interval changes from

$$
[1.203973,1.203973]
\quad\text{to}\quad
[0.693147,2.302585].
$$

#### This example lies within the KL-SSP model

Use portals $1,2,3,4$, interior states $a,b$, and goal $g$, with nonzero entries

$$
M_{1a}=M_{2b}=0.5,\quad M_{1g}=M_{2g}=0.1,
$$

$$
M_{a3}=M_{b4}=0.8,\quad M_{3g}=M_{4g}=0.5.
$$

Every transient row sum is below one. Set $q_i=-\log\sum_jM_{ij}>0$ and normalize each row to obtain $P$. Every state reaches $g$. Eliminating $a,b$ gives exactly the displayed $K,f$, with $D=I$. Exact uncertainty envelopes, $\underline M=M^*=\overline M$, satisfy the theorem’s hypotheses.

**Required repair.** Withdraw monotonicity of the independently recomputed raw envelopes, or modify the algorithm to retain previously certified bounds. For example, historical scalar intersections,

$$
L_k=\max_{\ell\le k}L_{\ell,\mathrm{raw}},
\qquad
U_k=\min_{\ell\le k}U_{\ell,\mathrm{raw}},
$$

are nested when every constituent interval is valid. That would be a theorem about **retained certificates**, not equation (15)’s raw operators. If retained vector envelopes also drive policy lifting, prove their required subsolution and properness properties.

This is fatal to the current theorem, not evidence that the entire research program is unsalvageable.

### R1-P1-1 — Theorem 6 supplies an upper relaxation, not the advertised concave reformulation

**Anchors:** abstract p. 1; contribution 3 p. 5; Table 1 p. 7; §5.1 pp. 19–20; EC.3.1 p. 7.

The phrases “reduces to a tractable concave program” and “Breaking Non-Rectangular NP-Hardness” are unsupported.

For a fixed directly controlled policy, the uncertain transition contribution has the form

$$
F_\pi(\theta)
=\lambda\sum_i\nu_i^\pi
\left[\log Z_i(\theta)-\bar\phi_{\pi,i}^{\top}\theta\right]
+\text{constant}.
$$

Therefore,

$$
\nabla^2 F_\pi(\theta)
=\lambda\sum_i\nu_i^\pi
\operatorname{Cov}_{p_{\theta,i}}\!\bigl(\phi(i,\cdot)\bigr)
\succeq0.
$$

The objective being **maximized** is convex. Equation (33) uses a quadratic majorant and separately bounds its linear and quadratic terms. Those terms need not attain their maxima at the same parameter. This is a useful conservative certificate, but it does not solve the exact worst-case problem as a concave program.

**Replacement claim:**

> For a fixed proper policy, direct control makes its occupancy measure independent of the uncertain passive kernel. This permits an analytic upper certificate over the shared parameter confidence set, using global first-order coupling and conservative quadratic bounds.

Move the direct-control restriction from p. 32 into the introduction. It explains why this setting differs from an ordinary action-indexed MDP whose controlled transition matrix depends on unknown dynamics.

Three associated corrections belong to this issue:

- **Horizon dependence:** equation (34) is a triangle inequality. Cancellation can help when feature discrepancies oppose one another; aligned discrepancies can retain linear horizon growth. Replace “eliminates” and “the linear growth in $H$ collapses” with a conditional statement.
- **Minimum-bound notation:** $U=\min\{U_{\mathrm{global}},U_{\mathrm{row}}\}$ guarantees $U\le U_{\mathrm{row}}$, not $U_{\mathrm{global}}\le U_{\mathrm{row}}$.
- **Complexity:** $O(p_q^2)$ and $O(d_\theta^2)$ omit occupancy computation, statewise statistic assembly, policy-dependent matrix construction, and potentially a cubic dense eigensolve. State precisely which quantities are precomputed and which costs are amortized.

### R1-P1-2 — The specified construction does not establish all claimed anytime guarantees

**Anchors:** main §4.3 pp. 17–18, Theorem 5; EC.2.3 p. 6; Corollary 1 p. 23.

There are two distinct gaps.

**Changing prefix.** The proof works conditional on one frozen prefix. But $T_1=\lfloor T/2\rfloor$ changes the prefix, observed support, and suffix likelihood process when the endpoint $T$ changes. Ville’s inequality for each fixed-prefix process does not automatically produce simultaneous validity over all such resplits.

**Unspecified time-uniform binomial bounds.** The phrase “exact time-uniform Clopper–Pearson binomial bounds” does not identify a construction. Ordinary Clopper–Pearson intervals are fixed-sample intervals. Repeated fixed-level use requires a simultaneous correction or a genuine confidence sequence. This distinction is fundamental to sequential coverage. [projecteuclid.org](https://projecteuclid.org/journals/annals-of-statistics/volume-49/issue-2/Time-uniform-nonparametric-nonasymptotic-confidence-sequences/10.1214/20-AOS1991.pdf?utm_source=chatgpt.com#page=1)

**Required repair.** Freeze the support at a specified cutoff $T_0$, and prove anytime validity over subsequent suffix endpoints. If refreshing the prefix is intended, specify the allocation or mixture across refresh times. Supply the actual escape-mass and tabular confidence-sequence formulas, including the allocation across states, edges, and sample counts. A summable allocation $\sum_{i,n}\alpha_{i,n}\le\delta_{\mathrm{unobs}}$ is one possible route.

This finding concerns the supplied specification; it does not establish what an unseen implementation actually did.

### R1-P1-3 — Componentwise fallback does not establish Assumption-1-only validity of the full certificate

**Anchors:** main p. 18, Proposition 4; p. 23, Corollary 1; p. 30, Table 5; EC.2.4 p. 6.

The main text replaces a rejected structural set **“for that component.”** The EC proof instead assumes deployment of a wholly tabular certificate.

Table 5 exposes the difference:

| Smooth-instance multiplier | Cost witness | Transition witness | Cost fallback | Transition fallback |
| --- | --- | --- | --- | --- |
| $0.25$ | Fail | Fail | Yes | No |
| $0.75$ | Fail | Pass | No | No |

At $0.25$, cost-only fallback cannot restore assumption-free validity when the retained transition model also violates its structural contract. At $0.75$, acceptance of the cost test does not establish the failed cost assumption.

**Required repair.** Choose and state one procedure:

1. Complete tabular fallback whenever either detector rejects; or
2. Componentwise fallback, with structural assumptions still required for every retained structural component.

Also replace the EC’s conditional-probability wording with the correct event statement. Complete-tabular fallback supports

$$
\Pr(F=1\ \text{and the deployed certificate fails})\le\delta_{\mathrm{tab}},
$$

not automatically $\Pr(\text{valid}\mid F=1)\ge1-\delta_{\mathrm{tab}}$.

The zero observed oracle violations under misspecification remain empirical findings; they do not close this theorem gap.

### R1-P1-4 — Close the definitions connecting confidence sets to certificates

**Anchors:** main pp. 15–17, Theorems 3–4; p. 21, Theorem 7; EC pp. 4–6 and 8.

Three definitions are presently insufficient.

- **Cost coupling:** intersecting pointwise intervals and taking their Cartesian product produces a rectangular set. Preserve the shared-$w$ constraint or the simultaneous functional inequalities in the definition of $\mathcal U_{q,T}$. Equation (19) contains coupled information; pointwise intervals alone do not.
- **Curvature radius:** EC.2.2 uses $c=\psi_{\mathrm{sc}}(-D_{\max}R_0)$ without defining $R_0$ or the norm convention for $D_{\max}$. One possible Euclidean specification is
  $$
R_0=\sqrt{\frac{2\bar\tau_T}{\lambda_{\min}(\Lambda_0)}},
\qquad
D_{\max}=\max_{i,j,u}\|\phi(i,j)-\phi(i,u)\|_2,
$$
  followed by the corresponding generalized-self-concordance argument.
- **Row-KL radius:** $r_i^{\mathrm{KG}}$ needs an explicit certified construction from parameter uncertainty, logit residuals, and—where applicable—escape mass. Theorem 7 is conditional on the true row belonging to its feasible set.

The finite-feature contract should remain explicit. A fitted finite-dimensional coefficient norm is not, by itself, verification of membership in an unrestricted “true RKHS.” Likewise, features assumed fixed or predictable in the proof cannot silently be selected using the same response data without an additional argument.

### R1-P1-5 — Finite-data support does not guarantee a proper policy for every query

**Anchors:** main §2.1 p. 9; Theorem 2(c) p. 14; Algorithm 1 p. 22; Corollary 1 p. 23.

Reachability in the true passive graph does not imply reachability in the prefix-observed graph $O_1$. A rare connecting edge may be absent from the prefix. An observed row can be empty, or the observed support can contain a closed component disjoint from $G$.

A policy constrained to that support cannot necessarily reach the target. A zero lower desirability can also make the proposed tilt undefined.

**Required repair.** Define admissible queries on the certified policy-support graph; check positivity and properness; and provide an explicit “not certifiable with current data” or $U=+\infty$ branch. If properness is required only from $s_0$, restrict all evaluation statements consistently to the reachable policy domain.

**Boundary case that passes:** removing target portals and transferring their contributions to the forcing vector correctly handles $G\cap\Gamma\ne\varnothing$. Degree-zero and degree-one conditional rows can contribute no drift information without invalidating the fixed-prefix likelihood argument; the policy-existence issue remains separate.

### R1-P1-6 — EC.4 is an outline, not the promised complete floating-point proof

**Anchors:** main pp. 15 and 22–23; EC.4 pp. 8–9.

The four bullets describe a plausible verification approach, but do not establish enclosure of every numerical error entering Corollary 1.

The principal missing elements are:

- A certified occupancy-error amplification bound. Properness gives $\rho(\Pi)<1$, while $\|\Pi\|_\infty$ can still equal one.
- Explicit Gram-assembly, ridge-solve, and Cholesky perturbation inequalities.
- An outward enclosure for the largest eigenvalues and whitened quantities in equation (33).
- Remainder and directed-rounding rules for $\psi_{\mathrm{sc}}$ and logarithms.
- A complete implication from these checks to the reported $L,U$.

An oracle evaluating the known true model after an experiment is a valuable independent check. It does not substitute for an implementable numerical-certification proof available without the true model.

Supply checkable inequalities and verification pseudocode, or narrow the claim from “complete” numerical certification to the protocol actually established.

### R1-P1-7 — Propositions 1–3 contain avoidable overstatements and proof errors

**Anchors:** main pp. 10–11; EC.1.1–EC.1.3 pp. 1–2.

| Result | Finding | Surgical repair |
| --- | --- | --- |
| **Proposition 1** | The Jensen argument for unbiased costs with fixed $P^*$ is sound. Positive variance alone does not establish strictness. EC.1.1(b) associates $(1-\eta)^n$ with overestimating success, although this is the all-failure probability. | State an appropriate strict-Jensen condition. Use the correct all-success probability $\eta^n$, and distinguish an existential transition example from generic systematic bias. |
| **Proposition 2** | The proof constructs a feasible adverse row. It does not establish that allocating all slack to the smallest-policy-probability edge is always maximizing; lower endpoints also matter. Zero lower endpoints can make KL expressions infinite. | Say “a feasible adverse kernel,” retain the resulting lower bound, and specify positivity or extended-real conventions. State the conditions behind the $O(\pi_{ik_{\min}})$ assertion. |
| **Proposition 3** | Signed singular vectors do not imply negative entries in their reconstructed matrix. The announced two-portal example also conflicts with an EC argument requiring at least three portals. | Replace the universal/generic claim with “need not preserve positivity,” and supply an actual counterexample with consistent dimensions. Separate this from the aliasing construction. |

A particularly simple repair to Proposition 1’s transition example uses a self-loop/goal row with true success probability $\eta$. On the all-success sample event, $\hat\eta=1$; direct-to-goal control has estimated cost $q$ and true cost $q-\lambda\log\eta$. The discrepancy can grow as $\eta\downarrow0$, but the omitted loop is then common, not rare.

### Disposition of the complete theorem package

| Result | Review disposition |
| --- | --- |
| Propositions 1–3 | Repair as above. |
| Proposition 4 | Validity logic works for complete fallback; stated componentwise scope needs correction. |
| Theorem 1 | Schur positivity, strict sub-Markov property, and linear child conservation are sound under the stated assumptions. The 50% saving concerns child right-hand sides, not total runtime. |
| Theorem 2(a) | Individual envelope validity is defensible under its stability conditions. |
| Theorem 2(b) | **False.** |
| Theorem 2(c) | Requires explicit support, positivity, and policy-domain qualifications. |
| Theorem 3 | Functional bound is defensible; ambiguity-set definition and feature-selection conditions need closure. |
| Theorem 4 | Böhning domination and the residual-corrected mixture argument are defensible; curvature definitions are incomplete. |
| Theorem 5 | Fixed-prefix conditional-IIA calculation is sound; changing-prefix anytime validity and unspecified binomial sequences are not established. |
| Theorem 6 | Defensible conservative upper bound; exact concavity and complete complexity claims are unsupported. |
| Theorem 7 | Supersolution comparison and laminar-capacity greedy optimization are defensible conditional on valid row sets. |
| Corollary 1 | Cannot be endorsed until the statistical, support, fallback, and numerical issues are closed. |

### Novelty boundaries against the six requested references

| Reference | Assessment and required positioning |
| --- | --- |
| **Nilim & El Ghaoui (2005)** | The manuscript’s discussion of projecting coupled likelihood uncertainty onto row sets is substantially accurate. Do not imply that statistical calibration itself begins here. The sharper distinction is the proposed time-uniform construction and shared-parameter KL-SSP certificate. [people.eecs.berkeley.edu](https://people.eecs.berkeley.edu/~elghaoui/Pubs/RobMDP_OR2005.pdf?utm_source=chatgpt.com#page=1) |
| **Wiesemann, Kuhn & Rustem (2013)** | Table 1’s “Given ambiguity set” is materially incomplete. Their work includes confidence regions from observation histories and conservative tractable approximations for nonrectangular problems. Novelty cannot be the existence of data-driven coupled sets or tractable conservative nonrectangular bounds generally. [optimization-online.org](https://optimization-online.org/wp-content/uploads/2010/05/2610.pdf?utm_source=chatgpt.com) |
| **Mannor, Mebel & Xu (2016)** | Their $k$-rectangular structure permits tractability through augmentation. Present this as a distinct tractable coupling structure, rather than treating all earlier coupling as computationally intractable. [Mathematics of Operations Research](https://pubsonline.informs.org/doi/10.1287/moor.2016.0786?utm_source=chatgpt.com) |
| **Goyal & Grand-Clément (2023)** | Factor-based transition uncertainty and its rectangularity conditions are distinct from the paper’s log-linear shared drift. The distinction is useful; fixed factor structure is an assumption, not a misspecification safeguard. [arxiv.org](https://arxiv.org/abs/1811.00215?utm_source=chatgpt.com) |
| **Yin et al. (2022)** | Their offline SSP setting supplies statistical-efficiency results for finite state/action problems. It differs from direct transition control. Avoid implying that the present numerical certificates subsume their learning guarantees. [proceedings.mlr.press](https://proceedings.mlr.press/v180/yin22b.html?utm_source=chatgpt.com) |
| **Grand-Clément, Petrik & Vieille (2026)** | Average/Blackwell robust MDP results provide context, but are not direct absorbing-KL-SSP baselines. The criterion and model differences should remain explicit. [Operations Research](https://pubsonline.informs.org/doi/10.1287/opre.2023.0694?utm_source=chatgpt.com) |

## Referee 2 — Empirical rigor, baselines, and transfer

### R2-P1-1 — The headline portal comparison changes the refinement budget

**Anchors:** abstract; contribution 4 p. 5; §5.3 p. 22; §6.3 pp. 27–29; Table 4 and Figure 3.

The advertised 40.8% synthesis-time reduction and improved deployed cost compare **zero-improvement PQ** with **one-improvement FS**. The paper discloses this on p. 22, but the front-of-paper attribution suggests a portal-only effect.

The matched control already in Table 4 is decisive:

| Improvement rounds | PQ deployed cost | FS deployed cost | PQ synthesis time | FS synthesis time |
| --- | --- | --- | --- | --- |
| 0 | 21.262 | 21.278 | 5.66 s | 6.76 s |
| 1 | 27.149 | 26.988 | 9.75 s | 9.65 s |

At zero matched rounds, PQ is **16.3% faster**, with nearly identical deployed costs. At one matched round, it is slightly slower.

**Required repair:** preserve the confirmation experiment and identify the configurations wherever its headline appears. Promote the matched control. No rerun of a frozen confirmation study is needed merely to correct attribution.

Suggested wording:

> The zero-improvement PQ configuration used 40.8% less synthesis time than the one-improvement FS configuration in confirmation. In the matched zero-improvement ablation, portal synthesis reduced time by 16.3%, with nearly identical deployed costs.

The 12.33-versus-18.08-second total-query comparison and projected amortization likewise describe these configurations.

### R2-P1-2 — Experimental specification and structural witnesses are incomplete

**Anchors:** §6.1 p. 24; §6.2 pp. 26–27; §6.4 pp. 29–30; EC.5–EC.6 pp. 9–11.

The PDFs need a compact, reproducible specification of:

- Network and $q^*,P^*$ generation.
- Continuous-trajectory, reset-episode, or state-selected sampling protocol.
- Feature dimensions, kernels/bandwidths, landmarks, regularization, prior covariance, cost bounds, and noise model.
- Component allocations of the statistical failure budget.
- Hardware, threading, solver versions, tolerances, timing inclusions, and repetition policy.
- State, transition, and control meanings in the fulfillment example.

A concrete documentation mismatch occurs on p. 25: “full witness tables” are cited for transition norms and maximum logit residuals, but **Table EC.2 reports transition “Pass (2/2)” labels without those numerical columns**. Add the actual norm and residual for every instance and adjacency regime.

The fulfillment experiment is explicitly synthetic and uses a three-dimensional operational feature lattice. It supports a **stylized operational illustration**. Define what direct transition control means operationally and soften “Non-Spatial Domain Transfer.” Real industrial data would be a new project, not a necessary repair for this round.

### What the evidence does—and does not—support

Several potential attacks do **not** survive inspection:

- The 81.05% primary endpoint uses the matched **multi-step** tabular baseline, not the weak one-step lower bound.
- The same-policy comparison $69.683\to43.872$, a 37.04% reduction, is useful evidence about coupled certification. The full 81.05% gain additionally includes structural assumptions and policy differences.
- The primary sign test uses eight independent networks; $2^{-8}=1/256$ is correct.
- The oracle-check totals reconcile: $64{,}192+43{,}968=108{,}160$.
- The amortization table reconciles with unrounded timing values.

The remaining width is nevertheless consequential:

$$
W/V^*=38.659/19.065\approx2.028.
$$

The interval does not certify the small observed regret of approximately $1.177$. This limits the operational strength of the certificate. It does not invalidate the interval, and the manuscript deserves credit for reporting $0/192$ queries at $W\le0.15$.

The prior-sensitivity experiment covers one smooth and one discontinuous instance. It cannot support a general claim that conservative bounds “dominate … in practice.” The finite-power misses at $0.25$ and $0.75$ should be reported as limitations, with the coverage interpretation corrected under R1-P1-3.

### R2-P2-1 — Identify the percentage and pooling estimands

**Anchors:** main p. 27; Table EC.1 p. 9.

| Displayed change | Reported reduction | Reduction calculated from displayed means |
| --- | --- | --- |
| 38.923 → 35.043 | 9.56% | 9.97% |
| 37.030 → 32.988 | 10.49% | 10.92% |
| 33.061 → 29.915 | 9.05% | 9.52% |
| 32.159 → 29.285 | 8.55% | 8.94% |

These may be averages of paired per-query percentage reductions, which need not equal a percentage computed from pooled means. Name the estimand rather than presenting the two interchangeably.

Similarly, Table EC.1’s “Mean / Pooled” row mixes mean instance ratios and ratios of pooled quantities. Specify the aggregation column by column; preserve the pre-specified primary endpoint.

## Referee 3 — Narrative, cohesion, and submission presentation

The paper has a coherent architecture: **portal methods generate candidates; shared-parameter uncertainty and policy occupancy certify them**. Algorithm 1 connects these components. I would not reject it as an incoherent collection of methods.

The presentation obscures that architecture by advertising almost every component as a breakthrough. The abstract, contribution list, headings, and conclusion repeat the same percentages and audit counts, while the strongest restrictions appear late.

Rebuild the narrative around three claims:

1. An efficient positive-operator construction for candidate generation.
2. Conditional statistical uncertainty sets, with explicit assumptions and fallback scope.
3. Conservative upper and lower certificates, accompanied by controlled computational evidence.

The false nesting theorem and overclaimed exact optimization must be repaired before this restructuring.

### R3-P1-1 — Abstract and submission-format requirements need correction

**Anchors:** main pp. 1–3 and 32.

The handoff’s **32-page main-text budget is met**. However, current OR instructions specify **30 pages excluding references for regular manuscripts**, with lengthy manuscripts generally up to 40. The category must therefore be resolved; 32 pages is not automatically a rejection under every category. The instructions also require a single-paragraph abstract of at most 200 words, a nonmathematical introduction, title-page subject classifications and area of review, and a code/data accessibility statement. They disallow ordinary footnotes. Their table-specific instructions request placement after references, although an earlier organization section permits tables in main sections; reconcile this with the submission template. [Operations Research](https://pubsonline.informs.org/page/opre/submission-guidelines?utm_source=chatgpt.com)

The supplied abstract is approximately **397 words**, spans three paragraphs, and spills onto a largely empty second page. The title page lacks the prescribed subject-classification information; the introduction contains displayed mathematics; and p. 32 lacks a code/data accessibility statement.

Shortening the abstract and removing repetitive contribution/conclusion material should recover space without deleting essential proofs.

### R3-P1-2 — All four figures are below a reasonable print-legibility standard

**Anchors:** Figure 1 p. 6; Figure 2 p. 25; Figure 3 p. 28; Figure 4 p. 30.

These are vector figures, so resolution is not the problem. Embedded ordinary labels and legends reach approximately **3.5–5 points** in several panels. Readers should not need heavy magnification to interpret the primary evidence.

Enlarge the final-size text, simplify annotations, and split or stack panels. Treat roughly 8-point final-size ordinary labels as a practical redesign target, not as a claimed journal rule.

---

# Mode A2 — De-AI, OOD, and code-agent-scar register

These are **20 editing units**, with repeated instances grouped where indicated. They identify register and precision problems; they do not establish anything about authorship. Mathematical terminology such as Böhning, Ville, Cholesky, IEEE-754, and polymatroid is legitimate.

Quotations preserve the wording, with line breaks removed and mathematics normalized. For sentences interrupted by displays, the offending clause is identified explicitly. Certification-related rewrites presuppose the mathematical repairs above.

### D01 — Exclamation after conditional-IIA cancellation

**Main p. 17, §4.3, closing clause after (26):**

> “so every unknown wall and unobserved edge outside $O_1(i)$ cancels identically!”

**Rewrite:** “Thus the full-support normalizer cancels when the distribution is conditioned on $O_1(i)$.”

### D02 — Promotional emphasis on occupancy independence

**Main p. 19, §5.1, sentence containing (29):**

> “Because the controlled transition kernel $\Pi$ is chosen by the decision maker rather than affected by passive uncertainty, the policy’s exact transient occupancy measure $\nu^\pi := (I-\Pi^\top_{\mathcal X_G\mathcal X_G})^{-1}e_{s_0}\in\mathbb R_{\ge0}^{|\mathcal X_G|}$ is completely invariant to the unknown $(q^*,P^*)$!”

**Rewrite:** “For a fixed controlled kernel $\Pi$, the occupancy measure in (29) does not depend on the unknown passive kernel or holding costs.”

### D03 — Incorrect minimum-bound statement and exclamation

**Main p. 20, Remark 1:**

> “Taking $U(\pi):=\min\{U_{\mathrm{global}}(\pi),U_{\mathrm{row}}(\pi)\}$ guarantees $U_{\mathrm{global}}$ never degrades even on degenerate single-direction paths, while in our 3D confirmation cohort (Section 6) this single inequality cuts upper bounds by 37.04% on identical deployed policies!”

**Rewrite:** “Taking the minimum ensures that the reported bound is no larger than $U_{\mathrm{row}}(\pi)$. In the confirmation study, the global bound was 37.04% smaller on the same deployed PQ policies.”

### D04 — Dramatic language in a numerical stress test

**Main p. 26, §6.1:**

> “Raising the public step radius to $1.50h$ inflates the candidate graph from 100,101 true directed edges (0.0% false positives) to 261,706 candidate edges per network—injecting 161,605 wall-blocked and diagonal false-positive edges (61.8% false-positive fraction)!”

**Rewrite:** “Increasing the candidate radius to $1.50h$ adds 161,605 candidate edges per network; 61.8% of the resulting 261,706 edges are absent from the true graph.”

### D05 — Defensive engineering voice

**Main p. 22, finite-precision paragraph:**

> “Because sparse linear solves and Cholesky factorizations execute in IEEE-754 double precision, we do not trust raw floating-point outputs blindly.”

**Rewrite:** “We enclose errors from double-precision sparse solves and Cholesky factorizations using outward-rounded residual bounds.”

Use this only after providing the missing enclosure argument.

### D06 — Repeated audit-report terminology

**Main p. 23, computational protocol:**

> “Every certified bound $(L,U)$ across all studies is audited post-seal by an exact zero-slack arbitrary-precision interval oracle solving the true $(q^*,P^*)$ linear system without tolerance margins (detailed in Electronic Companion EC.4); across the primary confirmation study (43,968 checks) and all four supplementary studies (64,192 checks), all 108,160 zero-slack checks pass with 0 violations and 0 undecided outcomes.”

**Rewrite:** “After the policies and bounds were fixed, an independent interval procedure checked them against the true model without a numerical tolerance allowance. All 108,160 comparisons were verified; EC.4 describes the procedure and the allocation across studies.”

### D07 — “Completely fresh” as an internal development label

**Main p. 24, Experimental Design:**

> “We generate eight completely fresh, independently seeded 3D curved multi-chamber bottleneck networks ($N\approx15,600$ transient states, 6-neighbor collision-free lattice connectivity plus lazy self-loops, smooth spatial holding cost $q^*$ and directional drift field $b^*$, KL temperature $\lambda=1.0$).”

**Rewrite:** “We evaluate eight independently generated three-dimensional bottleneck networks with approximately 15,600 transient states, collision-free six-neighbor connectivity, lazy self-loops, smooth holding costs and drift, and $\lambda=1$.”

If exclusion from development is important, document that separately.

### D08 — Self-congratulation around a limitation

**Main p. 25, primary findings:**

> “At the same time, we report transparently that the ultra-tight absolute width threshold $W\le0.15$ remains unreached (0/192 queries) at $T=4.6\times10^5$ transitions—a finite-sample horizon consequence explained quantitatively in Section 6.3.”

**Rewrite:** “No query attained $W\le0.15$ at $T=460,000$. Section 6.3 examines the remaining uncertainty.”

### D09 — “Post-seal contracts” register

**EC p. 9, EC.5; related wording on main p. 25:**

> “Table EC.2 reports the post-seal finite-feature structural witness diagnostics (cost contracts 8/8 and transition contracts 16/16 across both KG-Known and KG-Radius).”

**Rewrite:** “Table EC.2 reports verification of the finite-feature cost assumption on all eight instances and of the transition assumption in both adjacency regimes.”

Add the missing numerical transition witnesses.

### D10 — Internal figure nickname

**Main p. 28, Figure 3(c) title:**

> “Multi-Query Amortization (Fresh-8)”

**Rewrite:** “Multi-Query Amortization (Eight Confirmation Networks)”

### D11 — “Pinned” cohort and overloaded protocol narration

**Main pp. 27–28, §6.3; repeated “pinned” wording on p. 29:**

> “We investigate both questions via controlled ablations on the four 3D development networks (96 queries, $V^*=19.960$, 12,096 zero-slack checks, 0 violations) alongside projected serial amortization computed directly from the pinned eight-network confirmation timings (Figure 3).”

**Rewrite:** “We use four development networks for the controlled ablations and the recorded confirmation timings for the amortization calculation (Figure 3).”

Keep sample sizes and check totals in the table or experimental protocol.

### D12 — Defensive parenthetical about preserving results

**Main p. 28, price-of-conservatism paragraph:**

> “Sweeping pessimistic refinement rounds cleanly isolates the mechanism behind the confirmation cost advantage (note that this controlled ablation runs on the development cohort to explain the mechanism without modifying the frozen confirmation protocol).”

**Rewrite:** “The development-cohort ablation varies the number of pessimistic refinement rounds while holding the other settings fixed.”

### D13 — Announcing one’s own transparency

**Main p. 29, §6.4:**

> “Table 5 and Figure 4(a) highlight three operational takeaways with complete empirical transparency:”

**Rewrite:** “Table 5 and Figure 4(a) show three patterns in the sensitivity sweep:”

### D14 — Undefined “regimes / tracks / modes” taxonomy

**Main p. 30, Table 5 caption:**

> “All 25,152 Zero-Slack Oracle Checks Across Both Regimes, Both Tracks, and Both Modes Pass with Zero Violations.”

**Rewrite:** “All 25,152 oracle checks passed across the two test environments, two adjacency regimes, and two synthesis methods.”

Similarly replace “track–multiplier combinations” with the actual experimental factors.

### D15 — Empirical success presented as theorem corroboration

**Main pp. 30–31, §6.4:**

> “This cleanly corroborates Proposition 4: GoF provides strong empirical protection against severe misspecification while remaining a finite-power falsification test rather than an infallible assumption oracle, reinforcing our prescription to err on the side of conservative prior bounds ($\gamma_{\mathrm{prior}}\in[1.5,2.0]$).”

**Rewrite:** “The tests detected the discontinuities considered here but missed some envelope violations. GoF acceptance therefore does not verify the structural assumptions; the absence of oracle violations in those cases is an empirical finding.”

### D16 — Mechanical signposting

**Main p. 31, §7 opening:**

> “We distill four operational prescriptions for practitioners and researchers, followed by clear mathematical and statistical scope boundaries.”

**Rewrite:** “The experiments suggest four implications for choosing uncertainty models and policy-synthesis procedures.”

### D17 — Generic aspirational conclusion

**Main p. 32, final sentence:**

> “We hope that the occupancy-duality and prefix-conditional-IIA mechanisms developed here will prove broadly useful across robust dynamic programming, stochastic network routing, and safety-critical sequential decision making.”

**Rewrite:** “The resulting method provides conditional value certificates for repeated target queries in directly controlled KL-SSPs.”

Deleting the original sentence is also reasonable.

### D18 — Reference to a nonexistent “canonical symbol table”

**EC p. 1, opening paragraph:**

> “All notation follows the canonical symbol table in the main manuscript identically.”

**Rewrite:** “We use the notation introduced in §1.4 of the main paper.”

There is no corresponding canonical symbol table in the supplied main PDF.

### D19 — “Hardened” software-release language

**EC p. 8, EC.4 opening:**

> “Every numerical certificate returned by Algorithm 1 is hardened against IEEE-754 binary64 rounding errors ($u_{\mathrm{mach}}=2^{-53}$, subnormal threshold $\eta_{\mathrm{sub}}=2^{-1074}$) via a posteriori residual enclosures (Higham, 2002):”

**Rewrite:** “We enclose binary64 rounding errors in the reported bounds using the following a posteriori residual estimates:”

The enclosure proof still needs the repairs in R1-P1-6.

### D20 — Implementation-history narrative embedded in mathematical verification

**EC p. 9, EC.4 item 3:**

> “In the counterfactual lower-bound attribution study (Section 6.3), simplex row upper caps $u_{ij}\le1-\sum_{k\ne j}l_{ik}$ are computed via exact exclusion prefix/suffix downward sums with outward upward complement (verified against exact rational arithmetic across all 62,433 rows with 0 exclusions, avoiding cancellation when a single entry dominates the row sum; the baseline confirmation planner retains its original sealed implementation untouched and is verified post-seal by the zero-slack oracle below).”

**Rewrite:** “For the counterfactual study in §6.3, each simplex cap is computed using outward-rounded sums that exclude the corresponding entry. All 62,433 rows were included in the comparison with exact rational arithmetic. The confirmation results use the original implementation, whose reported bounds were checked by the independent procedure below.”

Move the implementation distinction into a concise reproducibility note and define what “0 exclusions” means.

### Additional notation and bibliography polish

These are separate from the 20 register units:

- **R3-P2-2 — Minor terminology/symbol corrections:** main p. 8 defines a general matrix infinity norm without absolute values; add them or restrict the statement to nonnegative matrices. On p. 16, replace “unique strictly concave maximum a posteriori estimate” with “unique maximizer of the strictly concave penalized log-likelihood.” On p. 30, $0.325$ is the scaled transition complexity **cap**, not the true norm $\|\theta^*\|$. On p. 29, replace “0/0 lower/upper ordering violations” with “no lower- or upper-bound ordering violations.”
- **R3-P2-3 — Complete bibliography records:** several entries omit readily available identifiers or venue details. Satheesh et al. has arXiv identifier **2602.11387**; Li–Bertsekas has **2507.01324**; Schnitzer–Abate–Parker has a QEST+FORMATS 2026 proceedings record; Yin et al. has a complete PMLR record. These are real references needing completion, not fabricated-citation findings. [arxiv.org](https://arxiv.org/abs/2602.11387?utm_source=chatgpt.com)

**Blind-review screening:** I found no author identity, affiliation, email, identifying repository link, or obvious identity-bearing PDF metadata leak. Internal nicknames such as “Fresh-8” are presentation scars, not demonstrated anonymity breaches.

---

# Mode A3 — Rendered PDF visual and layout review

## Eight visual defect locations

| ID | Exact location | Finding | Severity and repair |
| --- | --- | --- | --- |
| **V1** | Main pp. 1–2, abstract | Abstract overflows onto a largely empty second page. | Front-matter/flow defect; covered by R3-P1-1. Shorten and reflow. |
| **V2** | Main p. 6, Figure 1 | Dense two-panel schematic; ordinary text approximately 4.4–6 pt, with smaller subscripts. | Print-legibility blocker; R3-P1-2. Enlarge and simplify; move detailed equations into prose. |
| **V3** | Main p. 7, Table 1 | Awkward heading and word wrapping: “Geome-try,” “Cali-bration,” “Com-plexity,” “polyma-troid.” | **V-P2-1.** Shorten headings and rebalance columns; do not shrink further. |
| **V4** | Main pp. 19–20, Theorem 6(a) | A single cost expression breaks across pages, leaving its additive tail at the top of p. 20. | **V-P2-2.** Keep the display together or restructure it as an aligned numbered expression. |
| **V5** | Main p. 25, Figure 2 | Three compressed panels; some ordinary legend/annotation text approximately 3.8–5 pt; low-contrast gray note. | Print-legibility blocker; R3-P1-2. Enlarge, redistribute panels, and increase contrast. |
| **V6** | Main p. 28, Figure 3 | Legends approximately 3.5–3.7 pt; crowded annotations; “Fresh-8” title. | Print-legibility blocker; R3-P1-2, with D10. Enlarge and simplify annotations. |
| **V7** | Main p. 30, Figure 4 | Legends approximately 4 pt and crowded annotations. Filled/hollow marker semantics need explicit wording. | Print-legibility blocker; R3-P1-2. Clarify that acceptance is not verified model validity. |
| **V8** | EC pp. 9–11, Tables EC.2–EC.4 and References | Pending tables appear after EC.6 begins. Table EC.4 interrupts a bibliography entry between pp. 10 and 11. | **V-P2-3.** Flush pending floats before EC.6 and before References. |

There is **no observed hard clipping or substantial margin spillover** in the main tables, EC tables, or equations. The principal hard usability problem is figure text size. Table 1 wrapping and the two page-flow problems are surgical layout repairs.

The mixed aggregations in Table EC.1 and percentages on main p. 27 are content issues, not visual decimal-alignment defects.

## Main manuscript: page-by-page ledger

“Clear” below means no additional visual defect was observed on that page; it does not endorse its mathematical content.

| Page | Rendered-page assessment |
| --- | --- |
| **1** | Title and body readable; abstract too long and continues to p. 2. **V1.** |
| **2** | Short abstract continuation and keywords leave excessive unused space. **V1.** |
| **3** | Introduction and equation (1) render cleanly; introduction mathematics is a format issue. |
| **4** | Contribution text renders cleanly; dense but not clipped. |
| **5** | Long contribution discussion; next subsection begins near the bottom with text. No stranded header. |
| **6** | Figure 1 is too dense and too small at print scale. **V2.** |
| **7** | Table 1 fits the page; awkward column and word wrapping. **V3.** |
| **8** | Notation and equation (2) render cleanly. |
| **9** | Bellman/data definitions readable; no equation spillover. |
| **10** | Propositions 1–2 render cleanly. |
| **11** | Proposition 3 and start of §3 render cleanly. |
| **12** | Block matrix and Schur-complement displays render correctly; no visible matrix corruption. |
| **13** | Theorem 1 and equation (15) fit cleanly. |
| **14** | Theorem 2 continuation and Assumption 2 readable. |
| **15** | Long functional bound fits; equation number remains visible. |
| **16** | Dense Theorem 4 page, but equations and text remain within the text area. |
| **17** | Prefix-IIA construction renders cleanly; prose exclamation is a copy-edit issue. |
| **18** | Theorem 5 and Proposition 4 render cleanly. |
| **19** | Theorem 6(a) display starts here and breaks awkwardly. **V4.** |
| **20** | Additive tail of previous display at page top. Equation (33) fits. **V4.** |
| **21** | Theorem 7 and associated displays render cleanly. |
| **22** | Algorithm 1 fits and remains readable; no clipped pseudocode. |
| **23** | Corollary and computational overview render cleanly. |
| **24** | Table 2 fits; numerical columns and method groups are readable. |
| **25** | Figure 2 legends and annotations are too small. **V5.** |
| **26** | Stress-test and fulfillment discussion render cleanly. |
| **27** | Table 3 fits; percentage questions are substantive, not alignment defects. |
| **28** | Table 4 is readable; Figure 3 is not comfortably readable at print size. **V6.** |
| **29** | Attribution and sensitivity text render cleanly. |
| **30** | Table 5 fits; Figure 4 needs larger labels and clearer marker semantics. **V7.** |
| **31** | Conclusion/insight list renders cleanly; claims need substantive recalibration. |
| **32** | Main text ends here; no visual overflow. Missing accessibility statement is a content requirement. |
| **33** | References readable; URLs wrap without visible clipping. |
| **34** | References readable and aligned. |
| **35** | References readable; incomplete records are bibliographic issues. |
| **36** | Short final reference page is normal; remaining whitespace is not a defect. |

## Electronic Companion: page-by-page ledger

| Page | Rendered-page assessment |
| --- | --- |
| **1** | Title and Proposition 1 proof readable. |
| **2** | Propositions 2–3 and Theorem 1 proof render cleanly. |
| **3** | Theorem 1–2 proof continuation readable. |
| **4** | Cost-confidence proof and aligned displays fit. |
| **5** | Mixture proof is dense but unclipped. |
| **6** | Curvature, prefix, and fallback proof text render cleanly. |
| **7** | Upper-bound proof readable; no display spillover. |
| **8** | Lower-bound proof and start of EC.4 fit cleanly. |
| **9** | Table EC.1 fits; EC.6 starts before pending EC.5 tables appear. **V8.** |
| **10** | Tables EC.2–EC.3 readable; References begin before the remaining float. **V8.** |
| **11** | Table EC.4 is readable but interrupts the bibliography continuation. **V8.** |

Across both PDFs, I found no rendered ?? cross-references, conspicuously missing glyphs, or broad text/table clipping.

---

# Associate Editor: convergence requirements

The repair order should be:

1. **Correct Theorem 2(b)** and all dependent monotonicity claims.
2. **Close statistical validity:** frozen-prefix construction, time-uniform binomial bounds, error allocation, and fallback quantifiers.
3. **Close certificate applicability:** support reachability, missing set/radius definitions, and numerical enclosure proofs.
4. **Recast Theorem 6 accurately** as conservative occupancy-based upper certification; repair motivating propositions and literature comparisons.
5. **Correct empirical attribution** using the existing matched-round controls; supply the missing protocol and witness values.
6. **Rebuild the abstract and figures**, then apply the finite copy-edit list and surgical float repairs.

The seven P2 groups are: percentage/aggregation definitions (**R2-P2-1**); register and repetition (**R3-P2-1**, encompassing D01–D20); minor terminology/symbol corrections (**R3-P2-2**); bibliography completion (**R3-P2-3**); Table 1 wrapping (**V-P2-1**); split display (**V-P2-2**); and EC float order (**V-P2-3**).

The review itself is complete. Submission readiness is not achieved because the unresolved issues include a demonstrated false theorem and unsupported coverage claims.

YAML

`P0_count: 1
P0_issues:
  - id: R1-P0-1
    anchor: "Main pp. 13–14, equation (15), Theorem 2(b); EC p. 3, EC.1.5(b)"
    issue: "Raw lower and upper envelopes need not tighten under refinement."

P1_count: 11
P1_issues:
  - id: R1-P1-1
    anchor: "Main p. 1; p. 5 contribution 3; p. 7 Table 1; pp. 19–20 §5.1; EC p. 7"
    issue: "Upper relaxation advertised as exact concave reformulation; horizon and complexity overclaims."
  - id: R1-P1-2
    anchor: "Main pp. 17–18 §4.3 and Theorem 5; p. 23 Corollary 1; EC p. 6"
    issue: "Changing-prefix anytime guarantee and time-uniform binomial construction not established."
  - id: R1-P1-3
    anchor: "Main p. 18 Proposition 4; p. 23 Corollary 1; p. 30 Table 5; EC p. 6"
    issue: "Componentwise fallback does not imply Assumption-1-only validity of the full certificate."
  - id: R1-P1-4
    anchor: "Main pp. 15–17 Theorems 3–4; p. 21 Theorem 7; EC pp. 4–6 and 8"
    issue: "Coupled cost set, curvature radius, and certified row-KL radius require explicit definitions."
  - id: R1-P1-5
    anchor: "Main p. 9 §2.1; p. 14 Theorem 2(c); p. 22 Algorithm 1; p. 23 Corollary 1"
    issue: "Observed-support reachability and failure-to-certify behavior are unspecified."
  - id: R1-P1-6
    anchor: "Main pp. 15 and 22–23; EC pp. 8–9, EC.4"
    issue: "Finite-precision protocol does not supply the promised complete enclosure proof."
  - id: R1-P1-7
    anchor: "Main pp. 10–11, Propositions 1–3; EC pp. 1–2, EC.1.1–EC.1.3"
    issue: "Strictness, sampling-event, maximizing-row, and SVD-positivity claims need correction."
  - id: R2-P1-1
    anchor: "Main abstract; p. 5 contribution 4; p. 22 §5.3; pp. 27–29 §6.3 and Table 4"
    issue: "Headline portal speed and policy-quality comparison uses unequal refinement budgets."
  - id: R2-P1-2
    anchor: "Main pp. 24–30 §6; EC pp. 9–11, EC.5–EC.6 and Table EC.2"
    issue: "Replication protocol, operational semantics, and numerical transition witnesses are incomplete."
  - id: R3-P1-1
    anchor: "Main pp. 1–3 and 32"
    issue: "Abstract, submission category, front matter, and accessibility statement need correction."
  - id: R3-P1-2
    anchor: "Main p. 6 Figure 1; p. 25 Figure 2; p. 28 Figure 3; p. 30 Figure 4"
    issue: "All four figures require readable final-size typography."

P2_count: 7
P2_ids:
  - R2-P2-1
  - R3-P2-1
  - R3-P2-2
  - R3-P2-3
  - V-P2-1
  - V-P2-2
  - V-P2-3

visual_defects_count: 8
visual_defects:
  - "V1: Main pp. 1–2, abstract spill and excessive continuation-page whitespace."
  - "V2: Main p. 6, Figure 1, undersized text and dense panels."
  - "V3: Main p. 7, Table 1, awkward column and word wrapping."
  - "V4: Main pp. 19–20, Theorem 6(a), split mathematical display."
  - "V5: Main p. 25, Figure 2, undersized legends and annotations."
  - "V6: Main p. 28, Figure 3, undersized legends and crowded annotations."
  - "V7: Main p. 30, Figure 4, undersized labels and unclear marker semantics."
  - "V8: EC pp. 9–11, Tables EC.2–EC.4, float order and bibliography interruption."

de_ai_scars_count: 20
new_direction_proposed: no
goal_achieved: no
verdict: major_revision`

main_or.pdfPDF打开文件ecompanion_or.pdfPDF打开文件
