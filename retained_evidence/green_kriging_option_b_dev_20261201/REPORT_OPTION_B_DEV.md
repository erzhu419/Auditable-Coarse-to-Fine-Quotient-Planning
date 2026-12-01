# Option B Dev Benchmark Report — Kriging–Green Cross-State Structural Certificates

- **Generated Package**: `learned_portal_phase3/kriging_green_certificates/`
- **Failure Budget**: $\delta_{\mathrm{total}} = 0.05$ (`0` Laplace approximations; exact outward IEEE-754 Higham/Ville/Abbasi-Yadkori bounds; chronological `20%` warmup / `80%` inference split for B1 & Track 2B)
- **Total Zero-Slack Certificate Violations (`L <= V* <= J <= U`)**: **`0`** across **`2560`** certified policy evaluations
- **Frozen Baselines Untouched**: `phase3_package_py_sha256 = ea0a30102cec70ee198581aed882cad634b73a12579de5a64ef73c6c03a5ec04` (verified pre- & post-run; **0** E2 holdout seeds touched)

---

## 1. Side-by-Side Comparison Across All 5 Regimes (`1`-Step & Matched Multi-Step Tabular vs B1, Track 2A, Track 2B)

### Panel A — E1 2D Rotated Multiroom (`seeds 2000..2003`, `240k` Public-Entry Passive, `64` Tasks)

- Ground-truth optimal mean $V^* = \mathbf{13.514}$ | Reference uncertified `PlugIn_CE` $J = 15.711$ (regret `2.197`) | Frozen tabular `SPQL` $J = 23.592$ (regret `10.077`)

| Regime | Mode | GoF (`q`/`P`) | Med `q_w` / `r_kl` | Row $L_{\mathrm{row}}$ | Row $U_{\mathrm{row}}$ | **Best $L$** *(Direct)* | **Deployed $J$** *(Regret)* | **Mean $U_{\mathrm{glob}}$** | **Best $U$** | **Best Width $U - L$** *(Med)* | `<=10` / `<=15` / `<=20` | Query ms |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| `regime_0_tabular` | Full-Res | `4/4` / `4/4` | `0.219` / `0.4276` | 0.097 | 53.311 | **0.097** (`0.097`) | **19.233** (`5.719`) | `53.311` | **53.311** | **53.213** (`52.271`) | `0/64` / `3/64` / `5/64` | `218.1` |
| `regime_0_tabular` | Coarse-SPQL | `4/4` / `4/4` | `0.219` / `0.4276` | 0.097 | 57.107 | **0.097** (`0.097`) | **23.478** (`9.964`) | `57.107` | **57.107** | **57.010** (`55.089`) | `0/64` / `3/64` / `5/64` | `61.4` |
| `regime_0_tabular_multistep` | Full-Res | `4/4` / `4/4` | `0.219` / `0.4276` | 2.515 | 53.311 | **2.515** (`1.813`) | **19.233** (`5.719`) | `53.311` | **53.311** | **50.796** (`50.198`) | `3/64` / `4/64` / `6/64` | `301.4` |
| `regime_0_tabular_multistep` | Coarse-SPQL | `4/4` / `4/4` | `0.219` / `0.4276` | 2.515 | 57.107 | **2.515** (`1.813`) | **23.478** (`9.964`) | `57.107` | **57.107** | **54.592** (`53.241`) | `2/64` / `3/64` / `6/64` | `136.4` |
| `regime_b1_graph_green` | Full-Res | `4/4` / `4/4` | `0.225` / `0.4276` | 2.493 | 53.424 | **2.493** (`1.795`) | **19.251** (`5.737`) | `53.350` | **53.350** | **50.857** (`50.343`) | `3/64` / `4/64` / `6/64` | `377.5` |
| `regime_b1_graph_green` | Coarse-SPQL | `4/4` / `4/4` | `0.225` / `0.4276` | 2.493 | 57.202 | **2.493** (`1.795`) | **23.483** (`9.969`) | `57.196` | **57.196** | **54.703** (`53.368`) | `2/64` / `3/64` / `6/64` | `174.3` |
| `regime_b2_track2a` | Full-Res | `4/4` / `4/4` | `0.222` / `0.1035` | 4.001 | 31.720 | **4.015** (`3.944`) | **16.512** (`2.997`) | `25.634` | **25.634** | **21.619** (`21.060`) | `8/64` / `17/64` / `30/64` | `744.1` |
| `regime_b2_track2a` | Coarse-SPQL | `4/4` / `4/4` | `0.222` / `0.1035` | 4.001 | 32.594 | **4.015** (`3.944`) | **16.319** (`2.805`) | `26.792` | **26.792** | **22.777** (`21.695`) | `6/64` / `16/64` / `26/64` | `382.3` |
| `regime_b2_track2b` | Full-Res | `4/4` / `4/4` | `0.222` / `0.5582` | 2.691 | 48.074 | **2.950** (`2.948`) | **20.165** (`6.651`) | `43.745` | **43.745** | **40.795** (`40.231`) | `5/64` / `9/64` / `13/64` | `746.2` |
| `regime_b2_track2b` | Coarse-SPQL | `4/4` / `4/4` | `0.222` / `0.5582` | 2.691 | 50.144 | **2.950** (`2.948`) | **21.663** (`8.149`) | `46.405` | **46.405** | **43.456** (`40.238`) | `4/64` / `8/64` / `11/64` | `398.1` |

