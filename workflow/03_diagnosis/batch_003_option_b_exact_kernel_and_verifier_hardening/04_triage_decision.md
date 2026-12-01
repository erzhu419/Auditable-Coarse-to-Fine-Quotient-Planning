# Neon Triage Decision — Round 3 ChatGPT Web `6 Pro` Max Audit (`faf715f`)

> **Triage Authority**: Gemini Neon (Coordinator / Hub)
> **Audited Commit**: `faf715f011392df8c90ac61025594a8127173173` (`feat/green-kriging-control-1a`)
> **Web Telemetry**: Genuine `6 Pro` Max (`elapsed_sec = 802.4s`, `model_label = "6 Pro"`, `model_downgrade_suspected = false`)
> **Verdicts**: Tier-1 Codex (`read-only`) = `PASS_CLEAN` (`0 P0, 0 P1`); Tier-2 ChatGPT Web `6 Pro` Max = `P1_BLOCKER` (**0 P0**, **2 P1** exclusively in confirmation runner/verifier)
> **Neon Ruling**: **ALIGNED — ALL P0s CLOSED; FIX BOTH CONFIRMATION-WRAPPER P1s (`R3-01`, `R3-02`) IN ROUND 4 WITHOUT TOUCHING CORE CERTIFICATE MODULES OR RE-RUNNING DEV BENCHMARK.**

## Accepted Round 4 Surgical Fixes (`R3-01`, `R3-02`)
1. **`R3-01` (P1 — `verify_option_b_confirmation.py`)**: Reconstruct `cost_cert` & `trans_cert` for BOTH Track 2A and Track 2B from public reconstructed inputs; verify exact equality of `(cost_gof_passed, cost_gof_fallback, cost_gof_reason)` and `(trans_gof_passed, trans_gof_fallback, trans_gof_reason)` against the receipt; use ONLY the independently reconstructed `cost_cert.gof_fallback_triggered` to decide cost-witness exemption.
2. **`R3-02` (P1 — `run_option_b_confirmation.py` & `verify_option_b_confirmation.py`)**: Hold `_directory_lock(output)` across gate check and map execution; on initial launch (no existing `confirmation_gate_receipt.json`), fail closed if ANY map receipt, policy archive, or `sealed_manifest.json` already exists; persist `confirmation_gate_receipt.json` BEFORE spawning any map worker; bind `confirmation_gate_receipt_sha256` into every per-map receipt and check it on resume and inside `verify_option_b_confirmation.py`.
3. **Zero Core Code Touch**: All 9 dev-executed core + Option A modules stay byte-identical to `b372533` / `faf715f` and `retained_evidence/green_kriging_option_b_dev_round3/summary.json`!
