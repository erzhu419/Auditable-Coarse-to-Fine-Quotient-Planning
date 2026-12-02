**VERDICT: BLOCK**  
**Remaining: P0 = 0 · P1 = 1 · P2 = 1**

Audited only `e526722..df94526` against the two handoff reports. Both `HEAD` and the local `origin/feat/green-kriging-control-1a` ref point to `df94526da6951658590be6369e34e46dd5d70ffa`. [Re-audit](<workflow/03_diagnosis/batch_012_or_r1_upgrades_build_and_smoke/04_codex_reaudit.md>) · [Neon triage](<workflow/03_diagnosis/batch_012_or_r1_upgrades_build_and_smoke/04b_neon_triage_and_closure.md>)

- **P1 — Expediting cap can make a proper policy improper.** Exact-rational checks confirmed zero overshoot on the subnormal reproduction. In a separate three-state probe, both revisions met the exact normalized 1.5× cap. The new rounding step zeroed a reachable state’s sole goal exit at `5e-324`, changing the start’s exact expected cost from approximately `3` to `+∞`. [Cap calculation](</home/erzhu419/mine_code/Auditable Coarse-to-Fine Quotient Planning/learned_portal_phase3/or_r1_upgrades/coupled_lower_bound.py:1007>)
- **P2 — Exp6 Markdown misstates `K*`.** The helper returned the requested inclusive values `K*=1`, `K*=2`, and `K_max=10`. The rendered report still calls `K*` the first strict overtake. For the exact-tie case it prints `K*=1`, where speedup is `1.0` and the first strict overtake is at `K=2`. [Report renderer](</home/erzhu419/mine_code/Auditable Coarse-to-Fine Quotient Planning/learned_portal_phase3/or_r1_upgrades/exp6_pq_scale_crossover.py:1224>)

**Verified**

- **New P1.** At `phi_goal=-10.0`, all four proper policies passed all 16 strict oracle checks. A real improper self-loop returned `(+inf, +inf)` and was rejected.
- **P2-1.** Track 2B returned identical finite calibration budgets before and after NaN poisoning. It derived support from prefix transition counts with `known_support_csr=None`.
- **P0-3 and P1-7.** Exp7’s docstring and output state that coverage depends on prior containment and that a GoF pass leaves unvisited states unverified. Output-free smoke across all three environments and default κ values produced 2,596 oracle passes with zero violations or undecided checks. Exp6 instrumentation recorded zero `splu` calls in Krylov synthesis and two in shared certification. The verifier source matched `7a103e9` byte-for-byte.

Focused pytest checks passed with warnings treated as errors, and `git diff --check` passed. The checks used an existing Matplotlib font cache through a process-local import shim and made no repository writes.