Verified `19c465c` in a read-only audit.

- The diff from `2656da1` touches only `coupled_lower_bound.py`, `tests/test_or_r1_lower.py`, and three files under `retained_evidence/or_r1_upgrades_v1/coupled_lower/`. Both manifest hashes match. The recomputed frozen Phase-3 digest is `ea0a30102cec70ee198581aed882cad634b73a12579de5a64ef73c6c03a5ec04`.
- **Code-P1-2 closed.** Forced fallbacks in both workers counted `L_poly == -inf <= v_lo` as a pass. Each probe returned 4/4 passes, zero violations, and zero undecided checks. Both records stored `None`, which serialized as JSON `null`.
- **Code-P1-1 remains closed.** All 10 seed records retain `p_theta`, `effective_rank_d_eff_P`, `effective_rank_d_eff_Q`, and `top_k_energy_P` for `k=1..4`. All four U-Corridor records store `null` at `k=4`.
- **Scientific invariance confirmed from the committed evidence.** Both revisions recorded 1,024 passes, zero violations, zero undecided checks, and 10/10 passing witnesses. Across 95 shared numeric scientific means and nine rates, `max_abs_diff == 0.0`.
- **Pytest passed all 34 tests** with `-W error`, cache disabled, and `tmp_path` under `/dev/shm`.

P0=0, P1=0, P2=0  
VERDICT: PASS_CODE_P1_CLOSURE