## Experiment 5 audit

Both full sweeps passed the numerical integrity checks. The 84 jobs reproduce **65,280 zero-slack oracle passes, zero violations, zero undecided checks, and zero checkpoint resumes**. Both post-seal structural witnesses passed in every structural job. I found two minor reporting caveats.

| Suite | States | Jobs | Query-mode records | Oracle passes | Violations | Undecided | Structural jobs with both witnesses passed | Resumed |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Fulfillment | 2,593 | 60 | 1,920 | 41,856 | 0 | 0 | 48/48 | 0 |
| 3D | 15,604 | 24 | 1,152 | 23,424 | 0 | 0 | 16/16 | 0 |
| **Total** | | **84** | **3,072** | **65,280** | **0** | **0** | **64/64** | **0** |

### Source, frozen boundary, and evidence

- **Exact source binding.** I hashed the Git blobs for `exp5_sample_scaling.py`. The Fulfillment top-level and all 60 job digests equal `8c94918bebb87a040f448463fbc155ae280de146f9dcb65430cc8c071412a686` at `c7cb9b0`. The 3D top-level and all 24 job digests equal `71979bb01019384bebf1f0e13808a9ccf2e3ea0bff472d6e8cfe40322692e41f` at `4b01976`. All 84 job-spec digests also recomputed exactly, and every job has `loaded_from_checkpoint=false`. [Fulfillment JSON](</home/erzhu419/mine_code/Auditable Coarse-to-Fine Quotient Planning/retained_evidence/or_r1_upgrades_v1/exp5_fulfillment/exp5_sample_scaling.json>) · [3D JSON](</home/erzhu419/mine_code/Auditable Coarse-to-Fine Quotient Planning/retained_evidence/or_r1_upgrades_v1/exp5_3d/exp5_sample_scaling.json>)
- **Frozen boundary.** Both retained Phase III hashes equal `ea0a30102cec70ee198581aed882cad634b73a12579de5a64ef73c6c03a5ec04`. I reproduced that hash from the ten top-level package Python files. All 11 retained Option B file digests matched the Git blobs at `7a103e9`, both run commits, and the current source files. [Package hash implementation](</home/erzhu419/mine_code/Auditable Coarse-to-Fine Quotient Planning/learned_portal_phase3/__init__.py:103>) · [Frozen source roster](</home/erzhu419/mine_code/Auditable Coarse-to-Fine Quotient Planning/learned_portal_phase3/kriging_green_certificates/run_option_b_confirmation.py:249>)
- **Exact prefix replay.** I replayed one trajectory per logging seed and hashed its cumulative visit counts, transition counts, and cost sums at every budget. All **20 stream-budget digests** matched all **84 job bindings**. The regenerated query rosters matched the retained start-state order, and fresh \(V^*\) enclosures overlapped every retained \(V^*\) interval. [Passive sampler](</home/erzhu419/mine_code/Auditable Coarse-to-Fine Quotient Planning/learned_portal_phase3/kriging_green_certificates/basis_and_priors.py:403>) · [Dataset digest definition](</home/erzhu419/mine_code/Auditable Coarse-to-Fine Quotient Planning/learned_portal_phase3/kriging_green_certificates/multistep_certificates_and_spql.py:170>)
- **Oracle and witness integrity.** I rebuilt the pass counts from the task check records and policy-role digests, checked the retained lower and deployed upper endpoints against their enclosing intervals, and recomputed \(W=U-L\), \(J-V^*\), candidate selection, and the global upper-term sums. Admissibility and candidate-only interval checks are evidenced by the retained statuses and role digests. The files omit the sealed policy matrices and candidate-only intervals. All structural witness flags agreed with the retained numerical contract diagnostics. Fulfillment’s `kg2a_p24_eps0080` passed **12/12**, with a maximum certified logit residual of **0.0073622005** against **0.0080**. The tightest 3D witness was **0.0123837034** against **0.0125**. [Oracle and witness implementation](</home/erzhu419/mine_code/Auditable Coarse-to-Fine Quotient Planning/learned_portal_phase3/or_supplementary/oracle_and_utils.py:241>)
- **Summary reconciliation.** All **168** job-mode summaries, **84** two-stream summaries, **48** slope values, and **24** milestone dictionaries matched the task-level recomputation. Both retained Markdown files reproduced byte-for-byte from their pinned formatter and verified inputs. The slope-label issue is listed below. [Fulfillment Markdown](</home/erzhu419/mine_code/Auditable Coarse-to-Fine Quotient Planning/retained_evidence/or_r1_upgrades_v1/exp5_fulfillment/exp5_sample_scaling.md>) · [3D Markdown](</home/erzhu419/mine_code/Auditable Coarse-to-Fine Quotient Planning/retained_evidence/or_r1_upgrades_v1/exp5_3d/exp5_sample_scaling.md>)

