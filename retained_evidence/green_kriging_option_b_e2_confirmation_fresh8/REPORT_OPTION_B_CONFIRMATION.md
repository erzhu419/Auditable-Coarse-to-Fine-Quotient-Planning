# Option B E2 Confirmation

**PASS** · Full roster valid True · 0 violations · 0 undecided · 0 integrity errors

delta=0.05 is per map and per certified method. Each method's shared model event on that map covers all 24 tasks, candidate policies, and post-selection deployments. The 192 tasks are not independent coverage tests. No family-wise simultaneous 8-map-all-method 95% coverage is claimed.

## Primary endpoint

Per-map ratio R_m = mean_24(W_Coarse_2A) / mean_24(W_Coarse_tab_known) over the identical 24 tasks on map m

PASS iff full_roster_valid, zero_slack_violations == 0, undecided_checks == 0, integrity_errors == 0, and strictly R_m < 0.50 on at least 7 of 8 independent maps (ties count as non-wins; exact one-sided sign test under H0: P(R_m < 0.50) <= 0.5 gives p = 9/256 = 0.03515625 for 7/8 and 1/256 = 0.00390625 for 8/8).

- Wins below 0.50 · 8/8
- Exact one-sided sign-test p-value · 0.00390625
- Equal-weight mean map ratio · 0.18948454
- Pooled Coarse-SPQL mean widths · 2A 38.659273 · known tabular 204.19181

## Paired width ratios and cost differences

2A cost differences are relative to Option A RowReplan. 2B width ratios use the radius comparator.

| Map | 2A / known Coarse | 2A / Option A Coarse | 2A / Option A Full | 2A Coarse ΔJ | 2A Full ΔJ | 2B / radius Coarse | 2B / radius Full |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 2111130386 | 0.18682146 | 0.21609258 | 0.20374289 | -24.890951 | -18.907603 | 0.52839279 | 0.5143799 |
| 387613768 | 0.19140751 | 0.2217759 | 0.20821298 | -25.370995 | -18.910343 | 0.56080909 | 0.53844904 |
| 1175961594 | 0.18871208 | 0.21985042 | 0.2041734 | -24.467308 | -19.432142 | 0.56494696 | 0.54085779 |
| 576794867 | 0.191524 | 0.22266482 | 0.21040319 | -21.666409 | -16.443299 | 0.5414768 | 0.53105872 |
| 311023027 | 0.19251756 | 0.22510499 | 0.21119506 | -23.365928 | -17.564824 | 0.56269432 | 0.54031185 |
| 2146205772 | 0.19116948 | 0.22197466 | 0.2069569 | -23.673983 | -18.003143 | 0.54497647 | 0.5331654 |
| 1881862522 | 0.19139673 | 0.22144646 | 0.20688343 | -27.679374 | -19.398461 | 0.53090844 | 0.51760023 |
| 1386095214 | 0.18232752 | 0.21321032 | 0.20268214 | -28.993 | -21.90207 | 0.54233512 | 0.52941736 |
| Pooled | — | 0.22009471 | 0.20661596 | -25.013494 | -18.820236 | 0.54693273 | 0.53049748 |

## Secondary endpoints by map and pooled

Policy costs and regret use oracle interval midpoints. Candidate checks use interval endpoints.

### 2111130386

| Method | Mode | Verified | J | regret | U_minus_J | L_direct | L_row | U | W | W ≤ .15 / 10 / 15 / 20 | MAP avail. | MAP selected | Lower / global / RowReplan fallbacks |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| regime_0_tabular | Full-Res | 24/24 | 48.821483 | 29.645181 | 126.82457 | 0.027155285 | 0.027155285 | 175.64606 | 175.6189 | 0 / 0 / 0 / 0 | 0 | 0 | 24 / 0 / 0 |
| regime_0_tabular | Coarse-SPQL | 24/24 | 61.168889 | 41.992587 | 137.66052 | 0.027155285 | 0.027155285 | 198.82941 | 198.80226 | 0 / 0 / 0 / 0 | 0 | 0 | 24 / 0 / 0 |
| regime_0_tabular_multistep_known | Full-Res | 24/24 | 48.821483 | 29.645181 | 126.82457 | 0.40997602 | 1.2095602 | 175.64606 | 174.4365 | 0 / 0 / 0 / 0 | 0 | 0 | 0 / 0 / 0 |
| regime_0_tabular_multistep_known | Coarse-SPQL | 24/24 | 61.168889 | 41.992587 | 137.66052 | 0.40997602 | 1.2095602 | 198.82941 | 197.61985 | 0 / 0 / 0 / 0 | 0 | 0 | 0 / 0 / 0 |
| regime_0_tabular_multistep_radius | Full-Res | 24/24 | 48.851544 | 29.675242 | 127.282 | 0.44533627 | 1.2078621 | 176.13355 | 174.92569 | 0 / 0 / 0 / 0 | 0 | 0 | 0 / 0 / 0 |
| regime_0_tabular_multistep_radius | Coarse-SPQL | 24/24 | 61.200819 | 42.024518 | 138.20904 | 0.44533627 | 1.2078621 | 199.40986 | 198.20199 | 0 / 0 / 0 / 0 | 0 | 0 | 0 / 0 / 0 |
| option_a_row_replan_2round | — | 24/24 | 44.649402 | 25.4731 | 126.22873 | — | 0.027155285 | 170.87814 | 170.85098 | 0 / 0 / 0 / 0 | — | — | 0 / 0 / 0 |
| regime_b2_track2a | Full-Res | 24/24 | 25.741799 | 6.5654966 | 14.572048 | 4.60796 | 5.5041731 | 40.313846 | 34.809673 | 0 / 0 / 0 / 1 | 1 | 0.083333333 | 0 / 0 / 0 |
| regime_b2_track2a | Coarse-SPQL | 24/24 | 19.758451 | 0.58214859 | 22.665352 | 4.60796 | 5.5041731 | 42.423802 | 36.919629 | 0 / 0 / 0 / 0 | 1 | 0.91666667 | 0 / 0 / 0 |
| regime_b2_track2b | Full-Res | 24/24 | 55.901995 | 36.725693 | 35.898822 | 1.8225608 | 0.26538202 | 91.800818 | 89.978257 | 0 / 0 / 0 / 0 | 1 | 0 | 0 / 0 / 0 |
| regime_b2_track2b | Coarse-SPQL | 24/24 | 50.392788 | 31.216486 | 56.158277 | 1.8225608 | 0.26538202 | 106.55107 | 104.7285 | 0 / 0 / 0 / 0 | 1 | 0 | 0 / 0 / 0 |
| plugin_ce_full_graph | — | 24/24 | 36.028492 | 16.85219 | — | — | — | — | — | — | — | — | 0 / 0 / 0 |

