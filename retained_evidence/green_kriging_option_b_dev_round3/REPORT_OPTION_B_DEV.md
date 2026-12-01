# Option B Dev Benchmark Report — Kriging–Green Cross-State Structural Certificates

- **Generated Package**: `learned_portal_phase3/kriging_green_certificates/`
- **Failure Budget**: $\delta_{\mathrm{total}} = 0.05$ (`0` Laplace approximations; exact outward IEEE-754 Higham/Ville/Abbasi-Yadkori bounds; chronological `20%` warmup / `80%` inference split for B1 & Track 2B)
- **Total Zero-Slack Certificate Violations (`L <= V* <= J <= U`)**: **`0`** across **`3232`** certified policy evaluations
- **Frozen Baselines Untouched**: `phase3_package_py_sha256 = ea0a30102cec70ee198581aed882cad634b73a12579de5a64ef73c6c03a5ec04` (verified pre- & post-run; **0** E2 holdout seeds touched)

---

## 1. Side-by-Side Comparison Across All 6 Regimes (`1`-Step & Matched Multi-Step Tabular vs B1, Track 2A, Track 2B)

### Panel A — E1 2D Rotated Multiroom (`seeds 2000..2003`, `240k` Public-Entry Passive, `64` Tasks)

- Ground-truth optimal mean $V^* = \mathbf{13.514}$ | Reference uncertified `PlugIn_CE` $J = 15.711$ (regret `2.197`) | Frozen tabular `SPQL` $J = 23.592$ (regret `10.077`)

| Regime | Mode | GoF (`q`/`P`) | Med `q_w` / `r_kl` | Row $L_{\mathrm{row}}$ | Row $U_{\mathrm{row}}$ | **Best $L$** *(Direct)* | **Deployed $J$** *(Regret)* | **Mean $U_{\mathrm{glob}}$** | **Best $U$** | **Best Width $U - L$** *(Med)* | `<=10` / `<=15` / `<=20` | Single query ms |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| `regime_0_tabular` | Full-Res | `4/4` / `4/4` | `0.219` / `0.4276` | 0.097 | 53.311 | **0.097** (`0.097`) | **19.233** (`5.719`) | `53.311` | **53.311** | **53.213** (`52.271`) | `0/64` / `3/64` / `5/64` | `238.6` |
| `regime_0_tabular` | Coarse-SPQL | `4/4` / `4/4` | `0.219` / `0.4276` | 0.097 | 57.107 | **0.097** (`0.097`) | **23.478** (`9.964`) | `57.107` | **57.107** | **57.010** (`55.089`) | `0/64` / `3/64` / `5/64` | `68.7` |
| `regime_0_tabular_multistep_known` | Full-Res | `4/4` / `4/4` | `0.219` / `0.4276` | 2.515 | 53.311 | **2.515** (`1.813`) | **19.233** (`5.719`) | `53.311` | **53.311** | **50.796** (`50.198`) | `3/64` / `4/64` / `6/64` | `396.2` |
| `regime_0_tabular_multistep_known` | Coarse-SPQL | `4/4` / `4/4` | `0.219` / `0.4276` | 2.515 | 57.107 | **2.515** (`1.813`) | **23.478** (`9.964`) | `57.107` | **57.107** | **54.592** (`53.241`) | `2/64` / `3/64` / `6/64` | `221.0` |
| `regime_0_tabular_multistep_radius` | Full-Res | `4/4` / `4/4` | `0.219` / `0.4296` | 2.511 | 53.428 | **2.511** (`1.811`) | **19.242** (`5.728`) | `53.428` | **53.428** | **50.917** (`50.301`) | `3/64` / `4/64` / `6/64` | `398.9` |
| `regime_0_tabular_multistep_radius` | Coarse-SPQL | `4/4` / `4/4` | `0.219` / `0.4296` | 2.511 | 57.240 | **2.511** (`1.811`) | **23.490** (`9.976`) | `57.240` | **57.240** | **54.729** (`53.352`) | `2/64` / `3/64` / `6/64` | `223.3` |
| `regime_b1_graph_green` | Full-Res | `4/4` / `4/4` | `0.225` / `0.4276` | 2.493 | 53.424 | **2.493** (`1.795`) | **19.251** (`5.737`) | `53.350` | **53.350** | **50.857** (`50.343`) | `3/64` / `4/64` / `6/64` | `510.2` |
| `regime_b1_graph_green` | Coarse-SPQL | `4/4` / `4/4` | `0.225` / `0.4276` | 2.493 | 57.202 | **2.493** (`1.795`) | **23.483** (`9.969`) | `57.196` | **57.196** | **54.703** (`53.368`) | `2/64` / `3/64` / `6/64` | `275.8` |
| `regime_b2_track2a` | Full-Res | `4/4` / `4/4` | `0.223` / `0.1035` | 4.000 | 31.770 | **4.014** (`3.943`) | **16.775** (`3.261`) | `25.805` | **25.805** | **21.791** (`21.128`) | `8/64` / `17/64` / `30/64` | `949.2` |
| `regime_b2_track2a` | Coarse-SPQL | `4/4` / `4/4` | `0.223` / `0.1035` | 4.000 | 32.617 | **4.014** (`3.943`) | **16.321** (`2.807`) | `26.811` | **26.811** | **22.797** (`21.716`) | `6/64` / `16/64` / `26/64` | `530.2` |
| `regime_b2_track2b` | Full-Res | `4/4` / `4/4` | `0.223` / `0.5582` | 2.689 | 48.484 | **2.948** (`2.946`) | **20.468** (`6.954`) | `44.057` | **44.057** | **41.109** (`40.245`) | `5/64` / `9/64` / `13/64` | `934.1` |
| `regime_b2_track2b` | Coarse-SPQL | `4/4` / `4/4` | `0.223` / `0.5582` | 2.689 | 50.163 | **2.948** (`2.946`) | **21.665** (`8.150`) | `46.423` | **46.423** | **43.475** (`40.252`) | `4/64` / `8/64` / `11/64` | `608.8` |