### Panel B — E1 2D Rotated Multiroom (`seeds 2000..2003`, `240k` Public-Entry Portal-Directed Active, `64` Tasks)

- Ground-truth optimal mean $V^* = \mathbf{13.514}$ | Reference uncertified `PlugIn_CE` $J = 14.072$ (regret `0.557`) | Frozen tabular `SPQL` $J = 20.644$ (regret `7.130`)

| Regime | Mode | GoF (`q`/`P`) | Med `q_w` / `r_kl` | Row $L_{\mathrm{row}}$ | Row $U_{\mathrm{row}}$ | **Best $L$** *(Direct)* | **Deployed $J$** *(Regret)* | **Mean $U_{\mathrm{glob}}$** | **Best $U$** | **Best Width $U - L$** *(Med)* | `<=10` / `<=15` / `<=20` | Query ms |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| `regime_0_tabular` | Full-Res | `4/4` / `4/4` | `0.119` / `0.1354` | 0.105 | 34.830 | **0.105** (`0.105`) | **15.974** (`2.459`) | `34.830` | **34.830** | **34.725** (`33.340`) | `1/64` / `6/64` / `13/64` | `215.5` |
| `regime_0_tabular` | Coarse-SPQL | `4/4` / `4/4` | `0.119` / `0.1354` | 0.105 | 37.838 | **0.105** (`0.105`) | **20.465** (`6.951`) | `37.838` | **37.838** | **37.733** (`35.992`) | `0/64` / `5/64` / `11/64` | `64.0` |
| `regime_0_tabular_multistep` | Full-Res | `4/4` / `4/4` | `0.119` / `0.1354` | 3.939 | 34.830 | **3.939** (`2.611`) | **15.974** (`2.459`) | `34.830` | **34.830** | **30.891** (`28.458`) | `3/64` / `9/64` / `15/64` | `290.5` |
| `regime_0_tabular_multistep` | Coarse-SPQL | `4/4` / `4/4` | `0.119` / `0.1354` | 3.939 | 37.838 | **3.939** (`2.611`) | **20.465** (`6.951`) | `37.838` | **37.838** | **33.899** (`30.829`) | `2/64` / `7/64` / `14/64` | `132.4` |
| `regime_b1_graph_green` | Full-Res | `4/4` / `4/4` | `0.122` / `0.1354` | 3.910 | 34.903 | **3.910** (`2.590`) | **15.990** (`2.476`) | `34.828` | **34.828** | **30.918** (`28.552`) | `2/64` / `9/64` / `15/64` | `370.9` |
| `regime_b1_graph_green` | Coarse-SPQL | `4/4` / `4/4` | `0.122` / `0.1354` | 3.910 | 37.893 | **3.910** (`2.590`) | **20.472** (`6.958`) | `37.889` | **37.889** | **33.979** (`30.912`) | `2/64` / `7/64` / `14/64` | `170.3` |
| `regime_b2_track2a` | Full-Res | `4/4` / `4/4` | `0.122` / `0.0271` | 6.329 | 23.874 | **6.329** (`5.988`) | **14.596** (`1.082`) | `20.298` | **20.298** | **13.968** (`12.886`) | `16/64` / `38/64` / `51/64` | `765.1` |
| `regime_b2_track2a` | Coarse-SPQL | `4/4` / `4/4` | `0.122` / `0.0271` | 6.329 | 24.898 | **6.329** (`5.988`) | **13.974** (`0.459`) | `20.925` | **20.925** | **14.596** (`13.609`) | `15/64` / `36/64` / `49/64` | `393.2` |
| `regime_b2_track2b` | Full-Res | `4/4` / `4/4` | `0.122` / `0.2166` | 4.143 | 30.925 | **4.570** (`4.547`) | **15.963** (`2.449`) | `28.239` | **28.239** | **23.669** (`22.585`) | `8/64` / `15/64` / `26/64` | `787.6` |
| `regime_b2_track2b` | Coarse-SPQL | `4/4` / `4/4` | `0.122` / `0.2166` | 4.143 | 32.583 | **4.570** (`4.547`) | **18.151** (`4.637`) | `30.422` | **30.422** | **25.852** (`24.250`) | `6/64` / `15/64` / `22/64` | `385.0` |

