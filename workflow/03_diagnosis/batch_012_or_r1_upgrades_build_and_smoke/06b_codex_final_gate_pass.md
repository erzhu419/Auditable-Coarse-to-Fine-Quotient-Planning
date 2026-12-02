Audited `df94526..9d98c84408586a6a6ce0dd68d4d0fff850e0af69` read-only. **All 11 SHA-256 digests in the launch receipt match the pinned Git blobs.** [Launch receipt](</home/erzhu419/mine_code/Auditable Coarse-to-Fine Quotient Planning/workflow/03_diagnosis/batch_012_or_r1_upgrades_build_and_smoke/06_launch_receipt.md:8>)

| Finding | Status | Verification |
|---|---|---|
| R1-P1-01 | **Open** | Exp8 rejects missing or failed witnesses. A controlled `--full` run with both witnesses passing returned manifest `PASS` and exit `0` with only **8 of 160** scheduled queries. Exp7 also labels an undecided oracle check `invalid_bound_detected`. [Exp8 gate](</home/erzhu419/mine_code/Auditable Coarse-to-Fine Quotient Planning/learned_portal_phase3/or_r1_upgrades/exp8_struct_row_planner.py:942>) · [Exp7 classification](</home/erzhu419/mine_code/Auditable Coarse-to-Fine Quotient Planning/learned_portal_phase3/or_r1_upgrades/exp7_nonoracle_calibration.py:915>) |
| R1-P1-02 | **Open** | Replication and seed-bound checkpoints are implemented. Exp7 still pools previously examined streams into confirmation. Full-budget probes confirmed identical Exp5 and Exp7 datasets and query rosters for Fulfillment `7400/7401` and Cave `5300/5301`. [Exp7 roster](</home/erzhu419/mine_code/Auditable Coarse-to-Fine Quotient Planning/learned_portal_phase3/or_r1_upgrades/exp7_nonoracle_calibration.py:1091>) |
| R1-P1-03 | Closed | Certified and full-query crossovers use total initialization. The shared-setup regression gives `1.1045×` at `K=24` and `K*=10`. |
| R1-P1-04 | Closed | The code and report describe the maximum of the baseline and two separately certified pairwise bounds on the existing confidence event. |
| R1-P1-05 | Closed | The report describes the projection-remainder limitation and scopes `O(p²)` to the support-function calculation. |
| 04c-P1 | **Open** | The original three-state regression passes. A second, proper seven-state fixture loses its sole `5e-324` goal exit under **both** caps. Row normalization rounds the sum above one, and the projection zeros the exit. [Cap projection](</home/erzhu419/mine_code/Auditable Coarse-to-Fine Quotient Planning/learned_portal_phase3/or_r1_upgrades/coupled_lower_bound.py:994>) |
| P2-1 / 04c `K*` copy | **Open** | Identical costs now give `K*=1`. For a finite winning window over `K=1…10`, the report prints `K*=—` despite defining it as the smallest inclusive break-even count. [Exp6 report](</home/erzhu419/mine_code/Auditable Coarse-to-Fine Quotient Planning/learned_portal_phase3/or_r1_upgrades/exp6_pq_scale_crossover.py:1223>) |
| P2-2 | Closed | Track 2B poisoning regression verifies identical calibration, policy digests, and bound endpoints. |
| P2-3 | Closed | Mixed-α documentation states `T_relaxed ≤ T_shared` and explains the Hölder subsolution correction. |
| P2-4 | **Open** | Both listed Exp5 command lines omit `--out-dir` and resolve to the same directory, creating a report overwrite race. Their per-job checkpoint names are distinct. Exp9’s actual logger seeds are `9400..9403`, while the receipt lists job IDs `9000..9003` as logging seeds. [Launch matrix](</home/erzhu419/mine_code/Auditable Coarse-to-Fine Quotient Planning/workflow/03_diagnosis/batch_012_or_r1_upgrades_build_and_smoke/06_launch_receipt.md:38>) · [Exp9 collector](</home/erzhu419/mine_code/Auditable Coarse-to-Fine Quotient Planning/learned_portal_phase3/or_r1_upgrades/exp9_sioux_falls_network.py:838>) |

The frozen `7a103e9` packages and test match byte-for-byte. `or_supplementary/` and the two named evidence archives were added later and match their respective sealed revisions.

The read-only pytest subset passed **45 tests** with warnings treated as errors. The 13 filesystem-writing tests were deselected. Coupled Lower completed all 10 full-mode jobs with **1,024 oracle passes** and all 20 witnesses passing. Bounded full-mode probes covered the other five scripts. End-to-end full sweeps for those five remain unverified.

**Remaining: P0 = 0 / P1 = 3 / P2 = 2**

VERDICT: BLOCK (verification gate, reused confirmation streams, subnormal cap, crossover copy, and launch receipt)