### Panel B — E1 2D Rotated Multiroom (`seeds 2000..2003`, `240k` Public-Entry Portal-Directed Active, `64` Tasks)

- Ground-truth optimal mean $V^* = \mathbf{13.514}$ | Reference uncertified `PlugIn_CE` $J = 14.072$ (regret `0.557`) | Frozen tabular `SPQL` $J = 20.644$ (regret `7.130`)

| Regime | Mode | GoF (`q`/`P`) | Med `q_w` / `r_kl` | Row $L_{\mathrm{row}}$ | Row $U_{\mathrm{row}}$ | **Best $L$** *(Direct)* | **Deployed $J$** *(Regret)* | **Mean $U_{\mathrm{glob}}$** | **Best $U$** | **Best Width $U - L$** *(Med)* | `<=10` / `<=15` / `<=20` | Single query ms |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| `regime_0_tabular` | Full-Res | `4/4` / `4/4` | `0.119` / `0.1354` | 0.105 | 34.830 | **0.105** (`0.105`) | **15.974** (`2.459`) | `34.830` | **34.830** | **34.725** (`33.340`) | `1/64` / `6/64` / `13/64` | `239.4` |
| `regime_0_tabular` | Coarse-SPQL | `4/4` / `4/4` | `0.119` / `0.1354` | 0.105 | 37.838 | **0.105** (`0.105`) | **20.465** (`6.951`) | `37.838` | **37.838** | **37.733** (`35.992`) | `0/64` / `5/64` / `11/64` | `70.0` |
| `regime_0_tabular_multistep_known` | Full-Res | `4/4` / `4/4` | `0.119` / `0.1354` | 3.939 | 34.830 | **3.939** (`2.611`) | **15.974** (`2.459`) | `34.830` | **34.830** | **30.891** (`28.458`) | `3/64` / `9/64` / `15/64` | `421.3` |
| `regime_0_tabular_multistep_known` | Coarse-SPQL | `4/4` / `4/4` | `0.119` / `0.1354` | 3.939 | 37.838 | **3.939** (`2.611`) | **20.465** (`6.951`) | `37.838` | **37.838** | **33.899** (`30.829`) | `2/64` / `7/64` / `14/64` | `235.2` |
| `regime_0_tabular_multistep_radius` | Full-Res | `4/4` / `4/4` | `0.119` / `0.1360` | 3.934 | 34.876 | **3.934** (`2.607`) | **15.978** (`2.464`) | `34.876` | **34.876** | **30.943** (`28.505`) | `2/64` / `9/64` / `15/64` | `387.8` |
| `regime_0_tabular_multistep_radius` | Coarse-SPQL | `4/4` / `4/4` | `0.119` / `0.1360` | 3.934 | 37.890 | **3.934** (`2.607`) | **20.475** (`6.961`) | `37.890` | **37.890** | **33.956** (`30.879`) | `2/64` / `7/64` / `14/64` | `214.1` |
| `regime_b1_graph_green` | Full-Res | `4/4` / `4/4` | `0.122` / `0.1354` | 3.910 | 34.903 | **3.910** (`2.590`) | **15.990** (`2.476`) | `34.828` | **34.828** | **30.918** (`28.552`) | `2/64` / `9/64` / `15/64` | `491.1` |
| `regime_b1_graph_green` | Coarse-SPQL | `4/4` / `4/4` | `0.122` / `0.1354` | 3.910 | 37.893 | **3.910** (`2.590`) | **20.472** (`6.958`) | `37.889` | **37.889** | **33.979** (`30.912`) | `2/64` / `7/64` / `14/64` | `266.2` |
| `regime_b2_track2a` | Full-Res | `4/4` / `4/4` | `0.122` / `0.0271` | 6.328 | 23.929 | **6.328** (`5.987`) | **14.817** (`1.303`) | `20.457` | **20.457** | **14.129** (`13.033`) | `16/64` / `38/64` / `49/64` | `970.7` |
| `regime_b2_track2a` | Coarse-SPQL | `4/4` / `4/4` | `0.122` / `0.0271` | 6.328 | 24.904 | **6.328** (`5.987`) | **13.974** (`0.460`) | `20.939` | **20.939** | **14.611** (`13.621`) | `15/64` / `36/64` / `49/64` | `536.8` |
| `regime_b2_track2b` | Full-Res | `4/4` / `4/4` | `0.122` / `0.2166` | 4.142 | 31.181 | **4.569** (`4.546`) | **16.496** (`2.981`) | `28.498` | **28.498** | **23.929** (`22.782`) | `8/64` / `15/64` / `26/64` | `921.1` |
| `regime_b2_track2b` | Coarse-SPQL | `4/4` / `4/4` | `0.122` / `0.2166` | 4.142 | 32.589 | **4.569** (`4.546`) | **18.151** (`4.637`) | `30.436` | **30.436** | **25.867** (`24.262`) | `6/64` / `15/64` / `21/64` | `575.1` |

