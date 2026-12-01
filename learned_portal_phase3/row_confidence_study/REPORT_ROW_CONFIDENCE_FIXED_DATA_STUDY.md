# Fixed-Data, Fixed-Policy Row-Wise Confidence Set Tightening & Runtime Study

> **Scope & Provenance**: Executes the next-step confidence-model experiment recommended in [`../../GREEN_PLANNING_REVIEW.md`](../../GREEN_PLANNING_REVIEW.md) (*"在相同数据、相同策略上比较不同置信集能把上界降多少，以及计算它要花多少时间"*).  
> **Non-Destructive Isolation**: Implemented inside `learned_portal_phase3/row_confidence_study/` with output written to [`../../retained_evidence/green_row_confidence_20261128/row_confidence_fixed_data_results.json`](../../retained_evidence/green_row_confidence_20261128/row_confidence_fixed_data_results.json) (`SHA-256: 3422d5da...`). Preserves `green_response/*.py` (`271ac8df...`), `quotient_phase2/*.py` (`e6ea565b...`), top-level `learned_portal_phase3/*.py` (`ea0a3010...`), all 47 frozen archives (`388f57c5...`), and `r7a_reproduction.json` (`e83bba45...`) **100% byte-identical**.

---

## Audit and replay scope

The table below records the historical output with SHA-256 `3422d5daec702577e5a8253f559f171cd453b1d36f568df0eca6723f399ea13e`. Its E1 active collector used seed `map_seed + 240000`. The frozen R675 protocol used `map_seed + 240000 + 17`. A separate full active replay matched all 128 archived policy hashes and deployed costs. On that stream, mean J is 22.080 and the hybrid with KT costs lowers mean U from 46.933 to 42.174 (10.14%). Its excess U−J falls 19.15%. The current driver checks every archived task and deployed cost, verifies every available policy digest, and records the local source hashes. Regular replays go into fresh run directories.

The 1,088 policy records cover 320 distinct tasks on 16 maps. Each statistical model has its own failure allocation on a single dataset. The frozen coordinatewise lower bound paired with an alternative upper is a descriptive width. Current replays also write a lower bound from the same confidence event as each of the three outward-solve upper bounds. The oracle cost and observed-support columns are diagnostics. The numerical guards in the archived implementation had edge cases documented in the independent review. The original table reports empirical coverage on this panel.

After the numerical repairs, the full matched active replay gave mean U 42.1744768675, compared with pre-repair 42.1744768674 and CP 46.9325111559. All 128 policies retained their archived digest. All 128 hybrid upper bounds tightened against CP and all 128 intervals satisfied L ≤ V* ≤ J ≤ U. The mean same-event lower was 0.104555 and no width met 0.18. The maximum per-policy upper change due to the numerical repairs was 1.63 × 10⁻¹⁰. [Full active repair replay](../../retained_evidence/green_row_replan_active_20261128/verification.json)

## 1. Mathematical Models Evaluated (Identical Total Budget $\delta = 0.05$)

All models allocate total failure probability $\delta = 0.05 = \delta_{\mathrm{trans}} + \delta_{\mathrm{cost}}$ (`0.025 + 0.025`) simultaneously across all $N$ states and all visit counts $m = n(i) \ge 1$ under predictable adaptive exploration:

