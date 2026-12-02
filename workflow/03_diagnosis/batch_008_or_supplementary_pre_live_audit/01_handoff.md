# Pre-Live-Experiment Review Handoff: Operations Research Supplementary Experiment Suite (`67e593f`)

- **Public Repository**: `https://github.com/erzhu419/Auditable-Coarse-to-Fine-Quotient-Planning`
- **Branch**: `feat/green-kriging-control-1a`
- **Pushed Commit SHA**: `67e593f241da925e728a56a6ba1e098a0595ca5c` (tree `4130e063f2a01a1beb6851d5a22478d4549449b2`)
- **Diff from Round 7 (`code_stage_complete` `a3c3b12`)**: Strictly **8 newly created files** (`learned_portal_phase3/or_supplementary/*.py` + `tests/test_or_supplementary.py`, `3,769` lines). **ZERO modifications** to any frozen Phase-I/II/III, Option A, or Option B (`7a103e9`) source file or retained confirmation ledger (`run_option_b_confirmation._configuration()` verified `CONF_OK 11 16` byte-identical).

## 1. Strategic Context (Operations Research Tier-S Reconstruction)

Following our Round 7 dual-model `code_stage_complete` sign-off on the fresh 8-map 3D confirmation (`a3c3b12`, `43,968/43,968 PASS`, `8/8` primary width ratio $R_m < 0.50$, $p = 1/256$), we are reconstructing the unified SPQL + Kriging–Green methodology as a flagship INFORMS *Operations Research* manuscript (`paper_or/main_or.tex` + `paper_or/ecompanion_or.tex`, calibrated against `E1` Nilim & El Ghaoui 2005 *OR*, `E2` Goyal & Grand-Clément 2023 *MOR*, and `D1–D6` including Grand-Clément, Petrik & Vieille 2026 *OR*).

Before running our ~1.7-hour local 8-core supplementary experiment suite (`large_sweep`), we built **4 isolated, non-destructive OR supplementary experiments** directly closing the 4 exact gaps an *Operations Research* referee would demand:

1. **Exp 1 (`exp1_radius_false_positives.py`) — Unknown-Adjacency `Track 2B` ($50/50$) Stress Test at $r_{\max} = 1.50\,h_{\text{grid}}$**:
   - *Gap closed*: On the 8 confirmation maps, $r_{\max} = 1.05h$ coincided element-wise with true support (`803,673` edges, `0` diff).
   - *Protocol*: Evaluates the exact frozen `7a103e9` `Track 2B` ($50/50$ prefix-frozen Conditional-IIA + suffix/full-log escape intersection) vs. matched `tabular_multistep_radius` on E2 dev maps `5000..5003` (`96` tasks) at $r_{\max} \in \{1.05h, 1.50h\}$. At $1.50h$, each map injects `160,708–163,030` directed false-positive candidate edges (`>50%` false positives, `0` missed true edges, including `12–20` wall-blocked diagonals whose axial 2-hop paths are also blocked), while prefix-frozen $O_1(i)$ retains `0` false-positive edges.
2. **Exp 2 (`exp2_or_fulfillment_network.py`) — Non-Spatial OR Domain: Six-Hub Stochastic Order-Fulfillment & Consolidation Routing SSP**:
   - *Gap closed*: *Operations Research* reviewers expect an operational network domain beyond spatial cave grids.
   - *Protocol*: `4` independently seeded 6-hub stochastic fulfillment SSPs (`seeds 7000..7003`, $N = 2{,}573\text{–}2{,}593$ operational states `(zone, congestion_tier, stage, service_tier)`, `54` sparse inter-hub dock portals disconnecting 6 hub components, `240,000` transitions, `16` cross-hub OD queries/network = `64` queries). Evaluates `PlugIn_CE`, `Tabular_Multistep_Known`, `Tabular_Multistep_Radius`, `RowKL_OptionA`, `Track2B_5050_Radius`, and `Track2A_Known` (`PQ` & `FS`) + same-policy occupancy attribution + post-seal cost/transition witnesses (verified 100% passing across all 4 seeds!). Note transparently that on these networks the public radius also recovers exact topology (so Exp 1 carries the false-positive radius claim while Exp 2 carries non-spatial OR domain transfer).