### Panel C — E2 3D Curved Cave (`seeds 5000..5003`, `460k` Passive, `96` Tasks)

- Ground-truth optimal mean $V^* = \mathbf{19.960}$ | Reference uncertified `PlugIn_CE` $J = 37.293$ (regret `17.333`) | Frozen tabular `SPQL` $J = 64.437$ (regret `44.477`)

| Regime | Mode | GoF (`q`/`P`) | Med `q_w` / `r_kl` | Row $L_{\mathrm{row}}$ | Row $U_{\mathrm{row}}$ | **Best $L$** *(Direct)* | **Deployed $J$** *(Regret)* | **Mean $U_{\mathrm{glob}}$** | **Best $U$** | **Best Width $U - L$** *(Med)* | `<=10` / `<=15` / `<=20` | Single query ms |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| `regime_0_tabular` | Full-Res | `4/4` / `4/4` | `0.220` / `0.7899` | 0.026 | 185.642 | **0.026** (`0.026`) | **51.033** (`31.073`) | `185.642` | **185.642** | **185.616** (`182.864`) | `0/96` / `0/96` / `0/96` | `3549.6` |
| `regime_0_tabular` | Coarse-SPQL | `4/4` / `4/4` | `0.220` / `0.7899` | 0.026 | 210.701 | **0.026** (`0.026`) | **64.094** (`44.134`) | `210.701` | **210.701** | **210.675** (`208.221`) | `0/96` / `0/96` / `0/96` | `1377.0` |
| `regime_0_tabular_multistep_known` | Full-Res | `4/4` / `4/4` | `0.220` / `0.7899` | 1.213 | 185.642 | **1.213** (`0.546`) | **51.033** (`31.073`) | `185.642` | **185.642** | **184.430** (`181.590`) | `0/96` / `0/96` / `0/96` | `9105.8` |
| `regime_0_tabular_multistep_known` | Coarse-SPQL | `4/4` / `4/4` | `0.220` / `0.7899` | 1.213 | 210.701 | **1.213** (`0.546`) | **64.094** (`44.134`) | `210.701` | **210.701** | **209.489** (`206.830`) | `0/96` / `0/96` / `0/96` | `5847.6` |
| `regime_0_tabular_multistep_radius` | Full-Res | `4/4` / `4/4` | `0.220` / `0.7935` | 1.211 | 186.163 | **1.211** (`0.546`) | **51.064** (`31.104`) | `186.163` | **186.163** | **184.952** (`182.084`) | `0/96` / `0/96` / `0/96` | `8480.2` |
| `regime_0_tabular_multistep_radius` | Coarse-SPQL | `4/4` / `4/4` | `0.220` / `0.7935` | 1.211 | 211.327 | **1.211** (`0.546`) | **64.128** (`44.168`) | `211.327` | **211.327** | **210.116** (`207.430`) | `0/96` / `0/96` / `0/96` | `5734.0` |
| `regime_b1_graph_green` | Full-Res | `4/4` / `4/4` | `0.216` / `0.7899` | 1.210 | 185.599 | **1.210** (`0.559`) | **51.019** (`31.059`) | `182.507` | **182.507** | **181.297** (`178.352`) | `0/96` / `0/96` / `0/96` | `14189.0` |
| `regime_b1_graph_green` | Coarse-SPQL | `4/4` / `4/4` | `0.216` / `0.7899` | 1.210 | 210.660 | **1.210** (`0.559`) | **64.101** (`44.141`) | `208.453` | **208.453** | **207.243** (`203.741`) | `0/96` / `0/96` / `0/96` | `8533.4` |
| `regime_b2_track2a` | Full-Res | `4/4` / `4/4` | `0.200` / `0.0332` | 5.395 | 55.079 | **5.395** (`4.511`) | **26.988** (`7.028`) | `42.163` | **42.163** | **36.768** (`37.303`) | `0/96` / `0/96` / `5/96` | `12522.3` |
| `regime_b2_track2a` | Coarse-SPQL | `4/4` / `4/4` | `0.200` / `0.0332` | 5.395 | 57.988 | **5.395** (`4.511`) | **21.262** (`1.302`) | `44.352` | **44.352** | **38.957** (`39.785`) | `0/96` / `0/96` / `2/96` | `8563.3` |
| `regime_b2_track2b` | Full-Res | `4/4` / `4/4` | `0.200` / `2.6134` | 0.215 | 213.508 | **0.694** (`0.692`) | **61.422** (`41.461`) | `207.544` | **207.544** | **206.850** (`203.666`) | `0/96` / `0/96` / `0/96` | `10396.7` |
| `regime_b2_track2b` | Coarse-SPQL | `4/4` / `4/4` | `0.200` / `2.6134` | 0.215 | 214.546 | **0.694** (`0.692`) | **61.566** (`41.606`) | `208.771` | **208.771** | **208.077** (`203.672`) | `0/96` / `0/96` / `0/96` | `8682.7` |

