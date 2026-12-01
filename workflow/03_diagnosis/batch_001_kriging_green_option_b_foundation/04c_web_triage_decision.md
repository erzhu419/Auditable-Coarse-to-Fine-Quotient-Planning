# Neon Triage Decision — Round 1 ChatGPT Web `6 Pro` Max Audit (`03_web_diagnosis.md` & `Option_B_E2_Audit_7ecd199_ZH.md`)

> **Triage Authority**: Gemini Neon (Coordinator / Hub)
> **Audited Commit**: `7ecd1992392a1d11f006100de310a357f7ecef46` (`feat/green-kriging-control-1a`)
> **Web Telemetry**: Genuine `6 Pro` Max (`elapsed_sec = 1043.9s`, `model_downgrade_suspected = false`, `10.3 KB` reply + `30.8 KB` attachment `Option_B_E2_Audit_7ecd199_ZH.md`)
> **6 Pro Verdict**: `P0_BLOCKER` (NO-GO for E2 Holdout Confirmation on `7ecd199`; 5 P0s `B-01..B-05`, 4 P1s `B-06..B-09`, 1 P2 `B-10`)
> **Neon Ruling**: **ALIGNED — ACCEPT ALL 10 FINDINGS (`B-01..B-10`) AND EXECUTE ROUND 2 BEFORE CONFIRMATION.**

## 1. Key Confirmed Foundations (Validated by BOTH Codex and `6 Pro` Max)
- **Böhning–Ville Bayes-Mixture Supermartingale**: Core probability backbone validated with zero counterexamples.
- **Prefix-Frozen Conditional-IIA (`Track 2B`)**: Exact conditional martingale expectation $= 1$ and time-uniform $1/[N n(n+1)]$ escape CP validated.
- **2B Full-Log Spatial Cost**: Validated under pre-fixed coordinates/kernel/landmarks + union-bound $\delta$ split.
- **50/50 Prefix Breakthrough (`6 Pro` Live Dev Probe)**: Moving Track 2B prefix split from `20/80` to `50/50` on E2 dev `5000..5003` drops suffix escape rate from `39.2%–40.0%` to `10.8%–11.2%` while keeping `~204k` effective conditional hits, cutting seed `5000` task `0` Coarse Track 2B width by **`-54.3%`** (`140.55 -> 64.24`, beating known-adjacency tabular `128.23` by `2x`!).

## 2. Accepted Round 2 Remediation Plan (`B-01..B-10`)
1. **Surgical Code Fixes (`Codex workspace-write`, allowed scope ONLY `kriging_green_certificates/` + `test_kriging_green_certificates.py`)**:
   - `B-01` (P0): Provably conservative radius-graph candidate superset (inflated KD-tree screen + exact certified lower-bound distance pruning, retaining all boundary-uncertain edges; fallback to 1-step if unverifiable).
   - `B-02` (P0): Compute `U_global` Böhning curvature over the **entire** mathematical model support (never filtering by `p_ref_e > 0`), log-space probability/mass enclosures, immediate fallback to `U_row` on any unenclosed/non-finite intermediate.
   - `B-03` (P0): Default missing `rho_unobs_hi` on unknown-support Row-KL tables to `1.0` (or reject cleanly); never silently set `0.0` unless full support is certified.
   - `B-04` (P0): Scaled, outward-rounded Euclidean norms & sums-of-squares in BOTH pointwise and occupancy-weighted cost propagation (fallback to KT/`[q_min, q_max]` if unverifiable).
   - `B-05` & `B-06` (P0/P1): Reformulate cost theorem contract explicitly to the directly-used **Finite-Feature Existence Assumption** ($\exists w: \|w\|_2 \le B_q, |q^*(i) - q_{\mathrm{mid}} - \psi_i^\top w| \le B_q\tau_i + \varepsilon_{\mathrm{gen}, i}$ with binary64 generation pad; full-RKHS norm as sufficient condition); use `None` for default `B_q`/`B_theta` (never silently overriding caller values like `B_theta=2.0`); log active effective hyperparameters; frame GoF strictly as a falsifiable misspecification detector.
   - `B-07` (P1): Add matched-information comparators (`regime_0_tabular_multistep_known` for 2A, `regime_0_tabular_multistep_radius` for 2B), add configurable `prefix_frac` (`0.20` and `0.50` paired dev ablation on E2 `5000..5003`), and log same-policy attribution (`tabular-row U`, `struct-row U`, `coupled U_global` on identical candidate policies, plus `1-step`, `tab-multi`, `L_direct`, `L_row`).
   - `B-08` (P1): Pre-register **8 brand-new untouched E2 confirmation maps** (disjoint from BOTH dev `5000..5007` and Option A's historical `green_row_replan_holdout_20261128`, keeping Option A's 8 maps only as an optional historical paired replay), using `6 Pro`'s primary endpoint ($R_m = \overline{W}_{m,\mathrm{2A}}/\overline{W}_{m,\mathrm{tab,known}} < 0.50$ on $\ge 7/8$ maps, exact sign test $p = 9/256 = 0.03516$).
   - `B-09` & `B-10` (P1/P2): Bind `precomputed_lower` strictly to `(map, dataset, s0, goal_mask, config)` digests; seal candidate/deployed policy CSRs & certificate components before independent verifier unlocks `(P*, q*)`; record actual improvement rounds and separate single-query / shared-lower / offline times.
2. **Round 2 Verification & Pre-Confirmation Gate**:
   - Add regression tests for ALL four `6 Pro` counterexamples (`B-01..B-04`) + `B-06` + `B-09` -> `pytest -W error` + `reproduce/run.py check` -> regenerate full dev benchmark (including 4-map `50/50` vs `20/80` Track 2B ablation & matched-information attribution) -> commit & push -> dual sign-off (`Codex read-only` + `ChatGPT Web 6 Pro Max`) -> `loop_controller.py record-round` -> `loop_controller.py check-pre-experiment ... --experiment-tier confirmation` (`allowed: true`) -> execute brand-new 8-map E2 Confirmation!
