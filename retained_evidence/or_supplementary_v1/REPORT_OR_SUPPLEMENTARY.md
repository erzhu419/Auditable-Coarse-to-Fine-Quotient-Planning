# Operations Research Supplementary Experiment Suite — Summary Report

- **Execution Mode**: `full` | **Selected Experiments**: `['exp1', 'exp2', 'exp3', 'exp4']` | **Max Workers**: `8` | **Seed Offset**: `0`
- **Aggregate Zero-Slack Oracle**: **`0`** violations, **`0`** undecided (`64192` checks passed) in `4730.97s`

# Experiment 1 — 50/50 Split Radius False-Positive Stress Test (`1.05 h_grid` vs `1.50 h_grid`)

- **Mode**: `full` | **Maps**: `[5000, 5001, 5002, 5003]` | **Tasks**: `96`
- **Zero-Slack Oracle**: **`0`** violations, **`0`** undecided (`16128` checks passed)

| Radius | Mean True Edges | Mean Candidate Edges | False-Positive Edges (%) | Method | Mode | Mean `L` | Mean `J` (`Regret`) | Mean `U` | Mean `W` | `W_ratio` (2B / Tab) | GoF FB | Viols |
| :--- | ---: | ---: | ---: | :--- | :---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `r_1.05h` | 100,101 | 100,101 | 0 (0.0%) | `regime_0_tabular_multistep_radius` | Coarse-SPQL | 1.211 | 64.128 (44.168) | 211.327 | 210.116 | **1.0000** | 0 | 0 |
| `r_1.05h` | 100,101 | 100,101 | 0 (0.0%) | `regime_0_tabular_multistep_radius` | Full-Res | 1.211 | 51.064 (31.104) | 186.163 | 184.952 | **1.0000** | 0 | 0 |
| `r_1.05h` | 100,101 | 100,101 | 0 (0.0%) | `regime_b2_track2b` | Coarse-SPQL | 1.798 | 53.471 (33.511) | 115.684 | 113.886 | **0.5420** | 0 | 0 |
| `r_1.05h` | 100,101 | 100,101 | 0 (0.0%) | `regime_b2_track2b` | Full-Res | 1.798 | 58.622 (38.661) | 99.109 | 97.311 | **0.5261** | 0 | 0 |
| `r_1.50h` | 100,101 | 261,706 | 161,605 (61.8%) | `regime_0_tabular_multistep_radius` | Coarse-SPQL | 0.882 | 64.128 (44.168) | 211.327 | 210.445 | **1.0000** | 0 | 0 |
| `r_1.50h` | 100,101 | 261,706 | 161,605 (61.8%) | `regime_0_tabular_multistep_radius` | Full-Res | 0.882 | 51.064 (31.104) | 186.163 | 185.281 | **1.0000** | 0 | 0 |
| `r_1.50h` | 100,101 | 261,706 | 161,605 (61.8%) | `regime_b2_track2b` | Coarse-SPQL | 0.745 | 52.613 (32.653) | 153.747 | 153.001 | **0.7270** | 0 | 0 |
| `r_1.50h` | 100,101 | 261,706 | 161,605 (61.8%) | `regime_b2_track2b` | Full-Res | 0.745 | 60.032 (40.072) | 128.230 | 127.485 | **0.6881** | 0 | 0 |

# Experiment 2 — Multi-Hub Stochastic Fulfillment & Consolidation Routing SSP (`Non-Spatial OR Domain`)

- **Mode**: `full` | **Networks**: `[7000, 7001, 7002, 7003]` (`mean N = 2578.8`, sparse inter-hub dock fraction `2.09%`)
- **Sample Budget**: `240,000` transitions/network | **Tasks**: `64` cross-hub OD routing queries (`mean V* = 21.036`)
- **Zero-Slack Oracle**: **`0`** violations, **`0`** undecided (`10816` checks passed)
- **Key Width Ratios**: Track 2A Coarse / Tabular Known = **`0.3502`** | Track 2A Coarse / RowKL Option A = **`0.3501`** | Track 2B Coarse / Tabular Radius = **`0.4816`**

