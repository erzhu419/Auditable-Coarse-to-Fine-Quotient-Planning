**`TIER1_VERDICT: NEEDS_SURGICAL_FIX`**

Commit `bc6447d9d1b1135a3332f0e7277247e19c1f5c29` has **0 P0 and 2 reproducible P1 defects** in the audited scope. `R3-01` passed adversarial verification. `R3-02` still allows pre-gate maps to be accepted, and the verifier can hash and decode different versions of a sealed archive.

### P1 · Pre-gate maps can still be ratified

The runner accepts an existing gate receipt after checking its fields against the Git revision. The receipt carries no protocol digest or independently authenticated evidence of when it was issued. The verifier makes `--expected-gate-receipt-sha256` optional. [Runner receipt validation](/home/erzhu419/mine_code/Auditable%20Coarse-to-Fine%20Quotient%20Planning/learned_portal_phase3/kriging_green_certificates/run_option_b_confirmation.py:708) · [Runner resume branch](/home/erzhu419/mine_code/Auditable%20Coarse-to-Fine%20Quotient%20Planning/learned_portal_phase3/kriging_green_certificates/run_option_b_confirmation.py:745) · [Verifier gate check](/home/erzhu419/mine_code/Auditable%20Coarse-to-Fine%20Quotient%20Planning/learned_portal_phase3/kriging_green_certificates/verify_option_b_confirmation.py:880)

**Reproducer.** Use the two-map synthetic fixture and seal both maps before any gate check. Write a schema-valid gate receipt and rebuild the manifest. Verification initially returns `FAIL` with two missing map-binding errors. Add that receipt’s SHA-256 to both map receipts and rebuild the manifest again. With the expected gate digest omitted, verification returns **`PASS`, 2/2 wins, zero integrity errors**. A wrong expected digest returns `FAIL` before map replay. Removing the manifest and running `_execute` with an allowing synthetic controller also accepts the pre-gate files and reseals them with **zero map-worker calls**. A runner-issued gate receipt copied from a different frozen protocol on the same revision also yielded `PASS` when all three digests were supplied. [Two-map fixture](/home/erzhu419/mine_code/Auditable%20Coarse-to-Fine%20Quotient%20Planning/tests/test_kriging_green_certificates.py:1685)

### P1 · The verifier can accept a pinned, invalid archive

`_verify_map` hashes the archive at line 403 and reopens its pathname with `gzip.open` at line 404. The final rehash checks whichever file is at that path after replay. [Archive hash and reopen](/home/erzhu419/mine_code/Auditable%20Coarse-to-Fine%20Quotient%20Planning/learned_portal_phase3/kriging_green_certificates/verify_option_b_confirmation.py:401) · [Final rehash](/home/erzhu419/mine_code/Auditable%20Coarse-to-Fine%20Quotient%20Planning/learned_portal_phase3/kriging_green_certificates/verify_option_b_confirmation.py:899)

**Reproducer.** Replace one archive in the passing synthetic bundle with invalid gzip bytes, update the receipt and manifest hashes, and supply all three expected digests. The verifier returns `FAIL` with `BadGzipFile`. At the gzip reopen, atomically swap in the original valid archive, open it, then restore the invalid file before replay continues. The verifier returns **`PASS` with zero integrity errors**, while the archive matching the pinned manifest remains invalid.

### Checks that passed

- **`R3-01`.** Both tracks independently reconstruct their cost and transition certificates, compare all six GoF fields, and use only the reconstructed cost fallback to exempt a failed cost witness. Tampering with the diagnostics of each of the five tabular or CE arms was detected. [GoF and witness checks](/home/erzhu419/mine_code/Auditable%20Coarse-to-Fine%20Quotient%20Planning/learned_portal_phase3/kriging_green_certificates/verify_option_b_confirmation.py:455)

  | 16-state chain case | Verdict | GoF errors | Cost-witness errors |
  |---|---|---:|---:|
  | Truthful receipt | `FAIL` | 0 | 4 |
  | `fallback_only` | `FAIL` | 4 | 4 |
  | `all_three_gof` | `FAIL` | 4 | 4 |
  | Genuine cliff, single-map control | `PASS` | 0 | 0 |

- **Normal gate and resume.** The directory lock was held during the controller check and worker execution. Initial launch rejected pre-existing `map_*`, `sealed_manifest.json`, and `summary_verified.json` before writing a gate receipt, with zero map-worker calls. Resume rejected missing and mismatched map gate digests. The production verification branch rejected a missing gate receipt even with the expected digest omitted.
- **Frozen evidence and tests.** All 9 development modules matched the `b372533` bytes and retained Round 3 hashes. `_configuration()` passed against all 11 source blobs, both retained references, and all 9 frozen inputs recomputed from `bc6447d`. **57/57 tests passed under `-W error`.** The SISC check verified **2,304 events, 900 distinct tasks, and 792 policy checks**.

The audit used synthetic confirmation maps and a simulated controller. No real confirmation maps were generated, and no repository files were edited.