# Pinned Full-Sweep Launch Receipt (`batch_012_or_r1_upgrades_build_and_smoke`)

- **Pinned Code Commit SHA**: `9d98c84408586a6a6ce0dd68d4d0fff850e0af69` (branch `feat/green-kriging-control-1a`, pushed to `origin`)
- **Supersedes**: Historical `cd3a442` handoff (`01_build_handoff.md` retained for audit provenance only; no pre-repair percentages are carried forward).
- **Frozen `7a103e9` Boundary**: Verified byte-for-byte untouched across `green_response/`, `quotient_phase2/`, `learned_portal_phase3/kriging_green_certificates/`, `learned_portal_phase3/row_confidence_study/`, `learned_portal_phase3/or_supplementary/`, `tests/test_kriging_green_certificates.py`, and sealed archives.
- **Integrated Verification Suite**: `OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 python3 -B -m pytest -v -W error tests/test_or_r1_lower.py tests/test_or_r1_scaling_calib.py tests/test_or_r1_pq_structrow.py tests/test_or_r1_sioux.py` -> **`58 passed in 258.82s (0:04:18), 0 warnings, 0 failures`**.

## Source & Test SHA-256 Manifest (`9d98c84`)

| File | SHA-256 |
| :--- | :--- |
| `learned_portal_phase3/or_r1_upgrades/__init__.py` | `2ab581e80cbc617ad35ad1f252a09804b014018b6b5f9bb968468a7564e0e745` |
| `learned_portal_phase3/or_r1_upgrades/coupled_lower_bound.py` | `7baf13e5861a5245e9a89f076a2fd3c0369160f5eba82868b950f70d01d7103a` |
| `learned_portal_phase3/or_r1_upgrades/exp5_sample_scaling.py` | `71979bb01019384bebf1f0e13808a9ccf2e3ea0bff472d6e8cfe40322692e41f` |
| `learned_portal_phase3/or_r1_upgrades/exp6_pq_scale_crossover.py` | `eb6aec98270ce08b04bfcb919fb30ace0858752c58d33227d92e5a2e7b167f67` |
| `learned_portal_phase3/or_r1_upgrades/exp7_nonoracle_calibration.py` | `cbd42953f392d95ce40d96dae78b3590e0d02a9328d3972f68e2118589ea3e1c` |
| `learned_portal_phase3/or_r1_upgrades/exp8_struct_row_planner.py` | `af55cacb663b6eaa8ef3478cf2345df6f97bc3d8dee864b0efeb9b6e6ffa1eed` |
| `learned_portal_phase3/or_r1_upgrades/exp9_sioux_falls_network.py` | `d423d085c6869c601112798f1bb9f24f3dee3910d35866beaed43b276dd62d2b` |
| `tests/test_or_r1_lower.py` | `456936875b418d965713041edf1ad663ac558d2be503fcb828cfe318ceade8a2` |
| `tests/test_or_r1_pq_structrow.py` | `0ca4aeda523f52963b9e81e4bb62e1f1be078006cd53d51ed15552b9bf13c5ec` |
| `tests/test_or_r1_scaling_calib.py` | `463d47f883e6d3d19e763ab7cd72627fcf8d34eea67243eeeb243a995e70ac0f` |
| `tests/test_or_r1_sioux.py` | `a4b4d47f1d1bb9e7278de6643d2c8fb64a86afbebaaf95f02902566cdf227b49` |

## Closure of All ChatGPT 6 Pro (`05_web_diagnosis.md`) & Codex (`04c_codex_final_pass.md`) Findings

