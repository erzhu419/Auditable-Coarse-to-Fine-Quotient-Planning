# Round 3 Surgical Fix Contract — Unified Exact Stochastic Kernel, Oracle Alignment & Verifier Hardening (`R2-01..R2-05`)

> **Issuing Authority**: Gemini Neon (Coordinator / Hub)
> **Executor**: Codex (`gpt-6.2-sol`, `xhigh`, `workspace-write`)
> **Base Commit**: `d634524a9f92b9b882766222a0f089ba74ebb00b` (`feat/green-kriging-control-1a`)
> **Source Audit**: `workflow/03_diagnosis/batch_002_option_b_b01_b10_and_50_50_dev/03_web_diagnosis.md` & `attachments/SPQL_Option_B_Round2_d634524_ZH.md`

---

## 0. STRICT SCOPE & HARD GUARDRAILS

1. **Allowed Writable Files ONLY**:
   - `learned_portal_phase3/kriging_green_certificates/__init__.py`
   - `learned_portal_phase3/kriging_green_certificates/basis_and_priors.py`
   - `learned_portal_phase3/kriging_green_certificates/kriging_transition_certificate.py`
   - `learned_portal_phase3/kriging_green_certificates/multistep_certificates_and_spql.py`
   - `learned_portal_phase3/kriging_green_certificates/run_option_b_dev_benchmark.py`
   - `learned_portal_phase3/kriging_green_certificates/run_option_b_confirmation.py`
   - `learned_portal_phase3/kriging_green_certificates/verify_option_b_confirmation.py`
   - `learned_portal_phase3/kriging_green_certificates/README.md`
   - `tests/test_kriging_green_certificates.py`
   - Report: `workflow/03_diagnosis/batch_003_option_b_exact_kernel_and_verifier_hardening/01b_round3_fix_report.md`
2. **STRICTLY FORBIDDEN**:
   - **DO NOT MODIFY ANY FROZEN FILES**: `green_response/*`, `quotient_phase2/*`, top-level `learned_portal_phase3/*.py` (including `spql_core.py`!), `learned_portal_phase3/row_confidence_study/*`, `retained_evidence/*`.
   - **DO NOT EXECUTE ANY REAL E2 CONFIRMATION SEEDS!**
   - DO NOT alter the approved `prefix_frac = 0.50` Track 2B split or the approved 7-of-8 Coarse 2A vs known-support tabular primary endpoint (`R_m < 0.50`).

---

## 1. EXACT 5 FINDINGS + P2 POLISH TO IMPLEMENT

### `R2-01` (P0 — Unified Exact Rational Normalized Stochastic Kernel $P^\star$ Across Sampler & Both Oracles)
- **Root Cause (`6 Pro` Counterexamples)**:
  1. `certify_true_policy_value_interval` & `certify_true_optimal_value_interval` (`multistep_certificates_and_spql.py:1021-1029, 1113-1125, 1227-1250, 1280-1304`) normalized the deployed policy $\Pi_i$ by its row sum, yet used raw binary64 `env.P_true` weights (whose exact sum is $S = 1 + 2^{-55}$ on `[0, 0.9, 0.1]` and $\ne 1$ on 15,186/15,604 rows of E2 map `5000`) directly as the KL denominator and Cole-Hopf weights, yielding negative KL $-\log S < 0$ and returning `[0.034999999999999976, 0.03499999999999998] < q = 0.035` (`PASS` on invalid `U = nextafter(0.035, -inf)`, and `VIOLATION` on valid `L = 0.035`)!
  2. `basis_and_priors.py:305-333` used float64 `np.cumsum`, collapsing exact-sum-1 `(1/2, 2^-54, 1/2 - 2^-54)` to `[0.5, 0.5, 1.0]` so the middle edge had sampling probability `0` while the oracle treated it as `2^-54`!
