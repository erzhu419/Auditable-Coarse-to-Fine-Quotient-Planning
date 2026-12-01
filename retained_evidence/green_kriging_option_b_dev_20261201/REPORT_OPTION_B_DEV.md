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
| `regime_0_tabular` | Full-Res | `4/4` / `4/4` | `0.219` / `0.4276` | 0.097 | 53.311 | **0.097** (`0.097`) | **19.233** (`5.719`) | `53.311` | **53.311** | **53.213** (`52.271`) | `0/64` / `3/64` / `5/64` | `646.2` |
| `regime_0_tabular` | Coarse-SPQL | `4/4` / `4/4` | `0.219` / `0.4276` | 0.097 | 57.107 | **0.097** (`0.097`) | **23.478** (`9.964`) | `57.107` | **57.107** | **57.010** (`55.089`) | `0/64` / `3/64` / `5/64` | `189.6` |
| `regime_0_tabular_multistep` | Full-Res | `4/4` / `4/4` | `0.219` / `0.4276` | 2.515 | 53.311 | **2.515** (`1.813`) | **19.233** (`5.719`) | `53.311` | **53.311** | **50.796** (`50.198`) | `3/64` / `4/64` / `6/64` | `614.1` |
| `regime_0_tabular_multistep` | Coarse-SPQL | `4/4` / `4/4` | `0.219` / `0.4276` | 2.515 | 57.107 | **2.515** (`1.813`) | **23.478** (`9.964`) | `57.107` | **57.107** | **54.592** (`53.241`) | `2/64` / `3/64` / `6/64` | `285.6` |
| `regime_b1_graph_green` | Full-Res | `4/4` / `4/4` | `0.225` / `0.4276` | 2.493 | 53.424 | **2.493** (`1.795`) | **19.251** (`5.737`) | `53.350` | **53.350** | **50.857** (`50.343`) | `3/64` / `4/64` / `6/64` | `954.9` |
| `regime_b1_graph_green` | Coarse-SPQL | `4/4` / `4/4` | `0.225` / `0.4276` | 2.493 | 57.202 | **2.493** (`1.795`) | **23.483** (`9.969`) | `57.196` | **57.196** | **54.703** (`53.368`) | `2/64` / `3/64` / `6/64` | `437.1` |
| `regime_b2_track2a` | Full-Res | `4/4` / `4/4` | `0.223` / `0.1035` | 4.000 | 31.745 | **4.014** (`3.943`) | **16.518** (`3.003`) | `25.654` | **25.654** | **21.640** (`21.078`) | `8/64` / `17/64` / `30/64` | `3680.5` |
| `regime_b2_track2a` | Coarse-SPQL | `4/4` / `4/4` | `0.223` / `0.1035` | 4.000 | 32.617 | **4.014** (`3.943`) | **16.321** (`2.807`) | `26.811` | **26.811** | **22.797** (`21.716`) | `6/64` / `16/64` / `26/64` | `2244.6` |
| `regime_b2_track2b` | Full-Res | `4/4` / `4/4` | `0.223` / `0.5582` | 2.689 | 48.092 | **2.948** (`2.946`) | **20.170** (`6.656`) | `43.762` | **43.762** | **40.813** (`40.245`) | `5/64` / `9/64` / `13/64` | `3127.4` |
| `regime_b2_track2b` | Coarse-SPQL | `4/4` / `4/4` | `0.223` / `0.5582` | 2.689 | 50.163 | **2.948** (`2.946`) | **21.665** (`8.150`) | `46.423` | **46.423** | **43.475** (`40.252`) | `4/64` / `8/64` / `11/64` | `1880.7` |

### Panel B — E1 2D Rotated Multiroom (`seeds 2000..2003`, `240k` Public-Entry Portal-Directed Active, `64` Tasks)

- Ground-truth optimal mean $V^* = \mathbf{13.514}$ | Reference uncertified `PlugIn_CE` $J = 14.072$ (regret `0.557`) | Frozen tabular `SPQL` $J = 20.644$ (regret `7.130`)

