# Neon Triage Decision — Round 2 ChatGPT Web `6 Pro` Max Audit (`d634524`)

> **Triage Authority**: Gemini Neon (Coordinator / Hub)
> **Audited Commit**: `d634524a9f92b9b882766222a0f089ba74ebb00b` (`feat/green-kriging-control-1a`)
> **Web Telemetry**: Genuine `6 Pro` Max (`elapsed_sec = 956.3s`, `model_label = "6 Pro"`, `model_downgrade_suspected = false`, `10.4 KB` reply + `22.8 KB` attachment `SPQL_Option_B_Round2_d634524_ZH.md`)
> **Verdicts**: Tier-1 Codex (`read-only`) = `PASS_CLEAN` (`0 P0, 0 P1`); Tier-2 ChatGPT Web `6 Pro` Max = `P0_BLOCKER` (`1 P0 + 4 P1` in newly built verifier/oracle/sampler/gate)
> **Neon Ruling**: **ALIGNED — ACCEPT ALL 5 CONCRETE FINDINGS (`R2-01..R2-05`) + P2 POLISH AND EXECUTE ROUND 3 BEFORE UNLOCKING CONFIRMATION.**

## 1. Confirmed Approvals From `6 Pro` Max
- **ALL FOUR Round 1 P0 counterexamples (`B-01..B-04`)** plus `B-05, B-06, B-07, B-10` verified FIXED (`46/46` pytest `-W error`, SISC `2,304` events / `900` tasks / `792` checks).
- **Unique `prefix_frac = 0.50` Track 2B split APPROVED** (4-map E2 dev Coarse `W`: `113.886` vs `210.116`, `-45.8%`; Full `W`: `97.311` vs `184.952`, `-47.4%`; note explicitly in prose that Full `J` rises `56.591 -> 58.622` while Coarse `J` drops `61.566 -> 53.471`).
- **Unique 7-of-8 Primary Endpoint (`Coarse 2A` vs `known-support tabular`, exact rational $R_m < 0.50$, $p = 9/256 = 0.03515625$) APPROVED.**
- **Learner information isolation (`del env` before planning) & detached clean-worktree execution plan APPROVED.**

## 2. Accepted Round 3 Fixes (`R2-01..R2-05` + P2 Polish)
1. **`R2-01` (P0 — Exact Unified Stochastic Kernel $P^\star$ Across Sampler & Both Oracles)**:
   - Without touching frozen `spql_core.py`, define one exact rational row-normalized kernel $P^\star_{ij} = \mathrm{Frac}(w_{ij}) / \sum_k \mathrm{Frac}(w_{ik})$ used identically by:
     - Option B's exact dyadic-refinement categorical sampler in `basis_and_priors.py` (O(1) fast path + exact `Fraction` dyadic refinement on $2^{-53}$ straddling intervals, preserving exact support even on `(1/2, 2^-54, 1/2 - 2^-54)`!), AND
     - BOTH `certify_true_policy_value_interval` and `certify_true_optimal_value_interval` (normalizing BOTH $\Pi_i$ and $P_i$ in float64 outward bounds and `mpmath` exact rational arithmetic -> eliminating negative KL on `[0, 0.9, 0.1]` and E2 map 5000!).
2. **`R2-05` (P1 — Exact Dyadic Unbiased Bounded Cost Sensor + Post-Seal Transition Witness)**:
   - Implement `sample_exact_unbiased_bounded_cost` in `basis_and_priors.py` using exact rational two-point probability + dyadic refinement (`E[c | q] == q` identically even at $q = 2^{-60}$ in `[0, 1]`!).
   - Add post-seal `verify_finite_feature_transition_contract` in `kriging_transition_certificate.py` / `verify_option_b_confirmation.py` alongside the cost witness.
3. **`R2-02` (P1 — Shared Lower Bound Consistency & Primary-Arm Replay in Verifier)**:
   - Enforce exact Full/Coarse equality of `(L, L_direct, L_row, cache_key_sha256, lower_bound_ms, one_step_lower_fallback)` in `verify_option_b_confirmation.py`, AND independently replay BOTH primary Coarse arms (`regime_0_tabular_multistep_known` and `regime_b2_track2a`) from the public reconstructed log to verify bit-for-bit equality of sealed `(L, U, selected_candidate, policy_sha256)`!
4. **`R2-03` (P1 — Reachable-Before-Goal Admissibility & Properness)**:
   - Compute non-goal states reachable from `s0` under `Pi` before hitting `G` FIRST, and check absolute continuity and properness strictly on those reachable rows.
5. **`R2-04` (P1 — Triple-SHA Gate Binding, Clean-Tree Check, External Digests & Seed Polish)**:
   - Enforce `protocol["git_head_sha"] == actual_head_sha == controller["head_sha"]` (40-char full SHA) + clean worktree + gate receipt digest saved in `sealed_manifest.json`; add `--expected-protocol-sha256` & `--expected-sealed-manifest-sha256` to verifier; normalize `entropy_hex` to strict lowercase hex and replace `SEED_MASK` bitmask with unbiased modular reduction `% (2**31 - 1000)`.
6. **Re-Run Complete Dev Benchmark (`retained_evidence/green_kriging_option_b_dev_round3/`)** under the exact unified kernel/sampler/oracle before Round 3 Dual Sign-Off so 100% of dev evidence & confirmation pipeline share ONE single frozen commit SHA!
