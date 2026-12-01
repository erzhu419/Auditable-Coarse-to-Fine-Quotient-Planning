# Row-Wise Confidence Set Study (`learned_portal_phase3.row_confidence_study`)

Isolated subpackage evaluating time-uniform coupled row-wise empirical-KL confidence sets (`Dirichlet(1/2)` Krichevsky–Trofimov, `Dirichlet(1)` Laplace, `Row-KL ∩ Clopper-Pearson` hybrid intersection, and continuous `Beta(1/2, 1/2)` Bernoulli-KL cost bounds) on fixed SPQL datasets and policies, leaving top-level `learned_portal_phase3/*.py` (`ea0a3010...`) and all 47 frozen archives untouched.

## Reproduce & Test

Run from the project root with NumPy, SciPy, Matplotlib and mpmath installed. The repair replay uses mpmath 1.3.0.

```bash
# Run unit, convex-dual strong/weak duality, optional-stopping MC, and immutability tests:
python3 -B -m pytest -q -W error tests/test_spql_row_confidence_study.py

# Run full fixed-data E1 (240k Passive + Active) & E2 (460k 3D Cave) study:
python3 -B learned_portal_phase3/row_confidence_study/run_fixed_data_row_confidence_study.py
```

The default full replay creates a fresh directory under `.tmp/row_confidence_study/`. Pass `--output-dir PATH` to use a new directory of your choice. Each run includes the local study source digests and binds the R675 task identities, costs and available policy digests. For CE, R675 recorded the cost, start and goal only. The replay additionally stores its computed policy digest.

For each preselected row model, `same_event_intervals` pairs its upper with a lower bound from the same per-map, per-sampling-stream 95% statistical event. For a nonterminal start, the pure KL lower uses the immediate cost floor. A hybrid model adds the continuation guaranteed by its CP floors. With terminal charge φ, the extra value over φ is at least the immediate q_lo plus the sum, over nonterminal successors j, of p_lo(i,j) λ q_lo(j)/(λ + q_lo(j)). This follows from Gibbs' variational formula and nonnegative costs. The inequality holds across policies and tasks on that dataset. `within_eps_vs_lo_cp` compares to the older CP lower as a diagnostic. Selecting the smallest upper across separately calibrated confidence models needs a shared failure allocation.

See [`REPORT_ROW_CONFIDENCE_FIXED_DATA_STUDY.md`](REPORT_ROW_CONFIDENCE_FIXED_DATA_STUDY.md) for full results and mechanistic analysis.

The paired E2 deployment study reports true costs, certificate bounds, and amortized computation for the same 192 tasks. See the [replanning results](../../retained_evidence/green_row_replan_e2_20261128/REPORT.md).

## Frozen active replay and paired three-dimensional replanning

The active verification recreates the eight R675 sampling streams, checks all 128 policy identities, and evaluates the coordinatewise upper and repaired hybrid KT interval. For a paired numerical comparison to the earlier independent active replay, supply its original JSON using `--prior-matched`. The verifier checks its SHA-256.

```bash
python3 -B -m learned_portal_phase3.row_confidence_study.verify_frozen_active
```

The E2 experiment reconstructs the frozen trajectory data for the eight three-dimensional maps and evaluates the planning methods on the 192 paired tasks. The repaired certificate implementation uses mpmath interval arithmetic. The run records its mpmath version in `protocol.json`.

```bash
python3 -B -m learned_portal_phase3.row_confidence_study.run_row_replanning --cache .tmp/green_row_replan_replay/cache --output-dir .tmp/green_row_replan_replay/results --workers 8
```

### Independent E2 map confirmation

The confirmation draws eight new maps by hashing a fixed seed domain. It reuses the development solver, certificate implementation, per-map budget, and four comparators. The decision uses the eight map-level paired differences in true deployment cost. The output directory must be new at freeze time. Re-running the second command after interruption resumes the same map roster.

```bash
python3 -B -m learned_portal_phase3.row_confidence_study.run_holdout_replanning freeze --output-dir .tmp/e2_confirmation/results --workers 8
python3 -B -m learned_portal_phase3.row_confidence_study.run_holdout_replanning run --output-dir .tmp/e2_confirmation/results --policy-cache .tmp/e2_confirmation/policies
python3 -B -m learned_portal_phase3.row_confidence_study.verify_holdout_replanning --output-dir .tmp/e2_confirmation/results --policy-cache .tmp/e2_confirmation/policies --workers 8
```

The last command regenerates the observations and goals and recomputes the true costs of the cached policies. The [confirmation report](../../retained_evidence/green_row_replan_holdout_20261128/REPORT.md) links to the frozen protocol and the verification receipt.

### Deployment costs at fixed upper bounds

This development experiment reuses maps 5000–5007 and their frozen observations. It evaluates the original two-step planner, two further robust updates, and stationary policies formed from the expected state and edge visit counts of the four-step and CE policies. The primary arm must meet the original two-step upper bound on every task. The secondary arm retains at least half of its upper-bound improvement over Full-PAC.

```bash
python3 -B -m learned_portal_phase3.row_confidence_study.run_frontier --output-dir .tmp/e2_frontier/results --data-cache .tmp/green_row_replan/frozen_e2 --policy-cache .tmp/e2_frontier/policies --workers 8
python3 -B -m learned_portal_phase3.row_confidence_study.verify_frontier --output-dir .tmp/e2_frontier/results --data-cache .tmp/green_row_replan/frozen_e2 --policy-cache .tmp/e2_frontier/policies --workers 8
```

The first command writes a protocol before running the panel and rebuilds the deterministic development cache if absent. The second command independently evaluates the delivered policies. [Development results and per-map comparisons](../../retained_evidence/green_row_frontier_dev_20261128/REPORT.md)

### Two-step versus four-step mixtures under the same half-retention cap

Both methods use the same sampled development data, CE policy, per-task cap and half-budget search. The two-step arm mixes the original robust policy directly with CE. The four-step control repeats the extra two robust updates and must deliver exactly the previous four-step mixture. The paired times charge both methods the same measured two-step and CE preparation. The experiment remeasures all work that differs between them, alternating order within each map.

With the development data and policy caches from the preceding study, use new results and output-policy directories for each run.

```bash
python3 -B -m learned_portal_phase3.row_confidence_study.run_half2 --output-dir .tmp/e2_half2/results --data-cache .tmp/green_row_replan/frozen_e2 --reference-policy-cache .tmp/e2_frontier/policies --policy-cache .tmp/e2_half2/policies --workers 8
python3 -B -m learned_portal_phase3.row_confidence_study.verify_half2 --output-dir .tmp/e2_half2/results --data-cache .tmp/green_row_replan/frozen_e2 --reference-policy-cache .tmp/e2_frontier/policies --policy-cache .tmp/e2_half2/policies --workers 8
```

The [paired endpoint report](../../retained_evidence/green_row_half2_dev_20261128/REPORT.md) gives gain retention, time saved and the results for each map.