1. **`Coord_CP_Surrogate` (Baseline)**: Time-uniform peeled per-edge Clopper–Pearson ($\alpha_{\mathrm{edge}} = \frac{\delta}{2 N d_{\max} m(m+1)}$, $d_{\max}=8$) + peeled Hoeffding $q_{\mathrm{hi}}$, evaluated on the sub-Markov surrogate (`Proposition 5`).
2. **`Coord_CP_ObsSimplex_Diag` (R7A Diagnostic)**: Same Clopper–Pearson lower bounds + row-stochastic simplex normalization assuming `known_observed_support=True` (Bauer vertex evaluator).
3. **`Row_KL_KT_dmax8` / `Row_KL_Laplace_dmax8` (Coupled Row-KL Martingales)**: Symmetric Dirichlet($\alpha_0$) ($\alpha_0 = 1/2$ Krichevsky–Trofimov; $\alpha_0 = 1$ Laplace) mixture likelihood ratio over the true outgoing support $\mathcal{S}^*_i$ ($|\mathcal{S}^*_i| \le d_{\max} = 8$). Unobserved true edges ($k_{ir} = 0$) contribute $\Gamma(\alpha_0)/(\Gamma(\alpha_0)(p^*_{ir})^0) = 1$ identically, so Ville's maximal inequality yields an unconditional empirical-KL ball on observed transitions $\mathcal{O}_i = \{j : k_{ij} \ge 1\}$ **without** `known_observed_support` and **without** $m(m+1)$ peeling or $d_{\max}$ union-bound factors:
   $$\sum_{j \in \mathcal{O}_i} \hat{p}_{ij}\log\frac{\hat{p}_{ij}}{p^*_{ij}} \;\le\; r_i^{\mathrm{Dir}(\alpha_0)}(m; d_{\max}), \qquad \sum_{j \in \mathcal{O}_i} p^*_{ij} \;\le\; 1.$$
   Worst-case step KL $\sup_{p \in \mathcal{B}_i^{\mathrm{KL}}(r_i)} D_{\mathrm{KL}}(\pi_i \,\|\, p)$ collapses via convex Lagrangian duality to a 1D subtraction-free scalar minimization over $\alpha > \max_{j\in\mathcal{O}_i}(\pi_{ij}/\hat{p}_{ij})$:
   $$G_i(\alpha) = D_{\mathrm{KL}}(\pi_i \,\|\, \hat{p}_i) + \alpha r_i + (\alpha - 1) D_{\mathrm{KL}}\!\left(\frac{\alpha\hat{p}_i - \pi_i}{\alpha - 1} \,\middle\|\, \hat{p}_i\right).$$
4. **`Row_KL_KT_dmaxN` (Degree-Free Row-KL)**: Same Dirichlet($1/2$) martingale with $d_{\max} = N$ (no out-degree bound).
5. **`Row_KL_cap_CP_dmax8_HighamCert` (Hybrid Intersection)**: Intersects `Row_KL_KT` at $\delta_{\mathrm{kl}} = \delta/4$ with Clopper–Pearson lower bounds at $\delta_{\mathrm{cp}} = \delta/4$ ($\delta_{\mathrm{trans}} = \delta/2$), solved via exact water-filling convex duality $p^*_j(\alpha,\beta) = \max(\underline{p}_{ij}, \max(\alpha\hat{p}_{ij}-\pi_{ij},0)/\beta)$ and evaluated with outward numerical guards and a two-right-hand-side sparse LU solve on $(I - \Pi_{XX})$.
6. **`Row_KL_cap_CP_dmax8_ContKTCost` (Joint Transition + Cost Martingale)**: Combines `Row_KL_cap_CP_dmax8` ($\delta/2$) with a continuous Beta($1/2, 1/2$) Bernoulli-KL supermartingale cost bound ($\delta/2$) using only `(visit_counts, cost_sums)`, adapting to small variance near $q_{\min}$.
7. **`Row_KL_cap_CP_dmax8_TrueCost_Diag` (Oracle-Cost Attribution Diagnostic)**: Substitutes ground-truth $q_{\mathrm{true}}$ to isolate residual transition uncertainty from cost uncertainty.

---

## 2. Archived fixed-policy results

### Table 1: Fixed-Data Upper-Bound Tightening & Per-Query Evaluation Cost (`Mean across all tasks`)

