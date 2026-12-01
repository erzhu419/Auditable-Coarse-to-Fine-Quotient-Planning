# Kriging–Green Cross-State Structural Certificates (`Option B`)

Isolated Phase-III SPQL subpackage (`learned_portal_phase3.kriging_green_certificates`) implementing non-asymptotic, time-uniform cross-state Kriging–Green confidence certificates, coupled occupancy upper bounds (`U_global`), polymatroid box-simplex + multi-step Row-KL optimistic lower bounds (`L_direct`, `L_row`), and Spectral Portal Quotient (`Coarse-SPQL`) planning.

## Strict Immutability Guarantee
Leaves all frozen baselines (`green_response/`, `quotient_phase2/`, top-level `learned_portal_phase3/*.py`, `learned_portal_phase3/row_confidence_study/`, existing `tests/`, and all frozen archives/ledgers) **100% byte-identical**. Never touches E2 holdout seeds (`green_row_replan_holdout_20261128`).

## Predictability, Coverage Assumptions, & Safety Contract
- **Cost Certificate (`kriging_cost_certificate.py`)**:
  - Structural RKHS ridge martingale band (`\delta_{\text{KG}} = \frac{1}{2}\delta_{\text{cost}}`) holds time-uniformly under `\|q^* - q_{\text{mid}}\|_{\mathcal{H}_K} \le B_q` with **IEEE-754 certified pointwise Nyström Cauchy–Schwarz tail** `\tau_{\text{nys}}(x_i)` (`0` hardcoded residual literals in Regime B2; frozen Phase-1 `GraphGreenBasis` in Regime B1).
  - Intersected pointwise with tabular continuous-KT (`\delta_{\text{KT}} = \frac{1}{2}\delta_{\text{cost}}`). Failed Nyström verification or GoF rejection uses continuous-KT with intersection enabled and `[q_{\min}, q_{\max}]` otherwise.
- **Transition Certificate (`kriging_transition_certificate.py`)**:
  - **Track 2A (`known_local_support`)**: Uses `F_0`-measurable `known_support_csr` and reference step `h_ref` (`0` trajectory dependence; `100%` of `T` steps).
  - **Track 2B (`unknown_support_local_radius`)** uses Prefix-Frozen Conditional-IIA on a verified chronological split. The prefix fixes `O_1(i) \subseteq S^*(i)` and `h_ref`. The suffix provides the conditional transitions for the Ville Bayes-mixture certificate and the escape-mass counts for the verified Clopper–Pearson and zero-count bounds.
  - Track 2B and unknown-support multi-step tabular bounds require a public `r_max` enclosing every true step. Without it, the planner uses the one-step tabular lower bound. With a public radius and without a verified split, Track 2B uses fixed-candidate tabular Row-KL and CP.
  - Uses provable logit-only Robbins mixture misspecification (`\varepsilon_{\text{KL}} = \frac{1}{2}\varepsilon_f^2`), cancellation-free interval/series self-concordance curvature enclosures, overflow/underflow-free log-sum-exp edge floors, signed downward-rounded GoF row-KL checks, and pure tabular `rho_fb` on all GoF/outside-support fallbacks.
- **Multi-Step Bounds & Planners (`multistep_certificates_and_spql.py`)**:
  - **Theorem 1 (`U_global(\Pi)`)**: Global coupled occupancy-measure upper bound with source-row-weighted Higham transpose occupancy verification, row-mean & logit evaluation roundoff propagation, and SVD-certified triangular whitening `\|L_P Y - B\| / \sigma_{\min,\text{lo}}(L_P)`.
  - **Theorem 2 (`L_direct`, `L_row`)**: Rado–Edmonds polymatroid shared-capacity water-filling + LP weak-dual outward enclosure and downward-rounded Cole–Hopf upper-log conversion (`-\lambda \log_{\text{hi}}(z_{\text{cert}}) + \phi_{\text{goal}}`).
  - **Matched Baselines**: Compares both `regime_0_tabular` (`1`-step Option A reference) and `regime_0_tabular_multistep` (matched local-support multi-step tabular comparator) against `regime_b1_graph_green`, `regime_b2_track2a`, and `regime_b2_track2b`.

For B1 and Track 2B, pass the collector's `ChronologicalSplitDataset` as `split_dataset` and its `inference_dataset` as the planner's dataset. The record verifies collection windows, independent count storage, and the combined counts. Without a verified prefix, B1 uses KT cost and tabular transitions.

## Verification Commands
```bash
python3 -B -m pytest -q -W error tests/test_kriging_green_certificates.py
python3 -B quotient_phase2/reproduce/run.py check
python3 -B -m learned_portal_phase3.kriging_green_certificates.run_option_b_dev_benchmark
```
