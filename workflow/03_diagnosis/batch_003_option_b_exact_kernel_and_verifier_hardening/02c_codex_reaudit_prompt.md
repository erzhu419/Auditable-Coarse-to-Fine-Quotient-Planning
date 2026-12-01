# Round 3c Final Tier-1 Verification Re-Audit (`read-only`) — Commit `faf715f`

> **Role**: Independent Ground-Truth Auditor (`read-only` sandbox ONLY — DO NOT edit any repo files!)
> **Target Commit**: `faf715f011392df8c90ac61025594a8127173173` (`feat/green-kriging-control-1a`, 10-line delta `d49dbb0..faf715f`)
> **Prior Audit**: `workflow/03_diagnosis/batch_003_option_b_exact_kernel_and_verifier_hardening/02b_codex_reaudit.md` (found `0 P0, 1 P1` on `d49dbb0`: active-phase `+7919` seed `251938`)

---

## Focused Verification Scope

1. Inspect `git diff d49dbb0..faf715f` across `run_option_b_confirmation.py` and `tests/test_kriging_green_certificates.py`.
2. Re-run the exact `00653dca` (`251938`) and `09de4ddd` (`244024`) reproducers and confirm `SEED_MIN = 1_000_000` + `_forbidden_streams()` excludes ALL historical dev, E1, E2, E3, cliff, Option A active (`+7919`), and Option A E2 holdout streams!
3. Confirm `_configuration()` passes against `faf715f` (all 9 dev-executed core + Option A modules byte-identical to `green_kriging_option_b_dev_round3/summary.json`, all 11 protocol sources match `faf715f` Git blobs, all 9 frozen inputs match).
4. Run `pytest -q -W error tests/test_kriging_green_certificates.py` (with `/dev/shm` shim if needed under read-only sandbox) and verify `55/55 passed` + frozen baseline untouched.

## Required Output Format
Start with:
- **`TIER1_VERDICT: PASS_CLEAN`** (if `0` P0 and `0` P1 defects remain on `faf715f`), OR
- **`TIER1_VERDICT: NEEDS_SURGICAL_FIX`** (only if a concrete reproducible P0/P1 defect remains, with exact file:line and reproducer).
