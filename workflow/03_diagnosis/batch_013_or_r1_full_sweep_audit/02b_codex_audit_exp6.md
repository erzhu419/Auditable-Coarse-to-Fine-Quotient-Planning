**Exp6 passes the artifact, oracle, witness, LU-isolation, and timing checks. The combined publication ledger needs correction.** The seven Revision-1 suites total **225,024** passes. The four retained original experiment files total **64,192**, which supports a combined total of **289,216**. The proposed **333,184** requires evidence for another **43,968** original passes. [Original suite summary](</home/erzhu419/mine_code/Auditable Coarse-to-Fine Quotient Planning/retained_evidence/or_supplementary_v1/or_supplementary_summary.json:85>)

### Integrity and oracle recount

- Both artifact SHA-256 hashes match the manifest. The Exp6 source SHA-256 is `3ef45e1a05a011e265e66aa982134317e375f9f588d051ae8827834ec3ac51c8` at `4b01976`, `HEAD` (`91168f1`), and in the working checkout. [Exp6 manifest](</home/erzhu419/mine_code/Auditable Coarse-to-Fine Quotient Planning/retained_evidence/or_r1_upgrades_v1/exp6_timing/exp6_sha256_manifest.json>)
- The recomputed Phase III package digest is `ea0a30102cec70ee198581aed882cad634b73a12579de5a64ef73c6c03a5ec04`. All **11/11** Option B digests match the retained values, the `7a103e9` Git blobs, and the working checkout. [Frozen digests in the raw JSON](</home/erzhu419/mine_code/Auditable Coarse-to-Fine Quotient Planning/retained_evidence/or_r1_upgrades_v1/exp6_timing/exp6_pq_scale_crossover.json:14>)
- All **640 arm-query records** contribute 22 oracle passes each under the verifier’s counting rules. The recount yields **14,080 passes, 0 violations, 0 undecided**, and `all_verified=true`. Both post-seal contracts pass on **6/6** instances. The retained witness norms and residuals meet their bounds, and transition witnesses cover every recorded state and edge. [Verifier counting rules](</home/erzhu419/mine_code/Auditable Coarse-to-Fine Quotient Planning/learned_portal_phase3/or_supplementary/oracle_and_utils.py:269>)
- The artifacts establish a full sweep with one worker. SciPy `1.15.3` and isolated `node003` execution remain unverified from the three Exp6 artifacts. [Exp6 run fields](</home/erzhu419/mine_code/Auditable Coarse-to-Fine Quotient Planning/retained_evidence/or_r1_upgrades_v1/exp6_timing/exp6_pq_scale_crossover.json:47>)

| Scale | Instances | Queries per arm | Passes per arm | All-arm passes | Krylov synthesis SPLUs per query | Direct synthesis SPLUs per query |
|---|---:|---:|---:|---:|---:|---:|
| 2.6k | 2 | 32 | 704 | 3,520 | 0 | 2 |
| 15.6k | 2 | 48 | 1,056 | 5,280 | 0 | 2 |
| 30k | 2 | 48 | 1,056 | 5,280 | 0 | 2 |
| **Total** | **6** | **128** | **2,816** | **14,080** | **0 on 128/128** | **2 on 128/128** |

The LU check applies to synthesis. All arms use the shared sparse-direct certification routine. [Synthesis dispatch](</home/erzhu419/mine_code/Auditable Coarse-to-Fine Quotient Planning/learned_portal_phase3/or_r1_upgrades/exp6_pq_scale_crossover.py:838>) · [Certification solve](</home/erzhu419/mine_code/Auditable Coarse-to-Fine Quotient Planning/learned_portal_phase3/kriging_green_certificates/multistep_certificates_and_spql.py:623>)

### §6.3 and Table EC.13

| Scale | Mean N | Mean Γ share of N | PQ LUs (MiB) | Direct-SPLU (MiB) | Shared fit (s) |
|---|---:|---:|---:|---:|---:|
| 2.6k | 2,583.0 | 8.89% | 2.24 | 3.90 | 6.4733 |
| 15.6k | 15,586.5 | 3.84% | 52.85 | 77.73 | 31.4971 |
| 30k | 29,973.5 | 2.95% | 165.23 | 228.94 | 86.9706 |

Times are in seconds. Portal setup is included in solver setup. Certified policy time includes synthesis and certification evaluation. Full query time also includes the shared per-query lower-bound time. [Timing definitions and pooling](</home/erzhu419/mine_code/Auditable Coarse-to-Fine Quotient Planning/learned_portal_phase3/or_r1_upgrades/exp6_pq_scale_crossover.py:924>)

