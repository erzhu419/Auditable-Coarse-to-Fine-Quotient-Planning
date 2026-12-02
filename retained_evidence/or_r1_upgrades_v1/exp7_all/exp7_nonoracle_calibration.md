# Experiment 7 (Frontier 4A) — Non-Oracle Prefix-Holdout + Asymmetric Safety-Factor Calibration

- **Mode**: `full` | **Split**: `20%` Prefix Calibration / `80%` Disjoint Suffix Certification | **`kappa_safe`**: `[1.25, 1.5, 2.0]`
- **Zero-Slack Oracle**: **`0`** violations, **`0`** undecided (`109824` checks passed) in `1427.46s`

**Run verified** `True`. Both tracks at kappa ≥ 1.50 on Smooth 3D and Fulfillment require structural verification. The 1.25 control permits unverified premises. Calibrated Cliff arms require a verified fallback.

Let C denote containment of truth by the calibrated structural prior and E certificate validity. Under the frozen certificate's suffix sampling assumptions and component budgets, Pr(C cap E^c) <= delta. Track 2B uses the full suffix for cost and the post-warmup suffix for transition inference. The implication supplies no coverage probability conditional on an observed witness pass. Unconditional failure satisfies Pr(E^c) <= delta + Pr(C^c), and prefix tuning and GoF leave Pr(C^c) uncontrolled. Two fields agreeing where the logger visits can have identical logging laws and different values at an unvisited deployment state. A uniformly valid bound must allow both values.

The cost truncation allowance uses the median absolute held-out state-mean residual, inflated by `kappa_safe` up to 5% of the bounded cost range.

| Post-seal arm status | Count |
| :--- | ---: |
| `assumption_verified_structural` | 103 |
| `verified_fallback` | 28 |
| `empirical_unverified_premises` | 1 |
| `invalid_bound_detected` | 0 |
| `oracle_undecided` | 0 |
| `execution_incomplete` | 0 |

Tabular references have no required structural witnesses and satisfy the witness criterion vacuously.

Rates and widths use 12 logging streams. Each observation averages the two tracks within a stream. Each track width averages its queries. Tables give equal-weight means and sample standard deviations across streams. The overall spread includes differences between the fixed environments. A sample standard deviation requires at least two streams.

| Environment | Kappa | Streams | PQ width | FS width | Witness pass | GoF pass | Fallback | Oracle pass |
| :--- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| All | 1.25 | 12 | 46.919 ± 31.190 | 43.005 ± 28.909 | 0.625 ± 0.483 | 0.667 ± 0.492 | 0.333 ± 0.492 | 1.000 ± 0.000 |
| All | 1.5 | 12 | 48.358 ± 32.121 | 44.023 ± 29.261 | 0.667 ± 0.492 | 0.667 ± 0.492 | 0.333 ± 0.492 | 1.000 ± 0.000 |
| All | 2.0 | 12 | 51.251 ± 34.324 | 47.114 ± 31.836 | 0.667 ± 0.492 | 0.667 ± 0.492 | 0.333 ± 0.492 | 1.000 ± 0.000 |
| smooth_3d_seed_5000 | 1.25 | 4 | 89.048 ± 1.841 | 82.062 ± 2.925 | 0.875 ± 0.250 | 1.000 ± 0.000 | 0.000 ± 0.000 | 1.000 ± 0.000 |
| smooth_3d_seed_5000 | 1.5 | 4 | 91.791 ± 2.099 | 83.601 ± 2.351 | 1.000 ± 0.000 | 1.000 ± 0.000 | 0.000 ± 0.000 | 1.000 ± 0.000 |
| smooth_3d_seed_5000 | 2.0 | 4 | 97.689 ± 2.556 | 90.159 ± 2.940 | 1.000 ± 0.000 | 1.000 ± 0.000 | 0.000 ± 0.000 | 1.000 ± 0.000 |
| fulfillment_seed_7000 | 1.25 | 4 | 23.597 ± 0.391 | 22.155 ± 0.410 | 1.000 ± 0.000 | 1.000 ± 0.000 | 0.000 ± 0.000 | 1.000 ± 0.000 |
| fulfillment_seed_7000 | 1.5 | 4 | 25.171 ± 0.419 | 23.671 ± 0.415 | 1.000 ± 0.000 | 1.000 ± 0.000 | 0.000 ± 0.000 | 1.000 ± 0.000 |
| fulfillment_seed_7000 | 2.0 | 4 | 27.952 ± 0.605 | 26.386 ± 0.541 | 1.000 ± 0.000 | 1.000 ± 0.000 | 0.000 ± 0.000 | 1.000 ± 0.000 |
| adversarial_cliff_seed_9100 | 1.25 | 4 | 28.113 ± 0.191 | 24.797 ± 0.134 | 0.000 ± 0.000 | 0.000 ± 0.000 | 1.000 ± 0.000 | 1.000 ± 0.000 |
| adversarial_cliff_seed_9100 | 1.5 | 4 | 28.113 ± 0.191 | 24.797 ± 0.134 | 0.000 ± 0.000 | 0.000 ± 0.000 | 1.000 ± 0.000 | 1.000 ± 0.000 |
| adversarial_cliff_seed_9100 | 2.0 | 4 | 28.113 ± 0.191 | 24.797 ± 0.134 | 0.000 ± 0.000 | 0.000 ± 0.000 | 1.000 ± 0.000 | 1.000 ± 0.000 |

## smooth_3d_seed_5000, logging seed 15301

States `15604`, queries `24`, prefix steps `92000`, suffix steps `368000`.

