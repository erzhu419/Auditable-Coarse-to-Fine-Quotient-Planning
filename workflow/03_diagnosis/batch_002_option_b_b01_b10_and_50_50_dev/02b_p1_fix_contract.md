# Round 2b Surgical Fix Contract — Close All 6 P1 + 1 P2 Findings From `02_codex_audit.md`

> **Issuing Authority**: Gemini Neon (Coordinator / Hub)
> **Executor**: Codex (`gpt-6.2-sol`, `xhigh`, `workspace-write`)
> **Base Commit**: `0975c58408bc7bb61e5b9f2b184279f7d6ab6a6a` (`feat/green-kriging-control-1a`)
> **Audit Source**: `workflow/03_diagnosis/batch_002_option_b_b01_b10_and_50_50_dev/02_codex_audit.md`

---

## 0. STRICT SCOPE

1. **Allowed Writable Files ONLY**:
   - `learned_portal_phase3/kriging_green_certificates/kriging_transition_certificate.py`
   - `learned_portal_phase3/kriging_green_certificates/kriging_cost_certificate.py`
   - `learned_portal_phase3/kriging_green_certificates/multistep_certificates_and_spql.py`
   - `learned_portal_phase3/kriging_green_certificates/run_option_b_confirmation.py` (ONLY if needed for verifier/proposal-count parity)
   - `learned_portal_phase3/kriging_green_certificates/verify_option_b_confirmation.py`
   - `tests/test_kriging_green_certificates.py`
   - Report: `workflow/03_diagnosis/batch_002_option_b_b01_b10_and_50_50_dev/02b_p1_fix_report.md`
2. **STRICTLY FORBIDDEN**:
   - DO NOT touch any frozen files (`green_response/*`, `quotient_phase2/*`, top-level `learned_portal_phase3/*.py`, `learned_portal_phase3/row_confidence_study/*`, `retained_evidence/*`).
   - DO NOT run any real E2 confirmation seeds!

---

## 1. EXACT 7 FIXES TO IMPLEMENT

1. **Fix 1 (`B-02` P1 — `kriging_transition_certificate.py:443, 702, 1069`)**:
   - Guard extreme prior scales (`1e100`, `1e154`) and extreme logits (`-800`, `-1e4`) in:
     - Newton solve (`line ~443`: catch `la.LinAlgWarning` / ill-conditioned solves cleanly via `warnings.catch_warnings()` or explicit condition/finiteness guard, falling back safely without emitting `LinAlgWarning` under `-W error`),
     - Projection (`line ~702`: guard radius-curvature product overflow under `np.errstate(over="ignore", invalid="ignore")` and mark unverified if non-finite),
     - Prior-scaled Hessian (`line ~1069`: guard `prior_sigma0` / `H_prior` overflow under `np.errstate` + finiteness checks).
   - Whenever any enclosure in transition certificate construction is non-finite or unverified, cleanly fall back to the existing valid tabular fallback (zero warnings under `-W error`!).

2. **Fix 2 (`B-03` P1 — `multistep_certificates_and_spql.py:1817`)**:
   - Where `V[ext_r]` updates from `z_full[ext_r]` (`np.where(z_full[ext_r] > 1e-300, -lam * np.log(...), V[ext_r])`), evaluate `np.log` ONLY on the masked positive entries (`pos = z_full[ext_r] > 1e-300`; compute `np.log(np.minimum(z_full[ext_r][pos], 1.0))` only on `pos`) so zero desirability NEVER triggers `RuntimeWarning: divide by zero encountered in log` under `-W error`! Check the entire file for any similar eager `np.where(..., np.log(...), ...)` pattern!

3. **Fix 3 (`B-04` P1 — `kriging_cost_certificate.py:628`)**:
   - In the GoF patch test, compare `abs(s_obs - s_pred) > thresh_tot` directly (instead of dividing by `max(thresh_tot, 1e-300)`, which failed at `q_max = 1e-305`!).
   - Compute the diagnostic ratio in a scale-invariant way: if `thresh_tot > 0.0`, scale both `abs(s_obs - s_pred)` and `thresh_tot` by `s = max(abs(s_obs - s_pred), thresh_tot)` before dividing (`(abs(s_obs - s_pred)/s) / (thresh_tot/s)`), and if `thresh_tot == 0.0`, set ratio `inf` whenever `abs(s_obs - s_pred) > 0.0` (else `0.0`)! Also check `w_ball_ratio` (`line ~435` / nearby) for the same `max(allow_vt, 1e-300)` pattern and fix it symmetrically!

