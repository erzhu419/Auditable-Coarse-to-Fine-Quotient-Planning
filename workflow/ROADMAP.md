# Research Roadmap — Auditable Coarse-to-Fine Quotient Planning (Option B: Kriging–Green Cross-State Structural Certificates)

> **Owner**: Gemini Neon (Coordinator / Hub)
> **Repository**: `https://github.com/erzhu419/Auditable-Coarse-to-Fine-Quotient-Planning`
> **Active Branch**: `feat/green-kriging-control-1a` (baseline verified & pushed at commit `b19c4e4`)
> **Stage**: Code Hub (`code`) — SPQL Phase-III Option B (NeurIPS / ICLR breakthrough track)

---

## 1. Original First-Principles Vision (Never Lose Sight of the North Star)

From Day 1 (`markdown/GPT_original_chat_AI_2048_ylgy.md` and initial conversation turns):
- **Core Intuition**: Replace brute-force blind search and sample-hungry black-box RL with an **analytically structured, auditable quotient planning engine** inspired by:
  1. **Analytical folding & superposition** (*"将军饮马"* + **Green-function field superposition** for Cole–Hopf linearized KL-control $Z = e^{-V/\lambda}$);
  2. **Equation-side prior + statistics-side Kriging residual** ($u(x) = u_{\mathrm{Green}}(x) + \delta_{\mathrm{Kriging}}(x)$) so strong physical/smoothness structure collapses sample complexity while statistical uncertainty quantifies what remains unknown;
  3. **Auditable tangent-isolation / branch-pruning certificates** ($L \le V^* \le J^{\hat{\pi}} \le U$) so coarse macro-plans are trusted only when mathematically certified, and refined locally otherwise.

---

## 2. Settled & Frozen Foundations (DO NOT MODIFY)

| Module / Ledger | Status | Frozen Fingerprint / Evidence | Key Verified Result |
| :--- | :---: | :--- | :--- |
| **Phase-I (`green_response/*.py`)** | **FROZEN** | `271ac8df...` (`24/24` suites) | 3D Subset-DP, 2D KKT warm-start (`1.28x`), 6D Bessel+GP collar (`5.70x`/`2.38x`), 64-map active Green sensitivity (`Exp 4C`), negative global-SVD boundary (`Exp 5`). |
| **Phase-II SISC (`quotient_phase2/*.py`, `sisc_submission/`)** | **SUBMISSION READY & FROZEN** | `e6ea565b...`, `main_sisc.pdf` (18 pp., `0` err), commit `b19c4e4` | On $n=12$ confirm $47^3$ maps: PoU beats `MatrixFree_ExactSchur_Krylov` by **`28.80%`** planner (`11/12`, $p_{2s}=4.24\times 10^{-5}$), **`28.03%`** E2E; `0` violations across `2,304` events / `900` tasks / `792` policy checks. |
| **Phase-III SPQL Core (`learned_portal_phase3/*.py`)** | **FROZEN BASELINE** | `ea0a3010...`, 47 frozen archives (`388f57c5...`) | Trajectory-only spectral sweep-cut + Fiedler PoU portal trees on $37^\circ$ rotated 2D (`E1`) & curved 3D caves (`E2`). Active exploration beats passive on `8/8` 2D maps (`-2.825` regret, CI `[2.244, 3.406]`). Portal coarsening adds only `+0.466` deployed cost on 3D caves. `960/960` valid intervals, **`0/960` meet $\varepsilon_{\mathrm{tol}}$**. |
| **Option A (`learned_portal_phase3/row_confidence_study/`)** | **VERIFIED & PUSHED (`b19c4e4`)** | `85/85` pytest passed; dev + fresh 8-map holdout confirmed | Coupled `Row-KL KT ∩ CP + KT-Cost` + 2-round robust replanning cuts 3D deployed cost $J$ from `64.19 -> 46.74` (`-27.19%` on holdout, `192/192`), and occupancy-mixture frontier cuts dev $J$ to `39.565` (vs CE `37.015`). **HOWEVER**: upper bound $U$ stays `178.7–193.3` vs $V^* \approx 19.48$, same-event lower bound $L \approx 0.026$, and **`0/192` meet width $\varepsilon_{\mathrm{tol}} \le 0.15$**! |

