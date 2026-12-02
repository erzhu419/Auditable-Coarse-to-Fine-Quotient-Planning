**The four suites reproduce the reported oracle totals, with zero violations and zero undecided checks. The audit still needs a fix.** The requested Git diff is nonempty, and Suite 1’s retained files lack the records needed to verify the Proposition 5 table and the RKHS spectral diagnostics at publication precision. A read-only replay confirmed all Proposition 5 oracle outcomes but produced different table values. No repository files were modified.

## Integrity and oracle reconciliation

All three available manifests matched all six files they list. The Phase 3 digest independently recomputed from both `7a103e9` and the working tree was `ea0a30102cec70ee198581aed882cad634b73a12579de5a64ef73c6c03a5ec04`. All 44 Option B digest comparisons matched, covering 11 source files in each of the four result JSONs. The four current runners match `4b01976` byte for byte. Exp7, Exp8, and Exp9 also retain matching runner digests.

| Suite | Manifest files matched | Oracle passes | Violations | Undecided | Structural witnesses |
|---|---:|---:|---:|---:|---|
| Coupled lower / Prop. 5 | 2/2 | 1,024 | 0 | 0 | Cost 10/10, transition 10/10 |
| Exp7 | No manifest emitted | 109,824 | 0 | 0 | Cost 56/84, transition 55/84, joint 55/84 across witness-bearing arms |
| Exp8 | 2/2 | 24,000 | 0 | 0 | Cost 8/8, transition 8/8 |
| Exp9 | 2/2 | 10,816 | 0 | 0 | Cost 8/8, transition 8/8 across the two KG methods |

For Exp7–9, task-level recounts match the JSON and the Markdown oracle totals exactly. The Markdown report lines also match the source renderings of all four retained JSONs. In Suite 1, the 1,024 checks comprise 256 retained lower-bound claims tested against regenerated truth intervals and 768 replayed Proposition 5 checks. The latter include 192 vacuous tabular `+∞` upper checks. The original Proposition 5 task-level outcomes are absent. Exp9’s 10,816 includes 448 Row-KL checks. Plug-In CE had 64/64 proper deployments and contributes zero certified interval passes.

## 1. Coupled lower bounds and Proposition 5

### Table 4

The lower-bound and gap columns were recomputed from 64 retained query rows. The RKHS spectral columns are **retained summary values**. The U-Corridor uses all three transition dimensions, so its top-three energy is 100%.

| Domain | Queries | \(p_\theta\) | \(d_{\rm eff}\) | Top-3 energy | \(V^*\) | \(L_{\rm base}\) | \(L_{\rm intersect}\) | \(L_{\rm coupled}\) | Gain vs. base |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| U-Corridor | 16 | 3 | 1.9278 | 100.000% | 39.754 | 19.255 | 19.274 | 20.743 | 1.4876 |
| Fulfillment | 32 | 49 | 38.4101 | 14.587% | 23.533 | 11.689 | 11.734 | 11.734 | 0.0448 |
| 3D Multi-Chamber | 16 | 49 | 39.4603 | 13.257% | 13.898 | 4.013 | 4.027 | 4.027 | 0.0145 |

The final retained RKHS means for both \(L_{\rm intersect}\) and \(L_{\rm coupled}\) are **11.7340620611** and **4.0274586747**. Direct rounding to three decimals gives **11.734 / 4.027**, superseding the supplied pre-fix draft’s **11.749 / 4.030**.

U-Corridor closed **34.2884%** of the transition gap and **7.2613%** of the total gap, using equal-weight means of query-level ratios. The denominators are \(L(P_{\rm true},q_{\rm lo})-L_{\rm base}\) and \(V^*-L_{\rm base}\), respectively. The ratios of pooled gains to pooled gaps are **34.0624%** and **7.2573%**. The mean transition-only ceiling is **23.623**. [Retained JSON](</home/erzhu419/mine_code/Auditable Coarse-to-Fine Quotient Planning/retained_evidence/or_r1_upgrades_v1/coupled_lower/coupled_lower_and_prop5_summary.json>)

