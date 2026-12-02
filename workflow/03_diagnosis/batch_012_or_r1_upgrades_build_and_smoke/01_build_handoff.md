# Code Hub Round 11 (`batch_012_or_r1_upgrades_build_and_smoke`) — Build & Smoke Handoff

- **Commit SHA**: `cd3a44292bc496e4c5b38837417ce96bee8d3a22` (branch `feat/green-kriging-control-1a`, pushed to `origin`)
- **Frozen Boundary (`7a103e9`)**: 100% untouched (`green_response/`, `quotient_phase2/`, `learned_portal_phase3/kriging_green_certificates/`, `learned_portal_phase3/row_confidence_study/`, `learned_portal_phase3/or_supplementary/`, `tests/test_kriging_green_certificates.py`, and sealed confirmation/supplementary evidence archives).
- **Test Verification**: `OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 python3 -B -m pytest -v -W error tests/test_or_r1_lower.py tests/test_or_r1_scaling_calib.py tests/test_or_r1_pq_structrow.py tests/test_or_r1_sioux.py` -> **`22 passed in 205.94s, 0 warnings, 0 failures`**.

## Scope Built (All 5 *Operations Research* Referee-Proof Frontiers)

1. **`learned_portal_phase3/or_r1_upgrades/coupled_lower_bound.py` + `tests/test_or_r1_lower.py`** (Frontiers 1A & 2):
   - **Simultaneous Row-Intersection Lower Bound (`L_intersect`)**: Passes `P_lo_csr`, `P_hi_csr`, and `obs_row_kl_table` (`kg_row_table` and `tabular_table`) simultaneously into `solve_multistep_optimistic_lower_bound` on the same already-budgeted confidence event (`0` extra `delta`), returning `max(L_base, L_int_kg, L_int_tab)`.
   - **Non-Rectangular Subspace-Polytope Lower Bound (`L_poly`)**: Exact outward-rounded centered whitened transition features `D_phi_w = R_ell * L_P^{-1}(phi - bar_phi_hat)` via `solve_whitened_with_residual_bound`, circumscribed outer polytopes (`1D` interval, `2D` 12-gon, `3D` regular dodecahedron `20` verts, `4D` regular 24-cell `24` verts) verified with outward inradius margin, affine Bregman log-partition tangent lower bound, fixed (vertex-independent!) Hölder blending weights `alpha_i in [0, 1]`, and outward IEEE-754 certification via either frozen `solve_multistep_optimistic_lower_bound` (`alpha == 1`) or exact V-space Hölder-contraction supersolution (`min alpha < 1`).
   - **Smoke results (`128/128` zero-slack oracle passes, `0` violations, `0` undecided, `42.06s`)**:
     - `U-Corridor` (`p_theta=3`, `d_eff=1.94`, `Top-3 Energy=100%`): `L_base=18.254 -> L_coupled=20.074 (+1.820)`, closing **`50.8%`** of the rectangular transition lower-bound gap.
     - `Fulfillment` (`p_theta=49`, `d_eff=38.43`, `Top-3=14.6%`): `L_base=11.013 -> L_intersect=11.137 (+0.1241)`.
     - `3D-Dev` (`p_theta=49`, `d_eff=39.39`, `Top-3=13.2%`): `L_base=3.935 -> L_intersect=3.948 (+0.0128)`.
   - **Proposition 5 Constrained Operational Policy Certification** (`4` classes: `Expediting-Cap 1.5x`, `2.0x`, `Blocked-Corridor Curfew`, `Conservative Blend 0.35`): Tabular Row-KL returns `+inf` on `100%` of constrained queries, whereas `U_global` certifies `100%` finite bounds with `0` violations and cuts overestimation `U - J` by `23.0%–31.7%` (Fulfillment) and `40.1%–42.3%` (3D) vs `U_struct_row`.

2. **`learned_portal_phase3/or_r1_upgrades/exp5_sample_scaling.py` + `tests/test_or_r1_scaling_calib.py`** (Frontier 1B):
   - Nested trajectory prefixes (`T` up to `5M` Fulfillment / `2.5M` 3D in `--full`) with per-arm resumable checkpoints and verified 4-rung witness ladder (`p16/p24/p32`), cleanly decomposing $O(T^{-1/2})$ statistical decay vs. the irreducible approximation floor $2\lambda\varepsilon_{\mathrm{logit}}\langle\nu^\pi,\mathbf{1}\rangle$.
   - Smoke: `1,328/1,328` zero-slack oracle passes, `0` violations, `0` undecided.

