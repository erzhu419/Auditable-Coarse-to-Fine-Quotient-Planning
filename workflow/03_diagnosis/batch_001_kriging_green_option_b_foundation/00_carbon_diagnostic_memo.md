# Quantitative Diagnostic & Mathematical Audit Memo — Option B (Kriging–Green Cross-State Structural Certificates)

> **Author**: `carbon-diag` (Quantitative Diagnostic & Math Auditor, Round 1)
> **Target Package**: `learned_portal_phase3/kriging_green_certificates/`
> **Datasets Audited**:
> - **E1 2D Rotated (`37°`, 9-room + baffles, `grid_n=40`)**: `seeds 2000, 2001` (`240k` Passive & `240k` Active; plus cross-check on `R675` `seeds 4000, 4001`)
> - **E2 3D Curved Cave (`gn=38`, 8 tilted chambers + tunnels)**: `seeds 5000, 5001` (`460k` Passive; **ZERO holdout seeds touched**)
> **Strict Read-Only Verification**: Zero existing `.py` or `.json` files in the repository were modified; scratch scripts and raw JSON ledgers live strictly under `.tmp/option_b_diag/`.

---

## 0. Executive Summary & Critical Guidance for `@carbon-builder` / `@coordinator`

1. **Unobserved-Edge Anatomy (Why Missing Edges Do Not Break Softmax Kriging)**:
   - At `240k` (E1) and `460k` (E2) steps, **`0.00%` of states are unvisited** (`visit_counts == 0` is `0` on `2000, 2001, 5000, 5001`), yet **`16.8%–17.2%` (E1 Passive)** and **`39.3%–39.6%` (E2 3D Passive)** of states have $\ge 1$ missing true edge ($k_{ij} = 0$).
   - **Key Discovery**: **`92.2%–97.7%` (E1 Passive)**, **`100.0%` (E1 Active — zero missing neighbor edges!)**, and **`88.0%–88.1%` (E2 3D Passive)** of all missing true edges are **lazy self-loops $j = i$** (since $P_{\mathrm{true}}(i \mid i) \approx 0.032$ in 3D $\implies (1 - 0.032)^{29} = 38.6\%$). Off-diagonal neighbor transitions are `99.6%–100.0%` observed in 2D and `99.08%` observed in 3D. Because concave multinomial log-likelihood $\ell_T(\theta) = \sum_{i,j} k_{ij} \log p_\theta(j \mid i)$ never divides by $k_{ii}$, $k_{ii} = 0$ causes zero singularity.

2. **Three Mathematical Traps Caught & Solved Before Implementation**:
   - **Trap A — Constant Laziness Inflates Drift RKHS Norm `10x`–`17x`**: True spatial drift fields $(b_1^*, \dots, b_d^*)$ have tiny RKHS norm **`0.35` (E1 2D)** and **`0.30` (E2 3D)**, whereas representing the spatially constant self-loop offset $\log(0.15) = -1.897$ (2D) or $\log(0.20) = -1.609$ (3D) inside a zero-mean spatial kernel inflates $\|\theta^*\|_2$ to **`3.26–5.92`**. Centering on a baseline self-loop weight $w_0(i,i) = e^{-1.75}$ + scalar/low-rank laziness parameter keeps $\|\theta^*\|_2 \le \mathbf{0.55}$ and cuts self-concordance slack by $>3\times$.
   - **Trap B — Raw `L_sym(T + T.T)` Eigenvectors Distort Constant/Smooth Modes Under Home-Base Visit Skew**: On E1 Passive (`visits` in `[4, 4047]`), raw eigenvectors of $L_{\mathrm{sym}}(T + T^\top)$ scale like $\sqrt{n(i)}$ and stall at **`L_inf = 0.155–0.242`** even at $p=128$. Using the **unweighted observed-adjacency Screened-Poisson Laplacian** $\tilde{L}_{\mathrm{obs}} = (D_{\mathrm{obs}} - A_{\mathrm{obs}})/d_{\max}$ where $A_{\mathrm{obs}} = \mathbf{1}_{(T + T^\top)_{\mathrm{off}} > 0}$ (or $D^{-1/2}$-unscaled random-walk modes — **still 100% coordinate-free!**) cuts `L_inf` **`12x`** to **`0.0129–0.0178` (E1)** and **`0.0189–0.0229` (E2)** with $\|q_{\mathrm{true}}\|_{\mathcal{H}_G} \le 0.23$. *(Runtime tip: compute bottom-$p$ eigenpairs via shift-invert `eigsh(L, k=p, sigma=-1e-4, which="LM")` — `0.8s` on `15,604` nodes vs `50s` with `which="SM"`!)*
   - **Trap C — Unbounded Bach Self-Concordance Linear-Regime Blowup & `trace` vs `lambda_max` Loose Projection**: In unbounded $\theta \in \mathbb{R}^{d_\theta}$, a single low-visit boundary state pushes Bach's $\psi_{\mathrm{SC}}$ into its linear tail ($r \propto \kappa_{\mathrm{lev}} \tau_T \approx 220 \implies e^{19}$ overflow in `r_kl_kg`). Restricting MLE & Taylor remainder to the explicit RKHS ball $\|\theta\|_2 \le B_b$ (`psi_SC(2 d_{2,max}) ≈ 0.30`), computing exact $7 \times 7$ row-wise directional variance $\lambda_{\max}(Z_i Z_i^\top)$ instead of `trace` ($3\times$ tighter in 3D), and intersecting `Row-KL(r_i_kg)` with **per-edge softmax lower bounds `p_lo_kg`** drops real-data 3D median KL radius **`25.6x`** (`0.788 -> 0.0308` nats/step)!

