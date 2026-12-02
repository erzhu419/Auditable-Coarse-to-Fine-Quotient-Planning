# Terminology and Symbols Lock (*Operations Research* Manuscript)

All sections of `main_or.tex`, `ecompanion_or.tex`, and figure scripts (`paper_or/figures/gen_fig*.py`) MUST obey this single-meaning vocabulary and notation lock.

---

## 1. Canonical Method & Baseline Names (Zero Internal Codenames!)

| Canonical Paper Name | Abbreviation | Exact Mathematical Definition | Banned Legacy Codename |
| :--- | :---: | :--- | :--- |
| Nominal Plug-In Certainty Equivalence | `Plug-In CE` | Uncertified optimal KL-SSP policy computed on empirical point estimates $(\hat{q}, \hat{P})$ | `PlugIn_CE_FullGraph` |
| Tabular Multi-Step Robust DP | `Tabular-RDP` | Entrywise Clopper–Pearson + continuous-KT cost boxes with multi-step optimistic/pessimistic DP | `Regime 0`, `tabular_multistep` |
| $s$-Rectangular Row-KL Robust DP | `Row-KL RDP` | Coupled per-state `Row-KL ∩ CP` transition set + continuous-KT cost with multi-round robust replanning | `Option A`, `RowReplan` |
| Graph-Laplacian Cost-Only Certificate | `Graph-Cost` | Smooth RKHS cost certificate paired with tabular transition intervals (ablation proving transition coupling is essential) | `Regime B1` |
| Known-Adjacency Kriging–Green Certificate | `KG-Known` | Time-uniform RKHS cost ellipsoid + Böhning–Ville exponential-family drift ellipsoid on known local support + global occupancy `U_global` + polymatroid/Row-KL lower bound | `Option B Track 2A`, `Regime B2`, `CleanKG` |
| Radius-Bounded Prefix-IIA Certificate | `KG-Radius` | Chronological 50/50 prefix-split Conditional-IIA Böhning–Ville drift ellipsoid + predictable escape bound on step-radius graph $r_{\max}$ | `Option B Track 2B` |
| Portal-Quotient Planner | `PQ` (prefix, e.g., `PQ-KG-Known`) | Seam-free spectral-portal quotient synthesis (`K_ΓΓ = D^{-1}B`) with binary PoU sub-portal tree | `Coarse-SPQL` |
| Full-State Planner | `FS` (prefix, e.g., `FS-KG-Known`) | Direct full-state-space synthesis without portal condensation | `Full-Res`, `Full-PAC` |

---

## 2. Canonical Mathematical Symbols (Strict Single-Meaning Policy)