| Arm | Post-seal status | Prior (Bq, eps_q, Bθ, eps_logit) | Roughness warning | GoF fallback (cost/trans) | Witness (cost/trans) | Logit residual / budget | PQ L | PQ J (regret) | PQ U | PQ W (vs tabular) | FS W (vs tabular) | Violations |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | ---: | ---: | ---: | ---: | ---: | ---: |
| `tabular_known_100pct_T` | `assumption_verified_structural` | N/A, N/A, N/A, N/A | — | False/False | —/— | N/A / N/A | 1.073 | 56.883 (39.458) | 186.928 | 185.855 (N/A) | 163.252 (N/A) | 0 |
| `tabular_radius_100pct_T` | `assumption_verified_structural` | N/A, N/A, N/A, N/A | — | False/False | —/— | N/A / N/A | 1.071 | 56.915 (39.490) | 187.488 | 186.417 (N/A) | 163.720 (N/A) | 0 |
| `tabular_known_suffix_T` | `assumption_verified_structural` | N/A, N/A, N/A, N/A | — | False/False | —/— | N/A / N/A | 1.001 | 59.097 (41.672) | 212.226 | 211.224 (N/A) | 183.942 (N/A) | 0 |
| `tabular_radius_suffix_T` | `assumption_verified_structural` | N/A, N/A, N/A, N/A | — | False/False | —/— | N/A / N/A | 1.000 | 59.127 (41.702) | 212.902 | 211.902 (N/A) | 184.498 (N/A) | 0 |
| `fixed_default_2a_100pct_T` | `assumption_verified_structural` | 0.5000, 0.0000, 1.3000, 0.0280 | — | False/False | True/True | 0.02043 / 0.02800 | 4.639 | 18.239 (0.814) | 39.368 | 34.728 (N/A) | 32.814 (N/A) | 0 |
| `cal_2a_kappa_1.25` | `assumption_verified_structural` | 0.5630, 0.0034, 0.8740, 0.0222 | False | False/False | True/True | 0.02043 / 0.02219 | 4.932 | 17.703 (0.278) | 38.181 | 33.249 (0.1789) | 32.243 (0.1975) | 0 |
| `cal_2b_kappa_1.25` | `assumption_verified_structural` | 0.5630, 0.0034, 2.9738, 0.0491 | False | False/False | True/True | 0.02035 / 0.04911 | 0.967 | 53.286 (35.861) | 149.872 | 148.905 (0.7988) | 137.821 (0.8418) | 0 |
| `cal_2a_kappa_1.5` | `assumption_verified_structural` | 0.6756, 0.0041, 1.0487, 0.0266 | False | False/False | True/True | 0.02043 / 0.02663 | 4.540 | 17.971 (0.546) | 40.610 | 36.070 (0.1941) | 34.426 (0.2109) | 0 |
| `cal_2b_kappa_1.5` | `assumption_verified_structural` | 0.6756, 0.0041, 3.5000, 0.0589 | False | False/False | True/True | 0.02035 / 0.05894 | 0.927 | 53.255 (35.830) | 153.163 | 152.236 (0.8166) | 139.274 (0.8507) | 0 |
| `cal_2a_kappa_2.0` | `assumption_verified_structural` | 0.9007, 0.0055, 1.3983, 0.0355 | False | False/False | True/True | 0.02043 / 0.03550 | 3.823 | 21.575 (4.150) | 45.464 | 41.642 (0.2241) | 38.766 (0.2375) | 0 |
| `cal_2b_kappa_2.0` | `assumption_verified_structural` | 0.9007, 0.0055, 3.5000, 0.0786 | False | False/False | True/True | 0.02035 / 0.07858 | 0.832 | 53.128 (35.703) | 160.452 | 159.620 (0.8563) | 150.153 (0.9171) | 0 |

## smooth_3d_seed_5000, logging seed 15302

States `15604`, queries `24`, prefix steps `92000`, suffix steps `368000`.

| Arm | Post-seal status | Prior (Bq, eps_q, Bθ, eps_logit) | Roughness warning | GoF fallback (cost/trans) | Witness (cost/trans) | Logit residual / budget | PQ L | PQ J (regret) | PQ U | PQ W (vs tabular) | FS W (vs tabular) | Violations |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | ---: | ---: | ---: | ---: | ---: | ---: |
| `tabular_known_100pct_T` | `assumption_verified_structural` | N/A, N/A, N/A, N/A | — | False/False | —/— | N/A / N/A | 1.074 | 56.322 (38.897) | 185.436 | 184.362 (N/A) | 161.248 (N/A) | 0 |
| `tabular_radius_100pct_T` | `assumption_verified_structural` | N/A, N/A, N/A, N/A | — | False/False | —/— | N/A / N/A | 1.073 | 56.359 (38.934) | 185.991 | 184.918 (N/A) | 161.704 (N/A) | 0 |
| `tabular_known_suffix_T` | `assumption_verified_structural` | N/A, N/A, N/A, N/A | — | False/False | —/— | N/A / N/A | 0.992 | 59.237 (41.812) | 211.751 | 210.759 (N/A) | 184.204 (N/A) | 0 |
| `tabular_radius_suffix_T` | `assumption_verified_structural` | N/A, N/A, N/A, N/A | — | False/False | —/— | N/A / N/A | 0.991 | 59.268 (41.843) | 212.430 | 211.439 (N/A) | 184.769 (N/A) | 0 |
| `fixed_default_2a_100pct_T` | `assumption_verified_structural` | 0.5000, 0.0000, 1.3000, 0.0280 | — | False/False | True/True | 0.02043 / 0.02800 | 4.664 | 17.950 (0.525) | 39.429 | 34.765 (N/A) | 32.730 (N/A) | 0 |
| `cal_2a_kappa_1.25` | `empirical_unverified_premises` | 0.5481, 0.0032, 0.8571, 0.0177 | False | False/False | True/False | 0.02043 / 0.01774 | 5.360 | 17.686 (0.261) | 36.410 | 31.050 (0.1684) | 30.459 (0.1889) | 0 |
| `cal_2b_kappa_1.25` | `assumption_verified_structural` | 0.5481, 0.0032, 3.0018, 0.0484 | False | False/False | True/True | 0.01967 / 0.04836 | 0.970 | 51.664 (34.239) | 143.333 | 142.362 (0.7699) | 131.124 (0.8109) | 0 |
| `cal_2a_kappa_1.5` | `assumption_verified_structural` | 0.6578, 0.0038, 1.0285, 0.0213 | False | False/False | True/True | 0.02043 / 0.02128 | 5.033 | 17.697 (0.272) | 38.367 | 33.335 (0.1808) | 32.330 (0.2005) | 0 |
| `cal_2b_kappa_1.5` | `assumption_verified_structural` | 0.6578, 0.0038, 3.5000, 0.0580 | False | False/False | True/True | 0.01967 / 0.05804 | 0.930 | 51.825 (34.400) | 145.815 | 144.885 (0.7835) | 135.256 (0.8364) | 0 |
| `cal_2a_kappa_2.0` | `assumption_verified_structural` | 0.8770, 0.0051, 1.3713, 0.0284 | False | False/False | True/True | 0.02043 / 0.02838 | 4.403 | 20.253 (2.828) | 42.408 | 38.005 (0.2061) | 35.856 (0.2224) | 0 |
| `cal_2b_kappa_2.0` | `assumption_verified_structural` | 0.8770, 0.0051, 3.5000, 0.0774 | False | False/False | True/True | 0.01967 / 0.07738 | 0.872 | 52.097 (34.672) | 151.710 | 150.838 (0.8157) | 143.350 (0.8865) | 0 |