3. **Information-Theoretic Scaling of Certificate Width $U - L$ (Honest Expectations)**:
   - Because worst-case step KL $\sup_{D_{\mathrm{KL}}(p_0 \| p) \le r_i} D_{\mathrm{KL}}(\pi \| p) = D_{\mathrm{KL}}(\pi \| p_0) + \sqrt{2 r_i \mathrm{Var}_{p_0}(\pi / p_0)} + O(r_i)$ scales as **$\Theta(\sqrt{r_i})$** over $H \approx 45$–$120$ steps:
     - **`U - L <= 0.15` is mathematically impossible at `240k`/`460k` steps even for a 1-parameter oracle** (requires $r_i \lesssim 6 \times 10^{-7}$ nats/step $\implies T \gtrsim 5 \times 10^8$ steps; even idealized $r_i = 0.0005, \varepsilon_q = 0.0005$ gives mean width `2.08` on E1 and `4.46` on E2, `0/24` at `<= 0.15`).
     - **However, Option B breaks the tabular width & regret wall decisively**: In our verified real-data non-asymptotic prototype (`0` violations across all `72` tasks, $\delta = 0.05$):
       - **E2 3D (`460k`)**: $L: 0.026 \to \mathbf{4.785}$ (`184x`), deployed cost $J: 56.49\text{ (SPQL)} / 40.28\text{ (RowReplan)} \to \mathbf{22.55}$ vs $V^* = 17.42$ (**`-77.6%` regret vs Option A**, beating even uncertified `PlugIn_CE = 32.01`!), certified upper bound $U: 186.78\text{ (SPQL)} / 157.06\text{ (RowReplan)} \to \mathbf{48.44}$ (**`-74.1%`**), width $U - L: 186.75 \to \mathbf{43.65}$!
       - **E1 2D Active (`240k`)**: $L: 0.084 \to \mathbf{5.217}$ (`62x`), $J: 20.31\text{ (SPQL)} / 15.46\text{ (RowReplan)} \to \mathbf{14.12}$ (regret **`1.38`** vs $V^* = 12.74$), $U: 39.50 \to \mathbf{24.98}$, width $U - L: 39.40 \to \mathbf{19.76}$ (`12/24` tasks $\le 15.0$, `16/24` $\le 20.0$).

---

## 1. Diagnostic 1 — Unobserved-Edge & Visit-Count Anatomy

*(Note on E1 seed convention: Briefs specify E1 dev seeds `2000..2003`; frozen R675/Option-A fixed-data ledgers used `4000..4007`. Both use `build_rotated_multiroom_2d_env(seed=sd, grid_n=40, angle_deg=37.0, door_half_width=0.10, add_baffles=True)` and exhibit virtually identical anatomy; both are reported below.)*

### Table 1A: Visit Counts, Missing Edges, & Tabular Confidence Scales ($\delta = 0.05$)

| Dataset / Regime | Seed | $N$ | $|E_{\mathrm{true}}|$ | Logged Visits | `vc == 0` Frac | True Edges $k_{ij}=0$ | States w/ $\ge 1$ Missing Edge | Visits `p10 / med / p90` (`min..max`) | Tabular `r_kl_hi` `med / p90` | Tabular `rho_CP` `med` | Tabular `q_hi - q_lo` `med` |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **E1 240k Passive** | `2000` | 772 | 3,504 | 240,000 | **0.00%** (0) | **3.77%** (132) | **16.84%** (130) | `22.0 / 50.0 / 1118.3` (`4..4047`) | `0.445 / 0.904` | `0.874` | `0.226` |
| **E1 240k Passive** | `2001` | 769 | 3,483 | 240,000 | **0.00%** (0) | **4.05%** (141) | **17.17%** (132) | `20.0 / 52.0 / 1265.0` (`2..3520`) | `0.431 / 0.973` | `0.863` | `0.229` |
| **E1 240k Active** | `2000` | 772 | 3,504 | 218,519* | **0.00%** (0) | **0.40%** (14) | **1.81%** (14) | `62.0 / 142.0 / 777.7` (`13..2693`) | `0.182 / 0.376` | `0.687` | `0.143` |
| **E1 240k Active** | `2001` | 769 | 3,483 | 221,853* | **0.00%** (0) | **0.80%** (28) | **3.64%** (28) | `51.0 / 131.0 / 862.4` (`8..2590`) | `0.196 / 0.438` | `0.694` | `0.148` |
| **E2 460k Passive** | `5000` | 15,604 | 100,108 | 460,000 | **0.00%** (0) | **6.57%** (6,578) | **39.32%** (6,136) | `17.0 / 29.0 / 42.0` (`1..84`) | `0.788 / 1.298` | `0.983` | `0.221` |
| **E2 460k Passive** | `5001` | 15,569 | 99,821 | 460,000 | **0.00%** (0) | **6.58%** (6,569) | **39.55%** (6,158) | `17.0 / 29.0 / 42.0` (`1..80`) | `0.787 / 1.298` | `0.983` | `0.219` |
| *(Cross-ref R675 E1 Pas)* | `4000` | 773 | 3,511 | 240,000 | 0.00% (0) | 4.59% (161) | 20.83% (161) | `18.0 / 41.0 / 1167.6` (`2..4164`) | `0.527 / 1.069` | `0.900` | `0.239` |
| *(Cross-ref R675 E1 Act)* | `4000` | 773 | 3,511 | 214,416* | 0.13% (1) | 2.05% (72) | 7.89% (61) | `29.0 / 155.0 / 629.8` (`0..2427`) | `0.169 / 0.714` | `0.649` | `0.149` |

