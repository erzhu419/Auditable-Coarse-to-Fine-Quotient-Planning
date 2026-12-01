# Round 2b Final Tier-1 Verification Re-Audit (`read-only`) — Commit `d634524`

> **Role**: Independent Ground-Truth Auditor (`read-only` sandbox ONLY — DO NOT edit any repo files!)
> **Target Commit**: `d634524a9f92b9b882766222a0f089ba74ebb00b` (`feat/green-kriging-control-1a`, delta `0975c58..d634524`)
> **Prior Audit**: `workflow/03_diagnosis/batch_002_option_b_b01_b10_and_50_50_dev/02_codex_audit.md` (found `0 P0, 6 P1, 2 P2` on `0975c58`)
> **Fix Report**: `workflow/03_diagnosis/batch_002_option_b_b01_b10_and_50_50_dev/02b_p1_fix_report.md`

---

## Focused Verification Scope

1. Inspect `git diff 0975c58..d634524` across all 6 touched `.py` files and verify EVERY ONE of the 6 P1 + 1 P2 findings from `02_codex_audit.md` is genuinely closed with zero regressions and zero new P0/P1 defects:
   - `B-02` P1 (`kriging_transition_certificate.py`): extreme prior scales (`1e100`, `1e154`) and extreme logits (`-800`, `-1e4`) cleanly handled under `-W error`.
   - `B-03` P1 (`multistep_certificates_and_spql.py`): masked log update on zero desirability under `-W error`.
   - `B-04` P1 (`kriging_cost_certificate.py`): scale-invariant GoF threshold comparison & ratio (`1e-295` vs `1e-305`).
   - `B-09` P1a (`multistep_certificates_and_spql.py`): planner-owned immutable lower-bound cache rejects forged `cache_key_sha256` / modified fields.
   - `B-09` P1b (`multistep_certificates_and_spql.py` + `verify_option_b_confirmation.py`): exit-mass diagonal preconditioner encloses the 65-state `[1, 2^-60]` chain tightly, and verifier classifies unresolved admissible `(-inf, +inf)` intervals as `UNDECIDED` (blocking PASS).
   - `B-10` P1 (`multistep_certificates_and_spql.py` + `verify_option_b_confirmation.py`): round-robin shared proposal budget enforces `improvement_proposals_evaluated <= effective_improvement_rounds` and verifier validates it.
   - P2 TOCTOU (`run_option_b_confirmation.py` + `verify_option_b_confirmation.py`): single byte-snapshot hash+parse for protocol, receipt, and sealed manifest.
2. Verify `run_option_b_confirmation.py` binds the current `d634524` SHA-256 of ALL confirmation & certificate files cleanly (`_configuration(...)` passes without error).
3. Verify dev-parity spot-check: on E2 dev seed `5000` Task `0` (`Coarse-SPQL`, primary endpoint!), confirm `d634524` reproduces the recorded `L, U, W, policy_sha256` in `retained_evidence/green_kriging_option_b_dev_round2/summary.json`!
4. Run `pytest -q -W error tests/test_kriging_green_certificates.py` (with `-o cache_dir=/tmp/pytest_cache` and `MPLCONFIGDIR=/tmp/mpl` if needed under read-only sandbox) and confirm frozen paths are untouched (`quotient_phase2/reproduce/run.py check` or manifest verify).

## Required Output Format
Start with:
- **`TIER1_VERDICT: PASS_CLEAN`** (if `0` P0 and `0` P1 defects remain on `d634524`), OR
- **`TIER1_VERDICT: NEEDS_SURGICAL_FIX`** (only if a concrete reproducible P0/P1 defect remains, with exact file:line and reproducer).

Follow with a concise verification table of all 7 fixes, dev-parity spot-check, confirmation config check, and test summary.
