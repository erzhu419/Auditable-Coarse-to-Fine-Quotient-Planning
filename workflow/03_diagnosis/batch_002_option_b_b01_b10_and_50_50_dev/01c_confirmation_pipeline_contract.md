# Round 2 Confirmation Runner & Independent Sealed-Artifact Verifier Contract (`B-08`, `B-09`)

> **Issuing Authority**: Gemini Neon (Coordinator / Hub)
> **Executor**: Codex (`gpt-6.2-sol`, `xhigh`, `workspace-write`)
> **Context**: Round 2 dev benchmark (`retained_evidence/green_kriging_option_b_dev_round2/{summary.json, REPORT_OPTION_B_DEV.md}`) just finished with **3,232/3,232 interval-verified evaluations and 0 zero-slack violations**!
> - On E2 dev (`5000..5003`, `96` tasks), `Track 2A` achieves Coarse `W = 38.957` vs `tabular_multistep_known` `209.489` (`R = 0.186`, `-81.4%`), and `50/50 Track 2B` beats `tabular_multistep_radius` on **4/4 maps** (`W = 113.886` vs `210.116`, `-45.8%`; Full `97.311` vs `184.952`, `-47.4%`; `0` fallbacks, `0` violations).
> - Therefore, **Neon formally freezes `prefix_frac = 0.50` as the UNIQUE pre-registered Track 2B split** for the fresh 8-map E2 confirmation!

---

## 0. STRICT SCOPE & HARD GUARDRAILS

1. **Allowed Writable Files ONLY**:
   - NEW: `learned_portal_phase3/kriging_green_certificates/run_option_b_confirmation.py`
   - NEW: `learned_portal_phase3/kriging_green_certificates/verify_option_b_confirmation.py`
   - UPDATE: `learned_portal_phase3/kriging_green_certificates/README.md` (document confirmation protocol & verifier)
   - UPDATE: `tests/test_kriging_green_certificates.py` (add deterministic end-to-end tests of `freeze -> seal -> independent verify` on a tiny synthetic map — ZERO real confirmation seeds!)
   - REPORT: `workflow/03_diagnosis/batch_002_option_b_b01_b10_and_50_50_dev/01d_confirmation_pipeline_report.md`
2. **STRICTLY FORBIDDEN**:
   - **DO NOT EXECUTE ANY REAL E2 CONFIRMATION SEEDS OR GENERATE ANY REAL CONFIRMATION ARTIFACTS!** (Real holdout execution is strictly gated behind Round 2 Codex + ChatGPT Web `6 Pro` Dual Sign-Off AND `loop_controller.py check-pre-experiment --experiment-tier confirmation`!)
   - DO NOT modify ANY frozen files (`green_response/*`, `quotient_phase2/*`, top-level `learned_portal_phase3/*.py`, `learned_portal_phase3/row_confidence_study/*`, `retained_evidence/*`).
   - DO NOT modify core Option B certificate math files (`basis_and_priors.py`, `kriging_cost_certificate.py`, `kriging_transition_certificate.py`, `multistep_certificates_and_spql.py`, `run_option_b_dev_benchmark.py`) unless a tiny export/import bug blocks compilation (if untouched, even better so dev summary SHA stays 100% bound to the exact code that produced it!).

---

## 1. FILE 1: `run_option_b_confirmation.py` (Learner-Side Pre-Registration & Sealed Execution)

Implement CLI with two subcommands (`freeze` and `execute`), modeled on `learned_portal_phase3/row_confidence_study/run_holdout_replanning.py` but upgrading to full `B-08` + `B-09` rigor:

### 1.1 Brand-New Disjoint 8-Map E2 Roster (`B-08`)
- `SEED_DOMAIN = "ACFQP/E2/option-b-kriging-green/fresh-confirmation/v1/"`
- Deterministically derive 8 triples `(map_seed, acq_seed, task_seed)` via SHA-256 of:
  - `f"{SEED_DOMAIN}map/{i}"`, `f"{SEED_DOMAIN}acq/{i}"`, `f"{SEED_DOMAIN}task/{i}"` (taking first 4 bytes big-endian masked to `<= 2**31 - 1000`, with deterministic counter suffix `:r{k}` ONLY if a collision occurs — never selecting on map behavior!).