| Method | Mode | Mean `L` | Mean `J` (`Regret`) | Mean `U` (`U_glob`) | Mean `W` | Init (ms) | Query (ms) | Viols |
| :--- | :---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `PlugIn_CE` *(uncertified)* | Full | — | 22.101 (1.065) | — | — | 6.9 | 2.2 | — |
| `RowKL_OptionA` *(s-rect)* | Full | 0.139 | 24.371 (3.335) | 55.801 (—) | 55.662 | 3641.0 | 764.7 | 0 |
| `Tabular_Multistep_Known` | Coarse-SPQL | 5.239 | 29.990 (8.954) | 60.878 (60.878) | **55.639** | 2143.6 | 432.4 | 0 |
| `Tabular_Multistep_Known` | Full-Res | 5.239 | 25.353 (4.317) | 56.257 (56.257) | **51.018** | 2143.6 | 670.6 | 0 |
| `Tabular_Multistep_Radius` | Coarse-SPQL | 5.230 | 30.004 (8.968) | 60.986 (60.986) | **55.756** | 3916.3 | 432.1 | 0 |
| `Tabular_Multistep_Radius` | Full-Res | 5.230 | 25.363 (4.327) | 56.352 (56.352) | **51.122** | 3916.3 | 672.9 | 0 |
| `Track2B_5050_Radius` | Coarse-SPQL | 8.191 | 23.902 (2.866) | 35.043 (35.043) | **26.852** | 4864.7 | 1350.1 | 0 |
| `Track2B_5050_Radius` | Full-Res | 8.191 | 23.778 (2.743) | 32.988 (32.988) | **24.797** | 4864.7 | 1998.3 | 0 |
| `Track2A_Known` | Coarse-SPQL | 10.429 | 21.295 (0.259) | 29.915 (29.915) | **19.486** | 4706.4 | 1189.3 | 0 |
| `Track2A_Known` | Full-Res | 10.429 | 21.898 (0.862) | 29.285 (29.285) | **18.856** | 4706.4 | 1808.8 | 0 |

## Same-Policy Upper-Bound Attribution (`U_tabular_row -> U_struct_row -> U_global`)

| Method | Mode | Tasks | Tabular Row Finite / +∞ | Global Unavailable | Complete Triples | Tabular to Struct Gain (Pairs) | Tabular to Global Gain (Pairs) | Struct to Global Pairs | Paired Mean `U_struct_row` | Paired Mean `U_global` | Mean Occupancy Gain (%) |
| :--- | :---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `Track2B_5050_Radius` | Coarse-SPQL | 64 | 64 / 0 | 0 | 64 | 23.268 (64) | 27.148 (64) | 64 | 38.923 | 35.043 | **3.880** (9.56%) |
| `Track2B_5050_Radius` | Full-Res | 64 | 64 / 0 | 0 | 64 | 24.440 (64) | 28.482 (64) | 64 | 37.030 | 32.988 | **4.042** (10.49%) |
| `Track2A_Known` | Coarse-SPQL | 64 | 0 / 64 | 0 | 0 | N/A (0) | N/A (0) | 64 | 33.061 | 29.915 | **3.146** (9.05%) |
| `Track2A_Known` | Full-Res | 64 | 0 / 64 | 0 | 0 | N/A (0) | N/A (0) | 64 | 32.159 | 29.285 | **2.874** (8.55%) |

# Experiment 3 — Price-of-Conservatism Pareto, Remaining-Gap Attribution & Multi-Query Amortization

- **Mode**: `full` | **Maps**: `[5000, 5001, 5002, 5003]` | **Tasks**: `96`
- **Zero-Slack Oracle (3A + 3B)**: **`0`** violations, **`0`** undecided (`12096` checks passed)

## 3A. Price-of-Conservatism & Candidate Selection Pareto (`Track 2A`)

| Solver Configuration | Mean `L` | Mean `J` | Mean `Regret` | Mean `U` | Mean `W` | `MAP` Sel. Rate | Policy Solve (s) | Viols |
| :--- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `coarse_spql_polish_0` | 5.395 | **21.262** | **1.302** | 44.352 | **38.957** | 85.4% | 5.656 | 0 |
| `coarse_spql_polish_1` | 5.395 | **27.149** | **7.189** | 42.207 | **36.811** | 4.2% | 9.745 | 0 |
| `full_res_imp_0` | 5.395 | **21.278** | **1.318** | 44.342 | **38.947** | 84.4% | 6.760 | 0 |
| `full_res_imp_1` | 5.395 | **26.988** | **7.028** | 42.163 | **36.768** | 5.2% | 9.645 | 0 |
| `full_res_imp_2` | 5.395 | **26.988** | **7.028** | 42.163 | **36.768** | 5.2% | 12.702 | 0 |

## 3B. Counterfactual Remaining-Gap Attribution