| Method | Mode | Lower ms | Policy ms | Single ms | Amortized ms | Anchor ms | RowReplan ms | Certificate ms | Policy evaluation ms | Greedy ms |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| regime_0_tabular | Full-Res | 0.13274142 | 3868.8252 | 3868.958 | 3868.8916 | — | — | — | — | — |
| regime_0_tabular | Coarse-SPQL | 0.13274142 | 1475.5341 | 1475.6668 | 1475.6005 | — | — | — | — | — |
| regime_0_tabular_multistep_known | Full-Res | 3004.6108 | 3594.4935 | 6599.1043 | 5096.7989 | — | — | — | — | — |
| regime_0_tabular_multistep_known | Coarse-SPQL | 3004.6108 | 1387.2431 | 4391.8539 | 2889.5485 | — | — | — | — | — |
| regime_0_tabular_multistep_radius | Full-Res | 4019.7839 | 3704.1176 | 7723.9015 | 5714.0096 | — | — | — | — | — |
| regime_0_tabular_multistep_radius | Coarse-SPQL | 4019.7839 | 1411.2731 | 5431.057 | 3421.165 | — | — | — | — | — |
| option_a_row_replan_2round | — | 0.12338729 | 6508.0572 | 6508.1806 | 6508.1806 | 665.27802 | 5842.7792 | 3411.3335 | 2051.0942 | 360.92338 |
| regime_b2_track2a | Full-Res | 3889.4083 | 13831.735 | 17721.143 | 15776.439 | — | — | — | — | — |
| regime_b2_track2a | Coarse-SPQL | 3889.4083 | 8128.458 | 12017.866 | 10073.162 | — | — | — | — | — |
| regime_b2_track2b | Full-Res | 5879.3682 | 15358.847 | 21238.216 | 18298.532 | — | — | — | — | — |
| regime_b2_track2b | Coarse-SPQL | 5879.3682 | 9600.3888 | 15479.757 | 12540.073 | — | — | — | — | — |
| plugin_ce_full_graph | — | — | 35.847152 | 35.847152 | 35.847152 | — | — | — | — | — |

### 387613768

| Method | Mode | Verified | J | regret | U_minus_J | L_direct | L_row | U | W | W ≤ .15 / 10 / 15 / 20 | MAP avail. | MAP selected | Lower / global / RowReplan fallbacks |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| regime_0_tabular | Full-Res | 24/24 | 49.268478 | 30.524851 | 127.71227 | 0.02545421 | 0.02545421 | 176.98075 | 176.95529 | 0 / 0 / 0 / 0 | 0 | 0 | 24 / 0 / 0 |
| regime_0_tabular | Coarse-SPQL | 24/24 | 61.038535 | 42.294908 | 138.7566 | 0.02545421 | 0.02545421 | 199.79514 | 199.76968 | 0 / 0 / 0 / 0 | 0 | 0 | 24 / 0 / 0 |
| regime_0_tabular_multistep_known | Full-Res | 24/24 | 49.268478 | 30.524851 | 127.71227 | 0.41484946 | 1.0821017 | 176.98075 | 175.89865 | 0 / 0 / 0 / 0 | 0 | 0 | 0 / 0 / 0 |
| regime_0_tabular_multistep_known | Coarse-SPQL | 24/24 | 61.038535 | 42.294908 | 138.7566 | 0.41484946 | 1.0821017 | 199.79514 | 198.71304 | 0 / 0 / 0 / 0 | 0 | 0 | 0 / 0 / 0 |
| regime_0_tabular_multistep_radius | Full-Res | 24/24 | 49.297978 | 30.554351 | 128.17902 | 0.40653345 | 1.0807025 | 177.477 | 176.39629 | 0 / 0 / 0 / 0 | 0 | 0 | 0 / 0 / 0 |
| regime_0_tabular_multistep_radius | Coarse-SPQL | 24/24 | 61.072238 | 42.328611 | 139.31772 | 0.40653345 | 1.0807025 | 200.38996 | 199.30925 | 0 / 0 / 0 / 0 | 0 | 0 | 0 / 0 / 0 |
| option_a_row_replan_2round | — | 24/24 | 44.638659 | 25.895033 | 126.88951 | — | 0.02545421 | 171.52817 | 171.50271 | 0 / 0 / 0 / 0 | — | — | 0 / 0 / 0 |
| regime_b2_track2a | Full-Res | 24/24 | 25.728316 | 6.9846894 | 15.181695 | 4.3445481 | 5.20092 | 40.910011 | 35.709091 | 0 / 0 / 0 / 0 | 1 | 0.041666667 | 0 / 0 / 0 |
| regime_b2_track2a | Coarse-SPQL | 24/24 | 19.267664 | 0.52403797 | 23.968423 | 4.3445481 | 5.20092 | 43.236087 | 38.035167 | 0 / 0 / 0 / 0 | 1 | 0.95833333 | 0 / 0 / 0 |
| regime_b2_track2b | Full-Res | 24/24 | 55.905804 | 37.162178 | 40.833221 | 1.7586096 | 0.28082758 | 96.739025 | 94.980415 | 0 / 0 / 0 / 0 | 1 | 0 | 0 / 0 / 0 |
| regime_b2_track2b | Coarse-SPQL | 24/24 | 50.885734 | 32.142108 | 62.647317 | 1.7586096 | 0.28082758 | 113.53305 | 111.77444 | 0 / 0 / 0 / 0 | 1 | 0 | 0 / 0 / 0 |
| plugin_ce_full_graph | — | 24/24 | 36.091892 | 17.348266 | — | — | — | — | — | — | — | — | 0 / 0 / 0 |

| Method | Mode | Lower ms | Policy ms | Single ms | Amortized ms | Anchor ms | RowReplan ms | Certificate ms | Policy evaluation ms | Greedy ms |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| regime_0_tabular | Full-Res | 0.12890408 | 3845.4959 | 3845.6248 | 3845.5603 | — | — | — | — | — |
| regime_0_tabular | Coarse-SPQL | 0.12890408 | 1472.7978 | 1472.9267 | 1472.8622 | — | — | — | — | — |
| regime_0_tabular_multistep_known | Full-Res | 3079.4798 | 3653.705 | 6733.1848 | 5193.4449 | — | — | — | — | — |
| regime_0_tabular_multistep_known | Coarse-SPQL | 3079.4798 | 1403.4901 | 4482.9698 | 2943.2299 | — | — | — | — | — |
| regime_0_tabular_multistep_radius | Full-Res | 3841.6855 | 3809.0712 | 7650.7567 | 5729.914 | — | — | — | — | — |
| regime_0_tabular_multistep_radius | Coarse-SPQL | 3841.6855 | 1423.7762 | 5265.4617 | 3344.619 | — | — | — | — | — |
| option_a_row_replan_2round | — | 0.14564658 | 6539.9971 | 6540.1428 | 6540.1428 | 690.90932 | 5849.0878 | 3410.181 | 2053.8687 | 364.10771 |
| regime_b2_track2a | Full-Res | 4100.5187 | 13838.58 | 17939.098 | 15888.839 | — | — | — | — | — |
| regime_b2_track2a | Coarse-SPQL | 4100.5187 | 8729.3349 | 12829.854 | 10779.594 | — | — | — | — | — |
| regime_b2_track2b | Full-Res | 5857.1104 | 15930.529 | 21787.639 | 18859.084 | — | — | — | — | — |
| regime_b2_track2b | Coarse-SPQL | 5857.1104 | 9287.6646 | 15144.775 | 12216.22 | — | — | — | — | — |
| plugin_ce_full_graph | — | — | 39.312699 | 39.312699 | 39.312699 | — | — | — | — | — |

### 1175961594