| Symbol | Domain / Type | Canonical Definition | First Defined |
| :--- | :--- | :--- | :---: |
| $\mathcal{S} = \{1, \dots, N\}$ | Finite set | Discrete state space of cardinality $N$ | §2.1 |
| $G \subset \mathcal{S}$, $\mathcal{X}_G := \mathcal{S} \setminus G$ | Subsets | Non-empty absorbing target set $G$ with terminal cost $\phi_{\mathrm{goal}} \in \mathbb{R}$; transient exterior $\mathcal{X}_G$ | §2.1 |
| $P^* = (p^*_{ij})$, $S^*(i) := \{j : p^*_{ij} > 0\}$ | Stochastic matrix / sets | True unknown passive Markov kernel and per-state transition support | §2.1 |
| $q^* \in [q_{\min}, q_{\max}]^N$ | Vector ($q_{\min} > 0$) | True unknown strictly positive per-step state cost | §2.1 |
| $\lambda > 0$ | Scalar | KL-regularization temperature in $c_i(\pi_i; p_i, q_i) = q_i + \lambda D_{\mathrm{KL}}(\pi_i \,\|\, p_i)$ *(never discount factor)* | §2.1 |
| $\beta^*_i := e^{-q^*_i / \lambda} \in (0, 1)$ | Vector | Per-state survival weight; $M^* := \mathrm{diag}(\beta^*) P^*$ | §2.1 |
| $V^*(i; G)$, $J^\pi(i; G)$ | Value vectors | Optimal KL-SSP cost-to-go and true closed-loop cost of stationary policy $\pi$ | §2.1 |
| $z^*_G(i) := e^{-(V^*(i;G) - \phi_{\mathrm{goal}})/\lambda}$ | Vector in $(0,1]^N$ | Cole–Hopf desirability solving $(I - M^*_{\mathcal{X}_G\mathcal{X}_G}) z^*_{\mathcal{X}_G} = M^*_{\mathcal{X}_G G}\mathbf{1}_G$ | §2.1 |
| $\Gamma = \bigsqcup_{p=1}^P \Gamma_p$, $\mathcal{R}_1, \dots, \mathcal{R}_C$ | Vertex cut / rooms | Bottleneck separator portals $\Gamma$ ($n_\Gamma = |\Gamma|$) disconnecting interior components $\mathcal{R}_c$; active portal exterior $E_\Gamma := \Gamma \setminus G$ | §3.1 |
| $S_{\Gamma\Gamma} = D - B$, $K_{\Gamma\Gamma} := D^{-1}B$ | $n_\Gamma \times n_\Gamma$ matrices | Exact portal Schur complement, in-portal M-matrix $D$, and seam-free sub-Markov portal integral operator ($\|K_{\Gamma\Gamma}\|_\infty < 1$) | §3.2 |
| $\mathcal{B} = \{B_1, \dots, B_m\}$, $L_{\mathcal{B}} \in \{0,1\}^{|E_\Gamma| \times m}$ | Partition & matrix | Sub-portal cut and piecewise-constant binary lifting matrix | §3.3 |
| $\mathcal{D}_T$, $n_T(i)$, $k_T(i, j)$ | Logged data | Predictable trajectory log of total transitions $T$, state visit counts, and edge transition counts | §2.2 |
| $\psi(i) \in \mathbb{R}^{p_q}$, $w \in \mathbb{R}^{p_q}$, $\tau_i \ge 0$, $B_q > 0$ | Cost RKHS model | Finite cost feature map (Nyström basis), parameter vector ($\|w\|_2 \le B_q$), residual tail $\tau_i$, and declared norm bound | §4.1 |
| $\phi(i, j) \in \mathbb{R}^{d_\theta}$, $\theta \in \mathbb{R}^{d_\theta}$, $B_\theta > 0$ | Transition logit model | Centered exponential-family edge features (spatial/operational drift + centered self-loop indicator), parameter vector, and prior scale | §4.2 |
| $H_{\mathrm{ub}, T}$, $\Sigma_0$ | $d_\theta \times d_\theta$ PSD matrices | Böhning global Hessian upper bound ($\succeq -\nabla^2 \ell_T(\theta)$) and Gaussian prior covariance | §4.2 |
| $O_1(i) \subseteq S^*(i)$, $r_{\max}$ | Prefix support / radius | Prefix-frozen observed outgoing neighbor set (first 50% of budget) and public step-radius bound | §4.3 |
| $\mathcal{U}_{q, T}(\delta_q)$, $\mathcal{U}_{P, T}(\delta_P)$ | Ambiguity sets | Time-uniform non-rectangular confidence sets for $q^*$ and $P^*$ at total budget $\delta = \delta_q + \delta_P$ | §4.1–4.3 |
| $\nu^\pi := (I - \Pi_{\mathcal{X}_G \mathcal{X}_G}^\top)^{-1} e_{s_0}$ | Vector in $\mathbb{R}_{\ge 0}^{|\mathcal{X}_G|}$ | Exact transient expected state-visitation (occupancy) measure before absorption under proper policy $\pi$ | §5.1 |
| $U_{\mathrm{global}}(\pi)$, $U_{\mathrm{row}}(\pi)$ | Scalar upper bounds | Global coupled occupancy upper bound over shared $(w, \theta)$ vs. $s$-rectangular row-projected upper bound | §5.1 |
| $L_{\mathrm{poly}}$, $L_{\mathrm{row}}$, $L := \max(L_{\mathrm{poly}}, L_{\mathrm{row}})$ | Scalar lower bounds | Polymatroid water-filling optimistic lower bound, multi-step Row-KL lower bound, and combined certified floor | §5.2 |
| $W := U - L$, $R_m := \overline{W}^{\mathrm{KG}}_m / \overline{W}^{\mathrm{Tab}}_m$ | Certificate metrics | Certified sandwich width ($L \le V^* \le J^{\hat{\pi}} \le U$) and per-instance width ratio against matched tabular baseline | §5.3 & §6 |
| $\gamma_{\mathrm{prior}} > 0$ | Sensitivity scalar | Prior-complexity scaling multiplier $(B_q, B_\theta) \leftarrow (\gamma_{\mathrm{prior}} B_q, \gamma_{\mathrm{prior}} B_\theta)$ in misspecification study (`Exp 4`) | §6.4 |
