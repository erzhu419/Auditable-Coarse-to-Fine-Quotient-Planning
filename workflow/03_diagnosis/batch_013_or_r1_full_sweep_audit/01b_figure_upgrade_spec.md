**Two evidence gaps affect the Revision‑1 figures.** The requested Exp 6 timing JSON is absent from this checkout. The Exp 5 fulfillment JSON contains `kg2a_p24_eps0055`, whose transition witness fails on both logging streams at every budget. The experiment source defines the requested `kg2a_p24_eps0080`, but the retained JSON has no observations for it. Figure 3(b) therefore has a complete plotting specification but no publishable crossover coordinates yet. Figure 4(a) can show the verified rungs and must identify the missing rung until corrected evidence is retained. No files were modified. [Exp 6 producer](</home/erzhu419/mine_code/Auditable Coarse-to-Fine Quotient Planning/learned_portal_phase3/or_r1_upgrades/exp6_pq_scale_crossover.py:681>) · [Exp 5 rung definition](</home/erzhu419/mine_code/Auditable Coarse-to-Fine Quotient Planning/learned_portal_phase3/or_r1_upgrades/exp5_sample_scaling.py:119>) · [Retained fulfillment JSON](</home/erzhu419/mine_code/Auditable Coarse-to-Fine Quotient Planning/retained_evidence/or_r1_upgrades_v1/exp5_fulfillment/exp5_sample_scaling.json>)

### Print geometry

I measured the existing PDFs at 6.37-inch inclusion width. Their smallest nonblank glyphs are **4.27, 5.77, 5.96, and 6.03 pt** respectively. Build each replacement at **6.37 inches wide**, with a fixed PDF page and `bbox_inches=None`. Remove the existing `bbox_inches="tight"` from both exports. Use 10.5 pt bold panel headings, 9.5 pt axis labels and **9.25 pt** ticks, legends, and annotations. Use ordinary text throughout, including log ticks such as `0.1M`, `1M`, and `100`. Put the exact mathematical notation in the manuscript captions. [Audit §4](</home/erzhu419/mine_code/Auditable Coarse-to-Fine Quotient Planning/workflow/03_diagnosis/batch_012_or_r1_upgrades_build_and_smoke/04e_paper_blueprint_audit.md:75>)

These are **panel allocations in inches**, including titles, ticks, and keys. Coordinates are `(left, bottom, width, height)` from the lower-left page corner. Convert to figure fractions only when calling Matplotlib.

| Figure | Page, inches | Panel allocations |
|---|---|---|
| 1 | 6.37 × 4.85 | a `(0.12, 2.53, 6.13, 2.20)` · b `(0.12, 0.12, 6.13, 2.27)` |
| 2 | 6.37 × 4.95 | a `(0.12, 2.68, 6.13, 2.15)` · b `(0.12, 0.12, 2.98, 2.40)` · c `(3.27, 0.12, 2.98, 2.40)` |
| 3 | 6.37 × 5.20 | a `(0.12, 1.91, 2.83, 3.17)` · b `(3.09, 1.91, 3.16, 3.17)` · c `(0.12, 0.12, 6.13, 1.63)` |
| 4 and EC.1 graphic | 6.37 × 5.25 | a `(0.12, 2.46, 6.13, 2.67)` · b `(0.12, 0.12, 6.13, 2.18)` |

### Figure 1 · Framework

**(a) Portal quotient and binary partition.** Use two rows below the heading. The upper row has five sibling boxes, widths `1.31, 0.70, 1.31, 0.70, 1.31` inches, height `0.68`, separated by `0.15`-inch arrow gutters. Center the row. Label the zones `Start zone / cached solve`, `Interior zone / cached solve`, and `Target zone / active goal`. Label the intervening boxes `Portal 1` and `Portal 2`. In the lower row use two `2.88 × 0.80` boxes with a `0.20`-inch gap. The first reads `Portal condensation` and `Row-coupled Bellman updates`. The second reads `Parent response`, `Solve for one child`, and `Subtract to recover the other`. This keeps the computational saving visible. The caption carries the Schur identity and binary conservation equation.