## smooth_3d_seed_5000, logging seed 15303

States `15604`, queries `24`, prefix steps `92000`, suffix steps `368000`.

| Arm | Post-seal status | Prior (Bq, eps_q, Bθ, eps_logit) | Roughness warning | GoF fallback (cost/trans) | Witness (cost/trans) | Logit residual / budget | PQ L | PQ J (regret) | PQ U | PQ W (vs tabular) | FS W (vs tabular) | Violations |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | ---: | ---: | ---: | ---: | ---: | ---: |
| `tabular_known_100pct_T` | `assumption_verified_structural` | N/A, N/A, N/A, N/A | — | False/False | —/— | N/A / N/A | 1.072 | 56.963 (39.538) | 181.167 | 180.095 (N/A) | 157.661 (N/A) | 0 |
| `tabular_radius_100pct_T` | `assumption_verified_structural` | N/A, N/A, N/A, N/A | — | False/False | —/— | N/A / N/A | 1.070 | 56.999 (39.574) | 181.743 | 180.673 (N/A) | 158.104 (N/A) | 0 |
| `tabular_known_suffix_T` | `assumption_verified_structural` | N/A, N/A, N/A, N/A | — | False/False | —/— | N/A / N/A | 1.001 | 58.900 (41.475) | 203.647 | 202.646 (N/A) | 177.485 (N/A) | 0 |
| `tabular_radius_suffix_T` | `assumption_verified_structural` | N/A, N/A, N/A, N/A | — | False/False | —/— | N/A / N/A | 0.999 | 58.928 (41.503) | 204.287 | 203.288 (N/A) | 178.013 (N/A) | 0 |
| `fixed_default_2a_100pct_T` | `assumption_verified_structural` | 0.5000, 0.0000, 1.3000, 0.0280 | — | False/False | True/True | 0.02043 / 0.02800 | 4.635 | 18.615 (1.190) | 39.142 | 34.507 (N/A) | 32.598 (N/A) | 0 |
| `cal_2a_kappa_1.25` | `assumption_verified_structural` | 0.5569, 0.0035, 0.8953, 0.0249 | False | False/False | True/True | 0.02043 / 0.02490 | 4.653 | 17.682 (0.257) | 39.251 | 34.598 (0.1921) | 33.116 (0.2100) | 0 |
| `cal_2b_kappa_1.25` | `assumption_verified_structural` | 0.5569, 0.0035, 2.9270, 0.0484 | False | False/False | True/True | 0.02029 / 0.04836 | 0.980 | 51.664 (34.239) | 143.780 | 142.800 (0.7904) | 134.562 (0.8511) | 0 |
| `cal_2a_kappa_1.5` | `assumption_verified_structural` | 0.6683, 0.0042, 1.0744, 0.0299 | False | False/False | True/True | 0.02043 / 0.02987 | 4.232 | 19.802 (2.377) | 41.932 | 37.701 (0.2093) | 35.542 (0.2254) | 0 |
| `cal_2b_kappa_1.5` | `assumption_verified_structural` | 0.6683, 0.0042, 3.5000, 0.0580 | False | False/False | True/True | 0.02029 / 0.05803 | 0.935 | 51.824 (34.399) | 146.244 | 145.309 (0.8043) | 128.592 (0.8133) | 0 |
| `cal_2a_kappa_2.0` | `assumption_verified_structural` | 0.8911, 0.0056, 1.4326, 0.0398 | False | False/False | True/True | 0.02043 / 0.03983 | 3.415 | 25.021 (7.596) | 47.503 | 44.088 (0.2448) | 40.680 (0.2580) | 0 |
| `cal_2b_kappa_2.0` | `assumption_verified_structural` | 0.8911, 0.0056, 3.5000, 0.0774 | False | False/False | True/True | 0.02029 / 0.07738 | 0.853 | 52.067 (34.642) | 151.815 | 150.962 (0.8356) | 136.367 (0.8625) | 0 |

## smooth_3d_seed_5000, logging seed 15304

States `15604`, queries `24`, prefix steps `92000`, suffix steps `368000`.

| Arm | Post-seal status | Prior (Bq, eps_q, Bθ, eps_logit) | Roughness warning | GoF fallback (cost/trans) | Witness (cost/trans) | Logit residual / budget | PQ L | PQ J (regret) | PQ U | PQ W (vs tabular) | FS W (vs tabular) | Violations |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | ---: | ---: | ---: | ---: | ---: | ---: |
| `tabular_known_100pct_T` | `assumption_verified_structural` | N/A, N/A, N/A, N/A | — | False/False | —/— | N/A / N/A | 1.078 | 56.610 (39.185) | 182.732 | 181.654 (N/A) | 158.659 (N/A) | 0 |
| `tabular_radius_100pct_T` | `assumption_verified_structural` | N/A, N/A, N/A, N/A | — | False/False | —/— | N/A / N/A | 1.076 | 56.646 (39.221) | 183.273 | 182.196 (N/A) | 159.105 (N/A) | 0 |
| `tabular_known_suffix_T` | `assumption_verified_structural` | N/A, N/A, N/A, N/A | — | False/False | —/— | N/A / N/A | 0.994 | 58.816 (41.391) | 208.262 | 207.268 (N/A) | 181.424 (N/A) | 0 |
| `tabular_radius_suffix_T` | `assumption_verified_structural` | N/A, N/A, N/A, N/A | — | False/False | —/— | N/A / N/A | 0.992 | 58.848 (41.423) | 208.918 | 207.925 (N/A) | 181.972 (N/A) | 0 |
| `fixed_default_2a_100pct_T` | `assumption_verified_structural` | 0.5000, 0.0000, 1.3000, 0.0280 | — | False/False | True/True | 0.02043 / 0.02800 | 4.639 | 18.240 (0.815) | 38.794 | 34.155 (N/A) | 32.421 (N/A) | 0 |
| `cal_2a_kappa_1.25` | `assumption_verified_structural` | 0.5608, 0.0034, 0.8976, 0.0220 | False | False/False | True/True | 0.02043 / 0.02203 | 4.929 | 17.958 (0.533) | 37.806 | 32.877 (0.1810) | 31.923 (0.2012) | 0 |
| `cal_2b_kappa_1.25` | `assumption_verified_structural` | 0.5608, 0.0034, 2.9898, 0.0479 | False | False/False | True/True | 0.02023 / 0.04795 | 1.071 | 52.357 (34.932) | 147.619 | 146.547 (0.8043) | 125.250 (0.7872) | 0 |
| `cal_2a_kappa_1.5` | `assumption_verified_structural` | 0.6730, 0.0041, 1.0771, 0.0264 | False | False/False | True/True | 0.02043 / 0.02644 | 4.542 | 17.985 (0.560) | 40.185 | 35.643 (0.1962) | 34.046 (0.2146) | 0 |
| `cal_2b_kappa_1.5` | `assumption_verified_structural` | 0.6730, 0.0041, 3.5000, 0.0575 | False | False/False | True/True | 0.02023 / 0.05753 | 1.002 | 52.417 (34.992) | 150.149 | 149.146 (0.8186) | 129.341 (0.8129) | 0 |
| `cal_2a_kappa_2.0` | `assumption_verified_structural` | 0.8973, 0.0054, 1.4362, 0.0352 | False | False/False | True/True | 0.02043 / 0.03525 | 3.833 | 21.260 (3.835) | 44.896 | 41.064 (0.2261) | 38.288 (0.2413) | 0 |
| `cal_2b_kappa_2.0` | `assumption_verified_structural` | 0.8973, 0.0054, 3.5000, 0.0767 | False | False/False | True/True | 0.02023 / 0.07671 | 0.907 | 52.401 (34.976) | 156.202 | 155.295 (0.8523) | 137.814 (0.8662) | 0 |