| Scale | Arm | Solver setup | Portal setup | Synthesis | Cert. eval. | Certified policy | Full query | Mean J | Mean U | Mean W |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 2.6k | `PQ_0rd` | 0.420 | 0.418 | 0.1390 | 1.3213 | 1.4603 | 1.8319 | 22.132 | 30.894 | 20.254 |
| 2.6k | `FS_Krylov_0rd` | 0.002 | 0.000 | 0.0521 | 1.3208 | 1.3729 | 1.7446 | 22.128 | 30.900 | 20.259 |
| 2.6k | `Direct_SPLU_0rd` | 0.002 | 0.000 | 0.0363 | 1.3202 | 1.3565 | 1.7281 | 22.128 | 30.900 | 20.259 |
| 2.6k | `PQ_1rd` | 0.419 | 0.417 | 0.5539 | 2.0766 | 2.6304 | 3.0020 | 22.599 | 30.206 | 19.566 |
| 2.6k | `FS_1rd` | 0.002 | 0.000 | 0.4508 | 2.0766 | 2.5274 | 2.8990 | 22.596 | 30.205 | 19.564 |
| 15.6k | `PQ_0rd` | 3.326 | 3.321 | 0.5223 | 7.8580 | 8.3803 | 11.6641 | 19.827 | 42.293 | 37.146 |
| 15.6k | `FS_Krylov_0rd` | 0.006 | 0.000 | 0.4356 | 7.9093 | 8.3450 | 11.6288 | 20.001 | 42.266 | 37.118 |
| 15.6k | `Direct_SPLU_0rd` | 0.006 | 0.000 | 0.4361 | 7.9007 | 8.3368 | 11.6207 | 20.001 | 42.266 | 37.118 |
| 15.6k | `PQ_1rd` | 3.324 | 3.318 | 2.9130 | 12.3133 | 15.2263 | 18.5101 | 25.687 | 40.140 | 34.992 |
| 15.6k | `FS_1rd` | 0.006 | 0.000 | 2.8262 | 12.2447 | 15.0709 | 18.3547 | 25.654 | 40.080 | 34.932 |
| 30k | `PQ_0rd` | 9.993 | 9.984 | 1.2959 | 16.0777 | 17.3736 | 26.0924 | 24.240 | 50.531 | 43.570 |
| 30k | `FS_Krylov_0rd` | 0.010 | 0.000 | 0.9868 | 16.1122 | 17.0991 | 25.8178 | 23.884 | 50.593 | 43.632 |
| 30k | `Direct_SPLU_0rd` | 0.010 | 0.000 | 1.3513 | 16.1156 | 17.4668 | 26.1856 | 23.884 | 50.593 | 43.632 |
| 30k | `PQ_1rd` | 10.019 | 10.010 | 6.1746 | 25.1330 | 31.3076 | 40.0263 | 30.688 | 48.054 | 41.093 |
| 30k | `FS_1rd` | 0.010 | 0.000 | 6.2251 | 25.1569 | 31.3820 | 40.1007 | 31.058 | 48.021 | 41.060 |

### Figure 3(b) crossover ledger

I rebuilt the timing means from the task and setup records and used `Fraction` on the resulting binary64 inputs. All **21 crossover rows** and **168 grid ratios** match the JSON exactly at its stored precision. The Markdown matches at its three-decimal display precision. All **1,080 timing-curve points** also reconcile. Speedup is comparator total time divided by PQ total time. Certified and full-query pairings include the shared fit in setup. [Crossover inputs and formulas](</home/erzhu419/mine_code/Auditable Coarse-to-Fine Quotient Planning/learned_portal_phase3/or_r1_upgrades/exp6_pq_scale_crossover.py:973>) · [Retained Markdown](</home/erzhu419/mine_code/Auditable Coarse-to-Fine Quotient Planning/retained_evidence/or_r1_upgrades_v1/exp6_timing/exp6_pq_scale_crossover.md>)

`PQ0` and `PQ1` denote the zero- and one-round PQ arms. `Krylov0`, `Direct0`, and `FS1` denote the corresponding full-state arms. “Never,” “Overtakes,” and “Always” correspond to `never_faster`, `overtakes_at_K_star`, and `always_faster`. The ratios below preserve the stored JSON precision.