*\*In `collect_portal_directed_active_trajectories`, controlled navigation steps (`u_t != 0`) spend step budget without logging biased counts into `visit_counts`, keeping empirical counts 100% martingale-unbiased.*

### Table 1B: Self-Loop ($j = i$) vs. Neighbor ($j \neq i$) Breakdown of Missing True Edges

| Dataset / Regime | Seed | Missing Self-Loops $k_{ii}=0$ | Missing Neighbor Edges $k_{ij}=0\ (j\neq i)$ | **Share of All Missing Edges That Are Self-Loops** | States Missing $\ge 1$ Neighbor Edge | Mean / p90 Missing True Mass per State |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| **E1 240k Passive** | `2000` | `129 / 772` (16.71%) | **`3 / 2,732` (0.11%)** | **97.73%** | **0.39%** | `0.0087 / 0.0361` |
| **E1 240k Passive** | `2001` | `130 / 769` (16.91%) | **`11 / 2,714` (0.41%)** | **92.20%** | **1.04%** | `0.0111 / 0.0361` |
| **E1 240k Active** | `2000` | `14 / 772` (1.81%) | **`0 / 2,732` (0.00%)** | **100.00%** | **0.00%** | `0.0010 / 0.0000` |
| **E1 240k Active** | `2001` | `28 / 769` (3.64%) | **`0 / 2,714` (0.00%)** | **100.00%** | **0.00%** | `0.0015 / 0.0000` |
| **E2 460k Passive** | `5000` | `5,798 / 15,604` (37.16%) | **`780 / 84,504` (0.92%)** | **88.14%** | **4.66%** | `0.0228 / 0.0475` |
| **E2 460k Passive** | `5001` | `5,780 / 15,569` (37.13%) | **`789 / 84,252` (0.94%)** | **87.99%** | **4.84%** | `0.0231 / 0.0476` |

---

## 2. Diagnostic 2 — True Field Smoothness, RKHS Norms, & Approximation Residuals

### 2.1 Exact Ground-Truth Smooth Structure in `spql_core.py`
- **E1 2D (`h_med = 2/39 = 0.051282`)**:
  - $q_{\mathrm{true}}(x) = 0.06 + 0.24 e^{-\|x-c_1\|^2 / 0.14} + 0.20 e^{-\|x-c_2\|^2 / 0.12} \in [0.060, 0.448]$ (`clip(0.05, 0.55)` never activates; $C^\infty$ analytic!). **Note**: $0.12 = 2\sigma_2^2 \implies \sigma_2 = 0.2449$, so Gaussian RBF $k_{\mathrm{RBF}}(\ell)$ requires $\ell < \sqrt{2}\sigma_2 = \mathbf{0.3464}$ to avoid RKHS norm blowup, whereas Matérn-3/2 and Matérn-5/2 remain $O(1)$-norm for any $\ell \in [0.30, 0.55]$.
  - $\log \frac{P_{\mathrm{true}}(j \mid i)}{P_{\mathrm{true}}(i \mid i)} = -\log(0.15) + 0.38\, b_{\mathrm{vec}}(x_i)^\top \frac{x_j - x_i}{h_{\mathrm{med}}}$ ($j \neq i$), with $0.38\, b_{\mathrm{vec}}(x) = [0.38(\pm 0.28 x_2 + 0.10\cos 3x_1),\; 0.38(\mp 0.28 x_1 + 0.10\sin 3x_2)]$.
- **E2 3D (`h_med = 2/37 = 0.054054`)**:
  - $q_{\mathrm{true}}(x) = 0.035 + 0.16 e^{-\|x - c_{\mathrm{hz}}\|^2 / 0.25} \in [0.035, 0.195]$ ($\sqrt{2}\sigma = \mathbf{0.50}$, $C^\infty$ analytic!).
  - $\log \frac{P_{\mathrm{true}}(j \mid i)}{P_{\mathrm{true}}(i \mid i)} = -\log(0.20) + [0.0576 x_2,\; -0.0576 x_1,\; 0.032 \sin(2 x_1)] \cdot \frac{x_j - x_i}{h_{\mathrm{med}}}$.

### 2.2 Spatial Nyström Kriging Basis (`p in {16, 32, 64, 128}`, Farthest-Point Landmarks on `coords`)

Using unit-diagonal constant-augmented kernels $k(x, x') = \frac{c_0^2 + k_0(\|x-x'\|_2 / \ell)}{1 + c_0^2}$ ($c_0^2 = 0.25$, so $k(x,x) = 1$ and $\|\psi(x_i)\|_2 \le 1$):

#### Table 2A: Exact Full-RKHS Norms $\|q_{\mathrm{true}}\|_{\mathcal{H}}$ and $\|b_{\mathrm{true}}\|_{\mathcal{H}}$