| Block & Fixed Policy | True $V^*$ | Deployed $J(\hat{\pi})$ | `Coord CP` $U$ (ms/q) | `CP + ObsSimplex` $U$ ($\Delta U\%$) | `Row-KL KT` ($d_{\max}=8$, Cert) $U$ ($\Delta U\%$, ms/q) | `Row-KL ∩ CP` (Cert) $U$ ($\Delta U\%$, Tighter, ms/q) | `Row-KL ∩ CP + KT-Cost` (Cert) $U$ ($\Delta U\%$, $\Delta(U-J)\%$) | Oracle-$q$ Diag $U$ |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **`E1 240k Passive` — `PlugIn_CE`** (`128` tasks) | `14.27` | `16.46` | `159.36` (`15.1`) | `136.53` (`-14.33%`) | **`82.13`** (**`-48.46%`**, **`7.5`**) | `82.50` (`-48.23%`, `128/128`, `39.5`) | **`78.96`** (**`-50.45%`**, **`-56.26%`**) | `69.64` |
| **`E1 240k Passive` — `Full_PAC`** (`128` tasks) | `14.27` | `24.91` | `67.73` (`15.3`) | `67.48` (`-0.36%`) | `66.38` (`-1.98%`, `7.6`) | **`64.25`** (**`-5.14%`**, `122/128`, `40.4`) | **`63.00`** (**`-6.98%`**, **`-11.05%`**) | `59.70` |
| **`E1 240k Passive` — `Coarse_SPQL`** (`128` tasks) | `14.27` | `24.90` | `68.28` (`15.6`) | `68.05` (`-0.35%`) | `67.06` (`-1.79%`, `7.6`) | **`64.89`** (**`-4.97%`**, `122/128`, `41.1`) | **`63.64`** (**`-6.80%`**, **`-10.71%`**) | `60.31` |
| **`E1 240k Active` — `SPQL_Active` (historical stream)** (`128` tasks) | `14.27` | `22.07` | `47.05` (`15.9`) | `46.85` (`-0.43%`) | `44.56` (`-5.28%`, `7.8`) | **`43.39`** (**`-7.77%`**, **`128/128`**, `41.0`) | **`42.37`** (**`-9.93%`**, **`-18.70%`**) | `40.38` |
| **`E2 460k 3D` — `PlugIn_CE`** (`192` tasks) | `19.48` | `37.01` | `973.30` (`377.9`) | `856.87` (`-11.96%`) | **`309.87`** (**`-68.16%`**, **`231.3`**) | `315.42` (`-67.59%`, `192/192`, `855.6`) | **`304.98`** (**`-68.67%`**, **`-71.38%`**) | `270.87` |
| **`E2 460k 3D` — `Full_PAC`** (`192` tasks) | `19.48` | `63.30` | `218.44` (`380.9`) | `218.44` (`-0.0005%`) | `215.67` (`-1.27%`, `231.0`) | **`210.28`** (**`-3.73%`**, `188/192`, `864.3`) | **`208.05`** (**`-4.76%`**, **`-6.70%`**) | `200.55` |
| **`E2 460k 3D` — `Coarse_SPQL`** (`192` tasks) | `19.48` | `63.76` | `220.86` (`381.1`) | `220.86` (`-0.0003%`) | `217.79` (`-1.39%`, `231.4`) | **`212.39`** (**`-3.84%`**, `188/192`, `868.3`) | **`210.14`** (**`-4.85%`**, **`-6.82%`**) | `202.57` |

*(Offline table construction per map: `0.42 ms` pure Row-KL / `3.01 ms` hybrid / `5.97 ms` +KT-Cost on E1 2D; `5.06 ms` pure Row-KL / `79.6 ms` hybrid / `103.5 ms` +KT-Cost on E2 3D. Zero-slack violations $U < J(\hat{\pi})$: **`0`** across all models and all tasks.)*

---

## 3. Four Mechanistic Conclusions & Implications for Next-Stage SPQL

