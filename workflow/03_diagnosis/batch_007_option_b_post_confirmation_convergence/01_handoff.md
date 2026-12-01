# Round 7 Post-Confirmation Convergence Handoff (`01c4021`, Fresh 8-Map E2 Confirmation: **PASS 8/8**)

## 1. Complete Provenance & Immutable Hash Chain
- **Public Repository**: `https://github.com/erzhu419/Auditable-Coarse-to-Fine-Quotient-Planning`
- **Branch**: `feat/green-kriging-control-1a`
- **Dual-Signed Code Commit (`S1`)**: `7a103e9bdfb3a5e0eabdb8eb1557dfce1ab4f905` (tree `42e024debbdd6613662b8810440bb2eedc3be28a`; Codex `PASS_CLEAN` + ChatGPT `6 Pro` `READY_FOR_CONFIRMATION`)
- **Metadata-Only Launch Commit (`S2`)**: `c5b61d43bfb27a8ad65ef1ef74f3ff5e2f6ba857` (parent `7a103e9`, tree `f87f75ad5daf6e691c3d159c5bd1d67a38be0f79`; strictly 6 regular-file `workflow/*.{json,md}` files; zero code diff)
- **Archived Confirmation Evidence Commit**: `01c4021afdef5d3379445c1e3510ac5988bb917d` (parent `c5b61d4`, tree `6b42d40fd840c4be7e3c3884be808e4406cf6060`; 22 JSON/MD files in `retained_evidence/green_kriging_option_b_e2_confirmation_fresh8/` + `custodian_pins.json`; zero `.py` or frozen-baseline modifications since `7a103e9`; the 8 ~315 MB `map_*_sealed_policies.json.gz` files stay locally archived and were verified by SHA-256 against `sealed_manifest.json`).
- **Execution Environment**: Executed once end-to-end (`freeze -> pin PROTOCOL_SHA -> execute --max-workers 8 -> pin GATE_SHA & MANIFEST_SHA -> verify --max-workers 8` with all 3 custodian pins) from a clean detached worktree `/tmp/acfqp_confirm_c5b61d4` after `loop_controller.py check-pre-experiment --experiment-tier confirmation` exited `0` (`allowed: true`, `changed_code_lines: 0`, `dirty_code_lines: 0`).
- **External Custodian Digests (`custodian_pins.json`)**:
  - `PROTOCOL_SHA`: `f5f744e85d2fb067376198f29449b49bede5bce64c588194912ae19ad0f31c91` (pinned `2026-12-01T18:00:25Z` prior to `execute`)
  - `GATE_SHA`: `3243e86673eb6f6ef6d7c10bfdd43669a43770b1b9c7f42a2f8b786ac7baad9c` (pinned `2026-12-01T18:38:00Z` prior to `verify`)
  - `MANIFEST_SHA`: `51952d72c6f20ea459a35afa2c013279696ffb726444d050bf69cda15aa53f1a` (pinned `2026-12-01T18:38:00Z` prior to `verify`)
  - First `verify` exit code: **`0`**, stdout: **`PASS`** (`2026-12-01T18:51:46Z`)
  - `summary_verified.json` SHA-256: `d012f963a689303eac91d2dabaaeb5f88e45f18fbc9ee0c009f8c4a1f02c2bb6`
  - `REPORT_OPTION_B_CONFIRMATION.md` SHA-256: `72b5f0e635520dc7434549fca928e822bf7af24da90146c5b0646df5229c7383`

## 2. Headline Pre-Registered Confirmation Results (8 Brand-New Untouched E2 Maps × 24 Tasks = 192 Tasks)
- **Overall Confirmation Status**: **`PASS`** (`full_roster_valid = True`, **`43,968 PASS · 0 UNDECIDED · 0 VIOLATION · 0 integrity_errors`**).
- **Unique Primary Endpoint** (`Coarse-SPQL regime_b2_track2a` vs `Coarse-SPQL regime_0_tabular_multistep_known`):
  - **Wins strictly `< 0.50`**: **`8/8`** independent maps (`R_m ∈ [0.18232752, 0.19251756]`, every single map `< 0.20`!).
  - **Exact one-sided sign-test $p$-value**: **`1/256 = 0.00390625`** (pre-registered threshold: $\ge 7/8$, $p = 9/256 = 0.03515625$).
  - **Equal-weight mean map ratio**: **`0.18948454`** (**`-81.1%`** width reduction).
  - **Pooled Coarse-SPQL mean width**: **`38.659`** (`Track 2A`) vs **`204.192`** (`tabular_multistep_known`) — **5.28× tighter**.