### EC.5 per-seed query means

| Domain | Seed | Queries | \(V^*\) | \(L_{\rm base}\) | \(L_{\rm intersect}\) | \(L_{\rm coupled}\) | Gain | Transition gap closed | Total gap closed |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| U-Corridor | 9000 | 4 | 39.3684 | 18.3370 | 18.3806 | 19.9062 | 1.5692 | 35.1813% | 7.4805% |
| U-Corridor | 9001 | 4 | 40.5065 | 20.2914 | 20.2914 | 21.6974 | 1.4060 | 31.4325% | 6.9068% |
| U-Corridor | 9002 | 4 | 40.0028 | 19.8612 | 19.8612 | 21.2933 | 1.4321 | 33.6877% | 7.1163% |
| U-Corridor | 9003 | 4 | 39.1368 | 18.5314 | 18.5639 | 20.0746 | 1.5432 | 36.8523% | 7.5416% |
| Fulfillment | 7000 | 8 | 21.5206 | 10.5292 | 10.5916 | 10.5916 | 0.0624 | — | — |
| Fulfillment | 7001 | 8 | 25.7838 | 12.2332 | 12.2646 | 12.2646 | 0.0314 | — | — |
| Fulfillment | 7002 | 8 | 23.9680 | 12.4244 | 12.4663 | 12.4663 | 0.0419 | — | — |
| Fulfillment | 7003 | 8 | 22.8582 | 11.5703 | 11.6137 | 11.6137 | 0.0434 | — | — |
| 3D | 5000 | 8 | 14.9033 | 4.2344 | 4.2488 | 4.2488 | 0.0145 | — | — |
| 3D | 5001 | 8 | 12.8923 | 3.7916 | 3.8061 | 3.8061 | 0.0145 | — | — |

### Proposition 5 retained table

These are the figures in the retained JSON and Markdown. The two percentage reductions use the query-level denominators \(U_{\rm struct,row}\) and \(U_{\rm struct,row}-J_{\rm true}\), respectively, before averaging. The replay reproduced every `+∞` count and all 768 oracle passes. It did **not** reproduce the table means at the displayed precision.

| Domain | Policy class | Binding rows | \(J_{\rm true}\) | Tabular \(+\infty\) | \(U_{\rm struct,row}\) | \(U_{\rm global}\) | \(U\) reduction | \(U-J\) reduction |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| Fulfillment | Expediting cap 1.5× | 86.927% | 40.756 | 32/32 | 69.785 | 62.840 | 9.212% | 22.069% |
| Fulfillment | Expediting cap 2.0× | 54.931% | 28.094 | 32/32 | 46.433 | 41.664 | 9.765% | 24.817% |
| Fulfillment | Blocked-corridor curfew | 99.485% | 61.087 | 32/32 | 101.074 | 84.742 | 14.800% | 40.242% |
| Fulfillment | Conservative blend, \(\beta=0.35\) | 100.000% | 26.628 | 32/32 | 44.279 | 39.900 | 9.142% | 23.036% |
| 3D | Expediting cap 1.5× | 47.712% | 15.317 | 16/16 | 48.380 | 34.722 | 26.635% | 39.030% |
| 3D | Expediting cap 2.0× | 11.548% | 14.182 | 16/16 | 40.928 | 29.995 | 25.014% | 38.343% |
| 3D | Blocked-corridor curfew | 99.242% | 185.448 | 16/16 | 372.968 | 282.222 | 23.011% | 47.212% |
| 3D | Conservative blend, \(\beta=0.35\) | 100.000% | 15.676 | 16/16 | 53.686 | 38.080 | 27.056% | 38.368% |

## 2. Exp7 non-oracle calibration

All 12 logging seeds are distinct and disjoint from `{5300, 5301, 7400, 7401, 9200}`. The source reconstruction reproduced all **84/84** retained dataset digests, seven per stream, a stronger check than seed disjointness alone. The three environment instances and their query sets are fixed across each group’s four streams. The 256 stream-query instances yield 5,632 planner-mode evaluations across 132 arms. [Retained JSON](</home/erzhu419/mine_code/Auditable Coarse-to-Fine Quotient Planning/retained_evidence/or_r1_upgrades_v1/exp7_all/exp7_nonoracle_calibration.json>)