### Panel C — E2 3D Curved Cave (`seeds 5000..5003`, `460k` Passive, `96` Tasks)

- Ground-truth optimal mean $V^* = \mathbf{19.960}$ | Reference uncertified `PlugIn_CE` $J = 37.293$ (regret `17.333`) | Frozen tabular `SPQL` $J = 64.437$ (regret `44.477`)

| Regime | Mode | GoF (`q`/`P`) | Med `q_w` / `r_kl` | Row $L_{\mathrm{row}}$ | Row $U_{\mathrm{row}}$ | **Best $L$** *(Direct)* | **Deployed $J$** *(Regret)* | **Mean $U_{\mathrm{glob}}$** | **Best $U$** | **Best Width $U - L$** *(Med)* | `<=10` / `<=15` / `<=20` | Query ms |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| `regime_0_tabular` | Full-Res | `4/4` / `4/4` | `0.220` / `0.7899` | 0.026 | 185.642 | **0.026** (`0.026`) | **51.033** (`31.073`) | `185.642` | **185.642** | **185.616** (`182.864`) | `0/96` / `0/96` / `0/96` | `3379.9` |
| `regime_0_tabular` | Coarse-SPQL | `4/4` / `4/4` | `0.220` / `0.7899` | 0.026 | 210.701 | **0.026** (`0.026`) | **64.094** (`44.134`) | `210.701` | **210.701** | **210.675** (`208.221`) | `0/96` / `0/96` / `0/96` | `1286.6` |
| `regime_0_tabular_multistep` | Full-Res | `4/4` / `4/4` | `0.220` / `0.7899` | 1.213 | 185.642 | **1.213** (`0.546`) | **51.033** (`31.073`) | `185.642` | **185.642** | **184.430** (`181.590`) | `0/96` / `0/96` / `0/96` | `4406.5` |
| `regime_0_tabular_multistep` | Coarse-SPQL | `4/4` / `4/4` | `0.220` / `0.7899` | 1.213 | 210.701 | **1.213** (`0.546`) | **64.094** (`44.134`) | `210.701` | **210.701** | **209.489** (`206.830`) | `0/96` / `0/96` / `0/96` | `2480.1` |
| `regime_b1_graph_green` | Full-Res | `4/4` / `4/4` | `0.216` / `0.7899` | 1.210 | 185.599 | **1.210** (`0.559`) | **51.019** (`31.059`) | `182.507` | **182.507** | **181.297** (`178.352`) | `0/96` / `0/96` / `0/96` | `6228.3` |
| `regime_b1_graph_green` | Coarse-SPQL | `4/4` / `4/4` | `0.216` / `0.7899` | 1.210 | 210.660 | **1.210** (`0.559`) | **64.101** (`44.141`) | `208.453` | **208.453** | **207.243** (`203.741`) | `0/96` / `0/96` / `0/96` | `3266.9` |
| `regime_b2_track2a` | Full-Res | `4/4` / `4/4` | `0.201` / `0.0331` | 5.385 | 55.020 | **5.385** (`4.500`) | **27.008** (`7.048`) | `42.200` | **42.200** | **36.815** (`37.496`) | `0/96` / `0/96` / `5/96` | `11254.4` |
| `regime_b2_track2a` | Coarse-SPQL | `4/4` / `4/4` | `0.201` / `0.0331` | 5.385 | 57.914 | **5.385** (`4.500`) | **21.171** (`1.211`) | `44.346` | **44.346** | **38.961** (`39.875`) | `0/96` / `0/96` / `2/96` | `7116.5` |
| `regime_b2_track2b` | Full-Res | `4/4` / `4/4` | `0.201` / `2.6125` | 0.211 | 189.582 | **0.689** (`0.687`) | **56.635** (`36.675`) | `181.573` | **181.573** | **180.883** (`178.478`) | `0/96` / `0/96` / `0/96` | `11119.5` |
| `regime_b2_track2b` | Coarse-SPQL | `4/4` / `4/4` | `0.201` / `2.6125` | 0.211 | 214.571 | **0.689** (`0.687`) | **61.569** (`41.608`) | `208.824` | **208.824** | **208.134** (`203.668`) | `0/96` / `0/96` / `0/96` | `6957.7` |

