# VERDICT: BLOCK — five issues remain before the full-sweep launch

**At commit df94526da6951658590be6369e34e46dd5d70ffa, my consolidated finding count is:**

| Severity | Count | Interpretation |
| --- | --- | --- |
| **P0** | **0** | No demonstrated invalid certificate in the new lower-bound construction **when its stated structural and numerical premises hold**. |
| **P1** | **5** | Launch-critical acceptance, experimental-design, reporting, or substantive mathematical-claim issues. |
| **P2** | **4** | Bounded documentation, regression-assertion, and evidence-version issues. |

**The core polytope/Bregman/Hölder lower-bound idea survives this review. The current campaign-wide claim of readiness does not.** In particular, I reproduced an Exp8 acceptance-gate omission and an Exp6 timing-denominator inconsistency. I also confirmed that Exp7’s calibration limitation has been acknowledged, but has not been eliminated by the revised heuristic.

These counts accept Exp7’s explicitly revised scope as an **empirical calibration study with assumption-conditional certificates**. They do **not** approve an unconditional zero-oracle certification claim.

I reviewed the repository copies of the handoff, re-audit, and triage documents, the upgrade sources, and relevant frozen routines at the pinned commit. I verified the Git blob identities of 29 retrieved files and ran bounded executable probes with warnings treated as errors. The GitHub comparison against 7a103e9 reports no changes to the original core directories. The reported complete 47/47 test result remains your supplied verification result; I did not independently rerun that entire suite or launch a full sweep. [Pinned commit](https://github.com/erzhu419/Auditable-Coarse-to-Fine-Quotient-Planning/commit/df94526da6951658590be6369e34e46dd5d70ffa)

## 1. Consolidated blocking findings

| ID | Finding | Required closure |
| --- | --- | --- |
| **R1-P1-01** | **The promised witness-based acceptance contract is incomplete.** Exp8 can emit PASS and exit successfully with failed witnesses. Exp7 reports witness outcomes but its success condition is oracle-only, without distinguishing empirical controls from assumption-verified structural results. | Add consistent acceptance/status logic to the wrappers, manifests, and CLI exits. Preserve deliberate negative controls under explicit empirical statuses. |
| **R1-P1-02** | **Exp7’s requested multi-seed calibration confirmation is not implemented.** Full mode hardcodes one logging stream per environment. Its arm frequencies are not repeated-sampling coverage estimates. | Add prespecified independent logging seeds and seed-aware aggregation/checkpoint identities, or explicitly restrict the experiment to fixed-instance illustrations. |
| **R1-P1-03** | **Exp6 uses inconsistent cost definitions for certified/full-query speedups.** Its crossover tables omit common statistical initialization, while its corresponding amortization curves include it. | Use total_init_s for certified/full-query speedup ratios. The common cost cancels from $K^\star$, but not from speedup ratios. |
| **R1-P1-04** | **The advertised three-way row-intersection computation exceeds the implementation.** The code combines separate Box–KG-KL and Box–Tab-KL lower bounds. | Describe the implemented relaxation precisely, or implement and certify a genuinely joint three-constraint row calculation. |
| **R1-P1-05** | **The claimed $\exp(\Omega(d_{\mathrm{eff}}))$ complexity barrier is unsupported.** Participation ratio and discarded spectral energy do not prove a computational lower bound for this problem. | Replace the hardness claim with a statement about the limitation of the present projection relaxation, unless a separate applicable complexity theorem is supplied. |

The first three affect the execution or interpretation of the proposed experiments. The last two can be closed through precise mathematical presentation without adding expensive experiments.

---

## 2. Mathematical audit of coupled_lower_bound.py

### 2.1 Analytic outer polytopes: the repaired construction is defensible

The current implementation uses analytic constructions with interval-enclosed constants and explicit outward treatment, rather than relying on a floating-point Qhull result as its containment certificate. That is the right repair. [Polytope implementation](https://github.com/erzhu419/Auditable-Coarse-to-Fine-Quotient-Planning/blob/df94526da6951658590be6369e34e46dd5d70ffa/learned_portal_phase3/or_r1_upgrades/coupled_lower_bound.py#L136-L246)

| Dimension | Construction | Vertices | Containment argument |
| --- | --- | --- | --- |
| 1 | Interval | 2 | Exact endpoints for the represented radius |
| 2 | Circumscribed regular 12-gon | 12 | Inradius expansion absorbs the bounded displacement of emitted vertices |
| 3 | Regular dodecahedron | 20 | Analytic normalization plus outward coordinate magnitudes and sign symmetry |
| 4 | Regular 24-cell | 24 | Analytic normalization plus outward coordinate magnitudes and sign symmetry |

Two details make the argument work:

- **In 2D**, the code checks the total coordinate perturbation of each vertex against the radial padding. Euclidean displacement is bounded by that total perturbation, so the support function cannot shrink by more than the allocated padding.
- **In 3D and 4D**, independent sign reflections are present. Componentwise outward rounding therefore contains the original vertices through the convex hull of the corresponding sign-symmetric boxes. Componentwise outward rounding would not automatically preserve containment for an arbitrary, nonsymmetric vertex set.

I independently exercised all four dimensions at radii including the smallest positive binary64 value, $10^{-300}$, $1$, $1.07$, and $10^{308}$. The bounded probes produced finite vertices and consistent rescaled facet checks. Those numerical checks support the implementation; **the analytic argument, rather than the numerical hull check, is the proof**.

I would not reopen the former polytope-containment finding on the evidence reviewed.

### 2.2 Whitening transpose: correct

With

$$
P_{\mathrm{cert}}=L_PL_P^\top,
\qquad
u^\star=\frac{L_P^\top(\theta^\star-\widehat\theta)}{R},
$$

the correct feature transformation is

$$
D_{ij}
=
R\,L_P^{-1}
\left(\phi_{ij}-\overline\phi_{i,\widehat\theta}\right).
$$

Indeed,

$$
D_{ij}^{\top}u^\star
=
\left(\phi_{ij}-\overline\phi_{i,\widehat\theta}\right)^\top
(\theta^\star-\widehat\theta).
$$

Thus **L_P^{-1} on the features and L_P.T on the parameter error are mutually consistent**. Substituting L_P^{-T} in the feature calculation would generally be wrong under this factor convention. [Whitened-feature construction](https://github.com/erzhu419/Auditable-Coarse-to-Fine-Quotient-Planning/blob/df94526da6951658590be6369e34e46dd5d70ffa/learned_portal_phase3/or_r1_upgrades/coupled_lower_bound.py#L598-L653)

The empirical subspace need not be exactly orthonormal. For any represented $U$,

$$
D^\top u
=
(U^\top D)^\top(U^\top u)
+
(D-UU^\top D)^\top u.
$$

The code accounts for the projected radius through an upper bound on $\|U\|_2$, and accounts for the remaining term through the residual enclosure.

A useful proof detail is to treat the represented G_edge as an exact coefficient matrix after computation. Then the relevant residual is

$$
D_{\mathrm{true}}-U G_{\mathrm{computed}},
$$

and the vertex dot product is bounded separately. This avoids incorrectly charging the formation error of D @ U twice. I found no demonstrated missing error propagation in the supported $k\le4$ path. [Subspace and residual bounds](https://github.com/erzhu419/Auditable-Coarse-to-Fine-Quotient-Planning/blob/df94526da6951658590be6369e34e46dd5d70ffa/learned_portal_phase3/or_r1_upgrades/coupled_lower_bound.py#L752-L813)

### 2.3 Bregman log-partition sign: correct

Let

$$
A_i(\theta)=\log\sum_j
\exp(b_{ij}+\phi_{ij}^{\top}\theta).
$$

For an exact exponential-family row,

$$
\begin{aligned}
D_{\mathrm{KL}}(\pi_i\|P_i(\theta^\star))
={}&D_{\mathrm{KL}}(\pi_i\|P_i(\widehat\theta))\\
&-\left(
\mathbb E_{\pi_i}\phi-
\mathbb E_{\widehat P_i}\phi
\right)^\top(\theta^\star-\widehat\theta)\\
&+B_{A_i}(\theta^\star,\widehat\theta).
\end{aligned}
$$

Since $A_i$ is convex,

$$
B_{A_i}(\theta^\star,\widehat\theta)\ge0.
$$

Dropping this term therefore produces a **lower bound**, with the sign used in the implementation. The $2\varepsilon_{\mathrm{logit}}$ allowance also has the correct role: the discrepancy affects both the selected-edge logit and the row normalizer. [Mathematical specification and implementation](https://github.com/erzhu419/Auditable-Coarse-to-Fine-Quotient-Planning/blob/df94526da6951658590be6369e34e46dd5d70ffa/learned_portal_phase3/or_r1_upgrades/coupled_lower_bound.py#L16-L42)

### 2.4 Fixed-$\alpha$ concavity and vertex minimization: valid

For fixed statewise $\alpha_i$, and a fixed proper policy, the relaxed objective is affine in the projected parameter $a$. Therefore

$$
G_\alpha(a)
=
\inf_{\pi\in\Pi_{\mathrm{prop}}}F_\alpha(\pi;a)
$$

is concave. If $a^\star$ lies in the outer polytope,

$$
G_\alpha(a^\star)
\ge
\min_{v\in\operatorname{vert}(\mathcal P)}G_\alpha(v).
$$

The implementation selects **one $\alpha$ vector using bounds across all vertices**, then holds it fixed across the vertex calculations. That preserves the argument. Choosing different weights independently at each vertex would require a different proof. [Fixed-weight selection and vertex loop](https://github.com/erzhu419/Auditable-Coarse-to-Fine-Quotient-Planning/blob/df94526da6951658590be6369e34e46dd5d70ffa/learned_portal_phase3/or_r1_upgrades/coupled_lower_bound.py#L816-L880)

There is, however, a presentation correction.

The implemented sum-of-logarithms operator is generally a **relaxation of the shared-policy blended objective**, because

$$
(1-\alpha)\inf_\pi f_A(\pi)
+\alpha\inf_\pi f_B(\pi)
\le
\inf_\pi\left[(1-\alpha)f_A(\pi)+\alpha f_B(\pi)\right].
$$

The two terms on the left can use different minimizing policies.

A bounded calculation with $\alpha=\tfrac12$, $\lambda=1$, $p=(0.5,0.5)$, $W=(0.5,1)$, and $V=(0,1)$ gives:

| Operator | Value |
| --- | --- |
| Separate minima, as in the implemented relaxation | 0.2607939798 |
| Shared-policy blended objective | 0.2742657452 |

**The inequality goes in the safe direction.** This does not invalidate the lower bound. The proof should explicitly establish

$$
T_{\mathrm{relaxed}}\le T_{\mathrm{shared}},
\qquad
L_{\mathrm{cert}}(v)\le G_\alpha(v),
$$

before applying the concavity argument. Calling the implemented operator “exact” without specifying this distinction is a P2 issue.

### 2.5 Hölder certification: correct subsolution argument

For $0<\gamma\le1$, normalized row distributions satisfy the relevant Hölder/Jensen inequality, while unnormalized nonnegative weights $W$, with $Z=\sum_jW_j$, satisfy

$$
\sum_jW_j e^{-\gamma V_j/\lambda}
\le
Z^{1-\gamma}
\left(\sum_jW_j e^{-V_j/\lambda}\right)^\gamma.
$$

Consequently,

$$
B(\gamma V)
\ge
(1-\gamma)q_{\mathrm{eff}}+\gamma B(V).
$$

If the certified defect obeys

$$
V-B(V)\le\eta,
\qquad
q_{\mathrm{eff}}\ge q_0>0,
$$

then choosing

$$
1-\gamma\ge\frac{\eta}{q_0+\eta}
$$

produces a valid subsolution. The code rounds the defect upward, the effective floor downward, the shrinkage upward, and the returned value downward. [Hölder verification](https://github.com/erzhu419/Auditable-Coarse-to-Fine-Quotient-Planning/blob/df94526da6951658590be6369e34e46dd5d70ffa/learned_portal_phase3/or_r1_upgrades/coupled_lower_bound.py#L362-L540)

My bounded three-state probe verified a finite mixed-$\alpha$ lower bound for terminal costs $0$, $-10$, and $3$, each below the independently certified optimal-value interval.

For the manuscript, call this **Hölder-based subsolution correction**. Do not imply an ordinary global Banach contraction in the undiscounted value-function sup norm. State the positive effective-stage-cost floor explicitly.

### 2.6 L_intersect: sound lower-bound combination, overstated computational description

The function actually computes

$$
L_{\mathrm{intersect}}
=
\max\left\{
L_{\mathrm{base}},
L_{\mathrm{Box+KG}},
L_{\mathrm{Box+Tab}}
\right\}.
$$

There are two separate calls, each accepting one row-KL table. There is no single row optimization simultaneously imposing both KL sets together with the box constraints. Moreover, the frozen support calculation itself can use a safe relaxation based on separate support bounds. [Actual calls and final maximum](https://github.com/erzhu419/Auditable-Coarse-to-Fine-Quotient-Planning/blob/df94526da6951658590be6369e34e46dd5d70ffa/learned_portal_phase3/or_r1_upgrades/coupled_lower_bound.py#L281-L338)

This distinction does **not** make the returned lower bound invalid. On the existing joint event, all component lower bounds hold, so their maximum holds without another failure-budget allocation.

It does mean the current claim of a simultaneous three-way row-intersection computation is too strong.

The minimal repair is:

> “We combine certified box-and-row-KL lower bounds obtained from the KG and tabular confidence sets. Their maximum remains valid on the existing joint confidence event.”

If a genuinely joint three-way backup is intended as the contribution, it needs its own implementation and certificate. A relabeling is sufficient if the present relaxation is the intended contribution.

### 2.7 Proposition 5: valid extension, with a narrower operational interpretation

The fixed-policy upper certificate does not require that the policy be the unconstrained Cole–Hopf optimizer. It can therefore evaluate a data-dependent operational policy when:

1. The policy is a valid stochastic kernel.
2. Its support satisfies the required absolute-continuity conditions.
3. It is proper for the evaluated start and goal.
4. The structural premises and confidence event hold.

The signed-terminal repair is correct: a finite negative value does not imply an improper policy. The current check permits finite ordered intervals with negative endpoints. The strengthened cap treatment and positive-policy-support reachability logic also address the previously identified local issues. [Policy construction and Proposition 5 checks](https://github.com/erzhu419/Auditable-Coarse-to-Fine-Quotient-Planning/blob/df94526da6951658590be6369e34e46dd5d70ffa/learned_portal_phase3/or_r1_upgrades/coupled_lower_bound.py#L919-L1175)

For *OR*, describe Proposition 5 as **certification of operationally restricted policies**:

- $\pi_{ij}\le\kappa\widehat P_{ij}$ is a relative routing-probability restriction; physical capacity constraints require a separate throughput interpretation.
- The experiment does not establish optimality over the constrained policy class.
- A $0.35$ mixture is a conservative mixing rule; risk aversion requires a specified risk criterion.
- Tabular $+\infty$ rates are findings for the evaluated instances and policies, not a universal property of constrained routing.

---

## 3. Neon's two scope decisions

### 3.1 P0-3: acceptable withdrawal of an unconditional claim; not a repaired universal certifier

**Neon is right about the extrapolation limitation. “Information-theoretic boundary, NOT a bug” is too categorical as a closure statement.**

The current Exp7 documentation correctly identifies the rule as empirical tuning and says that GoF acceptance leaves prior containment unverified. That is a defensible research scope. [Current guarantee wording](https://github.com/erzhu419/Auditable-Coarse-to-Fine-Quotient-Planning/blob/df94526da6951658590be6369e34e46dd5d70ffa/learned_portal_phase3/or_r1_upgrades/exp7_nonoracle_calibration.py#L1132-L1145)

The mathematical limitation is broader than unvisited states:

- A **median** validation residual does not bound the maximum residual.
- Differences between fitted transition models do not automatically bound either model’s error against truth.
- Inflating fitted norms by a capped constant does not make them upper confidence bounds on the true norms.

These remain heuristics even when every state has some observations.

#### Independent reproduction at the current source

Using the actual collector, current calibration functions, frozen planner, and certified policy-value oracle, I constructed:

$$
P=
\begin{pmatrix}
1&0\\
1&0
\end{pmatrix},
\qquad
q=(0.02,0.38),
\qquad
q\in[0.01,0.40].
$$

The two states have nearby public coordinates. A 10,000-step logging stream visits states $[10000,0]$. Deployment starts in the unvisited state and terminates at the other state.

| $\kappa$ | Cost GoF | Transition GoF | Reported $U$ | Certified true $J$ |
| --- | --- | --- | --- | --- |
| 1.25 | Pass | Pass | 0.0303507917 | $[0.38,0.38]$ |
| 1.50 | Pass | Pass | 0.0305056315 | $[0.38,0.38]$ |
| 2.00 | Pass | Pass | 0.0308153110 | $[0.38,0.38]$ |

This is a bounded stress test of the calibration scope, **not a claim that your prespecified full-budget benchmark seeds fail**. It confirms that GoF acceptance plus the current calibration prescription does not establish an unconditional upper guarantee.

The proper closure statement is:

> **“The unconditional calibration guarantee is withdrawn. The structural certificate remains valid under its stated premises. Prefix tuning and GoF are evaluated empirically, and the adverse unvisited-state example is retained as a limitation.”**

That resolves the theorem-scope objection honestly.

#### The Le Cam statement needs one qualification

Indistinguishable logging distributions cannot justify a uniformly informative extrapolation that excludes one of two possible unobserved-state values. That is the relevant two-point argument. It does **not** make conservative coverage impossible: the public cost range, or an appropriately conservative/infinite policy bound, can remain valid. The impossibility concerns unsupported precision. [cs.columbia.edu](https://www.cs.columbia.edu/~djhsu/coms4773-s24/lectures/minimax.pdf?utm_source=chatgpt.com)

#### State the probability claim precisely

Let $H$ be the calibration prefix, $h(H)$ the chosen hyperparameters, $C(H)$ the required structural-containment premise, and $E$ certificate validity.

For Track 2A, under the required suffix martingale assumptions, the appropriate formulation is

$$
\Pr(E\mid H)\ge1-\delta
\quad\text{for prefixes satisfying }C(H).
$$

The calibration rule supplies no bound on $\Pr(C^c)$. Therefore it does not establish unconditional $1-\delta$ validity; one only obtains a bound of the form

$$
\Pr(E^c)\le\delta+\Pr(C^c).
$$

For Track 2B, avoid conditioning the joint guarantee on the **observed post-seal witness-pass subset**. Transition support/features depend on suffix warmup, while cost inference uses the entire suffix, including that warmup. The safe common formulation is a high-probability implication, with the component filtrations and budgets stated:

$$
\Pr(C\cap E^c)\le\delta.
$$

This is not automatically equivalent to

$$
\Pr(E\mid\text{post-seal witness passes})\ge1-\delta.
$$

I found no actual prefix–suffix calibration leakage in the inspected data flow. The guarantee problem is **unverified structural containment**, not evidence of hidden oracle use.

### 3.2 P1-7: the revised synthesis-only scope is defensible

Neon’s revised distinction is acceptable:

> “FS-Krylov uses sparse-LU-free policy synthesis. All arms use the same sparse-direct certification backend. We report synthesis, certification, and total certified-query costs separately.”

The frozen verifier really does call splu and use the factorization for the occupancy calculation. That dependency remains part of the certified pipeline. [Frozen verifier](https://github.com/erzhu419/Auditable-Coarse-to-Fine-Quotient-Planning/blob/df94526da6951658590be6369e34e46dd5d70ffa/learned_portal_phase3/kriging_green_certificates/multistep_certificates_and_spql.py#L623-L633)

Two wording changes matter:

- Replace “runs identically across all arms” with **“uses the same certification routine across all arms.”** Different policies can induce different reachable systems and realized costs.
- Treat immutability as a reproducibility constraint. **Common treatment, complete timing, and the narrowed claim** justify the comparison.

I would close the old end-to-end zero-LU demand through that explicit scope revision. I would not permit an end-to-end LU-free or sparse-direct-memory-free claim. The new timing-denominator issue below is separate.

---

## 4. Experimental corrections required before launch

### R1-P1-01 — Make acceptance reflect the claimed result type

**Exp8 has a concrete omission.** It records structural witnesses and counts their passes, but its summary success field, manifest PASS, and CLI exit depend only on oracle violations and undecided checks. [Witness counts](https://github.com/erzhu419/Auditable-Coarse-to-Fine-Quotient-Planning/blob/df94526da6951658590be6369e34e46dd5d70ffa/learned_portal_phase3/or_r1_upgrades/exp8_struct_row_planner.py#L851-L870) · [Acceptance logic](https://github.com/erzhu419/Auditable-Coarse-to-Fine-Quotient-Planning/blob/df94526da6951658590be6369e34e46dd5d70ffa/learned_portal_phase3/or_r1_upgrades/exp8_struct_row_planner.py#L941-L977)

A controlled execution of the actual aggregation function, with expensive experiment outputs mocked, returned:

纯文本

`cost_witness_passed_networks = 0
trans_witness_passed_networks = 0
n_networks = 1
all_zero_slack_verified = True`

The existing manifest and CLI would accept that result. This establishes the wiring defect; it does not establish a real full-budget witness failure.

Add a combined condition requiring both contracts to be present and strictly passed for every expected Exp8 instance. Use that condition consistently in summary, manifest, and exit status.

**Exp7 requires classification rather than universal witness rejection.** Cliff and low-$\kappa$ controls may intentionally expose misspecification. Its current oracle-only success field does not implement the campaign’s stated witness acceptance contract. [Exp7 success condition](https://github.com/erzhu419/Auditable-Coarse-to-Fine-Quotient-Planning/blob/df94526da6951658590be6369e34e46dd5d70ffa/learned_portal_phase3/or_r1_upgrades/exp7_nonoracle_calibration.py#L1096-L1122)

Use explicit result statuses:

| Status | Interpretation |
| --- | --- |
| Assumption-verified structural result | Required witnesses passed |
| Verified fallback result | Unsupported components actually used the valid fallback |
| Empirical result with unverified premises | Retained robustness observation; excluded from theorem-backed success claims |
| Invalid bound detected | Oracle disproved a reported bound; retained as an empirical failure |
| Execution incomplete | Expected jobs or outputs missing |

Keep oracle/witness classification after policy sealing. Using those evaluation checks to repair deployment choices would change the zero-oracle claim.

### R1-P1-02 — Implement the intended replication unit

Exp7 full mode hardcodes these streams:

| Environment | Environment seed | Logging seed | Full trajectory length |
| --- | --- | --- | --- |
| Smooth 3D | 5000 | 5300 | 460,000 |
| Fulfillment | 7000 | 7400 | 240,000 |
| Cliff | 9100 | 9200 | 60,000 |

There is no logging-seed loop in _build_env_instance. The 33 jobs are three environments multiplied by five references and six calibrated arms. They are not 33 independent calibration replications. [Environment construction](https://github.com/erzhu419/Auditable-Coarse-to-Fine-Quotient-Planning/blob/df94526da6951658590be6369e34e46dd5d70ffa/learned_portal_phase3/or_r1_upgrades/exp7_nonoracle_calibration.py#L582-L622)

For the requested full-seed confirmation:

- Prespecify independent logging seeds.
- Include those seeds in job IDs, checkpoint bindings, and outputs.
- Aggregate at the logging-stream level.
- Treat tasks and arms sharing one fitted model as dependent.
- Keep already examined streams as development evidence.

Exp5 similarly uses fixed environment/logging seeds. Its nested traces are useful descriptive convergence studies; population-level sample-scaling claims require replicated streams. [Exp5 construction](https://github.com/erzhu419/Auditable-Coarse-to-Fine-Quotient-Planning/blob/df94526da6951658590be6369e34e46dd5d70ffa/learned_portal_phase3/or_r1_upgrades/exp5_sample_scaling.py#L175-L204)

### R1-P1-03 — Correct the certified/full-query speedup denominator

Let $C$ denote shared statistical initialization, $a_A,a_B$ solver setup, and $b_A,b_B$ per-query costs.

The end-to-end speedup is

$$
S(K)=\frac{C+a_B+Kb_B}{C+a_A+Kb_A}.
$$

Exp6’s certified/full-query crossover calls currently generate

$$
\widetilde S(K)=\frac{a_B+Kb_B}{a_A+Kb_A},
$$

because they pass solver_init_s. Its corresponding amortization curves use total_init_s. [Inconsistent call sites](https://github.com/erzhu419/Auditable-Coarse-to-Fine-Quotient-Planning/blob/df94526da6951658590be6369e34e46dd5d70ffa/learned_portal_phase3/or_r1_upgrades/exp6_pq_scale_crossover.py#L929-L992)

A probe using the actual helper gives:

| Input/result | Value |
| --- | --- |
| Shared statistical initialization | 100 s |
| PQ setup / query | 10 s / 1 s |
| Comparator setup / query | 0 s / 2 s |
| Current ratio at $K=24$ | **1.4118×** |
| End-to-end ratio at $K=24$ | **1.1045×** |
| Break-even $K^\star$, either calculation | **10** |

**The shared cost cancels from break-even, but not from the ratio.**

Pass total_init_s for certified/full-query comparisons and retain solver-only initialization for synthesis-only comparisons.

### R1-P1-05 — Remove the unsupported hardness conclusion

The diagnostic

$$
d_{\mathrm{eff}}=\frac{1}{\sum_\ell e_\ell^2}
$$

is a spectral participation ratio. It is not exact rank or a demonstrated computational-complexity parameter.

In particular:

- $d_{\mathrm{eff}}\le4$ does not imply zero orthogonal residual.
- Large $d_{\mathrm{eff}}$ does not prove exponential running time.
- General nonrectangular robust-MDP hardness does not automatically transfer to this cooperative KL-control formulation.
- NP-hardness would not, by itself, establish the asserted $\exp(\Omega(d_{\mathrm{eff}}))$ lower bound.

Classical robust-MDP results establish hardness under particular uncertainty-set and decision-problem specifications; they do not supply the missing reduction here. [optimization-online.org](https://optimization-online.org/wp-content/uploads/2010/05/2610.pdf?utm_source=chatgpt.com)

Use:

> “Small projected subspaces capture little of the whitened feature energy in these RKHS instances, leaving a large certified orthogonal remainder. This limits the tightness of the present polytope relaxation, whereas fixed-policy upper evaluation exploits an occupancy-weighted parameter direction.”

Also restrict the $O(p^2)$ statement to the **parameter-space support-function calculation after the required occupancy and certificate objects are available**.

---

## 5. Four P2 items

1. **Inclusive crossover convention remains inconsistent.** Equal setup and equal slopes return never_faster, although inclusive break-even holds at every $K$. The report also retains “first strict overtake” wording. Add an identical_costs regime or make the convention consistently strict. [Helper](https://github.com/erzhu419/Auditable-Coarse-to-Fine-Quotient-Planning/blob/df94526da6951658590be6369e34e46dd5d70ffa/learned_portal_phase3/or_r1_upgrades/exp6_pq_scale_crossover.py#L680-L734)
2. **The Track 2B poisoning regression does not assert the claimed invariance.** The added test checks finiteness, without comparing against an unpoisoned Track 2B reference or testing poisoned Track 2B planning. I found no actual calibration leakage; strengthen the assertion or narrow the test-description claim. [Regression](https://github.com/erzhu419/Auditable-Coarse-to-Fine-Quotient-Planning/blob/df94526da6951658590be6369e34e46dd5d70ffa/tests/test_or_r1_scaling_calib.py#L129-L155)
3. **Mixed-$\alpha$ “exact operator” wording needs the relaxation inequality.** The lower-bound direction is safe, as established above.
4. **The launch packet needs a current evidence receipt.** 01_build_handoff.md still identifies cd3a442 and its earlier test/smoke results. Preserve that historical document, but add a current-commit receipt. In particular, do not automatically carry the pre-repair U-Corridor percentage into the repaired campaign. [Historical handoff](https://github.com/erzhu419/Auditable-Coarse-to-Fine-Quotient-Planning/blob/df94526da6951658590be6369e34e46dd5d70ffa/workflow/03_diagnosis/batch_012_or_r1_upgrades_build_and_smoke/01_build_handoff.md)

---

## 6. Recommended *Operations Research* presentation and release conditions

The paper should present four distinct contributions: **conditional certification theory, a conservative coupled lower relaxation, empirical calibration behavior, and computational crossover measurements**. Each has a different evidentiary basis.

For the experiments:

- **Exp5:** report the verifier’s decomposed terms and identify the ladder as jointly changing resolution and prior/error budgets. A plateau is evidence about the implemented certificate, not proof of a universal statistical lower bound.
- **Exp6:** report synthesis, certification, and total costs together. “Exact $K^\star$” means exact arithmetic on represented timing estimates under an affine model. Preserve timing uncertainty. If “full seeds” means all four listed seeds, use --seeds-per-scale 4; --full defaults to two.
- **Exp7:** report assumption-witness, GoF, and oracle outcomes separately. Retain the unvisited-state counterexample. Seal any final $\kappa$ prescription before fresh confirmation; selecting it using evaluation witnesses would require a different claim.
- **Exp8:** use the matched-pool comparison for coupling attribution. Describe the finite-budget “Bellman-Opt” arm as Bellman-polished, or state the optimization budget explicitly.
- **Exp9:** call the experiment a synthetic stochastic routing lift of the canonical Sioux Falls topology. The canonical source confirms 24 nodes and 76 directed links; the lifted dynamics are an additional modeling construction. Keep the base graph, lifted state count, and separator denominator distinct. [raw.githubusercontent.com](https://raw.githubusercontent.com/bstabler/TransportationNetworks/master/SiouxFalls/SiouxFalls_net.tntp?utm_source=chatgpt.com)

Before release, close the five P1 items in the new wrappers, reporting code, and mathematical statements; rerun the focused regressions and the required existing suite; and produce one pinned launch receipt listing seeds, expected jobs, acceptance rules, and source/configuration digests. Keep Exp6 timing jobs on isolated resources so the broader 256-core campaign does not contaminate the crossover measurement.

**These repairs do not require modifying the frozen 7a103e9 verifier.** The principal numerical construction can remain intact.

YAML

`audit_type: Tier-2 Analytical Pre-Experiment Gate Review
commit: df94526da6951658590be6369e34e46dd5d70ffa
branch: feat/green-kriging-control-1a

severity_counts:
  P0: 0
  P1: 5
  P2: 4

scope:
  structural_certificates: conditional_on_stated_premises
  exp7_calibration: empirical_tuning_without_unconditional_containment_guarantee

blocking_findings:
  - R1-P1-01_acceptance_and_witness_status_contract
  - R1-P1-02_independent_logging_seed_replication
  - R1-P1-03_certified_full_query_timing_denominator
  - R1-P1-04_three_way_intersection_claim
  - R1-P1-05_unsupported_effective_rank_complexity_claim

full_sweeps_launched_by_this_review: false
gate_approved: false
verdict: BLOCK`

**VERDICT: BLOCK (R1-P1-01–R1-P1-05).**