- **Required Unified Fix (ZERO changes to frozen `spql_core.py`!)**:
  1. **Canonical Stochastic Kernel Definition**: For every row `i` of `env.P_true` with positive finite binary64 entries $w_{ij} > 0$, define the exact row-normalized stochastic kernel:
     $$P^\star_{ij} := \frac{\mathrm{Exact}(w_{ij})}{\sum_{k} \mathrm{Exact}(w_{ik})}$$
     where $\mathrm{Exact}(w_{ij}) = \mathrm{Fraction}(w_{ij})$ via `float.as_integer_ratio()`! Every positive binary64 weight has strictly positive probability, and $\sum_j P^\star_{ij} = 1$ **identically**.
  2. **Exact Dyadic Categorical Sampler (`basis_and_priors.py`)**:
     - Implement clean helper `_build_exact_categorical_table(P_csr)` and `_sample_exact_categorical_index(row_spec, rng)` (used in BOTH `_collect_passive_splits` AND `collect_chronological_split_active`, and exported for direct unit testing!):
       - For each row `i`, convert positive binary64 weights `w_0..w_{k-1}` via `as_integer_ratio()` to exact integer weights `W_0..W_{k-1}` on their common power-of-2 denominator (`s_max = max(den.bit_length() - 1)`), giving exact integer cumulative sums `C_m = sum_{t<=m} W_t` and total `S = C_{k-1}`.
       - Precompute float64 outward CDF bounds `cdf_lo[m] <= C_m / S <= cdf_hi[m]` (with `cdf_lo[-1] = cdf_hi[-1] = 1.0`).
       - At sample time: draw `u = float(rng.random())` (`k0 = int(u * 2^53)`, exact real interval `[k0 / 2^53, (k0 + 1) / 2^53)`).
       - Fast O(1) path (~`1 - 2^-50` of draws): find candidate `idx = searchsorted(cdf_lo, u, side="right")`; if `(idx == 0 or u >= cdf_hi[idx - 1])` AND `(idx == k - 1 or (k0 + 1) * 2^-53 <= cdf_lo[idx])`, return `idx` immediately!
       - Exact dyadic refinement fallback (ONLY on boundary straddles or tiny weights like `2^-54`!): maintain exact integer `(lo_int, shift) = (k0, 53)`, locate `[lo_int * S, (lo_int + 1) * S]` relative to `C_m << shift`; while the interval straddles any `C_m << shift`, append 53 exact random bits (`lo_int = (lo_int << 53) | int(rng.integers(0, 1 << 53)); shift += 53`) until `(lo_int + 1) * S <= C_idx << shift` and `lo_int * S >= C_{idx-1} << shift` -> return `idx`!
       - Guarantees `P(next_state == j | state == i) == Exact(w_ij) / sum_k Exact(w_ik)` **TO INFINITE PRECISION** for ALL positive binary64 rows (including `(1/2, 2^-54, 1/2 - 2^-54)`!).
       - Also check `collect_chronological_split_active` in `basis_and_priors.py` so BOTH passive and active Option B collectors use this exact categorical sampler AND the exact cost sensor below!
  3. **Exact Normalized Passive Kernel in BOTH Oracles (`multistep_certificates_and_spql.py`)**:
     - Update `certify_true_policy_value_interval` AND `certify_true_optimal_value_interval` so that BOTH the float64 outward-rounded fast path AND the `mpmath` high-precision path normalize **EVERY row of `env.P_true` by its exact row sum** $S_i = \sum_k \mathrm{Exact}(w_{ik})$!
     - Specifically:
       - In the `mpmath` high-precision path: convert EVERY binary64 entry `w` via `num, den = float(w).as_integer_ratio(); mpf(num) / mpf(den)` (exact in working `mpmath` precision!) and divide every passive row by its exact `mpmath` row sum `S_i` (just as policy rows are normalized by their exact row sums!), and compute `log(pi_norm / p_norm)` (guaranteeing exact non-negative KL $\ge 0$!).
       - In the float64 outward-rounded fast path: compute exact outward bounds `[S_lo, S_hi]` on each passive row sum `sum_k w_{ik}` (or exact integer ratio -> float64 bounds `[p_lo, p_hi]` on `Exact(w_ij) / S_i`), and propagate `[p_lo, p_hi]` outward into BOTH `D_KL(Pi_i || P*_i)` (with explicit floor `>= 0.0`!) AND Cole-Hopf `M_true = diag(exp(-q/lam)) @ P*` (`[M_lo, M_hi]`)!
       - Verify: on `[0, 0.9, 0.1]` with `q = 0.035`, BOTH `certify_true_policy_value_interval` and `certify_true_optimal_value_interval` enclose exact `0.035`, so `U = nextafter(0.035, -inf)` is **`VIOLATION`** and `L = 0.035` is **`PASS`**! And on E2 map `5000, s0=0, G={1..12}`, 1-step policy to `1`, the oracle encloses exact `1.2274840818799280203587...` strictly above `0x1.3a3c659408edbp+0` -> **`VIOLATION`**!