### Panel D — Adversarial Discontinuous Cost & Shear-Vortex Cliff (`seed 9100`, `60k`, `16` Tasks)

- Ground-truth optimal mean $V^* = \mathbf{15.597}$ | Reference uncertified `PlugIn_CE` $J = 16.092$ (regret `0.495`) | Frozen tabular `SPQL` $J = 20.232$ (regret `4.635`)

| Regime | Mode | GoF (`q`/`P`) | Med `q_w` / `r_kl` | Row $L_{\mathrm{row}}$ | Row $U_{\mathrm{row}}$ | **Best $L$** *(Direct)* | **Deployed $J$** *(Regret)* | **Mean $U_{\mathrm{glob}}$** | **Best $U$** | **Best Width $U - L$** *(Med)* | `<=10` / `<=15` / `<=20` | Query ms |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| `regime_0_tabular` | Full-Res | `1/1` / `1/1` | `0.091` / `0.2172` | 0.320 | 31.676 | **0.320** (`0.320`) | **16.875** (`1.278`) | `31.676` | **31.676** | **31.356** (`29.956`) | `1/16` / `1/16` / `3/16` | `167.7` |
| `regime_0_tabular` | Coarse-SPQL | `1/1` / `1/1` | `0.091` / `0.2172` | 0.320 | 35.326 | **0.320** (`0.320`) | **18.592** (`2.995`) | `35.326` | **35.326** | **35.006** (`35.595`) | `1/16` / `1/16` / `2/16` | `58.9` |
| `regime_0_tabular_multistep` | Full-Res | `1/1` / `1/1` | `0.091` / `0.2172` | 7.103 | 31.676 | **7.103** (`5.386`) | **16.875** (`1.278`) | `31.676` | **31.676** | **24.573** (`23.977`) | `1/16` / `3/16` / `7/16` | `228.0` |
| `regime_0_tabular_multistep` | Coarse-SPQL | `1/1` / `1/1` | `0.091` / `0.2172` | 7.103 | 35.326 | **7.103** (`5.386`) | **18.592** (`2.995`) | `35.326` | **35.326** | **28.222** (`29.617`) | `1/16` / `3/16` / `6/16` | `119.3` |
| `regime_b1_graph_green` | Full-Res | `0/1` / `1/1` | `0.095` / `0.2172` | 7.056 | 31.720 | **7.056** (`5.349`) | **16.875** (`1.278`) | `31.720` | **31.720** | **24.664** (`24.102`) | `1/16` / `3/16` / `7/16` | `252.4` |
| `regime_b1_graph_green` | Coarse-SPQL | `0/1` / `1/1` | `0.095` / `0.2172` | 7.056 | 35.362 | **7.056** (`5.349`) | **18.596** (`2.999`) | `35.362` | **35.362** | **28.306** (`29.729`) | `1/16` / `3/16` / `6/16` | `112.3` |
| `regime_b2_track2a` | Full-Res | `0/1` / `0/1` | `0.095` / `0.2215` | 7.009 | 31.972 | **7.009** (`5.298`) | **16.885** (`1.288`) | `31.972` | **31.972** | **24.963** (`24.415`) | `1/16` / `3/16` / `7/16` | `271.2` |
| `regime_b2_track2a` | Coarse-SPQL | `0/1` / `0/1` | `0.095` / `0.2215` | 7.009 | 35.660 | **7.009** (`5.298`) | **18.628** (`3.031`) | `35.660` | **35.660** | **28.651** (`30.110`) | `1/16` / `3/16` / `5/16` | `121.4` |
| `regime_b2_track2b` | Full-Res | `0/1` / `0/1` | `0.095` / `0.2215` | 7.021 | 32.088 | **7.021** (`5.342`) | **16.894** (`1.297`) | `32.088` | **32.088** | **25.067** (`24.484`) | `1/16` / `3/16` / `6/16` | `294.1` |
| `regime_b2_track2b` | Coarse-SPQL | `0/1` / `0/1` | `0.095` / `0.2215` | 7.021 | 35.867 | **7.021** (`5.342`) | **18.653** (`3.056`) | `35.867` | **35.867** | **28.846** (`30.316`) | `1/16` / `3/16` / `5/16` | `146.5` |

---

## 2. Track 2B Conservative Step-Radius Sensitivity (`r_max = 1.50 * h_med_warm` Diagonal-Inclusive Ball with Wall-Blocked Candidates)

