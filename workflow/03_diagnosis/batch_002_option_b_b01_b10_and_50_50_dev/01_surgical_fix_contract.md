# Round 2 Surgical Fix Contract — Option B (`B-01..B-07, B-09, B-10`)

> **Issuing Authority**: Gemini Neon (Coordinator / Hub)
> **Executor**: Codex (`gpt-6.2-sol`, `xhigh`, `workspace-write`)
> **Base Commit**: `7ecd1992392a1d11f006100de310a357f7ecef46` (`feat/green-kriging-control-1a`)
> **Batch Dir**: `workflow/03_diagnosis/batch_002_option_b_b01_b10_and_50_50_dev/`
> **Source Audit**: `workflow/03_diagnosis/batch_001_kriging_green_option_b_foundation/03_web_diagnosis.md` & `attachments/Option_B_E2_Audit_7ecd199_ZH.md`

---

## 0. STRICT SCOPE & HARD GUARDRAILS (MUST OBEY)

1. **Allowed Writable Files ONLY**:
   - `learned_portal_phase3/kriging_green_certificates/__init__.py`
   - `learned_portal_phase3/kriging_green_certificates/basis_and_priors.py`
   - `learned_portal_phase3/kriging_green_certificates/kriging_cost_certificate.py`
   - `learned_portal_phase3/kriging_green_certificates/kriging_transition_certificate.py`
   - `learned_portal_phase3/kriging_green_certificates/multistep_certificates_and_spql.py`
   - `learned_portal_phase3/kriging_green_certificates/run_option_b_dev_benchmark.py`
   - `learned_portal_phase3/kriging_green_certificates/README.md`
   - `tests/test_kriging_green_certificates.py`
   - Report output: `workflow/03_diagnosis/batch_002_option_b_b01_b10_and_50_50_dev/01b_codex_fix_report.md`
2. **STRICTLY FORBIDDEN**:
   - DO NOT touch ANY frozen module (`green_response/*`, `quotient_phase2/*`, top-level `learned_portal_phase3/*.py`, `learned_portal_phase3/row_confidence_study/*`, `retained_evidence/*`, or unrelated dirty files).
   - DO NOT run any E2 holdout/confirmation maps or touch confirmation seeds. (Holdout confirmation is gated behind Round 2 Dual Sign-Off + `loop_controller.py check-pre-experiment`.)
   - DO NOT alter the core Option B architecture (Böhning–Ville Bayes-Mixture supermartingale, Prefix-Frozen Conditional-IIA, occupancy-coupled `U_global`, $z$-space supersolution lower bound, min-$U$ selection).
   - DO NOT invent new unapproved scope cuts or break backwards compatibility for existing callers except where explicitly specified to close P0 soundness bugs (`B-01..B-06, B-09`).

---

## 1. EXACT DEFECTS TO FIX (`B-01..B-07, B-09, B-10`)