| Kernel Config | E1 `2000` $\|q_{\mathrm{true}}\|_{\mathcal{H}}$ | E1 `2001` $\|q_{\mathrm{true}}\|_{\mathcal{H}}$ | E1 $\|b_{\mathrm{drift}}\|_{\mathcal{H}}$ *(2D spatial only)* | E1 $\|\theta_{\mathrm{full}}\|_{\mathcal{H}}$ *(w/ uncentered $\log 0.15$)* | E2 `5000` $\|q_{\mathrm{true}}\|_{\mathcal{H}}$ | E2 `5001` $\|q_{\mathrm{true}}\|_{\mathcal{H}}$ | E2 $\|b_{\mathrm{drift}}\|_{\mathcal{H}}$ *(3D spatial only)* | E2 $\|\theta_{\mathrm{full}}\|_{\mathcal{H}}$ *(w/ uncentered $\log 0.20$)* |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **`matern32_c0` ($\ell=0.45, c_0^2=0.25$)** | **0.458** | **0.531** | **0.346** | 3.263 | **0.204** | **0.211** | **0.299** | 3.176 |
| `matern32_pure` ($\ell=0.45, c_0^2=0.0$) | 0.436 | 0.498 | 0.309 | 4.515 *(14.6x)* | 0.222 | 0.227 | 0.268 | 5.923 *(22.1x)* |
| **`matern52_c0` ($\ell=0.45, c_0^2=0.25$)** | **0.474** | **0.556** | **0.365** | 3.305 | **0.204** | **0.207** | **0.316** | 3.212 |
| **`rbf_ell028_c0` ($\ell=0.28, c_0^2=0.25$)** | **0.414** | **0.461** | **0.562** | 3.823 | **0.213** | **0.213** | **0.590** | 3.533 |
| `rbf_ell040_c0` ($\ell=0.40, c_0^2=0.25$) | 3.974 *(blowup)* | 3.444 *(blowup)* | 0.559 | 3.671 | **0.206** | **0.206** | **0.519** | 3.444 |

#### Table 2B: Spatial Nyström Approximation Errors across $p \in \{16, 32, 64, 128\}$

| Environment & Kernel | $p$ | `q_true` $L_\infty$ (`eps_trunc_q`) | `q_true` RMSE | Subspace $\|w_q\|_2$ | Log-Odds $L_\infty$ (`eps_logit_P`) | Log-Odds RMSE | Max Row KL $D_{\mathrm{KL}}(P^*_i \| p_{\theta^*, i})$ (`eps_mis_P`) | Max Nyström Tail $\sqrt{1-\|\psi(x)\|_2^2}$ |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **E1 2D (`2000` / `2001`)** `matern32_c0` ($\ell=0.45$) | 16 | `0.0402 / 0.0999` | `0.0124 / 0.0276` | `0.465 / 0.530` | `0.0648 / 0.0594` | `0.0125 / 0.0123` | `1.55e-4 / 1.48e-4` | `0.557` |
| | 32 | `0.0140 / 0.0072` | `0.0034 / 0.0015` | `0.463 / 0.537` | `0.0440 / 0.0388` | `0.0084 / 0.0084` | `6.99e-5 / 5.06e-5` | `0.352` |
| | **64** | **`0.00161 / 0.00304`** | **`0.00034 / 0.00054`** | `0.459 / 0.533` | **`0.0255 / 0.0241`** | `0.0040 / 0.0040` | **`1.95e-5 / 2.15e-5`** | `0.259` |
| | **128** | **`0.00085 / 0.00101`** | **`0.00010 / 0.00012`** | `0.458 / 0.531` | **`0.0169 / 0.0153`** | `0.0018 / 0.0018` | **`9.32e-6 / 1.42e-5`** | `0.166` |
| **E1 2D (`2000` / `2001`)** `rbf_ell028_c0` ($\ell=0.28$) | 32 | `0.0077 / 0.0060` | `0.0023 / 0.0012` | `0.409 / 0.455` | `0.0545 / 0.0519` | `0.0107 / 0.0107` | `1.09e-4 / 8.37e-5` | `0.324` |
| | **64** | **`0.00023 / 0.00031`** | **`0.00005 / 0.00005`** | `0.413 / 0.460` | **`0.0096 / 0.0087`** | `0.0015 / 0.0015` | **`3.24e-6 / 4.62e-6`** | `0.124` |
| | **128** | **`7.5e-6 / 6.8e-6`** | **`1.1e-6 / 1.1e-6`** | `0.414 / 0.461` | **`0.00044 / 0.00054`** | `0.00005 / 0.00006` | **`1.90e-8 / 3.36e-8`** | `0.018` |
| **E2 3D (`5000` / `5001`)** `matern32_c0` ($\ell=0.45$) | 16 | `0.0533 / 0.0322` | `0.0062 / 0.0048` | `0.144 / 0.207` | `0.1469 / 0.1533` | `0.0374 / 0.0348` | `6.71e-4 / 5.97e-4` | `0.843` |
| | 32 | `0.0464 / 0.0271` | `0.0052 / 0.0038` | `0.164 / 0.215` | `0.1004 / 0.0997` | `0.0220 / 0.0214` | `2.72e-4 / 2.75e-4` | `0.725` |
| | **64** | **`0.0149 / 0.0130`** | **`0.0021 / 0.0012`** | `0.182 / 0.217` | **`0.0759 / 0.0693`** | `0.0143 / 0.0128` | **`1.48e-4 / 1.60e-4`** | `0.593` |
| | **128** | **`0.0086 / 0.0060`** | **`0.00085 / 0.00053`** | `0.193 / 0.212` | **`0.0302 / 0.0331`** | `0.0056 / 0.0058` | **`2.94e-5 / 3.68e-5`** | `0.437` |
| **E2 3D (`5000` / `5001`)** `rbf_ell040_c0` ($\ell=0.40$) | 32 | `0.0365 / 0.0229` | `0.0044 / 0.0033` | `0.153 / 0.185` | `0.1013 / 0.1095` | `0.0243 / 0.0239` | `3.02e-4 / 3.34e-4` | `0.676` |
| | **64** | **`0.0110 / 0.0053`** | **`0.0015 / 0.00069`** | `0.174 / 0.199` | **`0.0720 / 0.0569`** | `0.0151 / 0.0113` | **`1.24e-4 / 1.27e-4`** | `0.453` |
| | **128** | **`0.0029 / 0.0011`** | **`0.00031 / 0.00017`** | `0.195 / 0.204` | **`0.0167 / 0.0162`** | `0.0032 / 0.0031` | **`8.55e-6 / 8.58e-6`** | `0.190` |