- Build the complete forbidden historical stream set:
  - ALL dev map/acq/task seeds (`2000..2099` + offsets `0, 300, 600, 1000, 240000, 240017`; `5000..5099` + offsets `0, 300, 600`; `9100, 9200, 9300`), AND
  - ALL Option A historical holdout seeds (`FROZEN_E2_HOLDOUT_SEEDS` from `learned_portal_phase3.row_confidence_study.run_holdout_replanning` + offsets `0, 300, 600`).
- Assert `len(all_24_fresh_streams) == 24` AND `set(all_24_fresh_streams).isdisjoint(forbidden_streams)`!
- Optional `--entropy-hex <hex>` on `freeze`: if provided (optional, default `""`), hashes `f"{SEED_DOMAIN}{entropy_hex}/..."` so external pre-committed entropy can be used cleanly while preserving determinism once frozen in `protocol.json`.

### 1.2 Frozen Protocol Specification (`protocol.json` written by `freeze`)
Record and hash-bind ALL of the following:
- `study`: `"Option B Kriging-Green Cross-State Structural Certificates — Fresh Independent 8-Map E2 Confirmation"`
- `seed_domain`, `entropy_hex`, `map_specs`: list of 8 dicts `{"map_index": i, "map_seed": ..., "acquisition_seed": ..., "task_seed": ...}`
- `fixed_environment_and_sample`: `gn=38`, `steps_per_map=460000`, `episode_len=100`, `tasks_per_map=24`, `goal_radius_nodes=12`, `avoid_states=None`, `delta_per_map=0.05`, `eps_tol=0.15`, `max_degree_bound=8`, `public_radius_mult=1.05`, `track2b_prefix_frac=0.50` (UNIQUE frozen split selected from Round 2 dev ablation!), `full_improvement_rounds=1` (explicitly recorded for Option B large-map Full, while Option A baseline runs its exact frozen 2-round solver!), `coarse_polish_rounds=0`, `tie_break_rule="row_robust_on_tie"`
- `methods`:
  1. `regime_0_tabular` (`Coarse-SPQL` & `Full-Res`, 1-step tabular lower bound)
  2. `regime_0_tabular_multistep_known` (**PRIMARY COMPARATOR** for 2A — known collision adjacency `sup_true` + multi-step tabular)
  3. `regime_0_tabular_multistep_radius` (matched comparator for 2B — coords + public `1.05 * h_grid` radius ONLY, NO `sup_true`)
  4. `option_a_row_replan_2round` (EXACT frozen Option A 2-round `RowReplan` via unmodified `build_row_kl_confidence_table`, `UncompressedSpectralSchurPACPlanner`, `solve_row_robust_policy`, `same_event_value_lower_bound` on `ds_full`, PLUS `PlugInCEFullGraphPlanner` uncertified reference!)
  5. `regime_b2_track2a` (**PRIMARY METHOD** — `Coarse-SPQL` & `Full-Res` with known collision adjacency `sup_true`)
  6. `regime_b2_track2b` (secondary — `Coarse-SPQL` & `Full-Res` with coords + public `1.05 * h_grid` radius ONLY, NO `sup_true`, frozen `prefix_frac=0.50`)
- `primary_endpoint`:
  - `comparison`: `"Coarse-SPQL regime_b2_track2a vs Coarse-SPQL regime_0_tabular_multistep_known"`
  - `metric`: `"Per-map ratio R_m = mean_24(W_Coarse_2A) / mean_24(W_Coarse_tab_known) over the identical 24 tasks on map m"`
  - `decision_rule`: `"PASS iff full_roster_valid, zero_slack_violations == 0, undecided_checks == 0, integrity_errors == 0, and strictly R_m < 0.50 on at least 7 of 8 independent maps (ties count as non-wins; exact one-sided sign test under H0: P(R_m < 0.50) <= 0.5 gives p = 9/256 = 0.03515625 for 7/8 and 1/256 = 0.00390625 for 8/8)."`
