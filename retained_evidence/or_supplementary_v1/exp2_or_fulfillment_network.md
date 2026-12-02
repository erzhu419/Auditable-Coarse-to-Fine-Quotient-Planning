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
