# Tier-2 Final Pre-Sweep Gate Sign-Off

**Approved for the full sweeps at pinned code commit 4b0197612059496ce9a46c2559650cb5c692cfc5, using the launch specification in receipt commit fe87922.**

| Remaining severity | Count |
| --- | --- |
| **P0** | **0** |
| **P1** | **0** |
| **P2** | **0** |

**All five R1-P1 findings, all four P2 findings, and the separate 5e-324 expediting-cap defect are closed.** I found no new blocker in the changes examined.

This ruling is based on inspection of the pinned source, verification of all **11 source/test SHA-256 digests**, relevant commit comparisons, and focused execution of the repaired gate and numerical-regression logic. It agrees with the supplied Codex re-audit. The repository records that re-audit in the subsequent documentation commit 94fb0a8; the approved computational snapshot remains 4b01976. [Launch receipt](https://github.com/erzhu419/Auditable-Coarse-to-Fine-Quotient-Planning/blob/fe879221acaceb20a2751d19353298f34a80c76c/workflow/03_diagnosis/batch_012_or_r1_upgrades_build_and_smoke/06_launch_receipt.md) · [Codex re-audit](https://github.com/erzhu419/Auditable-Coarse-to-Fine-Quotient-Planning/blob/94fb0a84b426cb91d618ee1179d4fc9e0c059b43/workflow/03_diagnosis/batch_012_or_r1_upgrades_build_and_smoke/07a_codex_pass.md)

## 1. Closure of the five P1 findings

### R1-P1-01 — Acceptance gates: **CLOSED**

**Exp8 now requires the complete conjunction of oracle validity, structural witnesses, and scheduled-query completion.** The implementation checks the expected (cohort, seed) multiset, then checks each network against its own expected query count. Both structural witnesses must pass for every scheduled network. The summary, manifest, and CLI use the resulting all_verified value. [Pinned Exp8 gate](https://github.com/erzhu419/Auditable-Coarse-to-Fine-Quotient-Planning/blob/4b0197612059496ce9a46c2559650cb5c692cfc5/learned_portal_phase3/or_r1_upgrades/exp8_struct_row_planner.py#L945)

Focused execution of the actual gate and CLI function bodies, with controlled worker results, confirmed:

| Exp8 case | Observed disposition |
| --- | --- |
| Complete roster, 160 queries, all witnesses passed | Pass; manifest PASS; exit 0 |
| Only 8 of 160 queries completed | Reject; exit 1 |
| Two fulfillment networks report 15 and 17 queries, preserving the aggregate total of 160 | **Reject; exit 1** |
| Failed cost witness | Reject; exit 1 |
| Unavailable transition witness | Reject; exit 1 |
| Incorrect or missing expected network seed | Reject; exit 1 |

The offsetting 15/17 case establishes that the earlier aggregate-count loophole is closed.

**Exp7 now preserves the distinction between empirical results, verified structural assumptions, verified fallback, invalid bounds, undecided checks, and incomplete execution.** Classification examines oracle counts at the arm, mode-summary, and individual-task levels. Any invalid, undecided, or incomplete result blocks the campaign gate. Positive targets are explicit: Cliff requires verified fallback; smooth/Fulfillment targets at $\kappa\ge1.50$ require verified structural assumptions. The $\kappa=1.25$ empirical negative control retains its explicit status. [Pinned Exp7 classification and target rules](https://github.com/erzhu419/Auditable-Coarse-to-Fine-Quotient-Planning/blob/4b0197612059496ce9a46c2559650cb5c692cfc5/learned_portal_phase3/or_r1_upgrades/exp7_nonoracle_calibration.py#L916)

The controlled probes confirmed rejection of a nested task-level undecided check despite zero arm-level counters, a nested violation, missing arms or prefixes, a positive-target witness failure, and a partial fallback whose remaining active structural component lacked a successful witness. They also confirmed that the intended $\kappa=1.25$ empirical negative control can remain in a successfully completed campaign without being relabeled as structurally verified.

### R1-P1-02 — Independent logging replication: **CLOSED**

The actual full-roster construction produces the following:

| Experiment/domain | Logging seeds | Replication |
| --- | --- | --- |
| Exp7 Smooth 3D | 15301..15304 | 4 streams |
| Exp7 Fulfillment | 17401..17404 | 4 streams |
| Exp7 Cliff | 19201..19204 | 4 streams |
| Exp5 Fulfillment | 7400, 7401 | 2 streams |
| Exp5 3D | 5300, 5301 | 2 streams |

This yields **12 streams / 132 arms for Exp7** and **4 streams / 84 jobs for Exp5**. The Exp7 ranges are disjoint from the recorded development and Exp5 streams. Seeds are passed to collection and bound into job identities and checkpoint metadata. Exp7 aggregates dependent tracks within each stream before computing means and standard deviations across streams; Exp5 preserves nested budgets within each logging stream and uses equal stream weights. [Exp7 roster and aggregation](https://github.com/erzhu419/Auditable-Coarse-to-Fine-Quotient-Planning/blob/4b0197612059496ce9a46c2559650cb5c692cfc5/learned_portal_phase3/or_r1_upgrades/exp7_nonoracle_calibration.py#L1010) · [Exp5 replication](https://github.com/erzhu419/Auditable-Coarse-to-Fine-Quotient-Planning/blob/4b0197612059496ce9a46c2559650cb5c692cfc5/learned_portal_phase3/or_r1_upgrades/exp5_sample_scaling.py#L499)

Focused execution reproduced these roster sizes and seed assignments. The independent replication unit is now correctly the **logging stream**.

### R1-P1-03 — Exp6 timing denominators: **CLOSED**

All affected certified-policy and full-query crossover calculations now receive

$$
t_{\mathrm{init,total}}
=
t_{\mathrm{stat,init}}+t_{\mathrm{solver,init}}.
$$

Synthesis-only comparisons retain solver initialization alone. Inspection covered all seven crossover call sites, including the four that require total initialization. The resulting conventions agree with the corresponding amortization curves. [Pinned crossover construction](https://github.com/erzhu419/Auditable-Coarse-to-Fine-Quotient-Planning/blob/4b0197612059496ce9a46c2559650cb5c692cfc5/learned_portal_phase3/or_r1_upgrades/exp6_pq_scale_crossover.py#L973)

The former 100-second setup counterexample now evaluates to

$$
S(24)
=
\frac{100+0+24(2)}{100+10+24(1)}
=
\frac{148}{134}
=
1.10447761194,
\qquad K^\star=10.
$$

This is the required repair: the common setup cost cancels from the break-even equation but remains in the finite-$K$ speedup ratio.

### R1-P1-04 — Meaning of L_intersect: **CLOSED**

The source now accurately states

$$
L_{\mathrm{intersect}}
=
\max\!\left\{
L_{\mathrm{base}},
L_{\mathrm{box}\cap\mathrm{KG\text{-}KL}},
L_{\mathrm{box}\cap\mathrm{Tab\text{-}KL}}
\right\}.
$$

These are separately certified pairwise bounds. Each is valid on the existing joint confidence event, so taking their maximum preserves validity without spending additional confidence budget. The description no longer claims that the implementation solves a simultaneous three-set optimization problem. [Pinned mathematical summary](https://github.com/erzhu419/Auditable-Coarse-to-Fine-Quotient-Planning/blob/4b0197612059496ce9a46c2559650cb5c692cfc5/learned_portal_phase3/or_r1_upgrades/coupled_lower_bound.py#L7)

### R1-P1-05 — Unsupported complexity claim: **CLOSED**

The unsupported $\exp(\Omega(d_{\mathrm{eff}}))$/NP-hardness assertion has been removed. The replacement identifies the actual limitation of the evaluated construction: a small projected subspace can leave a large certified orthogonal remainder, weakening this polytope relaxation.

The $O(p^2)$ statement is explicitly restricted to the parameter-space support-function computation **after the occupancy vector and certificate factors are available**. This accurately states the structural asymmetry supported by the implementation and analysis. [Pinned asymmetry statement](https://github.com/erzhu419/Auditable-Coarse-to-Fine-Quotient-Planning/blob/4b0197612059496ce9a46c2559650cb5c692cfc5/learned_portal_phase3/or_r1_upgrades/coupled_lower_bound.py#L42)

## 2. Closure of the four P2 findings

| Finding | Closure assessment |
| --- | --- |
| **P2-1 — Inclusive crossover and finite-window terminology** | **CLOSED.** Equal setup and per-query costs return identical_costs, $K^\star=1$. The report distinguishes the first persistent inclusive break-even count $K^\star$ from the inclusive endpoint $K_{\max}$ of a finite winning window. Controlled examples reproduced both cases. [Crossover implementation](https://github.com/erzhu419/Auditable-Coarse-to-Fine-Quotient-Planning/blob/4b0197612059496ce9a46c2559650cb5c692cfc5/learned_portal_phase3/or_r1_upgrades/exp6_pq_scale_crossover.py#L681) |
| **P2-2 — Track 2B poisoning invariance** | **CLOSED.** The test compares unpoisoned and NaN-poisoned raw calibration dictionaries, scaled hyperparameters, policy SHA-256, and exact hexadecimal representations of $L$ and $U$, for both tracks. It also checks calibration invariance after suffix mutation. Execution of the unchanged test body on a controlled fixture passed these assertions. [Pinned invariance test](https://github.com/erzhu419/Auditable-Coarse-to-Fine-Quotient-Planning/blob/4b0197612059496ce9a46c2559650cb5c692cfc5/tests/test_or_r1_scaling_calib.py#L98) |
| **P2-3 — Mixed-$\alpha$ operator interpretation** | **CLOSED.** The documentation states $T_{\mathrm{relaxed}}\le T_{\mathrm{shared}}$, explains the independent routing minimizations, and identifies the positive effective-cost floor and Hölder subsolution correction. It no longer invokes a Banach sup-norm contraction or describes the relaxed backup as the exact shared-policy operator. [Pinned correction argument](https://github.com/erzhu419/Auditable-Coarse-to-Fine-Quotient-Planning/blob/4b0197612059496ce9a46c2559650cb5c692cfc5/learned_portal_phase3/or_r1_upgrades/coupled_lower_bound.py#L382) |
| **P2-4 — Current, reproducible launch receipt** | **CLOSED.** All 11 listed digests match the pinned source/test bytes. All seven launch invocations have disjoint output directories. The receipt records the corrected Exp9 logger seeds and assigns Exp6 alone to jtl110cpu2, with one worker. It supersedes the historical handoff and its prerepair percentages. [Pinned launch matrix](https://github.com/erzhu419/Auditable-Coarse-to-Fine-Quotient-Planning/blob/fe879221acaceb20a2751d19353298f34a80c76c/workflow/03_diagnosis/batch_012_or_r1_upgrades_build_and_smoke/06_launch_receipt.md#L36) |

## 3. Separate 5e-324 cap/properness defect: **CLOSED**

The repair addresses both mechanisms that could remove the sole represented positive exit:

1. The coordinate cap is bounded below by the nominal positive coordinate, preventing inward rounding of a subnormal cap to zero.
2. Projection retains a positive represented lower bound on pre-existing positive capped edges while redistributing normalization excess.

These changes appear in the cap construction and capped-simplex projection. [Cap construction](https://github.com/erzhu419/Auditable-Coarse-to-Fine-Quotient-Planning/blob/4b0197612059496ce9a46c2559650cb5c692cfc5/learned_portal_phase3/or_r1_upgrades/coupled_lower_bound.py#L1011) · [Projection](https://github.com/erzhu419/Auditable-Coarse-to-Fine-Quotient-Planning/blob/4b0197612059496ce9a46c2559650cb5c692cfc5/learned_portal_phase3/or_r1_upgrades/coupled_lower_bound.py#L932)

The focused verification executed five supplied test-function cases under -W error, covering the tiny-cap fixture and the three-state/seven-state fixtures at both multipliers. Four additional exact-rational checks verified the **normalized** constraint

$$
\frac{\pi_j}{\sum_k\pi_k}
\le
\kappa\,\frac{p_j}{\sum_kp_k}
$$

for every coordinate of both instances at $\kappa=1.5,2.0$. All passed. The sole exit remained 5e-324, every state retained a path to the goal, and the exact expected-cost assertions passed.

That is sufficient evidence to close the reported numerical defect.

## 4. Scope retained for the OR manuscript and full sweeps

The repaired claims have the appropriate scope for the proposed experiments.

**Exp7 remains an empirical calibration prescription with an assumption-qualified certificate guarantee.** The pinned text correctly states

$$
\Pr(C\cap E^c)\le\delta,
\qquad
\Pr(E^c)\le\delta+\Pr(C^c),
$$

where $C$ denotes containment by the calibrated structural prior. It explicitly leaves $\Pr(C^c)$ uncontrolled by prefix calibration and GoF, and does not claim coverage conditional on an observed witness pass. This preserves the unvisited-state boundary identified in the earlier review. The campaign-level all_verified must be read alongside the retained per-arm statuses. [Pinned guarantee scope](https://github.com/erzhu419/Auditable-Coarse-to-Fine-Quotient-Planning/blob/4b0197612059496ce9a46c2559650cb5c692cfc5/learned_portal_phase3/or_r1_upgrades/exp7_nonoracle_calibration.py#L132)

For Exp6 reporting, retain the separation between synthesis-only, certified-policy, and full-query costs, together with the established distinction between LU-free synthesis and the common frozen verifier. For the lower-bound presentation, retain the pairwise-maximum interpretation, the scoped spectral-asymmetry claim, and the mixed-$\alpha$ relaxation argument.

These are the interpretations supporting this approval; they introduce no additional unresolved findings.

The commit comparisons support preservation of the frozen core. The receipt commit changes audit documentation only. The receipt records **63/63 tests passing with -W error and zero warnings**. My independent execution here comprised the focused closure probes described above; I did not rerun the entire repository suite or execute the full sweeps. The isolated Exp6 placement is verified as part of the launch specification; timing measurements and experimental outcomes will be established by the sweep outputs.

## Final ruling

The repairs close the original gate, replication, timing, mathematical-description, invariance, provenance, and subnormal-properness findings. **No further pre-sweep repair is required for the reviewed pinned snapshot and launch specification.**

纯文本

`Code commit:    4b0197612059496ce9a46c2559650cb5c692cfc5
Receipt commit: fe87922

R1-P1 findings: 5/5 CLOSED
P2 findings:   4/4 CLOSED
5e-324 defect: CLOSED

Remaining P0: 0
Remaining P1: 0
Remaining P2: 0

VERDICT: APPROVED_FOR_FULL_SWEEP`