**(b) Row and global upper bounds.** Use two full-width lanes, each `5.95 × 0.76` inches. In the upper lane, four numbered state nodes with independent drift arrows lead to `Row upper 69.68`. In the lower lane, three boxes read `Shared drift`, `Occupancy-weighted sum`, and `Global upper 43.87`. Put `37.0% lower on the same PQ policies` below the lane. Route connectors edge-to-edge through gutters, with 2 pt clearance at each end. Give every text box at least 4 pt internal clearance. The caption retains the ellipsoid, occupancy and lower-bound formulas. [Figure 1 generator](</home/erzhu419/mine_code/Auditable Coarse-to-Fine Quotient Planning/paper_or/figures/gen_fig1_framework.py>)

### Figure 2 · Confirmation, same-policy attribution, and radius stress

| Panel | Marks, labels, and exact inputs |
|---|---|
| **(a) Eight-network confirmation** | Keep paired known-support and radius bars, ordered by `summary_verified.json → per_map`, sorted on `map_index`. Heights are `primary_ratio` and `track2b_vs_radius.coarse_spql_tasks.width_ratio`. Use `M1`–`M8`, axis `Width ratio`, and separate line styles for `Threshold 0.50` and `Known mean 0.1895` from `primary_endpoint.equal_weight_mean_R_m`. Put `8 of 8 below 0.50, p = 1/256` in the caption, explicitly attached to the known-support series. |
| **(b) Same-policy attribution** | Use two horizontal rows, `PQ · 0 rounds` and `FS · 1 round`. Join the `Row upper` and `Global upper` points and add a separate diamond for `Deployed cost`. For each `map_{map_seed}_sealed.json`, read `methods.regime_b2_track2a.{coarse_spql_tasks,full_res_tasks}[]` fields `U_struct_row`, `U_global`, `U_tabular_row`. Read deployed cost from `summary_verified.json → pooled.regime_b2_track2a.<task group>.J`. Acceptance values are **69.68 → 43.87** and **54.39 → 41.50**. State in the caption that the tabular row upper is infinite on 192/192 queries per mode. Check the field exists before interpreting a null as unbounded. |
| **(c) Radius stress** | Keep both `1.05h` and `1.50h`, both synthesis modes and both methods. Read `pooled_by_radius.{r_1.05h,r_1.50h}.methods.{regime_0_tabular_multistep_radius,regime_b2_track2b}.{coarse_spql,full_res}.mean_W`. Group by radius, use fill for method and hatch for FS. Label the axis `Mean width`. Put the false-positive edge fraction from `mean_false_positive_fraction` in the caption. At `1.50h` it is **61.8%**, with width reductions **27.3% PQ** and **31.2% FS**. |

Reserve a key strip above each data rectangle. Removing the boxed annotations frees space for full-size type. Keep the end-to-end Exp 8 comparison in §6.1 and its EC table. [Figure 2 generator and ledger paths](</home/erzhu419/mine_code/Auditable Coarse-to-Fine Quotient Planning/paper_or/figures/gen_fig2_confirmation.py>)

### Figure 3 · Conservatism, observed scale, and gap attribution

**(a) Matched refinement frontier.** Plot `mean_U` horizontally and `mean_J` vertically from `exp3_conservatism_and_gap.json → part_3a_pareto`. Use `coarse_spql_polish_{0,1}` and `full_res_imp_{0,1,2}`. Connect successive rounds within each method. Use a large open square for FS and a smaller filled circle for PQ so both remain visible at nearly coincident coordinates. FS rounds 1 and 2 have **identical** coordinates `(42.16349, 26.98782)` and should share one label, `FS 1, 2`. Use `Upper certificate` and `Deployed cost` as axes. Move timing and MAP-selection annotations to the caption or EC.