## fulfillment_seed_7000, logging seed 17401

States `2593`, queries `16`, prefix steps `48000`, suffix steps `192000`.

| Arm | Post-seal status | Prior (Bq, eps_q, Bθ, eps_logit) | Roughness warning | GoF fallback (cost/trans) | Witness (cost/trans) | Logit residual / budget | PQ L | PQ J (regret) | PQ U | PQ W (vs tabular) | FS W (vs tabular) | Violations |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | ---: | ---: | ---: | ---: | ---: | ---: |
| `tabular_known_100pct_T` | `assumption_verified_structural` | N/A, N/A, N/A, N/A | — | False/False | —/— | N/A / N/A | 5.302 | 29.936 (8.778) | 60.309 | 55.007 (N/A) | 50.445 (N/A) | 0 |
| `tabular_radius_100pct_T` | `assumption_verified_structural` | N/A, N/A, N/A, N/A | — | False/False | —/— | N/A / N/A | 5.292 | 29.949 (8.792) | 60.416 | 55.124 (N/A) | 50.548 (N/A) | 0 |
| `tabular_known_suffix_T` | `assumption_verified_structural` | N/A, N/A, N/A, N/A | — | False/False | —/— | N/A / N/A | 4.573 | 30.856 (9.699) | 65.708 | 61.135 (N/A) | 56.107 (N/A) | 0 |
| `tabular_radius_suffix_T` | `assumption_verified_structural` | N/A, N/A, N/A, N/A | — | False/False | —/— | N/A / N/A | 4.565 | 30.872 (9.714) | 65.836 | 61.272 (N/A) | 56.227 (N/A) | 0 |
| `fixed_default_2a_100pct_T` | `assumption_verified_structural` | 0.5000, 0.0000, 1.3000, 0.0280 | — | False/False | True/True | 0.00994 / 0.02800 | 10.631 | 21.302 (0.144) | 29.967 | 19.336 (N/A) | 18.685 (N/A) | 0 |
| `cal_2a_kappa_1.25` | `assumption_verified_structural` | 0.1755, 0.0118, 1.1129, 0.0169 | False | False/False | True/True | 0.00994 / 0.01694 | 11.413 | 21.160 (0.002) | 26.809 | 15.397 (0.2799) | 15.384 (0.3050) | 0 |
| `cal_2b_kappa_1.25` | `assumption_verified_structural` | 0.1755, 0.0118, 1.8301, 0.0397 | False | False/False | True/True | 0.01004 / 0.03969 | 6.993 | 23.733 (2.576) | 38.714 | 31.721 (0.5755) | 28.805 (0.5699) | 0 |
| `cal_2a_kappa_1.5` | `assumption_verified_structural` | 0.2106, 0.0141, 1.3355, 0.0203 | False | False/False | True/True | 0.00994 / 0.02032 | 10.886 | 21.160 (0.002) | 27.379 | 16.493 (0.2998) | 16.473 (0.3266) | 0 |
| `cal_2b_kappa_1.5` | `assumption_verified_structural` | 0.2106, 0.0141, 2.1961, 0.0476 | False | False/False | True/True | 0.01004 / 0.04762 | 6.091 | 24.233 (3.076) | 39.988 | 33.897 (0.6149) | 30.917 (0.6116) | 0 |
| `cal_2a_kappa_2.0` | `assumption_verified_structural` | 0.2808, 0.0170, 1.7807, 0.0271 | False | False/False | True/True | 0.00994 / 0.02710 | 10.075 | 21.160 (0.002) | 28.491 | 18.416 (0.3348) | 18.364 (0.3640) | 0 |
| `cal_2b_kappa_2.0` | `assumption_verified_structural` | 0.2808, 0.0170, 2.9281, 0.0635 | False | False/False | True/True | 0.01004 / 0.06350 | 5.131 | 24.548 (3.391) | 42.678 | 37.547 (0.6811) | 34.482 (0.6822) | 0 |

## fulfillment_seed_7000, logging seed 17402

States `2593`, queries `16`, prefix steps `48000`, suffix steps `192000`.