| Regime | Mode | GoF (`q`/`P`) | Med `q_w` / `r_kl` | Row $L_{\mathrm{row}}$ | Row $U_{\mathrm{row}}$ | **Best $L$** *(Direct)* | **Deployed $J$** *(Regret)* | **Mean $U_{\mathrm{glob}}$** | **Best $U$** | **Best Width $U - L$** *(Med)* | `<=10` / `<=15` / `<=20` | Query ms |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| `regime_0_tabular` | Full-Res | `4/4` / `4/4` | `0.119` / `0.1354` | 0.105 | 34.830 | **0.105** (`0.105`) | **15.974** (`2.459`) | `34.830` | **34.830** | **34.725** (`33.340`) | `1/64` / `6/64` / `13/64` | `589.8` |
| `regime_0_tabular` | Coarse-SPQL | `4/4` / `4/4` | `0.119` / `0.1354` | 0.105 | 37.838 | **0.105** (`0.105`) | **20.465** (`6.951`) | `37.838` | **37.838** | **37.733** (`35.992`) | `0/64` / `5/64` / `11/64` | `174.2` |
| `regime_0_tabular_multistep` | Full-Res | `4/4` / `4/4` | `0.119` / `0.1354` | 3.939 | 34.830 | **3.939** (`2.611`) | **15.974** (`2.459`) | `34.830` | **34.830** | **30.891** (`28.458`) | `3/64` / `9/64` / `15/64` | `652.3` |
| `regime_0_tabular_multistep` | Coarse-SPQL | `4/4` / `4/4` | `0.119` / `0.1354` | 3.939 | 37.838 | **3.939** (`2.611`) | **20.465** (`6.951`) | `37.838` | **37.838** | **33.899** (`30.829`) | `2/64` / `7/64` / `14/64` | `308.5` |
| `regime_b1_graph_green` | Full-Res | `4/4` / `4/4` | `0.122` / `0.1354` | 3.910 | 34.903 | **3.910** (`2.590`) | **15.990** (`2.476`) | `34.828` | **34.828** | **30.918** (`28.552`) | `2/64` / `9/64` / `15/64` | `957.3` |
| `regime_b1_graph_green` | Coarse-SPQL | `4/4` / `4/4` | `0.122` / `0.1354` | 3.910 | 37.893 | **3.910** (`2.590`) | **20.472** (`6.958`) | `37.889` | **37.889** | **33.979** (`30.912`) | `2/64` / `7/64` / `14/64` | `432.4` |
| `regime_b2_track2a` | Full-Res | `4/4` / `4/4` | `0.122` / `0.0271` | 6.328 | 23.881 | **6.328** (`5.987`) | **14.597** (`1.083`) | `20.311` | **20.311** | **13.983** (`12.898`) | `16/64` / `38/64` / `51/64` | `3894.5` |
| `regime_b2_track2a` | Coarse-SPQL | `4/4` / `4/4` | `0.122` / `0.0271` | 6.328 | 24.904 | **6.328** (`5.987`) | **13.974** (`0.460`) | `20.939` | **20.939** | **14.611** (`13.621`) | `15/64` / `36/64` / `49/64` | `2183.0` |
| `regime_b2_track2b` | Full-Res | `4/4` / `4/4` | `0.122` / `0.2166` | 4.142 | 30.928 | **4.569** (`4.546`) | **15.957** (`2.442`) | `28.250` | **28.250** | **23.681** (`22.596`) | `8/64` / `15/64` / `26/64` | `3358.8` |
| `regime_b2_track2b` | Coarse-SPQL | `4/4` / `4/4` | `0.122` / `0.2166` | 4.142 | 32.589 | **4.569** (`4.546`) | **18.151** (`4.637`) | `30.436` | **30.436** | **25.867** (`24.262`) | `6/64` / `15/64` / `21/64` | `1866.7` |

### Panel C — E2 3D Curved Cave (`seeds 5000..5003`, `460k` Passive, `96` Tasks)

- Ground-truth optimal mean $V^* = \mathbf{19.960}$ | Reference uncertified `PlugIn_CE` $J = 37.293$ (regret `17.333`) | Frozen tabular `SPQL` $J = 64.437$ (regret `44.477`)