| Method | Mode | Verified | J | regret | U_minus_J | L_direct | L_row | U | W | W ≤ .15 / 10 / 15 / 20 | MAP avail. | MAP selected | Lower / global / RowReplan fallbacks |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| regime_0_tabular | Full-Res | 24/24 | 51.747591 | 32.179459 | 137.77544 | 0.025801631 | 0.025801631 | 189.52303 | 189.49723 | 0 / 0 / 0 / 0 | 0 | 0 | 24 / 0 / 0 |
| regime_0_tabular | Coarse-SPQL | 24/24 | 65.782616 | 46.214484 | 149.50066 | 0.025801631 | 0.025801631 | 215.28328 | 215.25748 | 0 / 0 / 0 / 0 | 0 | 0 | 24 / 0 / 0 |
| regime_0_tabular_multistep_known | Full-Res | 24/24 | 51.747591 | 32.179459 | 137.77544 | 0.44000822 | 1.2093556 | 189.52303 | 188.31368 | 0 / 0 / 0 / 0 | 0 | 0 | 0 / 0 / 0 |
| regime_0_tabular_multistep_known | Coarse-SPQL | 24/24 | 65.782616 | 46.214484 | 149.50066 | 0.44000822 | 1.2093556 | 215.28328 | 214.07392 | 0 / 0 / 0 / 0 | 0 | 0 | 0 / 0 / 0 |
| regime_0_tabular_multistep_radius | Full-Res | 24/24 | 51.779076 | 32.210944 | 138.28154 | 0.44468919 | 1.2072052 | 190.06062 | 188.85341 | 0 / 0 / 0 / 0 | 0 | 0 | 0 / 0 / 0 |
| regime_0_tabular_multistep_radius | Coarse-SPQL | 24/24 | 65.820318 | 46.252185 | 150.11149 | 0.44468919 | 1.2072052 | 215.9318 | 214.7246 | 0 / 0 / 0 / 0 | 0 | 0 | 0 / 0 / 0 |
| option_a_row_replan_2round | — | 24/24 | 47.147955 | 27.579823 | 136.63158 | — | 0.025801631 | 183.77953 | 183.75373 | 0 / 0 / 0 / 0 | — | — | 0 / 0 / 0 |
| regime_b2_track2a | Full-Res | 24/24 | 27.715813 | 8.1476805 | 15.192742 | 4.5121433 | 5.3909303 | 42.908555 | 37.517624 | 0 / 0 / 1 / 1 | 1 | 0 | 0 / 0 / 0 |
| regime_b2_track2a | Coarse-SPQL | 24/24 | 22.680647 | 3.1125143 | 23.108619 | 4.5121433 | 5.3909303 | 45.789266 | 40.398335 | 0 / 0 / 1 / 1 | 1 | 0.70833333 | 0 / 0 / 0 |
| regime_b2_track2b | Full-Res | 24/24 | 59.945004 | 40.376871 | 43.963502 | 1.7656685 | 0.22697785 | 103.90851 | 102.14284 | 0 / 0 / 0 / 0 | 1 | 0 | 0 / 0 / 0 |
| regime_b2_track2b | Coarse-SPQL | 24/24 | 54.477919 | 34.909787 | 68.595758 | 1.7656685 | 0.22697785 | 123.07368 | 121.30801 | 0 / 0 / 0 / 0 | 1 | 0 | 0 / 0 / 0 |
| plugin_ce_full_graph | — | 24/24 | 38.709963 | 19.141831 | — | — | — | — | — | — | — | — | 0 / 0 / 0 |

| Method | Mode | Lower ms | Policy ms | Single ms | Amortized ms | Anchor ms | RowReplan ms | Certificate ms | Policy evaluation ms | Greedy ms |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| regime_0_tabular | Full-Res | 0.14789708 | 4001.53 | 4001.6779 | 4001.6039 | — | — | — | — | — |
| regime_0_tabular | Coarse-SPQL | 0.14789708 | 1560.2822 | 1560.43 | 1560.3561 | — | — | — | — | — |
| regime_0_tabular_multistep_known | Full-Res | 3076.5644 | 3683.3996 | 6759.964 | 5221.6818 | — | — | — | — | — |
| regime_0_tabular_multistep_known | Coarse-SPQL | 3076.5644 | 1477.4017 | 4553.9661 | 3015.6839 | — | — | — | — | — |
| regime_0_tabular_multistep_radius | Full-Res | 4030.4093 | 3861.5265 | 7891.9358 | 5876.7312 | — | — | — | — | — |
| regime_0_tabular_multistep_radius | Coarse-SPQL | 4030.4093 | 1539.9275 | 5570.3368 | 3555.1322 | — | — | — | — | — |
| option_a_row_replan_2round | — | 0.14524104 | 6781.9118 | 6782.0571 | 6782.0571 | 671.88095 | 6110.0309 | 3542.6409 | 2168.4417 | 378.0896 |
| regime_b2_track2a | Full-Res | 4038.7182 | 13939.024 | 17977.743 | 15958.384 | — | — | — | — | — |
| regime_b2_track2a | Coarse-SPQL | 4038.7182 | 8769.6489 | 12808.367 | 10789.008 | — | — | — | — | — |
| regime_b2_track2b | Full-Res | 6194.9854 | 15793.345 | 21988.331 | 18890.838 | — | — | — | — | — |
| regime_b2_track2b | Coarse-SPQL | 6194.9854 | 9713.6077 | 15908.593 | 12811.1 | — | — | — | — | — |
| plugin_ce_full_graph | — | — | 24.389421 | 24.389421 | 24.389421 | — | — | — | — | — |

### 576794867

| Method | Mode | Verified | J | regret | U_minus_J | L_direct | L_row | U | W | W ≤ .15 / 10 / 15 / 20 | MAP avail. | MAP selected | Lower / global / RowReplan fallbacks |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| regime_0_tabular | Full-Res | 24/24 | 44.252888 | 27.136586 | 114.27345 | 0.025880487 | 0.025880487 | 158.52634 | 158.50046 | 0 / 0 / 0 / 0 | 0 | 0 | 24 / 0 / 0 |
| regime_0_tabular | Coarse-SPQL | 24/24 | 55.409236 | 38.292935 | 124.00745 | 0.025880487 | 0.025880487 | 179.41669 | 179.39081 | 0 / 0 / 0 / 0 | 0 | 0 | 24 / 0 / 0 |
| regime_0_tabular_multistep_known | Full-Res | 24/24 | 44.252888 | 27.136586 | 114.27345 | 0.20228852 | 1.0300802 | 158.52634 | 157.49626 | 0 / 0 / 0 / 0 | 0 | 0 | 0 / 0 / 0 |
| regime_0_tabular_multistep_known | Coarse-SPQL | 24/24 | 55.409236 | 38.292935 | 124.00745 | 0.20228852 | 1.0300802 | 179.41669 | 178.38661 | 0 / 0 / 0 / 0 | 0 | 0 | 0 / 0 / 0 |
| regime_0_tabular_multistep_radius | Full-Res | 24/24 | 44.283196 | 27.166895 | 114.68911 | 0.19440353 | 1.0290096 | 158.97231 | 157.9433 | 0 / 0 / 0 / 0 | 0 | 0 | 0 / 0 / 0 |
| regime_0_tabular_multistep_radius | Coarse-SPQL | 24/24 | 55.440206 | 38.323905 | 124.50575 | 0.19440353 | 1.0290096 | 179.94596 | 178.91695 | 0 / 0 / 0 / 0 | 0 | 0 | 0 / 0 / 0 |
| option_a_row_replan_2round | — | 24/24 | 39.85805 | 22.741749 | 113.60615 | — | 0.025880487 | 153.4642 | 153.43832 | 0 / 0 / 0 / 0 | — | — | 0 / 0 / 0 |
| regime_b2_track2a | Full-Res | 24/24 | 23.414752 | 6.2984505 | 13.453523 | 3.8570031 | 4.584362 | 36.868274 | 32.283912 | 0 / 0 / 2 / 2 | 1 | 0 | 0 / 0 / 0 |
| regime_b2_track2a | Coarse-SPQL | 24/24 | 18.191642 | 1.0753402 | 20.558037 | 3.8570031 | 4.584362 | 38.749678 | 34.165316 | 0 / 0 / 2 / 2 | 1 | 0.83333333 | 0 / 0 / 0 |
| regime_b2_track2b | Full-Res | 24/24 | 50.384456 | 33.268155 | 35.10316 | 1.6104522 | 0.28588495 | 85.487616 | 83.877164 | 0 / 0 / 0 / 0 | 1 | 0 | 0 / 0 / 0 |
| regime_b2_track2b | Coarse-SPQL | 24/24 | 45.446187 | 28.329885 | 53.043641 | 1.6104522 | 0.28588495 | 98.489828 | 96.879376 | 0 / 0 / 0 / 0 | 1 | 0 | 0 / 0 / 0 |
| plugin_ce_full_graph | — | 24/24 | 31.452547 | 14.336245 | — | — | — | — | — | — | — | — | 0 / 0 / 0 |