| Arm | Post-seal status | Prior (Bq, eps_q, Bθ, eps_logit) | Roughness warning | GoF fallback (cost/trans) | Witness (cost/trans) | Logit residual / budget | PQ L | PQ J (regret) | PQ U | PQ W (vs tabular) | FS W (vs tabular) | Violations |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | ---: | ---: | ---: | ---: | ---: | ---: |
| `tabular_known_100pct_T` | `assumption_verified_structural` | N/A, N/A, N/A, N/A | — | False/False | —/— | N/A / N/A | 5.277 | 29.819 (8.661) | 61.933 | 56.656 (N/A) | 51.951 (N/A) | 0 |
| `tabular_radius_100pct_T` | `assumption_verified_structural` | N/A, N/A, N/A, N/A | — | False/False | —/— | N/A / N/A | 5.268 | 29.832 (8.674) | 62.045 | 56.777 (N/A) | 52.058 (N/A) | 0 |
| `tabular_known_suffix_T` | `assumption_verified_structural` | N/A, N/A, N/A, N/A | — | False/False | —/— | N/A / N/A | 4.546 | 30.858 (9.700) | 67.603 | 63.057 (N/A) | 57.661 (N/A) | 0 |
| `tabular_radius_suffix_T` | `assumption_verified_structural` | N/A, N/A, N/A, N/A | — | False/False | —/— | N/A / N/A | 4.539 | 30.872 (9.714) | 67.740 | 63.201 (N/A) | 57.786 (N/A) | 0 |
| `fixed_default_2a_100pct_T` | `assumption_verified_structural` | 0.5000, 0.0000, 1.3000, 0.0280 | — | False/False | True/True | 0.00994 / 0.02800 | 10.590 | 21.304 (0.146) | 30.001 | 19.411 (N/A) | 18.760 (N/A) | 0 |
| `cal_2a_kappa_1.25` | `assumption_verified_structural` | 0.2655, 0.0115, 1.1102, 0.0166 | False | False/False | True/True | 0.00994 / 0.01657 | 11.328 | 21.163 (0.005) | 26.807 | 15.479 (0.2732) | 15.466 (0.2977) | 0 |
| `cal_2b_kappa_1.25` | `assumption_verified_structural` | 0.2655, 0.0115, 1.8185, 0.0384 | False | False/False | True/True | 0.00998 / 0.03838 | 7.051 | 23.581 (2.423) | 38.172 | 31.121 (0.5481) | 28.188 (0.5415) | 0 |
| `cal_2a_kappa_1.5` | `assumption_verified_structural` | 0.3186, 0.0138, 1.3323, 0.0199 | False | False/False | True/True | 0.00994 / 0.01988 | 10.751 | 21.163 (0.005) | 27.377 | 16.626 (0.2935) | 16.605 (0.3196) | 0 |
| `cal_2b_kappa_1.5` | `assumption_verified_structural` | 0.3186, 0.0138, 2.1822, 0.0461 | False | False/False | True/True | 0.00998 / 0.04606 | 6.277 | 24.920 (3.762) | 39.428 | 33.150 (0.5839) | 30.133 (0.5788) | 0 |
| `cal_2a_kappa_2.0` | `assumption_verified_structural` | 0.4248, 0.0170, 1.7763, 0.0265 | False | False/False | True/True | 0.00994 / 0.02651 | 10.052 | 21.163 (0.005) | 28.506 | 18.454 (0.3257) | 18.403 (0.3542) | 0 |
| `cal_2b_kappa_2.0` | `assumption_verified_structural` | 0.4248, 0.0170, 2.9096, 0.0614 | False | False/False | True/True | 0.00998 / 0.06141 | 5.259 | 25.916 (4.758) | 41.943 | 36.685 (0.6461) | 33.674 (0.6469) | 0 |

## fulfillment_seed_7000, logging seed 17403

States `2593`, queries `16`, prefix steps `48000`, suffix steps `192000`.

| Arm | Post-seal status | Prior (Bq, eps_q, Bθ, eps_logit) | Roughness warning | GoF fallback (cost/trans) | Witness (cost/trans) | Logit residual / budget | PQ L | PQ J (regret) | PQ U | PQ W (vs tabular) | FS W (vs tabular) | Violations |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | ---: | ---: | ---: | ---: | ---: | ---: |
| `tabular_known_100pct_T` | `assumption_verified_structural` | N/A, N/A, N/A, N/A | — | False/False | —/— | N/A / N/A | 5.294 | 30.013 (8.855) | 61.058 | 55.764 (N/A) | 50.946 (N/A) | 0 |
| `tabular_radius_100pct_T` | `assumption_verified_structural` | N/A, N/A, N/A, N/A | — | False/False | —/— | N/A / N/A | 5.284 | 30.027 (8.869) | 61.167 | 55.883 (N/A) | 51.050 (N/A) | 0 |
| `tabular_known_suffix_T` | `assumption_verified_structural` | N/A, N/A, N/A, N/A | — | False/False | —/— | N/A / N/A | 4.577 | 30.902 (9.744) | 66.541 | 61.964 (N/A) | 56.432 (N/A) | 0 |
| `tabular_radius_suffix_T` | `assumption_verified_structural` | N/A, N/A, N/A, N/A | — | False/False | —/— | N/A / N/A | 4.591 | 30.918 (9.760) | 66.673 | 62.082 (N/A) | 56.531 (N/A) | 0 |
| `fixed_default_2a_100pct_T` | `assumption_verified_structural` | 0.5000, 0.0000, 1.3000, 0.0280 | — | False/False | True/True | 0.00994 / 0.02800 | 10.561 | 21.306 (0.148) | 29.956 | 19.396 (N/A) | 18.738 (N/A) | 0 |
| `cal_2a_kappa_1.25` | `assumption_verified_structural` | 0.2531, 0.0123, 1.1333, 0.0179 | False | False/False | True/True | 0.00994 / 0.01794 | 11.098 | 21.161 (0.003) | 26.932 | 15.834 (0.2839) | 15.818 (0.3105) | 0 |
| `cal_2b_kappa_1.25` | `assumption_verified_structural` | 0.2531, 0.0123, 1.8425, 0.0399 | False | False/False | True/True | 0.01074 / 0.03992 | 6.531 | 22.822 (1.664) | 39.018 | 32.487 (0.5813) | 29.677 (0.5813) | 0 |
| `cal_2a_kappa_1.5` | `assumption_verified_structural` | 0.3037, 0.0148, 1.3600, 0.0215 | False | False/False | True/True | 0.00994 / 0.02153 | 10.557 | 21.161 (0.003) | 27.551 | 16.994 (0.3048) | 16.968 (0.3331) | 0 |
| `cal_2b_kappa_1.5` | `assumption_verified_structural` | 0.3037, 0.0148, 2.2110, 0.0479 | False | False/False | True/True | 0.01074 / 0.04790 | 5.930 | 22.892 (1.734) | 40.446 | 34.515 (0.6176) | 31.531 (0.6177) | 0 |
| `cal_2a_kappa_2.0` | `assumption_verified_structural` | 0.4049, 0.0170, 1.8133, 0.0287 | False | False/False | True/True | 0.00994 / 0.02871 | 9.739 | 21.161 (0.003) | 28.818 | 19.080 (0.3422) | 19.015 (0.3732) | 0 |
| `cal_2b_kappa_2.0` | `assumption_verified_structural` | 0.4049, 0.0170, 2.9480, 0.0639 | False | False/False | True/True | 0.01074 / 0.06387 | 4.923 | 23.810 (2.652) | 43.431 | 38.508 (0.6891) | 35.258 (0.6907) | 0 |