3. **Exp 3 (`exp3_conservatism_and_gap.py`) — Price-of-Conservatism Pareto, Counterfactual Gap Attribution, & Multi-Query Amortization**:
   - **(3A)**: Sweeps Full-Res `improvement_rounds ∈ {0, 1, 2}` and Coarse-SPQL `polish_rounds ∈ {0, 1}` on E2 dev `5000..5003` (`96` tasks) to trace the exact $(U, J, \text{MAP\%})$ frontier explaining why `PQ-KG-Known` (`J = 20.24`) beats `FS-KG-Known` (`J = 26.43`) in deployed cost.
   - **(3B)**: Holds each deployed policy fixed and evaluates exact outward-rounded counterfactual bounds (`U_cost_only` via exact true-kernel KL + certified occupancy cost bound; `U_trans_only`; `U_joint`; `L_cost_only`; `L_trans_only`; `L_joint`) separating cost vs. transition uncertainty (separating true-oracle soundness checks from empirical cross-relaxation ordering diagnostics).
   - **(3C)**: Computes $K \in \{1, 5, 10, 24, 50, 100, 250, 500\}$ query amortization from the pinned fresh-8 `summary_verified.json` (SHA-256 `d012f963...` verified!) and measured dev timings.
4. **Exp 4 (`exp4_prior_misspecification.py`) — Complexity-Bound $(B_q, B_\theta)$ Misspecification & GoF Fail-Safe Sweep**:
   - *Gap closed*: Direct analog of Nilim & El Ghaoui (2005, §8.4).
   - *Protocol*: Sweeps $\gamma_{\mathrm{prior}} \in \{0.25, 0.50, 0.75, 1.00, 1.50, 2.00\}$ scaling $(B_q, B_\theta)$ on smooth E2 `5000` (`24` tasks) and adversarial piecewise-cliff `9100` (`24` tasks) for `Track 2A` & `Track 2B` (`PQ` & `FS`), verifying `0` zero-slack oracle violations across every $\gamma_{\mathrm{prior}}$, clean GoF fallback on under-specification/cliff, and persistent tightening under conservative over-specification ($\gamma_{\mathrm{prior}} \in \{1.5, 2.0\}$).

## 2. Codex Tier-1 Audit & Hardening Summary (`06b55eb -> 67e593f`)

Our first Codex `read-only` audit caught 3 true P0s (`P0-1` fail-closed verifier for nonfinite/NaN bounds & candidate claims; `P0-2` explicit `undecided_checks` propagation for `PlugIn_CE`; `P0-4` replacing zero-radius KL ball in Exp 3B `cost_only` with exact outward-rounded true-kernel KL enclosing exact-rational `P_true` on 100% of rows across seeds `5000..5003`) + 4 P1s (`P1-1..P1-4`). All 7 items were fixed in `67e593f`, verified by `30/30` passing unit tests (`pytest -q -W error tests/test_or_supplementary.py`), `2,110` zero-slack smoke oracle checks (`0` violations, `0` undecided), and independent fresh Codex `read-only` re-audit (attached in `02b_codex_reaudit.md`).

## 3. Specific Questions for ChatGPT `6 Pro` Pre-Live-Sweep Gate

Please inspect commit **`67e593f`** directly on GitHub (`learned_portal_phase3/or_supplementary/*` and `tests/test_or_supplementary.py`) and advise strictly on:
1. Are there any remaining **P0** mathematical, statistical, data-leakage, or oracle-validity flaws in Exp 1–4 that would invalidate running the ~1.7-hour full 8-core sweep (`large_sweep`) and reporting the verified results in *Operations Research*?
2. Are the exact claim boundaries of Exp 1 (`1.50h` false-positive edges on frozen `7a103e9` Track 2B), Exp 2 (6-hub OR fulfillment network transfer), Exp 3 (Pareto + counterfactual attribution + amortization), and Exp 4 ($\gamma_{\mathrm{prior}}$ misspecification sweep) clean and defensible against a hostile *Operations Research* referee?
3. Conclude with a clear gate verdict (`APPROVED_FOR_LARGE_SWEEP` vs. `NEEDS_FIX`) and exact `P0` / `P1` counts.