### Pooled Secondary Endpoints Across All 192 Unseen Cross-Room Tasks ($V^* = 19.065$)
| Method | Mode | Verified | $J$ | Regret | $U - J$ | $L_{\text{direct}}$ | $L_{\text{row}}$ | $U$ | $W = U - L$ | MAP sel. | Lower/Global/RR fallbacks |
| --- | --- | :---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | :---: |
| `regime_0_tabular` | Full-Res | 192/192 | 49.787 | 30.723 | 131.325 | 0.026 | 0.026 | 181.112 | 181.086 | 0.0% | 192 / 0 / 0 |
| `regime_0_tabular` | Coarse-SPQL | 192/192 | 62.876 | 43.812 | 142.478 | 0.026 | 0.026 | 205.354 | 205.328 | 0.0% | 192 / 0 / 0 |
| `tabular_multistep_known` | Full-Res | 192/192 | 49.787 | 30.723 | 131.325 | 0.413 | 1.162 | 181.112 | 179.950 | 0.0% | 0 / 0 / 0 |
| `tabular_multistep_known` | Coarse-SPQL | 192/192 | 62.876 | 43.812 | 142.478 | 0.413 | 1.162 | 205.354 | 204.192 | 0.0% | 0 / 0 / 0 |
| `tabular_multistep_radius` | Full-Res | 192/192 | 49.819 | 30.754 | 131.803 | 0.411 | 1.161 | 181.621 | 180.461 | 0.0% | 0 / 0 / 0 |
| `tabular_multistep_radius` | Coarse-SPQL | 192/192 | 62.913 | 43.848 | 143.053 | 0.411 | 1.161 | 205.966 | 204.805 | 0.0% | 0 / 0 / 0 |
| `option_a_row_replan_2round` | — | 192/192 | 45.255 | 26.190 | 130.420 | — | 0.026 | 175.674 | 175.648 | — | 0 / 0 / 0 |
| **`regime_b2_track2a`** | Full-Res | 192/192 | 26.435 | 7.370 | 15.070 | 4.373 | 5.213 | 41.505 | **36.292** | 2.6% | **0 / 0 / 0** |
| **`regime_b2_track2a`** | **Coarse-SPQL** | **192/192** | **20.241** | **1.177** | 23.631 | 4.373 | 5.213 | 43.872 | **38.659** | **86.5%** | **0 / 0 / 0** |
| **`regime_b2_track2b` (50/50)** | Full-Res | 192/192 | 57.397 | 38.333 | 40.077 | 1.740 | 0.266 | 97.474 | **95.734** | 0.0% | **0 / 0 / 0** |
| **`regime_b2_track2b` (50/50)** | Coarse-SPQL | 192/192 | 52.194 | 33.129 | 61.561 | 1.740 | 0.266 | 113.755 | **112.015** | 0.0% | **0 / 0 / 0** |
| `plugin_ce_full_graph` (uncert.) | — | 192/192 | 36.556 | 17.491 | — | — | — | — | — | — | 0 / 0 / 0 |

- **Key Secondary Highlights**:
  - **Coarse-SPQL Track 2A vs Option A RowReplan**: pooled width ratio **`0.2201`** (`-78.0%`), **`ΔJ = -25.013`** (8/8 maps faster regret drop; beats even **uncertified** `PlugIn_CE` `36.556` by `16.31` cost units, `-93.3%` regret!).
  - **Track 2B (Radius-Only, 0 known support, frozen 50/50 split)**: **8/8 maps** strictly tighter than matched `tabular_multistep_radius` (`ratio = 0.5469` Coarse, `0.5305` Full; `-45.3%` / `-47.0%` width; Coarse `J = 52.194` vs `62.913` tabular; `0/8` GoF fallbacks, `0/192` lower/global fallbacks).
  - **Same-Policy Occupancy Attribution (192 tasks, Track 2A deployed policy)**:
    - Coarse-SPQL: `U_tabular_row = ∞` on 192/192 -> `U_struct_row = 69.6827` -> **`U_global = 43.8724`** (**`-37.04%`** from cross-state occupancy coupling alone on the identical deployed policy!).
    - Full-Res: `U_tabular_row = ∞` on 192/192 -> `U_struct_row = 54.3910` -> **`U_global = 41.5048`** (**`-23.69%`** from occupancy coupling alone!).