> **Realistic Scale Recommendations for `@carbon-builder`**:
> - **Cost RKHS bound $B_q$**: True $\|q_{\mathrm{true}}\|_{\mathcal{H}} \in [0.20, 0.56]$. Setting **`B_q = 1.0`** (or `0.8`) gives $>1.8\times$–$4.8\times$ safety margin on both 2D and 3D!
> - **Cost truncation $\varepsilon_{\mathrm{trunc}, q}$**: Use $p_q = 64$ on 2D (`eps_trunc_q = 0.003` for Matérn-3/2, `0.0005` for RBF $\ell=0.28$) and $p_q = 64..128$ on 3D (`eps_trunc_q = 0.006–0.015` for Matérn-3/2, `0.003` for RBF $\ell=0.40$). Furthermore, for any $f \in \mathcal{H}_K$ with $\|f\|_{\mathcal{H}_K} \le B_q$, **exact Nyström Cauchy-Schwarz** gives an observable pointwise bound $\varepsilon_{\mathrm{trunc}, q}(x_i) \le B_q \sqrt{k(x_i,x_i) - \|\psi(x_i)\|_2^2}$!
> - **Drift RKHS bound $B_b$**: Center self-loop logits on $w_0(i, i) = e^{-1.75}$ (or put an unpenalized/wide-prior scalar on $\mathbf{1}_{j=i}$) so $\|\theta^*\|_2 \approx 0.35$–$0.55$, allowing **`B_b = 1.0`** (or `3.8` if uncentered with $c_0^2 = 0.25$). Use compact $p_b = 16..32$ so $d_\theta = d p_b + 1 \in [33, 97]$, keeping $\frac{1}{2}\log\det(I + \Sigma_0 H_{\mathrm{ub}})$ small!

### 2.3 Coordinate-Free Graph-Green Eigenbasis (`Regime B1`, ZERO Coordinates!)

Let $W_{\mathrm{off}} = \frac{1}{2}(T + T^\top) - \mathrm{diag}(T)$ and $A_{\mathrm{obs}} = \mathbf{1}_{W_{\mathrm{off}} > 0}$ (both computed strictly from `trans_counts` with **ZERO coordinates**). With $L^2(1/N)$-normalized eigenvectors $\frac{1}{N} U^\top U = I$ and Screened-Poisson weights $g_k = (1 + \lambda_k / \kappa^2)^{-s}$ ($\kappa = 0.15, s = 2$):

#### Table 2C: Coordinate-Free Graph-Green Approximation of `q_true` (`G1` Unweighted Observed Laplacian vs. `G2a` Raw Flux `L_sym`)

| Dataset (`Seed`) | Operator | Full Green Norm $\|q^*\|_{\mathcal{H}_G}$ | $p=16$ `L_inf / RMSE` | $p=32$ `L_inf / RMSE` | $p=64$ `L_inf / RMSE` | $p=128$ `L_inf / RMSE` (`p95`) |
| :--- | :--- | :---: | :---: | :---: | :---: | :---: |
| **E1 Passive (`2000`)** | **`G1` `(D_obs - A_obs)/d_max`** | **0.203** | `0.1186 / 0.0239` | `0.0708 / 0.0112` | **`0.0313 / 0.0046`** | **`0.0129 / 0.0023`** (`0.0052`) |
| | `G2a` Raw Flux `L_sym(T+T.T)` | 1.034 | `0.2078 / 0.0351` | `0.2012 / 0.0263` | `0.1948 / 0.0210` | `0.1550 / 0.0186` *(stalled!)* |
| **E1 Passive (`2001`)** | **`G1` `(D_obs - A_obs)/d_max`** | **0.224** | `0.1169 / 0.0257` | `0.0727 / 0.0139` | **`0.0288 / 0.0050`** | **`0.0178 / 0.0031`** (`0.0068`) |
| | `G2a` Raw Flux `L_sym(T+T.T)` | 1.327 | `0.2962 / 0.0444` | `0.2901 / 0.0401` | `0.2682 / 0.0314` | `0.2419 / 0.0250` *(stalled!)* |
| **E2 3D (`5000`)** | **`G1` `(D_obs - A_obs)/d_max`** | **0.059** | `0.0782 / 0.0112` | `0.0509 / 0.0075` | **`0.0333 / 0.0047`** | **`0.0229 / 0.0022`** (`0.0043`) |
| | `G2a` Raw Flux `L_sym(T+T.T)` | 0.312 | `0.1071 / 0.0145` | `0.0863 / 0.0111` | `0.0788 / 0.0098` | `0.0775 / 0.0086` *(stalled!)* |
| **E2 3D (`5001`)** | **`G1` `(D_obs - A_obs)/d_max`** | **0.065** | `0.0592 / 0.0118` | `0.0323 / 0.0054` | **`0.0348 / 0.0043`** | **`0.0189 / 0.0023`** (`0.0051`) |
| | `G2a` Raw Flux `L_sym(T+T.T)` | 0.336 | `0.1225 / 0.0178` | `0.1015 / 0.0104` | `0.0933 / 0.0098` | `0.0895 / 0.0092` *(stalled!)* |