## fulfillment_seed_7000, logging seed 17404

States `2593`, queries `16`, prefix steps `48000`, suffix steps `192000`.

| Arm | Post-seal status | Prior (Bq, eps_q, Bθ, eps_logit) | Roughness warning | GoF fallback (cost/trans) | Witness (cost/trans) | Logit residual / budget | PQ L | PQ J (regret) | PQ U | PQ W (vs tabular) | FS W (vs tabular) | Violations |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | ---: | ---: | ---: | ---: | ---: | ---: |
| `tabular_known_100pct_T` | `assumption_verified_structural` | N/A, N/A, N/A, N/A | — | False/False | —/— | N/A / N/A | 5.318 | 30.046 (8.889) | 61.857 | 56.540 (N/A) | 51.791 (N/A) | 0 |
| `tabular_radius_100pct_T` | `assumption_verified_structural` | N/A, N/A, N/A, N/A | — | False/False | —/— | N/A / N/A | 5.307 | 30.061 (8.903) | 61.969 | 56.662 (N/A) | 51.900 (N/A) | 0 |
| `tabular_known_suffix_T` | `assumption_verified_structural` | N/A, N/A, N/A, N/A | — | False/False | —/— | N/A / N/A | 4.636 | 31.131 (9.974) | 67.345 | 62.709 (N/A) | 57.302 (N/A) | 0 |
| `tabular_radius_suffix_T` | `assumption_verified_structural` | N/A, N/A, N/A, N/A | — | False/False | —/— | N/A / N/A | 4.630 | 31.147 (9.990) | 67.479 | 62.849 (N/A) | 57.423 (N/A) | 0 |
| `fixed_default_2a_100pct_T` | `assumption_verified_structural` | 0.5000, 0.0000, 1.3000, 0.0280 | — | False/False | True/True | 0.00994 / 0.02800 | 10.630 | 21.305 (0.148) | 30.019 | 19.388 (N/A) | 18.738 (N/A) | 0 |
| `cal_2a_kappa_1.25` | `assumption_verified_structural` | 0.2510, 0.0119, 1.1360, 0.0152 | False | False/False | True/True | 0.00994 / 0.01524 | 11.448 | 21.162 (0.004) | 26.629 | 15.181 (0.2685) | 15.167 (0.2928) | 0 |
| `cal_2b_kappa_1.25` | `assumption_verified_structural` | 0.2510, 0.0119, 1.7756, 0.0386 | False | False/False | True/True | 0.01059 / 0.03856 | 6.813 | 23.244 (2.087) | 38.370 | 31.557 (0.5569) | 28.732 (0.5536) | 0 |
| `cal_2a_kappa_1.5` | `assumption_verified_structural` | 0.3012, 0.0143, 1.3632, 0.0183 | False | False/False | True/True | 0.00994 / 0.01829 | 10.958 | 21.162 (0.004) | 27.157 | 16.199 (0.2865) | 16.179 (0.3124) | 0 |
| `cal_2b_kappa_1.5` | `assumption_verified_structural` | 0.3012, 0.0143, 2.1307, 0.0463 | False | False/False | True/True | 0.01059 / 0.04627 | 6.153 | 24.215 (3.057) | 39.644 | 33.491 (0.5911) | 30.565 (0.5889) | 0 |
| `cal_2a_kappa_2.0` | `assumption_verified_structural` | 0.4016, 0.0170, 1.8176, 0.0244 | False | False/False | True/True | 0.00994 / 0.02438 | 10.309 | 21.162 (0.004) | 28.163 | 17.854 (0.3158) | 17.811 (0.3439) | 0 |
| `cal_2b_kappa_2.0` | `assumption_verified_structural` | 0.4016, 0.0170, 2.8409, 0.0617 | False | False/False | True/True | 0.01059 / 0.06169 | 5.152 | 25.275 (4.118) | 42.222 | 37.070 (0.6542) | 34.080 (0.6567) | 0 |

## adversarial_cliff_seed_9100, logging seed 19201

States `576`, queries `24`, prefix steps `12000`, suffix steps `48000`.

| Arm | Post-seal status | Prior (Bq, eps_q, Bθ, eps_logit) | Roughness warning | GoF fallback (cost/trans) | Witness (cost/trans) | Logit residual / budget | PQ L | PQ J (regret) | PQ U | PQ W (vs tabular) | FS W (vs tabular) | Violations |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | ---: | ---: | ---: | ---: | ---: | ---: |
| `tabular_known_100pct_T` | `assumption_verified_structural` | N/A, N/A, N/A, N/A | — | False/False | —/— | N/A / N/A | 7.089 | 16.899 (2.500) | 32.042 | 24.953 (N/A) | 21.793 (N/A) | 0 |
| `tabular_radius_100pct_T` | `assumption_verified_structural` | N/A, N/A, N/A, N/A | — | False/False | —/— | N/A / N/A | 7.102 | 16.905 (2.506) | 32.098 | 24.996 (N/A) | 21.828 (N/A) | 0 |
| `tabular_known_suffix_T` | `assumption_verified_structural` | N/A, N/A, N/A, N/A | — | False/False | —/— | N/A / N/A | 6.561 | 17.187 (2.788) | 34.272 | 27.711 (N/A) | 24.433 (N/A) | 0 |
| `tabular_radius_suffix_T` | `assumption_verified_structural` | N/A, N/A, N/A, N/A | — | False/False | —/— | N/A / N/A | 6.569 | 17.193 (2.794) | 34.337 | 27.768 (N/A) | 24.482 (N/A) | 0 |
| `fixed_default_2a_100pct_T` | `verified_fallback` | 0.6800, 0.0000, 1.4000, 0.0150 | — | True/True | False/False | 1.89220 / 0.01500 | 7.008 | 16.930 (2.531) | 32.342 | 25.334 (N/A) | 22.139 (N/A) | 0 |
| `cal_2a_kappa_1.25` | `verified_fallback` | 1.6800, 0.0280, 3.5000, 0.0800 | True | True/True | False/False | 1.88050 / 0.08000 | 6.474 | 17.220 (2.820) | 34.622 | 28.148 (1.1281) | 24.835 (1.1396) | 0 |
| `cal_2b_kappa_1.25` | `verified_fallback` | 1.6800, 0.0280, 3.5000, 0.0800 | True | True/True | False/False | 1.88823 / 0.08000 | 6.477 | 17.242 (2.843) | 34.836 | 28.359 (1.1346) | 24.963 (1.1437) | 0 |
| `cal_2a_kappa_1.5` | `verified_fallback` | 1.6800, 0.0280, 3.5000, 0.0800 | True | True/True | False/False | 1.88050 / 0.08000 | 6.474 | 17.220 (2.820) | 34.622 | 28.148 (1.1281) | 24.835 (1.1396) | 0 |
| `cal_2b_kappa_1.5` | `verified_fallback` | 1.6800, 0.0280, 3.5000, 0.0800 | True | True/True | False/False | 1.88823 / 0.08000 | 6.477 | 17.242 (2.843) | 34.836 | 28.359 (1.1346) | 24.963 (1.1437) | 0 |
| `cal_2a_kappa_2.0` | `verified_fallback` | 1.6800, 0.0280, 3.5000, 0.0800 | True | True/True | False/False | 1.88050 / 0.08000 | 6.474 | 17.220 (2.820) | 34.622 | 28.148 (1.1281) | 24.835 (1.1396) | 0 |
| `cal_2b_kappa_2.0` | `verified_fallback` | 1.6800, 0.0280, 3.5000, 0.0800 | True | True/True | False/False | 1.88823 / 0.08000 | 6.477 | 17.242 (2.843) | 34.836 | 28.359 (1.1346) | 24.963 (1.1437) | 0 |

