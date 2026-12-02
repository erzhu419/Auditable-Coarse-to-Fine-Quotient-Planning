"""Unified CLI & Manifest Runner for the Operations Research Supplementary Experiment Suite
(`learned_portal_phase3.or_supplementary.run_or_supplementary_suite`).

Supports:
  - `--experiments exp1,exp2,exp3,exp4`
  - `--smoke` (fast deterministic verification mode)
  - `--max-workers N`
  - `--output-dir <path>`
  - `--seed-offset <int>` (deterministic seed control; default `0` uses frozen benchmark seeds)
  - Strict JSON (`allow_nan=False`), Markdown combined report, and SHA-256 manifest of all outputs.
"""
from __future__ import annotations

import argparse
import os
for _k in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "VECLIB_MAXIMUM_THREADS", "NUMEXPR_NUM_THREADS"):
    os.environ[_k] = "1"

import hashlib
from pathlib import Path
import platform
import time
from typing import Any, Callable, Dict, List, Optional, Sequence

import mpmath
import numpy as np
import scipy

from green_response.core import enforce_single_thread_env

from .exp1_radius_false_positives import (
    DEFAULT_SEEDS as EXP1_DEFAULT_SEEDS,
    format_exp1_markdown,
    run_exp1_radius_false_positives,
)
from .exp2_or_fulfillment_network import (
    DEFAULT_NETWORK_SEEDS as EXP2_DEFAULT_SEEDS,
    format_exp2_markdown,
    run_exp2_or_fulfillment_network,
)
from .exp3_conservatism_and_gap import (
    DEFAULT_SEEDS as EXP3_DEFAULT_SEEDS,
    format_exp3_markdown,
    run_exp3_conservatism_and_gap,
)
from .exp4_prior_misspecification import (
    format_exp4_markdown,
    run_exp4_prior_misspecification,
)
from .oracle_and_utils import (
    ROOT,
    _fmt,
    sanitize_for_json,
    sha256_file,
    verify_frozen_packages_untouched,
    write_strict_json,
    write_text_atomic,
)

VALID_EXPERIMENTS = ("exp1", "exp2", "exp3", "exp4")


def parse_experiment_list(spec: str) -> List[str]:
    items = [tok.strip().lower() for tok in spec.split(",") if tok.strip()]
    if not items:
        raise ValueError("At least one experiment must be specified in --experiments.")
    invalid = [x for x in items if x not in VALID_EXPERIMENTS]
    if invalid:
        raise ValueError(f"Unknown experiment(s): {invalid}; valid choices are {VALID_EXPERIMENTS}.")
    seen: List[str] = []
    for x in items:
        if x not in seen:
            seen.append(x)
    return seen


def _suite_source_sha256() -> Dict[str, str]:
    pkg_dir = Path(__file__).resolve().parent
    out: Dict[str, str] = {}
    for fp in sorted(pkg_dir.glob("*.py")):
        rel = str(fp.relative_to(ROOT)).replace("\\", "/")
        out[rel] = sha256_file(fp)
    return out