---

## 3. Diagnostic 3 — Lower-Bound Attribution, Idealized Small-Radius Sweep, & Real-Data Prototype

### 3.1 Lower-Bound & Upper-Bound Gap Attribution (24 Tasks Each on E1 `2000` & E2 `5000`, `0` Violations)

*Note on Track 2A vs Track 2B local support*: Because obstacles in E1 and E2 are vertex-carved on a regular grid, the Euclidean ball $\|x_j - x_i\|_2 \le 1.05 h_{\mathrm{med}}$ coincides **100% identically** with collision-free true support $\mathcal{N}_{\mathrm{true}}(i)$ (`S_2A == S_2B_r105 == True`). Even if a conservative diagonal-inclusive step radius $r_{\max} = 1.50 h_{\mathrm{med}}$ is declared (`nnz` grows `3,504 -> 6,076` in 2D and `100,108 -> 252,616` in 3D, adding cross-wall diagonal candidates), the multi-step non-teleporting lower bound retains `91%–95%` (2D) and `74%` (3D) of Track 2A's value!

#### Table 3A: Exact Mean Lower Bounds ($L \le V^*$), Deployed Costs ($J \ge V^*$), & Certified Upper Bounds ($U \ge J$) across 24 Tasks

| Metric / Bound Variant | **E1 `2000` Passive (`240k`)** | **E1 `2000` Active (`240k`)** | **E2 `5000` 3D Cave (`460k`)** | Mechanistic Attribution |
| :--- | :---: | :---: | :---: | :--- |
| **True Optimal Value $V^*$** | **12.742** | **12.742** | **17.425** | Exact ground-truth Cole–Hopf value |
| **Lower 1**: Frozen `L_CP` *(teleporting)* | `0.068` | `0.084` | `0.026` | Teleports `rho_CP` (`0.69–0.98`) to $G$ in 1 step |
| **Lower 2**: Same-event 1-step `L` | `0.075` | `0.098` | `0.026` | 1-step lookahead collapses multi-hop distance |
| **Lower 3**: Multi-step `CP + KT-Cost` *(local)* | `1.691` *(24.9x)* | `2.192` *(26.1x)* | `0.861` *(33.7x)* | Purely removing teleportation (`P_lo` + local step) |
| **Lower 4**: Multi-step `Row-KL ∩ CP` (**Track 2B** $1.5h$) | `2.150` *(31.7x)* | `3.146` *(37.5x)* | `0.804` *(31.5x)* | Tabular coupled KL + diagonal-inclusive radius |
| **Lower 5**: Multi-step `Row-KL ∩ CP` (**Track 2A** / $1.05h$) | **`2.363` *(34.9x)*** | **`3.292` *(39.2x)*** | **`1.085` *(42.5x)*** | Best achievable **pure tabular** lower bound |
| *Diagnostic*: Multi-step `Row-KL ∩ CP` w/ True $q^*$ | `4.100` | `5.009` | `2.145` | Shows **~80–88%** of remaining $V^* - L_{\mathrm{tab}}$ is **transition KL**! |
| **Lower 6**: **Real-Data Option B (`CleanKG`, $\delta=0.05$)** | **`3.686` *(54.4x)*** | **`5.217` *(62.1x)*** | **`4.785` *(187x)*** | Cross-state Ville + Abbasi-Yadkori (`0` violations!) |
| --- | :---: | :---: | :---: | :--- |
| **Deployed $J$**: `PlugIn_CE` *(uncertified)* | `14.741` | `13.405` | `32.012` | Unregularized empirical plug-in |
| **Deployed $J$**: `Coarse_SPQL` *(Frozen)* | `22.907` | `20.306` | `56.490` | Coordinatewise CP M-matrix policy |
| **Deployed $J$**: `Option A Row_replan` *(Tabular)* | `17.945` | `15.459` | `40.278` | 2-round tabular `Row-KL ∩ CP` robust policy |
| **Deployed $J$**: **Real-Data Option B (`CleanKG`)** | **`15.719`** | **`14.122`** | **`22.548`** | **Regret `5.12` on 3D (`-77.6%` vs Option A, beats CE!)** |
| --- | :---: | :---: | :---: | :--- |
| **Upper $U$**: `Coarse_SPQL` *(eval w/ `Row-KL ∩ CP`)* | `58.117` | `39.496` | `186.776` | Tabular certificate on SPQL policy |
| **Upper $U$**: `Option A Row_replan` | `53.406` | `36.129` | `157.056` | Best tabular single-policy upper bound |
| *Diagnostic*: `Row_replan` w/ True $q^*$ | `49.646` | `33.571` | `148.324` | Shows **`90%–93%`** of $U_{\mathrm{tab}} - J$ is **transition KL** (`-3.8` / `-8.7` from cost)! |
| **Upper $U$**: **Real-Data Option B (`CleanKG`, Higham)** | **`32.677`** | **`24.978`** | **`48.435`** | **`-69.2%` vs `Row_replan` (`-74.1%` vs `SPQL`) on 3D!** |
| **Total Width $U - L$**: Tabular `Row_replan` (1-step) | `53.331` | `36.031` | `157.030` | Option A baseline same-event width |
| **Total Width $U - L$**: **Real-Data Option B (`CleanKG`)** | **`28.991`** | **`19.761`** | **`43.651`** | **`0` violations across all 72 task checks!** |