### Panel D — Adversarial Discontinuous Cost & Shear-Vortex Cliff (`seed 9100`, `60k`, `16` Tasks)

- Ground-truth optimal mean $V^* = \mathbf{15.597}$ | Reference uncertified `PlugIn_CE` $J = 16.092$ (regret `0.495`) | Frozen tabular `SPQL` $J = 20.232$ (regret `4.635`)

| Regime | Mode | GoF (`q`/`P`) | Med `q_w` / `r_kl` | Row $L_{\mathrm{row}}$ | Row $U_{\mathrm{row}}$ | **Best $L$** *(Direct)* | **Deployed $J$** *(Regret)* | **Mean $U_{\mathrm{glob}}$** | **Best $U$** | **Best Width $U - L$** *(Med)* | `<=10` / `<=15` / `<=20` | Single query ms |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| `regime_0_tabular` | Full-Res | `1/1` / `1/1` | `0.091` / `0.2172` | 0.320 | 31.676 | **0.320** (`0.320`) | **16.875** (`1.278`) | `31.676` | **31.676** | **31.356** (`29.956`) | `1/16` / `1/16` / `3/16` | `212.9` |
| `regime_0_tabular` | Coarse-SPQL | `1/1` / `1/1` | `0.091` / `0.2172` | 0.320 | 35.326 | **0.320** (`0.320`) | **18.592** (`2.995`) | `35.326` | **35.326** | **35.006** (`35.595`) | `1/16` / `1/16` / `2/16` | `66.6` |
| `regime_0_tabular_multistep_known` | Full-Res | `1/1` / `1/1` | `0.091` / `0.2172` | 7.103 | 31.676 | **7.103** (`5.386`) | **16.875** (`1.278`) | `31.676` | **31.676** | **24.573** (`23.977`) | `1/16` / `3/16` / `7/16` | `324.6` |
| `regime_0_tabular_multistep_known` | Coarse-SPQL | `1/1` / `1/1` | `0.091` / `0.2172` | 7.103 | 35.326 | **7.103** (`5.386`) | **18.592** (`2.995`) | `35.326` | **35.326** | **28.222** (`29.617`) | `1/16` / `3/16` / `6/16` | `197.8` |
| `regime_0_tabular_multistep_radius` | Full-Res | `1/1` / `1/1` | `0.091` / `0.2181` | 7.119 | 31.728 | **7.119** (`5.468`) | **16.877** (`1.280`) | `31.728` | **31.728** | **24.608** (`24.016`) | `1/16` / `3/16` / `7/16` | `424.2` |
| `regime_0_tabular_multistep_radius` | Coarse-SPQL | `1/1` / `1/1` | `0.091` / `0.2181` | 7.119 | 35.387 | **7.119** (`5.468`) | **18.598** (`3.001`) | `35.387` | **35.387** | **28.268** (`29.670`) | `1/16` / `3/16` / `6/16` | `287.1` |
| `regime_b1_graph_green` | Full-Res | `0/1` / `1/1` | `0.095` / `0.2172` | 7.056 | 31.720 | **7.056** (`5.349`) | **16.875** (`1.278`) | `31.720` | **31.720** | **24.664** (`24.102`) | `1/16` / `3/16` / `7/16` | `388.4` |
| `regime_b1_graph_green` | Coarse-SPQL | `0/1` / `1/1` | `0.095` / `0.2172` | 7.056 | 35.362 | **7.056** (`5.349`) | **18.596** (`2.999`) | `35.362` | **35.362** | **28.306** (`29.729`) | `1/16` / `3/16` / `6/16` | `224.6` |
| `regime_b2_track2a` | Full-Res | `0/1` / `0/1` | `0.095` / `0.2215` | 7.009 | 31.972 | **7.009** (`5.298`) | **16.885** (`1.288`) | `31.972` | **31.972** | **24.963** (`24.415`) | `1/16` / `3/16` / `7/16` | `400.5` |
| `regime_b2_track2a` | Coarse-SPQL | `0/1` / `0/1` | `0.095` / `0.2215` | 7.009 | 35.660 | **7.009** (`5.298`) | **18.628** (`3.031`) | `35.660` | **35.660** | **28.651** (`30.110`) | `1/16` / `3/16` / `5/16` | `222.3` |
| `regime_b2_track2b` | Full-Res | `0/1` / `0/1` | `0.095` / `0.2215` | 7.021 | 32.088 | **7.021** (`5.342`) | **16.894** (`1.297`) | `32.088` | **32.088** | **25.067** (`24.484`) | `1/16` / `3/16` / `6/16` | `384.2` |
| `regime_b2_track2b` | Coarse-SPQL | `0/1` / `0/1` | `0.095` / `0.2215` | 7.021 | 35.867 | **7.021** (`5.342`) | **18.653** (`3.056`) | `35.867` | **35.867** | **28.846** (`30.316`) | `1/16` / `3/16` / `5/16` | `240.2` |

