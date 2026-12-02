# Pinned Full-Sweep Launch Receipt (`batch_012_or_r1_upgrades_build_and_smoke`)

- **Pinned Code Commit SHA**: `4b0197612059496ce9a46c2559650cb5c692cfc5` (branch `feat/green-kriging-control-1a`, pushed to `origin`)
- **Supersedes**: Historical `cd3a442` handoff (`01_build_handoff.md` retained for audit provenance only; no pre-repair percentages are carried forward).
- **Frozen `7a103e9` Boundary**: Verified byte-for-byte untouched across `green_response/`, `quotient_phase2/`, `learned_portal_phase3/kriging_green_certificates/`, `learned_portal_phase3/row_confidence_study/`, `learned_portal_phase3/or_supplementary/`, `tests/test_kriging_green_certificates.py`, and sealed archives.
- **Integrated Verification Suite**: **`63/63` tests PASSED with `-W error`, `0` warnings, `0` failures** (`tests/test_or_r1_lower.py` + `tests/test_or_r1_pq_structrow.py`: `46 passed`; `tests/test_or_r1_scaling_calib.py`: `13 passed`; `tests/test_or_r1_sioux.py`: `4 passed`).

## Source & Test SHA-256 Manifest (`4b01976`)

| File | SHA-256 |
| :--- | :--- |
| `learned_portal_phase3/or_r1_upgrades/__init__.py` | `2ab581e80cbc617ad35ad1f252a09804b014018b6b5f9bb968468a7564e0e745` |
| `learned_portal_phase3/or_r1_upgrades/coupled_lower_bound.py` | `f5178ebdb4d453a170c2b8cbe4df71f8ac2149b7b0a2b1d812690f0bb8597944` |
| `learned_portal_phase3/or_r1_upgrades/exp5_sample_scaling.py` | `71979bb01019384bebf1f0e13808a9ccf2e3ea0bff472d6e8cfe40322692e41f` |
| `learned_portal_phase3/or_r1_upgrades/exp6_pq_scale_crossover.py` | `3ef45e1a05a011e265e66aa982134317e375f9f588d051ae8827834ec3ac51c8` |
| `learned_portal_phase3/or_r1_upgrades/exp7_nonoracle_calibration.py` | `f842f4fef3994f0e4a15fa0a44ff29a68d18ca309da4375b9abde2526da4402a` |
| `learned_portal_phase3/or_r1_upgrades/exp8_struct_row_planner.py` | `f648c3ef1194e45b411f12228d14310ff5be282d6b73a339347a84e26941f7ab` |
| `learned_portal_phase3/or_r1_upgrades/exp9_sioux_falls_network.py` | `d423d085c6869c601112798f1bb9f24f3dee3910d35866beaed43b276dd62d2b` |
| `tests/test_or_r1_lower.py` | `fa2b9233355b7f4ab6157743033dbb9ea455ffa27d04f86fe11f6cc13fb09429` |
| `tests/test_or_r1_pq_structrow.py` | `22b37680f1e228d5e35c4af4761d191c0dcb5f1e8a0a7b60213ffaef2e9b3831` |
| `tests/test_or_r1_scaling_calib.py` | `1043e40718ea7ebdd69778dfba53b2b4d42b8ed29bbf5ea07bc9b16c036d5568` |
| `tests/test_or_r1_sioux.py` | `a4b4d47f1d1bb9e7278de6643d2c8fb64a86afbebaaf95f02902566cdf227b49` |

## Complete Closure of All ChatGPT 6 Pro (`05_web_diagnosis.md`) & Codex (`06b_codex_final_gate_pass.md`) Findings

| Finding | Status | Closure Evidence (`4b01976`) |
| :--- | :--- | :--- |
| **`R1-P1-01`** | **CLOSED** | `exp8` gates summary/manifest/CLI strictly on `all_verified` requiring zero oracle violations/undecided, both structural witnesses passed for every scheduled network, AND exact expected query count per network (`16`/`24` per seed; regressions test `8/160` and offsetting counts). `exp7` classifies every arm post-seal into 6 explicit statuses separating `invalid_bound_detected` (`violations > 0`) from `oracle_undecided` (`violations == 0 and undecided > 0`), alongside `assumption_verified_structural`, `verified_fallback`, `empirical_unverified_premises`, and `execution_incomplete`, keeping `all_verified == False` on any invalid, undecided, incomplete, or positive-target failure. |
| **`R1-P1-02`** | **CLOSED** | Prespecified independent logging-seed replication with **ZERO overlap** between dev/Exp5 and Exp7 confirmation streams: `exp7` uses fresh unexamined confirmation seeds Smooth 3D `(15301..15304)`, Fulfillment `(17401..17404)`, Cliff `(19201..19204)` (12 streams / 132 arms, stream-level mean/std); `exp5` uses `(7400, 7401)` & `(5300, 5301)` (4 streams / 84 jobs), all with seed-bound job IDs & checkpoint digests. |
| **`R1-P1-03`** | **CLOSED** | `exp6` passes `total_init_s = stat_init_s + solver_init_s` into all certified-policy & full-query crossover calculations (`100s` regression gives `1.1045x` at `K=24`, `K*=10`), matching amortization curves identically; retains `solver_init_s` for synthesis-only pairings. |
| **`R1-P1-04`** | **CLOSED** | `coupled_lower_bound.py` docstrings & report accurately state `L_intersect = max(L_base, L_box_cap_kg_kl, L_box_cap_tab_kl)` combines separately certified pairwise Box-and-Row-KL lower bounds on the existing joint confidence event (`0` extra `delta`). |
| **`R1-P1-05`** | **CLOSED** | Removed unsupported `exp(Omega(d_eff))` / NP-hardness claims; replaced with exact projection-remainder asymmetry statement and scoped `O(p^2)` strictly to parameter-space support-function calculation given occupancy & certificate factors. |
| **`04c-P1` (`5e-324`)** | **CLOSED** | `_project_row_onto_cap_simplex` enforces positive lower bound `lb = np.nextafter(0.0, 1.0)` on positive capped edges alongside `ub = np.maximum(p_r, np.nextafter(ub_raw, 0.0))`; verified by both 3-state and 7-state upward-rounding exact-rational regressions (`1.5x` & `2.0x`, exact zero overshoot, finite exact cost). |
| **`P2-1`..`P2-4`** | **CLOSED** | `exp6` adds `identical_costs` (`K*=1`) and unambiguous `K*` (persistent overtake) vs `K_max` (finite window) report text; `test_or_r1_scaling_calib.py` asserts bit-identical unpoisoned vs. NaN-poisoned Track 2B calibration & planning; mixed-`alpha` documents `T_relaxed <= T_shared` + Hölder subsolution correction; this pinned receipt lists exact `--out-dir` paths and logger seeds (`P2-4`). |