**(b) Zero-round synthesis crossover.** Read only `retained_evidence/or_r1_upgrades_v1/exp6_timing/exp6_pq_scale_crossover.json`. Require `smoke == false` and the three `scales` entries `scale1_fulfillment_n2600`, `scale2_cave3d_38cubed_n15600`, `scale3_cave3d_47cubed_n30000`. Position the three groups at their recorded `mean_n_states`. Use a circle for FS-Krylov and a square for Direct-SPLU, offset horizontally by ±4 display points about each observed size. Leave the three sizes unconnected.

For each scale, read `crossovers.pq0_vs_fs_krylov0_synth_only` and `crossovers.pq0_vs_direct_splu0_synth_only`. The vertical axis is **query count K**, log scale, from 1 to `max(K_grid)` (producer grid ends at 500). Recheck the recorded boundary against `pooled_arms.{PQ_0rd,FS_Krylov_0rd,Direct_SPLU_0rd}` using **`solver_init_s + K * mean_policy_synth_s`** and inclusive `PQ total ≤ comparator total`. The caption should say that the network sizes and timing components were measured and that the integer break-even counts were calculated from those measurements.

| `crossover_regime` | Rendering at the comparator’s position |
|---|---|
| `overtakes_at_K_star` | Filled comparator marker at `exact_K_star`, with an upward stem indicating the winning side. |
| `wins_up_to_K_max` | Open comparator marker at `exact_K_max`, with a downward stem. This is the **last** winning count. |
| `always_faster` / `identical_costs` | Marker at 1, labeled `All K` / `Tie`. |
| `never_faster` | Cross inside the comparator outline in a separate strip labeled `No PQ win`. |
| Finite boundary above the grid | Comparator marker on the upper edge, labeled `First >500` or `Last >500` as applicable. Preserve the exact boundary in EC.6. |

A null `exact_K_star` alone cannot identify the regime. The producer also returns it for a finite winning window. A missing ledger must produce a named input error. [Crossover definitions and output fields](</home/erzhu419/mine_code/Auditable Coarse-to-Fine Quotient Planning/learned_portal_phase3/or_r1_upgrades/exp6_pq_scale_crossover.py:681>)

**(c) Remaining upper-bound excess.** Use two paired horizontal dot rows from `part_3b_gap_attribution.{coarse_spql,full_res}`. Plot `100 * upper_cost_share_of_excess` and `100 * upper_trans_share_of_excess` on a common percent axis. Direct labels are **27.2% cost / 72.5% transition** for PQ and **27.1% / 72.9%** for FS. Preserve the independently computed shares without renormalization. Move the full counterfactual endpoint intervals and previous projected amortization curves to EC.6. [Figure 3 generator](</home/erzhu419/mine_code/Auditable Coarse-to-Fine Quotient Planning/paper_or/figures/gen_fig3_conservatism_and_gap.py>)

### Figure 4 · Sample size and zero-oracle calibration

**(a) Nested-prefix width.** Use two `2.80 × 1.18`-inch log–log plotting rectangles, one per domain, with a common width scale of **4–320 cost units**. Use PQ throughout. For each `T` in `domains[domain].T_grid`, read `configs[config].stream_means_by_T[str(T)].coarse_spql.summary.mean_W` under that domain. These are equal-weight means over two logging streams. Use one shared, two-row key with a distinct marker for each rung and a black square for Tabular-RDP.

| Ledger and `domains` key | Prefixes | `configs` keys |
|---|---|---|
| `exp5_fulfillment/exp5_sample_scaling.json` · `fulfillment_seed_7000` | 100k, 240k, 500k, 1M, 2.5M, 5M | `tabular_known`, `kg2a_p16_eps028`, `kg2a_p16_eps012`, **`kg2a_p24_eps0080` required**, `kg2a_p32_eps0035` |
| `exp5_3d/exp5_sample_scaling.json` · `bottleneck_3d_seed_5000` | 230k, 460k, 1M, 2.5M | `tabular_known`, `kg2a_p16_eps028`, `kg2a_p32_eps0125` |