| Environment seed | Confirmation logging seeds | Queries per stream | Prefix / suffix steps per stream | Oracle passes, all arms |
|---|---|---:|---:|---:|
| Smooth 3D, 5000 | 15301, 15302, 15303, 15304 | 24 | 92,000 / 368,000 | 44,352 |
| Fulfillment, 7000 | 17401, 17402, 17403, 17404 | 16 | 48,000 / 192,000 | 29,568 |
| Adversarial Cliff, 9100 | 19201, 19202, 19203, 19204 | 24 | 12,000 / 48,000 | 35,904 |

| Post-seal status | Arms |
|---|---:|
| `assumption_verified_structural` | 103 |
| `verified_fallback` | 28 |
| `empirical_unverified_premises` | 1 |
| `invalid_bound_detected` | 0 |
| `oracle_undecided` | 0 |
| `execution_incomplete` | 0 |

The 103 verified statuses include 48 tabular controls with no required structural witness. The one unverified-premises arm is Smooth 3D seed **15302**, Track 2A at \(\kappa=1.25\). Both GoF gates passed, but the transition witness residual was **0.02043** against **0.01774**. Its oracle checks passed, and it met the prespecified control criterion.

Each width averages the queries within a track, then averages both tracks within a stream. The table gives equal-weight means and sample standard deviations across streams. Each environment and \(\kappa\) has eight calibrated arms, and each all-environment row has 24. Oracle denominators per \(\kappa\) are **9,024** for Smooth 3D, **6,016** for Fulfillment, **6,528** for Cliff, and **21,568** overall.

| Environment | \(\kappa\) | Streams | PQ width | FS width | Witness pass | GoF pass | Fallback | Oracle pass |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| All | 1.25 | 12 | 46.919 ± 31.190 | 43.005 ± 28.909 | 0.625 ± 0.483 | 0.667 ± 0.492 | 0.333 ± 0.492 | 1.000 ± 0.000 |
| All | 1.5 | 12 | 48.358 ± 32.121 | 44.023 ± 29.261 | 0.667 ± 0.492 | 0.667 ± 0.492 | 0.333 ± 0.492 | 1.000 ± 0.000 |
| All | 2.0 | 12 | 51.251 ± 34.324 | 47.114 ± 31.836 | 0.667 ± 0.492 | 0.667 ± 0.492 | 0.333 ± 0.492 | 1.000 ± 0.000 |
| Smooth 3D | 1.25 | 4 | 89.048 ± 1.841 | 82.062 ± 2.925 | 0.875 ± 0.250 | 1.000 ± 0.000 | 0.000 ± 0.000 | 1.000 ± 0.000 |
| Smooth 3D | 1.5 | 4 | 91.791 ± 2.099 | 83.601 ± 2.351 | 1.000 ± 0.000 | 1.000 ± 0.000 | 0.000 ± 0.000 | 1.000 ± 0.000 |
| Smooth 3D | 2.0 | 4 | 97.689 ± 2.556 | 90.159 ± 2.940 | 1.000 ± 0.000 | 1.000 ± 0.000 | 0.000 ± 0.000 | 1.000 ± 0.000 |
| Fulfillment | 1.25 | 4 | 23.597 ± 0.391 | 22.155 ± 0.410 | 1.000 ± 0.000 | 1.000 ± 0.000 | 0.000 ± 0.000 | 1.000 ± 0.000 |
| Fulfillment | 1.5 | 4 | 25.171 ± 0.419 | 23.671 ± 0.415 | 1.000 ± 0.000 | 1.000 ± 0.000 | 0.000 ± 0.000 | 1.000 ± 0.000 |
| Fulfillment | 2.0 | 4 | 27.952 ± 0.605 | 26.386 ± 0.541 | 1.000 ± 0.000 | 1.000 ± 0.000 | 0.000 ± 0.000 | 1.000 ± 0.000 |
| Cliff | 1.25 | 4 | 28.113 ± 0.191 | 24.797 ± 0.134 | 0.000 ± 0.000 | 0.000 ± 0.000 | 1.000 ± 0.000 | 1.000 ± 0.000 |
| Cliff | 1.5 | 4 | 28.113 ± 0.191 | 24.797 ± 0.134 | 0.000 ± 0.000 | 0.000 ± 0.000 | 1.000 ± 0.000 | 1.000 ± 0.000 |
| Cliff | 2.0 | 4 | 28.113 ± 0.191 | 24.797 ± 0.134 | 0.000 ± 0.000 | 0.000 ± 0.000 | 1.000 ± 0.000 | 1.000 ± 0.000 |