## Prespecified 256-Core Cluster Launch Matrix (`retained_evidence/or_r1_upgrades_v1/`)

All commands execute from an exact `git archive 4b01976` snapshot with `OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 PYTHONPATH=. PYTHONHASHSEED=0` and **strictly disjoint `--out-dir` directories** (`OUT_BASE=/home/erzhu419/mine_code/Auditable Coarse-to-Fine Quotient Planning/retained_evidence/or_r1_upgrades_v1`):

| Subtask | Assigned Node | Exact CLI Invocation | Prespecified Seeds / Logger Streams | Expected Jobs | Acceptance Rule |
| :--- | :--- | :--- | :--- | ---: | :--- |
| `exp6_timing` | **`jtl110cpu2` (100% isolated!)** | `python3 -B -u -m learned_portal_phase3.or_r1_upgrades.exp6_pq_scale_crossover --full --workers 1 --seeds-per-scale 2 --out-dir "$OUT_BASE/exp6_timing"` | 2 seeds × 3 scales (`N=2.6k, 15.6k, 30k`) | 6 serial instances (128q × 5 arms) | `all_verified == True` |
| `coupled_lower` | `jtl110cpu` | `python3 -B -u -m learned_portal_phase3.or_r1_upgrades.coupled_lower_bound --full --workers 10 --out-dir "$OUT_BASE/coupled_lower"` | 4 U-Corridor (`9000..9003`), 4 Fulfillment (`7000..7003`), 2 Cave3D (`5000..5001`) | 10 seed jobs (64 queries) | `all_zero_slack_and_witnesses_verified == True` |
| `exp5_fulfillment` | `jtl110cpu` | `python3 -B -u -m learned_portal_phase3.or_r1_upgrades.exp5_sample_scaling --full --workers 24 --domains fulfillment_seed_7000 --out-dir "$OUT_BASE/exp5_fulfillment"` | 2 logging streams (`7400, 7401`) × 5 configs × 6 budgets (`100k..5M`) | 60 jobs | `all_verified == True` |
| `exp5_3d` | `jtl110cpu` | `python3 -B -u -m learned_portal_phase3.or_r1_upgrades.exp5_sample_scaling --full --workers 16 --domains bottleneck_3d_seed_5000 --out-dir "$OUT_BASE/exp5_3d"` | 2 logging streams (`5300, 5301`) × 3 configs × 4 budgets (`230k..2.5M`) | 24 jobs | `all_verified == True` |
| `exp7_all` | `jtl110cpu` | `python3 -B -u -m learned_portal_phase3.or_r1_upgrades.exp7_nonoracle_calibration --full --workers 48 --out-dir "$OUT_BASE/exp7_all"` | 12 fresh confirmation streams: Smooth 3D `15301..15304`, Fulfillment `17401..17404`, Cliff `19201..19204` | 12 prefix + 132 arm jobs | `all_verified == True` |
| `exp8_struct_row` | `jtl110cpu` | `python3 -B -u -m learned_portal_phase3.or_r1_upgrades.exp8_struct_row_planner --full --workers 8 --out-dir "$OUT_BASE/exp8_struct_row"` | 4 Fulfillment (`7000..7003`) + 4 Cave3D (`5000..5003`) | 8 seed jobs (160 queries) | `all_verified == True` |
| `exp9_sioux_falls` | `jtl110cpu` | `python3 -B -u -m learned_portal_phase3.or_r1_upgrades.exp9_sioux_falls_network --full --workers 4 --seed-offset 0 --out-dir "$OUT_BASE/exp9_sioux_falls"` | Job seeds `9000..9003` (collector logger seeds `9400..9403 = seed + 400`, 240k steps) | 4 seed jobs (64 queries) | `all_verified == True` |

*Node allocation check*: `jtl110cpu` total compute workers = `10 + 24 + 16 + 48 + 8 + 4 = 110 <= 128` CPUs; `jtl110cpu2` runs ONLY `exp6_timing` pinned to 1 CPU (`0%` contention).
