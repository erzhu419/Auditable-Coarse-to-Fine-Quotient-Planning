# Neon Surgical Fix Contract — Option B Precision Defects (`R01..R09` & Finding 12 Wording)

> **Issuing Authority**: Gemini Neon (Coordinator / Hub)
> **Base Commit**: `d3fafda0eca263bec0bcd21c0270a6b8b5e5b3bb` (`feat/green-kriging-control-1a`)
> **Mode**: Scoped `workspace-write` surgical fix for localized precision defects ONLY.

## 1. Strict Allowed File Scope (HARD BAN Outside This List!)
You may ONLY edit:
- `learned_portal_phase3/kriging_green_certificates/__init__.py`
- `learned_portal_phase3/kriging_green_certificates/basis_and_priors.py`
- `learned_portal_phase3/kriging_green_certificates/kriging_cost_certificate.py`
- `learned_portal_phase3/kriging_green_certificates/kriging_transition_certificate.py`
- `learned_portal_phase3/kriging_green_certificates/multistep_certificates_and_spql.py`
- `learned_portal_phase3/kriging_green_certificates/run_option_b_dev_benchmark.py`
- `learned_portal_phase3/kriging_green_certificates/README.md`
- `tests/test_kriging_green_certificates.py`

**HARD BANS**:
- NEVER edit ANY file in `green_response/`, `quotient_phase2/`, top-level `learned_portal_phase3/*.py`, `learned_portal_phase3/row_confidence_study/`, existing `tests/` (other than `test_kriging_green_certificates.py`), or existing `retained_evidence/` directories.
- NEVER alter the core Option B research thesis, architecture (Abbasi-Yadkori Kriging cost + Ville Bayes-mixture transition + Prefix-Frozen Conditional-IIA Track 2B + Coupled `U_global` + Direct `L_direct` + Coarse-SPQL), or add unapproved thresholds.
- Do NOT rerun the full 30-minute `run_option_b_dev_benchmark.py` inside this fix pass (Neon will rerun it cleanly after reviewing your diff); run ONLY unit/regression tests and fast sanity checks.

## 2. Exact Approved Defects to Fix (`R01..R09` + Finding 12 Wording)

1. **`R01` (P0 — Public Declared Radius Required for Multi-Step Unknown-Support Lower Bound)**:
   - In `kriging_transition_certificate.py` and `multistep_certificates_and_spql.py`: NEVER infer a multi-step lower-bound support radius from observed/warmup step lengths (`1.06 * h_med_warm`)!
   - Require an explicit public declared `r_max` (`r_max is not None`) that encloses true step support before enabling multi-step local-radius lower-bound certification on Track 2B or unknown-support multi-step tabular; if `r_max is None`, fall back cleanly to 1-step tabular lower bound!
   - In `run_option_b_dev_benchmark.py`: pass explicit public geometric step radii derived purely from the public environment lattice spacing `h_grid = 2.0 / (grid_n - 1)` (e.g., `r_max = 1.05 * h_grid` for main Track 2B and `1.50 * h_grid` for diagonal-inclusive ablation — ZERO trajectory dependence!).
2. **`R02` (P0 — Direct Pairwise Differences Without Gram Cancellation)**:
   - In `kriging_transition_certificate.py` (both ellipsoid distance and edge projection): NEVER use `||a||^2 + ||b||^2 - 2 a^T b`! Form direct pairwise feature differences `phi_j - phi_k` (and `phi_j - phi_bar_i`) and compute scaled outward-enclosed norms including certified whitening error.
3. **`R03` (P0 — Overflow/Underflow-Safe Scaled Kernel & Certified Nyström Enclosure)**:
   - In `basis_and_priors.py`: divide coordinate differences by lengthscale `ell` BEFORE computing Euclidean norms (using overflow/underflow-safe scaling / `hypot`), propagate a verified kernel enclosure into the contraction and tail check (`K - Psi Psi^T`), and fall back cleanly to KT or `[q_min, q_max]` if verification fails.