Use legend text `p16/0.028`, `p16/0.012`, `p24/0.0080`, `p32/0.0035`, `p32/0.0125`. Validate each against `planner_kwargs.n_drift_landmarks` and `planner_kwargs.eps_logit_inf`. Add a dashed guide `W0 * (T/T0)**(-0.5)` anchored at each domain’s first tabular point, labeled `Reference slope −0.5`. In a `2.80 × 0.30`-inch strip below each plot, show the **terminal-prefix direct logit allowance** for every verified KG rung using its marker and `summary.mean_mis_kl_hi` on a separate common cost-unit axis. The allowance already contains the occupancy multiplier. For example, the verified fulfillment terminal allowances are approximately **2.22, 0.95, and 0.28** for the two p16 rungs and p32. [Fulfillment JSON](</home/erzhu419/mine_code/Auditable Coarse-to-Fine Quotient Planning/retained_evidence/or_r1_upgrades_v1/exp5_fulfillment/exp5_sample_scaling.json>) · [3D JSON](</home/erzhu419/mine_code/Auditable Coarse-to-Fine Quotient Planning/retained_evidence/or_r1_upgrades_v1/exp5_3d/exp5_sample_scaling.json>)

**Handle failed cells explicitly.** At fulfillment **1M** and 3D **2.5M**, tabular `mean_W` is null. The respective ledgers record **672** and **1,008** violations across the two streams at those cells. Insert `NaN` to break the line and place a cross in a separate status strip at the affected `T`. Check `by_logging_seed[str(seed)].by_T[str(T)]` for `zero_slack_violations`, `undecided_checks`, and, for active KG components, `post_seal_witnesses.{cost_contract,transition_contract}.passed`. A proof generated from this checkout should label the p24 series `0.0080 unavailable`. The requested complete release needs its own retained, verified observations.

**(b) Calibration and safeguards.** Use three aligned facets with a shared ratio axis `0–1.25`, a horizontal reference at `1.00`, and ticks `1.25`, `1.50`, `2.00`. Use a circle and square for Tracks 2A and 2B, dodged within each κ. For each environment and each of its four streams, read

```python
stream = E7["environments"][env]["logging_streams"][str(seed)]
arm = stream["calibrated_by_kappa"][f"kappa_{float(kappa)}"][track]
ratio = arm["W_ratio_coarse_vs_tabular_100pct_T"]
```

`track` is `regime_b2_track2a` or `regime_b2_track2b`. Average the **four within-stream ratios** equally. Cross-check each against `arm["coarse_spql"]["summary"]["mean_W"]` divided by the corresponding `stream["references"][ref]["coarse_spql"]["summary"]["mean_W"]`, using `tabular_known_100pct_T` for 2A and `tabular_radius_100pct_T` for 2B.

| `env` | κ 1.25, 2A / 2B | κ 1.50 | κ 2.00 | Witness and GoF marks |
|---|---:|---:|---:|---|
| `smooth_3d_seed_5000` | .180 / .791 | .195 / .806 | .225 / .840 | At 1.25, 2A has **3/4 witness passes** and zero fallbacks. All other cells pass 4/4. |
| `fulfillment_seed_7000` | .276 / .565 | .296 / .602 | .330 / .668 | 4/4 witness passes and zero fallbacks throughout. |
| `adversarial_cliff_seed_9100` | 1.132 / 1.139 | 1.132 / 1.139 | 1.132 / 1.139 | 0/4 witness passes and 4/4 GoF fallbacks throughout. |

Use filled, half-filled, and open track markers for **all, mixed, and zero** witness passes. Label the sole mixed point `3/4`. Add a cross inside a marker for GoF fallback, computed independently from `cost_gof_fallback or trans_gof_fallback`. Count a witness pass only when both `post_seal_witnesses` contracts have `passed == true`. Caption the design as 20% prefix calibration and 80% disjoint suffix certification. Report **0 violations, 0 undecided, 109,824 checks across the entire Exp 7 ledger**, including references. Table 5 can carry the detailed denominators. [Calibration JSON](</home/erzhu419/mine_code/Auditable Coarse-to-Fine Quotient Planning/retained_evidence/or_r1_upgrades_v1/exp7_all/exp7_nonoracle_calibration.json>)