| Method | Mode | Lower ms | Policy ms | Single ms | Amortized ms | Anchor ms | RowReplan ms | Certificate ms | Policy evaluation ms | Greedy ms |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| regime_0_tabular | Full-Res | 0.162532 | 3967.4765 | 3967.6391 | 3967.5578 | — | — | — | — | — |
| regime_0_tabular | Coarse-SPQL | 0.162532 | 1490.6625 | 1490.825 | 1490.7438 | — | — | — | — | — |
| regime_0_tabular_multistep_known | Full-Res | 3107.8841 | 3673.8447 | 6781.7287 | 5227.7867 | — | — | — | — | — |
| regime_0_tabular_multistep_known | Coarse-SPQL | 3107.8841 | 1449.3582 | 4557.2423 | 3003.3002 | — | — | — | — | — |
| regime_0_tabular_multistep_radius | Full-Res | 3928.6142 | 3901.8194 | 7830.4335 | 5866.1264 | — | — | — | — | — |
| regime_0_tabular_multistep_radius | Coarse-SPQL | 3928.6142 | 1453.4076 | 5382.0218 | 3417.7147 | — | — | — | — | — |
| option_a_row_replan_2round | — | 0.13488537 | 6824.2192 | 6824.3541 | 6824.3541 | 676.89668 | 6147.3226 | 3591.5147 | 2161.804 | 373.06906 |
| regime_b2_track2a | Full-Res | 4113.3984 | 14111.568 | 18224.966 | 16168.267 | — | — | — | — | — |
| regime_b2_track2a | Coarse-SPQL | 4113.3984 | 8549.2369 | 12662.635 | 10605.936 | — | — | — | — | — |
| regime_b2_track2b | Full-Res | 6272.9753 | 16072.011 | 22344.986 | 19208.499 | — | — | — | — | — |
| regime_b2_track2b | Coarse-SPQL | 6272.9753 | 9001.9852 | 15274.96 | 12138.473 | — | — | — | — | — |
| plugin_ce_full_graph | — | — | 28.173305 | 28.173305 | 28.173305 | — | — | — | — | — |

### 311023027

| Method | Mode | Verified | J | regret | U_minus_J | L_direct | L_row | U | W | W ≤ .15 / 10 / 15 / 20 | MAP avail. | MAP selected | Lower / global / RowReplan fallbacks |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| regime_0_tabular | Full-Res | 24/24 | 46.780323 | 28.491875 | 122.42335 | 0.025834815 | 0.025834815 | 169.20367 | 169.17784 | 0 / 0 / 0 / 0 | 0 | 0 | 24 / 0 / 0 |
| regime_0_tabular | Coarse-SPQL | 24/24 | 59.912661 | 41.624212 | 133.10212 | 0.025834815 | 0.025834815 | 193.01478 | 192.98894 | 0 / 0 / 0 / 0 | 0 | 0 | 24 / 0 / 0 |
| regime_0_tabular_multistep_known | Full-Res | 24/24 | 46.780323 | 28.491875 | 122.42335 | 0.27929155 | 1.1078396 | 169.20367 | 168.09583 | 0 / 0 / 0 / 0 | 0 | 0 | 0 / 0 / 0 |
| regime_0_tabular_multistep_known | Coarse-SPQL | 24/24 | 59.912661 | 41.624212 | 133.10212 | 0.27929155 | 1.1078396 | 193.01478 | 191.90694 | 0 / 0 / 0 / 0 | 0 | 0 | 0 / 0 / 0 |
| regime_0_tabular_multistep_radius | Full-Res | 24/24 | 46.809176 | 28.520727 | 122.8696 | 0.27498165 | 1.1061151 | 169.67877 | 168.57266 | 0 / 0 / 0 / 0 | 0 | 0 | 0 / 0 / 0 |
| regime_0_tabular_multistep_radius | Coarse-SPQL | 24/24 | 59.948159 | 41.659711 | 133.64211 | 0.27498165 | 1.1061151 | 193.59027 | 192.48415 | 0 / 0 / 0 / 0 | 0 | 0 | 0 / 0 / 0 |
| option_a_row_replan_2round | — | 24/24 | 42.648875 | 24.360426 | 121.5024 | — | 0.025834815 | 164.15127 | 164.12544 | 0 / 0 / 0 / 0 | — | — | 0 / 0 / 0 |
| regime_b2_track2a | Full-Res | 24/24 | 25.08405 | 6.7956017 | 14.38229 | 4.0113957 | 4.8038587 | 39.46634 | 34.662481 | 0 / 0 / 0 / 0 | 1 | 0.041666667 | 0 / 0 / 0 |
| regime_b2_track2a | Coarse-SPQL | 24/24 | 19.282946 | 0.99449772 | 22.466368 | 4.0113957 | 4.8038587 | 41.749314 | 36.945455 | 0 / 0 / 0 / 0 | 1 | 0.875 | 0 / 0 / 0 |
| regime_b2_track2b | Full-Res | 24/24 | 53.258149 | 34.969701 | 39.444314 | 1.6206588 | 0.1920406 | 92.702464 | 91.081805 | 0 / 0 / 0 / 0 | 1 | 0 | 0 / 0 / 0 |
| regime_b2_track2b | Coarse-SPQL | 24/24 | 49.374502 | 31.086053 | 60.555896 | 1.6206588 | 0.1920406 | 109.9304 | 108.30974 | 0 / 0 / 0 / 0 | 1 | 0 | 0 / 0 / 0 |
| plugin_ce_full_graph | — | 24/24 | 34.39825 | 16.109802 | — | — | — | — | — | — | — | — | 0 / 0 / 0 |

| Method | Mode | Lower ms | Policy ms | Single ms | Amortized ms | Anchor ms | RowReplan ms | Certificate ms | Policy evaluation ms | Greedy ms |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| regime_0_tabular | Full-Res | 0.12730958 | 3932.5874 | 3932.7147 | 3932.6511 | — | — | — | — | — |
| regime_0_tabular | Coarse-SPQL | 0.12730958 | 1486.5032 | 1486.6305 | 1486.5668 | — | — | — | — | — |
| regime_0_tabular_multistep_known | Full-Res | 3123.9798 | 3676.7098 | 6800.6897 | 5238.6997 | — | — | — | — | — |
| regime_0_tabular_multistep_known | Coarse-SPQL | 3123.9798 | 1397.872 | 4521.8519 | 2959.862 | — | — | — | — | — |
| regime_0_tabular_multistep_radius | Full-Res | 3908.0357 | 3920.6526 | 7828.6883 | 5874.6704 | — | — | — | — | — |
| regime_0_tabular_multistep_radius | Coarse-SPQL | 3908.0357 | 1454.7314 | 5362.7671 | 3408.7493 | — | — | — | — | — |
| option_a_row_replan_2round | — | 0.14825858 | 6620.3035 | 6620.4518 | 6620.4518 | 685.50553 | 5934.798 | 3465.5043 | 2081.6846 | 367.37145 |
| regime_b2_track2a | Full-Res | 3872.9316 | 14523.816 | 18396.748 | 16460.282 | — | — | — | — | — |
| regime_b2_track2a | Coarse-SPQL | 3872.9316 | 7980.383 | 11853.315 | 9916.8489 | — | — | — | — | — |
| regime_b2_track2b | Full-Res | 6000.2888 | 16346.827 | 22347.115 | 19346.971 | — | — | — | — | — |
| regime_b2_track2b | Coarse-SPQL | 6000.2888 | 9386.7303 | 15387.019 | 12386.875 | — | — | — | — | — |
| plugin_ce_full_graph | — | — | 35.979104 | 35.979104 | 35.979104 | — | — | — | — | — |

