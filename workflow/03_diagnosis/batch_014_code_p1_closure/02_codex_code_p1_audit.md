- **Frozen boundary and manifest passed.** `1a1fc43` touched only the five allowed files. The recomputed Phase 3 digest matched `ea0a30102cec70ee198581aed882cad634b73a12579de5a64ef73c6c03a5ec04`, and both manifest entries matched the files on disk.
- **Code-P1-1 closed.** All 10 seed records retain both effective ranks and transition energy for `k=1,2,3,4`. U-Corridor explicitly stores `null` for `k=4`.
- **Code-P1-2 remains open.** One regression test verifies numeric `-inf`, JSON `null`, fallback status, and finite `L_coupled == L_intersect`. Both experiment workers convert `-inf` to `None` before oracle verification. A forced-fallback U-Corridor probe skipped the `L_poly` check and counted three passes instead of four. [Worker code](</home/erzhu419/mine_code/Auditable Coarse-to-Fine Quotient Planning/learned_portal_phase3/or_r1_upgrades/coupled_lower_bound.py:1390>)
- **Scientific endpoints passed.** Both commits retained 1,024 oracle passes, zero violations, zero undecided checks, and all witnesses passed. Across all shared scientific means and rates, `max_abs_diff == 0.0`.
- **Pytest passed all 34 tests with `-W error`** using in-memory smoke output after the standard invocation was blocked by the read-only sandbox.

P0=0, P1=1, P2=0  
VERDICT: NEEDS_FIX