### Width ratios at \(\kappa=1.5\) versus 100%-\(T\) tabular

Track 2A uses the known-support tabular reference. Track 2B uses the radius tabular reference. Each seed ratio divides matched query-width sums. Summary cells show the **equal-weight mean of stream ratios / ratio of pooled query-width sums**, using 96, 64, 96, and 256 stream-query instances, respectively.

| Environment / seed | 2A PQ | 2A FS | 2B PQ | 2B FS |
|---|---:|---:|---:|---:|
| Smooth 3D 15301 | 0.1941 | 0.2109 | 0.8166 | 0.8507 |
| Smooth 3D 15302 | 0.1808 | 0.2005 | 0.7835 | 0.8364 |
| Smooth 3D 15303 | 0.2093 | 0.2254 | 0.8043 | 0.8133 |
| Smooth 3D 15304 | 0.1962 | 0.2146 | 0.8186 | 0.8129 |
| **Smooth 3D** | **0.1951 / 0.1950** | **0.2128 / 0.2128** | **0.8058 / 0.8057** | **0.8283 / 0.8286** |
| Fulfillment 17401 | 0.2998 | 0.3266 | 0.6149 | 0.6116 |
| Fulfillment 17402 | 0.2935 | 0.3196 | 0.5839 | 0.5788 |
| Fulfillment 17403 | 0.3048 | 0.3331 | 0.6176 | 0.6177 |
| Fulfillment 17404 | 0.2865 | 0.3124 | 0.5911 | 0.5889 |
| **Fulfillment** | **0.2961 / 0.2961** | **0.3229 / 0.3228** | **0.6019 / 0.6017** | **0.5993 / 0.5991** |
| Cliff 19201 | 1.1281 | 1.1396 | 1.1346 | 1.1437 |
| Cliff 19202 | 1.1342 | 1.1453 | 1.1403 | 1.1491 |
| Cliff 19203 | 1.1307 | 1.1441 | 1.1372 | 1.1483 |
| Cliff 19204 | 1.1367 | 1.1435 | 1.1433 | 1.1476 |
| **Cliff** | **1.1324 / 1.1324** | **1.1431 / 1.1431** | **1.1389 / 1.1389** | **1.1472 / 1.1472** |
| **All** | **0.5412 / 0.3050** | **0.5596 / 0.3234** | **0.8488 / 0.8083** | **0.8583 / 0.8241** |

## 3. Exp8 standalone Struct-Row-RDP

Fulfillment uses seeds **7000, 7001, 7002, 7003**, 16 queries each, 240,000 transitions per network, and mean \(N=2578.75\). The 3D development cohort uses seeds **5000, 5001, 5002, 5003**, 24 queries each, 460,000 transitions per network, and mean \(N=15608.25\). Oracle passes are **9,600** and **14,400**, respectively. Query times are mean `single_query_ms` with independently initialized portal channels. [Retained JSON](</home/erzhu419/mine_code/Auditable Coarse-to-Fine Quotient Planning/retained_evidence/or_r1_upgrades_v1/exp8_struct_row/exp8_struct_row_planner.json>)

