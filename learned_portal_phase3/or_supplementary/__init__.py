"""Operations Research Supplementary Experiment Suite (`learned_portal_phase3.or_supplementary`).

Strictly isolated read-only supplementary benchmark package for the *Operations Research*
manuscript reconstruction of SPQL + Kriging-Green Non-Rectangular Certificates.
"""
from __future__ import annotations

from .exp1_radius_false_positives import (
    format_exp1_markdown,
    run_exp1_radius_false_positives,
)
from .exp2_or_fulfillment_network import (
    FulfillmentNetworkSpec,
    build_multi_hub_fulfillment_ssp,
    format_exp2_markdown,
    run_exp2_or_fulfillment_network,
    sample_fulfillment_od_tasks,
)
from .exp3_conservatism_and_gap import (
    compute_multi_query_amortization_tables,
    compute_task_gap_attribution,
    format_exp3_markdown,
    run_exp3_conservatism_and_gap,
)
from .exp4_prior_misspecification import (
    format_exp4_markdown,
    run_exp4_prior_misspecification,
)
from .oracle_and_utils import (
    evaluate_option_a_row_kl_baseline,
    evaluate_plugin_ce_baseline,
    exact_width_ratio,
    verify_frozen_packages_untouched,
    verify_planner_mode_result_zero_slack,
)

__all__ = [
    "FulfillmentNetworkSpec",
    "build_multi_hub_fulfillment_ssp",
    "compute_multi_query_amortization_tables",
    "compute_task_gap_attribution",
    "evaluate_option_a_row_kl_baseline",
    "evaluate_plugin_ce_baseline",
    "exact_width_ratio",
    "format_exp1_markdown",
    "format_exp2_markdown",
    "format_exp3_markdown",
    "format_exp4_markdown",
    "run_exp1_radius_false_positives",
    "run_exp2_or_fulfillment_network",
    "run_exp3_conservatism_and_gap",
    "run_exp4_prior_misspecification",
    "sample_fulfillment_od_tasks",
    "verify_frozen_packages_untouched",
    "verify_planner_mode_result_zero_slack",
]