## Publication ledger for §6.3, Figure 4(a), and EC.6

Paired entries give **PQ / FS** throughout. **Tabular** is `tabular_known`. Structural labels give \(p_{\mathrm{drift}}/\epsilon_{\mathrm{logit}}\), so **24/.0080** is `kg2a_p24_eps0080`. Means give equal weight to the two logging streams. Display rounding is applied after aggregation.

### Certificate width \(W\) at every budget

| Fulfillment \(T\) | Tabular | 16/.028 | 16/.012 | 24/.0080 | 32/.0035 |
|---:|---:|---:|---:|---:|---:|
| 100,000 | 85.193 / 76.499 | 24.981 / 24.170 | 21.490 / 20.940 | 17.184 / 17.174 | 17.161 / 17.152 |
| 240,000 | 55.217 / 50.550 | 19.485 / 18.822 | 15.908 / 15.502 | 13.183 / 13.175 | 13.093 / 13.085 |
| 500,000 | 40.117 / 36.681 | 16.179 / 15.704 | 12.369 / 12.106 | 10.750 / 10.745 | 10.553 / 10.548 |
| 1,000,000 | 30.082 / 27.160 | 13.995 / 13.607 | 9.908 / 9.694 | 8.929 / 8.892 | 8.616 / 8.578 |
| 2,500,000 | 20.683 / 18.717 | 11.967 / 11.714 | 7.569 / 7.463 | 6.808 / 6.804 | 6.286 / 6.281 |
| 5,000,000 | 15.929 / 14.495 | 10.968 / 10.765 | 6.432 / 6.356 | 5.681 / 5.675 | **4.964 / 4.959** |

| 3D \(T\) | Tabular | 16/.028 | 32/.0125 |
|---:|---:|---:|---:|
| 230,000 | 272.705 / 240.084 | **38.796 / 36.580** | 40.673 / 39.997 |
| 460,000 | 184.456 / 161.480 | 34.617 / 32.631 | 33.180 / 32.869 |
| 1,000,000 | 120.271 / 106.533 | 31.078 / 29.190 | 26.992 / 26.859 |
| 2,500,000 | 79.828 / 69.982 | 28.098 / 26.129 | **22.252 / 22.111** |

At the terminal budgets, the finest rung cuts width relative to matched Tabular by **68.84% / 65.79%** in Fulfillment and **72.13% / 68.41%** in 3D. In 3D, the default rung is narrower at 230,000 and the finer rung is narrower from 460,000 onward.

### Empirical log-log slopes

Each slope is an OLS fit of \(\log(\bar W)\) on \(\log(T)\) over the full budget grid. The last column fits the equal-weight width curve.

| Suite | Config | Seed 7400 or 5300 | Seed 7401 or 5301 | Two-stream curve |
|---|---|---:|---:|---:|
| Fulfillment | Tabular | −0.427386 / −0.426935 | −0.424708 / −0.423559 | −0.426047 / −0.425247 |
| Fulfillment | 16/.028 | −0.209902 / −0.205887 | −0.209963 / −0.205694 | −0.209933 / −0.205790 |
| Fulfillment | 16/.012 | −0.310508 / −0.306734 | −0.311425 / −0.307486 | −0.310967 / −0.307110 |
| Fulfillment | 24/.0080 | −0.281952 / −0.282134 | −0.282983 / −0.283237 | −0.282467 / −0.282686 |
| Fulfillment | 32/.0035 | −0.314677 / −0.314842 | −0.316458 / −0.316741 | −0.315568 / −0.315793 |
| 3D | Tabular | −0.512724 / −0.510142 | −0.520445 / −0.523410 | −0.516618 / −0.516854 |
| 3D | 16/.028 | −0.130788 / −0.137320 | −0.138766 / −0.143916 | −0.134798 / −0.140636 |
| 3D | 32/.0125 | −0.249352 / −0.243948 | −0.256325 / −0.253070 | −0.252856 / −0.248536 |