---

## 3. Exact Problem Statement for Option B (Breaking the Tabular Width Wall)

Option A proved two decisive facts:
1. Within **pure independent tabular row models**, we have already extracted nearly all available slack on deployed policy cost ($J: 63.30 \to 39.57$ vs CE $37.01$), yet **every single tabular method still gets `0/192` on certificate width $U - L \le \varepsilon_{\mathrm{tol}}$** (`U ≈ 178.7`, `L ≈ 0.026` vs `V* ≈ 19.48` on E2 3D; `U ≈ 42.2`, `L ≈ 0.105` / `L_CP ≈ 5.2` vs `V* ≈ 14.27` on E1 Active).
2. **Root Cause (Two-Sided Bottleneck)**:
   - **Upper Bound Wall**: Treating $N \approx 15{,}678$ states as independent urns forces $\sim 95{,}000$ free parameters from $460{,}000$ transitions (`median m = 29` visits/state, $r_i \approx 0.77$ nats/step over 150–350 steps $\implies U - J \approx 133$).
   - **Lower Bound Collapse**: (a) `row_confidence_study` same-event lower bound only performed a 1-step lookahead (`L ≈ 0.026`), and (b) original multi-step `L_CP` allowed all unobserved transition mass $\rho_i$ to teleport directly to the goal $G$ in 1 step (`b_opt_explore = gam_hi * rho_clopper`), collapsing $L$ far below the true multi-hop geodesic cost!

**Option B Core Thesis**:
> Re-unify Phase-III SPQL with the project's original **Kriging + Green-function** first principles: replace independent tabular urns with **rigorous, time-uniform, cross-state Kriging–Green structural confidence sets** over smooth cost fields $q^*(x)$ and drift-tilted passive transition kernels $P^*(j \mid i)$, paired with **true multi-step optimistic/pessimistic Bellman-KL solvers (no goal teleportation)** and an **auditable goodness-of-fit fallback** to tabular `Row-KL ∩ CP` whenever structural smoothness is violated.

---

## 4. Mathematical & Architectural Design (Zero-Cheating Contract)

All Option B code MUST live in a new isolated subpackage **`learned_portal_phase3/kriging_green_certificates/`** (plus tests in `tests/test_kriging_green_certificates.py` and evidence in `retained_evidence/green_kriging_option_b_*/`). Frozen files (`green_response/*.py`, `quotient_phase2/*.py`, top-level `learned_portal_phase3/*.py`, `row_confidence_study/*.py`, 47 archives) MUST remain **100% byte-identical**.

### 4.1 Explicit, Falsifiable Structural Regimes (Transparent Ablation Ladder)
To prevent any hidden-prior leakage, Option B evaluates and compares **three transparent, explicitly declared regimes** under the exact same total failure budget $\delta = 0.05$ and identical trajectory datasets (`E1 240k Passive`, `E1 240k Active`, `E2 460k 3D Dev`, and fresh untouched `E2 Holdout` only for final confirmation):
1. **Regime 0 — Pure Tabular Baseline (Reference)**: `Row-KL KT ∩ CP + KT-Cost` (from `row_confidence_study`, unchanged).
2. **Regime B1 — Coordinate-Free Graph-Green Structural Certificates**:
   - Uses **ZERO coordinates `x_i`**! Builds Screened-Poisson / Graph-Laplacian Green-Kriging prior on the empirical transition graph for $q^*(i)$ (with explicit RKHS norm bound $B_q$ + truncation tail) and multi-step non-teleporting optimistic lower bound under declared local neighborhood / graph support.