## adversarial_cliff_seed_9100, logging seed 19202

States `576`, queries `24`, prefix steps `12000`, suffix steps `48000`.

| Arm | Post-seal status | Prior (Bq, eps_q, Bθ, eps_logit) | Roughness warning | GoF fallback (cost/trans) | Witness (cost/trans) | Logit residual / budget | PQ L | PQ J (regret) | PQ U | PQ W (vs tabular) | FS W (vs tabular) | Violations |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | ---: | ---: | ---: | ---: | ---: | ---: |
| `tabular_known_100pct_T` | `assumption_verified_structural` | N/A, N/A, N/A, N/A | — | False/False | —/— | N/A / N/A | 7.192 | 16.935 (2.536) | 31.758 | 24.566 (N/A) | 21.458 (N/A) | 0 |
| `tabular_radius_100pct_T` | `assumption_verified_structural` | N/A, N/A, N/A, N/A | — | False/False | —/— | N/A / N/A | 7.199 | 16.941 (2.542) | 31.812 | 24.612 (N/A) | 21.497 (N/A) | 0 |
| `tabular_known_suffix_T` | `assumption_verified_structural` | N/A, N/A, N/A, N/A | — | False/False | —/— | N/A / N/A | 6.667 | 17.291 (2.892) | 34.094 | 27.427 (N/A) | 24.173 (N/A) | 0 |
| `tabular_radius_suffix_T` | `assumption_verified_structural` | N/A, N/A, N/A, N/A | — | False/False | —/— | N/A / N/A | 6.679 | 17.298 (2.898) | 34.158 | 27.479 (N/A) | 24.217 (N/A) | 0 |
| `fixed_default_2a_100pct_T` | `verified_fallback` | 0.6800, 0.0000, 1.4000, 0.0150 | — | True/True | False/False | 1.89220 / 0.01500 | 7.111 | 16.965 (2.566) | 32.052 | 24.940 (N/A) | 21.800 (N/A) | 0 |
| `cal_2a_kappa_1.25` | `verified_fallback` | 1.6800, 0.0280, 3.5000, 0.0800 | True | True/True | False/False | 1.88050 / 0.08000 | 6.577 | 17.325 (2.925) | 34.439 | 27.861 (1.1342) | 24.575 (1.1453) | 0 |
| `cal_2b_kappa_1.25` | `verified_fallback` | 1.6800, 0.0280, 3.5000, 0.0800 | True | True/True | False/False | 1.89100 / 0.08000 | 6.584 | 17.348 (2.949) | 34.650 | 28.066 (1.1403) | 24.702 (1.1491) | 0 |
| `cal_2a_kappa_1.5` | `verified_fallback` | 1.6800, 0.0280, 3.5000, 0.0800 | True | True/True | False/False | 1.88050 / 0.08000 | 6.577 | 17.325 (2.925) | 34.439 | 27.861 (1.1342) | 24.575 (1.1453) | 0 |
| `cal_2b_kappa_1.5` | `verified_fallback` | 1.6800, 0.0280, 3.5000, 0.0800 | True | True/True | False/False | 1.89100 / 0.08000 | 6.584 | 17.348 (2.949) | 34.650 | 28.066 (1.1403) | 24.702 (1.1491) | 0 |
| `cal_2a_kappa_2.0` | `verified_fallback` | 1.6800, 0.0280, 3.5000, 0.0800 | True | True/True | False/False | 1.88050 / 0.08000 | 6.577 | 17.325 (2.925) | 34.439 | 27.861 (1.1342) | 24.575 (1.1453) | 0 |
| `cal_2b_kappa_2.0` | `verified_fallback` | 1.6800, 0.0280, 3.5000, 0.0800 | True | True/True | False/False | 1.89100 / 0.08000 | 6.584 | 17.348 (2.949) | 34.650 | 28.066 (1.1403) | 24.702 (1.1491) | 0 |

## adversarial_cliff_seed_9100, logging seed 19203

States `576`, queries `24`, prefix steps `12000`, suffix steps `48000`.

