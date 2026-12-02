# Coupled lower verification audit · `91168f1`

**VERDICT: NEEDS_FIX**  
**P0=0, P1=2, P2=0**

1. **P1 · Incomplete spectral retention.** All ten seeds have retained \(d_{\rm eff}(P)\) and top-three energy. Per-seed \(d_{\rm eff}(q)\) and top-\(k\) energy for \(k=1,2,4\) are absent. The retained spectral fields reproduce every spectral cell in Table 4 exactly at the report’s precision. [Retained JSON](</home/erzhu419/mine_code/Auditable Coarse-to-Fine Quotient Planning/retained_evidence/or_r1_upgrades_v1/coupled_lower/coupled_lower_and_prop5_summary.json:24>) · [Spectral writer](</home/erzhu419/mine_code/Auditable Coarse-to-Fine Quotient Planning/learned_portal_phase3/or_r1_upgrades/coupled_lower_bound.py:1661>)
2. **P1 · All-zero `alpha` return value.** The two-state probe produced internal `L_poly = -inf` at both vertices and `L_coupled = L_intersect = 4.028992879146081`. The status correctly reports `polytope_fallback_to_intersect`, and the vertex values contain only `-inf`. The caller receives `L_poly = None` because `finite_or_none` converts the sentinel, so the requested return-value check fails. [All-zero branch and return](</home/erzhu419/mine_code/Auditable Coarse-to-Fine Quotient Planning/learned_portal_phase3/or_r1_upgrades/coupled_lower_bound.py:882>)

## Checks passed

- Both manifest-listed files matched SHA-256 and covered the complete payload roster. The manifest and payloads are working-tree evidence. The retained source digest matched the current file and the `91168f1` Git blob, `8c82435d4a8103c566d30b47c503a61e289b51bd7cafcf952ea2461769e704ef`. Retained and local probe versions matched for NumPy **2.2.6**, SciPy **1.15.3**, and mpmath **1.3.0**. [Manifest](</home/erzhu419/mine_code/Auditable Coarse-to-Fine Quotient Planning/retained_evidence/or_r1_upgrades_v1/coupled_lower/sha256_manifest.json>) · [Provenance](</home/erzhu419/mine_code/Auditable Coarse-to-Fine Quotient Planning/retained_evidence/or_r1_upgrades_v1/coupled_lower/coupled_lower_and_prop5_summary.json:6865>)
- All **64 lower records** and **192 Proposition 5 records** were present with complete query coverage. Interval comparisons gave **1,024 passes, 0 violations, 0 undecided**. That includes 256 lower checks and 768 Proposition 5 checks, of which 192 were tabular \(+\infty\) checks. The 16 U-Corridor truth intervals were regenerated in memory. Cost and transition witnesses passed for **10/10 seeds each**. Every reported aggregate matched the independent recomputation at the displayed precision. [Retained report](</home/erzhu419/mine_code/Auditable Coarse-to-Fine Quotient Planning/retained_evidence/or_r1_upgrades_v1/coupled_lower/coupled_lower_and_prop5_report.md>)
- **Short SVD passed.** A live planner with `D_ext.shape == (3, 5)` and requested `k = 4` returned `k = 3` and a finite certificate without `ValueError`. The in-memory probes used a stub only for the unused plotting imports. [SVD guard](</home/erzhu419/mine_code/Auditable Coarse-to-Fine Quotient Planning/learned_portal_phase3/or_r1_upgrades/coupled_lower_bound.py:778>)
- **Frozen boundary passed.** The four core tracked trees matched `7a103e9`, and `or_supplementary` matched `4b01976`, at both the audited commit and in the tracked working tree. The working tree also contains seven untracked TeX build outputs under `quotient_phase2/sisc_submission`. The independently recomputed Phase 3 digest was `ea0a30102cec70ee198581aed882cad634b73a12579de5a64ef73c6c03a5ec04`. [Package digest algorithm](</home/erzhu419/mine_code/Auditable Coarse-to-Fine Quotient Planning/learned_portal_phase3/__init__.py:103>)

## Table 4