3. **`learned_portal_phase3/or_r1_upgrades/exp6_pq_scale_crossover.py` + `tests/test_or_r1_pq_structrow.py`** (Frontier 3):
   - 5 matched solver arms (`PQ_0rd`, `FS_Krylov_0rd` [strictly 0 calls to `splu`], `Direct_SPLU_0rd`, `PQ_1rd`, `FS_1rd`) separating shared `stat_init_s` from solver-specific setup across scales up to `47^3` (`N=29,994`, 195,746 edges, 100% honest witness pass), computing exact crossover query count $K^*(N)$ and amortization speedups at $K \in \{24, 100, 500\}$.
   - Smoke: `660/660` zero-slack oracle passes, `0` violations.

4. **`learned_portal_phase3/or_r1_upgrades/exp7_nonoracle_calibration.py` + `tests/test_or_r1_scaling_calib.py`** (Frontier 4A):
   - Strict zero-oracle `20%` prefix / `80%` suffix chronological prior calibration (`kappa in {1.25, 1.50, 2.00}`), verified bit-identical under `NaN`-poisoned `env.q_true` and `env.P_true`, across Smooth 3D, Six-Hub Fulfillment, and Adversarial Cliff (verifying safe GoF fallback with `0` violations).
   - Smoke: `2,084/2,084` zero-slack oracle passes, `0` violations.

5. **`learned_portal_phase3/or_r1_upgrades/exp8_struct_row_planner.py` + `tests/test_or_r1_pq_structrow.py`** (Frontier 4B):
   - Standalone end-to-end `StructRowRDPPlanner` (verified 0 calls to `evaluate_global_coupled_policy_upper_bound` or global whitening objects), benchmarking `Tabular-RDP -> Struct-Row-RDP (Matched & Bellman-Opt) -> KG-Global` across Fulfillment and 3D Dev.
   - Smoke: `600/600` zero-slack oracle passes, `0` violations; even vs Bellman-Opt `Struct-Row-RDP`, `KG-Global` cuts width by `-23.83%` (Fulfillment) and `-34.68%` (3D) while reducing deployed cost $J$ (`100%` MAP selection vs `0%` for `Struct-Row-RDP`).

6. **`learned_portal_phase3/or_r1_upgrades/exp9_sioux_falls_network.py` + `tests/test_or_r1_sioux.py`** (Frontier 5):
   - Canonical public 24-node / 76-directed-link Sioux Falls transportation network (LeBlanc et al. 1975) lifted to an $N=2{,}498$ congestion-routing SSP (`|Gamma|/N = 0.0136`), with honest post-seal structural witnesses passing strictly.
   - Smoke (`36k` steps, 4 O-D queries): `PQ-KG-Known` cuts width `-75.08%` vs Tabular, beats `Plug-In CE` on deployed cost (`20.009` vs `21.698`), `676/676` zero-slack oracle passes, `0` violations.

## Requested Pre-Full-Sweep Forensic Audit Scope
Please audit all 6 new modules and 4 new test files at commit `cd3a442` BEFORE we authorize the 256-core cluster `--full` sweeps:
1. **Mathematical soundness & IEEE-754 outward rounding** in `coupled_lower_bound.py` (especially polytope containment, `L_P` transpose & residual propagation, Bregman log-partition convexity sign, fixed-`alpha` concavity, V-space Hölder defect verification, and Proposition 5 constraint feasibility).
2. **Zero-oracle / zero-leakage integrity** in `exp7_nonoracle_calibration.py` (strict prefix/suffix separation, valid `delta` accounting, no `q_true`/`P_true` touch) and `exp5_sample_scaling.py` (strictly nested trajectories & honest post-seal witnesses).
3. **Zero-cheating baseline fairness** in `exp6_pq_scale_crossover.py` (no shared-setup double counting, `FS_Krylov` genuinely `splu`-free, honest `47^3` geometry & witnesses) and `exp8_struct_row_planner.py` (`StructRowRDPPlanner` genuinely free of global occupancy coupling, fair matched-budget `delta=0.05`).
4. **Public-topology fidelity & witness honesty** in `exp9_sioux_falls_network.py` (exact 24-node / 76-directed-link Sioux Falls graph, no hand-tuned leakage, valid Track 2A & 2B splits).
5. **Frozen `7a103e9` boundary integrity** & full-run CLI / cluster readiness (`--full`, `--workers`, deterministic seeds, single-threaded BLAS, JSON/SHA-256 outputs).