| Cohort | Mode | Planner | \(L\) | \(J\) | Regret | \(U\) | \(W\) | MAP selected | Query ms |
|---|---|---|---:|---:|---:|---:|---:|---:|---:|
| Fulfillment | PQ | Tabular-RDP | 5.239 | 29.991 | 8.955 | 60.881 | 55.642 | 0.000% (0/64) | 878.327 |
| Fulfillment | PQ | Struct-Row matched | 10.411 | 22.079 | 1.043 | 33.024 | 22.613 | 56.250% (36/64) | 2343.470 |
| Fulfillment | PQ | Struct-Row polished | 10.411 | 21.863 | 0.827 | 32.168 | 21.757 | 60.938% (39/64) | 5655.460 |
| Fulfillment | PQ | KG-Global | 10.411 | 21.296 | 0.260 | 29.960 | 19.549 | 84.375% (54/64) | 2717.166 |
| Fulfillment | FS | Tabular-RDP | 5.239 | 24.373 | 3.337 | 55.801 | 50.562 | 0.000% (0/64) | 2059.618 |
| Fulfillment | FS | Struct-Row matched | 10.411 | 21.900 | 0.864 | 32.177 | 21.766 | 0.000% (0/64) | 4936.529 |
| Fulfillment | FS | Struct-Row polished | 10.411 | 21.862 | 0.826 | 32.167 | 21.756 | 59.375% (38/64) | 7721.756 |
| Fulfillment | FS | KG-Global | 10.411 | 21.900 | 0.864 | 29.289 | 18.878 | 0.000% (0/64) | 5268.812 |
| 3D | PQ | Tabular-RDP | 1.213 | 64.104 | 44.144 | 210.647 | 209.434 | 0.000% (0/96) | 5875.552 |
| 3D | PQ | Struct-Row matched | 5.390 | 33.595 | 13.635 | 57.853 | 52.463 | 0.000% (0/96) | 11518.631 |
| 3D | PQ | Struct-Row polished | 5.390 | 27.554 | 7.594 | 55.006 | 49.616 | 0.000% (0/96) | 26778.889 |
| 3D | PQ | KG-Global | 5.390 | 21.347 | 1.387 | 44.259 | 38.869 | 84.375% (81/96) | 14969.181 |
| 3D | FS | Tabular-RDP | 1.213 | 51.033 | 31.073 | 185.642 | 184.430 | 0.000% (0/96) | 9359.369 |
| 3D | FS | Struct-Row matched | 5.390 | 27.521 | 7.561 | 54.995 | 49.605 | 0.000% (0/96) | 18968.129 |
| 3D | FS | Struct-Row polished | 5.390 | 27.521 | 7.561 | 54.995 | 49.605 | 0.000% (0/96) | 26478.449 |
| 3D | FS | KG-Global | 5.390 | 27.003 | 7.043 | 42.181 | 36.792 | 5.208% (5/96) | 22265.743 |

Width ratios divide pooled widths. The matched Struct-Row and KG-Global arms have identical candidate-policy digests on **320/320** query-mode pairs. Coupling share divides the matched-to-KG width gain by the total Tabular-to-KG gain. Policy divergence uses deployed-policy digests. In both comparison tables, \(\Delta J=J_{\rm SR}-J_{\rm KG}\).

| Cohort / mode | \(W_{\rm matched}/W_{\rm Tab}\) | \(W_{\rm KG}/W_{\rm matched}\) | \(W_{\rm KG}/W_{\rm Tab}\) | Prior gain | Coupling gain | Coupling share | Width reduction vs. matched | Divergence | \(\Delta J\) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Fulfillment PQ | 0.4064 | 0.8645 | 0.3513 | 33.029 | 3.064 | 8.488% | 13.549% | 28.125% (18/64) | 0.783 |
| Fulfillment FS | 0.4305 | 0.8673 | 0.3734 | 28.797 | 2.888 | 9.114% | 13.267% | 0.000% (0/64) | 0.000 |
| 3D PQ | 0.2505 | 0.7409 | 0.1856 | 156.971 | 13.594 | 7.970% | 25.912% | 84.375% (81/96) | 12.247 |
| 3D FS | 0.2690 | 0.7417 | 0.1995 | 134.825 | 12.813 | 8.679% | 25.831% | 5.208% (5/96) | 0.518 |