3. **Regime B2 — Spatial Kriging–Green Joint Cost & Drift Certificates (Full Option B)**:
   - Uses observed state features/coordinates $x_i \in \mathbb{R}^d$ (standard in spatial/continuous navigation; **ZERO wall/room/doorway hints!**) with two explicitly separated support tracks:
     - **Track 2A (`known_local_support`)**: Collision-free local adjacency $\mathcal{N}(i)$ known, passive drift field $b^*(x)$ and running cost field $q^*(x)$ unknown and learned from noisy trajectories.
     - **Track 2B (`unknown_support_local_radius`)**: Even wall adjacency is unknown; only local transition step radius $\|x_j - x_i\| \le r_{\max}$ is declared, and unobserved transition mass $\rho_i$ is strictly guarded by time-uniform CP/KL bounds + local-radius continuation (zero teleportation!).

### 4.2 Exact Non-Asymptotic Time-Uniform Confidence Sets (Valid Under Adaptive Exploration!)
1. **Cost Field $q^*(x)$ — Self-Normalized RKHS / Kriging Martingale Band**:
   - Basis $\psi(x) \in \mathbb{R}^{p_q}$ (Nyström / RBF-Matérn or Screened-Poisson Green eigenbasis) with RKHS norm bound $\|q^*\|_{\mathcal{H}} \le B_q$ and explicit approximation tail $\varepsilon_{\mathrm{trunc}, q}$ (computed from tail kernel energy / verified bound).
   - Closed-form ridge/GP posterior using sufficient statistics `(visit_counts, cost_sums)` and noise sub-Gaussian proxy $\sigma_q = (q_{\max}-q_{\min})/2$ (or tighter Empirical-Bernstein / known bounded range).
   - Exact Abbasi-Yadkori (2011) / Chowdhury-Gopalan (2017) self-normalized martingale ellipsoid $\beta_{q,T}(\delta_q)$ yields pointwise $[q_{\mathrm{KG}}^{\mathrm{lo}}(i), q_{\mathrm{KG}}^{\mathrm{hi}}(i)]$, intersected with tabular continuous-KT bounds.
