# Experiment 9 — Stochastic Sioux Falls Congestion-Routing SSP (`Public OR Topology`)

- **Mode**: `full` | **Canonical Topology**: `24` nodes, `76` directed links (`38` bidirectional corridors, exact 76-link quotient = `True`)
- **Lifted State Space**: `N = 2,498` states (`170` corridor boundary portals = `6.81%`; spectral vertex separator `|Gamma| = 34`, **`|Gamma| / N = 0.0136`**; empirical `|Gamma| / N = 0.0126`)
- **Logging Protocol**: seeds `[9000, 9001, 9002, 9003]` x `240,000` transitions/seed | **`64`** cross-city O-D queries (`mean V* = 20.574`)
- **Zero-Slack Oracle**: **`0`** violations, **`0`** undecided (`10816` checks passed) | Wall-clock `331.12s`
- **Verification** PASS | All structural witnesses passed = `True`
- **Key Width Ratios**: `KG-Known (PQ) / Tabular-RDP (known, PQ)` = **`0.4872`** | `KG-Known (PQ) / Row-KL RDP (2-rd)` = **`0.4648`** | `KG-Radius (PQ) / Tabular-RDP (radius, PQ)` = **`0.8412`**

## Ambiguity & Coarsening Hierarchy

| Method | Planner | Mean `L` | Mean `J` (`Regret`) | Mean `U` (`U_glob`) | Mean `W` | Init (ms) | Query (ms) | Viols |
| :--- | :---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `Plug-In CE` *(uncertified)* | FS | — | 21.225 (0.651) | — | — | 4.4 | 2.2 | — |
| `Row-KL RDP (2-rd)` *(s-rect)* | FS | 0.180 | 23.501 (2.927) | 54.293 (—) | 54.113 | 6190.7 | 1119.2 | 0 |
| `Tabular-RDP (known)` | PQ | 5.371 | 27.683 (7.109) | 56.997 (56.997) | **51.625** | 3715.0 | 713.8 | 0 |
| `Tabular-RDP (known)` | FS | 5.371 | 24.022 (3.447) | 54.401 (54.401) | **49.030** | 3715.0 | 1074.3 | 0 |
| `Tabular-RDP (radius)` | PQ | 3.637 | 27.693 (7.119) | 57.086 (57.086) | **53.449** | 6280.6 | 1840.4 | 0 |
| `Tabular-RDP (radius)` | FS | 3.637 | 24.028 (3.454) | 54.485 (54.485) | **50.848** | 6280.6 | 2301.1 | 0 |
| `KG-Radius (50/50)` | PQ | 3.078 | 25.690 (5.116) | 48.042 (48.079) | **44.964** | 8999.4 | 4103.7 | 0 |
| `KG-Radius (50/50)` | FS | 3.078 | 25.521 (4.947) | 46.647 (46.695) | **43.569** | 8999.4 | 4960.4 | 0 |
| `KG-Known` | PQ | 8.532 | 22.706 (2.132) | 33.682 (33.682) | **25.150** | 8188.4 | 2456.1 | 0 |
| `KG-Known` | FS | 8.532 | 22.386 (1.811) | 33.168 (33.168) | **24.636** | 8188.4 | 3700.5 | 0 |

## Honest Post-Seal Finite-Feature Structural Witnesses

| Method | Cost `||w*||_2 <= B_q` | Max Cost Residual | Trans `||theta*||_{Lambda_0} <= B_theta` | Max Logit Residual `<= eps_logit` | Checked Edges | Status |
| :--- | ---: | ---: | ---: | ---: | ---: | :---: |
| `KG-Radius (50/50)` | `0.1831 <= 0.50` | `0.000002` | `0.6509 <= 1.30` | `0.004479 <= 0.028` | `11,134` | PASS |
| `KG-Known` | `0.1831 <= 0.50` | `0.000002` | `0.6460 <= 1.30` | `0.004477 <= 0.028` | `11,560` | PASS |

## Same-Policy Upper-Bound Attribution (`U_tabular_row -> U_struct_row -> U_global`)

| Method | Planner | Queries | Tabular Finite / +∞ | Struct->Global Pairs | Mean `U_struct_row` | Mean `U_global` | Mean Occupancy Gain (%) |
| :--- | :---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `KG-Radius (50/50)` | PQ | 64 | 64 / 0 | 64 | 51.783 | 48.079 | **3.705** (6.95%) |
| `KG-Radius (50/50)` | FS | 64 | 64 / 0 | 64 | 50.650 | 46.695 | **3.955** (7.59%) |
| `KG-Known` | PQ | 64 | 0 / 64 | 64 | 39.791 | 33.682 | **6.109** (14.66%) |
| `KG-Known` | FS | 64 | 0 / 64 | 64 | 38.734 | 33.168 | **5.567** (13.69%) |