---

## 2. Track 2B Conservative Step-Radius Sensitivity (`r_max = 1.50 * h_grid` Diagonal-Inclusive Ball with Wall-Blocked Candidates)

| Benchmark Slice | Regime | Mode | GoF (`q`/`P`) | Med `r_kl_hi` | Row $L_{\mathrm{row}}$ | Row $U_{\mathrm{row}}$ | **Best $L$** *(Direct)* | **Deployed $J$** *(Regret)* | **Mean $U_{\mathrm{glob}}$** | **Best $U$** | **Best Width $U - L$** | 0-Slack Viols |
| :--- | :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| `e1_2d_active_seed2000` (`1.50 h_grid`) | `regime_0_tabular_multistep_radius` | Full-Res | `1/1` / `1/1` | `0.1344` | 3.204 | 32.807 | **3.204** (`2.048`) | **14.760** (`2.499`) | `32.807` | **32.807** | **29.603** | `0` |
| `e1_2d_active_seed2000` (`1.50 h_grid`) | `regime_0_tabular_multistep_radius` | Coarse-SPQL | `1/1` / `1/1` | `0.1344` | 3.204 | 35.918 | **3.204** (`2.048`) | **19.247** (`6.986`) | `35.918` | **35.918** | **32.714** | `0` |
| `e1_2d_active_seed2000` (`1.50 h_grid`) | `regime_b2_track2b` | Full-Res | `1/1` / `1/1` | `0.2768` | 2.414 | 31.624 | **3.021** (`3.021`) | **15.510** (`3.250`) | `28.888` | **28.888** | **25.868** | `0` |
| `e1_2d_active_seed2000` (`1.50 h_grid`) | `regime_b2_track2b` | Coarse-SPQL | `1/1` / `1/1` | `0.2768` | 2.414 | 32.865 | **3.021** (`3.021`) | **17.634** (`5.373`) | `30.735` | **30.735** | **27.714** | `0` |
| `e2_3d_passive_seed5000` (`1.50 h_grid`) | `regime_0_tabular_multistep_radius` | Full-Res | `1/1` / `1/1` | `0.7915` | 0.793 | 162.239 | **0.793** (`0.581`) | **44.247** (`26.822`) | `162.239` | **162.239** | **161.446** | `0` |
| `e2_3d_passive_seed5000` (`1.50 h_grid`) | `regime_0_tabular_multistep_radius` | Coarse-SPQL | `1/1` / `1/1` | `0.7915` | 0.793 | 185.939 | **0.793** (`0.581`) | **56.165** (`38.740`) | `185.939` | **185.939** | **185.145** | `0` |
| `e2_3d_passive_seed5000` (`1.50 h_grid`) | `regime_b2_track2b` | Full-Res | `1/1` / `1/1` | `2.6171` | 0.317 | 207.492 | **0.617** (`0.617`) | **52.734** (`35.309`) | `202.948` | **202.948** | **202.331** | `0` |
| `e2_3d_passive_seed5000` (`1.50 h_grid`) | `regime_b2_track2b` | Coarse-SPQL | `1/1` / `1/1` | `2.6171` | 0.317 | 208.545 | **0.617** (`0.617`) | **52.988** (`35.563`) | `204.182` | **204.182** | **203.565** | `0` |