### Terminal thresholds, deployed cost, and regret

Threshold triplets count strict crossings of **50%, 25%, and 15%**, in that order. Divide by **16** per Fulfillment seed or **32** across its two streams. The 3D denominators are **24** and **48**. Pooled \(W/V^*\) is the ratio of mean width to mean \(V^*\). \(J\) is the mean true-model value of the deployed policy, and regret is the mean of \(J-V^*\).

**Fulfillment, \(T=5{,}000{,}000\)**

| Config | Seed | Crossing counts | Pooled \(W/V^*\) (%) | Mean \(J\) | Mean regret |
|---|---|---:|---:|---:|---:|
| Tabular | 7400 | 0/0/0 · 0/0/0 | 74.69 / 67.92 | 23.2941 / 21.5589 | 2.1364 / 0.4012 |
| Tabular | 7401 | 0/0/0 · 0/0/0 | 75.89 / 69.10 | 23.2869 / 21.5512 | 2.1292 / 0.3935 |
| Tabular | Mean | 0/0/0 · 0/0/0 | 75.29 / 68.51 | 23.2905 / 21.5550 | 2.1328 / 0.3974 |
| 16/.028 | 7400 | 6/0/0 · 6/0/0 | 51.84 / 50.89 | 21.1588 / 21.3961 | 0.0011 / 0.2384 |
| 16/.028 | 7401 | 6/0/0 · 6/0/0 | 51.84 / 50.87 | 21.1609 / 21.3933 | 0.0032 / 0.2356 |
| 16/.028 | Mean | 12/0/0 · 12/0/0 | 51.84 / 50.88 | 21.1598 / 21.3947 | 0.0022 / 0.2370 |
| 16/.012 | 7400 | 16/0/0 · 16/0/0 | 30.38 / 30.02 | 21.1588 / 21.2482 | 0.0011 / 0.0905 |
| 16/.012 | 7401 | 16/0/0 · 16/0/0 | 30.42 / 30.06 | 21.1609 / 21.2482 | 0.0032 / 0.0905 |
| 16/.012 | Mean | 32/0/0 · 32/0/0 | 30.40 / 30.04 | 21.1598 / 21.2482 | 0.0022 / 0.0905 |
| 24/.0080 | 7400 | 16/1/0 · 16/1/0 | 26.83 / 26.81 | 21.1588 / 21.1687 | 0.0011 / 0.0110 |
| 24/.0080 | 7401 | 16/1/0 · 16/1/0 | 26.87 / 26.84 | 21.1609 / 21.1690 | 0.0032 / 0.0113 |
| 24/.0080 | Mean | 32/2/0 · 32/2/0 | 26.85 / 26.82 | 21.1599 / 21.1688 | 0.0022 / 0.0111 |
| 32/.0035 | 7400 | 16/15/0 · 16/15/0 | 23.45 / 23.44 | 21.1589 / 21.1592 | 0.0012 / 0.0015 |
| 32/.0035 | 7401 | 16/14/0 · 16/15/0 | 23.47 / 23.44 | 21.1610 / 21.1592 | 0.0033 / 0.0015 |
| 32/.0035 | Mean | **32/29/0 · 32/30/0** | **23.46 / 23.44** | **21.1599 / 21.1592** | **0.0022 / 0.0015** |

At 5M, the finest rung’s strict crossing rates are **100% / 100%** below 50%, **90.625% / 93.75%** below 25%, and **0% / 0%** below 15%. Its pooled ratio first falls below 50% at 500,000 and below 25% at 5M in both streams and modes. The 16/.012 and 24/.0080 rungs first reach pooled \(W/V^*<50\%\) at 1M. The finest rung’s terminal pooled \((U-J)/V^*\) is **7.81% / 7.79%**.

**3D, \(T=2{,}500{,}000\)**

