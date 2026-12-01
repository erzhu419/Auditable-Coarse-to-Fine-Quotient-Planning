# Option B Round 2 surgical fix report

Base `7ecd1992392a1d11f006100de310a357f7ecef46` on `feat/green-kriging-control-1a`. The authorized source and test paths were clean at the start. The frozen-path diff against the base is empty.

| Issue | Implementation |
| --- | --- |
| B-01 | `basis_and_priors.py` uses an outward-rounded axis sweep, distance bounds in radius units, and exact rational comparison when the bounds overlap. Both radius consumers handle unverifiable support through the one-step lower-bound fallback. |
| B-02 | `multistep_certificates_and_spql.py` encloses nominal softmax log probabilities and mass on the entire model support. Böhning curvature includes underflowed edges. The upper certificate can use the row bound if the coupled terms are unverifiable. `kriging_transition_certificate.py` keeps pairwise edge intervals and disables nominal Row-KL tightening on underflow rows. |
| B-03 | The public multi-step solver treats omitted unknown-support mass caps as 1. A known-support row can use a zero cap when its support is covered. Supplied caps are validated. |
| B-04 | Pointwise and occupancy-weighted cost paths scale norms before squaring and enclose Gram and dot-product underflow. Unverifiable structural cost arithmetic retains the KT or declared-range bound. |
| B-05 / B-06 | The cost theorem states the finite-feature condition. The post-seal verifier checks a candidate coefficient vector against every state. Planner defaults resolve on `None`, log the effective config and its digest, and record B1’s default active-row residual allowance of `0.032`. GoF can falsify the model on logged data and cannot certify unseen states. |
| B-07 | The dev runner includes separate known-support and radius-only comparators, same-policy upper-bound attribution, and per-candidate timing and value records. The four E2 workers split one passive log per map at 20% and 50% and reuse all 24 tasks per map. The existing `1.50h` radius sensitivity remains in the runner. |
| B-09 | Lower caches bind the effective configuration, datasets, start, goals, terminal cost, and Row-KL mode. An omitted solver flag inherits the mode of a supplied cache. An explicit flag must match it. CSR seals bind stored probabilities and shape. Post-seal value checks use outward sparse residual verification with a directed high-precision fallback. |
| B-10 | Explicit Full improvement rounds are honored, and Full and Coarse log effective rounds, lower-bound time, policy time, independent and amortized query time, and candidate components. The benchmark keeps its legacy `query_ms` as an alias for amortized time. |

## Verification

- `python3 -B -m pytest -q -W error tests/test_kriging_green_certificates.py` reported `34 passed in 122.96s (0:02:02)` with zero warnings, including the eight requested regressions and the paired benchmark smoke test.
- `python3 -B quotient_phase2/reproduce/run.py check` exited 0 and reported “Sources and roster verified. 2304 events, 900 distinct geometric tasks, 792 policy checks.”
- The benchmark `--help` passed under `-W error`. A 1,200-interaction smoke check on E2 dev seed 5000 verified the shared passive log, exact `1.05h` support, and `V* ∈ [12.664077415765, 12.664077415767]` for one task.
- All eight spatial dev maps passed the post-seal cost contract check. The maxima for `w_norm_hi` and `max_tail_ratio` were `0.618939892` and `0.063976071` on E1, and `0.437252091` and `0.085145383` on E2.
- `git diff --check` passed. The full dev benchmark and E2 holdout/confirmation remain unrun. Full-run timing and the four-map paired results remain unmeasured. The runner targets `retained_evidence/green_kriging_option_b_dev_round2/` for the next dev run so historical results remain available.

## Scoped `git diff --stat`

```text
 .../kriging_green_certificates/README.md           |   20 +-
 .../kriging_green_certificates/__init__.py         |   10 +
 .../kriging_green_certificates/basis_and_priors.py |  123 ++-
 .../kriging_cost_certificate.py                    |  351 +++++--
 .../kriging_transition_certificate.py              |   33 +-
 .../multistep_certificates_and_spql.py             | 1021 ++++++++++++++++----
 .../run_option_b_dev_benchmark.py                  |  476 +++++----
 tests/test_kriging_green_certificates.py           |  247 +++++
 8 files changed, 1779 insertions(+), 502 deletions(-)
```

This new report is untracked and sits outside the tracked diff stat.
