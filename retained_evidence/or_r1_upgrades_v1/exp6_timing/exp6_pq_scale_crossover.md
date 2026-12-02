# Experiment 6 — Large-Scale `PQ` vs. `FS-Krylov` & `Direct-SPLU` `(N, K)` Crossover Frontier (Frontier 3)

- **Mode**: `full` | **Workers**: `1` | **Elapsed**: `10365.92s`
- **Zero-Slack Interval Oracle**: **`0`** violations, **`0`** undecided (`14080` checks passed)
- **Structural witnesses** passed on `6/6` instances.

The shared statistical fit is timed once per instance. Solver setup includes sparse matrix assembly and, for each PQ arm, independent spectral decomposition and Schur setup. FS arms have zero portal setup time.

FS-Krylov policy synthesis is LU-free. The frozen verifier uses the same certification routine across all arms, with a shared sparse-direct backend. Certification time includes its transpose solve and any acceptance checks for one-round row-Bellman proposals.

## Scale `scale1_fulfillment_n2600` (`mean N = 2583.0`, `|Gamma|/N = 8.89%`, `PQ LUs = 2.24 MiB` vs `Direct-SPLU = 3.90 MiB`)

Mean shared statistical fit `6.4733 s`.

| Solver Arm | Solver Setup (s) | Portal Setup (s) | Synthesis Only (s) | Certification Evaluation (s) | Certified Policy (s) | Full Query (s) | Mean `J` | Mean `U` | Mean `W` | Viols |
| :--- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `PQ_0rd` | 0.420 | 0.418 | **0.1390** | 1.3213 | 1.4603 | 1.8319 | 22.132 | 30.894 | 20.254 | 0 |
| `FS_Krylov_0rd` | 0.002 | 0.000 | **0.0521** | 1.3208 | 1.3729 | 1.7446 | 22.128 | 30.900 | 20.259 | 0 |
| `Direct_SPLU_0rd` | 0.002 | 0.000 | **0.0363** | 1.3202 | 1.3565 | 1.7281 | 22.128 | 30.900 | 20.259 | 0 |
| `PQ_1rd` | 0.419 | 0.417 | **0.5539** | 2.0766 | 2.6304 | 3.0020 | 22.599 | 30.206 | 19.566 | 0 |
| `FS_1rd` | 0.002 | 0.000 | **0.4508** | 2.0766 | 2.5274 | 2.8990 | 22.596 | 30.205 | 19.564 | 0 |

### Crossover Query Count `K*(N)` & Multi-Query Speedup Ratios

`K*` marks the smallest inclusive break-even count for persistent overtake (`PQ` at least as fast per query); `K_max` marks the inclusive upper endpoint of a finite winning window (`K = 1 .. K_max`).

| Pairing | Regime | Exact `K*` | Exact `K_max` | Speedup `K=24` | Speedup `K=100` | Speedup `K=500` | Asymptotic |
| :--- | :--- | ---: | ---: | ---: | ---: | ---: | ---: |
| PQ (0-rd) vs FS-Krylov (0-rd) [Synth] | `never_faster` | **—** | **—** | 0.334x | 0.364x | **0.373x** | 0.375x |
| PQ (0-rd) vs Direct-SPLU (0-rd) [Synth] | `never_faster` | **—** | **—** | 0.232x | 0.254x | **0.260x** | 0.261x |
| PQ (1-rd) vs FS (1-rd) [Synth] | `never_faster` | **—** | **—** | 0.789x | 0.808x | **0.813x** | 0.814x |
| PQ (0-rd) vs FS-Krylov (0-rd) [Cert] | `never_faster` | **—** | **—** | 0.940x | 0.940x | **0.940x** | 0.940x |
| PQ (0-rd) vs Direct-SPLU (0-rd) [Cert] | `never_faster` | **—** | **—** | 0.931x | 0.929x | **0.929x** | 0.929x |
| PQ (1-rd) vs FS (1-rd) [Cert] | `never_faster` | **—** | **—** | 0.959x | 0.960x | **0.961x** | 0.961x |
| PQ (0-rd) vs FS (1-rd) [Full Query] | `always_faster` | **1** | **—** | 1.495x | 1.559x | **1.578x** | 1.583x |

## Scale `scale2_cave3d_38cubed_n15600` (`mean N = 15586.5`, `|Gamma|/N = 3.84%`, `PQ LUs = 52.85 MiB` vs `Direct-SPLU = 77.73 MiB`)

Mean shared statistical fit `31.4971 s`.

| Solver Arm | Solver Setup (s) | Portal Setup (s) | Synthesis Only (s) | Certification Evaluation (s) | Certified Policy (s) | Full Query (s) | Mean `J` | Mean `U` | Mean `W` | Viols |
| :--- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `PQ_0rd` | 3.326 | 3.321 | **0.5223** | 7.8580 | 8.3803 | 11.6641 | 19.827 | 42.293 | 37.146 | 0 |
| `FS_Krylov_0rd` | 0.006 | 0.000 | **0.4356** | 7.9093 | 8.3450 | 11.6288 | 20.001 | 42.266 | 37.118 | 0 |
| `Direct_SPLU_0rd` | 0.006 | 0.000 | **0.4361** | 7.9007 | 8.3368 | 11.6207 | 20.001 | 42.266 | 37.118 | 0 |
| `PQ_1rd` | 3.324 | 3.318 | **2.9130** | 12.3133 | 15.2263 | 18.5101 | 25.687 | 40.140 | 34.992 | 0 |
| `FS_1rd` | 0.006 | 0.000 | **2.8262** | 12.2447 | 15.0709 | 18.3547 | 25.654 | 40.080 | 34.932 | 0 |