### `R2-05` (P1 — Exact Dyadic Unbiased Bounded Cost Sensor & Post-Seal Transition Witness)
- **Root Cause**: `spql_core.sample_unbiased_bounded_cost` uses `rng.random() < u`, which at `q_min=0, q_max=1, noise_std=0.5, q=2^-60` has exact mean `2^-53` instead of `2^-60`. Also `verify_option_b_confirmation.py` only checked the post-seal cost witness and did not compute a post-seal transition parameter/residual witness.
- **Required Fix**:
  1. Implement `sample_exact_unbiased_bounded_cost(q_val, q_min, q_max, noise_std, rng)` in `basis_and_priors.py` (exported in `__init__.py` and used by Option B's passive & active collectors):
     - Let `qv = float(np.clip(q_val, q_min, q_max))`, `q_min = float(q_min)`, `q_max = float(q_max)`.
     - If `noise_std <= 0.0` or `q_max <= q_min` or `qv == q_min` or `qv == q_max`: return `qv`.
     - Choose exact binary64 endpoints `v_lo, v_hi` matching `spql_core`'s spread (`eta = min(1.0, 2.0 * float(noise_std) / (q_max - q_min))`; `v_lo = float(np.clip((1.0 - eta) * qv + eta * q_min, q_min, qv))`; `v_hi = float(np.clip((1.0 - eta) * qv + eta * q_max, qv, q_max))`; if `not (q_min <= v_lo < qv < v_hi <= q_max)`, fall back to `v_lo, v_hi = q_min, q_max`).
     - Compute exact rational `p_exact = (Fraction(qv) - Fraction(v_lo)) / (Fraction(v_hi) - Fraction(v_lo))` (using `as_integer_ratio()` integers `p_num, p_den`), and draw exact `Bernoulli(p_exact)` via the exact O(1) fast path + 53-bit dyadic refinement!
     - Because `v_lo` and `v_hi` are exact returned binary64 values, `E[output | q_val] == Exact(qv)` **IDENTICALLY TO INFINITE PRECISION** everywhere on `[q_min, q_max]`, including `q = 2^-60`!
  2. Add a clean post-seal verifier helper `verify_finite_feature_transition_contract(P_true_csr, model_support_csr, edge_table, B_theta, eps_logit_inf, prior_sigma0, prior_sigma0_self)` in `kriging_transition_certificate.py` (exported in `__init__.py`, strictly post-seal ONLY, never called during planning!):
     - On every row `i` of `model_support_csr` with degree `>= 2` whose edges all have positive normalized probability `P*_ij > 0`:
       - Compute centered true log-probabilities `y_e = log(P*_ij) - base_logits_e` (eliminating per-row additive constants by row-centering both `y` and `Phi` per row!),
       - Solve ridge/minimum-whitened-norm fit `theta_w` (in the prior-whitened norm `||D_prior^{-1} theta||_2 <= B_theta`, projecting onto the `B_theta`-ball if needed!),
       - Compute the exact per-row residual `max_i (max_{e in row i} r_e - min_{e in row i} r_e) / 2` (optimal per-row constant offset $c_i$!) with outward rounding error enclosed,
       - Return a structured dict `{"passed": bool, "whitened_norm_hi": float, "B_theta": float, "max_abs_logit_residual_hi": float, "eps_logit_inf": float, "residual_ratio": float, "n_checked_rows": int, "n_checked_edges": int}`.
     - Call & log this post-seal transition witness in BOTH `run_option_b_dev_benchmark.py` (for Track 2A & Track 2B) AND `verify_option_b_confirmation.py` (for Track 2A & Track 2B on all 8 confirmation maps)! Note clearly in `README.md` that this is a post-seal diagnostic check of the theorem's structural premise (and does NOT change the pre-registered confirmation PASS/FAIL rule unless a theorem premise is claimed unconditionally).

### `R2-02` (P1 — Shared Lower Bound Consistency & Independent Primary-Arm Replay in `verify_option_b_confirmation.py`)
- **Root Cause (`6 Pro` Negative Control)**: `verify_option_b_confirmation.py` checked each mode's `L = max(L_direct, L_row)` and `cache_key_sha256`, but did NOT verify Full & Coarse share the exact same lower bound output AND did NOT independently replay the two primary Coarse arms (`regime_0_tabular_multistep_known` and `regime_b2_track2a`), allowing an inconsistent pre-seal comparator receipt to flip `FAIL -> PASS` (`0/2 -> 2/2`) with 0 violations and 0 integrity errors!
- **Required Fix**:
  1. For EVERY method that has both `full_res` and `coarse_spql` tasks (`regime_0_tabular`, `regime_0_tabular_multistep_known`, `regime_0_tabular_multistep_radius`, `regime_b2_track2a`, `regime_b2_track2b`):
     - Verify on EVERY task `0..tasks_per_map-1` that `full_res` and `coarse_spql` record **exact identical** `(L, L_direct, L_row, cache_key_sha256, lower_bound_ms, one_step_lower_fallback)` (any mismatch -> `integrity_error`, blocking `PASS`!).
  2. **Independent Primary-Arm Replay inside `verify_option_b_confirmation.py`**:
     - From the independently reconstructed public `ds_full`, `coords`, binary support `sup_true = (env.P_true > 0)`, and `tasks` (using the exact frozen `effective_config` / protocol parameters!), independently reconstruct `KrigingGreenSPQLPlanner` for **BOTH primary Coarse arms** (`regime_0_tabular_multistep_known` and `regime_b2_track2a`) and replay `certify_lower_bounds_pair` + `solve_coarse_spql_policy` on every task!
     - Verify **exact bit-for-bit equality** against the sealed receipt for:
       - `L`, `L_direct`, `L_row`, `U`, `U_row_cand`, `U_map_cand`, `U_global`, `U_struct_row`, `U_tabular_row`, `selected_candidate`, `policy_sha256`, `row_cand_policy_sha256`, `map_policy_sha256`, `cache_key_sha256`, `width`, `effective_polish_rounds`!
     - Any discrepancy -> immediate `integrity_error` (blocking `PASS`)!
     - Also check that on `6 Pro`'s exact 2-map synthetic negative control (where Coarse known comparator's `L` is degraded to `0.1` pre-seal while all hashes stay internally consistent), the verifier IMMEDIATELY catches BOTH the Full/Coarse mismatch AND the primary-arm replay mismatch and returns `FAIL` with non-zero `integrity_errors`!