| Finding | Status | Closure Evidence |
| :--- | :--- | :--- |
| **`R1-P1-01`** | **CLOSED** | `exp8` gates summary/manifest/CLI strictly on `all_verified` (zero oracle violations/undecided + both structural witnesses passed for every scheduled network; 4 failure-mode regressions pass). `exp7` classifies every arm into explicit 5-way post-seal statuses (`assumption_verified_structural`, `verified_fallback`, `empirical_unverified_premises`, `invalid_bound_detected`, `execution_incomplete`), preserving negative controls (Cliff, low `kappa=1.25`) cleanly while gating positive targets (`kappa >= 1.50` on smooth environments). |
| **`R1-P1-02`** | **CLOSED** | Prespecified independent logging-seed replication added to both `exp7` (12 streams: 4 seeds per environment: `5300..5303`, `7400..7403`, `9200..9203`, 132 arm jobs, stream-level mean/std aggregation) and `exp5` (4 streams: 2 seeds per domain: `7400..7401`, `5300..5301`, 84 jobs), with seed-bound job IDs & checkpoint digests. |
| **`R1-P1-03`** | **CLOSED** | `exp6` passes `total_init_s = stat_init_s + solver_init_s` into all certified-policy & full-query crossover calculations so `S(K)` matches amortization curves identically (`100s` regression yields `1.1045x` at `K=24`, `K*=10`); retains `solver_init_s` for synthesis-only pairings. |
| **`R1-P1-04`** | **CLOSED** | `coupled_lower_bound.py` docstrings & report accurately state that `L_intersect = max(L_base, L_box_cap_kg_kl, L_box_cap_tab_kl)` combines separately certified pairwise Box-and-Row-KL lower bounds on the existing joint confidence event (`0` extra `delta`). |
| **`R1-P1-05`** | **CLOSED** | Removed unsupported `exp(Omega(d_eff))` / NP-hardness reduction claims; replaced with exact projection-remainder asymmetry statement and scoped `O(p^2)` strictly to the parameter-space support-function calculation given occupancy & certificate factors. |
| **`04c-P1` (`5e-324`)** | **CLOSED** | `coupled_lower_bound.py` expediting cap uses `np.maximum(p_r, np.nextafter(ub_raw, 0.0))` on `p_r > 0`, verified by exact rational 3-state regression (`2 + 2^-1074`, exact zero overshoot under `1.5x` & `2.0x`). |
| **`P2-1`..`P2-4`** | **CLOSED** | `exp6` adds `identical_costs` (`K*=1`) + inclusive `K*` report copy; `test_or_r1_scaling_calib.py` asserts bit-identical unpoisoned vs. NaN-poisoned Track 2B calibration & planning; mixed-`alpha` documents `T_relaxed <= T_shared` + Hölder subsolution correction; this pinned receipt closes `P2-4`. |

## Prespecified 256-Core Cluster Launch Matrix (`retained_evidence/or_r1_upgrades_v1/`)

All workers enforce `OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 PYTHONPATH=. PYTHONHASHSEED=0` with strictly disjoint `--out-dir` paths.

| Subtask | Assigned Node | Module & Exact Flags | Prespecified Seeds / Streams | Expected Jobs | Acceptance Rule |
| :--- | :--- | :--- | :--- | ---: | :--- |
| `exp6_timing` | **`jtl110cpu2` (100% isolated!)** | `exp6_pq_scale_crossover --full --workers 1 --seeds-per-scale 2` | 2 seeds × 3 scales (`N=2.6k, 15.6k, 30k`) | 6 serial instances (128q × 5 arms) | `all_verified == True` (0 oracle viols/undecided + all witnesses pass) |
| `coupled_lower` | `jtl110cpu` | `coupled_lower_bound --full --workers 10` | 4 U-Corridor (`9000..9003`), 4 Fulfillment (`7000..7003`), 2 Cave3D (`5000..5001`) | 10 seed jobs (64 queries) | `all_zero_slack_and_witnesses_verified == True` |
| `exp5_fulfillment` | `jtl110cpu` | `exp5_sample_scaling --full --workers 24 --domains fulfillment_seed_7000` | 2 logging streams (`7400, 7401`) × 5 configs × 6 budgets (`100k..5M`) | 60 jobs | `all_verified == True` |
| `exp5_3d` | `jtl110cpu` | `exp5_sample_scaling --full --workers 16 --domains bottleneck_3d_seed_5000` | 2 logging streams (`5300, 5301`) × 3 configs × 4 budgets (`230k..2.5M`) | 24 jobs | `all_verified == True` |
| `exp7_all` | `jtl110cpu` | `exp7_nonoracle_calibration --full --workers 48` | 12 streams: 4 seeds × 3 envs (`5300..5303`, `7400..7403`, `9200..9203`) | 12 prefix + 132 arm jobs | `all_verified == True` (0 invalid/incomplete, Cliff=`verified_fallback`, smooth `kappa>=1.50`=`assumption_verified_structural`) |
| `exp8_struct_row` | `jtl110cpu` | `exp8_struct_row_planner --full --workers 8` | 4 Fulfillment (`7000..7003`) + 4 Cave3D (`5000..5003`) | 8 seed jobs (160 queries) | `all_verified == True` |
| `exp9_sioux_falls` | `jtl110cpu` | `exp9_sioux_falls_network --full --workers 4 --seed-offset 0` | 4 logging streams (`9000..9003`, 240k steps) | 4 seed jobs (64 queries) | `all_verified == True` |

*Node allocation check*: `jtl110cpu` total compute workers = `10 + 24 + 16 + 48 + 8 + 4 = 110 <= 128` CPUs; `jtl110cpu2` runs ONLY `exp6_timing` pinned to 1 CPU (`0%` contention for crossover timing fidelity!).