| Config | Seed | Crossing counts | Pooled \(W/V^*\) (%) | Mean \(J\) | Mean regret |
|---|---|---:|---:|---:|---:|
| Tabular | 5300 | 0/0/0 · 0/0/0 | 457.33 / 400.56 | 39.5056 / 28.5647 | 22.0806 / 11.1398 |
| Tabular | 5301 | 0/0/0 · 0/0/0 | 458.92 / 402.69 | 39.4487 / 28.6145 | 22.0238 / 11.1896 |
| Tabular | Mean | 0/0/0 · 0/0/0 | 458.12 / 401.62 | 39.4772 / 28.5896 | 22.0522 / 11.1647 |
| 16/.028 | 5300 | 0/0/0 · 0/0/0 | 161.19 / 149.69 | 18.0801 / 20.7707 | 0.6552 / 3.3458 |
| 16/.028 | 5301 | 0/0/0 · 0/0/0 | 161.31 / 150.21 | 18.1375 / 20.5844 | 0.7126 / 3.1595 |
| 16/.028 | Mean | 0/0/0 · 0/0/0 | 161.25 / 149.95 | 18.1088 / 20.6776 | 0.6839 / 3.2527 |
| 32/.0125 | 5300 | 0/0/0 · 0/0/0 | 127.57 / 126.82 | 17.4475 / 18.4787 | 0.0226 / 1.0538 |
| 32/.0125 | 5301 | 0/0/0 · 0/0/0 | 127.83 / 126.96 | 17.5042 / 18.5526 | 0.0792 / 1.1277 |
| 32/.0125 | Mean | **0/0/0 · 0/0/0** | **127.70 / 126.89** | **17.4758 / 18.5156** | **0.0509 / 1.0907** |

All three terminal threshold rates are **0%** for every 3D arm and mode. The finest 3D rung’s terminal pooled \((U-J)/V^*\) is **66.72% / 59.94%**.

### Terminal certified global upper-bound terms

The task means below use the verifier diagnostics for the deployed policy. All six fields are N/A for Tabular in both streams and modes. `sum_nu` is the occupancy total. The global upper sum uses the cost and KL terms, plus any unobserved-mass, tabular-row, and occupancy-error allowances. [Global upper-bound implementation](</home/erzhu419/mine_code/Auditable Coarse-to-Fine Quotient Planning/learned_portal_phase3/kriging_green_certificates/multistep_certificates_and_spql.py:994>)

