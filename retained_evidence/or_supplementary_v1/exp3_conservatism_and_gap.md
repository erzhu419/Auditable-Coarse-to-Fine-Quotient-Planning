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
