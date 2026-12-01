# Round 2 confirmation pipeline handoff

Implemented B-08 and B-09 on worktree base `7ecd199`. The retained Round 2 summary matches all six original Option B Python source hashes. The frozen baseline and evidence files were preserved.

- **B-08.** The runner derives eight disjoint map, acquisition, and task seed triples and freezes the 50/50 Track 2B split. The canonical protocol binds the current sources, frozen inputs, and both retained Round 2 references. The execute CLI requires both post-build audit verdicts and an affirmative research relay confirmation gate.
- **B-09.** The learner releases the simulator before constructing planners. It seals task receipts and deduplicated CSR policy archives under a directory lock. The verifier independently reconstructs the shared inputs, checks the digests and selection rules, and classifies the zero-slack inequalities with ground-truth intervals. The final report includes the strict 7-of-8 primary decision, paired secondary endpoints, timings, fallback and escape diagnostics, and post-seal cost witnesses.
- **Synthetic evidence.** A two-map, two-task run exercises freeze, resume, seal, and independent replay. Both maps win, with exact one-sided p-value `1/4` and zero violations, undecided checks, or integrity errors. Mutations of the policy CSR, candidate selection, goal hash, and deployed upper bound fail closed. A separately forged upper endpoint with internally consistent hashes reaches the oracle and is classified as a violation.
- **Existing test fixture.** The dev accounting test now checks raw prefix hits and zero effective conditional hits separately. Its single-successor prefix supplies no conditional comparison. The dev runner and retained artifacts remain byte-identical.

Validation used synthetic maps only for the new pipeline. Real E2 confirmation remains gated behind the recorded Codex and ChatGPT Web 6 Pro reviews and the relay pre-experiment check.

## Verification

- `python3 -B -m pytest -q -W error tests/test_kriging_green_certificates.py` passed all 36 tests.
- `python3 -B quotient_phase2/reproduce/run.py check` exited 0. It verified 2,304 events, 900 distinct geometric tasks, and 792 policy checks.
- Both confirmation module `--help` commands exited 0 under `-W error`.
- A separate two-worker synthetic smoke run passed through the map process pool on both the learner and verifier sides.