4. **Fix 4 (`B-09` P1a — `multistep_certificates_and_spql.py:2689`)**:
   - Make `precomputed_lower` tamper-proof against a caller forging `cache_key_sha256` on a mismatched dict:
     - Store an internal planner-owned immutable record `self._lower_cache[cache_key_sha256] = MappingProxyType(...)` (or immutable tuple/copy of `(L, L_direct, L_row, lower_bound_ms, status, ...)`) inside `certify_lower_bounds_pair`!
     - When `precomputed_lower` is passed to `solve_coarse_spql_policy` or `solve_full_resolution_policy`, validate BOTH that `precomputed_lower.get("cache_key_sha256") == expected_key` AND that `expected_key in self._lower_cache` AND that ALL cached numeric fields (`L`, `L_direct`, `L_row`, `status`, `lower_bound_ms`) exactly match `self._lower_cache[expected_key]` (raising `ValueError("precomputed_lower cache key mismatch...")` on any mismatch or unissued/tampered dict)!

5. **Fix 5 (`B-09` P1b — `multistep_certificates_and_spql.py:1143` + `verify_option_b_confirmation.py:285`)**:
   - In the large-system high-precision oracle preconditioner (`multistep_certificates_and_spql.py:1143`), assemble the diagonal `(I - P_rr)_ii` directly from exact exit mass `sum_{j != i} P_ij` (i.e., `off_diag_sum + goal_mass`) instead of `1.0 - P_ii`, avoiding float64 cancellation when `P_ii = 1 - 2^-60` rounds to `1.0`!
   - In `verify_option_b_confirmation.py:285`, if a policy IS confirmed valid (admissible support `supp(Pi) <= supp(P_true)` and proper/finite-hitting-time check did NOT prove improperness) yet the high-precision interval oracle still returns an unresolved infinite enclosure `(-inf, +inf)`, classify its inequality checks as **`UNDECIDED`** (which still blocks `PASS`, as required by protocol!) rather than a generic integrity error!

6. **Fix 6 (`B-10` P1 — `multistep_certificates_and_spql.py:2186` + `verify_option_b_confirmation.py:182`)**:
   - Share the explicit `improvement_rounds` budget across `cand_tables` (`[kg_row_table, tabular_table]`) using round-robin / shared counter so total evaluated proposals is ALWAYS strictly `<= int(improvement_rounds)` (budget `1` -> at most `1` proposal total; budget `2` -> at most `2` proposals total, 1 on `kg_row_table` + 1 on `tabular_table` when both are active!).
   - In `verify_option_b_confirmation.py:182`, verify BOTH `effective_improvement_rounds` AND `improvement_proposals_evaluated <= effective_improvement_rounds`!

7. **Fix 7 (P2 — `verify_option_b_confirmation.py:335`)**:
   - Eliminate the TOCTOU receipt race: read the receipt file bytes ONCE (`raw = path.read_bytes()`), hash `raw` (`hashlib.sha256(raw).hexdigest()`), and parse `json.loads(raw.decode("utf-8"))` from those exact same in-memory bytes! Do the same for `protocol.json` and `sealed_manifest.json`!

---

## 2. MANDATORY REGRESSION TESTS & VERIFICATION

Add explicit regression tests to `tests/test_kriging_green_certificates.py` reproducing ALL 7 findings verbatim:
1. `B-02` P1: 3-state `self_base_logit=-800` with `prior_sigma0=1e100`, `1e154`, and `-1e4` under `-W error` (zero warnings, safe fallback / enclosed bounds).
2. `B-03` P1: 4-state zero-desirability proposal (`support {0,1,3},{1,2},{2,3},{3}`, `kl_radii=6`, `q_lo=0.2`, `q_min=0.1`, `lam=1`) under `-W error` (zero warnings, `L <= V*`).
3. `B-04` P1: 1-state `q_max=1e-305`, `10,000` obs at `q_max`, zero features, `B_q=0`, KT disabled -> GoF rejects identically at `1e-295` and `1e-305`!
4. `B-09` P1a: Forging `cache_key_sha256` on a cached `phi_goal=1` result to match `phi_goal=0` raises `ValueError` in BOTH `solve_coarse_spql_policy` and `solve_full_resolution_policy`!
5. `B-09` P1b: 65-state proper policy with first row weights `[1, 2^-60]` + deterministic chain to goal -> `certify_true_policy_value_interval` returns a finite tight interval containing exact truth (NOT `(-inf, +inf)`!), AND verifier classifies an unresolved valid `(-inf, +inf)` oracle interval as `UNDECIDED`!
6. `B-10` P1: 2-state Track 2A planner with explicit budgets `1` and `2` evaluates `<= 1` and `<= 2` proposals total (NOT `2` and `4`!), and verifier rejects `improvement_proposals_evaluated > effective_improvement_rounds`!
7. P2 TOCTOU: Verify receipt hashing and JSON parsing read the exact same byte buffer once.

Run BEFORE finishing:
1. `python3 -B -m pytest -q -W error tests/test_kriging_green_certificates.py` (100% pass, 0 warnings!)
2. `python3 -B quotient_phase2/reproduce/run.py check` (100% pass, frozen paths untouched!)
3. Write concise summary to `workflow/03_diagnosis/batch_002_option_b_b01_b10_and_50_50_dev/02b_p1_fix_report.md`.
