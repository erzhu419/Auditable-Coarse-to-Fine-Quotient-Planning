## Verdict

**minor_revision — P0: 0; P1: 2.**

The strongest lasting *Operations Research* rejection argument concerns **operational significance and scope**. That argument is substantially acknowledged in the revised manuscript and does not invalidate the sealed results.

**The current PDFs nevertheless contain two reproducible mathematical errors in the electronic companion that should be corrected before submission.** Both are local manuscript defects. The frozen implementation already uses operations that avoid the respective problems, so these findings do **not** require rerunning fresh8 or the supplementary sweep.

I checked the attached PDFs against [commit d9142655ddc54973bafe22a87b9c3e15233fae84](https://github.com/erzhu419/Auditable-Coarse-to-Fine-Quotient-Planning/commit/d9142655ddc54973bafe22a87b9c3e15233fae84). They are byte-identical to the committed versions. The audit covered the full manuscripts, relevant implementation, task-level numerical reconciliation, and targeted counterexamples. All **11 frozen confirmation source hashes**, **7 supplementary source hashes**, and the checked public ledger/manifest bindings agree.

This review did **not** rerun the expensive experiments or cold-replay the eight unavailable compressed policy archives. Its independent numerical verification consists of recalculating the public task-level ledgers and checking their hash bindings.

The complete review and executable counterexamples are available here:

- SPQL_OR_d914265_Audit_Reproductions.zip

## 1. Strongest hostile Referee #2 rejection paragraph

**Exactly 200 words.** This targets the strongest enduring OR significance objection, rather than the two repairable proof errors discussed below.

> The manuscript demonstrates substantial relative tightening of conservative certificates, but it does not show that this tightening enables a consequential operational decision. After the headline 81% improvement, the mean confirmed width still exceeds twice the mean optimum, and none of 192 queries reaches the stated absolute tolerance. The observed small regret is therefore validated by an oracle rather than certified at a useful operational accuracy. Moreover, direct control of successor distributions makes occupancy independent of the uncertain passive kernel, so the central tractability mechanism belongs to a specialized KL control model. The experiments use structured synthetic networks and declared feature envelopes; relabeling a feature lattice as a fulfillment network does not establish industrial relevance. Unknown adjacency delivers substantially smaller gains, the matched computational advantage is modest, and initialization requires amortization. The valuable same policy attribution isolates a certification mechanism, but neither the 81% headline nor zero oracle violations demonstrate meaningfully improved decision selection or reliable stopping. The paper appropriately discloses these limitations, but disclosure does not establish the contribution expected from a lengthy Operations Research article. I would need a convincing account of which decisions become certifiably feasible, or which established specialized methods cannot deliver comparable guarantees, before recommending publication.

The factual premises are documented in main §§6–7. The judgment about their sufficiency for OR is a hostile referee’s assessment, not a mathematical consequence or a claim about a formal journal requirement.

## 2. Two mandatory P1 corrections

### OR-P1-01 — The adjoint–oscillation bound omits interior uncertainty

**Location:** electronic companion, **p. 5, EC.1.5**, final paragraph, [source line 198](https://github.com/erzhu419/Auditable-Coarse-to-Fine-Quotient-Planning/blob/d9142655ddc54973bafe22a87b9c3e15233fae84/paper_or/ecompanion_or.tex#L198). Main p. 14 points to this criterion in [§3.3, source line 104](https://github.com/erzhu419/Auditable-Coarse-to-Fine-Quotient-Planning/blob/d9142655ddc54973bafe22a87b9c3e15233fae84/paper_or/sections/sec3_portal_quotient.tex#L104).

The companion asserts

$$
\bar z_{\mathcal B}(s_0)-\underline z_{\mathcal B}(s_0)
\le
\sum_a\psi_a\,\operatorname{osc}_{B_a}(z),
\qquad
\psi^\top=e_{s_0}^{\top}\bar H(I-\bar K)^{-1}.
$$

**This inequality is false for the distinct lower and upper operators used in the surrounding statement.** Their interior responses can differ even when their portal values coincide.

#### Exact three-state counterexample

Take states $s,p,g$, start $s$, target $g$, separator $\{p\}$, and $\lambda=1$. Set

$$
P(s,p)=P(s,g)=\frac12,\qquad P(p,g)=1,
$$

with

$$
q_p=\log 2,\qquad q_s\in[\log 2,\log 4].
$$

The lower and upper nonterminal killed-weight rows are

$$
\underline M_s=(0,\tfrac18,\tfrac18),\qquad
\bar M_s=(0,\tfrac14,\tfrac14),\qquad
\underline M_p=\bar M_p=(0,0,\tfrac12).
$$

Choose the true survival at $s$ as $3/8$, so $q_s^*=\log(8/3)$. The envelopes are ordered, all costs are positive, the common separator is valid, and the upper killed exterior matrix has infinity norm $1/4<1$.

Since the portal does not return to the room,

$$
\underline K=\bar K=0,\qquad
\underline f=\bar f=\frac12,\qquad
\underline u=\bar u=\frac12.
$$

The singleton portal oscillation is therefore **zero**. But harmonic extension gives

$$
\underline z(s)=\frac18+\frac18\frac12=\frac3{16},
\qquad
\bar z(s)=\frac14+\frac14\frac12=\frac38.
$$

Thus the advertised inequality requires

$$
\boxed{\frac3{16}\le 0.}
$$

The exact Fraction reproduction in the audit package verifies these calculations and assumptions.

#### Required repair and scope

Remove the claimed bound on total width. Present the adjoint score as a **refinement scheduling heuristic within a fixed synthesis channel**, or supply a new bound with the missing interior/operator-uncertainty contribution.

A suitable replacement is:

> Within each fixed synthesis channel, adjoint-weighted block oscillations guide refinement as a scheduling heuristic. Global enclosure and properness follow from the verified block fixed-point bounds and full-state residual checks.

This matches the implementation more closely. The frozen [Howard routine](https://github.com/erzhu419/Auditable-Coarse-to-Fine-Quotient-Planning/blob/d9142655ddc54973bafe22a87b9c3e15233fae84/learned_portal_phase3/spql_core.py#L2248) genuinely selects whole rows of $Kv+r$, and [coarse synthesis](https://github.com/erzhu419/Auditable-Coarse-to-Fine-Quotient-Planning/blob/d9142655ddc54973bafe22a87b9c3e15233fae84/learned_portal_phase3/kriging_green_certificates/multistep_certificates_and_spql.py#L2901) operates on a fixed channel with subsequent verification.

**Theorem 2’s enclosure, nested-refinement, and smoothed-lifting conclusions survive.** This P1 concerns the additional inequality inside its companion proof.

### OR-P1-02 — The approximate-MAP correction uses an uncertified radius

**Locations:** main **p. 18, Theorem 4**, following equation (27), [source line 126](https://github.com/erzhu419/Auditable-Coarse-to-Fine-Quotient-Planning/blob/d9142655ddc54973bafe22a87b9c3e15233fae84/paper_or/sections/sec4_kriging_green_ambiguity.tex#L126); companion **p. 7, EC.2.2**, final parenthesis, [source line 264](https://github.com/erzhu419/Auditable-Coarse-to-Fine-Quotient-Planning/blob/d9142655ddc54973bafe22a87b9c3e15233fae84/paper_or/ecompanion_or.tex#L264).

The proof correctly derives

$$
R_0=\sqrt{\frac{2\bar\tau}{m}},
\qquad m=\lambda_{\min}(\Lambda_0),
$$

around the **exact stationary MAP**. It then says that an approximate optimizer can be accommodated by adding

$$
\|\nabla g(\tilde\theta)\|_2 R_0
$$

to $\bar\tau$.

The original $R_0$ has not been established as a radius around $\tilde\theta$. Consequently, the claimed bound on the linear term and the curvature factors computed from that radius are unsupported.

#### Minimal deterministic counterexample

Let $g(\theta)=-\theta^2/2$, $r=\sqrt{2\bar\tau}$, and $\tilde\theta=\epsilon>0$. The exact-MAP sublevel set contains $-r$.

The stated one-pass adjustment produces radius

$$
\sqrt{r^2+2\epsilon r},
$$

whereas the distance from $\tilde\theta$ to $-r$ is $r+\epsilon$. For every $\epsilon>0$,

$$
r+\epsilon>\sqrt{r^2+2\epsilon r}.
$$

Thus the claimed enclosure of the sublevel set fails even for arbitrarily small optimizer displacement. This example concerns the deterministic enclosure step; it does not assert that this endpoint satisfies the statistical prior cap.

The package also supplies a fully threshold-compatible binary-transition example at $\delta=0.05$. With

$$
\Lambda_0=10^{-16},\quad B_\theta=1,\quad
\phi=(0,10^{-11}),\quad \theta^*=0,\quad T=1,
$$

an approximate center $\tilde\theta=7\times10^8$ satisfies an absolute gradient tolerance of $10^{-6}$. The manuscript’s literal recipe excludes the true parameter for both possible observations. The corrected recipe includes it.

That scaled example tests the unqualified **gradient-tolerance** extension. It is not an observed production failure; the complete implementation’s norm GoF guard would also reject that particular center.

#### Required repair

For $h=\nabla g(\tilde\theta)$, $G=\|h\|_2$, first establish

$$
\frac m2r^2\le \bar\tau+Gr,
$$

and use the certified outer radius

$$
r_E=\frac{G+\sqrt{G^2+2m\bar\tau}}{m}.
$$

Compute valid curvature factors on this enclosing ball. For the resulting precision factor $L$, set

$$
a_L=\|L^{-\top}h\|_2,
\qquad
R=a_L+\sqrt{a_L^2+2\bar\tau}.
$$

An explicitly proved self-consistent equivalent is also acceptable.

**The frozen implementation already uses this shifted quadratic form**, with outward pads, at [lines 1303–1304](https://github.com/erzhu419/Auditable-Coarse-to-Fine-Quotient-Planning/blob/d9142655ddc54973bafe22a87b9c3e15233fae84/learned_portal_phase3/kriging_green_certificates/kriging_transition_certificate.py#L1303) and the fallback at lines 1336–1337. The exact-MAP theorem remains sound; the finite-tolerance paragraph should be brought into agreement with the code.

## 3. Historical consistency and claim-calibration audit

### Principal numerical claims reconcile

The following values were recalculated from the public task-level records, rather than accepted from the manuscript’s rounded tables.

| Topic | Independent reconciliation | Audit conclusion |
| --- | --- | --- |
| **Frozen primary endpoint** | The operative protocol explicitly names **PQ Track 2A / known-support multistep tabular PQ** | The revised manuscript’s known-adjacency primary attribution matches the sealed protocol. |
| **Equal-map reduction** | Mean ratio $0.18948454147$, reduction **81.05154585%** | **81.05% is correct.** |
| **Pooled reduction** | Ratio $0.18932822340$, reduction **81.06717766%** | **81.07% is correct.** Keep it distinguished from the equal-map statistic. |
| **Sign test** | Ratios $0.1823275$–$0.1925176$; 8/8 below 0.50; $p=1/256$ | Correct. The independent units are **eight networks**. |
| **Finite-sample accuracy** | $38.6592731/19.0646734=2.02779624$; **0/192** reach $W\le0.15$ | The paper correctly discloses that the small realized regret is not certified by this width. |
| **Same-policy coupling** | PQ mean upper bound $69.6827344\to43.8723505$, reduction **37.0398551%** | Correct as a **ratio of pooled means**. Mean per-query percentage reduction is **34.0156845%**. |
| **Track 2B confirmation** | PQ pooled ratio **0.5469327**; FS **0.5304975**; PQ **0/8** below 0.50 | Correctly separated from the primary Track 2A result. |
| **1.50h radius stress** | Mean false-edge fraction **61.7506%**; structural cap **19**, tabular cap **8** | Main p. 29 discloses the differing degree caps. Preserve that qualification. |
| **Matched zero-round synthesis** | PQ $5.655627$ s versus FS $6.760022$ s | **16.33715%**, correctly reported as 16.3%. |
| **Fresh8 synthesis comparison** | PQ0 $8.354027$ s versus FS1 $14.107430$ s | **40.78279%**, correctly identified as changing refinement count. |
| **Six-hub illustration** | Four synthetic networks; 64 queries; PQ $J=21.2947326$, $W=19.4861404$ | Reported cost and approximately 65% width reduction reconcile. |
| **Counterfactual attribution** | Transition contributes approximately **72.5–72.9%** of upper excess; lower interaction **−1.336506** | Correct. Preserve the signed interaction and counterfactual interpretation. |
| **Oracle total** | $43{,}968+16{,}128+10{,}816+12{,}096+25{,}152=108{,}160$ | Correct; retained classifications are all PASS. |

Sources are the [sealed fresh8 protocol](https://github.com/erzhu419/Auditable-Coarse-to-Fine-Quotient-Planning/blob/d9142655ddc54973bafe22a87b9c3e15233fae84/retained_evidence/green_kriging_option_b_e2_confirmation_fresh8/protocol.json), [verified fresh8 ledger](https://github.com/erzhu419/Auditable-Coarse-to-Fine-Quotient-Planning/blob/d9142655ddc54973bafe22a87b9c3e15233fae84/retained_evidence/green_kriging_option_b_e2_confirmation_fresh8/summary_verified.json), and [completed supplementary evidence](https://github.com/erzhu419/Auditable-Coarse-to-Fine-Quotient-Planning/blob/d9142655ddc54973bafe22a87b9c3e15233fae84/retained_evidence/or_supplementary_v1/REPORT_OR_SUPPLEMENTARY.md). The audit package contains the independent aggregation.

### Mathematical boundaries that are now correctly stated

I found no additional substantive defect in the exact-MAP transition theorem, fixed-prefix conditional-IIA argument, componentwise fallback proposition, occupancy upper relaxation, or optimistic lower-bound argument.

The manuscript now makes several essential distinctions correctly:

- **Direct KL control:** occupancy is independent of the uncertain passive kernel because the deployed successor distribution is directly selected.
- **Upper relaxation:** Theorem 6 gives a convex-majorant bound, without claiming to solve general nonrectangular robust control exactly.
- **Fixed prefix:** the 50/50 split is frozen before suffix inference; it is not a rolling split recomputed at stopping times.
- **Fallback probability:** Proposition 4 states a joint fallback-and-failure bound. It does not claim conditional coverage given rejection.
- **Arithmetic:** Corollary 1 is an exact-real statement. Remark 2 and EC.4 expressly retain the distinction between the frozen subtraction cap and Exp. 3’s directed exclusion sums.
- **Coverage:** $\delta=0.05$ is per network and per certified method, with the specified within-network simultaneous coverage. It is not a family-wise 95% guarantee over the entire experimental roster.

These boundaries should remain explicit in the abstract’s interpretation, contribution discussion, and cover letter. They are supported by [§4](https://github.com/erzhu419/Auditable-Coarse-to-Fine-Quotient-Planning/blob/d9142655ddc54973bafe22a87b9c3e15233fae84/paper_or/sections/sec4_kriging_green_ambiguity.tex), [§5](https://github.com/erzhu419/Auditable-Coarse-to-Fine-Quotient-Planning/blob/d9142655ddc54973bafe22a87b9c3e15233fae84/paper_or/sections/sec5_occupancy_duality_and_synthesis.tex), and [§7.2](https://github.com/erzhu419/Auditable-Coarse-to-Fine-Quotient-Planning/blob/d9142655ddc54973bafe22a87b9c3e15233fae84/paper_or/sections/sec7_insights_and_conclusion.tex).

### GoF at 0.25 and 0.75 — the limitation is real

The paper appropriately acknowledges that GoF acceptance does not establish the structural assumptions.

For the transition envelope at $\gamma=0.25$, the historical separating evidence gives necessary whitened norms exceeding **0.3362069551** for Track 2A and **0.3305738253** for Track 2B, against the declared **0.325** cap. This supports an actual missed envelope violation.

For the cost envelope at $\gamma=0.75$, the existing constructive checker’s failure alone would not prove infeasibility. I therefore checked this point separately. An independent dual witness establishes that any feasible cost envelope needs

$$
B_q>0.42722634935,
$$

whereas the declared cap is $0.375$. The separating inequality has a margin greater than **0.053211765993**, verified using exact rational arithmetic on the reconstructed basis with an outward allowance for cost centering. The evidence and checker are included in the reproduction package.

**Accordingly, I do not count the 0.75 misspecification statement as a false claim.** Preserve the separating evidence if retaining the stronger language of actual envelope violation; a failed least-squares witness should not itself be presented as its proof.

The retained zero-violation outcomes in these cells remain empirical findings outside the failed structural premise. They do not establish distribution-free safety after GoF acceptance. The manuscript’s [§6.4 discussion](https://github.com/erzhu419/Auditable-Coarse-to-Fine-Quotient-Planning/blob/d9142655ddc54973bafe22a87b9c3e15233fae84/paper_or/sections/sec6_computational_study.tex#L183) makes that limitation substantially clear.

### Older historical results also reconcile

The older figures requested by the broader historical audit match their retained records:

- Active/passive regret improvement **2.8250547**, paired-$t$ interval **[2.2439147, 3.4061946]**.
- Portal dimensions **577.25 → 96.2604167**, or **83.32431%** reduction.
- $47^3$ planning savings **28.80223%**, or **28.02817%** including shared GP fitting and assembly.
- The multiscale denominators **2,304 events / 1,080 block-epoch slots / 792 distinct geometries / 792 method-tagged policy evaluations**.
- Simplex diagnostic reductions approximately **0.00194404% / 0.000367078%**, and CE reductions **11.5786–12.2771%**.

One provenance qualification should remain visible: the $47^3$ timing study is a **clean-isolation replication on previously used confirmation seeds**. It is not another untouched fresh8 cohort. The source says so explicitly in the [Phase-II replication ledger](https://github.com/erzhu419/Auditable-Coarse-to-Fine-Quotient-Planning/blob/d9142655ddc54973bafe22a87b9c3e15233fae84/quotient_phase2/m233_clean_isolation_replication.json).

## 4. P2 corrections worth making in the same revision

These do not increase the P1 count, but they remove avoidable referee objections.

| Location | Issue | Surgical correction |
| --- | --- | --- |
| **EC.5, p. 13** | The logging row applies 100-step episodes across the listed studies. | Specify **100 for 3D, 90 for fulfillment, 80 for the cliff**. |
| **Main p. 4** | “108,160 independent oracle checks” can suggest independent statistical trials. | Use **“108,160 checks by an independent oracle.”** |
| **EC.4, p. 11** | “Every empirical result in Section 6” is described as replay from an archived policy artifact. | Distinguish fresh8 archived replay, supplementary in-memory serialized verification, and historical auxiliary diagnostics. |
| **§4.2–4.3** | Features are introduced as $\mathcal F_0$-measurable, while KG-Radius uses a prefix-derived reference scale. | Explicitly allow $\mathcal F_{T_1}$-measurable, frozen features/reference scale in the conditional suffix argument. |
| **Introduction** | “Diagonal preconditioning” describes $D=I-M_{EE}$, which can contain off-diagonal entries. | Use **“portal-block preconditioning.”** |
| **Main p. 31** | Development ablation is described as explaining the combination behind the confirmation timing gap. | Say it **supports that interpretation**; it is not an exact cross-cohort decomposition. |

The archival distinction is particularly useful. The supplementary verifier [serializes and deserializes fixed candidates in memory](https://github.com/erzhu419/Auditable-Coarse-to-Fine-Quotient-Planning/blob/d9142655ddc54973bafe22a87b9c3e15233fae84/learned_portal_phase3/or_supplementary/oracle_and_utils.py#L331), then retains digests and check ledgers. That is meaningful verification, but it is a different provenance claim from an independent cold replay of persisted policy archives.

A precise replacement is:

> The fresh8 confirmation is independently replayed from archived policy snapshots; supplementary experiments serialize and deserialize fixed candidates in memory before zero-slack oracle evaluation and retain policy digests and check ledgers.

Also describe the oracle’s certified fast-enclosure and escalation paths accurately, without implying that every comparison required an arbitrary-precision solve.

## 5. Kill-argument classification and pre-submission triage

### Classification of the 200-word paragraph

**Category (b): an irreducible scope/significance boundary already substantially disclosed.**

The paper openly states the direct-control model, remaining width horizon, initialization burden, synthetic transfer, and finite GoF power. A referee can still decide that the contribution does not demonstrate enough operational consequence for OR. Acknowledging a limitation prevents overclaiming; it does not oblige a referee to accept the resulting scope.

Two sentences would improve the initial framing:

> At the present sample budget, our empirical contribution is a substantial reduction in the conservatism of finite-sample certificates for directly controlled KL-SSPs; it does not establish attainment of an operational stopping tolerance or benefits on industrial deployment data.

> The 37.04% pooled reduction on identical deployed policies isolates the effect of the globally coupled upper certifier, while the 81.05% equal-map reduction describes the complete method, including its structural priors and candidate-policy construction.

Put these near the contribution statement or the first confirmation discussion. They would preempt an overclaiming interpretation. **They cannot neutralize a referee’s substantive demand for stronger operational relevance.**

### Submission decision

Before submission:

1. **Correct the EC.1.5 oscillation claim.**
2. **Replace the approximate-MAP shortcut with the certified residual-radius argument.**
3. Apply the specification and provenance edits above, then recompile and check the affected references.

The necessary changes are local to the manuscript. The evidence does not call for modifying the frozen code, discarding confirmation results, or launching another sweep.

Here, **minor_revision means the current PDFs require correction before submission**. The two P1 items are mandatory. **kill_argument_fatal: no classifies the hostile scope/significance paragraph**, and should not be read as saying that the present PDFs have no mathematical edits left.

YAML

`P0_count: 0
P1_count: 2
kill_argument_fatal: no
verdict: minor_revision`

SPQL_OR_d914265_Hostile_Review.md文档打开文件