### 2146205772

| Method | Mode | Verified | J | regret | U_minus_J | L_direct | L_row | U | W | W ≤ .15 / 10 / 15 / 20 | MAP avail. | MAP selected | Lower / global / RowReplan fallbacks |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| regime_0_tabular | Full-Res | 24/24 | 47.982142 | 29.509114 | 129.72494 | 0.026306091 | 0.026306091 | 177.70708 | 177.68077 | 0 / 0 / 0 / 0 | 0 | 0 | 24 / 0 / 0 |
| regime_0_tabular | Coarse-SPQL | 24/24 | 60.676145 | 42.203118 | 140.95091 | 0.026306091 | 0.026306091 | 201.62706 | 201.60075 | 0 / 0 / 0 / 0 | 0 | 0 | 24 / 0 / 0 |
| regime_0_tabular_multistep_known | Full-Res | 24/24 | 47.982142 | 29.509114 | 129.72494 | 0.53558032 | 1.1324893 | 177.70708 | 176.57459 | 0 / 0 / 0 / 0 | 0 | 0 | 0 / 0 / 0 |
| regime_0_tabular_multistep_known | Coarse-SPQL | 24/24 | 60.676145 | 42.203118 | 140.95091 | 0.53558032 | 1.1324893 | 201.62706 | 200.49457 | 0 / 0 / 0 / 0 | 0 | 0 | 0 / 0 / 0 |
| regime_0_tabular_multistep_radius | Full-Res | 24/24 | 48.011154 | 29.538127 | 130.1967 | 0.52708 | 1.1310386 | 178.20786 | 177.07682 | 0 / 0 / 0 / 0 | 0 | 0 | 0 / 0 / 0 |
| regime_0_tabular_multistep_radius | Coarse-SPQL | 24/24 | 60.719482 | 42.246455 | 141.51346 | 0.52708 | 1.1310386 | 202.23295 | 201.10191 | 0 / 0 / 0 / 0 | 0 | 0 | 0 / 0 / 0 |
| option_a_row_replan_2round | — | 24/24 | 43.933955 | 25.460927 | 128.7627 | — | 0.026306091 | 172.69666 | 172.67035 | 0 / 0 / 0 / 0 | — | — | 0 / 0 / 0 |
| regime_b2_track2a | Full-Res | 24/24 | 25.930811 | 7.457784 | 14.829042 | 4.2427492 | 5.0245317 | 40.759853 | 35.735322 | 0 / 0 / 0 / 2 | 1 | 0 | 0 / 0 / 0 |
| regime_b2_track2a | Coarse-SPQL | 24/24 | 20.259972 | 1.7869443 | 23.093004 | 4.2427492 | 5.0245317 | 43.352975 | 38.328444 | 0 / 0 / 0 / 1 | 1 | 0.79166667 | 0 / 0 / 0 |
| regime_b2_track2b | Full-Res | 24/24 | 56.746093 | 38.273066 | 39.310544 | 1.6454048 | 0.1877791 | 96.056638 | 94.411233 | 0 / 0 / 0 / 0 | 1 | 0 | 0 / 0 / 0 |
| regime_b2_track2b | Coarse-SPQL | 24/24 | 51.425795 | 32.952767 | 59.815418 | 1.6454048 | 0.1877791 | 111.24121 | 109.59581 | 0 / 0 / 0 / 0 | 1 | 0 | 0 / 0 / 0 |
| plugin_ce_full_graph | — | 24/24 | 35.54924 | 17.076212 | — | — | — | — | — | — | — | — | 0 / 0 / 0 |

| Method | Mode | Lower ms | Policy ms | Single ms | Amortized ms | Anchor ms | RowReplan ms | Certificate ms | Policy evaluation ms | Greedy ms |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| regime_0_tabular | Full-Res | 0.13506621 | 3945.1597 | 3945.2948 | 3945.2272 | — | — | — | — | — |
| regime_0_tabular | Coarse-SPQL | 0.13506621 | 1488.7626 | 1488.8976 | 1488.8301 | — | — | — | — | — |
| regime_0_tabular_multistep_known | Full-Res | 2986.538 | 3731.0861 | 6717.624 | 5224.3551 | — | — | — | — | — |
| regime_0_tabular_multistep_known | Coarse-SPQL | 2986.538 | 1419.1762 | 4405.7142 | 2912.4452 | — | — | — | — | — |
| regime_0_tabular_multistep_radius | Full-Res | 4038.139 | 3833.6565 | 7871.7955 | 5852.726 | — | — | — | — | — |
| regime_0_tabular_multistep_radius | Coarse-SPQL | 4038.139 | 1517.8349 | 5555.9739 | 3536.9044 | — | — | — | — | — |
| option_a_row_replan_2round | — | 0.13502013 | 6605.9228 | 6606.0578 | 6606.0578 | 674.04086 | 5931.8819 | 3460.5584 | 2081.684 | 369.4508 |
| regime_b2_track2a | Full-Res | 3746.8442 | 14289.265 | 18036.109 | 16162.687 | — | — | — | — | — |
| regime_b2_track2a | Coarse-SPQL | 3746.8442 | 8131.59 | 11878.434 | 10005.012 | — | — | — | — | — |
| regime_b2_track2b | Full-Res | 6008.9348 | 16506.518 | 22515.453 | 19510.985 | — | — | — | — | — |
| regime_b2_track2b | Coarse-SPQL | 6008.9348 | 9457.8615 | 15466.796 | 12462.329 | — | — | — | — | — |
| plugin_ce_full_graph | — | — | 32.770919 | 32.770919 | 32.770919 | — | — | — | — | — |

### 1881862522