### 3.2 Idealized Small-Radius Sensitivity Sweep (`r_i in {0.0005 .. 0.05}` + Small `eps_q`, 24 Tasks Each)

#### Table 3B: Mathematically Achievable Widths $U - L$ and Pass Rates (`<= 0.15`, `<= 1.0`, `<= 5.0`, `<= 10.0`)

| Domain | Row-KL $r_i$ | Cost $\varepsilon_q$ | Mean $L$ | True $V^*$ | Mean $J$ | Mean $U$ | **Mean Width $U - L$** *(Median)* | Pass `<= 0.15` | Pass `<= 1.0` | Pass `<= 5.0` | Pass `<= 10.0` |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **E1 `2000` (2D)** | `0.0005` | `0.0005` | 11.557 | 12.742 | 12.748 | 13.641 | **2.084** *(1.514)* | `0 / 24` | `3 / 24` | **`22 / 24`** | **`24 / 24`** |
| | `0.0010` | `0.0010` | 11.235 | 12.742 | 12.755 | 14.045 | **2.810** *(2.168)* | `0 / 24` | `1 / 24` | **`20 / 24`** | **`24 / 24`** |
| | **`0.0020`** | **`0.0020`** | 10.849 | 12.742 | 12.769 | 14.647 | **3.798** *(3.127)* | `0 / 24` | `0 / 24` | **`18 / 24`** | **`24 / 24`** |
| | **`0.0050`** | **`0.0020`** | 10.136 | 12.742 | 12.807 | 15.776 | **5.640** *(4.822)* | `0 / 24` | `0 / 24` | **`13 / 24`** | **`22 / 24`** |
| | **`0.0050`** | **`0.0050`** | 9.990 | 12.742 | 12.820 | 15.942 | **5.952** *(5.133)* | `0 / 24` | `0 / 24` | **`11 / 24`** | **`20 / 24`** |
| | **`0.0100`** | **`0.0050`** | 9.176 | 12.742 | 12.890 | 17.284 | **8.108** *(7.035)* | `0 / 24` | `0 / 24` | `4 / 24` | **`18 / 24`** |
| | **`0.0200`** | **`0.0050`** | 8.166 | 12.742 | 13.058 | 19.316 | **11.150** *(9.730)* | `0 / 24` | `0 / 24` | `2 / 24` | **`13 / 24`** |
| | **`0.0500`** | **`0.0100`** | 6.300 | 12.742 | 13.986 | 24.181 | **17.881** *(15.780)* | `0 / 24` | `0 / 24` | `0 / 24` | `3 / 24` |
| --- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **E2 `5000` (3D)** | `0.0005` | `0.0005` | 14.792 | 17.425 | 17.435 | 19.257 | **4.465** *(3.253)* | `0 / 24` | `0 / 24` | **`16 / 24`** | **`23 / 24`** |
| | `0.0010` | `0.0010` | 14.291 | 17.425 | 17.448 | 20.096 | **5.805** *(4.656)* | `0 / 24` | `0 / 24` | **`14 / 24`** | **`21 / 24`** |
| | **`0.0020`** | **`0.0020`** | 13.527 | 17.425 | 17.479 | 21.359 | **7.831** *(6.712)* | `0 / 24` | `0 / 24` | `4 / 24` | **`19 / 24`** |
| | **`0.0050`** | **`0.0020`** | 12.324 | 17.425 | 17.561 | 23.710 | **11.385** *(10.268)* | `0 / 24` | `0 / 24` | `0 / 24` | **`11 / 24`** |
| | **`0.0050`** | **`0.0050`** | 11.911 | 17.425 | 17.600 | 24.101 | **12.190** *(11.031)* | `0 / 24` | `0 / 24` | `0 / 24` | **`11 / 24`** |
| | **`0.0100`** | **`0.0050`** | 10.514 | 17.425 | 17.797 | 26.923 | **16.409** *(14.993)* | `0 / 24` | `0 / 24` | `0 / 24` | `2 / 24` |
| | **`0.0200`** | **`0.0050`** | 8.800 | 17.425 | 18.565 | 31.351 | **22.551** *(20.639)* | `0 / 24` | `0 / 24` | `0 / 24` | `0 / 24` |
| | **`0.0500`** | **`0.0100`** | 5.767 | 17.425 | 26.517 | 46.779 | **41.012** *(37.060)* | `0 / 24` | `0 / 24` | `0 / 24` | `0 / 24` |

---

## 4. Exact Verified Mathematical Blueprint for `@carbon-builder`