| Suite | Config | Seed | `q_global_hi` | `nom_kl_hi` | `term1_kl_hi` | `term2_kl_hi` | `mis_kl_hi` | `sum_nu` |
|---|---|---|---:|---:|---:|---:|---:|---:|
| Fulfillment | 16/.028 | 7400 | 9.6276 / 8.4709 | 12.3534 / 13.6381 | 1.8657 / 1.8253 | 0.1443 / 0.1285 | 2.2151 / 1.9429 | 39.5556 / 34.6951 |
| Fulfillment | 16/.028 | 7401 | 9.6255 / 8.4688 | 12.3638 / 13.6439 | 1.8699 / 1.8293 | 0.1449 / 0.1292 | 2.2145 / 1.9423 | 39.5454 / 34.6847 |
| Fulfillment | 16/.028 | Mean | 9.6265 / 8.4698 | 12.3586 / 13.6410 | 1.8678 / 1.8273 | 0.1446 / 0.1288 | **2.2148 / 1.9426** | 39.5505 / 34.6899 |
| Fulfillment | 16/.012 | 7400 | 9.6276 / 8.8736 | 12.3534 / 13.1250 | 0.9850 / 0.9719 | 0.0369 / 0.0340 | 0.9493 / 0.8729 | 39.5556 / 36.3693 |
| Fulfillment | 16/.012 | 7401 | 9.6255 / 8.8724 | 12.3638 / 13.1325 | 0.9871 / 0.9728 | 0.0371 / 0.0341 | 0.9491 / 0.8726 | 39.5454 / 36.3600 |
| Fulfillment | 16/.012 | Mean | 9.6265 / 8.8730 | 12.3586 / 13.1288 | 0.9861 / 0.9724 | 0.0370 / 0.0341 | **0.9492 / 0.8728** | 39.5505 / 36.3646 |
| Fulfillment | 24/.0080 | 7400 | 9.2723 / 9.1865 | 12.3538 / 12.4448 | 0.9620 / 0.9589 | 0.0343 / 0.0339 | 0.6330 / 0.6272 | 39.5594 / 39.1984 |
| Fulfillment | 24/.0080 | 7401 | 9.2699 / 9.1851 | 12.3623 / 12.4498 | 0.9636 / 0.9591 | 0.0344 / 0.0339 | 0.6328 / 0.6271 | 39.5483 / 39.1920 |
| Fulfillment | 24/.0080 | Mean | 9.2711 / 9.1858 | 12.3581 / 12.4473 | 0.9628 / 0.9590 | 0.0344 / 0.0339 | **0.6329 / 0.6271** | 39.5539 / 39.1952 |
| Fulfillment | 32/.0035 | 7400 | 9.2716 / 9.2738 | 12.3534 / 12.3496 | 0.8785 / 0.8770 | 0.0289 / 0.0288 | 0.2769 / 0.2770 | 39.5561 / 39.5775 |
| Fulfillment | 32/.0035 | 7401 | 9.2696 / 9.2727 | 12.3606 / 12.3535 | 0.8808 / 0.8780 | 0.0291 / 0.0290 | 0.2768 / 0.2770 | 39.5466 / 39.5724 |
| Fulfillment | 32/.0035 | Mean | 9.2706 / 9.2733 | 12.3570 / 12.3515 | 0.8796 / 0.8775 | 0.0290 / 0.0289 | **0.2769 / 0.2770** | 39.5514 / 39.5749 |
| 3D | 16/.028 | 5300 | 10.6826 / 6.8191 | 11.0398 / 16.7832 | 4.2380 / 4.2364 | 0.8240 / 0.4844 | 7.7039 / 4.1619 | 137.5690 / 74.3200 |
| 3D | 16/.028 | 5301 | 10.6275 / 7.0942 | 11.1622 / 16.3235 | 4.2606 / 4.2043 | 0.8303 / 0.4985 | 7.5947 / 4.4198 | 135.6194 / 78.9256 |
| 3D | 16/.028 | Mean | 10.6550 / 6.9567 | 11.1010 / 16.5533 | 4.2493 / 4.2204 | 0.8271 / 0.4915 | **7.6493 / 4.2909** | 136.5942 / 76.6228 |
| 3D | 32/.0125 | 5300 | 11.1940 / 9.7667 | 10.1055 / 12.1279 | 3.5988 / 3.5499 | 0.5707 / 0.4578 | 3.6350 / 3.0711 | 145.4001 / 122.8444 |
| 3D | 32/.0125 | 5301 | 11.1228 / 9.6736 | 10.2113 / 12.2399 | 3.6052 / 3.5418 | 0.5726 / 0.4564 | 3.5866 / 3.0353 | 143.4640 / 121.4131 |
| 3D | 32/.0125 | Mean | 11.1584 / 9.7201 | 10.1584 / 12.1839 | 3.6020 / 3.5458 | 0.5716 / 0.4571 | **3.6108 / 3.0532** | 144.4320 / 122.1287 |

From the default to the finest rung, terminal `mis_kl_hi` falls by **87.50% / 85.74%** in Fulfillment and **52.80% / 28.84%** in 3D. The rungs change structural settings jointly, so the observed width reductions describe the combined configuration changes.

## Issue classification

- **P2 — Markdown slope label.** All 16 slope rows in the two retained Markdown reports label the value `PQ/FS`, while the formatter prints only the FS slope. Each printed value matches the verified FS slope at its displayed precision. The JSON and the ledger above contain both slopes. [Formatter](</home/erzhu419/mine_code/Auditable Coarse-to-Fine Quotient Planning/learned_portal_phase3/or_r1_upgrades/exp5_sample_scaling.py:729>)
- **P2 — Original runtime provenance.** The retained JSON and Markdown pairs omit the original SciPy version. The independent replay ran under SciPy **1.15.3** and matched every dataset digest. The original dependency version remains unverified from the four retained files.

P0=0, P1=0, P2=2  
VERDICT: PASS_EXP5