def run_or_supplementary_suite(
    *,
    experiments: Sequence[str] = VALID_EXPERIMENTS,
    smoke: bool = False,
    max_workers: int = 4,
    output_dir: Optional[Path] = None,
    seed_offset: int = 0,
) -> Dict[str, Any]:
    """Run selected OR supplementary experiments, verify 0 violations, and emit JSON + Markdown + SHA-256 manifest."""
    enforce_single_thread_env(force=True)
    t0 = time.perf_counter()
    pre_frozen = verify_frozen_packages_untouched()

    selected = list(experiments)
    if any(e not in VALID_EXPERIMENTS for e in selected):
        raise ValueError(f"Invalid experiments list: {selected}")

    if output_dir is None:
        tag = "smoke" if smoke else "full"
        out_path = ROOT / ".tmp" / f"or_supplementary_{tag}"
    else:
        out_path = Path(output_dir).resolve()
    out_path.mkdir(parents=True, exist_ok=True)

    offset = int(seed_offset)
    results: Dict[str, Any] = {}
    generated_files: Dict[str, str] = {}
    md_sections: List[str] = [
        "# Operations Research Supplementary Experiment Suite — Summary Report",
        "",
        f"- **Execution Mode**: `{'smoke' if smoke else 'full'}` | **Selected Experiments**: `{selected}` | **Max Workers**: `{max_workers}` | **Seed Offset**: `{offset}`",
        "",
    ]

    def record_experiment(key: str, result: Dict[str, Any], formatter: Callable[[Dict[str, Any]], str]) -> None:
        results[key] = result
        json_path = out_path / f"{result['experiment']}.json"
        md_path = json_path.with_suffix(".md")
        generated_files[json_path.name] = write_strict_json(json_path, result)
        report = formatter(result)
        generated_files[md_path.name] = write_text_atomic(md_path, report)
        md_sections.append(report)

    if "exp1" in selected:
        s1 = (5000 + offset,) if smoke else tuple(s + offset for s in EXP1_DEFAULT_SEEDS)
        r1 = run_exp1_radius_false_positives(
            smoke=smoke, max_workers=max_workers, seeds=s1
        )
        record_experiment("exp1", r1, format_exp1_markdown)

    if "exp2" in selected:
        s2 = (7000 + offset,) if smoke else tuple(s + offset for s in EXP2_DEFAULT_SEEDS)
        r2 = run_exp2_or_fulfillment_network(
            smoke=smoke, max_workers=max_workers, seeds=s2
        )
        record_experiment("exp2", r2, format_exp2_markdown)

    if "exp3" in selected:
        s3 = (5000 + offset,) if smoke else tuple(s + offset for s in EXP3_DEFAULT_SEEDS)
        r3 = run_exp3_conservatism_and_gap(
            smoke=smoke, max_workers=max_workers, seeds=s3
        )
        record_experiment("exp3", r3, format_exp3_markdown)

    if "exp4" in selected:
        if offset != 0:
            raise ValueError("exp4 uses fixed canonical benchmark seeds (5000 and 9100); require --seed-offset 0.")
        r4 = run_exp4_prior_misspecification(smoke=smoke, max_workers=max_workers)
        record_experiment("exp4", r4, format_exp4_markdown)

    post_frozen = verify_frozen_packages_untouched()
    if pre_frozen["option_b_source_sha256"] != post_frozen["option_b_source_sha256"]:
        raise RuntimeError("Frozen Option B source digests changed during OR supplementary suite execution!")

    tot_passes = sum(int(r["oracle_pass_count"]) for r in results.values())
    tot_viols = sum(int(r["zero_slack_violations"]) for r in results.values())
    tot_undec = sum(int(r["undecided_checks"]) for r in results.values())
    elapsed_s = float(time.perf_counter() - t0)

    suite_summary = sanitize_for_json({
        "suite": "or_supplementary_experiments_v1",
        "smoke": bool(smoke),
        "experiments_executed": selected,
        "max_workers": int(max_workers),
        "seed_offset": offset,
        "total_oracle_pass_count": tot_passes,
        "total_zero_slack_violations": tot_viols,
        "total_undecided_checks": tot_undec,
        "all_zero_slack_verified": (tot_viols == 0 and tot_undec == 0),
        "wall_clock_s": elapsed_s,
        "runtime_versions": {
            "python": platform.python_version(),
            "numpy": np.__version__,
            "scipy": scipy.__version__,
            "mpmath": mpmath.__version__,
        },
        "or_supplementary_source_sha256": _suite_source_sha256(),
        "frozen_immutability_check": post_frozen,
        "experiment_summaries": {
            k: {
                "oracle_pass_count": v["oracle_pass_count"],
                "zero_slack_violations": v["zero_slack_violations"],
                "undecided_checks": v["undecided_checks"],
                "wall_clock_s": v["wall_clock_s"],
            }
            for k, v in results.items()
        },
    })

    summary_json_path = out_path / "or_supplementary_summary.json"
    report_md_path = out_path / "REPORT_OR_SUPPLEMENTARY.md"
    manifest_path = out_path / "sha256_manifest.json"

    md_sections.insert(
        3,
        f"- **Aggregate Zero-Slack Oracle**: **`{tot_viols}`** violations, **`{tot_undec}`** undecided (`{tot_passes}` checks passed) in `{_fmt(elapsed_s, 2, suffix='s')}`",
    )
    generated_files[summary_json_path.name] = write_strict_json(summary_json_path, suite_summary)
    generated_files[report_md_path.name] = write_text_atomic(report_md_path, "\n".join(md_sections))

    manifest_payload = {
        "suite": "or_supplementary_experiments_v1",
        "status": "PASS" if suite_summary["all_zero_slack_verified"] else "FAIL_OR_UNDECIDED",
        "smoke": bool(smoke),
        "experiments_executed": selected,
        "generated_files_sha256": generated_files,
        "manifest_digest_sha256": hashlib.sha256(
            "\n".join(f"{k}:{v}" for k, v in sorted(generated_files.items())).encode("utf-8")
        ).hexdigest(),
    }
    write_strict_json(manifest_path, manifest_payload)

    return {
        "summary": suite_summary,
        "manifest": manifest_payload,
        "results": results,
        "output_dir": str(out_path),
    }


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(
        description="Run the Operations Research Supplementary Experiment Suite (SPQL + Kriging-Green)."
    )
    parser.add_argument(
        "--experiments",
        type=str,
        default="exp1,exp2,exp3,exp4",
        help="Comma-separated subset of exp1,exp2,exp3,exp4.",
    )
    parser.add_argument(
        "--smoke",
        action="store_true",
        help="Run fast smoke verification mode instead of full benchmark sweeps.",
    )
    parser.add_argument(
        "--max-workers",
        type=int,
        default=4,
        help="Maximum worker processes for map/network/gamma parallelization.",
    )
    parser.add_argument(
        "--output-dir",
        type=str,
        default=None,
        help="Output directory for JSON, Markdown, and SHA-256 manifest artifacts.",
    )
    parser.add_argument(
        "--seed-offset",
        type=int,
        default=0,
        help="Deterministic integer seed offset (0 uses canonical benchmark seeds).",
    )
    args = parser.parse_args(argv)

    exps = parse_experiment_list(args.experiments)
    out_dir = Path(args.output_dir) if args.output_dir is not None else None
    bundle = run_or_supplementary_suite(
        experiments=exps,
        smoke=bool(args.smoke),
        max_workers=int(args.max_workers),
        output_dir=out_dir,
        seed_offset=int(args.seed_offset),
    )
    s = bundle["summary"]
    print(
        f"[OR-SUPPLEMENTARY] mode={'smoke' if s['smoke'] else 'full'} "
        f"exps={','.join(s['experiments_executed'])} "
        f"passes={s['total_oracle_pass_count']} "
        f"violations={s['total_zero_slack_violations']} "
        f"undecided={s['total_undecided_checks']} "
        f"elapsed={_fmt(s['wall_clock_s'], 2, suffix='s')} "
        f"out={bundle['output_dir']}",
        flush=True,
    )
    return 0 if s["all_zero_slack_verified"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