1. **Exact Global PSD Curvature Upper Bound $H_{\mathrm{ub}} \succeq -\nabla^2 \ell_T(\theta)$ (Zero-Gap Gaussian Mixture Integral)**:
   - Because $\widehat{\Delta x}_{ii} = 0$ and $\mathbf{1}_{j=i} = 0$ for $j \neq i$, the drift block $\widehat{\Delta x}_{ij} \otimes \psi(x_i)$ and laziness block $\mathbf{1}_{j=i} \psi_{\mathrm{self}}(x_i)$ have **identically zero outer-product cross-terms** in $\mathbb{E}_p[\phi_{i,\cdot} \phi_{i,\cdot}^\top]$!
   - By $\mathrm{Cov}_p(\phi_{i,\cdot}) \preceq \mathbb{E}_p[\phi_{i,\cdot} \phi_{i,\cdot}^\top]$ and $\sum_{j \neq i} p_j \widehat{\Delta x}_{ij} \widehat{\Delta x}_{ij}^\top \preceq R_i^2 I_d$ ($R_i^2 := \max_{j \in \mathcal{S}_i \setminus \{i\}} \|\widehat{\Delta x}_{ij}\|_2^2 = 1.0$ on grids):
     $$-\nabla^2 \ell_T(\theta) \preceq \mathrm{blkdiag}\!\left(I_d \otimes \sum_{i=1}^N n(i) R_i^2 \psi(x_i)\psi(x_i)^\top,\; \sum_{i=1}^N n(i) \psi_{\mathrm{self}}(x_i)\psi_{\mathrm{self}}(x_i)^\top\right) =: H_{\mathrm{ub}}.$$
   - Using quadratic lower bound $\ell_T(\theta) \ge \ell_T(\hat{\theta}) + g_{\hat{\theta}}^\top(\theta - \hat{\theta}) - \frac{1}{2}(\theta - \hat{\theta})^\top H_{\mathrm{ub}}(\theta - \hat{\theta})$ inside $\log \int \mathcal{N}(0, \Sigma_0) e^{\ell_T(\theta)} d\theta$ gives an **exact analytical Ville supermartingale threshold** $\tau_T(\delta_b)$ valid under arbitrary adaptive stopping.

2. **Tight Row-Confidence Projection Without Linear-Regime Blowup**:
   - Constrain $\hat{\theta}$ to $\|\hat{\theta}\|_2 \le B_b$; then $\|\theta^* - \hat{\theta}\|_2 \le 2 B_b \implies \max_{j,k} |(\phi_{ij} - \phi_{ik})^\top (\theta^* - \hat{\theta})| \le c_{\mathrm{ball}} := 4 B_b$, so along $[\hat{\theta}, \theta^*]$ multinomial self-concordance gives $F_T(\theta^*) - F_T(\hat{\theta}) - \nabla F_T(\hat{\theta})^\top d \ge d^\top (\psi_{\mathrm{SC}}(c_{\mathrm{ball}}) H(\hat{\theta}) + \frac{\lambda_b}{2} I) d$ with $\psi_{\mathrm{SC}}(c) = (e^{-c} + c - 1)/c^2 \approx 0.30$.
   - For each row $i$, compute **exact directional variance** $\lambda_{\max}(Z_i Z_i^\top)$ on the tiny $|\mathcal{S}_i| \times |\mathcal{S}_i|$ ($5 \times 5$ or $7 \times 7$) Gram matrix $Z_i = \mathrm{diag}(\sqrt{p_{\hat{\theta}}(\cdot \mid i)}) \Phi_{\mathrm{cent}, i} M^{-1/2}$ ($3\times$ tighter than $\mathrm{tr}(M^{-1}\mathrm{Cov}_i)$ in 3D!) + Bennett CGF bound for `r_i_kg`, **AND** per-edge softmax lower bounds $p_{\mathrm{lo}, \mathrm{KG}}(j \mid i) = \frac{e^{\hat{\eta}_{ij} - \Delta_{ij}}}{e^{\hat{\eta}_{ij} - \Delta_{ij}} + \sum_{k \neq j} e^{\hat{\eta}_{ik} + \Delta_{ik}}}$ (preventing rare-edge KL dumping!).

3. **Misspecification Bias in Kriging Ridge Cost Band (`Abbasi-Yadkori`)**:
   - Do not add $\varepsilon_{\mathrm{trunc}, q}$ only once! Under $|q^*(x_i) - \psi(x_i)^\top w^*| \le \varepsilon_{\mathrm{trunc}, q}$, ridge projection adds bias $|\psi(x_i)^\top V_T^{-1} \Psi^\top \mathrm{diag}(n) \delta_{\mathrm{trunc}}| \le \varepsilon_{\mathrm{trunc}, q} \min\!\big(\sqrt{T}\|\psi(x_i)\|_{V_T^{-1}},\; \sum_j n_j |\psi(x_i)^\top V_T^{-1} \psi(x_j)|\big)$, so total half-width is $\beta_{q,T}(\delta_q)\|\psi(x_i)\|_{V_T^{-1}} + \varepsilon_{\mathrm{trunc}, q}(1 + \text{bias\_amp}_i)$. Using $p_q = 64..128$ (`eps_trunc_q <= 0.003`) keeps this bias term $< 0.015$.

4. **Fast Multi-Step Optimistic Lower Bound Solver (`Adversarial Policy Iteration`)**:
   - Pure Picard iteration on $z = \mathcal{T}_{\mathrm{opt}}(z)$ requires $\sim 1{,}000$ iterations ($e^{-q_{\min}/\lambda} \approx 0.975$). Solving the linear M-matrix $(I - \mathrm{diag}(\gamma_{\mathrm{hi}}) P_{\mathrm{adv}}^{(k)})_{X_G, X_G} z_{X_G} = (\mathrm{diag}(\gamma_{\mathrm{hi}}) P_{\mathrm{adv}}^{(k)})_{X_G, G} \mathbf{1}$ via `spsolve` converges in **`6` iterations** (`150x` faster), after which **one weak-dual + Higham outward supersolution pass** certifies $L \le V^*$ with zero approximations!
