# Round 8 Triage Decision (`batch_008_or_supplementary_pre_live_audit`, `06b55eb`)

- **Audited Commit**: `06b55eb76e4112ff8708143ac09ae0e80c1b96dd` (`learned_portal_phase3/or_supplementary/*` + `tests/test_or_supplementary.py`)
- **Codex Read-Only Verdict**: `NEEDS_FIX` (`P0 = 4, P1 = 4`; frozen scope `7a103e9` verified 100% byte-identical, `pytest` `6/6` passed).

## Item-by-Item Neon Triage

| Codex ID | Classification | Neon Disposition & Surgical Fix |
| :---: | :---: | :--- |
| **P0-1** | `TRUE_P0` | **ACCEPT & FIX** (`oracle_and_utils.py`): Fail-closed on nonfinite/NaN mandatory `U`, `U_row`, `L` and NaN optional `U_global` (count as violation, never skip/coerce); verify candidate `U_struct_row` and explicit `U_map_global` matching `verify_option_b_confirmation.py:224`. |
| **P0-2** | `TRUE_P0` | **ACCEPT & FIX** (`oracle_and_utils.py`, `exp2_or_fulfillment_network.py`): Record unresolved `PlugIn_CE` oracle intervals `(-inf, +inf)` explicitly in `undecided_checks` (matching `verify_option_b_confirmation.py:357`) and propagate into Exp 2 totals rather than counting as proper `J = +inf`. |
| **P0-3** | `SPEC_CLARIFICATION` (Downgraded to `P2`) | **KEEP FROZEN `7a103e9` ALGORITHM UNTOUCHED; CLARIFY REPORTING** (`exp1_radius_false_positives.py`): Calling the dual-signed `7a103e9` `build_kriging_transition_certificate` (`Track 2B`) intersects suffix Clopper–Pearson (`delta_unobs/2`) with valid time-uniform full-log `Row-KL ∩ CP` (`delta_cp + delta_row_kl`), each under its own independent budget (already dual-signed in Rounds 4–7). Record both raw suffix escape rate and note the frozen Track 2B intersection protocol explicitly in Exp 1 metadata. |
| **P0-4** | `TRUE_P0` | **ACCEPT & FIX** (`exp3_conservatism_and_gap.py`): Eliminate zero-radius KL-ball exclusion on binary64-rounded `P_true` in Exp 3B `cost_only` upper bound by computing `U_cost_only` directly from outward-rounded exact true-kernel KL `lam * inner(nu^pi, D_KL(pi || P_true))` + `U_cost_global(nu^pi)` (or an outward-rounded ULP KL radius strictly enclosing exact-rational `P_true`), verified against exact-rational rows with zero exclusions! |
| **P1-1** | `TRUE_P1` | **ACCEPT & FIX** (`exp1_radius_false_positives.py`): Report `r_unobs_kl_available: False` and `None` metrics when `r_unobs_kl_hi is None` rather than substituting zeros. |
| **P1-2** | `TRUE_P1` | **ACCEPT & FIX** (`exp3_conservatism_and_gap.py`): Separate `oracle_soundness_violations` (strictly vs. true-value oracle intervals) from `relaxation_ordering_diagnostics` (empirical cross-relaxation ordering). |
| **P1-3** | `TRUE_P1` | **ACCEPT & FIX** (`exp3_conservatism_and_gap.py`): Require `summary_verified.json` to exist and verify its exact pinned custodian SHA-256 `d012f963a689303eac91d2dabaaeb5f88e45f18fbc9ee0c009f8c4a1f02c2bb6` (raise explicit error if missing or mismatched). |
| **P1-4** | `TRUE_P1` | **ACCEPT & FIX** (`run_or_supplementary_suite.py`): Hash ONLY the exact files generated during the current run in `generated_files_sha256`. |

## Execution Route (`Decision 2B`)
Route all 7 accepted localized precision fixes to **Codex (`workspace-write`, `gpt-6.2-sol`, `xhigh`)** under Neon's strict file whitelist (`learned_portal_phase3/or_supplementary/*.py`, `tests/test_or_supplementary.py`), followed by Neon diff/test inspection, a fresh `read-only` Codex re-audit, push, and ChatGPT Web `6 Pro` review + `check-pre-experiment` before running the full live suite.