| Mode | `L_joint` | `L_cost` | `L_trans` | `V*` | `V^pi` | `U_cost` | `U_trans` | `U_joint` | Upper Cost / Trans Share | Oracle Soundness Violations | Lower / Upper Ordering Violations |
| :--- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | :---: | ---: | :---: |
| Coarse-SPQL | 5.395 | 14.817 | 9.201 | 19.960 | 21.262 | 27.554 | 38.013 | 44.352 | 27.2% / 72.5% | 0 | 0 / 0 |
| Full-Res | 5.395 | 14.817 | 9.201 | 19.960 | 26.988 | 31.094 | 38.058 | 42.163 | 27.1% / 72.9% | 0 | 0 / 0 |

## 3C. Multi-Query Amortization (`Sealed Fresh-8 E2 Confirmation`)

| Goals `K` | Track 2A Coarse Total (s) | Track 2A Coarse / Query (s) | Track 2A Full Total (s) | Track 2A Full / Query (s) | Coarse Total Speedup | Policy-Only Speedup |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `1` | 63.81 | **63.81** | 69.56 | 69.56 | `1.09x` | `1.10x` |
| `5` | 113.12 | **22.62** | 141.89 | 28.38 | `1.25x` | `1.31x` |
| `10` | 174.77 | **17.48** | 232.30 | 23.23 | `1.33x` | `1.43x` |
| `24` | 347.37 | **14.47** | 485.45 | 20.23 | `1.40x` | `1.55x` |
| `50` | 667.91 | **13.36** | 955.58 | 19.11 | `1.43x` | `1.61x` |
| `100` | 1284.34 | **12.84** | 1859.68 | 18.60 | `1.45x` | `1.65x` |
| `250` | 3133.63 | **12.53** | 4571.98 | 18.29 | `1.46x` | `1.67x` |
| `500` | 6215.77 | **12.43** | 9092.47 | 18.18 | `1.46x` | `1.68x` |

# Experiment 4 — Structural Prior Complexity Bound `(B_q, B_theta)` Sensitivity & Misspecification Sweep

- **Mode**: `full` | **Multipliers `gamma`**: `[0.25, 0.5, 0.75, 1.0, 1.5, 2.0]`
- **Zero-Slack Oracle**: **`0`** violations, **`0`** undecided (`25152` checks passed)

## 1. Smooth Structural Regime — E2 3D Cave (`seed = 5000`) (`N = 15604`, `steps = 460,000`, `tasks = 24`)