| Cohort / mode | \(W_{\rm polished}/W_{\rm Tab}\) | \(W_{\rm KG}/W_{\rm polished}\) | Polished–KG divergence | \(\Delta J\) |
|---|---:|---:|---:|---:|
| Fulfillment PQ | 0.3910 | 0.8985 | 100.000% (64/64) | 0.567 |
| Fulfillment FS | 0.4303 | 0.8677 | 59.375% (38/64) | −0.038 |
| 3D PQ | 0.2369 | 0.7834 | 100.000% (96/96) | 6.206 |
| 3D FS | 0.2690 | 0.7417 | 5.208% (5/96) | 0.518 |

## 4. Exp9 Sioux Falls

The rebuilt lifted graph is strongly connected and projects onto exactly the **76** embedded Sioux Falls directed links on **24** nodes, comprising **38** bidirectional corridors. It has **2,498** states, **170** corridor boundary portals (**6.805%**), **11,560** true directed edges, and **74,000** public-radius candidate edges with **0** true edges missed. The spectral separator has **34** vertices, giving **0.0136**. Empirical separator sizes are **30, 32, 34, 30** in seed order, yielding mean **31.5** and mean ratio **0.0126**. [Topology source](</home/erzhu419/mine_code/Auditable Coarse-to-Fine Quotient Planning/learned_portal_phase3/or_r1_upgrades/exp9_sioux_falls_network.py:547>) · [Retained JSON](</home/erzhu419/mine_code/Auditable Coarse-to-Fine Quotient Planning/retained_evidence/or_r1_upgrades_v1/exp9_sioux_falls/exp9_sioux_falls_network.json>)

Seeds **9000, 9001, 9002, 9003** each use **240,000** transitions and **16** O–D queries. Every row has **64** queries with mean \(V^*=20.574\). Initialization times average four seed-level measurements.

| Method | Mode | \(L\) | \(J\) | Regret | \(U\) | \(U_{\rm global}\) | \(W\) | Init ms | Query ms |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Plug-In CE | FS | — | 21.225 | 0.651 | — | — | — | 4.447 | 2.177 |
| Row-KL RDP, 2 rounds | FS | 0.180 | 23.501 | 2.927 | 54.293 | — | 54.113 | 6190.681 | 1119.215 |
| Tabular-RDP known | PQ | 5.371 | 27.683 | 7.109 | 56.997 | 56.997 | 51.625 | 3715.037 | 713.762 |
| Tabular-RDP known | FS | 5.371 | 24.022 | 3.447 | 54.401 | 54.401 | 49.030 | 3715.037 | 1074.336 |
| Tabular-RDP radius | PQ | 3.637 | 27.693 | 7.119 | 57.086 | 57.086 | 53.449 | 6280.576 | 1840.433 |
| Tabular-RDP radius | FS | 3.637 | 24.028 | 3.454 | 54.485 | 54.485 | 50.848 | 6280.576 | 2301.070 |
| KG-Radius 50/50 | PQ | 3.078 | 25.690 | 5.116 | 48.042 | 48.079 | 44.964 | 8999.444 | 4103.693 |
| KG-Radius 50/50 | FS | 3.078 | 25.521 | 4.947 | 46.647 | 46.695 | 43.569 | 8999.444 | 4960.394 |
| KG-Known | PQ | 8.532 | 22.706 | 2.132 | 33.682 | 33.682 | 25.150 | 8188.444 | 2456.124 |
| KG-Known | FS | 8.532 | 22.386 | 1.811 | 33.168 | 33.168 | 24.636 | 8188.444 | 3700.477 |

| Pooled width ratio | PQ numerator | FS numerator |
|---|---:|---:|
| KG-Known / same-mode Tabular known | **0.4872** | 0.5025 |
| KG-Known / Row-KL RDP | **0.4648** | 0.4553 |
| KG-Radius / same-mode Tabular radius | **0.8412** | 0.8568 |
| KG-Radius / same-mode Tabular known | 0.8710 | 0.8886 |