**EC placement.** Retain the current Figure 4 data extraction as `build_figure_ec1(repo_root, out_dir)` and export `fig_ec1_misspec_and_transfer.pdf` in **EC.6**. Keep the prior-multiplier sweep above the five-method fulfillment intervals, with full-size labels `Prior multiplier`, `Width ratio`, `Optimal cost`, and `Deployed cost`. Redirect the old §6.2 fulfillment and §6.4 prior-sweep callouts to EC.6. Give the new main figure the output `fig4_sample_size_and_calibration.pdf` and update its `\includegraphics`, label, and callouts together. [Existing transfer generator](</home/erzhu419/mine_code/Auditable Coarse-to-Fine Quotient Planning/paper_or/figures/gen_fig4_misspecification_and_transfer.py>) · [Manuscript callouts](</home/erzhu419/mine_code/Auditable Coarse-to-Fine Quotient Planning/paper_or/sections/sec6_computational_study.tex:53>)

### Automated pre-flight

1. **Export and page size.** Set `pdf.fonttype=42`, `ps.fonttype=42`, `pdf.use14corefonts=False`, `text.usetex=False`, and `savefig.bbox=None` inside `matplotlib.rc_context`. Save the PDF before closing the figure. Assert `abs(page.rect.width - 6.37*72) < 0.05` and apply the same 0.05 pt tolerance to the intended height. Run `pdffonts` on each figure PDF and require `emb=yes` on every font row. Accept embedded TrueType/CID TrueType or embedded Type 1/CFF. Reject Type 3 and a figure with no extractable labels.
2. **Rendered glyphs.** Inspect each standalone PDF and the corresponding placed figure in `main_or.pdf` or `ecompanion_or.pdf`. For a compiled page, resolve the included PDF Form’s `BBox` through its composed placement matrix, including enclosing forms. Read the compiled page in page coordinates and select glyphs within that rectangle. Verify all expected label strings and nonblank glyph counts survive placement. Apply this check to *every* nonblank character, including mathtext spans. Standalone and compiled floors are **9.0 pt for Figure 1**, **8.5 pt for Figure 2**, and **8.2 pt for every other figure**.

   ```python
   for block in page.get_text("rawdict")["blocks"]:
       for line in block.get("lines", []):
           for span in line["spans"]:
               for char in span["chars"]:
                   if char["c"].strip() and in_figure(char["origin"]):
                       assert span["size"] >= floor_pt - 0.01, (
                           figure_id, char["c"], span["font"], span["size"]
                       )
                       assert figure_rect.contains(fitz.Rect(char["bbox"]))
   ```

3. **Geometry before export.** Call `fig.canvas.draw()`. Collect each distinct, visible, nonblank `Text` artist once, including major/minor ticks, offset text, figure text, annotations and legend entries. Use `get_window_extent(renderer)` for text and `Text.get_window_extent(annotation, renderer)` for annotation text so the leader is checked separately. Convert boxes to points with `72 / fig.dpi`. For every pair require `not box_a.padded(0.75).overlaps(box_b.padded(0.75))`. Check each label against its panel and each boxed label against its container inset by 4 pt. Check sibling box patches pairwise, including half their stroke widths. Check legend frames against unrelated labels and marks, and connector paths against unrelated boxes and text. Register intentional containment, marker overlays and connector endpoints by artist identity. Report the figure, both artist IDs, and clearance on failure. Inspect the composed pages at actual print size for label-on-mark occlusion.
4. **Driver.** `python paper_or/generate_or_figures.py` should resolve the repository relative to `__file__`, validate the input files and required series, call `build_figure_1(out_dir)`, then `build_figure_2/3/4(repo_root, out_dir)` and `build_figure_ec1(repo_root, out_dir)`. Keep the geometry check inside each builder immediately before export. Give the driver a `--check-compiled` mode for the glyph and placement checks after building main, then EC. Return a nonzero exit with the exact missing path, series, or offending artist. The present evidence supports the design and the numerical checks above; final geometry acceptance requires the replacement PDFs and their compiled placements.