### Crossover Query Count `K*(N)` & Multi-Query Speedup Ratios

`K*` marks the smallest inclusive break-even count for persistent overtake (`PQ` at least as fast per query); `K_max` marks the inclusive upper endpoint of a finite winning window (`K = 1 .. K_max`).

| Pairing | Regime | Exact `K*` | Exact `K_max` | Speedup `K=24` | Speedup `K=100` | Speedup `K=500` | Asymptotic |
| :--- | :--- | ---: | ---: | ---: | ---: | ---: | ---: |
| PQ (0-rd) vs FS-Krylov (0-rd) [Synth] | `never_faster` | **—** | **—** | 0.660x | 0.784x | **0.824x** | 0.834x |
| PQ (0-rd) vs Direct-SPLU (0-rd) [Synth] | `never_faster` | **—** | **—** | 0.660x | 0.785x | **0.824x** | 0.835x |
| PQ (1-rd) vs FS (1-rd) [Synth] | `never_faster` | **—** | **—** | 0.926x | 0.959x | **0.968x** | 0.970x |
| PQ (0-rd) vs FS-Krylov (0-rd) [Cert] | `never_faster` | **—** | **—** | 0.982x | 0.992x | **0.995x** | 0.996x |
| PQ (0-rd) vs Direct-SPLU (0-rd) [Cert] | `never_faster` | **—** | **—** | 0.982x | 0.991x | **0.994x** | 0.995x |
| PQ (1-rd) vs FS (1-rd) [Cert] | `never_faster` | **—** | **—** | 0.982x | 0.988x | **0.989x** | 0.990x |
| PQ (0-rd) vs FS (1-rd) [Full Query] | `always_faster` | **1** | **—** | 1.500x | 1.554x | **1.570x** | 1.574x |

## Scale `scale3_cave3d_47cubed_n30000` (`mean N = 29973.5`, `|Gamma|/N = 2.95%`, `PQ LUs = 165.23 MiB` vs `Direct-SPLU = 228.94 MiB`)

Mean shared statistical fit `86.9706 s`.

| Solver Arm | Solver Setup (s) | Portal Setup (s) | Synthesis Only (s) | Certification Evaluation (s) | Certified Policy (s) | Full Query (s) | Mean `J` | Mean `U` | Mean `W` | Viols |
| :--- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `PQ_0rd` | 9.993 | 9.984 | **1.2959** | 16.0777 | 17.3736 | 26.0924 | 24.240 | 50.531 | 43.570 | 0 |
| `FS_Krylov_0rd` | 0.010 | 0.000 | **0.9868** | 16.1122 | 17.0991 | 25.8178 | 23.884 | 50.593 | 43.632 | 0 |
| `Direct_SPLU_0rd` | 0.010 | 0.000 | **1.3513** | 16.1156 | 17.4668 | 26.1856 | 23.884 | 50.593 | 43.632 | 0 |
| `PQ_1rd` | 10.019 | 10.010 | **6.1746** | 25.1330 | 31.3076 | 40.0263 | 30.688 | 48.054 | 41.093 | 0 |
| `FS_1rd` | 0.010 | 0.000 | **6.2251** | 25.1569 | 31.3820 | 40.1007 | 31.058 | 48.021 | 41.060 | 0 |

### Crossover Query Count `K*(N)` & Multi-Query Speedup Ratios

`K*` marks the smallest inclusive break-even count for persistent overtake (`PQ` at least as fast per query); `K_max` marks the inclusive upper endpoint of a finite winning window (`K = 1 .. K_max`).

| Pairing | Regime | Exact `K*` | Exact `K_max` | Speedup `K=24` | Speedup `K=100` | Speedup `K=500` | Asymptotic |
| :--- | :--- | ---: | ---: | ---: | ---: | ---: | ---: |
| PQ (0-rd) vs FS-Krylov (0-rd) [Synth] | `never_faster` | **—** | **—** | 0.577x | 0.707x | **0.750x** | 0.762x |
| PQ (0-rd) vs Direct-SPLU (0-rd) [Synth] | `overtakes_at_K_star` | **181** | **—** | 0.789x | 0.968x | **1.027x** | 1.043x |
| PQ (1-rd) vs FS (1-rd) [Synth] | `overtakes_at_K_star` | **199** | **—** | 0.944x | 0.992x | **1.005x** | 1.008x |
| PQ (0-rd) vs FS-Krylov (0-rd) [Cert] | `never_faster` | **—** | **—** | 0.968x | 0.980x | **0.983x** | 0.984x |
| PQ (0-rd) vs Direct-SPLU (0-rd) [Cert] | `overtakes_at_K_star` | **108** | **—** | 0.985x | 1.000x | **1.004x** | 1.005x |
| PQ (1-rd) vs FS (1-rd) [Cert] | `overtakes_at_K_star` | **135** | **—** | 0.990x | 0.999x | **1.002x** | 1.002x |
| PQ (0-rd) vs FS (1-rd) [Full Query] | `always_faster` | **1** | **—** | 1.451x | 1.514x | **1.532x** | 1.537x |
