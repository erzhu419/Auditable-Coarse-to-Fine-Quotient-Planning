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