1. **Policy-Dependent Tightening (`-48%` to `-69%` on `PlugIn_CE` vs. `-4%` to `-10%` on `PAC/SPQL`)**:
   - `PlugIn_CE` policies traverse empirically favorable corridors that occasionally include low-count edges where per-edge Clopper–Pearson severely underestimates transition probabilities. Coupled `Row_KL_KT` ($d_{\max}=8$) slashes `PlugIn_CE`'s certified upper bound from `159.36 -> 82.13` (`-48.46%`) in 2D and `973.30 -> 309.87` (`-68.16%`; `303.78` under `Row_KL_Laplace`) in 3D, **while running $1.6\times$–$2.0\times$ faster than the coordinatewise baseline** (`7.5 ms` vs `15.1 ms` in 2D; `231 ms` vs `378 ms` in 3D) thanks to vectorized CSR bisection.
   - By contrast, `Full_PAC` and `Coarse_SPQL` were *already synthesized* to avoid high-penalty Clopper–Pearson edges (raising true deployed cost $J$ from `37.01` to `63.30` in 3D). On those conservative policies, `Row_KL ∩ CP + KT-Cost` reduces $U$ by **`4.85%`** in 3D (`-6.82%` excess, vs. `0.0003%` for simplex-only), **`6.80%`** in 2D Passive (`-10.71%` excess), and **`9.93%`** in 2D Active (`-18.70%` excess).
2. **Single-Visit Edge KL Dumping & Why Intersection (`Row-KL ∩ CP`) Is Essential**:
   - On sparse transitions with $k_{ij^*} = 1$ (`5.6%` of observed edges in E1 Passive, `9.4%` in E2 3D, down to `1.4%` in E1 Active), pure `Row_KL` weights $\log(\hat{p}_{ij^*}/p_{j^*})$ by $\hat{p}_{ij^*} = 1/m$, allowing the adversary to concentrate the entire row's $O(\frac{d_{\max}}{2}\log m)$ KL budget onto a single goal-directed edge. When $d_{\max} = N$ (`Row_KL_KT_dmaxN`), this inflates $U$ by $+244\%$ to $+477\%$. Intersecting `Row_KL(delta/4)` with `Clopper-Pearson(delta/4)` (`Row-KL ∩ CP`) pins $k=1$ edges at their Clopper–Pearson floor while coupling higher-count edges via the KL ball (`lower U than Coord CP for coarse SPQL on 122/128 E1 passive, 128/128 historical E1 active and 188/192 E2 tasks; adding KT costs gives 127/128, 128/128 and 192/192`), at a modest $2.2\times$–$2.6\times$ post-policy solve overhead (`~40 ms` in 2D, `~870 ms` in 3D).
3. **Synergy with Active Bottleneck Exploration**:
   - Active exploration (`E1 240k Active`) raises median state visits from `44` to `155` and cuts single-visit observed edges from `5.6%` to `1.4%`, shrinking median `Row_KL_KT` radius from `0.48` to `0.16` nats and nearly doubling the relative excess reduction of `Row-KL ∩ CP + KT-Cost` (`-18.70%` vs `-10.71%`).
4. **Why `0/448` Tasks Reach $\varepsilon_{\mathrm{tol}} \le 0.18$ Under Tabular Independent-Row Models**:
   - Even with **oracle true costs** (`Oracle-q Diag`), at `460k` steps across $N \approx 15{,}678$ 3D states (`median m = 29` visits/state, $r_i \approx 0.77$ nats/step) over horizons $\mathbb{E}^\pi[\tau_G] \approx 150\text{--}350$ steps, residual transition epistemic excess remains `18.31` (E1 Active), `35.41` (E1 Passive), and `138.81` (E2 3D)—plus lower-bound gap $V^* - L_{\mathrm{CP}} \approx 14.2\text{--}19.5$.
   - All 448 deployed SPQL policies already have true regret above the corresponding tolerance. The smallest observed gap between the optimum and the frozen lower bound exceeds 1.41 on E1 and 5.94 on E2. Both policy quality and the lower bound matter for a narrow interval. On E2, selecting by the hybrid upper among the two retained CE and Full-PAC candidates selects Full-PAC on all 192 tasks even though CE has lower true cost on each one. The 26.28-unit gap motivates a direct matched-data policy replanning experiment. The effect of cross-state structure needs a separate comparison.