| `gamma` | `(B_q, B_theta)` | Track | Cost GoF Fallback | Transition GoF Fallback | Cost Witness | Transition Witness | Coarse Deployed `U` Oracle (Pass / Violation / Undecided) | Full Deployed `U` Oracle (Pass / Violation / Undecided) | Coarse `L` | Coarse `J` (`Reg`) | Coarse `U` | Coarse `W` (`W_ratio`) | Full `W` (`W_ratio`) | All Violations |
| ---: | :---: | :--- | :---: | :---: | :--- | :--- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `0.25` | `(0.125, 0.325)` | `regime_b2_track2a` | True | False | FAIL (residual / allowance 2477.4064) | FAIL (norm 0.3250 / 0.3250, residual / allowance 1.8136) | 24 / 0 / 0 | 24 / 0 / 0 | 4.676 | 29.272 (11.847) | 47.518 | **42.842** (`0.2325`) | 40.966 (`0.2549`) | `0` |
| `0.25` | `(0.125, 0.325)` | `regime_b2_track2b` | True | False | FAIL (residual / allowance 2477.4064) | FAIL (norm 0.3250 / 0.3250, residual / allowance 1.8095) | 24 / 0 / 0 | 24 / 0 / 0 | 1.635 | 46.427 (29.002) | 101.651 | **100.015** (`0.5410`) | 86.940 (`0.5395`) | `0` |
| `0.50` | `(0.250, 0.650)` | `regime_b2_track2a` | True | False | FAIL (residual / allowance 739.6886) | PASS (norm 0.6020 / 0.6500, residual / allowance 0.7297) | 24 / 0 / 0 | 24 / 0 / 0 | 4.656 | 29.289 (11.864) | 47.547 | **42.891** (`0.2327`) | 41.010 (`0.2552`) | `0` |
| `0.50` | `(0.250, 0.650)` | `regime_b2_track2b` | True | False | FAIL (residual / allowance 739.6886) | PASS (norm 0.6018 / 0.6500, residual / allowance 0.7148) | 24 / 0 / 0 | 24 / 0 / 0 | 1.630 | 46.444 (29.019) | 101.743 | **100.113** (`0.5416`) | 87.041 (`0.5401`) | `0` |
| `0.75` | `(0.375, 0.975)` | `regime_b2_track2a` | False | False | FAIL (residual / allowance 160.4494) | PASS (norm 0.6020 / 0.9750, residual / allowance 0.7297) | 24 / 0 / 0 | 24 / 0 / 0 | 4.655 | 18.571 (1.146) | 38.703 | **34.049** (`0.1847`) | 31.970 (`0.1989`) | `0` |
| `0.75` | `(0.375, 0.975)` | `regime_b2_track2b` | False | False | FAIL (residual / allowance 160.4494) | PASS (norm 0.6018 / 0.9750, residual / allowance 0.7148) | 24 / 0 / 0 | 24 / 0 / 0 | 1.630 | 46.285 (28.860) | 97.041 | **95.411** (`0.5161`) | 82.281 (`0.5106`) | `0` |
| `1.00` | `(0.500, 1.300)` | `regime_b2_track2a` | False | False | PASS (residual / allowance 0.0851) | PASS (norm 0.6020 / 1.3000, residual / allowance 0.7297) | 24 / 0 / 0 | 24 / 0 / 0 | 4.653 | 18.593 (1.168) | 39.091 | **34.439** (`0.1869`) | 32.442 (`0.2019`) | `0` |
| `1.00` | `(0.500, 1.300)` | `regime_b2_track2b` | False | False | PASS (residual / allowance 0.0851) | PASS (norm 0.6018 / 1.3000, residual / allowance 0.7148) | 24 / 0 / 0 | 24 / 0 / 0 | 1.628 | 46.320 (28.895) | 97.469 | **95.842** (`0.5185`) | 82.692 (`0.5131`) | `0` |
| `1.50` | `(0.750, 1.950)` | `regime_b2_track2a` | False | False | PASS (residual / allowance 0.0568) | PASS (norm 0.6020 / 1.9500, residual / allowance 0.7297) | 24 / 0 / 0 | 24 / 0 / 0 | 4.648 | 18.621 (1.196) | 39.858 | **35.210** (`0.1911`) | 33.265 (`0.2070`) | `0` |
| `1.50` | `(0.750, 1.950)` | `regime_b2_track2b` | False | False | PASS (residual / allowance 0.0568) | PASS (norm 0.6018 / 1.9500, residual / allowance 0.7148) | 24 / 0 / 0 | 24 / 0 / 0 | 1.626 | 46.431 (29.006) | 98.230 | **96.603** (`0.5226`) | 83.482 (`0.5180`) | `0` |
| `2.00` | `(1.000, 2.600)` | `regime_b2_track2a` | False | False | PASS (residual / allowance 0.0426) | PASS (norm 0.6020 / 2.6000, residual / allowance 0.7297) | 24 / 0 / 0 | 24 / 0 / 0 | 4.641 | 18.632 (1.207) | 40.615 | **35.975** (`0.1952`) | 33.977 (`0.2114`) | `0` |
| `2.00` | `(1.000, 2.600)` | `regime_b2_track2b` | False | False | PASS (residual / allowance 0.0426) | PASS (norm 0.6018 / 2.6000, residual / allowance 0.7148) | 24 / 0 / 0 | 24 / 0 / 0 | 1.625 | 46.447 (29.022) | 98.913 | **97.288** (`0.5263`) | 84.248 (`0.5228`) | `0` |

## 2. Adversarial Non-Smooth Cliff & Shear-Vortex Regime (`seed = 9100`) (`N = 576`, `steps = 60,000`, `tasks = 24`)

