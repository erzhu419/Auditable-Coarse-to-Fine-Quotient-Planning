**TIER1_VERDICT: NEEDS_SURGICAL_FIX**

Commit `d49dbb0` has **0 P0 and 1 reproducible P1**. The original `244024` collision is fixed, but confirmation can still reuse a historical E1 active-phase RNG stream.

| Check | Result |
|---|---|
| **R2-02 · Primary Coarse replay** | Closed. The exact mutation on dev map `5000`, task `0`, and on the synthetic fixture each produced `FAIL` with **1 integrity error**. The dev replay flagged `U_row`, the row policy digest, and both nested endpoints. In the synthetic fixture, the mutation changed only the nested endpoints. |
| **R2-04 · Historical stream exclusion** | P1 remains. `09de4ddd` now replaces `244024` with `1597810283`, and all 24 streams avoid the checked historical seeds. Entropy `00653dca` still selects historical active-phase seed `251938`. |
| **Dev-core byte identity** | All 6 Option B modules and 3 frozen Option A modules are byte-identical to `b372533` and match the retained Round 3 SHA-256 values. |
| **`_configuration()` parity** | Passed. All 11 protocol source hashes match the `d49dbb0` Git blobs, and all 9 frozen-input hashes match the retained summary and independent recomputation from Git. |
| **Tests and frozen baseline** | **55/55 passed** with `-W error`, pytest caching disabled, and scratch files in `/dev/shm`. Frozen-path diffs were empty. No repository files were edited. |

**P1 reproducer.** `_forbidden_streams()` omits the active-phase `+7919` offset. Historical E1 map `4002` recorded trajectory seed `244019`, and its active phase initialized PCG64 with `251938`. I verified that confirmation map index `0` starts from the same PCG64 state with the entropy below. [run_option_b_confirmation.py:199](</home/erzhu419/mine_code/Auditable Coarse-to-Fine Quotient Planning/learned_portal_phase3/kriging_green_certificates/run_option_b_confirmation.py:199>), [spql_core.py:1272](</home/erzhu419/mine_code/Auditable Coarse-to-Fine Quotient Planning/learned_portal_phase3/spql_core.py:1272>), [historical ledger:663](</home/erzhu419/mine_code/Auditable Coarse-to-Fine Quotient Planning/retained_evidence/green_row_replan_active_20261128/verification.json:663>)

```python
from learned_portal_phase3.kriging_green_certificates import run_option_b_confirmation as runner

seed = runner._configuration("00653dca")["map_specs"][0]["acquisition_seed"]
assert seed == 251938 == 244019 + 7919
assert seed not in runner._forbidden_streams()
```