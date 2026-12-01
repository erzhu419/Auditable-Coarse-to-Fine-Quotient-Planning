# Round 3 Tier-1 Forensic Pre-Confirmation Audit (`read-only`) — Commit `b372533`

> **Role**: Independent Adversarial Ground-Truth Auditor (`read-only` sandbox ONLY — DO NOT edit any repo files!)
> **Target Commit**: `b372533f4717fd4e02a3d52f10a5c496af8bb8c8` (`feat/green-kriging-control-1a`, diff vs Round 2 `d634524`)
> **Context**: This is the mandatory Tier-1 local forensic audit BEFORE sending frozen `b372533` to ChatGPT Web `6 Pro` Max for Tier-2 pre-confirmation sign-off and BEFORE unlocking the brand-new 8-map E2 confirmation!

---

## Strict Audit Checklist (Verify Every Item Against Local Code & Raw Ledgers!)

1. **Adversarial Verification of Round 2 `6 Pro` Findings (`R2-01..R2-05`)**:
   - Inspect `git diff d634524..b372533` across `learned_portal_phase3/kriging_green_certificates/*.py` and `tests/test_kriging_green_certificates.py`.
   - Try actively to **BREAK** each fix with fresh adversarial edge cases:
     - **`R2-01` (P0 — Exact Normalized Passive Kernel Across Sampler & Both Oracles)**:
       - Reproduce `[0, 0.9, 0.1]`, `q = float64(0.035)`: verify BOTH `certify_true_policy_value_interval` and `certify_true_optimal_value_interval` enclose exact `0.035`, reject `U = nextafter(0.035, -inf)` as `VIOLATION`, and accept `L = 0.035` as `PASS`!
       - Reproduce E2 dev map `5000, gn=38, s0=0, G={1..12}` 1-step policy to `1`: verify exact normalized $J = q_0 - \log(p_{01}/S_0) = 1.2274840818799280203587\ldots$ is enclosed strictly above `0x1.3a3c659408edbp+0` -> `VIOLATION`!
       - Try fresh adversarial rows with sum `1 - 2^-53`, `1 + 2^-52`, tiny weights `(0.5, 2^-54, 0.5 - 2^-54)`, `(1 - 2^-100, 2^-100)` or subnormal entries in `_build_exact_categorical_table` / `_sample_exact_categorical_index` and BOTH oracles (fast float64 + high-precision `mpmath`). Can ANY valid positive binary64 row cause wrong support, negative KL, non-enclosing interval, or crash under `-W error`?
     - **`R2-02` (P1 — Shared Lower Bound Consistency & Independent Primary-Arm Replay)**:
       - Inspect `verify_option_b_confirmation.py`: confirm it verifies exact Full/Coarse shared lower-bound tuple equality on EVERY paired task AND independently replays BOTH primary Coarse arms (`regime_0_tabular_multistep_known` and `regime_b2_track2a`) from public reconstructed inputs, comparing ALL sealed fields (`L, L_direct, L_row, U, U_row_cand, U_map_cand, selected_candidate, policy_sha256s, width, cache_key_sha256, effective_polish_rounds`)!
       - Verify BOTH Coarse-only AND matched Full/Coarse pre-seal degradation of the known comparator fail closed with `integrity_errors > 0` and `FAIL`!
     - **`R2-03` (P1 — Goal-Stopping Reachability Before Admissibility & Properness)**:
       - Test unreachable illegal row (`0->1, 2->0` with `s0=0, G={1}`) -> `[1.0, 1.0]` (`PASS`) AND reachable illegal row (`0->{1,2}, 2->0`) -> `(inf, inf)` (`VIOLATION`) AND policy reaching an absorbing non-goal trap from `s0` -> `(inf, inf)` (`VIOLATION`)!
     - **`R2-04` (P1 — Triple-SHA Gate, Clean Worktree, Custodian Digests, Lowercase Entropy & Unbiased Modular Seeds)**:
       - Verify `_check_confirmation_gate` enforces exact 40-char `protocol["git_head_sha"] == actual_head == controller["head_sha"]`, exact `git_tree_sha`, clean worktree (`porcelain == ""`), both `has_head_tier1_audit` & `has_head_tier2_audit`, and writes + binds `confirmation_gate_receipt.json` into `sealed_manifest.json`!
       - Verify `--expected-protocol-sha256` & `--expected-sealed-manifest-sha256` fail closed on mismatch, `entropy_hex` rejects invalid/uppercase or canonicalizes consistently, and modular seed derivation uses rejection sampling without 23-bit bitmask collapse and produces 24 unique integers disjoint from ALL dev and ALL historical Option A streams!
     - **`R2-05` (P1 — Exact Dyadic Unbiased Bounded Cost Sensor & Post-Seal Transition Witness)**:
       - Verify `sample_exact_unbiased_bounded_cost` has exact rational expectation `== Exact(q)` even at `q = 2^-60`, `q = 1 - 2^-60`, subnormals, and interior `eta < 1` (exact rational check on returned binary64 `v_lo, v_hi` & probability `p_num / p_den`!).
       - Verify `verify_finite_feature_transition_contract` rigorously encloses row-centering / dot-product / log-ratio roundoff and passes on all 4 E2 dev maps (`5000..5003`).

2. **Full Independent Verification of Round 3 Dev Ledger (`retained_evidence/green_kriging_option_b_dev_round3/`)**:
   - Independently parse `summary.json` (`3,232` evaluations) and verify:
     - ALL `3,232` evaluations satisfy zero-slack inequalities on ALL deployed & candidate policies with `0` violations and `0` non-finite deployments;
     - `REPORT_OPTION_B_DEV.md` matches `summary.json` byte-for-byte;
     - ALL `option_b_source_sha256` entries in `summary.json` match the exact Python files at `b372533`, AND `run_option_b_confirmation._configuration()` passes cleanly against `b372533` + `green_kriging_option_b_dev_round3/{summary.json, REPORT_OPTION_B_DEV.md}` + all 9 frozen inputs!
     - Local `sealed_policies.json.gz` matches `sealed_policies_archive_sha256`; spot-check deserializing several E2 policies and independently verifying `J` inside the recorded interval under the exact normalized passive kernel!
     - Confirm `e2_holdout_seeds_touched == 0` and zero fresh confirmation stream integers appear in `summary.json`!

3. **Full Tests & Frozen Baseline Integrity**:
   - Verify `53/53` pytest cases pass under `-W error` (using `/tmp` cache shim if needed under read-only sandbox) and `quotient_phase2/reproduce/run.py check` passes (`2,304` events, `900` tasks, `792` policy checks, frozen-path diff empty).

---

## Required Output Format
Start with:
- **`TIER1_VERDICT: PASS_CLEAN`** (if `0` P0 and `0` P1 defects remain on `b372533`), OR
- **`TIER1_VERDICT: NEEDS_SURGICAL_FIX`** (only if a concrete reproducible P0/P1 defect is found, with exact file:line and reproducer).

Follow with concise verification tables for `R2-01..R2-05`, Round 3 dev ledger & witness verification, confirmation pre-flight & source-SHA parity, and test summary.