| Post-seal witness | Cost norm / budget | Max cost residual | Whitened transition norm / budget | Max logit residual / budget | Mean edges checked | Joint pass |
|---|---:|---:|---:|---:|---:|---:|
| KG-Known | 0.1831 / 0.50 | \(1.8352\times10^{-6}\) | 0.6460 / 1.30 | 0.004477 / 0.028 | 11,560 | 4/4 |
| KG-Radius | 0.1831 / 0.50 | \(1.8352\times10^{-6}\) | 0.6509 / 1.30 | 0.004479 / 0.028 | 11,133.75 | 4/4 |

Each attribution row uses **64/64** finite same-policy structural-to-global pairs. The signed change averages \(100(U_{\rm global}-U_{\rm struct,row})/U_{\rm struct,row}\) across pairs.

| Method / mode | Tabular finite / \(+\infty\) | \(U_{\rm struct,row}\) | \(U_{\rm global}\) | Mean absolute reduction | Signed change |
|---|---:|---:|---:|---:|---:|
| KG-Known PQ | 0 / 64 | 39.791 | 33.682 | 6.109 | **−14.66%** |
| KG-Known FS | 0 / 64 | 38.734 | 33.168 | 5.567 | **−13.69%** |
| KG-Radius PQ | 64 / 0 | 51.783 | 48.079 | 3.705 | **−6.95%** |
| KG-Radius FS | 64 / 0 | 50.650 | 46.695 | 3.955 | **−7.59%** |

## Issue classification

| Severity | Finding |
|---|---|
| P1 | **The literal frozen-path diff fails.** Relative to `7a103e9`, the requested paths contain seven added `or_supplementary` source files. The tracked diff is empty for the other four paths. The supplementary tree is identical to `4b01976`. |
| P1 | **Proposition 5 exact values lack raw support.** The writer retains eight class summaries and omits the 192 policy-query rows, interval endpoints, and original individual check outcomes. The local replay reproduced the oracle gate and infinity counts. It gave 3D curfew \(J_{\rm true}=169.944\) and \(U_{\rm global}=259.992\), versus retained **185.448** and **282.222**. The evidence does not isolate the cause of the numerical difference. [Aggregation and writer source](</home/erzhu419/mine_code/Auditable Coarse-to-Fine Quotient Planning/learned_portal_phase3/or_r1_upgrades/coupled_lower_bound.py:1493>) |
| P1 | **Table 4 RKHS spectral diagnostics lack per-seed retention.** The local reconstruction gave Fulfillment \(d_{\rm eff}=38.3646\), top-three energy **14.590%**, and 3D \(d_{\rm eff}=39.4355\), energy **13.236%**. These differ from the retained **38.4101 / 14.587%** and **39.4603 / 13.257%**. The U-Corridor reconstruction agrees at publication precision. |
| P2 | **Provenance metadata varies.** Exp7 emits no file manifest. Suite 1 stores the frozen digests under `frozen_boundary_audit` and omits a runner digest from its manifest. Its retained numeric values can be identified, while producer-commit attribution rests on the available source and the declared run. |
| P2 | **Exp8 cache wording needs precision.** The timing protocol uses independently initialized channels with level-zero columns precomputed and refinements retained across queries. Describe the timings as a sweep starting from fresh channels. [Portal cache source](</home/erzhu419/mine_code/Auditable Coarse-to-Fine Quotient Planning/learned_portal_phase3/spql_core.py:1891>) |
| P2 | **Sioux Falls auxiliary diagnostics vary on local replay.** The rebuilt separator has 33 rooms versus 36 retained, and its ground-truth witness residuals differ numerically. Both ground-truth witnesses still pass, and the exact projected topology, \(\lvert\Gamma\rvert=34\), and \(\lvert\Gamma\rvert/N=0.0136\) reproduce. The post-seal method witness table above is directly recomputed from the retained seed records. |

**P0=0, P1=3, P2=3**

**VERDICT: NEEDS_FIX**