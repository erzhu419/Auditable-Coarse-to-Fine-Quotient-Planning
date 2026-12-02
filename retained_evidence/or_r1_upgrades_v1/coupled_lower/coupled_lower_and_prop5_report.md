# Frontiers 1A & 2: Non-Rectangular Lower Certification, Asymmetry, & Proposition 5 Constrained-Policy Report

- Mode: `full` | Wall clock: `214.02s`
- Zero-slack oracle checks: **`1024` passed, `0` violations, `0` undecided**
- Oracle and structural witness gate: **PASS**

| Domain | Seed | Cost witness | Transition witness |
| :--- | ---: | :--- | :--- |
| ucorridor | 9000 | PASS | PASS |
| ucorridor | 9001 | PASS | PASS |
| ucorridor | 9002 | PASS | PASS |
| ucorridor | 9003 | PASS | PASS |
| fulfillment | 7000 | PASS | PASS |
| fulfillment | 7001 | PASS | PASS |
| fulfillment | 7002 | PASS | PASS |
| fulfillment | 7003 | PASS | PASS |
| cave3d | 5000 | PASS | PASS |
| cave3d | 5001 | PASS | PASS |

## Part A — Frontier 1A: Non-Rectangular Lower Bound (`L_base -> L_intersect -> L_coupled`) & Spectral Asymmetry

`L_intersect = max(L_base, L_box_cap_kg_kl, L_box_cap_tab_kl)`. Separate solves certify the Box-and-KG-Row-KL and Box-and-Tabular-Row-KL bounds. Their maximum with the baseline uses the existing joint confidence event without extra `delta`.

At each mixed-`alpha` vertex, optimizing the two terms of the sum-of-logarithms Bellman operator independently gives the safe lower relaxation `T_relaxed <= T_shared`. With `q_eff >= q_0 > 0`, a Hölder-based subsolution correction certifies `L_cert(v) <= G_alpha(v)` without assuming a Banach sup-norm contraction.

On the evaluated high-dimensional RKHS instances, small projected subspaces capture only a small fraction of the whitened transition feature energy. The large certified orthogonal remainder limits the tightness of the polytope relaxation. Fixed-policy upper evaluation uses a single occupancy-weighted parameter direction. Once the occupancy vector and certificate factors are available, the parameter-space support-function computation costs `O(p^2)`.

| Regime | `p_theta` | `d_eff(P)` | Top-3 Energy | Queries | Mean `V*` | Mean `L_base` | Mean `L_intersect` | Mean `L_coupled` | Gain vs `L_base` | Trans-Gap Closed |
| :--- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `U-Corridor (Low-Dim Drift)` | 3 | 1.93 | 100.0% | 16 | 39.754 | 19.255 | 19.274 | **20.743** | **+1.488** | **34.3%** |
| `Six-Hub Fulfillment (RKHS)` | 49 | 38.36 | 14.6% | 32 | 23.533 | 11.689 | 11.749 | **11.749** | +0.0607 | — (high `d_eff`) |
| `3D Multi-Chamber (RKHS)` | 49 | 39.44 | 13.2% | 16 | 13.898 | 4.016 | 4.030 | **4.030** | +0.0139 | — (high `d_eff`) |

## Part B — Frontier 2: Proposition 5 Constrained Operational Policy Certification (`pi in Pi_ops`)

The expediting cap `pi_ij <= kappa * P_hat_ij` limits each routing probability to 1.5 or 2 times its nominal value. The conservative mixing rule gives the nominal policy weight 0.35 and the SPQL policy weight 0.65. The Tabular `+inf` column reports the observed frequency on the evaluated instances.

### Six-Hub Fulfillment

| Constrained Policy Class | Binding Rows | Mean `J_true` | Tabular `+inf` | Mean `U_struct_row` | Mean `U_global` | `U` Gain vs Struct-Row | Overest. Reduction | Viols |
| :--- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `Expediting-Cap (1.5x nominal)` | 87.0% | 40.816 | 32/32 | 69.776 | **62.724** | **9.33%** | **22.4%** | 0 |
| `Expediting-Cap (2.0x nominal)` | 55.2% | 28.109 | 32/32 | 46.407 | **41.624** | **9.78%** | **24.9%** | 0 |
| `Blocked-Corridor Curfew` | 99.5% | 60.316 | 32/32 | 99.493 | **83.481** | **14.75%** | **40.3%** | 0 |
| `Conservative Operational Blend (beta=0.35)` | 100.0% | 26.620 | 32/32 | 44.225 | **39.802** | **9.20%** | **23.2%** | 0 |

### 3D Multi-Chamber

| Constrained Policy Class | Binding Rows | Mean `J_true` | Tabular `+inf` | Mean `U_struct_row` | Mean `U_global` | `U` Gain vs Struct-Row | Overest. Reduction | Viols |
| :--- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `Expediting-Cap (1.5x nominal)` | 48.6% | 15.317 | 16/16 | 48.041 | **34.718** | **26.43%** | **38.8%** | 0 |
| `Expediting-Cap (2.0x nominal)` | 12.2% | 14.188 | 16/16 | 40.641 | **30.001** | **24.80%** | **38.1%** | 0 |
| `Blocked-Corridor Curfew` | 99.2% | 169.944 | 16/16 | 341.044 | **259.992** | **22.95%** | **47.1%** | 0 |
| `Conservative Operational Blend (beta=0.35)` | 100.0% | 15.663 | 16/16 | 53.188 | **38.023** | **26.82%** | **38.1%** | 0 |
