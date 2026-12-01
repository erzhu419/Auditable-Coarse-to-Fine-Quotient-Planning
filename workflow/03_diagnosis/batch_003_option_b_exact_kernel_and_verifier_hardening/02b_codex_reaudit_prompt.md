# Round 3b Final Tier-1 Verification Re-Audit (`read-only`) — Commit `d49dbb0`

> **Role**: Independent Ground-Truth Auditor (`read-only` sandbox ONLY — DO NOT edit any repo files!)
> **Target Commit**: `d49dbb04c77105390c300ceeebf3c7ff03133d6e` (`feat/green-kriging-control-1a`, tiny 25-line code delta `b372533..d49dbb0`)
> **Prior Audit**: `workflow/03_diagnosis/batch_003_option_b_exact_kernel_and_verifier_hardening/02_codex_audit.md` (found `0 P0, 2 P1` on `b372533`)

---

## Focused Verification Scope

1. Inspect `git diff b372533..d49dbb0` across `run_option_b_confirmation.py`, `verify_option_b_confirmation.py`, and `tests/test_kriging_green_certificates.py`, and confirm ALL 6 core Option B dev/certificate modules + all 3 frozen Option A modules remain byte-identical to `b372533` and `retained_evidence/green_kriging_option_b_dev_round3/summary.json`.
2. Re-run BOTH exact P1 reproducers from `02_codex_audit.md`:
   - **`R2-02` P1**: On Track 2A Coarse dev map `5000` (and synthetic fixture), mutating `candidate_breakdown["row_cand"]["U_row"]`, `entry["U_row"]`, and `entry["policy_sha256s"]["row"]` is now rejected cleanly by `_check_primary_replay` with `integrity_errors > 0` and verdict `FAIL`!
   - **`R2-04` P1**: `_forbidden_streams()` now excludes historical Option A E1 active `4000..4099` streams (including `244024`) and `_configuration("09de4ddd")` produces zero overlap with `244024` or any historical stream!
3. Verify `_configuration()` passes cleanly against `d49dbb0`, verifying all 9 dev-executed core + Option A modules match `green_kriging_option_b_dev_round3/summary.json`, all 11 protocol sources match `d49dbb0` Git blobs, and all 9 frozen inputs match.
4. Run `pytest -q -W error tests/test_kriging_green_certificates.py` (with `/dev/shm` or `/tmp` cache shim if needed under read-only sandbox) and verify `55/55 passed` + frozen baseline paths untouched.

## Required Output Format
Start with:
- **`TIER1_VERDICT: PASS_CLEAN`** (if `0` P0 and `0` P1 defects remain on `d49dbb0`), OR
- **`TIER1_VERDICT: NEEDS_SURGICAL_FIX`** (only if a concrete reproducible P0/P1 defect remains, with exact file:line and reproducer).

Follow with a concise verification table covering both P1 closures, dev-core byte identity, `_configuration()` parity, and test summary.