## 3. Interaction and Fit Accounting

Values are per-seed means. The disjoint prefix and suffix sum to the logged visits. Fit visits count the main dataset passed to each regime. B1 structural cost and Track 2B conditional transitions fit on the suffix. The B2 spatial cost and tabular certificates use the full log.

| Benchmark slice | Regime | Interaction budget steps | Disjoint prefix visits | Disjoint suffix visits | Regime fit visits |
| :--- | :--- | ---: | ---: | ---: | ---: |
| `e1_2d_passive` | `regime_0_tabular` | 240,000.00 | 48,000.00 | 192,000.00 | 240,000.00 |
| `e1_2d_passive` | `regime_0_tabular_multistep_known` | 240,000.00 | 48,000.00 | 192,000.00 | 240,000.00 |
| `e1_2d_passive` | `regime_0_tabular_multistep_radius` | 240,000.00 | 48,000.00 | 192,000.00 | 240,000.00 |
| `e1_2d_passive` | `regime_b1_graph_green` | 240,000.00 | 48,000.00 | 192,000.00 | 192,000.00 |
| `e1_2d_passive` | `regime_b2_track2a` | 240,000.00 | 48,000.00 | 192,000.00 | 240,000.00 |
| `e1_2d_passive` | `regime_b2_track2b` | 240,000.00 | 48,000.00 | 192,000.00 | 192,000.00 |
| `e1_2d_active` | `regime_0_tabular` | 240,000.00 | 48,000.00 | 159,759.75 | 207,759.75 |
| `e1_2d_active` | `regime_0_tabular_multistep_known` | 240,000.00 | 48,000.00 | 159,759.75 | 207,759.75 |
| `e1_2d_active` | `regime_0_tabular_multistep_radius` | 240,000.00 | 48,000.00 | 159,759.75 | 207,759.75 |
| `e1_2d_active` | `regime_b1_graph_green` | 240,000.00 | 48,000.00 | 159,759.75 | 159,759.75 |
| `e1_2d_active` | `regime_b2_track2a` | 240,000.00 | 48,000.00 | 159,759.75 | 207,759.75 |
| `e1_2d_active` | `regime_b2_track2b` | 240,000.00 | 48,000.00 | 159,759.75 | 159,759.75 |
| `e2_3d_passive` | `regime_0_tabular` | 460,000.00 | 92,000.00 | 368,000.00 | 460,000.00 |
| `e2_3d_passive` | `regime_0_tabular_multistep_known` | 460,000.00 | 92,000.00 | 368,000.00 | 460,000.00 |
| `e2_3d_passive` | `regime_0_tabular_multistep_radius` | 460,000.00 | 92,000.00 | 368,000.00 | 460,000.00 |
| `e2_3d_passive` | `regime_b1_graph_green` | 460,000.00 | 92,000.00 | 368,000.00 | 368,000.00 |
| `e2_3d_passive` | `regime_b2_track2a` | 460,000.00 | 92,000.00 | 368,000.00 | 460,000.00 |
| `e2_3d_passive` | `regime_b2_track2b` | 460,000.00 | 92,000.00 | 368,000.00 | 368,000.00 |
| `adversarial_cliff_2d` | `regime_0_tabular` | 60,000.00 | 12,000.00 | 48,000.00 | 60,000.00 |
| `adversarial_cliff_2d` | `regime_0_tabular_multistep_known` | 60,000.00 | 12,000.00 | 48,000.00 | 60,000.00 |
| `adversarial_cliff_2d` | `regime_0_tabular_multistep_radius` | 60,000.00 | 12,000.00 | 48,000.00 | 60,000.00 |
| `adversarial_cliff_2d` | `regime_b1_graph_green` | 60,000.00 | 12,000.00 | 48,000.00 | 48,000.00 |
| `adversarial_cliff_2d` | `regime_b2_track2a` | 60,000.00 | 12,000.00 | 48,000.00 | 60,000.00 |
| `adversarial_cliff_2d` | `regime_b2_track2b` | 60,000.00 | 12,000.00 | 48,000.00 | 48,000.00 |
| `e1_2d_active_seed2000` | `regime_0_tabular_multistep_radius` | 240,000.00 | 48,000.00 | 156,774.00 | 204,774.00 |
| `e1_2d_active_seed2000` | `regime_b2_track2b` | 240,000.00 | 48,000.00 | 156,774.00 | 156,774.00 |
| `e2_3d_passive_seed5000` | `regime_0_tabular_multistep_radius` | 460,000.00 | 92,000.00 | 368,000.00 | 460,000.00 |
| `e2_3d_passive_seed5000` | `regime_b2_track2b` | 460,000.00 | 92,000.00 | 368,000.00 | 368,000.00 |