### `R2-03` (P1 — Reachable-Before-Goal Admissibility & Properness in Oracle & Verifier)
- **Root Cause (`6 Pro` Counterexample)**: On `s0=0, G={1}`, true `0->1, 1->1, 2->2`, deployed policy `0->1, 2->0`, `q=1, lam=1, phi=0`, `J(0) = 1.0`, yet `certify_true_policy_value_interval` & `verify_option_b_confirmation.py` rejected the policy because of the **unreachable** row `2 -> 0`!
- **Required Fix**:
  1. In BOTH `certify_true_policy_value_interval` (`multistep_certificates_and_spql.py`) AND `verify_option_b_confirmation.py`:
     - First validate basic shape/non-negativity of `Pi_ext_csr` (`(N - |G|, N)`), and if `gm[s0]` is True return `[phi_goal, phi_goal]` immediately.
     - Run exact BFS starting from `s0` along positive entries of `Pi_ext_csr`, **stopping at any goal state `g in G`**, to obtain the exact set `R` of **reachable non-goal states before first hitting `G`**!
     - Check row positivity (`sum(Pi_i) > 0`), absolute continuity (`supp(Pi_i) <= supp(P*_i)`), and properness (`R` can reach `G` with positive probability from every `i in R`, i.e., `I - Pi_{RR}` is nonsingular / M-matrix) **STRICTLY on `i in R`**! Ignore unreachable rows `i not in R` completely (matching frozen `spql_core.py:731-747`!).

