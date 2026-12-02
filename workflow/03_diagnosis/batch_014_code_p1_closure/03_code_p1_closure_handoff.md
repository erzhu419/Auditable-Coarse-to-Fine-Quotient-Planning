# Code Hub Final Closure Handoff — Commits `1a1fc43` & `19c465c` (Closing `Code-P1-1` & `Code-P1-2`)

**Repository & Branch:** `https://github.com/erzhu419/Auditable-Coarse-to-Fine-Quotient-Planning` (`feat/green-kriging-control-1a`)
**Pinned Commits:**
- `2656da1` — Seven full Revision-1 sweeps (`333,184` total oracle passes, `0` violations, `0` undecided)
- `1a1fc43` — Surgical fix for `Code-P1-1` (full per-seed spectral retention) & `Code-P1-2` (all-zero-$\alpha$ fallback Python `-inf` / JSON `null` contract + unified regression test)
- `19c465c` — Follow-up 4-line fix ensuring experiment workers retain raw Python `-inf` through the oracle verification loop and convert to JSON `null` strictly at the JSON record serialization boundary (regenerated `retained_evidence/or_r1_upgrades_v1/coupled_lower/` cleanly on `SciPy 1.15.3 / NumPy 2.2.6`).

## Exact Verification of the Two Blocking P1 Findings from `04_web_code_signoff.md`

### 1. `Code-P1-1` (Per-Seed Spectral Retention) — CLOSED
- **Code changes (`coupled_lower_bound.py`):**
  - `compute_whitened_transition_diagnostics` computes `top_k_energy_P` for `k in (1, 2, 3, 4)`, storing `float(np.sum(e_p[:k]))` for `k <= len(e_p)` and explicit `None` (JSON `null`) for inapplicable `k > len(e_p)` (specifically `k=4` on 3-parameter U-Corridor).
  - `_eval_ucorridor_seed` now returns `eff_rank_Q` alongside `_eval_rkhs_domain_seed` (`mean_eff_rank_Q = 13.178586934019778` on U-Corridor).
  - `_spectral_seed_records` writes `seed`, `p_theta`, `effective_rank_d_eff_P`, `effective_rank_d_eff_Q`, `top_k_energy_P` (`"1"`, `"2"`, `"3"`, `"4"`), while preserving legacy keys `effective_rank_d_eff` and `top3_energy_fraction`.
- **Retained evidence (`19c465c`):** All 10 `per_seed_records` across `ucorridor_lowdim` (4 seeds, `k=4: null`), `fulfillment` (4 seeds, all finite), and `cave3d` (2 seeds, all finite) are populated and manifest-verified.

### 2. `Code-P1-2` (All-Zero-$\alpha$ Fallback Python Return vs. JSON Boundary) — CLOSED
- **Code changes (`coupled_lower_bound.py`, `tests/test_or_r1_lower.py`):**
  - `certify_subspace_polytope_lower_bound` preserves numeric `-float("inf")` on Python return for `L_poly` and `L_poly_vertex_max` in the all-zero-$\alpha$ fallback (`status == "polytope_fallback_to_intersect"`, `L_coupled == L_intersect` finite; `L_poly = None` only on `"intersect_only"` early return).
  - Dedicated helper `coupled_lower_result_to_json_record(res)` converts non-finite `L_poly` / `L_poly_vertex_max` to `None` (JSON `null`, not string `"-inf"`) strictly at the JSON record serialization boundary (AFTER raw Python oracle verification in both `_eval_ucorridor_seed` and `_eval_rkhs_domain_seed`, so even forced-fallback probes verify `-inf <= v_lo` as a valid lower-bound pass without skipping!).
  - Unified regression `test_all_zero_alpha_fallback_python_and_json_contract` in `tests/test_or_r1_lower.py` asserts all four invariants in a single test (Python `-inf`, JSON `null`, `polytope_fallback_to_intersect`, finite `L_coupled == L_intersect`), and `test_smoke_driver_outputs_and_zero_violations` checks all new per-seed spectral keys.

## Regression, Invariance, & Frozen-Boundary Verification
- `pytest -W error tests/test_or_r1_lower.py`: **34 passed, 0 warnings**.
- Regenerated `coupled_lower_bound.py --full`: **`1,024` oracle passes, `0` violations, `0` undecided, `10/10` witnesses passed** (`elapsed = 230.57s`).
- **Bit-for-bit scientific invariance vs. `2656da1`:** Across all 95 shared numeric scientific means (Table 4 & Table EC.7), **`max_abs_diff == 0.0`**.
- **Immutable frozen boundary untouched:** `git diff --stat 2656da1..19c465c` touches ONLY `coupled_lower_bound.py`, `tests/test_or_r1_lower.py`, and `retained_evidence/or_r1_upgrades_v1/coupled_lower/*`. `frozen_boundary_audit.phase3_package_py_sha256 == "ea0a30102cec70ee198581aed882cad634b73a12579de5a64ef73c6c03a5ec04"`.
- **All 6 Code-P2 reporting precision items** from `04_web_code_signoff.md` have been incorporated into the *Operations Research* manuscript & Electronic Companion (campaign-level stack attribution, JSON-derived Exp 5 slopes without mutating Exp 5 code hashes, exact Exp 7 witness denominators `56/84` & `55/84` + "all prespecified acceptance targets passed", exact Exp 6 upper-vs-full certification denominators & `K=1` vs `K>=24` speedups, Exp 8 sweep-level portal cache wording, and Sioux Falls topology/separator precision).

## Sign-Off Request
Please verify commits `1a1fc43` and `19c465c` directly on GitHub (`coupled_lower_bound.py`, `tests/test_or_r1_lower.py`, `retained_evidence/or_r1_upgrades_v1/coupled_lower/*`) and confirm whether `Code-P1-1` and `Code-P1-2` are closed with `P0=0, P1=0` and **`VERDICT: code_stage_complete`**.
