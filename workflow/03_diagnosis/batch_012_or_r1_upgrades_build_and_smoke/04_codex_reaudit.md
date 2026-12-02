Re-audited `e5267224112d74f5fe6f8efb44462e53624e295d` on `feat/green-kriging-control-1a` against the original Round 11 findings. The commit changes exactly the ten scoped files. The tracked frozen sources match `7a103e9` byte-for-byte, and `or_supplementary/` and the sealed archives match their respective freeze commits. `git diff --check` passed.

| Finding | Status | Verification |
|---|---|---|
| P0-1 | CLOSED | The Tabular escape cap includes unobserved known edges. The original three-state shortcut regression passed. [Lower bound](<learned_portal_phase3/or_r1_upgrades/coupled_lower_bound.py:281>) |
| P0-2 | CLOSED | U-Corridor generation uses the fitted drift feature span. Both structural witnesses passed in smoke and are required by the run gate. [Generator](<learned_portal_phase3/or_r1_upgrades/coupled_lower_bound.py:1228>) |
| P0-3 | **OPEN** | Both Exp7 GoF checks passed at all three default κ values in the two-state reproduction, yet the exact oracle rejected every deployed upper. At κ = 1.25, `U = 0.20919435425641236` and true `J = 0.38`. The capped median residual leaves the unvisited state uncovered. [Calibration](<learned_portal_phase3/or_r1_upgrades/exp7_nonoracle_calibration.py:356>) |
| P1-1 | CLOSED | Analytic polytopes, scaled residual norms, extreme-radius cases, and a finite mixed-α certificate checked out. [Regression tests](<tests/test_or_r1_lower.py:77>) |
| P1-2 | **OPEN** | The original tiny-cap and curfew regressions passed. An exact normalization probe still exceeded the `2×` expediting cap by `2.50e-16` at a subnormal coordinate. [Policy builder](<learned_portal_phase3/or_r1_upgrades/coupled_lower_bound.py:1005>) |
| P1-3 | CLOSED | Invalid uppers and improper intervals fail. Overlapping intervals count as undecided. The signed-terminal regression is counted below. [Oracle checks](<learned_portal_phase3/or_r1_upgrades/coupled_lower_bound.py:1127>) |
| P1-4 | CLOSED | Exp5 reports the selected policy’s certified verifier terms and describes the joint changes across ladder rungs. [Term extraction](<learned_portal_phase3/or_r1_upgrades/exp5_sample_scaling.py:208>) |
| P1-5 | CLOSED | Exp5 and Exp7 validate source, configuration, and regenerated dataset digests before reuse. κ keys round-trip distinctly. [Exp5 binding](<learned_portal_phase3/or_r1_upgrades/exp5_sample_scaling.py:328>), [Exp7 binding](<learned_portal_phase3/or_r1_upgrades/exp7_nonoracle_calibration.py:690>) |
| P1-6 | CLOSED | Exp6 measures the shared fit, each arm’s setup, synthesis, and certification independently. FS reuses its assembled operators. [Timing](<learned_portal_phase3/or_r1_upgrades/exp6_pq_scale_crossover.py:790>) |
| P1-7 | **OPEN** | Krylov synthesis makes zero `splu` calls. Certification still made two calls on the instrumented query, so the original end-to-end zero-LU requirement remains unmet. [Instrumentation](<tests/test_or_r1_pq_structrow.py:166>) |
| P1-8 | **OPEN** | Both reported boundary cases are corrected. The existing inclusive break-even helper now returns `K=2` for `PQ=(1,1)`, `FS=(0,2)`, where break-even is exactly `K=1`. [Crossover helper](<learned_portal_phase3/or_r1_upgrades/exp6_pq_scale_crossover.py:680>) |
| P1-9 | CLOSED | Both entry points include κ = 1.25 and report witness, GoF, and oracle rates independently. The full 3D probe confirmed the reported Track 2A witness failure at 1.25 and pass at 1.50. [Rate reporting](<learned_portal_phase3/or_r1_upgrades/exp7_nonoracle_calibration.py:884>) |
| P1-10 | CLOSED | Exp8 describes the row operator accurately and reports matched-pool attribution separately from Bellman-Opt. Matched candidate hashes agreed in both smoke modes. [Report](<learned_portal_phase3/or_r1_upgrades/exp8_struct_row_planner.py:981>) |
| P1-11 | CLOSED | All four Exp8 arms start with independent caches. The cache isolation regression passed. [Regression test](<tests/test_or_r1_pq_structrow.py:269>) |
| P1-12 | CLOSED | Exp5, Exp6, and Exp9 require passing structural witnesses for overall success. Exp9 safely handles unavailable metrics. [Exp5 gate](<learned_portal_phase3/or_r1_upgrades/exp5_sample_scaling.py:613>), [Exp6 gate](<learned_portal_phase3/or_r1_upgrades/exp6_pq_scale_crossover.py:1160>), [Exp9 gate](<learned_portal_phase3/or_r1_upgrades/exp9_sioux_falls_network.py:1115>) |
| P2-1 | **OPEN** | Exp5 now checks exact transition counts, visit counts, and cost sums. Exp7 still extracts known support before poisoning, leaving support preparation outside the invariance test. [Poison test](<tests/test_or_r1_scaling_calib.py:98>) |

**New P1.** Proposition 5 labels proper policies with a valid negative terminal cost as improper. A three-state run with `phi_goal=-10` certified a finite `J` near `−8.5`, yet the gate counted four violations. [Properness check](<learned_portal_phase3/or_r1_upgrades/coupled_lower_bound.py:1127>)

**Read-only checks.** 41 tests passed with warnings treated as errors. Six file-writing tests were deselected. Output-free smoke probes for the coupled lower bound and Exp5, Exp6, Exp8, and Exp9 passed **2,308 oracle checks** with zero violations or undecided checks on those probes.

**Remaining findings** — **P0 = 1, P1 = 4, P2 = 1.**

VERDICT: BLOCK (Exp7 invalid upper bound, four P1 findings, and incomplete invariance coverage)