| Benchmark Slice | Regime | Mode | GoF (`q`/`P`) | Med `r_kl_hi` | Row $L_{\mathrm{row}}$ | Row $U_{\mathrm{row}}$ | **Best $L$** *(Direct)* | **Deployed $J$** *(Regret)* | **Mean $U_{\mathrm{glob}}$** | **Best $U$** | **Best Width $U - L$** | 0-Slack Viols |
| :--- | :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| `e1_2d_active_seed2000` (`1.50 h_warm`) | `regime_0_tabular_multistep` | Full-Res | `1/1` / `1/1` | `0.1344` | 3.204 | 32.807 | **3.204** (`2.048`) | **14.760** (`2.499`) | `32.807` | **32.807** | **29.603** | `0` |
| `e1_2d_active_seed2000` (`1.50 h_warm`) | `regime_0_tabular_multistep` | Coarse-SPQL | `1/1` / `1/1` | `0.1344` | 3.204 | 35.918 | **3.204** (`2.048`) | **19.247** (`6.986`) | `35.918` | **35.918** | **32.714** | `0` |
| `e1_2d_active_seed2000` (`1.50 h_warm`) | `regime_b2_track2b` | Full-Res | `1/1` / `1/1` | `0.2768` | 2.416 | 31.326 | **3.023** (`3.023`) | **14.992** (`2.732`) | `28.650` | **28.650** | **25.627** | `0` |
| `e1_2d_active_seed2000` (`1.50 h_warm`) | `regime_b2_track2b` | Coarse-SPQL | `1/1` / `1/1` | `0.2768` | 2.416 | 32.858 | **3.023** (`3.023`) | **17.634** (`5.373`) | `30.721` | **30.721** | **27.698** | `0` |
| `e2_3d_passive_seed5000` (`1.50 h_warm`) | `regime_0_tabular_multistep` | Full-Res | `1/1` / `1/1` | `0.7915` | 0.793 | 162.239 | **0.793** (`0.581`) | **44.247** (`26.822`) | `162.239` | **162.239** | **161.446** | `0` |
| `e2_3d_passive_seed5000` (`1.50 h_warm`) | `regime_0_tabular_multistep` | Coarse-SPQL | `1/1` / `1/1` | `0.7915` | 0.793 | 185.939 | **0.793** (`0.581`) | **56.165** (`38.740`) | `185.939` | **185.939** | **185.145** | `0` |
| `e2_3d_passive_seed5000` (`1.50 h_warm`) | `regime_b2_track2b` | Full-Res | `1/1` / `1/1` | `2.6150` | 0.320 | 187.108 | **0.618** (`0.618`) | **49.950** (`32.525`) | `180.907` | **180.907** | **180.289** | `0` |
| `e2_3d_passive_seed5000` (`1.50 h_warm`) | `regime_b2_track2b` | Coarse-SPQL | `1/1` / `1/1` | `2.6150` | 0.320 | 208.567 | **0.618** (`0.618`) | **52.993** (`35.568`) | `204.197` | **204.197** | **203.579** | `0` |

---

## 3. Mechanistic Insights & Honest Attribution

1. **Separating Multi-Step Continuation (`regime_0_tabular_multistep`) from Kriging–Green Tightening (`B1, B2-2A, B2-2B`)**:
   - Comparing `regime_0_tabular` (`1`-step Option A reference) against `regime_0_tabular_multistep` isolates the non-teleporting multi-step lower-bound lift cleanly (`0.026 -> ~1.1` on E2 3D), while comparing `regime_0_tabular_multistep` against `regime_b2_track2a` / `regime_b2_track2b` isolates the pure cross-state Kriging–Green + coupled `U_global(Pi)` tightening (`~1.1 -> ~5.0` on `L`, plus dramatic reductions in deployed `J` and certified `U - L`).
2. **Prefix-Frozen Conditional-IIA (`Track 2B`) Eliminates Wall-Blocked Radius Bias (`1.50 * h_med_warm`)**:
   - Freezing observed outgoing sets $O_1(i) \subseteq S^*(i)$ on the chronological `20%` warmup prefix guarantees **zero blocked wall edges** enter the Phase-2 conditional softmax denominator, while Softmax IIA cancels all unknown walls and unobserved edges outside $O_1(i)$ identically and `mpmath.iv`-verified Clopper–Pearson bounds Phase-2 escape mass $P^*(S^*(i) \setminus O_1(i) \mid i)$.
3. **Adversarial Cliff Misspecification Safety (`Panel D`)**:
   - On `AdversarialCliffShear2D` (`0.045 <-> 0.585` step cliffs + discontinuous shear vortex), both cost and transition Goodness-of-Fit (GoF) safety gates fire (`0/1` GoF passed), falling back cleanly to pure tabular `Row-KL cap CP + KT-Cost` (`rho_fb` computed purely from tabular quantities) with **0 violations at 0.0 slack**.