| Regime | Mode | GoF (`q`/`P`) | Med `q_w` / `r_kl` | Row $L_{\mathrm{row}}$ | Row $U_{\mathrm{row}}$ | **Best $L$** *(Direct)* | **Deployed $J$** *(Regret)* | **Mean $U_{\mathrm{glob}}$** | **Best $U$** | **Best Width $U - L$** *(Med)* | `<=10` / `<=15` / `<=20` | Query ms |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| `regime_0_tabular` | Full-Res | `4/4` / `4/4` | `0.220` / `0.7899` | 0.026 | 185.642 | **0.026** (`0.026`) | **51.033** (`31.073`) | `185.642` | **185.642** | **185.616** (`182.864`) | `0/96` / `0/96` / `0/96` | `4199.3` |
| `regime_0_tabular` | Coarse-SPQL | `4/4` / `4/4` | `0.220` / `0.7899` | 0.026 | 210.701 | **0.026** (`0.026`) | **64.094** (`44.134`) | `210.701` | **210.701** | **210.675** (`208.221`) | `0/96` / `0/96` / `0/96` | `1689.4` |
| `regime_0_tabular_multistep` | Full-Res | `4/4` / `4/4` | `0.220` / `0.7899` | 1.213 | 185.642 | **1.213** (`0.546`) | **51.033** (`31.073`) | `185.642` | **185.642** | **184.430** (`181.590`) | `0/96` / `0/96` / `0/96` | `5813.4` |
| `regime_0_tabular_multistep` | Coarse-SPQL | `4/4` / `4/4` | `0.220` / `0.7899` | 1.213 | 210.701 | **1.213** (`0.546`) | **64.094** (`44.134`) | `210.701` | **210.701** | **209.489** (`206.830`) | `0/96` / `0/96` / `0/96` | `3265.5` |
| `regime_b1_graph_green` | Full-Res | `4/4` / `4/4` | `0.216` / `0.7899` | 1.210 | 185.599 | **1.210** (`0.559`) | **51.019** (`31.059`) | `182.507` | **182.507** | **181.297** (`178.352`) | `0/96` / `0/96` / `0/96` | `11544.2` |
| `regime_b1_graph_green` | Coarse-SPQL | `4/4` / `4/4` | `0.216` / `0.7899` | 1.210 | 210.660 | **1.210** (`0.559`) | **64.101** (`44.141`) | `208.453` | **208.453** | **207.243** (`203.741`) | `0/96` / `0/96` / `0/96` | `6031.5` |
| `regime_b2_track2a` | Full-Res | `4/4` / `4/4` | `0.200` / `0.0332` | 5.395 | 55.079 | **5.395** (`4.511`) | **26.988** (`7.028`) | `42.163` | **42.163** | **36.768** (`37.303`) | `0/96` / `0/96` / `5/96` | `13680.6` |
| `regime_b2_track2a` | Coarse-SPQL | `4/4` / `4/4` | `0.200` / `0.0332` | 5.395 | 57.988 | **5.395** (`4.511`) | **21.262** (`1.302`) | `44.352` | **44.352** | **38.957** (`39.785`) | `0/96` / `0/96` / `2/96` | `8593.9` |
| `regime_b2_track2b` | Full-Res | `4/4` / `4/4` | `0.200` / `2.6134` | 0.215 | 189.533 | **0.694** (`0.692`) | **56.591** (`36.631`) | `181.491` | **181.491** | **180.798** (`178.333`) | `0/96` / `0/96` / `0/96` | `13334.8` |
| `regime_b2_track2b` | Coarse-SPQL | `4/4` / `4/4` | `0.200` / `2.6134` | 0.215 | 214.546 | **0.694** (`0.692`) | **61.566** (`41.606`) | `208.771` | **208.771** | **208.077** (`203.672`) | `0/96` / `0/96` / `0/96` | `8504.7` |

### Panel D — Adversarial Discontinuous Cost & Shear-Vortex Cliff (`seed 9100`, `60k`, `16` Tasks)

- Ground-truth optimal mean $V^* = \mathbf{15.597}$ | Reference uncertified `PlugIn_CE` $J = 16.092$ (regret `0.495`) | Frozen tabular `SPQL` $J = 20.232$ (regret `4.635`)