| Domain | \(p_\theta\) | \(d_{\rm eff}(P)\) | Top-3 energy | Queries | \(V^*\) | \(L_{\rm base}\) | \(L_{\rm intersect}\) | \(L_{\rm coupled}\) | Gain | Transition gap closed |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| U-Corridor | 3 | 1.93 | 100.0% | 16 | 39.754 | 19.255 | 19.274 | 20.743 | +1.488 | 34.3% |
| Six-Hub Fulfillment | 49 | 38.36 | 14.6% | 32 | 23.533 | 11.689 | 11.749 | 11.749 | +0.0607 | — |
| 3D Multi-Chamber | 49 | 39.44 | 13.2% | 16 | 13.898 | 4.016 | 4.030 | 4.030 | +0.0139 | — |

## EC.5 per-seed means

Gap percentages average the query-level ratios. Both structural witnesses passed on every row.

| Domain | Seed | Queries | \(V^*\) | \(L_{\rm base}\) | \(L_{\rm intersect}\) | \(L_{\rm coupled}\) | Gain | Transition gap closed | Total gap closed | \(d_{\rm eff}(P)\) | Top-3 energy |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| U-Corridor | 9000 | 4 | 39.3684 | 18.3370 | 18.3806 | 19.9062 | 1.5692 | 35.1813% | 7.4805% | 1.9119 | 100.000% |
| U-Corridor | 9001 | 4 | 40.5065 | 20.2914 | 20.2914 | 21.6974 | 1.4059 | 31.4322% | 6.9067% | 2.0358 | 100.000% |
| U-Corridor | 9002 | 4 | 40.0028 | 19.8612 | 19.8612 | 21.2933 | 1.4321 | 33.6875% | 7.1162% | 1.9334 | 100.000% |
| U-Corridor | 9003 | 4 | 39.1368 | 18.5314 | 18.5639 | 20.0746 | 1.5432 | 36.8523% | 7.5416% | 1.8300 | 100.000% |
| Fulfillment | 7000 | 8 | 21.5206 | 10.5138 | 10.6066 | 10.6066 | 0.0928 | — | — | 38.4322 | 14.621% |
| Fulfillment | 7001 | 8 | 25.7838 | 12.1922 | 12.2654 | 12.2654 | 0.0732 | — | — | 38.5210 | 14.351% |
| Fulfillment | 7002 | 8 | 23.9680 | 12.4647 | 12.5171 | 12.5171 | 0.0524 | — | — | 38.3363 | 14.790% |
| Fulfillment | 7003 | 8 | 22.8582 | 11.5839 | 11.6085 | 11.6085 | 0.0246 | — | — | 38.1687 | 14.597% |
| 3D | 5000 | 8 | 14.9033 | 4.2344 | 4.2488 | 4.2488 | 0.0145 | — | — | 39.3894 | 13.187% |
| 3D | 5001 | 8 | 12.8923 | 3.7977 | 3.8111 | 3.8111 | 0.0134 | — | — | 39.4817 | 13.285% |

## Proposition 5

| Domain | Policy class | Binding rows | \(J_{\rm true}\) | Tabular \(+\infty\) | \(U_{\rm struct,row}\) | \(U_{\rm global}\) | \(U\) reduction | \(U-J\) reduction | Violations |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Fulfillment | Expediting cap 1.5× | 87.0% | 40.816 | 32/32 | 69.776 | 62.724 | 9.33% | 22.4% | 0 |
| Fulfillment | Expediting cap 2.0× | 55.2% | 28.109 | 32/32 | 46.407 | 41.624 | 9.78% | 24.9% | 0 |
| Fulfillment | Blocked-corridor curfew | 99.5% | 60.316 | 32/32 | 99.493 | 83.481 | 14.75% | 40.3% | 0 |
| Fulfillment | Conservative blend, \(\beta=0.35\) | 100.0% | 26.620 | 32/32 | 44.225 | 39.802 | 9.20% | 23.2% | 0 |
| 3D | Expediting cap 1.5× | 48.6% | 15.317 | 16/16 | 48.041 | 34.718 | 26.43% | 38.8% | 0 |
| 3D | Expediting cap 2.0× | 12.2% | 14.188 | 16/16 | 40.641 | 30.001 | 24.80% | 38.1% | 0 |
| 3D | Blocked-corridor curfew | 99.2% | 169.944 | 16/16 | 341.044 | 259.992 | 22.95% | 47.1% | 0 |
| 3D | Conservative blend, \(\beta=0.35\) | 100.0% | 15.663 | 16/16 | 53.188 | 38.023 | 26.82% | 38.1% | 0 |