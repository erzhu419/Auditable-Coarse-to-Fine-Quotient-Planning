# Round 4 Final Tier-1 Verification Audit (`read-only`) — Commit `bc6447d`

> **Role**: Independent Adversarial Ground-Truth Auditor (`read-only` sandbox ONLY — DO NOT edit any repo files!)
> **Target Commit**: `bc6447d9d1b1135a3332f0e7277247e19c1f5c29` (`feat/green-kriging-control-1a`, focused delta `faf715f..bc6447d`)
> **Prior Web Audit (`faf715f`)**: `workflow/03_diagnosis/batch_003_option_b_exact_kernel_and_verifier_hardening/03_web_diagnosis.md` (found `0 P0`, `2 P1`: `R3-01` verifier GoF trust, `R3-02` pre-gate map ratification)

---

## Focused Verification Scope

1. Inspect `git diff faf715f..bc6447d` across `run_option_b_confirmation.py`, `verify_option_b_confirmation.py`, and `tests/test_kriging_green_certificates.py`, and try actively to **BREAK** BOTH `R3-01` and `R3-02`:
   - **`R3-01` (`verify_option_b_confirmation.py`)**:
     - Verify BOTH Track 2A and Track 2B planners are independently reconstructed (`_replay_planner`), all 6 GoF fields (`cost_gof_{passed,fallback,reason}`, `trans_gof_{passed,fallback,reason}`) are compared against the receipt, tabular methods check expected tabular GoF invariants, AND ONLY `replay_planner.cost_cert.gof_fallback_triggered` decides cost-witness exemption!
     - Test `6 Pro`'s 16-state oscillating chain (`q_i = 0.1 + 0.01*(-1)^i`) under truthful receipt, `fallback_only` tamper, and `all_three_gof` tamper (all MUST return `FAIL` with integrity errors), PLUS genuine cliff fallback (0 GoF/cost-witness integrity errors).
   - **`R3-02` (`run_option_b_confirmation.py` + `verify_option_b_confirmation.py`)**:
     - Verify `_directory_lock` covers BOTH `_check_confirmation_gate` and `_execute`.
     - Verify initial launch (no `confirmation_gate_receipt.json`) rejects ANY pre-existing `map_*`, `sealed_manifest.json`, or `summary_verified.json` BEFORE writing `confirmation_gate_receipt.json` (zero post-gate planning calls!).
     - Verify every map receipt binds `confirmation_gate_receipt_sha256` checked on resume AND inside `_verify_map` (and check what happens if an attacker pre-generates maps, manually crafts a valid gate receipt + manifest, or omits/mismatches `--expected-gate-receipt-sha256`!).
     - Check whether any subtle TOCTOU, partial-resume, or ungated-vs-gated bypass remains in `_check_confirmation_gate`, `_execute`, or `_verify`!
2. Verify all 9 dev-executed core + Option A modules are byte-identical to `b372533` & `green_kriging_option_b_dev_round3/summary.json`, `_configuration()` passes cleanly against `bc6447d` Git blobs + all 9 frozen inputs, and `57/57` tests pass under `-W error` + `quotient_phase2/reproduce/run.py check` passes!

## Required Output Format
Start with:
- **`TIER1_VERDICT: PASS_CLEAN`** (if `0` P0 and `0` P1 defects remain on `bc6447d`), OR
- **`TIER1_VERDICT: NEEDS_SURGICAL_FIX`** (only if a concrete reproducible P0/P1 defect remains, with exact file:line and reproducer).