| Regime | Mode | GoF (`q`/`P`) | Med `q_w` / `r_kl` | Row $L_{\mathrm{row}}$ | Row $U_{\mathrm{row}}$ | **Best $L$** *(Direct)* | **Deployed $J$** *(Regret)* | **Mean $U_{\mathrm{glob}}$** | **Best $U$** | **Best Width $U - L$** *(Med)* | `<=10` / `<=15` / `<=20` | Query ms |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| `regime_0_tabular` | Full-Res | `1/1` / `1/1` | `0.091` / `0.2172` | 0.320 | 31.676 | **0.320** (`0.320`) | **16.875** (`1.278`) | `31.676` | **31.676** | **31.356** (`29.956`) | `1/16` / `1/16` / `3/16` | `598.8` |
| `regime_0_tabular` | Coarse-SPQL | `1/1` / `1/1` | `0.091` / `0.2172` | 0.320 | 35.326 | **0.320** (`0.320`) | **18.592** (`2.995`) | `35.326` | **35.326** | **35.006** (`35.595`) | `1/16` / `1/16` / `2/16` | `239.0` |
| `regime_0_tabular_multistep` | Full-Res | `1/1` / `1/1` | `0.091` / `0.2172` | 7.103 | 31.676 | **7.103** (`5.386`) | **16.875** (`1.278`) | `31.676` | **31.676** | **24.573** (`23.977`) | `1/16` / `3/16` / `7/16` | `617.3` |
| `regime_0_tabular_multistep` | Coarse-SPQL | `1/1` / `1/1` | `0.091` / `0.2172` | 7.103 | 35.326 | **7.103** (`5.386`) | **18.592** (`2.995`) | `35.326` | **35.326** | **28.222** (`29.617`) | `1/16` / `3/16` / `6/16` | `277.9` |
| `regime_b1_graph_green` | Full-Res | `0/1` / `1/1` | `0.095` / `0.2172` | 7.056 | 31.720 | **7.056** (`5.349`) | **16.875** (`1.278`) | `31.720` | **31.720** | **24.664** (`24.102`) | `1/16` / `3/16` / `7/16` | `574.6` |
| `regime_b1_graph_green` | Coarse-SPQL | `0/1` / `1/1` | `0.095` / `0.2172` | 7.056 | 35.362 | **7.056** (`5.349`) | **18.596** (`2.999`) | `35.362` | **35.362** | **28.306** (`29.729`) | `1/16` / `3/16` / `6/16` | `268.8` |
| `regime_b2_track2a` | Full-Res | `0/1` / `0/1` | `0.095` / `0.2215` | 7.009 | 31.972 | **7.009** (`5.298`) | **16.885** (`1.288`) | `31.972` | **31.972** | **24.963** (`24.415`) | `1/16` / `3/16` / `7/16` | `721.9` |
| `regime_b2_track2a` | Coarse-SPQL | `0/1` / `0/1` | `0.095` / `0.2215` | 7.009 | 35.660 | **7.009** (`5.298`) | **18.628** (`3.031`) | `35.660` | **35.660** | **28.651** (`30.110`) | `1/16` / `3/16` / `5/16` | `343.6` |
| `regime_b2_track2b` | Full-Res | `0/1` / `0/1` | `0.095` / `0.2215` | 7.021 | 32.088 | **7.021** (`5.342`) | **16.894** (`1.297`) | `32.088` | **32.088** | **25.067** (`24.484`) | `1/16` / `3/16` / `6/16` | `579.3` |
| `regime_b2_track2b` | Coarse-SPQL | `0/1` / `0/1` | `0.095` / `0.2215` | 7.021 | 35.867 | **7.021** (`5.342`) | **18.653** (`3.056`) | `35.867` | **35.867** | **28.846** (`30.316`) | `1/16` / `3/16` / `5/16` | `325.4` |

---

## 2. Track 2B Conservative Step-Radius Sensitivity (`r_max = 1.50 * h_grid` Diagonal-Inclusive Ball with Wall-Blocked Candidates)

