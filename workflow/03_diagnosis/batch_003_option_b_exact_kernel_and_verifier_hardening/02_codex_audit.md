**TIER1_VERDICT: NEEDS_SURGICAL_FIX**

Commit `b372533f4717fd4e02a3d52f10a5c496af8bb8c8` has **0 P0 and 2 reproducible P1 defects**. The audit used the frozen commit’s tracked inputs and the digest-matched local policy archive. No repository files were edited, and zero fresh confirmation maps were sampled.

### Round 2 findings

| Item | Audit result |
|---|---|
| **R2-01 · Exact passive kernel** | Both oracles returned `[0.035, 0.035]` for `[0, 0.9, 0.1]`, rejected the predecessor upper bound, and accepted `L = 0.035`. The E2 one-step interval enclosed `1.2274840818799280203587…` strictly above the challenged upper bound. Ten fresh rows exercised exact sampling and both oracle paths. A valid subnormal self-loop produced unbounded, enclosing intervals and left the verifier unable to decide. |
| **R2-02 · Shared bounds and replay** | Every paired task checks the shared lower tuple. Coarse-only degradation returned `FAIL` with **4** integrity errors. Matched Full/Coarse degradation returned `FAIL` with **2**. Both primary Coarse arms replay from reconstructed inputs. **P1:** replay compares only three of four sealed policy references. |
| **R2-03 · Reachability and properness** | The unreachable illegal row returned `[1.0, 1.0]` and `PASS`. The reachable illegal row and reachable absorbing trap both returned `(inf, inf)` and `VIOLATION`. |
| **R2-04 · Gate and stream hygiene** | Triple HEAD equality, tree equality, both audit flags, clean status, receipt binding, and both custodian digest mismatch checks passed. Lowercase entropy canonicalization and modular rejection sampling passed. **P1:** accepted entropy reproduces a historical Option A stream. |
| **R2-05 · Cost sensor and witness** | Nine exact-rational mean checks passed, including subnormals, interior `eta < 1`, and the binary64 predecessor of `1.0`. The expression `1 - 2^-60` rounds to `1.0` in binary64 and passed as an endpoint. The witness uses row centering to propose coefficients, then verifies them with outward-rounded raw log intervals, products, and residual spans. |

### P1 reproducers

**R2-02 · Primary replay accepts an altered row-only policy.** Reconstruct Track 2A Coarse on dev map `5000`, `gn=38`, with the 460,000-step log seed `5300`, 20% prefix, and task `0` from task seed `5600`. On the `_plan_method` receipt before sealing, apply the following mutation:

```python
row = entry["candidate_breakdown"]["row_cand"]
map_cand = entry["candidate_breakdown"]["map_cand"]
row["U_row"] = row["U_struct_row"] = math.nextafter(map_cand["U_row"], math.inf)
entry["U_row"] = map_cand["U_row"]
entry["policy_sha256s"]["row"] = entry["policy_sha256s"]["map_cand"]
```

The independent replay still selects row-only policy `092f953fa26a…` at `U_row = 34.458182144090195`. The mutated receipt claims `65037b03a1d2…` at `40.615933882485436`. `_check_primary_replay`, `_task_claims`, and `_audit_task` accepted it with **24 passing checks and zero integrity errors**. [Replay comparison](</home/erzhu419/mine_code/Auditable Coarse-to-Fine Quotient Planning/learned_portal_phase3/kriging_green_certificates/verify_option_b_confirmation.py:177>), [row-only receipt check](</home/erzhu419/mine_code/Auditable Coarse-to-Fine Quotient Planning/learned_portal_phase3/kriging_green_certificates/verify_option_b_confirmation.py:272>)

**R2-04 · The seed exclusion list omits historical Option A E1 streams.** `_configuration("09de4ddd")["map_specs"][0]["map_seed"]` returns `244024`. The frozen Option A active ledger records that exact trajectory seed for E1 map `4007`. [Seed exclusions](</home/erzhu419/mine_code/Auditable Coarse-to-Fine Quotient Planning/learned_portal_phase3/kriging_green_certificates/run_option_b_confirmation.py:196>), [historical ledger](</home/erzhu419/mine_code/Auditable Coarse-to-Fine Quotient Planning/retained_evidence/green_row_replan_active_20261128/verification.json:2184>)

### Round 3 dev ledger and witnesses

| Check | Result |
|---|---|
| Raw zero-slack audit | **3,232 evaluations**, **41,624** finite recorded upper-endpoint comparisons across deployments and candidates, **0 violations**, **0 non-finite deployments**. |
| Report and archive | Regenerated Markdown matched byte-for-byte. The local gzip matched the recorded SHA-256 and all **3,755** inventory entries. Independent directed Decimal residual checks enclosed five deserialized E2 policy values inside their recorded intervals. |
| Transition witnesses | Rebuilt all four E2 dev logs. Track 2A and both Track 2B split variants matched all **12** retained witnesses. Maximum residual upper bound was `0.0241300551` against `0.028`. |
| Holdout isolation | `e2_holdout_seeds_touched = 0`. The default 24 confirmation stream integers were unique, disjoint from the audited historical and dev streams, and absent from the parsed summary. |

### Confirmation pre-flight and source parity

| Check | Result |
|---|---|
| `_configuration()` | Passed against the committed Round 3 summary and report, all **11** protocol source files, and all **9** frozen inputs. All **13** dev source-manifest entries matched the exact Git blobs. |
| Execution gate | Synthetic acceptance wrote and bound the receipt into the sealed manifest. With real Git status and an approving synthetic controller, the current dirty checkout was rejected before receipt creation. |

### Tests and frozen baseline

| Check | Result |
|---|---|
| `tests/test_kriging_green_certificates.py` | **53/53 passed** under `-W error`, with temporary files in `/dev/shm` and pytest caching disabled. |
| `quotient_phase2/reproduce/run.py check` | **Passed** with **2,304 events**, **900 distinct tasks**, and **792 policy checks**. Frozen-path diffs were empty. |