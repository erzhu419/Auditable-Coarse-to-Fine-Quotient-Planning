# Experiment 8 — Standalone End-to-End Structural Row-Projected Planner (`Struct-Row-RDP`, Frontier 4B)

- **Mode**: `full` | **Elapsed**: `3326.89s`
- **Zero-Slack Interval Oracle**: **`0`** violations, **`0`** undecided (`24000` checks passed)
- **Structural witnesses** `PASS` (cost and transition for every scheduled network)
- **Overall verification** `PASS`

`U_struct_row` is the frozen `s`-rectangular Bellman-KL upper bound. It uses the row-wise minimum of the Box and KL upper operators, which upper-bounds the Bellman operator over their exact row intersection. Each arm starts with a cold portal cache.

## Six-Hub Stochastic Fulfillment Network Suite (`seeds=[7000, 7001, 7002, 7003]`, `mean N=2578.8`, `64` queries)

| End-to-End Planner | Synthesis | Mean `L` | Mean `J` (`Regret`) | Mean `U` (`U_glob`) | Mean `W` | `MAP` Sel. | Query (ms) | Viols |
| :--- | :---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `Tabular-RDP` | PQ | 5.239 | 29.991 (8.955) | 60.881 (60.881) | **55.642** | 0.0% | 878.3 | 0 |
| `Tabular-RDP` | FS | 5.239 | 24.373 (3.337) | 55.801 (55.801) | **50.562** | 0.0% | 2059.6 | 0 |
| `Struct-Row-RDP (Matched)` | PQ | 10.411 | 22.079 (1.043) | 33.024 (N/A) | **22.613** | 56.2% | 2343.5 | 0 |
| `Struct-Row-RDP (Matched)` | FS | 10.411 | 21.900 (0.864) | 32.177 (N/A) | **21.766** | 0.0% | 4936.5 | 0 |
| `Struct-Row-RDP (Bellman-polished)` | PQ | 10.411 | 21.863 (0.827) | 32.168 (N/A) | **21.757** | 60.9% | 5655.5 | 0 |
| `Struct-Row-RDP (Bellman-polished)` | FS | 10.411 | 21.862 (0.826) | 32.167 (N/A) | **21.756** | 59.4% | 7721.8 | 0 |
| `KG-Global (Coupled)` | PQ | 10.411 | 21.296 (0.260) | 29.960 (29.960) | **19.549** | 84.4% | 2717.2 | 0 |
| `KG-Global (Coupled)` | FS | 10.411 | 21.900 (0.864) | 29.289 (29.289) | **18.878** | 0.0% | 5268.8 | 0 |

### Matched-Pool Attribution (`Tabular-RDP -> Struct-Row-RDP (Matched) -> KG-Global`)

The matched Struct-Row-RDP and KG-Global arms evaluate the same candidate policies to isolate the effect of occupancy coupling.

| Progression Arm | `W(SR)/W(Tab)` | `W(KG)/W(SR)` | `W(KG)/W(Tab)` | Prior Gain (`Share`) | Coupling Gain (`Share`) | Coupling `%` vs SR | Policy Div. Rate | `ΔJ (SR - KG)` |
| :--- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| PQ (Matched 0-rd) | 0.4064 | **0.8645** | **0.3513** | 33.029 (91.5%) | **3.064** (8.5%) | **13.55%** | 28.1% | 0.783 |
| FS (Matched) | 0.4305 | **0.8673** | **0.3734** | 28.797 (90.9%) | **2.888** (9.1%) | **13.27%** | 0.0% | 0.000 |

### Bellman-polished comparison with `KG-Global`

Both anchors receive a finite polishing budget. PQ has a 1-round budget per anchor. FS has a 2-round budget below 5,000 states and a 1-round budget otherwise. Differences reflect candidate generation as well as upper-bound evaluation.

| Synthesis | Mean `W(polished)` | Mean `W(KG)` | `W(KG)/W(polished)` | Policy Divergence | `ΔJ (polished - KG)` |
| :--- | ---: | ---: | ---: | ---: | ---: |
| PQ | 21.757 | 19.549 | 0.8985 | 100.0% | 0.567 |
| FS | 21.756 | 18.878 | 0.8677 | 59.4% | -0.038 |

## 3D Multi-Chamber Bottleneck Development Cohort (`seeds=[5000, 5001, 5002, 5003]`, `mean N=15608.2`, `96` queries)

| End-to-End Planner | Synthesis | Mean `L` | Mean `J` (`Regret`) | Mean `U` (`U_glob`) | Mean `W` | `MAP` Sel. | Query (ms) | Viols |
| :--- | :---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `Tabular-RDP` | PQ | 1.213 | 64.104 (44.144) | 210.647 (210.647) | **209.434** | 0.0% | 5875.6 | 0 |
| `Tabular-RDP` | FS | 1.213 | 51.033 (31.073) | 185.642 (185.642) | **184.430** | 0.0% | 9359.4 | 0 |
| `Struct-Row-RDP (Matched)` | PQ | 5.390 | 33.595 (13.635) | 57.853 (N/A) | **52.463** | 0.0% | 11518.6 | 0 |
| `Struct-Row-RDP (Matched)` | FS | 5.390 | 27.521 (7.561) | 54.995 (N/A) | **49.605** | 0.0% | 18968.1 | 0 |
| `Struct-Row-RDP (Bellman-polished)` | PQ | 5.390 | 27.554 (7.594) | 55.006 (N/A) | **49.616** | 0.0% | 26778.9 | 0 |
| `Struct-Row-RDP (Bellman-polished)` | FS | 5.390 | 27.521 (7.561) | 54.995 (N/A) | **49.605** | 0.0% | 26478.4 | 0 |
| `KG-Global (Coupled)` | PQ | 5.390 | 21.347 (1.387) | 44.259 (44.259) | **38.869** | 84.4% | 14969.2 | 0 |
| `KG-Global (Coupled)` | FS | 5.390 | 27.003 (7.043) | 42.181 (42.181) | **36.792** | 5.2% | 22265.7 | 0 |

### Matched-Pool Attribution (`Tabular-RDP -> Struct-Row-RDP (Matched) -> KG-Global`)

The matched Struct-Row-RDP and KG-Global arms evaluate the same candidate policies to isolate the effect of occupancy coupling.

| Progression Arm | `W(SR)/W(Tab)` | `W(KG)/W(SR)` | `W(KG)/W(Tab)` | Prior Gain (`Share`) | Coupling Gain (`Share`) | Coupling `%` vs SR | Policy Div. Rate | `ΔJ (SR - KG)` |
| :--- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| PQ (Matched 0-rd) | 0.2505 | **0.7409** | **0.1856** | 156.971 (92.0%) | **13.594** (8.0%) | **25.91%** | 84.4% | 12.247 |
| FS (Matched) | 0.2690 | **0.7417** | **0.1995** | 134.825 (91.3%) | **12.813** (8.7%) | **25.83%** | 5.2% | 0.518 |

### Bellman-polished comparison with `KG-Global`

Both anchors receive a finite polishing budget. PQ has a 1-round budget per anchor. FS has a 2-round budget below 5,000 states and a 1-round budget otherwise. Differences reflect candidate generation as well as upper-bound evaluation.

| Synthesis | Mean `W(polished)` | Mean `W(KG)` | `W(KG)/W(polished)` | Policy Divergence | `ΔJ (polished - KG)` |
| :--- | ---: | ---: | ---: | ---: | ---: |
| PQ | 49.616 | 38.869 | 0.7834 | 100.0% | 6.206 |
| FS | 49.605 | 36.792 | 0.7417 | 5.2% | 0.518 |