| Method | Mode | Verified | J | regret | U_minus_J | L_direct | L_row | U | W | W ≤ .15 / 10 / 15 / 20 | MAP avail. | MAP selected | Lower / global / RowReplan fallbacks |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| regime_0_tabular | Full-Res | 24/24 | 52.902687 | 33.259973 | 144.41188 | 0.025956721 | 0.025956721 | 197.31457 | 197.28861 | 0 / 0 / 0 / 0 | 0 | 0 | 24 / 0 / 0 |
| regime_0_tabular | Coarse-SPQL | 24/24 | 66.608463 | 46.965749 | 156.05502 | 0.025956721 | 0.025956721 | 222.66348 | 222.63753 | 0 / 0 / 0 / 0 | 0 | 0 | 24 / 0 / 0 |
| regime_0_tabular_multistep_known | Full-Res | 24/24 | 52.902687 | 33.259973 | 144.41188 | 0.57616231 | 1.2674489 | 197.31457 | 196.04712 | 0 / 0 / 0 / 0 | 0 | 0 | 0 / 0 / 0 |
| regime_0_tabular_multistep_known | Coarse-SPQL | 24/24 | 66.608463 | 46.965749 | 156.05502 | 0.57616231 | 1.2674489 | 222.66348 | 221.39603 | 0 / 0 / 0 / 0 | 0 | 0 | 0 / 0 / 0 |
| regime_0_tabular_multistep_radius | Full-Res | 24/24 | 52.93587 | 33.293155 | 144.93945 | 0.53968513 | 1.2654851 | 197.87532 | 196.60984 | 0 / 0 / 0 / 0 | 0 | 0 | 0 / 0 / 0 |
| regime_0_tabular_multistep_radius | Coarse-SPQL | 24/24 | 66.644876 | 47.002162 | 156.68569 | 0.53968513 | 1.2654851 | 223.33056 | 222.06508 | 0 / 0 / 0 / 0 | 0 | 0 | 0 / 0 / 0 |
| option_a_row_replan_2round | — | 24/24 | 48.026482 | 28.383768 | 143.35262 | — | 0.025956721 | 191.3791 | 191.35314 | 0 / 0 / 0 / 0 | — | — | 0 / 0 / 0 |
| regime_b2_track2a | Full-Res | 24/24 | 28.628021 | 8.9853063 | 16.33392 | 4.5280451 | 5.3741461 | 44.961941 | 39.587795 | 0 / 0 / 0 / 2 | 1 | 0 | 0 / 0 / 0 |
| regime_b2_track2a | Coarse-SPQL | 24/24 | 20.347108 | 0.70439325 | 27.401515 | 4.5280451 | 5.3741461 | 47.748622 | 42.374476 | 0 / 0 / 0 / 0 | 1 | 0.91666667 | 0 / 0 / 0 |
| regime_b2_track2b | Full-Res | 24/24 | 61.302543 | 41.659829 | 42.330707 | 1.8679526 | 0.38829111 | 103.63325 | 101.7653 | 0 / 0 / 0 / 0 | 1 | 0 | 0 / 0 / 0 |
| regime_b2_track2b | Coarse-SPQL | 24/24 | 55.343745 | 35.701031 | 64.42043 | 1.8679526 | 0.38829111 | 119.76418 | 117.89622 | 0 / 0 / 0 / 0 | 1 | 0 | 0 / 0 / 0 |
| plugin_ce_full_graph | — | 24/24 | 39.163129 | 19.520415 | — | — | — | — | — | — | — | — | 0 / 0 / 0 |

| Method | Mode | Lower ms | Policy ms | Single ms | Amortized ms | Anchor ms | RowReplan ms | Certificate ms | Policy evaluation ms | Greedy ms |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| regime_0_tabular | Full-Res | 0.12545579 | 3955.2198 | 3955.3452 | 3955.2825 | — | — | — | — | — |
| regime_0_tabular | Coarse-SPQL | 0.12545579 | 1527.0579 | 1527.1833 | 1527.1206 | — | — | — | — | — |
| regime_0_tabular_multistep_known | Full-Res | 3071.7021 | 3738.1036 | 6809.8057 | 5273.9547 | — | — | — | — | — |
| regime_0_tabular_multistep_known | Coarse-SPQL | 3071.7021 | 1457.3041 | 4529.0062 | 2993.1551 | — | — | — | — | — |
| regime_0_tabular_multistep_radius | Full-Res | 3945.7957 | 3864.6788 | 7810.4745 | 5837.5767 | — | — | — | — | — |
| regime_0_tabular_multistep_radius | Coarse-SPQL | 3945.7957 | 1467.8794 | 5413.675 | 3440.7772 | — | — | — | — | — |
| option_a_row_replan_2round | — | 0.12442162 | 6765.0415 | 6765.1659 | 6765.1659 | 683.98253 | 6081.059 | 3515.6279 | 2163.6436 | 380.74585 |
| regime_b2_track2a | Full-Res | 3991.3031 | 14136.23 | 18127.533 | 16131.882 | — | — | — | — | — |
| regime_b2_track2a | Coarse-SPQL | 3991.3031 | 8680.3911 | 12671.694 | 10676.043 | — | — | — | — | — |
| regime_b2_track2b | Full-Res | 6551.7146 | 15482.421 | 22034.135 | 18758.278 | — | — | — | — | — |
| regime_b2_track2b | Coarse-SPQL | 6551.7146 | 9605.7808 | 16157.495 | 12881.638 | — | — | — | — | — |
| plugin_ce_full_graph | — | — | 27.689171 | 27.689171 | 27.689171 | — | — | — | — | — |

### 1386095214

| Method | Mode | Verified | J | regret | U_minus_J | L_direct | L_row | U | W | W ≤ .15 / 10 / 15 / 20 | MAP avail. | MAP selected | Lower / global / RowReplan fallbacks |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| regime_0_tabular | Full-Res | 24/24 | 56.543044 | 35.03421 | 147.45393 | 0.026543343 | 0.026543343 | 203.99697 | 203.97043 | 0 / 0 / 0 / 0 | 0 | 0 | 24 / 0 / 0 |
| regime_0_tabular | Coarse-SPQL | 24/24 | 72.413785 | 50.90495 | 159.79042 | 0.026543343 | 0.026543343 | 232.20421 | 232.17766 | 0 / 0 / 0 / 0 | 0 | 0 | 24 / 0 / 0 |
| regime_0_tabular_multistep_known | Full-Res | 24/24 | 56.543044 | 35.03421 | 147.45393 | 0.44494306 | 1.2606739 | 203.99697 | 202.7363 | 0 / 0 / 0 / 0 | 0 | 0 | 0 / 0 / 0 |
| regime_0_tabular_multistep_known | Coarse-SPQL | 24/24 | 72.413785 | 50.90495 | 159.79042 | 0.44494306 | 1.2606739 | 232.20421 | 230.94353 | 0 / 0 / 0 / 0 | 0 | 0 | 0 / 0 / 0 |
| regime_0_tabular_multistep_radius | Full-Res | 24/24 | 56.580371 | 35.071536 | 147.98595 | 0.45668742 | 1.2585257 | 204.56632 | 203.30779 | 0 / 0 / 0 / 0 | 0 | 0 | 0 / 0 / 0 |
| regime_0_tabular_multistep_radius | Coarse-SPQL | 24/24 | 72.45454 | 50.945705 | 160.4415 | 0.45668742 | 1.2585257 | 232.89604 | 231.63752 | 0 / 0 / 0 / 0 | 0 | 0 | 0 / 0 / 0 |
| option_a_row_replan_2round | — | 24/24 | 51.135061 | 29.626226 | 146.38361 | — | 0.026543343 | 197.51867 | 197.49213 | 0 / 0 / 0 / 0 | — | — | 0 / 0 / 0 |
| regime_b2_track2a | Full-Res | 24/24 | 29.23299 | 7.7241554 | 16.616835 | 4.881854 | 5.8216977 | 45.849825 | 40.028128 | 0 / 0 / 0 / 2 | 1 | 0.041666667 | 0 / 0 / 0 |
| regime_b2_track2a | Coarse-SPQL | 24/24 | 22.14206 | 0.63322554 | 25.786998 | 4.881854 | 5.8216977 | 47.929059 | 42.107361 | 0 / 0 / 0 / 1 | 1 | 0.91666667 | 0 / 0 / 0 |
| regime_b2_track2b | Full-Res | 24/24 | 65.733448 | 44.224614 | 43.72991 | 1.8286845 | 0.30138286 | 109.46336 | 107.63467 | 0 / 0 / 0 / 0 | 1 | 0 | 0 / 0 / 0 |
| regime_b2_track2b | Coarse-SPQL | 24/24 | 60.205208 | 38.696373 | 67.248636 | 1.8286845 | 0.30138286 | 127.45384 | 125.62516 | 0 / 0 / 0 / 0 | 1 | 0 | 0 / 0 / 0 |
| plugin_ce_full_graph | — | 24/24 | 41.052648 | 19.543813 | — | — | — | — | — | — | — | — | 0 / 0 / 0 |

