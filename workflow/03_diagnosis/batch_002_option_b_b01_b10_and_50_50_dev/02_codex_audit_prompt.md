# Round 2 Tier-1 Forensic Pre-Confirmation Audit (`read-only`) — Commit `0975c58`

> **Role**: Independent Adversarial Ground-Truth Auditor (`read-only` sandbox ONLY — DO NOT edit any repo files!)
> **Target Commit**: `0975c58408bc7bb61e5b9f2b184279f7d6ab6a6a` (`feat/green-kriging-control-1a`, diff vs Round 1 `7ecd199`)
> **Context**: This is the **mandatory Tier-1 local forensic audit** BEFORE submitting `0975c58` to ChatGPT Web `6 Pro` Max for Tier-2 pre-confirmation sign-off and BEFORE unlocking the fresh 8-map E2 confirmation gate!

---

## Strict Audit Checklist (Verify Every Item Against Local Code & Raw Ledgers!)

1. **Adversarial Verification of Round 1 `6 Pro` Findings (`B-01..B-06, B-09, B-10`)**:
   - Inspect `git diff 7ecd199..0975c58` across `learned_portal_phase3/kriging_green_certificates/*.py` and `tests/test_kriging_green_certificates.py`.
   - Try actively to **BREAK** each fix with fresh adversarial edge cases (not just the existing unit tests!):
     - **`B-01` (`basis_and_priors.py:build_local_radius_support_csr`)**: Can extreme coordinate offsets (`x0 + eps`), large `max_abs_x >> r_max`, subnormals, duplicate coordinates, `r_max=0`, `r_max=1e-160`, or non-axis-aligned coordinates cause the axis-sweep or distance pruning to drop ANY valid pair `||x_i - x_j||_2 <= r_max` (exact rational)? What if `N` is large or `coords` has huge values near `1e154`?
     - **`B-02` (`multistep_certificates_and_spql.py:evaluate_global_coupled_policy_upper_bound` + `kriging_transition_certificate.py`)**: Can extreme logits (e.g., `-800`, `+800`, `-1e4`, large `theta_hat`, `prior_sigma0`, mixed underflow + normal rows, Track 2B rows with escapes) break log-softmax enclosures, `S_bohn`, `S_sc`, `nom_kl_hi`, `p_ref_rel_err`, or `P_lo`/`P_hi`? Does any branch emit `NaN`, `RuntimeWarning` under `-W error`, or a false tight `U < J`?
     - **`B-03` (`multistep_certificates_and_spql.py:certify_multistep_lower_bound`)**: Can calling `certify_multistep_lower_bound` with unknown-support `obs_row_kl_table` and `rho_unobs_hi=None` (or mismatched `known_observed_support=True` with unobserved edges in `support_csr`) EVER emit `L > V*`?
     - **`B-04` (`kriging_cost_certificate.py` + `_coupled_cost_functional_hi`)**: Can tiny scales (`1e-200`, `1e-305`), huge scales (`1e150`), mixed scales, or zero-variance inputs cause underflow/overflow in pointwise OR occupancy-weighted cost bounds or GoF checks?
     - **`B-05` & `B-06`**: Does `verify_finite_feature_cost_contract` rigorously bound dot-product roundoff? Is explicit `B_theta=2.0` preserved in both 2D and 3D? Is `effective_config` complete and consistent? Are README/docstring theorem statements accurate (finite-feature existence as primary condition, GoF as falsifiable detector only, B1 active-row residual `0.032` documented)?
     - **`B-09` & `B-10`**: Can `precomputed_lower` be misused across different `s0`, `goal_mask`, `phi_goal`, `include_row_kl_lower`, `dataset`, or `planner`? Can `certify_true_policy_value_interval` or `certify_true_optimal_value_interval` be fooled by ill-conditioned/slow-mixing policies or near-tie endpoints? Are improvement rounds and separate timings accurately recorded?

2. **Full Independent Verification of Round 2 Dev Ledger (`retained_evidence/green_kriging_option_b_dev_round2/`)**:
   - Independently parse `summary.json` (`3,232` evaluations) and verify:
     - ALL `3,232` records satisfy `L <= V*_lo`, `L_direct <= V*_lo`, `L_row <= V*_lo`, `V*_lo <= J_hi`, `J_hi <= U_endpoint` for ALL finite certified upper bounds and ALL available candidates (deployed, row, row_cand, map_cand), with `0` violations and `0` non-finite deployments;
     - Every number in `REPORT_OPTION_B_DEV.md` matches `summary.json` (including the 4-map `50/50` vs `20/80` Track 2B table and same-policy attribution);
     - `option_b_source_sha256` in `summary.json` matches the actual Python files at `0975c58`;
     - `sealed_policies.json.gz` on disk matches `sealed_policies_archive_sha256` in `summary.json`, and spot-check deserializing several E2 policies and recomputing their SHA-256 and true cost `J`!
     - Confirm `e2_holdout_seeds_touched == 0` and zero confirmation seeds exist in `summary.json`!

3. **Deep Pre-Confirmation Forensic Audit of `run_option_b_confirmation.py` & `verify_option_b_confirmation.py` (`B-08`, `B-09`)**:
   - Verify the 8 fresh confirmation `(map_seed, acq_seed, task_seed)` triples are 24 unique integers completely disjoint from ALL dev streams and ALL historical Option A holdout streams.
   - Verify **strict learner-verifier information isolation**: confirm the learner deletes `env` BEFORE planning, NEVER calls ground-truth evaluation or reads `env.q_true` / `env.P_true` numerical values, and NEVER passes `sup_true` to `Track 2B` or `regime_0_tabular_multistep_radius`!
   - Verify `option_a_row_replan_2round` invokes the EXACT unmodified frozen Option A 2-round solver and preserves exact parity with `holdout_map.py`.
   - Verify `verify_option_b_confirmation.py` independently reconstructs `env`, passive log, and tasks, checks all digests & policy CSR seals, checks EVERY candidate policy (not just the winner!), properly classifies `PASS` / `VIOLATION` / `UNDECIDED` with `mpmath` escalation, and computes the exact one-sided 7-of-8 sign test (`R_m < 0.50`, ties = non-wins, $p = 9/256 = 0.03515625$)!
   - Check for ANY subtle bug, race condition, memory blowup, crash risk, or edge case in `run_option_b_confirmation.py` or `verify_option_b_confirmation.py` that could fail during the real 8-map run!

4. **Frozen Baseline & Test Integrity**:
   - Run `python3 -B -m pytest -q -W error tests/test_kriging_green_certificates.py` and `python3 -B quotient_phase2/reproduce/run.py check` (or confirm clean status & frozen manifest).

---

## Required Output Format (Concise, Evidence-Backed)

Start with an explicit verdict line:
- **`TIER1_VERDICT: PASS_CLEAN`** (if `0` P0 and `0` P1 defects found), OR
- **`TIER1_VERDICT: NEEDS_SURGICAL_FIX`** (if any concrete P0 or P1 defect is found, with exact file:line, reproducible counterexample/evidence, and minimal fix).

Follow with:
1. Summary table of `B-01..B-10` verification status + any newly discovered findings (`P0` / `P1` / `P2`, strictly factual — NO speculative scope cuts or self-invented thresholds!).
2. Round 2 dev ledger recomputation & sealed archive spot-check summary.
3. `run_option_b_confirmation.py` & `verify_option_b_confirmation.py` pre-flight audit summary.
