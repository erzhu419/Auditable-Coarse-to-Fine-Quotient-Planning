# Round 7 Final Code Hub Convergence Decision (`01c4021` — `code_stage_complete`)

## 1. Immutable Confirmation Provenance
- **Dual-Signed Code Commit (`S1`)**: `7a103e9bdfb3a5e0eabdb8eb1557dfce1ab4f905` (tree `42e024debbdd6613662b8810440bb2eedc3be28a`).
- **Metadata-Only Launch Commit (`S2`)**: `c5b61d43bfb27a8ad65ef1ef74f3ff5e2f6ba857` (parent `7a103e9`, tree `f87f75ad5daf6e691c3d159c5bd1d67a38be0f79`).
- **Archived Confirmation Evidence Commit**: `01c4021afdef5d3379445c1e3510ac5988bb917d` (parent `c5b61d4`, tree `6b42d40fd840c4be7e3c3884be808e4406cf6060`; 0 `.py` or frozen-baseline changes since `7a103e9`).
- **Custodian Digests (`batch_006/custodian_pins.json`)**:
  - `PROTOCOL_SHA`: `f5f744e85d2fb067376198f29449b49bede5bce64c588194912ae19ad0f31c91`
  - `GATE_SHA`: `3243e86673eb6f6ef6d7c10bfdd43669a43770b1b9c7f42a2f8b786ac7baad9c`
  - `MANIFEST_SHA`: `51952d72c6f20ea459a35afa2c013279696ffb726444d050bf69cda15aa53f1a`
  - `summary_verified.json`: `d012f963a689303eac91d2dabaaeb5f88e45f18fbc9ee0c009f8c4a1f02c2bb6`
  - `REPORT_OPTION_B_CONFIRMATION.md`: `72b5f0e635520dc7434549fca928e822bf7af24da90146c5b0646df5229c7383`

## 2. Dual-Model Post-Confirmation Audit & Disposition Record
- **Tier-1 Codex (`gpt-6.2-sol xhigh`, `02_codex_audit.md`)**:
  - Verified **29/29 SHA-256 digests** (5 top-level artifacts + 16 manifest files including all 8 local ~315 MB `*_sealed_policies.json.gz` archives + 8 `map_*_verified.json`), provenance `7a103e9 -> c5b61d4 -> 01c4021`, all 24 disjoint stream seeds (`>= 1,000,000`), exact numeric match against `summary_verified.json` and all 297 Markdown data rows, **43,968 PASS · 0 UNDECIDED · 0 VIOLATION · 0 integrity errors**, 8/8 maps $R_m \in [0.18232752, 0.19251756] < 0.50$ ($p = 1/256 = 0.00390625$, equal-weight mean $0.18948454$), and 16/16 `passed: true` post-seal transition witnesses in JSON.
  - Original Tier-1 Verdict: `NEEDS_SURGICAL_FIX` (`0 P0, 1 P1`) solely because the frozen pre-registered renderer `verify_option_b_confirmation.py:_report` omits the 16 transition witnesses from the Markdown table (reproducing the omission byte-for-byte).
- **Neon Triage Disposition**:
  - Downgraded Codex's Markdown-table omission finding to **P2 (non-blocking presentation note)** to preserve the immutable pre-registered verifier and sealed confirmation report hash chain. All 16 verified transition witnesses are archived in `map_*_verified.json`, `summary_verified.json`, and `batch_007/01_handoff.md`.
- **Tier-2 ChatGPT Web `6 Pro` Max (`03_web_diagnosis.md`, `model_downgrade_suspected=false`, `587.6s`)**:
  - Explicitly concurred with Neon's P2 downgrade, independently reconstructed all 8 maps, 460k passive logs/map, and 24 tasks/map from the public seeds on GitHub, verified all input fingerprints and all 16 transition witnesses (`16/16 PASS`), verified all 21/21 public SHA-256s, and issued **`code_stage_complete`** (`0 P0, 0 P1`).

## 3. Six Mandatory Manuscript Claim Boundaries (Carry Verbatim Into Paper Loop)
1. **Relative width vs. absolute $W \le 0.15$ threshold**: Coarse Track 2A cuts mean width by 81.05% (equal-weight map ratio `0.1895`, pooled `38.659` vs `204.192`) with mean deployment cost `20.241` and regret `1.177`, while $W \le 0.15$ remains **0/192** across all certified arms — state both in the same result paragraph.
2. **Track 2A (known collision support) vs. Track 2B (radius-only)**: Primary endpoint belongs to known-support Track 2A (coordinates + known binary collision adjacency + spatial basis). Track 2B (coordinates + public $1.05 h$ radius, 50/50 split) is secondary: pooled width ratios `0.54693` (Coarse) / `0.53050` (Full), `8/8` maps improved, `0/8` below `0.50`; note explicitly as a limitation that on these 8 E2 maps the $1.05 h$ radius graph coincides element-wise with the true support (803,673 directed edges, 0 difference). Scope *Without Geometric Priors* strictly to original coordinate-free SPQL.
3. **Distinct statistical units**: $\delta=0.05$ is per-map, per-certified-method (shared model event over 24 tasks, candidates, and deployed policy; no 8-map family-wise 95% guarantee). Sign test $n = 8$ maps ($p = 1/256 = 0.00390625$). 192 tasks share map/log; 43,968 is the exact audit check count (`6,144` lower + `23,232` upper + `7,296` support/properness + `7,296` optimality compatibility).
4. **Same-policy attribution explains upper bounds only**: Fixing deployed Track 2A policy hashes, global occupancy coupling cuts mean upper bound from `69.683 -> 43.872` (`-37.04%`, Coarse) and `54.391 -> 41.505` (`-23.69%`, Full), while tabular row-wise fails (`∞`) on 192/192 tasks. Cross-method $J$ gaps vs. Option A / PlugIn CE are fixed-budget mean cost differences (single 460k budget, not regret-rate claims).
5. **Post-seal structural witnesses**: Finite-basis existence checks on this 8-map batch (`cost`: 8/8 pass, max `w_norm_hi = 0.438516 <= 0.50`; `transition`: 16/16 pass, max `whitened_norm_hi = 0.610991 <= 1.30`, max logit residual `0.025539 <= 0.028`; Track 2B transition witness is conditional on the prefix-observed neighborhood). Transfer to new environments requires corresponding structural premises; transition witness is diagnostic and outside the frozen `PASS` predicate.
6. **Full single-query & initialization cost**: Coarse 2A offline init `51.482 s`, single-query `12.329 s` (known tabular `10.119 s` / `4.494 s`); Coarse 2B `36.548 s` / `15.531 s` (radius tabular `12.186 s` / `5.425 s`). Amortized query splits shared lower bound 50/50 across Full & Coarse and excludes offline init.

## 4. Final Action
Close Code Hub (`code_stage_complete`, `goal_achieved = True`) and stand ready to launch the Phase-III SPQL Paper Loop (`paper-writing-relay`) upon user confirmation.