| Method | Mode | Lower ms | Policy ms | Single ms | Amortized ms | Anchor ms | RowReplan ms | Certificate ms | Policy evaluation ms | Greedy ms |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| regime_0_tabular | Full-Res | 0.13726117 | 3932.7084 | 3932.8457 | 3932.7771 | — | — | — | — | — |
| regime_0_tabular | Coarse-SPQL | 0.13726117 | 1503.5183 | 1503.6555 | 1503.5869 | — | — | — | — | — |
| regime_0_tabular_multistep_known | Full-Res | 3093.7611 | 3714.7246 | 6808.4857 | 5261.6052 | — | — | — | — | — |
| regime_0_tabular_multistep_known | Coarse-SPQL | 3093.7611 | 1414.8169 | 4508.578 | 2961.6975 | — | — | — | — | — |
| regime_0_tabular_multistep_radius | Full-Res | 3934.3217 | 3891.328 | 7825.6497 | 5858.4889 | — | — | — | — | — |
| regime_0_tabular_multistep_radius | Coarse-SPQL | 3934.3217 | 1481.6836 | 5416.0053 | 3448.8445 | — | — | — | — | — |
| option_a_row_replan_2round | — | 0.12941608 | 6824.1381 | 6824.2675 | 6824.2675 | 689.2356 | 6134.9025 | 3543.1426 | 2189.8602 | 381.57078 |
| regime_b2_track2a | Full-Res | 4043.2695 | 14189.224 | 18232.494 | 16210.859 | — | — | — | — | — |
| regime_b2_track2a | Coarse-SPQL | 4043.2695 | 7863.1694 | 11906.439 | 9884.8042 | — | — | — | — | — |
| regime_b2_track2b | Full-Res | 5971.8745 | 15805.121 | 21776.995 | 18791.058 | — | — | — | — | — |
| regime_b2_track2b | Coarse-SPQL | 5971.8745 | 9455.6571 | 15427.532 | 12441.594 | — | — | — | — | — |
| plugin_ce_full_graph | — | — | 46.90312 | 46.90312 | 46.90312 | — | — | — | — | — |

### Pooled

| Method | Mode | Verified | J | regret | U_minus_J | L_direct | L_row | U | W | W ≤ .15 / 10 / 15 / 20 | MAP avail. | MAP selected | Lower / global / RowReplan fallbacks |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| regime_0_tabular | Full-Res | 192/192 | 49.787329 | 30.722656 | 131.32498 | 0.026116573 | 0.026116573 | 181.11231 | 181.08619 | 0 / 0 / 0 / 0 | 0 | 0 | 192 / 0 / 0 |
| regime_0_tabular | Coarse-SPQL | 192/192 | 62.876291 | 43.811618 | 142.47796 | 0.026116573 | 0.026116573 | 205.35426 | 205.32814 | 0 / 0 / 0 / 0 | 0 | 0 | 192 / 0 / 0 |
| regime_0_tabular_multistep_known | Full-Res | 192/192 | 49.787329 | 30.722656 | 131.32498 | 0.41288743 | 1.1624437 | 181.11231 | 179.94987 | 0 / 0 / 0 / 0 | 0 | 0 | 0 / 0 / 0 |
| regime_0_tabular_multistep_known | Coarse-SPQL | 192/192 | 62.876291 | 43.811618 | 142.47796 | 0.41288743 | 1.1624437 | 205.35426 | 204.19181 | 0 / 0 / 0 / 0 | 0 | 0 | 0 / 0 / 0 |
| regime_0_tabular_multistep_radius | Full-Res | 192/192 | 49.818546 | 30.753872 | 131.80292 | 0.41117458 | 1.160743 | 181.62147 | 180.46072 | 0 / 0 / 0 / 0 | 0 | 0 | 0 / 0 / 0 |
| regime_0_tabular_multistep_radius | Coarse-SPQL | 192/192 | 62.91258 | 43.847906 | 143.05334 | 0.41117458 | 1.160743 | 205.96592 | 204.80518 | 0 / 0 / 0 / 0 | 0 | 0 | 0 / 0 / 0 |
| option_a_row_replan_2round | — | 192/192 | 45.254805 | 26.190131 | 130.41966 | — | 0.026116573 | 175.67447 | 175.64835 | 0 / 0 / 0 / 0 | — | — | 0 / 0 / 0 |
| regime_b2_track2a | Full-Res | 192/192 | 26.434569 | 7.3698956 | 15.070262 | 4.3732123 | 5.2130774 | 41.504831 | 36.291753 | 0 / 0 / 3 / 10 | 1 | 0.026041667 | 0 / 0 / 0 |
| regime_b2_track2a | Coarse-SPQL | 192/192 | 20.241311 | 1.1766377 | 23.631039 | 4.3732123 | 5.2130774 | 43.872351 | 38.659273 | 0 / 0 / 3 / 5 | 1 | 0.86458333 | 0 / 0 / 0 |
| regime_b2_track2b | Full-Res | 192/192 | 57.397187 | 38.332513 | 40.076773 | 1.739999 | 0.26607076 | 97.473959 | 95.73396 | 0 / 0 / 0 / 0 | 1 | 0 | 0 / 0 / 0 |
| regime_b2_track2b | Coarse-SPQL | 192/192 | 52.193985 | 33.129311 | 61.560672 | 1.739999 | 0.26607076 | 113.75466 | 112.01466 | 0 / 0 / 0 / 0 | 1 | 0 | 0 / 0 / 0 |
| plugin_ce_full_graph | — | 192/192 | 36.55577 | 17.491097 | — | — | — | — | — | — | — | — | 0 / 0 / 0 |

| Method | Mode | Lower ms | Policy ms | Single ms | Amortized ms | Anchor ms | RowReplan ms | Certificate ms | Policy evaluation ms | Greedy ms |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| regime_0_tabular | Full-Res | 0.13714592 | 3931.1254 | 3931.2625 | 3931.1939 | — | — | — | — | — |
| regime_0_tabular | Coarse-SPQL | 0.13714592 | 1500.6398 | 1500.7769 | 1500.7084 | — | — | — | — | — |
| regime_0_tabular_multistep_known | Full-Res | 3068.065 | 3683.2584 | 6751.3234 | 5217.2909 | — | — | — | — | — |
| regime_0_tabular_multistep_known | Coarse-SPQL | 3068.065 | 1425.8328 | 4493.8978 | 2959.8653 | — | — | — | — | — |
| regime_0_tabular_multistep_radius | Full-Res | 3955.8481 | 3848.3563 | 7804.2044 | 5826.2804 | — | — | — | — | — |
| regime_0_tabular_multistep_radius | Coarse-SPQL | 3955.8481 | 1468.8142 | 5424.6623 | 3446.7383 | — | — | — | — | — |
| option_a_row_replan_2round | — | 0.13578459 | 6683.6989 | 6683.8347 | 6683.8347 | 679.71619 | 6003.9827 | 3492.5629 | 2119.0101 | 371.91608 |
| regime_b2_track2a | Full-Res | 3974.549 | 14107.43 | 18081.979 | 16094.705 | — | — | — | — | — |
| regime_b2_track2a | Coarse-SPQL | 3974.549 | 8354.0265 | 12328.576 | 10341.301 | — | — | — | — | — |
| regime_b2_track2b | Full-Res | 6092.1565 | 15911.952 | 22004.109 | 18958.031 | — | — | — | — | — |
| regime_b2_track2b | Coarse-SPQL | 6092.1565 | 9438.7095 | 15530.866 | 12484.788 | — | — | — | — | — |
| plugin_ce_full_graph | — | — | 33.883111 | 33.883111 | 33.883111 | — | — | — | — | — |

## Acquisition, Track 2B escape diagnostics, and structural cost witnesses