## 4. E2 Paired 20/80 and 50/50 Prefix Splits

The four E2 maps use the same 460,000-interaction passive log and 24 queries per map in both splits. Occupancy penalties are reported over policies with a coupled bound. Fallbacks count cost and transition GoF, one-step lower bounds, and unavailable global upper bounds in that order.

| Map | Regime | Mode | Median prefix visits | Conditional hits | Suffix escape rate | Mean occupancy escape KL | Mean L | Mean J | Mean U | Mean W | Fallbacks | 0-slack violations |
| --- | --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 5000 | `regime_0_tabular_multistep_known` | coarse_spql | 5.0 | 216,239 | 39.68% | — | 1.081 | 56.131 | 185.379 | 184.298 | 0/0/0/0 | 0 |
| 5000 | `regime_0_tabular_multistep_known` | full_resolution | 5.0 | 216,239 | 39.68% | — | 1.081 | 44.217 | 161.785 | 160.704 | 0/0/0/0 | 0 |
| 5001 | `regime_0_tabular_multistep_known` | coarse_spql | 5.0 | 215,849 | 39.85% | — | 1.237 | 64.566 | 211.950 | 210.713 | 0/0/0/0 | 0 |
| 5001 | `regime_0_tabular_multistep_known` | full_resolution | 5.0 | 215,849 | 39.85% | — | 1.237 | 51.488 | 187.555 | 186.319 | 0/0/0/0 | 0 |
| 5002 | `regime_0_tabular_multistep_known` | coarse_spql | 5.0 | 215,013 | 40.03% | — | 1.220 | 65.383 | 216.068 | 214.848 | 0/0/0/0 | 0 |
| 5002 | `regime_0_tabular_multistep_known` | full_resolution | 5.0 | 215,013 | 40.03% | — | 1.220 | 52.323 | 190.906 | 189.685 | 0/0/0/0 | 0 |
| 5003 | `regime_0_tabular_multistep_known` | coarse_spql | 5.0 | 218,646 | 39.19% | — | 1.312 | 70.296 | 229.408 | 228.096 | 0/0/0/0 | 0 |
| 5003 | `regime_0_tabular_multistep_known` | full_resolution | 5.0 | 218,646 | 39.19% | — | 1.312 | 56.103 | 202.323 | 201.011 | 0/0/0/0 | 0 |
| 5000 | `regime_0_tabular_multistep_radius` | coarse_spql | 5.0 | 216,239 | 39.68% | — | 1.079 | 56.165 | 185.939 | 184.859 | 0/0/0/0 | 0 |
| 5000 | `regime_0_tabular_multistep_radius` | full_resolution | 5.0 | 216,239 | 39.68% | — | 1.079 | 44.247 | 162.239 | 161.160 | 0/0/0/0 | 0 |
| 5001 | `regime_0_tabular_multistep_radius` | coarse_spql | 5.0 | 215,849 | 39.85% | — | 1.236 | 64.599 | 212.579 | 211.342 | 0/0/0/0 | 0 |
| 5001 | `regime_0_tabular_multistep_radius` | full_resolution | 5.0 | 215,849 | 39.85% | — | 1.236 | 51.518 | 188.078 | 186.841 | 0/0/0/0 | 0 |
| 5002 | `regime_0_tabular_multistep_radius` | coarse_spql | 5.0 | 215,013 | 40.03% | — | 1.219 | 65.419 | 216.707 | 215.488 | 0/0/0/0 | 0 |
| 5002 | `regime_0_tabular_multistep_radius` | full_resolution | 5.0 | 215,013 | 40.03% | — | 1.219 | 52.356 | 191.443 | 190.224 | 0/0/0/0 | 0 |
| 5003 | `regime_0_tabular_multistep_radius` | coarse_spql | 5.0 | 218,646 | 39.19% | — | 1.310 | 70.329 | 230.084 | 228.774 | 0/0/0/0 | 0 |
| 5003 | `regime_0_tabular_multistep_radius` | full_resolution | 5.0 | 218,646 | 39.19% | — | 1.310 | 56.137 | 202.892 | 201.582 | 0/0/0/0 | 0 |
| 5000 | `regime_b2_track2b` | coarse_spql | 5.0 | 216,239 | 39.68% | 2.7077 | 0.602 | 53.144 | 184.238 | 183.636 | 0/0/0/0 | 0 |
| 5000 | `regime_b2_track2b` | full_resolution | 5.0 | 216,239 | 39.68% | 2.7532 | 0.602 | 52.927 | 182.850 | 182.247 | 0/0/0/0 | 0 |
| 5001 | `regime_b2_track2b` | coarse_spql | 5.0 | 215,849 | 39.85% | 3.0635 | 0.669 | 63.035 | 208.201 | 207.532 | 0/0/0/0 | 0 |
| 5001 | `regime_b2_track2b` | full_resolution | 5.0 | 215,849 | 39.85% | 3.0991 | 0.669 | 62.411 | 206.463 | 205.794 | 0/0/0/0 | 0 |
| 5002 | `regime_b2_track2b` | coarse_spql | 5.0 | 215,013 | 40.03% | 3.1592 | 0.663 | 63.877 | 216.062 | 215.399 | 0/0/0/0 | 0 |
| 5002 | `regime_b2_track2b` | full_resolution | 5.0 | 215,013 | 40.03% | 3.1982 | 0.663 | 63.911 | 215.094 | 214.430 | 0/0/0/0 | 0 |
| 5003 | `regime_b2_track2b` | coarse_spql | 5.0 | 218,646 | 39.19% | 3.3634 | 0.839 | 66.210 | 226.581 | 225.742 | 0/0/0/0 | 0 |
| 5003 | `regime_b2_track2b` | full_resolution | 5.0 | 218,646 | 39.19% | 3.5233 | 0.839 | 66.438 | 225.768 | 224.929 | 0/0/0/0 | 0 |
| 5000 | `regime_b2_track2b_prefix_50_50` | coarse_spql | 14.0 | 204,371 | 11.03% | 8.0849 | 1.628 | 46.320 | 97.469 | 95.842 | 0/0/0/0 | 0 |
| 5000 | `regime_b2_track2b_prefix_50_50` | full_resolution | 14.0 | 204,371 | 11.03% | 21.6621 | 1.628 | 50.084 | 84.320 | 82.692 | 0/0/0/0 | 0 |
| 5001 | `regime_b2_track2b_prefix_50_50` | coarse_spql | 14.0 | 204,623 | 10.94% | 9.2435 | 1.843 | 55.149 | 123.316 | 121.474 | 0/0/0/0 | 0 |
| 5001 | `regime_b2_track2b_prefix_50_50` | full_resolution | 14.0 | 204,623 | 10.94% | 28.8188 | 1.843 | 61.267 | 103.458 | 101.615 | 0/0/0/0 | 0 |
| 5002 | `regime_b2_track2b_prefix_50_50` | coarse_spql | 14.0 | 203,991 | 11.17% | 10.3845 | 1.716 | 53.737 | 116.767 | 115.051 | 0/0/0/0 | 0 |
| 5002 | `regime_b2_track2b_prefix_50_50` | full_resolution | 14.0 | 203,991 | 11.17% | 26.9811 | 1.716 | 59.259 | 100.472 | 98.756 | 0/0/0/0 | 0 |
| 5003 | `regime_b2_track2b_prefix_50_50` | coarse_spql | 14.0 | 205,024 | 10.77% | 10.0088 | 2.004 | 58.678 | 125.182 | 123.178 | 0/0/0/0 | 0 |
| 5003 | `regime_b2_track2b_prefix_50_50` | full_resolution | 14.0 | 205,024 | 10.77% | 27.7053 | 2.004 | 63.876 | 108.186 | 106.183 | 0/0/0/0 | 0 |

## 5. Attribution and Timing

The known-support comparator matches B1 and Track 2A. The radius-only comparator matches Track 2B. Each matched comparator receives the full `delta=0.05` tabular budget. B2 allocates the same total budget across structural and tabular certificates, in favor of the tabular baseline.

The JSON records tabular Row-KL plus CP with KT costs, structural row, and occupancy-coupled bounds on each deployed policy. Candidate breakdowns and sealed CSR digests identify the source of MAP and row flips. The report uses true-value intervals to check the certificates at zero slack. GoF can reveal misspecification supported by the logged observations. The finite-feature witness is checked after sealing.

`offline_init_ms` measures planner initialization. `lower_bound_ms` measures the shared lower bound. `policy_solve_ms` covers synthesis and upper certification. `single_query_ms` adds the entire lower-bound time. `amortized_query_ms` adds half of it when Full and Coarse share the lower bound. The benchmark's legacy `query_ms` aliases `amortized_query_ms`. The planner API's `query_ms` measures work performed by the call.
