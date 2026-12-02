**Code-P1-1 and Code-P1-2 are closed locally.** `pytest -W error tests/test_or_r1_lower.py` passed all **34 tests with 0 warnings**. The full coupled-lower sweep completed in **208.20 seconds**. All 64 lower-bound queries, 192 Proposition 5 evaluations, and Table 4 and EC.7 scientific endpoints matched HEAD `2656da1` bit-for-bit.

| Verification | HEAD | Regenerated |
|---|---:|---:|
| Oracle passes | 1,024 | 1,024 |
| Zero-slack violations | 0 | 0 |
| Undecided checks | 0 | 0 |
| All structural witnesses passed | `true` | `true` |

Across all 95 existing numeric scientific means, the maximum absolute difference was **`0.0`**. The eight existing null means remained null. The frozen Phase 3 SHA-256 matched the required value `ea0a30102cec70ee198581aed882cad634b73a12579de5a64ef73c6c03a5ec04`.

**Code-P1-1.** All 10 seed records now retain `p_theta`, both effective ranks, and transition energy for `k=1..4`, alongside the legacy fields. All four U-Corridor records have `null` at `k=4`. All four Fulfillment and both 3D records have finite floats there. The new U-Corridor `mean_eff_rank_Q` is `13.178586934019778`.

**Code-P1-2.** The two-state regression exercised the all-zero-`alpha` branch. Python returned numeric `-inf` for both `L_poly` and `L_poly_vertex_max`, with status `polytope_fallback_to_intersect` and finite `L_coupled == L_intersect`. Both polytope fields round-tripped as JSON `null`. Both evaluators skip the unavailable polytope bound during oracle counting.

| File | Lines added | Lines removed |
|---|---:|---:|
| [coupled_lower_bound.py](</home/erzhu419/mine_code/Auditable Coarse-to-Fine Quotient Planning/learned_portal_phase3/or_r1_upgrades/coupled_lower_bound.py>) | 35 | 6 |
| [test_or_r1_lower.py](</home/erzhu419/mine_code/Auditable Coarse-to-Fine Quotient Planning/tests/test_or_r1_lower.py>) | 37 | 2 |
| [Retained summary JSON](</home/erzhu419/mine_code/Auditable Coarse-to-Fine Quotient Planning/retained_evidence/or_r1_upgrades_v1/coupled_lower/coupled_lower_and_prop5_summary.json>) | 175 | 84 |
| [Retained report](</home/erzhu419/mine_code/Auditable Coarse-to-Fine Quotient Planning/retained_evidence/or_r1_upgrades_v1/coupled_lower/coupled_lower_and_prop5_report.md>) | 1 | 1 |
| [SHA-256 manifest](</home/erzhu419/mine_code/Auditable Coarse-to-Fine Quotient Planning/retained_evidence/or_r1_upgrades_v1/coupled_lower/sha256_manifest.json>) | 2 | 2 |

The only pre-existing summary fields whose values changed were 64 query timings, eight mean policy timings, the wall clock, and the source hash. The report diff contains only the wall clock. Both regenerated manifest hashes verified, and `git diff --check` passed. No commit or push was made.