| Benchmark Slice | Regime | Mode | GoF (`q`/`P`) | Med `r_kl_hi` | Row $L_{\mathrm{row}}$ | Row $U_{\mathrm{row}}$ | **Best $L$** *(Direct)* | **Deployed $J$** *(Regret)* | **Mean $U_{\mathrm{glob}}$** | **Best $U$** | **Best Width $U - L$** | 0-Slack Viols |
| :--- | :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| `e1_2d_active_seed2000` (`1.50 h_grid`) | `regime_0_tabular_multistep` | Full-Res | `1/1` / `1/1` | `0.1344` | 3.204 | 32.807 | **3.204** (`2.048`) | **14.760** (`2.499`) | `32.807` | **32.807** | **29.603** | `0` |
| `e1_2d_active_seed2000` (`1.50 h_grid`) | `regime_0_tabular_multistep` | Coarse-SPQL | `1/1` / `1/1` | `0.1344` | 3.204 | 35.918 | **3.204** (`2.048`) | **19.247** (`6.986`) | `35.918` | **35.918** | **32.714** | `0` |
| `e1_2d_active_seed2000` (`1.50 h_grid`) | `regime_b2_track2b` | Full-Res | `1/1` / `1/1` | `0.2768` | 2.414 | 31.333 | **3.021** (`3.021`) | **14.993** (`2.732`) | `28.664` | **28.664** | **25.643** | `0` |
| `e1_2d_active_seed2000` (`1.50 h_grid`) | `regime_b2_track2b` | Coarse-SPQL | `1/1` / `1/1` | `0.2768` | 2.414 | 32.865 | **3.021** (`3.021`) | **17.634** (`5.373`) | `30.735` | **30.735** | **27.714** | `0` |
| `e2_3d_passive_seed5000` (`1.50 h_grid`) | `regime_0_tabular_multistep` | Full-Res | `1/1` / `1/1` | `0.7915` | 0.793 | 162.239 | **0.793** (`0.581`) | **44.247** (`26.822`) | `162.239` | **162.239** | **161.446** | `0` |
| `e2_3d_passive_seed5000` (`1.50 h_grid`) | `regime_0_tabular_multistep` | Coarse-SPQL | `1/1` / `1/1` | `0.7915` | 0.793 | 185.939 | **0.793** (`0.581`) | **56.165** (`38.740`) | `185.939` | **185.939** | **185.145** | `0` |
| `e2_3d_passive_seed5000` (`1.50 h_grid`) | `regime_b2_track2b` | Full-Res | `1/1` / `1/1` | `2.6171` | 0.317 | 187.055 | **0.617** (`0.617`) | **49.926** (`32.501`) | `180.863` | **180.863** | **180.246** | `0` |
| `e2_3d_passive_seed5000` (`1.50 h_grid`) | `regime_b2_track2b` | Coarse-SPQL | `1/1` / `1/1` | `2.6171` | 0.317 | 208.545 | **0.617** (`0.617`) | **52.988** (`35.563`) | `204.182` | **204.182** | **203.565** | `0` |

## 3. Interaction and Fit Accounting

Values are per-seed means. The disjoint prefix and suffix sum to the logged visits. Fit visits count the main dataset passed to each regime. B1 structural cost and Track 2B conditional transitions fit on the suffix. The B2 spatial cost and tabular certificates use the full log.