| Arm | Post-seal status | Prior (Bq, eps_q, Bθ, eps_logit) | Roughness warning | GoF fallback (cost/trans) | Witness (cost/trans) | Logit residual / budget | PQ L | PQ J (regret) | PQ U | PQ W (vs tabular) | FS W (vs tabular) | Violations |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | ---: | ---: | ---: | ---: | ---: | ---: |
| `tabular_known_100pct_T` | `assumption_verified_structural` | N/A, N/A, N/A, N/A | — | False/False | —/— | N/A / N/A | 7.126 | 16.967 (2.568) | 31.743 | 24.617 (N/A) | 21.568 (N/A) | 0 |
| `tabular_radius_100pct_T` | `assumption_verified_structural` | N/A, N/A, N/A, N/A | — | False/False | —/— | N/A / N/A | 7.147 | 16.972 (2.573) | 31.796 | 24.649 (N/A) | 21.592 (N/A) | 0 |
| `tabular_known_suffix_T` | `assumption_verified_structural` | N/A, N/A, N/A, N/A | — | False/False | —/— | N/A / N/A | 6.620 | 17.194 (2.794) | 34.031 | 27.412 (N/A) | 24.282 (N/A) | 0 |
| `tabular_radius_suffix_T` | `assumption_verified_structural` | N/A, N/A, N/A, N/A | — | False/False | —/— | N/A / N/A | 6.632 | 17.199 (2.800) | 34.094 | 27.462 (N/A) | 24.325 (N/A) | 0 |
| `fixed_default_2a_100pct_T` | `verified_fallback` | 0.6800, 0.0000, 1.4000, 0.0150 | — | True/True | False/False | 1.89220 / 0.01500 | 7.043 | 16.995 (2.595) | 32.032 | 24.988 (N/A) | 21.909 (N/A) | 0 |
| `cal_2a_kappa_1.25` | `verified_fallback` | 1.6800, 0.0280, 3.5000, 0.0800 | True | True/True | False/False | 1.88050 / 0.08000 | 6.536 | 17.222 (2.823) | 34.370 | 27.834 (1.1307) | 24.675 (1.1441) | 0 |
| `cal_2b_kappa_1.25` | `verified_fallback` | 1.6800, 0.0280, 3.5000, 0.0800 | True | True/True | False/False | 1.87572 / 0.08000 | 6.544 | 17.242 (2.843) | 34.575 | 28.031 (1.1372) | 24.795 (1.1483) | 0 |
| `cal_2a_kappa_1.5` | `verified_fallback` | 1.6800, 0.0280, 3.5000, 0.0800 | True | True/True | False/False | 1.88050 / 0.08000 | 6.536 | 17.222 (2.823) | 34.370 | 27.834 (1.1307) | 24.675 (1.1441) | 0 |
| `cal_2b_kappa_1.5` | `verified_fallback` | 1.6800, 0.0280, 3.5000, 0.0800 | True | True/True | False/False | 1.87572 / 0.08000 | 6.544 | 17.242 (2.843) | 34.575 | 28.031 (1.1372) | 24.795 (1.1483) | 0 |
| `cal_2a_kappa_2.0` | `verified_fallback` | 1.6800, 0.0280, 3.5000, 0.0800 | True | True/True | False/False | 1.88050 / 0.08000 | 6.536 | 17.222 (2.823) | 34.370 | 27.834 (1.1307) | 24.675 (1.1441) | 0 |
| `cal_2b_kappa_2.0` | `verified_fallback` | 1.6800, 0.0280, 3.5000, 0.0800 | True | True/True | False/False | 1.87572 / 0.08000 | 6.544 | 17.242 (2.843) | 34.575 | 28.031 (1.1372) | 24.795 (1.1483) | 0 |

## adversarial_cliff_seed_9100, logging seed 19204

States `576`, queries `24`, prefix steps `12000`, suffix steps `48000`.

| Arm | Post-seal status | Prior (Bq, eps_q, Bθ, eps_logit) | Roughness warning | GoF fallback (cost/trans) | Witness (cost/trans) | Logit residual / budget | PQ L | PQ J (regret) | PQ U | PQ W (vs tabular) | FS W (vs tabular) | Violations |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | ---: | ---: | ---: | ---: | ---: | ---: |
| `tabular_known_100pct_T` | `assumption_verified_structural` | N/A, N/A, N/A, N/A | — | False/False | —/— | N/A / N/A | 7.171 | 16.841 (2.442) | 31.977 | 24.806 (N/A) | 21.737 (N/A) | 0 |
| `tabular_radius_100pct_T` | `assumption_verified_structural` | N/A, N/A, N/A, N/A | — | False/False | —/— | N/A / N/A | 7.190 | 16.846 (2.447) | 32.032 | 24.842 (N/A) | 21.765 (N/A) | 0 |
| `tabular_known_suffix_T` | `assumption_verified_structural` | N/A, N/A, N/A, N/A | — | False/False | —/— | N/A / N/A | 6.667 | 17.128 (2.728) | 34.422 | 27.755 (N/A) | 24.449 (N/A) | 0 |
| `tabular_radius_suffix_T` | `assumption_verified_structural` | N/A, N/A, N/A, N/A | — | False/False | —/— | N/A / N/A | 6.685 | 17.133 (2.734) | 34.488 | 27.803 (N/A) | 24.488 (N/A) | 0 |
| `fixed_default_2a_100pct_T` | `verified_fallback` | 0.6800, 0.0000, 1.4000, 0.0150 | — | True/True | False/False | 1.89220 / 0.01500 | 7.089 | 16.869 (2.470) | 32.276 | 25.187 (N/A) | 22.085 (N/A) | 0 |
| `cal_2a_kappa_1.25` | `verified_fallback` | 1.6800, 0.0280, 3.5000, 0.0800 | True | True/True | False/False | 1.88050 / 0.08000 | 6.579 | 17.160 (2.761) | 34.776 | 28.197 (1.1367) | 24.856 (1.1435) | 0 |
| `cal_2b_kappa_1.25` | `verified_fallback` | 1.6800, 0.0280, 3.5000, 0.0800 | True | True/True | False/False | 1.88314 / 0.08000 | 6.590 | 17.182 (2.783) | 34.993 | 28.403 (1.1433) | 24.978 (1.1476) | 0 |
| `cal_2a_kappa_1.5` | `verified_fallback` | 1.6800, 0.0280, 3.5000, 0.0800 | True | True/True | False/False | 1.88050 / 0.08000 | 6.579 | 17.160 (2.761) | 34.776 | 28.197 (1.1367) | 24.856 (1.1435) | 0 |
| `cal_2b_kappa_1.5` | `verified_fallback` | 1.6800, 0.0280, 3.5000, 0.0800 | True | True/True | False/False | 1.88314 / 0.08000 | 6.590 | 17.182 (2.783) | 34.993 | 28.403 (1.1433) | 24.978 (1.1476) | 0 |
| `cal_2a_kappa_2.0` | `verified_fallback` | 1.6800, 0.0280, 3.5000, 0.0800 | True | True/True | False/False | 1.88050 / 0.08000 | 6.579 | 17.160 (2.761) | 34.776 | 28.197 (1.1367) | 24.856 (1.1435) | 0 |
| `cal_2b_kappa_2.0` | `verified_fallback` | 1.6800, 0.0280, 3.5000, 0.0800 | True | True/True | False/False | 1.88314 / 0.08000 | 6.590 | 17.182 (2.783) | 34.993 | 28.403 (1.1433) | 24.978 (1.1476) | 0 |