- `certificate_event_declaration`: explicitly distinguish per-map-per-method `delta=0.05` (shared model event covering all 24 tasks, candidates, and post-selection deployments on that map — NOT 192 independent tests) from family-wise simultaneous 8-map-all-method coverage.
- `stopping_and_integrity_rules`: fixed 8 maps, no early stopping, no seed replacement, no fallback exclusion, infrastructure resume allowed ONLY under identical `protocol.json` + identical `source_sha256` + identical `frozen_inputs`; any deterministic certificate violation, ground-truth leakage, hash mismatch, non-finite deployment, undecided interval check, or missing task blocks PASS.
- `dev_round2_reference`: SHA-256 of `retained_evidence/green_kriging_option_b_dev_round2/summary.json` and `REPORT_OPTION_B_DEV.md`.
- `source_sha256`: SHA-256 of ALL `.py` files in `learned_portal_phase3/kriging_green_certificates/` (including `run_option_b_confirmation.py` and `verify_option_b_confirmation.py`) + `learned_portal_phase3/row_confidence_study/{row_kl_certificates.py, row_robust_planner.py, run_fixed_data_row_confidence_study.py}`.
- `frozen_inputs`: `verify_all_baselines_untouched()` + `compute_phase3_manifest()["phase3_package_py_sha256"]`.

### 1.3 Strict Learner-Side Sealing (`execute`)
- Acquire exclusive directory lock (`fcntl.flock`) on `output_dir`.
- Refuse if `summary_verified.json` already exists; verify `protocol.json` matches current `_configuration(...)` (identical code, identical frozen baselines, identical dev reference).
- Support resumable per-map execution (`missing = [m for m in map_specs if not (output / f"map_{m['map_seed']}_sealed.json").exists()]`) via `ProcessPoolExecutor` (`enforce_single_thread_env(force=True)`).
- **STRICT INFORMATION ISOLATION ON EACH MAP**:
  - Build `env = build_curved_3d_cave_env(seed=map_seed, gn=gn)` ONLY inside the environment/trajectory setup step; collect shared passive log via `_collect_passive_splits(env, total_steps=steps_per_map, prefix_fracs=(0.50,), episode_len=episode_len, seed=acq_seed)[0]` and sample tasks via `sample_unseen_goal_tasks(env, n_tasks=tasks_per_map, seed=task_seed, goal_radius_nodes=goal_radius_nodes, avoid_states=None)`.
  - Extract ONLY public `coords = env.coords.copy()` and (for known-adjacency methods ONLY!) binary support `sup_true = (env.P_true > 0).astype(float).tocsr()`.
  - **DELETE `env` reference (`del env`) BEFORE constructing ANY planner or solving ANY task!** That enforces structurally in Python that the learner side CANNOT touch `env.P_true` numerical entries or `env.q_true`!
  - Run all 6 pre-registered methods (plus `PlugInCEFullGraphPlanner` on `ds_full`) on the exact same 24 tasks!
  - For every policy (selected, row, row_cand, map_cand, Option A anchor & replanned, CE), seal via `serialize_policy_csr(Pi)` into a per-map dict and save compressed `map_<seed>_sealed_policies.json.gz` (atomic write via temp file + `os.replace`) and record its exact SHA-256 in `map_<seed>_sealed.json`!
  - Record in `map_<seed>_sealed.json`:
    - `map_index`, `map_seed`, `acquisition_seed`, `task_seed`, `n_states`, `total_steps`, `observed_visits`, `observed_transitions`, `geometry_sha256`, `dataset_sha256`, `split_prefix_sha256`, `split_suffix_sha256`, `task_roster_sha256`, `task_specs` (including `goal_mask_bits_hex` & `goal_mask_sha256`), `acquisition_ms`, `sealed_policies_archive`, `sealed_policies_archive_sha256`, `sealed_policy_count`,
    - Per method: `effective_config`, `config_sha256`, `offline_init_ms`, `cost_gof_passed`, `cost_gof_fallback`, `cost_gof_reason`, `trans_gof_passed`, `trans_gof_fallback`, `trans_gof_reason`, `median_prefix_visits`, `median_prefix_degree`, `raw_o1_hits`, `effective_conditional_hits`, `suffix_escape_rate`, `full_res_tasks` and `coarse_spql_tasks` (or `tasks` for Option A / CE) with ALL observable certificates (`L, L_direct, L_row, U, U_global, U_row, U_tabular_row, U_struct_row, U_row_cand, U_map_cand, U_map_global, selected_candidate, row_cand_available, map_available, candidate_breakdown, policy_sha256s, cache_key_sha256, effective_improvement_rounds, effective_polish_rounds, lower_bound_ms, policy_solve_ms, single_query_ms, amortized_query_ms, one_step_lower_fallback, global_upper_fallback, occupancy_unobs_kl_hi, solver_status`) and `errors` list (catching/recording any numerical failure cleanly in slot without dropping tasks!).
  - After all 8 maps are sealed, re-verify `protocol.json` SHA & source/baseline manifest haven't changed and write `sealed_manifest.json` with SHA-256s of all 8 `map_<seed>_sealed.json` and `map_<seed>_sealed_policies.json.gz` files!