| Benchmark slice | Regime | Interaction budget steps | Disjoint prefix visits | Disjoint suffix visits | Regime fit visits |
| :--- | :--- | ---: | ---: | ---: | ---: |
| `e1_2d_passive` | `regime_0_tabular` | 240,000.00 | 48,000.00 | 192,000.00 | 240,000.00 |
| `e1_2d_passive` | `regime_0_tabular_multistep` | 240,000.00 | 48,000.00 | 192,000.00 | 240,000.00 |
| `e1_2d_passive` | `regime_b1_graph_green` | 240,000.00 | 48,000.00 | 192,000.00 | 192,000.00 |
| `e1_2d_passive` | `regime_b2_track2a` | 240,000.00 | 48,000.00 | 192,000.00 | 240,000.00 |
| `e1_2d_passive` | `regime_b2_track2b` | 240,000.00 | 48,000.00 | 192,000.00 | 192,000.00 |
| `e1_2d_active` | `regime_0_tabular` | 240,000.00 | 48,000.00 | 159,759.75 | 207,759.75 |
| `e1_2d_active` | `regime_0_tabular_multistep` | 240,000.00 | 48,000.00 | 159,759.75 | 207,759.75 |
| `e1_2d_active` | `regime_b1_graph_green` | 240,000.00 | 48,000.00 | 159,759.75 | 159,759.75 |
| `e1_2d_active` | `regime_b2_track2a` | 240,000.00 | 48,000.00 | 159,759.75 | 207,759.75 |
| `e1_2d_active` | `regime_b2_track2b` | 240,000.00 | 48,000.00 | 159,759.75 | 159,759.75 |
| `e2_3d_passive` | `regime_0_tabular` | 460,000.00 | 92,000.00 | 368,000.00 | 460,000.00 |
| `e2_3d_passive` | `regime_0_tabular_multistep` | 460,000.00 | 92,000.00 | 368,000.00 | 460,000.00 |
| `e2_3d_passive` | `regime_b1_graph_green` | 460,000.00 | 92,000.00 | 368,000.00 | 368,000.00 |
| `e2_3d_passive` | `regime_b2_track2a` | 460,000.00 | 92,000.00 | 368,000.00 | 460,000.00 |
| `e2_3d_passive` | `regime_b2_track2b` | 460,000.00 | 92,000.00 | 368,000.00 | 368,000.00 |
| `adversarial_cliff_2d` | `regime_0_tabular` | 60,000.00 | 12,000.00 | 48,000.00 | 60,000.00 |
| `adversarial_cliff_2d` | `regime_0_tabular_multistep` | 60,000.00 | 12,000.00 | 48,000.00 | 60,000.00 |
| `adversarial_cliff_2d` | `regime_b1_graph_green` | 60,000.00 | 12,000.00 | 48,000.00 | 48,000.00 |
| `adversarial_cliff_2d` | `regime_b2_track2a` | 60,000.00 | 12,000.00 | 48,000.00 | 60,000.00 |
| `adversarial_cliff_2d` | `regime_b2_track2b` | 60,000.00 | 12,000.00 | 48,000.00 | 48,000.00 |
| `e1_2d_active_seed2000` | `regime_0_tabular_multistep` | 240,000.00 | 48,000.00 | 156,774.00 | 204,774.00 |
| `e1_2d_active_seed2000` | `regime_b2_track2b` | 240,000.00 | 48,000.00 | 156,774.00 | 156,774.00 |
| `e2_3d_passive_seed5000` | `regime_0_tabular_multistep` | 460,000.00 | 92,000.00 | 368,000.00 | 460,000.00 |
| `e2_3d_passive_seed5000` | `regime_b2_track2b` | 460,000.00 | 92,000.00 | 368,000.00 | 368,000.00 |

---

## 4. Mechanisms and Attribution

1. **Separating Multi-Step Continuation (`regime_0_tabular_multistep`) from Kriging–Green Tightening (`B1, B2-2A, B2-2B`)**:
   - The two tabular regimes show the effect of multi-step continuation. The matched multi-step comparison with B2 shows the combined effect of cross-state Kriging–Green and the coupled upper bound. `regime_0_tabular_multistep` receives the full `delta=0.05` tabular budget. B2 splits the same `delta=0.05` across structural and tabular intersection certificates, making the comparison conservative in favor of the tabular baseline.
2. **Prefix-Frozen Conditional-IIA (`Track 2B`) Eliminates Wall-Blocked Radius Bias (`1.50 * h_grid`)**:
   - Freezing observed outgoing sets $O_1(i) \subseteq S^*(i)$ on the chronological `20%` warmup prefix guarantees **zero blocked wall edges** enter the Phase-2 conditional softmax denominator, while Softmax IIA cancels all unknown walls and unobserved edges outside $O_1(i)$ identically and `mpmath.iv`-verified Clopper–Pearson bounds Phase-2 escape mass $P^*(S^*(i) \setminus O_1(i) \mid i)$.
3. **Adversarial Cliff Misspecification Safety (`Panel D`)**:
   - On `AdversarialCliffShear2D` (`0.045 <-> 0.585` step cliffs + discontinuous shear vortex), both cost and transition Goodness-of-Fit (GoF) safety gates fire (`0/1` GoF passed), falling back cleanly to pure tabular `Row-KL cap CP + KT-Cost` (`rho_fb` computed purely from tabular quantities) with **0 violations at 0.0 slack**.