### `R2-04` (P1 + P2 — Triple-SHA Gate Binding, Clean-Tree Enforcement, External Digests, Lowercase Entropy & Unbiased Modular Seeds)
- **Required Fix**:
  1. **Unbiased Modular Seeds & Canonical Lowercase `entropy_hex` (`run_option_b_confirmation.py`)**:
     - Validate `entropy_hex`: strip whitespace, require valid even-length hex (or empty `""`), reject uppercase letters OR normalize strictly to lowercase and reject if non-hex (`bytes.fromhex(norm)`), recording exact canonical lowercase `entropy_hex` in `protocol.json`.
     - Replace `SEED_MASK = 2**31 - 1000` bitwise `&` (which only kept 23 bits!) with clean unbiased modular reduction: `SEED_MODULUS = 2**31 - 1000` and `int.from_bytes(digest[:8], "big") % SEED_MODULUS` (update `seed_rule` description in `protocol.json` verbatim!).
  2. **Triple-SHA Gate Binding & Clean Worktree (`run_option_b_confirmation.py`)**:
     - In `freeze(...)`: record `git_head_sha` (full 40-char lowercase SHA-1 from `git rev-parse HEAD`), `git_tree_sha` (`git rev-parse HEAD^{tree}`), and `git_clean` (`git status --porcelain --untracked-files=all == ""`) in `protocol.json` (plus runtime library versions `python`, `numpy`, `scipy`, `mpmath`).
     - In `_check_confirmation_gate(controller, protocol, output_dir)`:
       - Obtain actual `actual_head_sha = git rev-parse HEAD`, `actual_tree_sha = git rev-parse HEAD^{tree}`, and `porcelain = git status --porcelain --untracked-files=all`.
       - Require `protocol["git_head_sha"]` is a valid 40-char lowercase hex SHA, `actual_head_sha == protocol["git_head_sha"] == controller_result["head_sha"]` (TRIPLE-SHA EXACT MATCH!), `actual_tree_sha == protocol["git_tree_sha"]`, AND `porcelain == ""` (clean worktree — zero dirty or untracked files inside the execution checkout!).
       - Require `controller_result["allowed"] is True`, `controller_result["experiment_tier"] == "confirmation"`, `controller_result["has_head_tier1_audit"] is True`, and `controller_result["has_head_tier2_audit"] is True`.
       - Write `confirmation_gate_receipt.json` (containing controller stdout JSON, `controller_path`, `controller_sha256`, `actual_head_sha`, `actual_tree_sha`, `git_clean`, `checked_at_utc`) inside `output_dir` and bind its `confirmation_gate_receipt_sha256` into `sealed_manifest.json`!
  3. **External Custodian Digest Flags in `verify_option_b_confirmation.py`**:
     - Add optional CLI flags `--expected-protocol-sha256 <hex>` and `--expected-sealed-manifest-sha256 <hex>` to `verify_option_b_confirmation.py`: when provided, require exact match against the single-snapshot bytes of `protocol.json` and `sealed_manifest.json` (blocking PASS on any mismatch!), and record them in `summary_verified.json`!
     - Also verify `confirmation_gate_receipt.json` & its SHA-256 and triple-SHA consistency in `verify_option_b_confirmation.py` (when present in non-synthetic confirmation runs)!
  4. **Update `run_option_b_dev_benchmark.py` (`OUT_DIR`) & `run_option_b_confirmation.py` dev provenance**:
     - Point `run_option_b_dev_benchmark.py`'s `OUT_DIR` to `retained_evidence/green_kriging_option_b_dev_round3/` and add `post_seal_finite_feature_transition_contract` logging for Track 2A & Track 2B!
     - Point `run_option_b_confirmation.py`'s `DEV_ROUND_DIR` to `retained_evidence/green_kriging_option_b_dev_round3/` (note: during pytest before Neon runs the Round 3 dev benchmark, keep `_configuration()` checking `DEV_ROUND_DIR` when present cleanly or let tests monkeypatch it — wait: check how existing `test_b08_confirmation_seed_roster_disjointness_and_protocol_schema` tests `_configuration()`! Let's make `DEV_ROUND_DIR` point to `green_kriging_option_b_dev_round3` with clean fallback/error message when `green_kriging_option_b_dev_round3` hasn't been generated yet, and once Neon regenerates `green_kriging_option_b_dev_round3` right after Codex finishes, ALL 11 source SHA-256s in `green_kriging_option_b_dev_round3/summary.json` AND `run_option_b_confirmation.py` will match the EXACT SAME commit!).
     -Wait: make sure `test_b08_confirmation_seed_roster_disjointness_and_protocol_schema` passes BOTH before AND after `green_kriging_option_b_dev_round3` exists (e.g., pass `dev_dir` parameter or use a temporary dev reference in the unit test while `freeze` strictly requires `retained_evidence/green_kriging_option_b_dev_round3/{summary.json, REPORT_OPTION_B_DEV.md}` to exist and match!).

---

## 2. MANDATORY REGRESSION TESTS & VERIFICATION

