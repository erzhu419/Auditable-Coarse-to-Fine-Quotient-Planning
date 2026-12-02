## APPROVED_FOR_LARGE_SWEEP — **P0 = 0, P1 = 0**

I approve the canonical four-experiment OR supplementary sweep at **be4533160d6bb110b2a62a48a0e3082657bead14**, tree **68ad316a891972b9ed76705ec12148b0526fb384**. **All five Round 8 blockers are closed in the reviewed scope.**

I inspected both attachments and the complete 67e593f..be45331 diff through GitHub and a detached checkout. The diff contains **seven modified files, 635 additions and 185 deletions**, entirely within the supplementary package and its tests. I independently obtained **43/43 tests passing with -W error in 218.43 seconds**, verified all eleven frozen source hashes against both the archived protocol and 7a103e9, and confirmed the pinned fresh-eight summary digest. The targeted probes below also passed. [Pinned comparison](https://github.com/erzhu419/Auditable-Coarse-to-Fine-Quotient-Planning/compare/67e593f241da925e728a56a6ba1e098a0595ca5c...be4533160d6bb110b2a62a48a0e3082657bead14)

The complete sign-off and executable evidence are available here.

- [Round 9 Tier-2 review](https://chatgpt.com/library?file_id=libfile_fde3_f-574b39915d3481919103159deedf40e5_45385a231c448191b5100ae8d4d526c7&account_id=personal)
- [Reproducers and captured outputs](https://chatgpt.com/library?file_id=libfile_fde3_f-600f96ffa59c8191a7f0bf66c2507db9_45385a231c448191b5100ae8d4d526c7&account_id=personal)

## Closure of the five findings

### P0-1 — The repaired row cap has the required rounding direction

The new _simplex_row_caps computes prefix and suffix sums that exclude the focal entry. Each addition is rounded downward, including the combination of those partial sums. For a feasible nonnegative lower row, this establishes

$$
\widehat{s}_{-j}\leq\sum_{k\neq j}\ell_k.
$$

The final upward-rounded complement therefore satisfies

$$
\widehat c_j\geq 1-\sum_{k\neq j}\ell_k.
$$

The clamps preserve the enclosure on the simplex, including zero and subnormal cases. The transition-only lower-bound routine calls this helper before its second optimistic solve. [Helper and production call site](https://github.com/erzhu419/Auditable-Coarse-to-Fine-Quotient-Planning/blob/be4533160d6bb110b2a62a48a0e3082657bead14/learned_portal_phase3/or_supplementary/exp3_conservatism_and_gap.py#L217-L295)

On the original four-edge counterexample, the corrected second cap is

$$
\frac{9007199254740991}{9007199254740992}
=\texttt{0x1.fffffffffffffp-1},
$$

which encloses the exact normalized witness from Round 8. My independent rational-arithmetic stress check covered **508 rows and 20,067 entries**, including minimum positive subnormals, near-one values, mixed exponents and row degrees through 257. It found **zero exact-complement exclusions**. The committed regression also checks every coordinate of the original counterexample. [Regression](https://github.com/erzhu419/Auditable-Coarse-to-Fine-Quotient-Planning/blob/be4533160d6bb110b2a62a48a0e3082657bead14/tests/test_or_supplementary.py#L231-L238)

**P0-1 is closed for the supplementary computation.** The inherited frozen joint-lower expression retains the finite-instance qualification accepted in your handoff. The development-row checks and sealed endpoint checks support their enumerated computations. An unrestricted enclosure theorem for that inherited expression would need its own correction or argument.

### P1-1 — The reported winner is now bound to the candidate policies and endpoints

The revised verifier checks candidate availability, candidate endpoint consistency, the deployed policy and upper bound, and the best row-only policy separately. It binds explicit U_map_global to the MAP breakdown, rejects supplied empty hashes for present policies, and retains the computed role hashes. [Verification and retained fields](https://github.com/erzhu419/Auditable-Coarse-to-Fine-Quotient-Planning/blob/be4533160d6bb110b2a62a48a0e3082657bead14/learned_portal_phase3/or_supplementary/oracle_and_utils.py#L333-L530)

I replayed the original real-task counterexample. The row candidate still wins with $U=17.48122691$, compared with $19.06405704$ for MAP. The valid record produces **22 PASS and zero violations**. Changing only the winner label to MAP now produces **one violation**.

I also checked three positive or boundary cases.

- A deployed MAP winner and a different best row-only policy pass.
- Equal candidate upper bounds select the row candidate. Selecting MAP on that tie is rejected.
- A missing MAP candidate with the frozen all-$+\infty$ placeholder passes.

**P1-1 is closed.**

### P1-2 — The documented optional-global fallback is accepted with verified backing

I invoked the frozen evaluator directly on the two-state unit-cost chain. A conservative widening of its cost lower interval activates the documented global fallback, producing

$$
U=U_{\mathrm{row}}=1.3181041695806655,
\qquad U_{\mathrm{global}}=+\infty,
\qquad J=1.
$$

With complete candidate metadata, the revised verifier returns **zero violations, zero undecided checks**, and UNAVAILABLE for the optional global fields. The backing check uses a verified finite row bound for the same serialized policy. The revised tests preserve rejection of malformed values and nonfinite mandatory claims. [Fallback classification](https://github.com/erzhu419/Auditable-Coarse-to-Fine-Quotient-Planning/blob/be4533160d6bb110b2a62a48a0e3082657bead14/learned_portal_phase3/or_supplementary/oracle_and_utils.py#L361-L403)

**P1-2 is closed.**

### P1-3 — Exp 2 retains the original finite attribution pairs

I reran the first two scheduled OD tasks of full-size network 7000. Their endpoints match the previous review.

| Start state | $U_{\mathrm{tabular}}$ | $U_{\mathrm{structured}}$ | $U_{\mathrm{global}}$ |
| --- | --- | --- | --- |
| 1113 | $+\infty$ | 30.80274486 | 28.11316402 |
| 604 | $+\infty$ | 12.64069588 | 11.76539165 |

The revised aggregator reports **two total tasks, two infinite tabular endpoints, two finite structured/global pairs, and zero complete triples**. It retains the correct mean occupancy gain of **1.782442532877714**. Its mean of paired percentage reductions is **7.828060588424403%**.

The JSON and Markdown now expose each comparison’s denominator, including empty comparisons. This closes the selection problem caused by requiring a finite third endpoint. [Aggregation](https://github.com/erzhu419/Auditable-Coarse-to-Fine-Quotient-Planning/blob/be4533160d6bb110b2a62a48a0e3082657bead14/learned_portal_phase3/or_supplementary/exp2_or_fulfillment_network.py#L400-L440) · [Rendered denominators](https://github.com/erzhu419/Auditable-Coarse-to-Fine-Quotient-Planning/blob/be4533160d6bb110b2a62a48a0e3082657bead14/learned_portal_phase3/or_supplementary/exp2_or_fulfillment_network.py#L785-L798)

**P1-3 is closed.**

### P1-4 — Unresolved outcomes now survive aggregation, rendering and the CLI

The runner writes each experiment’s structured JSON before rendering Markdown. Nullable summaries pass through the revised formatters, and unsuccessful runs receive a FAIL_OR_UNDECIDED terminal manifest and exit code 1. The original Exp 1 failure is covered by the new CLI regression, including preservation of the unresolved interval and verification of artifact hashes. [Write order, terminal status and exit](https://github.com/erzhu419/Auditable-Coarse-to-Fine-Quotient-Planning/blob/be4533160d6bb110b2a62a48a0e3082657bead14/learned_portal_phase3/or_supplementary/run_or_supplementary_suite.py#L120-L281)

I additionally exercised two real smoke CLI paths with one injected unresolved oracle call.

| Probe | PASS | UNDECIDED | VIOLATION | Exit | Manifest |
| --- | --- | --- | --- | --- | --- |
| Exp 2, first optimal-value oracle call | 338 | 1 | 0 | 1 | FAIL_OR_UNDECIDED |
| Exp 3, first counterfactual policy-value oracle call | 248 | 4 | 0 | 1 | FAIL_OR_UNDECIDED |

Every manifest file hash matched in both probes. Exp 3’s unavailable differences and shares also survived aggregation and rendering.

**P1-4 is closed for the documented unresolved-result paths.**

## Nonblocking qualifications for the paper and result interpretation

The handoff adopts the appropriate claim boundaries, and Exp 4 now exposes component GoF decisions, constructive witnesses and deployed-upper oracle outcomes separately. Three details should remain visible as the results move into the paper. [Exp 4 reporting](https://github.com/erzhu419/Auditable-Coarse-to-Fine-Quotient-Planning/blob/be4533160d6bb110b2a62a48a0e3082657bead14/learned_portal_phase3/or_supplementary/exp4_prior_misspecification.py#L356-L414)

**The manuscript text is outside the verified commit.** The pinned tree contains no paper_or/ files. I could verify your stated adoption in the handoff and the revised reporting code. Exact incorporation into sections 6, 7 and EC.4 remains a manuscript-stage check. A constructive witness returning passed=False records failure of that witness search. The separate signed log-odds argument from Round 8 establishes infeasibility for the specified smooth $\gamma=0.25$ cases. Preserve that distinction, and report the full sweep’s deployed-value outcomes once observed.

**Some source headers retain the earlier overstatements.** Exp 2 still describes the bounded two-round baseline as “exact s-rectangular.” Exp 3 calls the serial timing projections exact wall-clock times and states an overly strong relaxation chain. Exp 4 describes favorable outcomes as things the experiment verifies. These are documentation-level items for the paper and supplementary-material revision. The numerical reporting now supplies the relevant distinctions. [Exp 2 header](https://github.com/erzhu419/Auditable-Coarse-to-Fine-Quotient-Planning/blob/be4533160d6bb110b2a62a48a0e3082657bead14/learned_portal_phase3/or_supplementary/exp2_or_fulfillment_network.py#L1-L19) · [Exp 3 header](https://github.com/erzhu419/Auditable-Coarse-to-Fine-Quotient-Planning/blob/be4533160d6bb110b2a62a48a0e3082657bead14/learned_portal_phase3/or_supplementary/exp3_conservatism_and_gap.py#L1-L18) · [Exp 4 header](https://github.com/erzhu419/Auditable-Coarse-to-Fine-Quotient-Planning/blob/be4533160d6bb110b2a62a48a0e3082657bead14/learned_portal_phase3/or_supplementary/exp4_prior_misspecification.py#L1-L14)

**Failure labels need their per-field context.** When the truth oracle is unresolved, optional-global backing cannot receive PASS. The verifier can then record VIOLATION for the unsupported sentinel alongside UNDECIDED finite bounds. My probe produced two violations and eleven undecided entries. This follows the declared fail-closed contract and retains the evidence. A proved numerical bound failure requires the corresponding resolved inequality. The inherited one-step lower-fallback telemetry also still reads the upper solver’s status outside Exp 1’s explicit correction. Treat that counter as requiring inspection if it becomes relevant to a paper claim. [Backing check](https://github.com/erzhu419/Auditable-Coarse-to-Fine-Quotient-Planning/blob/be4533160d6bb110b2a62a48a0e3082657bead14/learned_portal_phase3/or_supplementary/oracle_and_utils.py#L392-L403) · [Fallback telemetry](https://github.com/erzhu419/Auditable-Coarse-to-Fine-Quotient-Planning/blob/be4533160d6bb110b2a62a48a0e3082657bead14/learned_portal_phase3/or_supplementary/oracle_and_utils.py#L518-L524)

These observations add **zero P0 and zero P1 blockers** to the approved sweep.

## Approved execution

From the intended detached checkout at the signed commit, the normal full-sweep entry point is

Bash

`python -B -m learned_portal_phase3.or_supplementary.run_or_supplementary_suite \
  --experiments exp1,exp2,exp3,exp4 \
  --max-workers 8 \
  --seed-offset 0 \
  --output-dir retained_evidence/or_supplementary_v1/`

Retain the process exit status, terminal manifest, source digests, all four JSON ledgers and the rendered report. A successful audit has exit zero, all four experiment identifiers, smoke=false, all_zero_slack_verified=true, zero undecided checks and zero violations, with matching artifact hashes. Width ratios, GoF detection rates and tightening under larger priors remain experimental outcomes to report faithfully. [CLI and success criterion](https://github.com/erzhu419/Auditable-Coarse-to-Fine-Quotient-Planning/blob/be4533160d6bb110b2a62a48a0e3082657bead14/learned_portal_phase3/or_supplementary/run_or_supplementary_suite.py#L226-L281)

YAML

`reviewed_commit: be4533160d6bb110b2a62a48a0e3082657bead14
reviewed_tree: 68ad316a891972b9ed76705ec12148b0526fb384
verdict: APPROVED_FOR_LARGE_SWEEP
P0: 0
P1: 0
round_8_findings_closed: 5
independent_pytest: 43/43 PASS with -W error
frozen_confirmation_sources: 11/11 MATCH
full_sweep_executed_during_review: false
manuscript_text_verified: false`
