# Kriging–Green Cross-State Structural Certificates (`Option B`)

Isolated Phase-III SPQL subpackage (`learned_portal_phase3.kriging_green_certificates`) implementing non-asymptotic, time-uniform cross-state Kriging–Green confidence certificates, coupled occupancy upper bounds (`U_global`), polymatroid box-simplex + multi-step Row-KL optimistic lower bounds (`L_direct`, `L_row`), and Spectral Portal Quotient (`Coarse-SPQL`) planning.

## Strict Immutability Guarantee
Leaves all frozen baselines (`green_response/`, `quotient_phase2/`, top-level `learned_portal_phase3/*.py`, `learned_portal_phase3/row_confidence_study/`, and all frozen archives and ledgers) **100% byte-identical**. Never touches E2 holdout seeds (`green_row_replan_holdout_20261128`).

## Predictability, Coverage Assumptions, & Safety Contract
- **Cost Certificate (`kriging_cost_certificate.py`)**:
  - The self-normalized ridge martingale band holds time-uniformly under the **Finite-Feature Existence Condition**. There must exist a single `w ∈ R^p` with `||w||₂ ≤ B_q` such that `|q*(i) − q_mid − Psi[i] @ w| ≤ B_q * tau_i + eps_trunc_q` for every state. A full RKHS norm `||q* − q_mid||_{H_K} ≤ B_q` is sufficient via the certified Nyström Cauchy–Schwarz tail `tau_i`.
  - The ideal real E2 Gaussian cost field has RKHS norm at most `0.491122`. Binary64 generator rounding can amplify the full-RKHS norm computed with the nearly singular exact Gram matrix. On the stored E2 dev bases, the audited finite-feature witnesses have `||w||₂ < 0.438` and pointwise residuals below `8.6%` of `B_q * tau_i`. `verify_finite_feature_cost_contract` checks an explicit witness after sealing, with outward norm and residual enclosures.
  - B1 freezes its graph basis on the chronological prefix. Its default residual assumption is `0.032` on active rows. On inactive rows the known cost range bounds the residual.
  - Intersected pointwise with tabular continuous-KT (`\delta_{\text{KT}} = \frac{1}{2}\delta_{\text{cost}}`). Failed Nyström verification or GoF rejection uses continuous-KT with intersection enabled and `[q_{\min}, q_{\max}]` otherwise.
- **Transition Certificate (`kriging_transition_certificate.py`)**:
  - **Track 2A (`known_local_support`)**: Uses `F_0`-measurable `known_support_csr` and reference step `h_ref` (`0` trajectory dependence; `100%` of `T` steps).
  - **Track 2B (`unknown_support_local_radius`)** uses Prefix-Frozen Conditional-IIA on a verified chronological split. The prefix fixes `O_1(i) \subseteq S^*(i)` and `h_ref`. The suffix provides the conditional transitions for the Ville Bayes-mixture certificate and the escape-mass counts for the verified Clopper–Pearson and zero-count bounds.
  - Track 2B and radius-only multi-step tabular bounds require a public `r_max` enclosing every true step. The graph builder encloses axis-sweep candidates and resolves ambiguous distances exactly on the binary64 inputs. If radius support is unavailable or invalid, the planner uses the one-step tabular lower bound. With a public radius and without a verified split, Track 2B uses fixed-candidate tabular Row-KL and CP.
  - Uses provable logit-only Robbins mixture misspecification (`\varepsilon_{\text{KL}} = \frac{1}{2}\varepsilon_f^2`), cancellation-free interval/series self-concordance curvature enclosures, overflow/underflow-free log-sum-exp edge floors, signed downward-rounded GoF row-KL checks, and pure tabular `rho_fb` on all GoF/outside-support fallbacks.
- **Multi-Step Bounds & Planners (`multistep_certificates_and_spql.py`)**:
  - **Theorem 1 (`U_global(\Pi)`)**: Global coupled occupancy-measure upper bound with source-row-weighted Higham transpose occupancy verification, row-mean & logit evaluation roundoff propagation, and SVD-certified triangular whitening `\|L_P Y - B\| / \sigma_{\min,\text{lo}}(L_P)`.
  - **Theorem 2 (`L_direct`, `L_row`)**: Rado–Edmonds polymatroid shared-capacity water-filling + LP weak-dual outward enclosure and downward-rounded Cole–Hopf upper-log conversion (`-\lambda \log_{\text{hi}}(z_{\text{cert}}) + \phi_{\text{goal}}`).
  - **Matched baselines.** The dev benchmark includes the one-step tabular reference, `regime_0_tabular_multistep_known` for B1 and Track 2A, and `regime_0_tabular_multistep_radius` for Track 2B. The earlier `regime_0_tabular_multistep` planner name remains available.
  - **Audit metadata.** The planner records `effective_config` and `config_sha256`. A cached lower bound binds the config, datasets, start, goal mask, terminal cost, and Row-KL flag. CSR policy seals preserve the stored probabilities and shape. The true-policy and true-optimal interval helpers verify the sealed result with sparse residual bounds and high-precision interval arithmetic when needed.
  - **Same-policy attribution.** `U_tabular_row` uses the tabular transition table and KT cost endpoints. `U_struct_row` and `U_global` refer to the selected policy. `U_row` retains the best row-only bound across candidates.

For B1 and Track 2B, pass the collector's `ChronologicalSplitDataset` as `split_dataset` and its `inference_dataset` as the planner's dataset. The record verifies collection windows, independent count storage, and the combined counts. Without a verified prefix, B1 uses KT cost and tabular transitions.

