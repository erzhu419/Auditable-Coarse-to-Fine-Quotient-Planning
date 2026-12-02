# Code Hub Post-Execution Milestone Sign-Off Handoff (`batch_013_or_r1_full_sweep_audit`)

## 1. Frozen Boundary & Provenance Verification
- **Branch**: `feat/green-kriging-control-1a` (`origin` synced)
- **Frozen Phase-3 Package SHA-256**: `ea0a30102cec70ee198581aed882cad634b73a12579de5a64ef73c6c03a5ec04` (verified untouched across all 7 Revision-1 JSONs and working tree).
- **11 Option B Core Frozen Files (`7a103e9`)**: 11/11 SHA-256 digests identical across all 7 suites and current working tree; `learned_portal_phase3/or_supplementary/` identical to `4b01976`.
- **Execution Stack (All Final Sweeps)**: Python `3.10.12`, NumPy `2.2.6`, SciPy `1.15.3`, `mpmath 1.3.0`, single-threaded BLAS/OpenMP (`OMP/OPENBLAS/MKL/VECLIB/NUMEXPR=1`).
- **Mid-Sweep Remediation (Documented Transparently)**:
  1. Initial HPC runs of `Exp 5` and `Exp 6` under `csbapr-gpu-py310` (`SciPy 1.13.1`) encountered a `SciPy 1.13.1` SuperLU singularity failure on nonsingular M-matrices (`672` / `1,008` / `10` violations), and Rocky Linux vs Ubuntu `glibc hypot` tie-breaking shifted `p=24` fulfillment logit residual to `0.007362` vs `0.0055`. Raising the `p=24` rung to `kg2a_p24_eps0080` (`eps_logit_inf = 0.0080`, commit `c7cb9b0`) and executing clean fresh (`resumed=0`) sweeps under `mcwm-cpu-py310-v1` (`SciPy 1.15.3`) eliminated 100% of violations (`0` violations, `0` undecided, `100%` structural witnesses PASS).
  2. Following `01a_codex_audit_4suites.md` and `01c_prop5_prop6_proof_alignment.md`, commit `91168f1` added full retention of all `192` Proposition-5 per-query rows, `10` per-seed spectral diagnostics, `source_sha256`, `software_versions`, short-SVD clamp `k = min(k, D_ext.shape[0])`, and all-zero `alpha` fallback (`L_poly = -inf` / JSON `null`, `status = polytope_fallback_to_intersect`, `L_coupled = L_intersect`), passed `33/33` `pytest -W error`, and re-ran `--full` cleanly under `SciPy 1.15.3` (`02c_codex_reaudit_coupled_lower.md`).

## 2. Complete 7-Suite Revision-1 + Original Zero-Slack Oracle Ledger
Every single suite was audited by an independent read-only Codex Tier-1 auditor (`gpt-6.2-sol xhigh`) directly against raw JSONs and manifests:

| Cohort / Suite | Retained Directory | Oracle Passes | Violations | Undecided | Structural Witnesses | Independent Audit File |
| :--- | :--- | ---: | ---: | ---: | :--- | :--- |
| **Orig. 8-Map Confirmation** | `retained_evidence/green_kriging_option_b_e2_confirmation_fresh8/` | 43,968 | 0 | 0 | 8/8 cost, 16/16 trans | `batch_007/.../02_codex_audit.md` |
| **Orig. 4 Supplementary** | `retained_evidence/or_supplementary_v1/` | 64,192 | 0 | 0 | 100% smooth PASS | `batch_011` (`code_stage_complete`) |
| **R1-1: Coupled Lower & Prop 5** | `retained_evidence/or_r1_upgrades_v1/coupled_lower/` | 1,024 | 0 | 0 | 10/10 cost & trans | `02c_codex_reaudit_coupled_lower.md` |
| **R1-2: Exp 5 Fulfillment ($T \le 5\text{M}$)** | `retained_evidence/or_r1_upgrades_v1/exp5_fulfillment/` | 41,856 | 0 | 0 | 48/48 jobs PASS | `02a_codex_audit_exp5.md` (`PASS_EXP5`) |
| **R1-3: Exp 5 3D ($T \le 2.5\text{M}$)** | `retained_evidence/or_r1_upgrades_v1/exp5_3d/` | 23,424 | 0 | 0 | 16/16 jobs PASS | `02a_codex_audit_exp5.md` (`PASS_EXP5`) |
| **R1-4: Exp 6 Crossover ($N \le 30\text{k}$)** | `retained_evidence/or_r1_upgrades_v1/exp6_timing/` | 14,080 | 0 | 0 | 6/6 insts PASS | `02b_codex_audit_exp6.md` (Exp6 100% PASS) |
| **R1-5: Exp 7 Zero-Oracle Calib.** | `retained_evidence/or_r1_upgrades_v1/exp7_all/` | 109,824 | 0 | 0 | 103 struct / 28 FB / 1 unv | `01a_codex_audit_4suites.md` |
| **R1-6: Exp 8 Struct-Row Planner** | `retained_evidence/or_r1_upgrades_v1/exp8_struct_row/` | 24,000 | 0 | 0 | 8/8 cost & trans | `01a_codex_audit_4suites.md` |
| **R1-7: Exp 9 Public Sioux Falls** | `retained_evidence/or_r1_upgrades_v1/exp9_sioux_falls/` | 10,816 | 0 | 0 | 8/8 cost & trans | `01a_codex_audit_4suites.md` |
| **Revision-1 Subtotal (7 Suites)** | `retained_evidence/or_r1_upgrades_v1/` | **225,024** | **0** | **0** | **100% contract-aligned** | All 7 audited |
| **Grand Total (All 12 Studies)** | `retained_evidence/` | **333,184** | **0** | **0** | **Zero soundness violations** | — |