Add explicit regression tests to `tests/test_kriging_green_certificates.py` reproducing EVERY SINGLE Round 2 `6 Pro` counterexample:
1. **`test_r2_01_oracle_exact_passive_normalization_and_e2_1step`**:
   - Exact 3-state `[0, 0.9, 0.1]`, `q = float64(0.035)`, `s0=0, G={1,2}`: assert BOTH `certify_true_policy_value_interval` and `certify_true_optimal_value_interval` enclose exact `0.035` (`[lo, hi]` contains `0.035`), `_upper_check(J_iv, nextafter(0.035, -inf)) == "VIOLATION"`, and `_lower_check(0.035, V_iv) == "PASS"`!
   - Exact E2 map `5000, gn=38, s0=0, G={1..12}`, 1-step deterministic policy to `1`: assert `certify_true_policy_value_interval` encloses exact `q_0 - log(p_01 / S_0) = 1.2274840818799280203587...` strictly ABOVE `float.fromhex("0x1.3a3c659408edbp+0")` -> `_upper_check == "VIOLATION"`!
2. **`test_r2_01_exact_dyadic_categorical_sampler_preserves_2_minus_54_support`**:
   - Test `_build_exact_categorical_table` + `_sample_exact_categorical_index` on exact-sum-1 row `(0.5, 2**-54, 0.5 - 2**-54)`: assert exact integer cumulative weights give `W_1 / S == Fraction(1, 2**54)`, AND using a deterministic fake RNG returning `u = 0.5` followed by bits `< 2^52` vs `>= 2^52`, verify bin 1 IS sampled with exact probability `1/2` given `u = 0.5` (hence unconditional probability `2^-54`, NOT `0`!)!
3. **`test_r2_05_exact_dyadic_bounded_cost_sensor_unbiased_at_2_minus_60` + `test_r2_05_post_seal_transition_witness`**:
   - Test `sample_exact_unbiased_bounded_cost(2**-60, 0.0, 1.0, 0.5, fake_rng)` verifying exact probability `2^-60` (NOT `2^-53`!) and exact rational expectation `== 2^-60`!
   - Test `verify_finite_feature_transition_contract` passes on E2 dev seed `5000` (`B_theta = 1.3, eps_logit_inf = 0.028`) with `whitened_norm_hi <= 1.3` and `max_abs_logit_residual_hi <= 0.028`!
4. **`test_r2_02_verifier_catches_pre_seal_shared_lower_mismatch_and_primary_replay_drift`**:
   - Reproduce `6 Pro`'s exact 2-map synthetic negative control: degrade `regime_0_tabular_multistep_known` Coarse lower bound pre-seal (both Coarse-only mismatch AND degrading BOTH Full & Coarse identically to `0.1` so they agree with each other yet disagree with the public algorithm!). Assert `verify_option_b_confirmation` catches BOTH and returns `FAIL` with `integrity_errors > 0`!
5. **`test_r2_03_unreachable_row_admissibility_paired_test`**:
   - Paired test: (a) `s0=0, G={1}`, true `0->1, 1->1, 2->2`, policy `0->1, 2->0`, `q=1, lam=1, phi=0`: assert `certify_true_policy_value_interval` returns tight `[1.0, 1.0]` (NOT `(inf, inf)`) and verifier passes! (b) Change row `0` to `[0, 0.5, 0.5]` so `2->0` becomes reachable: assert `certify_true_policy_value_interval` returns `(inf, inf)` and verifier marks `VIOLATION`!
6. **`test_r2_04_triple_sha_gate_binding_and_external_digests_and_seed_hygiene`**:
   - Assert `_check_confirmation_gate` REJECTS mismatched `head_sha="deadbeef"*5`, REJECTS dirty worktree, and ACCEPTS exact triple-SHA match on clean worktree + writes `confirmation_gate_receipt.json`!
   - Assert `verify_option_b_confirmation` rejects wrong `--expected-protocol-sha256` or `--expected-sealed-manifest-sha256`!
   - Assert `entropy_hex` rejects non-hex and normalizes case cleanly, and modular seed derivation uses full `[0, 2**31 - 1000)` range without 23-bit bitmask collapse!

Run BEFORE finishing:
1. `python3 -B -m pytest -q -W error tests/test_kriging_green_certificates.py` (100% pass, 0 warnings!)
2. `python3 -B quotient_phase2/reproduce/run.py check` (100% pass, frozen paths untouched!)
3. Write concise summary to `workflow/03_diagnosis/batch_003_option_b_exact_kernel_and_verifier_hardening/01b_round3_fix_report.md`.
   (Do NOT run full multi-minute `run_option_b_dev_benchmark.py` yet — Neon will launch it right after reviewing your diff!)