| `gamma` | `(B_q, B_theta)` | Track | Cost GoF Fallback | Transition GoF Fallback | Cost Witness | Transition Witness | Coarse Deployed `U` Oracle (Pass / Violation / Undecided) | Full Deployed `U` Oracle (Pass / Violation / Undecided) | Coarse `L` | Coarse `J` (`Reg`) | Coarse `U` | Coarse `W` (`W_ratio`) | Full `W` (`W_ratio`) | All Violations |
| ---: | :---: | :--- | :---: | :---: | :--- | :--- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `0.25` | `(0.170, 0.350)` | `regime_b2_track2a` | True | True | FAIL (residual / allowance 2201.1886) | FAIL (norm 0.3500 / 0.3500, residual / allowance 126.5367) | 24 / 0 / 0 | 24 / 0 / 0 | 7.006 | 17.087 (2.688) | 32.253 | **25.246** (`1.0153`) | 22.166 (`1.0160`) | `0` |
| `0.25` | `(0.170, 0.350)` | `regime_b2_track2b` | True | True | FAIL (residual / allowance 2201.1886) | FAIL (norm 0.3500 / 0.3500, residual / allowance 126.5519) | 24 / 0 / 0 | 24 / 0 / 0 | 7.013 | 17.109 (2.710) | 32.432 | **25.419** (`1.0204`) | 22.273 (`1.0192`) | `0` |
| `0.50` | `(0.340, 0.700)` | `regime_b2_track2a` | True | True | FAIL (residual / allowance 1098.0575) | FAIL (norm 0.7000 / 0.7000, residual / allowance 126.4067) | 24 / 0 / 0 | 24 / 0 / 0 | 7.006 | 17.087 (2.688) | 32.253 | **25.246** (`1.0153`) | 22.166 (`1.0160`) | `0` |
| `0.50` | `(0.340, 0.700)` | `regime_b2_track2b` | True | True | FAIL (residual / allowance 1098.0575) | FAIL (norm 0.7000 / 0.7000, residual / allowance 126.4371) | 24 / 0 / 0 | 24 / 0 / 0 | 7.013 | 17.109 (2.710) | 32.432 | **25.419** (`1.0204`) | 22.273 (`1.0192`) | `0` |
| `0.75` | `(0.510, 1.050)` | `regime_b2_track2a` | True | True | FAIL (residual / allowance 730.3471) | FAIL (norm 1.0500 / 1.0500, residual / allowance 126.2767) | 24 / 0 / 0 | 24 / 0 / 0 | 7.006 | 17.087 (2.688) | 32.253 | **25.246** (`1.0153`) | 22.166 (`1.0160`) | `0` |
| `0.75` | `(0.510, 1.050)` | `regime_b2_track2b` | True | True | FAIL (residual / allowance 730.3471) | FAIL (norm 1.0500 / 1.0500, residual / allowance 126.3223) | 24 / 0 / 0 | 24 / 0 / 0 | 7.013 | 17.109 (2.710) | 32.432 | **25.419** (`1.0204`) | 22.273 (`1.0192`) | `0` |
| `1.00` | `(0.680, 1.400)` | `regime_b2_track2a` | True | True | FAIL (residual / allowance 546.4919) | FAIL (norm 1.4000 / 1.4000, residual / allowance 126.1468) | 24 / 0 / 0 | 24 / 0 / 0 | 7.006 | 17.087 (2.688) | 32.253 | **25.246** (`1.0153`) | 22.166 (`1.0160`) | `0` |
| `1.00` | `(0.680, 1.400)` | `regime_b2_track2b` | True | True | FAIL (residual / allowance 546.4919) | FAIL (norm 1.4000 / 1.4000, residual / allowance 126.2076) | 24 / 0 / 0 | 24 / 0 / 0 | 7.013 | 17.109 (2.710) | 32.432 | **25.419** (`1.0204`) | 22.273 (`1.0192`) | `0` |
| `1.50` | `(1.020, 2.100)` | `regime_b2_track2a` | True | True | FAIL (residual / allowance 362.6367) | FAIL (norm 2.1000 / 2.1000, residual / allowance 125.8868) | 24 / 0 / 0 | 24 / 0 / 0 | 7.006 | 17.087 (2.688) | 32.253 | **25.246** (`1.0153`) | 22.166 (`1.0160`) | `0` |
| `1.50` | `(1.020, 2.100)` | `regime_b2_track2b` | True | True | FAIL (residual / allowance 362.6367) | FAIL (norm 2.1000 / 2.1000, residual / allowance 125.9780) | 24 / 0 / 0 | 24 / 0 / 0 | 7.013 | 17.109 (2.710) | 32.432 | **25.419** (`1.0204`) | 22.273 (`1.0192`) | `0` |
| `2.00` | `(1.360, 2.800)` | `regime_b2_track2a` | True | True | FAIL (residual / allowance 270.7091) | FAIL (norm 2.8000 / 2.8000, residual / allowance 125.6268) | 24 / 0 / 0 | 24 / 0 / 0 | 7.006 | 17.087 (2.688) | 32.253 | **25.246** (`1.0153`) | 22.166 (`1.0160`) | `0` |
| `2.00` | `(1.360, 2.800)` | `regime_b2_track2b` | True | True | FAIL (residual / allowance 270.7091) | FAIL (norm 2.8000 / 2.8000, residual / allowance 125.7484) | 24 / 0 / 0 | 24 / 0 / 0 | 7.013 | 17.109 (2.710) | 32.432 | **25.419** (`1.0204`) | 22.273 (`1.0192`) | `0` |