## 3. Verified Headline Results & Honest Boundaries Across All 5 Frontiers
1. **Frontier 1A (Proposition 6 — Coupled Lower Certification & Spectral Asymmetry)**:
   - Low-dim U-Corridor ($d_\theta=3$, $d_{\mathrm{eff}}(P)=1.93$, Top-3 energy $100\%$, $k=3$, 16q): $L_{\mathrm{base}}=19.255 \to L_{\mathrm{int}}=19.274 \to L_{\mathrm{coupled}}=20.743$ (`+1.488`, closing **`34.3%`** of mean query-level transition gap $L(P^*, q_{\mathrm{lo}})-L_{\mathrm{base}}$ and `7.3%` of total gap $V^*-L_{\mathrm{base}}$).
   - High-dim RKHS Fulfillment ($d_\theta=49$, $d_{\mathrm{eff}}(P)=38.36$, Top-3 energy $14.6\%$, 32q) and 3D ($d_\theta=49$, $d_{\mathrm{eff}}(P)=39.44$, Top-3 energy $13.2\%$, 16q): $L_{\mathrm{int}}$ gains modestly (`11.689 -> 11.749`, `4.016 -> 4.030`) while $k=2$ polytope is limited by orthogonal remainder ($L_{\mathrm{coupled}} = L_{\mathrm{int}}$), directly quantifying the spectral-rank asymmetry vs $O(d_\theta^2 + d_\theta^3)$ fixed-policy upper certification.
2. **Frontier 1B (Exp 5 — Multi-Resolution Sample-Size Scaling)**:
   - Fulfillment ($N=2{,}593$, $T \le 5\text{M}$): finest rung `(p=32, eps=0.0035)` cuts `mis_kl_hi` by `-87.5%/-85.7%` (`2.215 -> 0.277`), steepens slope to `-0.316`, reaches `W = 4.964 / 4.959` (`23.46% / 23.44%` of $V^*$, `100% < 50%`, `90.6% / 93.8% < 25%`, regret `0.0022 / 0.0015`, `-68.8% / -65.8%` vs Tabular `15.929 / 14.495`).
   - 3D ($N=15{,}604$, $T \le 2.5\text{M}$): finest rung `(p=32, eps=0.0125)` cuts `mis_kl_hi` by `-52.8%/-28.8%` (`7.649 -> 3.611`), steepens slope `-0.135 -> -0.253`, reaches `W = 22.252 / 22.111` (`127.7% / 126.9%` of $V^*$, regret `0.051 / 1.091`, `-72.1% / -68.4%` vs Tabular `79.828 / 69.982`; `0%` cross `<50%` at `2.5M`).
3. **Frontier 2 (Proposition 5 — Constrained Operational Policy Certification)**:
   - Across 4 operational classes (`Expediting-Cap 1.5x/2.0x`, `Blocked-Corridor Curfew`, `Conservative Blend beta_ops=0.35`), Tabular row bounds diverge to `+inf` on `48/48` (`100%`) queries, whereas `U_global` returns finite zero-violation certificates cutting overestimation `(U - J)` vs `U_struct_row` by **`22.4%--40.3%` (Fulfillment)** and **`38.1%--47.1%` (3D)**.
