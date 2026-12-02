The [full-run JSON](/tmp/or-r1-full-retention.aD5LlQP2/coupled_lower_and_prop5_summary.json) retained all 64 lower-bound records and 192 Proposition 5 records. Their counters sum exactly to **1,024 passes, 0 violations, and 0 undecided checks**. All 10 per-seed spectral records reproduce the Table 4 means.

**Exact diff** against `c7cb9b0` for the two requested files: **90 insertions, 0 deletions**.

- [coupled_lower_bound.py](</home/erzhu419/mine_code/Auditable Coarse-to-Fine Quotient Planning/learned_portal_phase3/or_r1_upgrades/coupled_lower_bound.py>) · **+60** for record retention, runner SHA-256, and software versions.
- [test_or_r1_lower.py](</home/erzhu419/mine_code/Auditable Coarse-to-Fine Quotient Planning/tests/test_or_r1_lower.py>) · **+30** extending the existing smoke test.

`python3 -m pytest -W error -q tests/test_or_r1_lower.py` — **33 passed, 0 warnings in 79.06s**.