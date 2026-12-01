# Round 3 Option B fix report

Base commit `d634524a9f92b9b882766222a0f089ba74ebb00b`. The scoped diff covers the Option B package and its tests. The frozen-path diff is empty.

| Finding | Implementation and regression result |
| --- | --- |
| R2-01 | `basis_and_priors.py:297` builds integer categorical weights and refines boundary draws in 53-bit blocks. Both oracles normalize the dyadic passive weights in `multistep_certificates_and_spql.py:1267` and `:1328`. The `[0, 0.9, 0.1]` case certifies `q = 0.035`, rejects the immediately smaller upper bound, and accepts the lower bound at `q`. E2 dev map 5000 encloses `J = 1.2274840818799280203587…` and rejects `0x1.3a3c659408edbp+0`. The categorical regression preserves mass `2^-54`. |
| R2-02 | `verify_option_b_confirmation.py:177` replays the two primary Coarse arms from the public data. The verifier also compares the complete shared lower-bound tuple on every paired task. The 5,000-step, two-map fixture gives ratios 0.549577 and 0.520249 before tampering. Both pre-seal changes produce 0.462045 and 0.422878, with four integrity errors for Coarse-only drift and two for matched Full/Coarse drift. Both verdicts are `FAIL`. |
| R2-03 | The oracle and verifier share goal-stopping reachability, support, and properness checks in `multistep_certificates_and_spql.py:1035`. The paired regression gives `[1.0, 1.0]` and `PASS` when the inadmissible row is unreachable, then `(inf, inf)` and `VIOLATION` when it becomes reachable. |
| R2-04 | `run_option_b_confirmation.py:249` binds Round 3 development evidence and runtime versions. The execution gate at `:708` requires identical protocol, checkout, and controller HEADs, the frozen tree, a clean worktree, and both audits. The seal binds the gate receipt, and the verifier enforces supplied custodian digests. Seed derivation canonicalizes lowercase hex and rejects the incomplete 64-bit residue block before applying the requested modulus. |
| R2-05 | `basis_and_priors.py:376` implements an exact rational Bernoulli sensor with mean `2^-60` in the tiny-cost regression. The transition witness at `kriging_transition_certificate.py:130` is logged after sealing for both tracks. E2 dev map 5000 checks 15,604 rows and 100,108 edges, with whitened norm at most 0.601974 and row logit residual at most 0.020431. The transition witness is diagnostic. |

The confirmation endpoint remains seven of eight map ratios strictly below 0.50 and the Track 2B split remains 50/50. Oracle decisions can retain sub-binary64 endpoints. Verification receipts encode those endpoints as exact dyadics alongside outward-rounded binary64 display intervals.

## Verification

- `python3 -B -m pytest -q -W error tests/test_kriging_green_certificates.py` passed all 53 tests in 166.22 seconds with zero warnings.
- Focused regression run under `-W error` passed all 13 selected tests.
- A 40-kernel synthetic probe checked both oracle enclosures on the fast and high-precision paths against independent 150-digit solutions.
- `python3 -B quotient_phase2/reproduce/run.py check` passed with 2,304 events, 900 distinct geometric tasks, and 792 policy checks.
- `git diff --check` passed.

The full Round 3 development benchmark and real E2 confirmation remain unrun. Production freeze requires the Round 3 development summary and report generated from the matching source hashes.