4. **`R04` (P1 — Scaled Outward SVD / Residual Norms & Orthogonality Defects)**:
   - In `kriging_transition_certificate.py`: scale matrices before SVD/solve norm checks to prevent `1e-200` underflow, enclose SVD factor orthogonality defects (`||U^T U - I||_F`, `||V^T V - I||_F`) as well as reconstruction error, and disable whitening cleanly whenever a positive lower bound `sigma_min_lo > 0` cannot be certified.
5. **`R05` (P1 — Consistent Two-Tuple Return on Empty Primal Dual)**:
   - In `multistep_certificates_and_spql.py`: when no exterior row is observed/valid in primal mode, return `(out, None)` consistently (matching the 2-tuple caller contract) while preserving certified box bounds for those rows.
6. **`R06` (P1 — Positive-Support MAP Reachability & Log-Space V-Fallback)**:
   - In `multistep_certificates_and_spql.py`: compute MAP reachability directly from positive passive support (`P > 0`, NOT exponentiated `exp(-q/lam) * P`!), build V-space fallback edge weights directly as `log P - q/lam`, and validate V-space Bellman residual before returning the candidate.
7. **`R07` & Finding 12 Wording (P1 — Distinct Split-Accounting Fields & Qualified Allocation Attribution)**:
   - In `run_option_b_dev_benchmark.py`: record `interaction_budget_steps`, `disjoint_prefix_visits`, `disjoint_suffix_visits`, and `regime_fit_visits` as distinct fields in `summary.json` and `REPORT_OPTION_B_DEV.md` (zero double-counting on matched ablations!).
   - Also qualify the attribution note in `_write_markdown_report` accurately: state that `regime_0_tabular_multistep` receives the full `delta=0.05` tabular budget whereas B2 splits `delta=0.05` across structural + tabular intersection (making the comparison conservative in favor of the tabular baseline).
8. **`R08` (P1 — Verifiable Disjoint Split Record & Strict No-Prefix B1 Routing)**:
   - Introduce a lightweight `ChronologicalSplitDataset` (exported in `__init__.py` and `basis_and_priors.py`) verifying disjoint non-aliased prefix & suffix windows (rejecting aliased `warmup is inference` or identical count/buffer references without verified split provenance!).
   - In `multistep_certificates_and_spql.py`: route `regime_b1_graph_green` without a verified disjoint prefix strictly to KT cost + tabular transitions (never rebuilding B1 Laplacian from the inference log!).
9. **`R09` (P2 — Outward Individual Enclosures for Signed GoF Row-KL Terms)**:
   - In `kriging_transition_certificate.py`: enclose empirical count ratios and signed log products individually before summing downward in the GoF row-KL check.

## 3. Mandatory Verification & Return Report
1. Add explicit unit tests in `tests/test_kriging_green_certificates.py` reproducing EVERY SINGLE counterexample from `R01..R09` (`(0,1,2)` 3-sample warmup radius `V*=0.148751`, `1` vs `1+2^-30` near-identical features, `x=(0, 1e-200), ell=1e-200` kernel underflow, `L=[3e-200], B=[1e-200]` & `1e-181` SVD underflow, 2-state goal-only visited empty dual, `q/lam=750` deterministic 1-edge MAP, aliased Track 2B / no-prefix B1 rejection, `(1/128, 127/128)` signed KL enclosure).
2. Run:
   - `python3 -B -m pytest -q -W error tests/test_kriging_green_certificates.py`
   - `python3 -B quotient_phase2/reproduce/run.py check`
   - `git diff --stat` (confirming ONLY allowed files were modified and zero frozen files touched)
3. Report back concisely: per-defect (`R01..R09`) fix summary with `file:line`, changed files, exact test results, and confirmation that zero out-of-scope files were modified.