2. **Transition Drift Field $b^*(x)$ — Exact Bayes-Mixture Supermartingale (Ville's Inequality, ZERO Laplace-Approximation Error!)**:
   - Softmax / exponential-family model $p_\theta(j \mid i) \propto w_0(i,j)\exp(\phi(i,j)^\top \theta)$ with Gaussian prior $\pi_0(\theta) = \mathcal{N}(0, \Sigma_0)$ over smooth spatial Kriging/Green drift & laziness basis $\phi(i,j) \in \mathbb{R}^{p_b}$.
   - Concave log-likelihood $\ell_T(\theta) = \sum_{i,j} k_{ij} \log p_\theta(j \mid i)$ maximized via damped Newton/L-BFGS on `trans_counts` alone.
   - Using an **exact global PSD curvature upper bound** $H_{\mathrm{ub}} \succeq -\nabla^2 \ell_T(\theta)$ (derived from worst-case bounded-support covariance of $\phi(i,\cdot)$), lower-bound the exact mixture integral $\log \int \pi_0(\theta) e^{\ell_T(\theta)} d\theta$ analytically via Gaussian integration (ZERO asymptotic approximation gap!).
   - By **Ville's Inequality**, the resulting confidence set $\Theta_T(\delta_b) = \{\theta : \ell_T(\hat{\theta}) - \ell_T(\theta) \le \tau_T(\delta_b)\}$ (inflated by explicit basis truncation / misspecification budget $\varepsilon_{\mathrm{mis}, P}$) holds simultaneously for all $T \ge 1$ under ANY adaptive exploration policy!
   - Project $\Theta_T(\delta_b)$ onto per-row log-probability intervals / row-KL radii, **intersected with tabular `Row-KL ∩ CP`** so bounds are guaranteed **at least as tight as tabular everywhere**.
3. **True Multi-Step Optimistic Lower Bound $L_{\mathrm{KG}}$ + Pessimistic Upper Bound $U_{\mathrm{KG}}$ + Coarse-SPQL Integration**:
   - Solve **both** the multi-step optimistic Bellman-KL fixed point ($L_{\mathrm{KG}} \le V^*$) and pessimistic Bellman-KL evaluation/optimization ($J^{\hat{\pi}} \le U_{\mathrm{KG}}$) with Higham/outward numerical verification (`0` violations at `0.0` slack).
   - Integrate directly with **SPQL Spectral Portal Quotient** coarsening so we verify that **portal coarsening preserves the tightened certificate width while delivering speedup**!
4. **Honesty & Safety Guard — Goodness-of-Fit Audit + Adversarial Misspecification Stress Test**:
   - Implement an explicit statistical goodness-of-fit / martingale likelihood-ratio detector comparing the Kriging model against the empirical row counts; if violated, automatically fall back to tabular `Row-KL ∩ CP` (zero silent false certificates!).
   - Stress-test on an **adversarial non-smooth / cliff-drift & sharp-hazard map** to verify honest detection & fallback.

---

## 5. Verifiable Milestones & Convergence Criteria

### Milestone B-1 (Round 1 — Diagnostic + Core Math + Dev Prototype)
- **Diagnostic (`carbon-diag`)**: Quantify exact unobserved-edge rates, RKHS/Green approximation residuals on E1/E2, and decompose the exact gap $U - L$ into (1) teleporting lower bound vs local-radius lower bound, (2) cost uncertainty vs transition uncertainty, (3) tabular vs Kriging-Green.
- **Implementation (`carbon-builder`)**: Build `learned_portal_phase3/kriging_green_certificates/` + `tests/test_kriging_green_certificates.py`, verify `0` violations across optional-stopping MC, E1 Passive, E1 Active, and E2 3D dev maps, plus adversarial misspecification fallback test.

### Milestone B-2 (Review + Hardening + Portal Quotient & Policy Optimization Integration)
- **Review Routing**: Push scoped commit -> **ChatGPT Web `6 Pro` Max** (`SPQL-OptionB-code-gpt`) for deep mathematical/soundness/reviewer-fatal critique (plus targeted Codex local forensic audit on numerical outward rounding & leakage if needed).
- **Hardening**: Address all valid P0/P1 defects; couple Kriging-Green confidence sets into **both** robust policy synthesis AND **Coarse-SPQL portal quotient planning**; evaluate how sharply $U - L$, $U - J$, $V^* - L$, and deployed regret $J - V^*$ collapse across E1 and E2 dev maps.

### Milestone B-3 (Pre-Registered Fresh Holdout Confirmation & Convergence)
- Freeze protocol & code hashes -> run **fresh untouched 8-map 3D holdout confirmation** (and 2D holdout) using `scheduler` if large sweep -> independent verifier check (`0` violations, significant width & regret reduction over Option A tabular `Row-KL ∩ CP`) -> Dual-Model Convergence Sign-off (`code_stage_complete`)!

---

## 6. ROADMAP UPDATE — *Operations Research* Reviewer-Proof Upgrade Campaign (`or_r1_upgrades`)

Following completion of the first *OR* submission draft (`279be0b`, signed off as `ready_to_submit` on technical/format integrity), a hostile *Operations Research* Area Editor review identified **five substantive academic frontiers** that could trigger a tough first-round Major Revision. Rather than waiting for R1, we proactively resolve ALL FIVE inside a brand-new isolated package **`learned_portal_phase3/or_r1_upgrades/`** (plus `tests/test_or_r1_upgrades.py` and `retained_evidence/or_r1_upgrades_v1/`), keeping **100% of frozen `7a103e9` modules and sealed archives byte-identical**:

1. **Frontier 1A — Non-Rectangular Coupled Lower Certification (`coupled_lower_bound.py`)**:
   - Close the lower-bound collapse ($L = 5.213$ vs $V^* = 19.065$) by deriving and implementing a **Subspace-Polytope Coupled Lower Bound ($L_{\mathrm{coupled}}$)** that pulls the top-$k$ coupled modes of the cost ellipsoid $\mathcal{W}_T$ and transition ellipsoid $\Theta_T$ out of row-rectangular dynamic programming into shared global parameters evaluated over the vertices of an exact outer polytope of the $k$-ball (exploiting concavity of the tangent-linearized optimal value function $\Phi(w, \theta)$), with orthogonal residuals bounded row-wise and outward/zero-slack interval oracle verified (`0` violations).
2. **Frontier 1B — Sample-Size Convergence & Irreducible Floor Attribution (`exp5_sample_scaling.py`)**:
   - Sweep $T \in [10^5, 5\times 10^6]$ across fulfillment and 3D bottleneck networks (varying $\varepsilon_{\mathrm{logit}}$ / basis resolution) to chart $W(T)/V^*$ convergence into operationally tight regimes and separate statistical $O(T^{-1/2})$ decay from the irreducible approximation floor $2\lambda\varepsilon_{\mathrm{logit}}\langle \nu^\pi, \mathbf{1}\rangle$.
3. **Frontier 2 — Action-/Capacity-Constrained Policy Evaluation Extension (`coupled_lower_bound.py`, Proposition 5)**:
   - Prove and verify empirically that Theorem 6's global coupled occupancy upper relaxation certifies **any fixed proper policy** from an arbitrary capacity-/routing-constrained operational policy class $\Pi_{\mathrm{ops}}$ (decoupling non-rectangular certification from unconstrained Cole–Hopf synthesis).
4. **Frontier 3 — Large-Scale PQ vs. FS & Direct Sparse-LU Crossover Frontier (`exp6_pq_scale_crossover.py`)**:
   - Map the exact $(N, K)$ computational crossover frontier across $N \in \{2.6\text{k},\; 15.6\text{k},\; 35^3/47^3\}$ and $K \in [1, 500]$ comparing matched-round `PQ`, `FS`, and sparse direct LU solves so *OR* readers see exactly when portal quotients yield decisive multi-query speedups.
5. **Frontier 4 — Non-Oracle Prefix-Holdout Calibration & Full `Struct-Row-RDP` Planner Baseline (`exp7_nonoracle_calibration.py`, `exp8_struct_row_planner.py`)**:
   - Operationalize the asymmetric sensitivity discovery (`2x` over-specification costs only `+4.5%` width) into a data-driven prefix-holdout + safety-factor calibration protocol with `0` oracle violations across smooth and cliff environments without oracle $(B_q, B_\theta)$; and run a complete end-to-end **Structural Row-Projected Planner (`Struct-Row-RDP`)** to cleanly separate smooth-prior gain from non-rectangular occupancy-coupling gain across full policy synthesis + certification.
6. **Frontier 5 — Authentic Public-Topology OR Benchmark: Sioux Falls Stochastic Congestion-Routing Network (`exp9_sioux_falls_network.py`)**:
   - Build a canonical INFORMS *OR* benchmark grounded on the public 24-node, 76-directed-link **Sioux Falls** topology (LeBlanc et al., 1975) lifted into a stochastic node $\times$ congestion-level state space ($N \approx 2{,}400$–$3{,}000$), evaluating the complete method hierarchy (`Plug-In CE`, `Tabular-RDP`, `Row-KL RDP`, `Struct-Row-RDP`, `KG-Radius`, `KG-Known`, `L_coupled`) with 100% zero-slack oracle checks.

**Mandatory Code Hub -> Paper Loop Gate**:
- Build + unit tests + fast local smoke tests via `/swarm` Gemini Carbon workers (`workspace="share"`).
- Land all branches cleanly -> run **Codex `read-only` + ChatGPT Web `6 Pro` Max** post-build audit -> pass `loop_controller.py check-pre-experiment --experiment-tier large_sweep`.
- Execute full multi-seed / high-$T$ / large-$N$ suite on remote Linux cluster (`jtl110cpu` / `jtl110cpu2`, 256 idle CPUs) via `scheduler` (`wait-for` zero-turn sleep).
- Dual-model post-execution verification (`code_stage_complete`) -> seamlessly reopen **`paper-writing-relay`** to integrate all new theorems, figures, tables, and Sioux Falls benchmark into `paper_or/` (strictly $\le 40$ pages excluding References) and re-converge to `ready_to_submit`!