### `B-01` (P0 — `basis_and_priors.py:build_local_radius_support_csr` + callers)
- **Bug**: `cKDTree.query_pairs(r=float(r_max))` drops mathematically valid boundary edges (`||x_i - x_j||_2 <= r_max`) due to floating-point rounding. On `coords = [0, x/2, x]` with `x = (0.8479130511848841, 0.5280743274752192, 0.046700773997172554)` and `r_max = 1.0`, exact `||x||^2 - 1 = -1.0487449747e-17 < 0`, yet `cKDTree` omits edge `0 -> 2`, causing Track 2B to emit `L = 2.0 > V* = 1.05` even on a real 20/80 split passing GoF.
- **Required Fix**:
  1. Construct a **provably conservative candidate superset** before distance filtering:
     - First validate finite `X` and `r_max >= 0.0`.
     - Guard extreme scales / overflow (`max_abs_x` or `r_max`): if `r_max == 0.0`, keep only exact-equal coordinates (`i == j` plus exact duplicates); otherwise compute a conservative inflated screening radius `r_screen` that provably exceeds `r_max` plus worst-case KD-tree floating-point distance error (e.g., scaled relative to `r_max` and `max_abs_x` coordinate cancellation error, guarding `inf` overflow; if `r_screen` overflows or is non-finite, fall back cleanly or signal unverifiable).
     - Query `cKDTree.query_pairs(r=r_screen)` (or brute-force if `N <= 128` or if KD-tree screening cannot be certified finite) to get candidate pairs `(i, j)`.
     - Even better: check whether KD-tree itself could miss pairs due to coordinate magnitude cancellation when `max_abs_x >> r_max` (shift coordinates by median / per-axis origin or scale by `scale = max(1.0, max_abs_x, r_max)` before KD-tree, with certified screen margin `r_screen_scaled = r_max_scaled * (1 + 1e-6) + 1e-12 * sqrt(d)` — and if `r_max / max_abs_x < 1e-12`, use exact coordinate sorting / brute-force / fallback!).
  2. For every candidate pair `(i, j)`, compute a **certified lower bound** `dist_sq_lo` on exact squared Euclidean distance `||x_i - x_j||_2^2` and a **certified upper bound** `r_sq_hi` on exact `r_max^2` (using scaled arithmetic so squares never underflow/overflow).
     - Fast-accept if `dist_sq_hi <= r_sq_lo`; fast-reject ONLY if `dist_sq_lo > r_sq_hi` strictly.
     - For ALL boundary-uncertain pairs (`dist_sq_lo <= r_sq_hi < dist_sq_hi`), evaluate **exact rational comparison** using `fractions.Fraction(float(a))` (`sum((Fraction(x_i[k]) - Fraction(x_j[k]))**2) <= Fraction(r_max)**2`)! That guarantees **zero false negatives AND zero spurious extras** on arbitrary binary64 coordinates at negligible runtime cost!
  3. If support screening cannot be certified (e.g., non-finite intermediates or extreme unscreenable scale), raise/flag cleanly so the planner marks `invalid_support_detected = True` and falls back to the valid 1-step tabular lower bound.

### `B-02` (P0 — `multistep_certificates_and_spql.py:evaluate_global_coupled_policy_upper_bound`)
- **Bug**: `U_global` filters Böhning curvature support using `act_sup = p_ref_e > 0.0`, dropping mathematically legal softmax edges whose nominal probability `p_ref_e` underflowed to `0.0` in float64 (e.g., 2-state `self_base_logit = -800, theta* = 800, prior_std = 400`, inside prior ball and fitted ellipsoid, gave `U = 0.1000000014 < J = 0.7931471806`, while `U_row = 7.76544`). Also `p_ref_rel_err` clamped `2.0 * row_l_err + 4*u` at `1.0` (`np.minimum(..., 1.0)`), and `P_ref_sub` from CSR could omit underflowed edges.
- **Required Fix**:
  1. Compute nominal softmax log-probabilities `log_p_ref` directly in log-space on **all edges of `trans_cert.model_support_csr` (`M_csr`)** for every coupled row (`l_hat_r = base_logits + Phi_r @ theta_hat`, subtract row-wise `l_max_r`, compute `logsumexp` stably with certified outward error bounds), NEVER dropping edges where `exp(log_p_ref)` underflows to `0.0`.
  2. Enforce strict row-level mass/log-probability enclosures:
     - For any coupled row where `l_hat_r`, `row_l_err`, `log_p_ref`, or `p_ref_e` has non-finite values, or where `2.0 * row_l_err + 4.0 * U_MACH_F64 >= 0.5` (removing the unsafe `np.minimum(..., 1.0)` clamp!), or where nominal probability mass cannot be enclosed accurately, drop that row from `coupled_mask` (if `kl_tab_r` is finite) or immediately return valid `u_row` (`U_global = inf`)!
     - Use log-space `log_p_ref` with certified lower enclosure for `nom_kl_hi` (so even extreme nominal probabilities work safely without `log(0)` warnings or errors under `-W error`!).
  3. **Böhning curvature (`S_bohn`)**: Compute over the **ENTIRE mathematical model support `M_csr`** of all active coupled rows (`act_sup = coupled_mask[r_ids_sub]`, with true support degree `deg_s_f`), NEVER `p_ref_e > 0.0`!
  4. **Self-concordant curvature (`S_sc`)**: Compute `p_ref_hi_e` including an exact positive upper enclosure even when `p_ref_e == 0.0` (e.g., `exp(min(0.0, log_p_ref_hi))` or `+ np.finfo(float).tiny` when `log_p_ref_hi > -745`), OR if any coupled row has any underflowed edge (`p_ref_e == 0.0`) or non-finite `psi_up_r` / `S_sc`, set `lmax_sc = inf` so `min(lmax_sc, lmax_bohn)` safely uses the full-support `S_bohn` bound!
  5. Guard ALL intermediates in `evaluate_global_coupled_policy_upper_bound` (and `min(u_row, u_global)`): if `u_global` or any constituent term is non-finite or `NaN` or negative where nonnegative is required, return valid `u_row` cleanly with ZERO RuntimeWarnings even under `pytest -W error`!
  6. Also inspect `kriging_transition_certificate.py` (where `kg_row_table` / `p_hat` / `P_lo` / `P_hi` are built) to verify no similar `p_ref > 0` underflow bug leaks into `kg_row_table` or `P_lo_int_csr` / `P_hi_int_csr` under extreme logits!