### Post-Seal Structural Existence Witnesses (All 8 Fresh E2 Maps — From `summary_verified.json`)
- **Finite-Feature Cost Contract (`B_q = 0.50`)**: **8/8 PASS** for both Track 2A & 2B (`w_norm_hi ∈ [0.4342, 0.4385] <= 0.50`, `max_tail_ratio ∈ [6.01%, 7.82%]`, `0/8` cost GoF fallbacks).
- **Finite-Feature Transition Contract (`B_theta = 1.30`, `eps_logit_inf = 0.028`)**: **16/16 PASS** (`0/8` transition GoF fallbacks):

| Map seed | 2A passed | 2A `whitened_norm_hi` | 2A `max_abs_logit_residual_hi` | 2B passed | 2B `whitened_norm_hi` | 2B `max_abs_logit_residual_hi` |
| --- | :---: | ---: | ---: | :---: | ---: | ---: |
| 2111130386 | True | 0.574059 | 0.020199 | True | 0.574679 | 0.020240 |
| 387613768 | True | 0.587250 | 0.025512 | True | 0.587019 | 0.025539 |
| 1175961594 | True | 0.584684 | 0.024411 | True | 0.584076 | 0.023480 |
| 576794867 | True | 0.590810 | 0.024463 | True | 0.590488 | 0.024582 |
| 311023027 | True | 0.599625 | 0.022335 | True | 0.599425 | 0.022145 |
| 2146205772 | True | 0.605526 | 0.025138 | True | 0.604813 | 0.025413 |
| 1881862522 | True | 0.610991 | 0.024217 | True | 0.610848 | 0.024128 |
| 1386095214 | True | 0.597498 | 0.023424 | True | 0.597122 | 0.023756 |

## 3. Codex Tier-1 Independent Post-Confirmation Audit (`02_codex_audit.md`) & Neon Triage
- Codex independently verified **29/29 SHA-256 hashes** (including all 8 local ~315 MB `.json.gz` policy archives), provenance `7a103e9 -> c5b61d4 -> 01c4021` (0 `.py`/frozen edits), all 24 stream seeds, **43,968 PASS / 0 UNDECIDED / 0 VIOLATION / 0 integrity errors**, exact numeric match against `summary_verified.json` and all 297 Markdown rows, and all 16 `passed: true` transition witnesses in JSON.
- Codex's sole finding was that the frozen pre-registered renderer `verify_option_b_confirmation.py:_report` omits the 16 transition witnesses from the Markdown table (while recording all 16 in `map_*_verified.json` and `summary_verified.json`). **Neon downgraded this to P2 (non-blocking presentation note)** to keep the sealed confirmation verifier and `REPORT_OPTION_B_CONFIRMATION.md` hash chain 100% untouched.

## 4. Question for ChatGPT Web `6 Pro` Max
Please conduct the final post-confirmation review of `01c4021` (`REPORT_OPTION_B_CONFIRMATION.md`, `summary_verified.json`, `custodian_pins.json`, `02_codex_audit.md`):
1. Are the confirmation provenance, zero-slack verification (`43,968/43,968 PASS`, `0` violations/undecided/errors), primary endpoint (`8/8`, $p=0.00390625$, $R=0.1895$), and secondary claims (`Track 2A`, `Track 2B`, same-policy attribution, structural witnesses, honest caveats on $W \le 0.15$ and offline/query latency) scientifically sound and **ready to close Code Hub (`code_stage_complete`)** for the Phase-III SPQL manuscript?
2. What exact claim boundaries / caveats should we preserve verbatim when updating the SPQL manuscript (`NEURIPS_MANUSCRIPT_DRAFT.md`) in the next Paper Loop stage?