GoF is a falsifiable misspecification detector. It can reject a model using logged observations and cannot certify the assumptions on unvisited states. A finite-feature witness supports the cost theorem for the audited field and basis.

## Dev benchmark timing

`lower_bound_ms` measures the common lower bound and `policy_solve_ms` measures policy synthesis and upper certification. `single_query_ms` includes the whole lower-bound time. `amortized_query_ms` includes half when Full and Coarse share the lower bound. The API's `query_ms` measures the work performed in that call and excludes a supplied precomputed lower bound.

The E2 paired ablation uses one fixed passive log per map, partitions it at 20% and 50%, and reuses the same 96 tasks in both arms. The dev runner writes Round 3 results to `retained_evidence/green_kriging_option_b_dev_round3/`.

Both Option B collectors and both post-seal value oracles use the same normalized passive kernel. They treat each stored binary64 passive weight as an exact dyadic and divide it by the exact sum of its row. The categorical sampler extends a uniform draw with further random bits when its initial 53-bit interval cannot be assigned to a bin. The bounded cost sensor samples between two stored binary64 endpoints with an exact rational Bernoulli probability, so its conditional mean equals the clipped binary64 cost.

The dev benchmark and confirmation verifier record `post_seal_finite_feature_transition_contract` for both support tracks. This diagnostic checks the theorem's finite-feature premise on the known support in Track 2A and on the prefix-observed conditional support in Track 2B. It reports upper bounds on the prior-whitened norm and the largest per-row logit residual after allowing a constant offset in each row. The preregistered confirmation rule is independent of this diagnostic. Any unconditional claim of the transition premise requires a passing witness for the relevant model.

## Fresh E2 confirmation

`run_option_b_confirmation freeze` writes `protocol.json` in a new directory and prints its SHA-256. The protocol fixes eight independent map, acquisition, and task seed triples. Each stream uses the first eight bytes of its own SHA-256 label, reduced modulo `2**31 - 1000` after rejecting the incomplete final residue block. An optional `--entropy-hex` supplies precommitted entropy and is recorded as lowercase hex. Deterministic retries exclude collisions and the historical dev and Option A streams. Freeze requires the Round 3 summary and report, checks the development source hashes and frozen baseline manifest, and binds the evidence digests, Git HEAD and tree, worktree status, and Python, NumPy, SciPy, and mpmath versions.

Each map uses the `gn=38` curved cave, one 460,000-step passive log, and 24 shared tasks. Track 2B alone fits its conditional transition model on the second half of the single fixed 50/50 split. Track 2B and its matched radius comparator receive coordinates and the public radius `1.05 * 2 / (gn - 1)`. Track 2A and its matched known comparator receive binary collision adjacency. Option B Full-Res uses one improvement round and Coarse-SPQL uses zero polish rounds. The Option A comparator uses the frozen two-round RowReplan with the Full-PAC anchor. Plug-in CE supplies an uncertified reference.

`execute` invokes the research relay's `check-pre-experiment --experiment-tier confirmation` and requires both post-build sign-offs. The execution checkout must be clean, its HEAD must match the protocol and controller HEAD, and its tree must match the protocol tree. Use an output directory outside the execution checkout or one already ignored by Git. The learner releases the simulator before creating any planner and retains the shared log, task queries, and each method's allowed public inputs. It writes a hash-bound receipt and compressed CSR archive for each map. A directory lock protects resume and finalization. The final manifest binds the map artifacts and `confirmation_gate_receipt.json`.

`verify_option_b_confirmation` checks the gate receipt and reconstructs the environment, log, and task roster. It compares the shared lower-bound records across Full and Coarse for every paired method and independently replays both primary Coarse methods from public inputs. It checks policy support and properness on states reachable before the first goal, the finite-feature cost witnesses, and each certified inequality against its associated oracle interval. Interval checks report `PASS`, `VIOLATION`, or `UNDECIDED`. When a verdict needs sub-binary64 precision, the receipt includes exact dyadic endpoints alongside the outward-rounded interval. Unavailable optional bounds use JSON `null`. The verifier writes the per-map verification receipts, `summary_verified.json`, and `REPORT_OPTION_B_CONFIRMATION.md`. Supply the independently retained protocol and manifest digests with `--expected-protocol-sha256` and `--expected-sealed-manifest-sha256` to bind verification to the custodian's copies.

The primary endpoint divides the 24-task mean Coarse-SPQL width for Track 2A by the mean width for matched known-support tabular on each map. Confirmation requires a ratio strictly below 0.50 on at least seven of eight maps, a valid full roster, and zero violations, undecided checks, and integrity errors. Ties count as non-wins, giving exact one-sided sign-test p-values of `9/256` at seven wins and `1/256` at eight. Each certified method allocates `delta=0.05` per map to the shared model event that covers all 24 tasks, candidates, and selected policies. Simultaneous coverage across maps and methods would require a separate family-wise analysis.

After dual sign-off, the production invocation is

```bash
python3 -B -m learned_portal_phase3.kriging_green_certificates.run_option_b_confirmation freeze --output "$CONFIRMATION_DIR"
python3 -B -m learned_portal_phase3.kriging_green_certificates.run_option_b_confirmation execute --output "$CONFIRMATION_DIR" --loop-controller /path/to/loop_controller.py --max-workers 8
python3 -B -m learned_portal_phase3.kriging_green_certificates.verify_option_b_confirmation --output "$CONFIRMATION_DIR" --max-workers 8
```

## Verification Commands
```bash
python3 -B -m pytest -q -W error tests/test_kriging_green_certificates.py
python3 -B quotient_phase2/reproduce/run.py check
python3 -B -m learned_portal_phase3.kriging_green_certificates.run_option_b_dev_benchmark
```