| Scale | Pairing | Timing | Regime | K* | K_max | K=24 | K=100 | K=500 | Asymptotic |
|---|---|---|---|---:|---:|---:|---:|---:|---:|
| 2.6k | PQ0 / Krylov0 | Synthesis | Never | — | — | 0.3335184528503805 | 0.3641501107436212 | 0.37281048428428937 | 0.37504099143451464 |
| 2.6k | PQ0 / Direct0 | Synthesis | Never | — | — | 0.2323125802720679 | 0.25353023551883613 | 0.25952902346347034 | 0.2610740306551762 |
| 2.6k | PQ1 / FS1 | Synthesis | Never | — | — | 0.7892218819771517 | 0.8078823635394312 | 0.8127377176808782 | 0.813960730909182 |
| 2.6k | PQ0 / Krylov0 | Certified | Never | — | — | 0.940032599542017 | 0.9401392760913061 | 0.9401712250219317 | 0.9401795892914386 |
| 2.6k | PQ0 / Direct0 | Certified | Never | — | — | 0.9306167293182043 | 0.929377924472136 | 0.9290069105018719 | 0.9289097785861129 |
| 2.6k | PQ1 / FS1 | Certified | Never | — | — | 0.9587437917673672 | 0.9603011569552062 | 0.9607352734316038 | 0.9608466460924621 |
| 2.6k | PQ0 / FS1 | Full query | Always | 1 | — | 1.49534316919584 | 1.5591999070729712 | 1.577722096092478 | 1.5825268878879453 |
| 15.6k | PQ0 / Krylov0 | Synthesis | Never | — | — | 0.6595312145980522 | 0.7842478255754203 | 0.8236143779958663 | 0.8340827809902545 |
| 15.6k | PQ0 / Direct0 | Synthesis | Never | — | — | 0.6602378977364655 | 0.7850808503479778 | 0.8244872822562038 | 0.8349662900540005 |
| 15.6k | PQ1 / FS1 | Synthesis | Never | — | — | 0.9262218739329061 | 0.9592505431271852 | 0.9679714386780868 | 0.9701765402464125 |
| 15.6k | PQ0 / Krylov0 | Certified | Never | — | — | 0.982338664484048 | 0.9921542214718185 | 0.9950393070585402 | 0.9957905502038912 |
| 15.6k | PQ0 / Direct0 | Certified | Never | — | — | 0.9815124278455379 | 0.9912231133668097 | 0.9940773740949085 | 0.9948205908011639 |
| 15.6k | PQ1 / FS1 | Certified | Never | — | — | 0.9823891617843884 | 0.987889065112926 | 0.9894039824971514 | 0.9897913729980554 |
| 15.6k | PQ0 / FS1 | Full query | Always | 1 | — | 1.499597967642366 | 1.55421509046621 | 1.5696374402102993 | 1.5736081370361152 |
| 30k | PQ0 / Krylov0 | Synthesis | Never | — | — | 0.576571648931117 | 0.7070567369771688 | 0.7499513288446694 | 0.7615018931180005 |
| 30k | PQ0 / Direct0 | Synthesis | Overtakes | 181 | — | 0.7893977411299777 | 0.9681306319171497 | 1.0268858086075967 | 1.0427072773570902 |
| 30k | PQ1 / FS1 | Synthesis | Overtakes | 199 | — | 0.9443999479835173 | 0.9921021331377555 | 1.004926396890817 | 1.0081844877773762 |
| 30k | PQ0 / Krylov0 | Certified | Never | — | — | 0.9677548794916778 | 0.9795912743800451 | 0.983236203982345 | 0.9841982930497628 |
| 30k | PQ0 / Direct0 | Certified | Overtakes | 108 | — | 0.9849296523784452 | 0.9996409006681877 | 1.0041711199523353 | 1.0053668836355443 |
| 30k | PQ1 / FS1 | Certified | Overtakes | 135 | — | 0.990307345328223 | 0.99920490989025 | 1.0017272394668242 | 1.0023773571529087 |
| 30k | PQ0 / FS1 | Full query | Always | 1 | — | 1.451089153839259 | 1.5139520055582198 | 1.5321568818041966 | 1.536877231686485 |

At 30k, the certified PQ0 / Direct0 ratio at \(K=100\) rounds to `1.000×` in Markdown. Its stored value is below one, consistent with the exact \(K^*=108\).

### Combined oracle ledger

- **Verified Revision-1 total.** `1,024 + 41,856 + 23,424 + 14,080 + 109,824 + 24,000 + 10,816 = 225,024`. Each suite JSON reports zero violations and zero undecided checks. [Revision-1 evidence](</home/erzhu419/mine_code/Auditable Coarse-to-Fine Quotient Planning/retained_evidence/or_r1_upgrades_v1>)
- **Verified original total.** The four manifest-matched experiment JSON files give `16,128 + 10,816 + 12,096 + 25,152 = 64,192`. This yields `225,024 + 64,192 = 289,216`. The arithmetic `225,024 + 108,160 = 333,184` is correct, with **43,968 original passes unsupported** by the retained evidence. [Original experiment counts](</home/erzhu419/mine_code/Auditable Coarse-to-Fine Quotient Planning/retained_evidence/or_supplementary_v1/or_supplementary_summary.json:3>)

P1 is the unsupported combined publication count. P2 is the missing Exp6 runtime provenance.

**P0=0, P1=1, P2=1**  
**VERDICT: NEEDS_FIX**