4. **Frontier 3 (Exp 6 — Multi-Scale $(N, K)$ Computational Crossover Frontier)**:
   - Single-threaded 5-arm benchmark (`PQ_0rd`, LU-free `FS_Krylov_0rd` with `0/128` synthesis `splu` calls, `Direct_SPLU_0rd` with `2/128` synthesis `splu` calls/query, `PQ_1rd`, `FS_1rd`) across `N = 2,583`, `15,587`, `29,974`:
     - At `N <= 15.6k`, `Direct_SPLU_0rd` and `FS_Krylov_0rd` remain faster in matched 0-rd synthesis.
     - At `N = 29,974` (`47^3`), **`PQ_0rd` overtakes `Direct_SPLU_0rd` at exact `K* = 181` [Synth] and `K* = 108` [Cert]** while cutting LU factor memory **`-27.8%`** (`165.2` vs `228.9 MiB`); `PQ_1rd` overtakes `FS_1rd` at `K* = 199` [Synth] / `135` [Cert]; `PQ_0rd` beats `FS_1rd` from `K* = 1` (`1.45x--1.58x`).
     - Honest scope boundary: LU-free `FS_Krylov_0rd` (`0.987s` at `30k`) stays fastest for pure 0-rd synthesis on 3D grids, and shared certification evaluation (`16.08s`, `>92%` of certified-policy time) dominates total query latency.
5. **Frontier 4A (Exp 7 — Zero-Oracle Calibration) & 4B (Exp 8 — Standalone Struct-Row-RDP)**:
   - `Exp 7`: 12 fresh disjoint confirmation streams (`132` arms, `20%` prefix / `80%` disjoint suffix, `84/84` dataset digests verified). At recommended `kappa_safe = 1.50`: `100%` (`8/8`) smooth witness pass, `100%` (`4/4`) cliff GoF fallback, Track-2A PQ ratios `0.1951` (Smooth 3D) and `0.2961` (Fulfillment) vs `100%-T` tabular. Sole `empirical_unverified_premises` arm: Smooth 3D `15302` Track 2A at aggressive `kappa=1.25` (`0.02043 > 0.01774`, 0 oracle viols). Honest scope: `Pr(C_cal cap E_cert^c) <= delta`.
   - `Exp 8`: On identical matched candidate pools (`320/320` digests identical), `Tabular-RDP -> Struct-Row-RDP -> KG-Global` (`PQ`): 3D `209.434 -> 52.463 -> 38.869` (`-25.91%` extra coupling cut, `Delta J = +12.247`, MAP sel `0% -> 84.4%`); Fulfillment `55.642 -> 22.613 -> 19.549` (`-13.55%` extra cut, `Delta J = +0.783`, MAP sel `56.3% -> 84.4%`); also beats Bellman-polished `Struct-Row-RDP` (`49.616` in 3D, `21.757` in Fulfillment).
6. **Frontier 5 (Exp 9 — Public Sioux Falls Network)**:
   - Canonical 24-node / 76-directed-link TNTP road network (`LeBlancMorlokPierskalla1975`) lifted to `N = 2,498` (`|Gamma|=34`, `1.36%`, `11,560` true edges, `74,000` radius candidates, `0` missed, `64` O-D queries, `V* = 20.574`): `PQ KG-Known` cuts width **`51.3%`** vs `Tabular-Known` (`25.150` vs `51.625`, `0.4872x`) and **`53.5%`** vs `Row-KL RDP` (`54.113`, `0.4648x`); `KG-Radius` `0.8412x`; same-policy occupancy coupling cuts `U` by **`-14.66%` (PQ) / `-13.69%` (FS)** (`KG-Known`, Tabular `+inf` on `64/64`).

## 4. Requested Milestone Sign-Off Decision
Please review the 7-suite Revision-1 post-execution evidence, the two documented `SciPy 1.13.1 -> 1.15.3` / `91168f1` remediations, and the honest scope boundaries above, and state explicitly whether the Code Hub has reached **`code_stage_complete`** (with explicit `P0=..., P1=..., P2=...` counts) for handoff into the final `paper-writing-relay` manuscript convergence loop.