| Map | Acquisition ms | 2B prefix visits median | 2B prefix degree median | 2B raw hits | 2B effective hits | 2B suffix escape rate | 2B Coarse KL | 2B Full KL | 2A witness | 2B witness |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 2111130386 | 3195.5317 | 14 | 6 | 205222 | 204957 | 0.10773043 | 8.2469731 | 23.195931 | True (norm 0.43422113, tail ratio 0.064067737) | True (norm 0.43422113, tail ratio 0.064067737) |
| 387613768 | 2960.548 | 14 | 6 | 205189 | 204981 | 0.10787391 | 9.1075482 | 26.210087 | True (norm 0.43615103, tail ratio 0.078150339) | True (norm 0.43615103, tail ratio 0.078150339) |
| 1175961594 | 2967.9127 | 14 | 6 | 204675 | 204480 | 0.1101087 | 9.9514701 | 30.089547 | True (norm 0.43851604, tail ratio 0.061841624) | True (norm 0.43851604, tail ratio 0.061841624) |
| 576794867 | 3116.2444 | 14 | 6 | 205052 | 204864 | 0.10846957 | 8.1300762 | 21.16714 | True (norm 0.43712246, tail ratio 0.061664855) | True (norm 0.43712246, tail ratio 0.061664855) |
| 311023027 | 3128.2456 | 14 | 6 | 204137 | 203931 | 0.11244783 | 7.9103363 | 24.732487 | True (norm 0.43638242, tail ratio 0.067831333) | True (norm 0.43638242, tail ratio 0.067831333) |
| 2146205772 | 2963.1526 | 14 | 6 | 204623 | 204384 | 0.11033478 | 9.5431135 | 24.048193 | True (norm 0.43766807, tail ratio 0.064190542) | True (norm 0.43766807, tail ratio 0.064190542) |
| 1881862522 | 3114.2897 | 14 | 6 | 204112 | 203872 | 0.11255652 | 10.157218 | 27.30021 | True (norm 0.43736898, tail ratio 0.060061006) | True (norm 0.43736898, tail ratio 0.060061006) |
| 1386095214 | 2948.1218 | 14 | 6 | 204253 | 204015 | 0.11194348 | 10.091373 | 25.541703 | True (norm 0.43670869, tail ratio 0.067435235) | True (norm 0.43670869, tail ratio 0.067435235) |
| Pooled | 3049.2558 | 14 | 6 | 1637263 | 1635484 | 0.11018315 | 9.1422636 | 25.285662 | — | — |

The pooled acquisition time and prefix medians average the per-map values.


### Planner initialization and GoF fallbacks

| Map | Method | Initialization ms | Cost fallback | Transition fallback |
| --- | --- | --- | --- | --- |
| 2111130386 | regime_0_tabular | 9870.2059 | False | False |
| 2111130386 | regime_0_tabular_multistep_known | 9563.4159 | False | False |
| 2111130386 | regime_0_tabular_multistep_radius | 11673.974 | False | False |
| 2111130386 | option_a_row_replan_2round | 9815.9962 | False | False |
| 2111130386 | regime_b2_track2a | 52806.562 | False | False |
| 2111130386 | regime_b2_track2b | 33669.581 | False | False |
| 2111130386 | plugin_ce_full_graph | 159.77509 | False | False |
| 387613768 | regime_0_tabular | 10568.803 | False | False |
| 387613768 | regime_0_tabular_multistep_known | 9889.5467 | False | False |
| 387613768 | regime_0_tabular_multistep_radius | 11946.747 | False | False |
| 387613768 | option_a_row_replan_2round | 10991.509 | False | False |
| 387613768 | regime_b2_track2a | 51647.209 | False | False |
| 387613768 | regime_b2_track2b | 37802.097 | False | False |
| 387613768 | plugin_ce_full_graph | 137.14169 | False | False |
| 1175961594 | regime_0_tabular | 9805.2583 | False | False |
| 1175961594 | regime_0_tabular_multistep_known | 9910.9799 | False | False |
| 1175961594 | regime_0_tabular_multistep_radius | 12158.107 | False | False |
| 1175961594 | option_a_row_replan_2round | 10593.557 | False | False |
| 1175961594 | regime_b2_track2a | 49224.46 | False | False |
| 1175961594 | regime_b2_track2b | 35534.571 | False | False |
| 1175961594 | plugin_ce_full_graph | 133.90448 | False | False |
| 576794867 | regime_0_tabular | 10197.113 | False | False |
| 576794867 | regime_0_tabular_multistep_known | 10518.822 | False | False |
| 576794867 | regime_0_tabular_multistep_radius | 12425.469 | False | False |
| 576794867 | option_a_row_replan_2round | 9870.5633 | False | False |
| 576794867 | regime_b2_track2a | 52002.174 | False | False |
| 576794867 | regime_b2_track2b | 35832.686 | False | False |
| 576794867 | plugin_ce_full_graph | 107.97622 | False | False |
| 311023027 | regime_0_tabular | 10357.274 | False | False |
| 311023027 | regime_0_tabular_multistep_known | 10492.826 | False | False |
| 311023027 | regime_0_tabular_multistep_radius | 12796.372 | False | False |
| 311023027 | option_a_row_replan_2round | 10125.14 | False | False |
| 311023027 | regime_b2_track2a | 50301.26 | False | False |
| 311023027 | regime_b2_track2b | 37752.426 | False | False |
| 311023027 | plugin_ce_full_graph | 179.29095 | False | False |
| 2146205772 | regime_0_tabular | 9862.3783 | False | False |
| 2146205772 | regime_0_tabular_multistep_known | 10080.858 | False | False |
| 2146205772 | regime_0_tabular_multistep_radius | 11671.408 | False | False |
| 2146205772 | option_a_row_replan_2round | 9750.0802 | False | False |
| 2146205772 | regime_b2_track2a | 51045.792 | False | False |
| 2146205772 | regime_b2_track2b | 37759.273 | False | False |
| 2146205772 | plugin_ce_full_graph | 212.38712 | False | False |
| 1881862522 | regime_0_tabular | 10085.802 | False | False |
| 1881862522 | regime_0_tabular_multistep_known | 10058.158 | False | False |
| 1881862522 | regime_0_tabular_multistep_radius | 12744.741 | False | False |
| 1881862522 | option_a_row_replan_2round | 9735.1954 | False | False |
| 1881862522 | regime_b2_track2a | 52694.38 | False | False |
| 1881862522 | regime_b2_track2b | 35441.406 | False | False |
| 1881862522 | plugin_ce_full_graph | 155.13389 | False | False |
| 1386095214 | regime_0_tabular | 10645.206 | False | False |
| 1386095214 | regime_0_tabular_multistep_known | 10440.381 | False | False |
| 1386095214 | regime_0_tabular_multistep_radius | 12070.987 | False | False |
| 1386095214 | option_a_row_replan_2round | 10041.892 | False | False |
| 1386095214 | regime_b2_track2a | 52134.756 | False | False |
| 1386095214 | regime_b2_track2b | 38593.207 | False | False |
| 1386095214 | plugin_ce_full_graph | 207.86456 | False | False |
| Pooled | regime_0_tabular | 10174.005 | 0 | 0 |
| Pooled | regime_0_tabular_multistep_known | 10119.373 | 0 | 0 |
| Pooled | regime_0_tabular_multistep_radius | 12185.975 | 0 | 0 |
| Pooled | option_a_row_replan_2round | 10115.492 | 0 | 0 |
| Pooled | regime_b2_track2a | 51482.074 | 0 | 0 |
| Pooled | regime_b2_track2b | 36548.156 | 0 | 0 |
| Pooled | plugin_ce_full_graph | 161.68425 | 0 | 0 |