---

## 2. FILE 2: `verify_option_b_confirmation.py` (Independent Post-Seal Ground-Truth Verifier)

Implement CLI taking `--output <confirmation_dir> --max-workers <N>` (plus an internal helper usable by unit tests on synthetic maps):
1. Load `protocol.json` and `sealed_manifest.json`; verify `source_sha256`, `frozen_inputs`, `protocol.json` SHA-256, and every `map_<seed>_sealed.json` + `map_<seed>_sealed_policies.json.gz` SHA-256!
2. For each of the 8 maps (parallel across workers, `enforce_single_thread_env(force=True)`):
   - Independently reconstruct `env`, passive log (`split`), and 24 `tasks` from `map_seed, acquisition_seed, task_seed` and verify exact equality of:
     - `geometry_sha256`, `dataset_sha256`, `split_prefix_sha256`, `split_suffix_sha256`, `task_roster_sha256`, and every task's `s0` + `goal_mask_sha256`!
   - Unlock `(env.P_true, env.q_true)` post-seal:
     - Run `verify_finite_feature_cost_contract` post-seal on the exact spatial basis parameters from `Track 2A`/`Track 2B` `effective_config`!
     - Load `map_<seed>_sealed_policies.json.gz` and verify every referenced policy SHA-256 deserializes cleanly via `deserialize_policy_csr` (matching `sha256` & `seal_sha256`)!
     - For EVERY task (`0..23`) and EVERY method and EVERY available candidate policy (`deployed`, `row`, `row_cand`, `map_cand`, Option A `anchor` & `replanned`, `CE`):
       - Verify selection rule (`selected_candidate == "map"` iff `U_map_cand < U_row_cand`, ties -> `"row_robust"`, and selected `policy_sha256` matches the winning candidate's `policy_sha256`; for Option A `selected_hi == U <= anchor_hi`);
       - Verify `supp(Pi) <= supp(P_true)` and properness;
       - Certify `[V*_lo, V*_hi]` via `certify_true_optimal_value_interval(env, gm, 0.0, s0, endpoints=all_lowers)` and `[J_lo, J_hi]` via `certify_true_policy_value_interval(env, Pi, gm, 0.0, s0, endpoints=all_uppers)` (which auto-escalates to `mpmath` high precision if any endpoint falls inside the interval!);
       - Classify EVERY inequality check into one of three explicit states: `"PASS"`, `"VIOLATION"`, or `"UNDECIDED"` (if interval still straddles an endpoint after high-precision escalation!):
         - Lower bounds: `L <= V*_lo` (`PASS`), `L > V*_hi` (`VIOLATION`), else `UNDECIDED`;
         - Optimality: `V*_lo <= J_hi` (and policy admissible on `supp(P*)` + proper);
         - Upper bounds: `J_hi <= U_ep` (`PASS`), `J_lo > U_ep` (`VIOLATION`), else `UNDECIDED` for EVERY finite certified upper bound (`U`, `U_row`, `U_global`, `U_struct_row`, `U_tabular_row`, `U_row_cand`, `U_map_cand`, `U_map_global`)!
   - Write `map_<seed>_verified.json` atomically.
3. Aggregate all 8 verified maps into `summary_verified.json` (`allow_nan=False`) AND `REPORT_OPTION_B_CONFIRMATION.md`:
   - Exact Primary Endpoint calculation (`R_m = mean_24(W_Coarse_2A) / mean_24(W_Coarse_tab_known)`, `n_maps_lt_0p50`, exact one-sided sign-test p-value $\sum_{k=n}^8 \binom{8}{k} 2^{-8}$, equal-weight mean of $R_m$, pooled mean widths, and final `confirmation.status = "PASS" | "FAIL"`).
   - Complete Secondary Endpoints table (per-map & pooled `J, regret, U-J, L_direct, L_row, U, W`, `W <= 0.15/10/15/20` counts, 2A vs Option A 2-round `RowReplan`, 2B (`50/50`) vs `tabular_multistep_radius` per-map $R_{m,\mathrm{2B}}$, MAP availability & selection rates, fallbacks, separate timings, 2B prefix degree / effective hits / escape rate / occupancy escape penalty, post-seal finite-feature cost contract witness on all 8 maps, and explicit certificate event declaration).

---

## 3. MANDATORY TESTS & VERIFICATION

Add comprehensive deterministic unit tests to `tests/test_kriging_green_certificates.py`:
1. **`test_b08_confirmation_seed_roster_disjointness_and_protocol_schema`**: Verify the 8 fresh confirmation `(map_seed, acq_seed, task_seed)` triples have 24 distinct integers completely disjoint from ALL dev seeds/streams (`2000..2099`, `5000..5099`, `9100..9300`) and ALL Option A `FROZEN_E2_HOLDOUT_SEEDS` streams, and verify `_configuration(...)` checks `source_sha256`, `frozen_inputs`, and `dev_round2` hashes cleanly.
2. **`test_b08_b09_sealed_learner_and_independent_verifier_end_to_end_synthetic`**: Run the exact learner-sealing -> independent post-seal verifier pipeline in `tmp_path` on a tiny synthetic 2-map × 2-task test harness (e.g., `build_rotated_multiroom_2d_env(..., grid_n=12)` or monkeypatched tiny 3D cave, `total_steps=1200`, ZERO real confirmation seeds!) verifying:
   - Learner writes `map_<seed>_sealed.json` + `map_<seed>_sealed_policies.json.gz` WITHOUT touching `env.P_true` values or `env.q_true` (assert learner function does not even receive `env` during planning!),
   - Independent verifier passes with `0` violations, `0` undecided checks, `0` integrity errors, and exact sign-test p-value calculation,
   - Tampering with a sealed policy CSR, `selected_candidate`, `goal_mask_sha256`, or `U` causes the independent verifier to FAIL closed!

Run before finishing:
1. `python3 -B -m pytest -q -W error tests/test_kriging_green_certificates.py` (100% pass, 0 warnings!)
2. `python3 -B quotient_phase2/reproduce/run.py check` (100% pass, 0 frozen files touched!)
3. `python3 -B -m learned_portal_phase3.kriging_green_certificates.run_option_b_confirmation --help` and `python3 -B -m learned_portal_phase3.kriging_green_certificates.verify_option_b_confirmation --help` (both exit 0 under `-W error`!).
4. Write concise summary to `workflow/03_diagnosis/batch_002_option_b_b01_b10_and_50_50_dev/01d_confirmation_pipeline_report.md`.