### `B-03` (P0 — `multistep_certificates_and_spql.py:certify_multistep_lower_bound`)
- **Bug**: When `obs_row_kl_table is not None` (unknown-support Row-KL table) and caller omits optional `rho_unobs_hi` (`None`), line 1309 sets `rho_r = np.zeros(n_ext)`, illegally asserting zero unobserved probability mass (`L = 2.0 > V* = 1.379885` on 3-state ordinary-scale counterexample).
- **Required Fix**:
  1. When `rho_unobs_hi is None`:
     - If `obs_row_kl_table is not None` and `not bool(getattr(obs_row_kl_table, "known_observed_support", False))`: default `rho_r = np.ones(n_ext, dtype=float)` (worst-case unobserved mass cap `1.0`, matching `6 Pro`'s safe `L = 1.264674` on the 3-state counterexample!).
     - Even if `known_observed_support` is `True`, verify that `S_ext` has NO edges outside `T_obs_ext` before allowing `rho_r = 0.0` (if any edge in `S_ext` is unobserved, set `rho_r = 1.0` for that row or fail closed!).
  2. When `rho_unobs_hi` IS provided, validate shape `(N,)`, finiteness, and `0.0 <= rho_unobs_hi <= 1.0` (reject invalid values with `ValueError`).

### `B-04` (P0 — `kriging_cost_certificate.py` AND `_coupled_cost_functional_hi` in `multistep_certificates_and_spql.py`)
- **Bug**: Unscaled Euclidean norms (`np.linalg.norm(...)`) and unscaled squaring (`Z * Z`, `abs_K_hi * abs_K_hi`, `eps_vis * eps_vis`, `Psi * Psi`, etc.) underflow to `0.0` at tiny legal feature scales (1-state `q* = 5.4e-200`, `range = [0, 1e-199]`, `Psi = 1e-200`, `B_q = 0.5`, 40 zero-noise samples -> `U_q = 5.0e-200 < q*`, while KT gave `7.94e-200` and GoF passed!).
- **Required Fix**:
  1. Implement clean, vectorized, **scaled outward-rounded** norm & weighted-norm helpers (e.g., `_scaled_col_l2_hi(M)`, `_scaled_row_l2_hi(M)`, `_scaled_weighted_l2_hi(M, w)`, `_scaled_frob_hi(M)`), where every vector/column is scaled by `s = max(|v|)` BEFORE squaring (`0` if `s == 0`, else `s * sqrt(sum((v/s)^2))` with rigorous `nextafter` / `(1 + (k + 4)*u)` outward rounding and subnormal guard — NEVER squaring raw values before scaling!).
  2. Apply scaled outward-rounded norms everywhere in:
     - `compute_kriging_cost_bounds` (pointwise path: `G_hat` Frobenius error, `bias_norm_hi`, `z_norm_hi` -> `lam_reg * z_norm_hi^2` or direct `hypot(sqrt(lam)*z_norm, data_norm)`, `lev_hi`, `l2_trunc_vis_hi`, `term_rkhs_hi`, `term_noise_hi`, `term_trunc_hi`, AND GoF checks `w_ball_ratio` / patch residuals / KT tube!).
     - Notice a critical detail on `quad_tot_hi = lam * ||z||^2 + sum n_j |K_{ij}|^2`: if `z ~ 1e-200`, even `z_norm_hi ** 2` underflows to `0.0`! Instead compute `lev_hi = sqrt(lam * ||z||^2 + sum n_j |K_{ij}|^2)` using **scaled** hypotenuse: `s = max(sqrt(lam) * z_norm_hi, max_j(sqrt(n_j) * |K_{ij}|))`, then `lev_hi = s * sqrt((sqrt(lam)*z_norm_hi / s)^2 + sum((sqrt(n_j)*|K_{ij}| / s)^2))` with outward rounding! Zero underflow all the way down to `1e-300`!
     - `_coupled_cost_functional_hi` in `multistep_certificates_and_spql.py` (occupancy-weighted cost path: bias norm, leverage norm, truncation L2 norm, rounding errors — ALL scaled and outward-rounded!).
     - Also check `G_hat = w_Psi_vis.T @ w_Psi_vis` and `V_hat = lam_reg * I + G_hat`: when `Psi ~ 1e-200`, `G_hat` underflows to `0` while exact `||G_hat z - psi||_2` still has `||psi||_2 = 1e-200`, so `bias_norm_hi` MUST properly preserve `||Psi||_2 = 1e-200` AND enclose any underflow in `G_hat` (`G_hat_underflow_pad` if `max(|w_Psi_vis|) > 0` and squares underflow)!
  3. If any intermediate in the Kriging cost path is non-finite or unverifiable (overflow/NaN/Cholesky failure without valid enclosure), immediately fall back cleanly to tabular KT (if intersected) or `[q_min, q_max]`, emitting zero warnings under `-W error`.

### `B-05` & `B-06` (P0 Theory Attribution & P1 Hyperparameter/GoF Hygiene)
- **Bug (`B-05`)**: On binary64 E2 dev maps (`5000..5003`), exact-Gram RBF RKHS norm lower bounds are `2.537, 5.459, 1.535, 1.473 > B_q = 0.50` (and E1 `0.77–0.90 > 0.68`) due to floating-point rounding amplification in near-singular exact Gram matrices — EVEN THOUGH the ideal real E2 Gaussian field analytically has RKHS norm `<= 0.491122`, and on the actual stored Nyström basis `Psi`, there exists `w` with `||w||_2 < 0.438 <= 0.50` and max pointwise residual `< 8.6%` of `B_q * tau_i` (E1: `||w||_2 < 0.619 <= 0.68`, `< 6.4%`).
- **Bug (`B-06`)**: `KrigingGreenSPQLPlanner.__init__` had default `B_theta: float = 2.0`, then silently replaced `B_theta == 2.0` with `1.4` (2D) or `1.3` (3D) — silently ignoring an explicit caller passing `B_theta=2.0`! Also GoF was worded too strongly (it cannot detect misspecification on unvisited states), and `B1` active-row residual assumption `0.032` wasn't explicitly logged.
- **Required Fix**:
  1. **Finite-Feature Existence Contract (`B-05`)**:
     - Update docstrings in `kriging_cost_certificate.py`, `multistep_certificates_and_spql.py`, and `README.md` to state the **Finite-Feature Existence Condition** as the primary hypothesis of the cost certificate theorem:
       `exists w in R^p : ||w||_2 <= B_q  and  |q*(i) - q_mid - Psi_i^T w| <= B_q * tau_i + eps_trunc_q  for all i`
       explicitly stating that full-RKHS norm `||q* - q_mid||_{H_K} <= B_q` is a *sufficient* condition (via Nyström Cauchy–Schwarz tail `tau_i`), and explaining the binary64 generator rounding phenomenon (ideal real E2 `<= 0.491122`, actual binary64 finite-feature witness `||w||_2 < 0.438`, max residual `< 8.6%` of `B_q * tau_i`).
     - Add an explicit post-seal verifier helper `verify_finite_feature_cost_contract(q_true, q_mid, Psi, nystrom_tail_sd, B_q, eps_trunc_q=0.0)` in `kriging_cost_certificate.py` (exported in `__init__.py`; strictly for post-seal verification ONLY, never called during planning!) that computes an explicit witness `w` (e.g., ridge/minimum-norm fit on `(Psi, q_true - q_mid)` projected into the `B_q`-ball if needed) and checks with outward dot-product rounding that `||w||_2 <= B_q` and `max_i (|q*_i - q_mid - Psi_i^T w| + dot_err_i) <= B_q * tau_i + eps_trunc_q`, returning a structured dict (`passed`, `w_norm_hi`, `B_q`, `max_abs_residual_hi`, `max_tail_ratio`, `worst_state`).
  2. **Explicit `None` Defaults & Active Config Logging (`B-06`)**:
     - Change `B_theta: Optional[float] = None` (and similarly keep `B_q: Optional[float] = None`, `eps_trunc_q: Optional[float] = None`, `eps_logit_inf: Optional[float] = None`, `n_cost_basis: Optional[int] = None`, `cost_lengthscale: Optional[float] = None`, `trans_lengthscale: Optional[float] = None`).
     - Resolve defaults ONLY when the argument is `None`! If a caller explicitly passes `B_theta=2.0`, preserve `2.0` verbatim!
     - Store `self.effective_config: dict` on `KrigingGreenSPQLPlanner` recording every effective resolved hyperparameter (including `regime`, `dim`, `B_q`, `eps_trunc_q`, `cost_kernel_kind`, `cost_lengthscale`, `n_cost_basis`, `B_theta`, `eps_logit_inf`, `trans_kernel_kind`, `trans_lengthscale`, `n_drift_landmarks`, `n_self_landmarks`, `self_base_logit`, `prior_sigma0`, `r_max`, `delta`, `eps_tol`, `max_degree_bound`, `enable_gof_gate`, `b1_eps_logit_inf` if applicable, and `prefix_frac` when `split_dataset` is given) plus `self.config_sha256: str`.
     - Update `README.md` & docstrings to state clearly that GoF is a **falsifiable misspecification detector** (cannot certify unvisited states), and explicitly state `B1`'s active-row residual assumption (`0.032`).

### `B-09` & `B-10` (P1/P2 Cache Binding, Sealing/Interval Verifier, Improvement Rounds & Timing Transparency)
- **Required Fix (`B-09`)**:
  1. In `KrigingGreenSPQLPlanner.certify_lower_bounds_pair(s0, goal_mask, phi_goal=0.0, include_row_kl_bound=False)`: compute a deterministic `cache_key_sha256` from `(self.config_sha256, self.dataset_sha256, int(s0), goal_mask_sha256, repr(float(phi_goal)), bool(include_row_kl_bound))` and include `"cache_key_sha256"` and `"lower_bound_ms"` in the returned dict.
  2. In `solve_coarse_spql_policy` and `solve_full_resolution_policy`: when `precomputed_lower is not None`, verify `precomputed_lower.get("cache_key_sha256") == expected_key` (raising `ValueError("precomputed_lower cache key mismatch...")` if missing or mismatched!).
  3. Add clean serialization/deserialization helpers (`serialize_policy_csr`, `deserialize_policy_csr`) AND rigorous numerical value enclosure helpers (`certify_true_policy_value_interval(env, Pi_ext_csr, goal_mask, phi_goal, s0)` and `certify_true_optimal_value_interval(env, goal_mask, phi_goal, s0)`) in `multistep_certificates_and_spql.py` (exported in `__init__.py`).
     - Specifically:
       - `certify_true_policy_value_interval`: checks exact support `supp(Pi) <= supp(P_true)`, properness / spectral contraction (`kappa_lo > 0` on reachable set via `t_hat`), computes true step cost `c_true(i) = q_true(i) + lam * D_KL(Pi_i || P*_i)` with outward-rounded `[c_lo, c_hi]`, solves `(I - Pi_rr) J = c_true`, bounds forward residual `r = (I - Pi_rr) J_hat - c` using `||r||_inf * ||t_hat||_inf / kappa_lo` (just like Higham certificate!) to return provable `[J_lo, J_hi]` (with `mpmath` high-precision fallback if float64 enclosure is too wide or close to a certificate endpoint!).
       - `certify_true_optimal_value_interval`: computes true optimal desirability `z*` / value `V*` and certifies `[V_star_lo, V_star_hi]` via exact $z$-space Bellman residual contraction (`M_true = diag(exp(-q_true/lam)) @ P_true`, contraction factor `<= exp(-q_min/lam) < 1`), returning provable `[V_star_lo, V_star_hi]` (with `mpmath` fallback if needed!).
- **Required Fix (`B-10`)**:
  1. In `solve_full_resolution_policy`: change `improvement_rounds: Optional[int] = None`. When `None`, use `1 if self.N >= 5000 else 2`; when caller explicitly passes an integer (e.g., `improvement_rounds=2`), ALWAYS execute that exact number of rounds (no silent override!). Log `"effective_improvement_rounds"` in the returned dict. Similarly log `"effective_polish_rounds"` in `solve_coarse_spql_policy`.
  2. Log **separate, un-conflated timing fields** in both `solve_coarse_spql_policy` and `solve_full_resolution_policy`:
     - `lower_bound_ms` (from `lo_info["lower_bound_ms"]`),
     - `policy_solve_ms` (pure policy synthesis + upper-bound certification excluding shared lower bound),
     - `single_query_ms = lower_bound_ms + policy_solve_ms` (independent single-query latency),
     - `query_ms` (keep field for compatibility, explicitly documented in benchmark alongside `single_query_ms`, `lower_bound_ms`, `policy_solve_ms`, and `amortized_query_ms = policy_solve_ms + 0.5 * lower_bound_ms`).
  3. Record per-candidate `U_global` breakdown components (`q_global_hi`, `nom_kl_hi`, `term1_kl_hi`, `term2_kl_hi`, `mis_kl_hi`, `unobs_kl_hi`, `sum_nu`, `U_tabular_row`, `U_struct_row`) inside `info_row` and `info_map` and surface them in the returned query dict so both Full and Coarse MAP/row flips are 100% attributable!

### `B-07` (P1 — `run_option_b_dev_benchmark.py` Matched-Information Comparators, Same-Policy Attribution & 4-Map E2 `50/50` vs `20/80` Dev Ablation)
Upgrade `run_option_b_dev_benchmark.py` (strictly keeping dev-only seeds `2000..2003`, `5000..5003`, `9100`, ZERO confirmation seeds!) to include:
1. **Matched-Information Comparators in Main Panels**:
   - `regime_0_tabular_multistep_known` (receives `known_support_csr = sup_true`, `coords = None` — exact matched-info baseline for `Track 2A` & `B1`);
   - `regime_0_tabular_multistep_radius` (receives `coords = env.coords`, `known_support_csr = None`, `r_max = 1.05 * h_grid` — exact matched-info baseline for `Track 2B`!).
   - Keep `regime_b1_graph_green`, `regime_b2_track2a`, `regime_b2_track2b`.
2. **Same-Policy Attribution (for `Track 2A` & `Track 2B` deployed policies)**:
   - On every task, evaluate the EXACT deployed policy `Pi_ext_csr` under:
     - `U_tabular_row` (pure tabular Row-KL+CP upper bound on the exact same policy `Pi_ext_csr` using `pl.tabular_table`),
     - `U_struct_row` (structural per-row upper bound on the exact same policy `Pi_ext_csr` — i.e., `info["U_row"]` for the selected candidate),
     - `U_global_coupled` (`info["U_global"]` for the selected candidate),
   - And record `L_1step_tabular` (1-step tabular lower bound from `SPQLPlanner` / `q_lo` or `pl_tab`), `L_tab_multistep` (matched tabular multi-step `L`), `L_direct`, `L_row`, `L`!
   - Also record full candidate breakdown (`row_cand` and `map_cand` `U_global` components) and separate timings (`offline_init_ms`, `lower_bound_ms`, `policy_solve_ms`, `single_query_ms`, `amortized_query_ms`), plus `effective_config` and post-seal `verify_finite_feature_cost_contract` diagnostics (clearly labeled post-seal verification ONLY!).
3. **4-Map (`5000..5003`, `96`-task) E2 Paired Dev Ablation: `50/50` vs `20/80` Track 2B**:
   - Add a dedicated section `e2_prefix_split_ablation_50_50` in `run_option_b_dev_benchmark.py` comparing `prefix_frac = 0.20` vs `prefix_frac = 0.50` on the exact same 4 E2 dev maps (`5000..5003`), exact same `460k` passive logs, exact same `24` tasks/map (`96` tasks total), alongside `regime_0_tabular_multistep_radius` (matched info) and `regime_0_tabular_multistep_known`!
   - Log per-map: `median_prefix_visits`, `effective_conditional_hits`, `suffix_escape_rate`, `mean_occupancy_unobs_kl_hi`, `Coarse` & `Full` mean `L, J, U, W`, fallback counts, and zero-slack violation counts.
   - Keep `1.50 * h_grid` radius ablation intact and updated to use the fixed `build_local_radius_support_csr`.
   - Use `ProcessPoolExecutor` cleanly across the 4 E2 seeds (keeping `enforce_single_thread_env(force=True)`) so the full dev benchmark finishes fast (~5–8 min on 8 cores).

---

## 2. MANDATORY TESTS & VERIFICATION BEFORE FINISHING

Add explicit regression tests to `tests/test_kriging_green_certificates.py`:
1. **`test_b01_radius_graph_boundary_counterexample`**: Exact 3-state `6 Pro` counterexample (`x = (0.8479130511848841, 0.5280743274752192, 0.046700773997172554)`, `coords = [0, x/2, x]`, `r_max = 1.0`, 10-step target sampling, real 20/80 split, `q = 1.05` in `[1.0, 1.1]`) — assert edge `(0, 2)` is present in `build_local_radius_support_csr`, and `L <= V* = 1.05`!
2. **`test_b02_u_global_extreme_underflow_counterexample`**: Exact 2-state `6 Pro` counterexample (`self_base_logit = -800`, `theta* = 800`, `prior_std = 400`, true `p = (0.5, 0.5)`, 1 observed transition to goal, deterministic policy to goal, `q = 0.1, lam = 1.0`, true `J = 0.1 + log(2) = 0.7931471806`) — assert `J <= U_global` and `J <= U_best` with ZERO warnings under `-W error`!
3. **`test_b03_multistep_lower_bound_missing_rho_unobs_counterexample`**: Exact 3-state `6 Pro` counterexample (`s -> a` 0.5, `s -> g` 0.5, `a -> g` 1.0, `q = lam = 1`, empirical row sees only `a`, Row-KL radius `1`, `V* = 1 - log((1 + e^-1)/2) = 1.3798854930`) — assert calling `certify_multistep_lower_bound` with `rho_unobs_hi=None` returns safe `L <= V*`!
4. **`test_b04_cost_certificate_tiny_scale_counterexample`**: Exact 1-state `6 Pro` counterexample (`40` zero-noise observations `q* = 5.4e-200`, `[0, 1e-199]`, `Psi = [[1e-200]]`, `B_q = 0.5`) — assert BOTH pointwise `q_lo <= q* <= q_hi` AND occupancy-weighted `_coupled_cost_functional_hi` cover `nu * q*` strictly (zero absolute tolerance!).
5. **`test_b05_finite_feature_cost_contract_verifier_on_dev_maps`**: Verify `verify_finite_feature_cost_contract` passes on E1 seed `2000` (`B_q = 0.68`) and E2 seed `5000` (`B_q = 0.50`) with `w_norm_hi < B_q` and `max_tail_ratio < 0.25`.
6. **`test_b06_explicit_b_theta_2_preserved_and_effective_config_logged`**: Assert passing `B_theta=2.0` to `KrigingGreenSPQLPlanner` keeps `trans_cert.B_theta == 2.0` and `planner.effective_config["B_theta"] == 2.0` (both 2D and 3D), whereas `B_theta=None` resolves to `1.4` (2D) / `1.3` (3D).
7. **`test_b09_precomputed_lower_cache_binding_and_interval_verifier`**: Assert passing a `precomputed_lower` from a different `s0`, `goal_mask`, or `planner` raises `ValueError`; assert `serialize_policy_csr` / `deserialize_policy_csr` round-trips exact SHA-256; assert `certify_true_policy_value_interval` and `certify_true_optimal_value_interval` produce provable `[V*_lo, V*_hi]` and `[J_lo, J_hi]` containing exact `mpmath` truth on a nontrivial graph!
8. **`test_b10_explicit_improvement_rounds_and_separate_timings`**: Assert `improvement_rounds=2` is honored and `effective_improvement_rounds`, `lower_bound_ms`, `policy_solve_ms`, `single_query_ms` are logged cleanly.

### Required Verification Commands
Run BOTH before finishing:
1. `python3 -B -m pytest -q -W error tests/test_kriging_green_certificates.py` (MUST pass 100% with 0 warnings!)
2. `python3 -B quotient_phase2/reproduce/run.py check` (MUST pass 100%, verifying all frozen hashes untouched!)
3. Write a concise summary of all edits, test outputs, and `git diff --stat` to `workflow/03_diagnosis/batch_002_option_b_b01_b10_and_50_50_dev/01b_codex_fix_report.md`.
   (Do NOT run the full multi-minute `run_option_b_dev_benchmark.py` yet — just verify `--help` / syntax / fast smoke test if desired; Neon will launch the full dev benchmark right after reviewing your diff!)
