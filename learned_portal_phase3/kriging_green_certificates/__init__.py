"""Option B: Kriging-Green Cross-State Structural Certificates for Phase-III SPQL
(`learned_portal_phase3.kriging_green_certificates`).

Strictly isolated subpackage; zero modifications to frozen Phase-I (`green_response/`),
Phase-II (`quotient_phase2/`), top-level Phase-III (`learned_portal_phase3/*.py`),
Option A (`learned_portal_phase3/row_confidence_study/`), or retained archives.
"""
from __future__ import annotations

from .basis_and_priors import (
    ChronologicalSplitDataset,
    GraphGreenBasis,
    SpatialKrigingBasis,
    TransitionEdgeFeatureTable,
    _build_exact_categorical_table,
    _sample_exact_categorical_index,
    build_graph_green_basis,
    build_local_radius_support_csr,
    build_spatial_kriging_basis,
    build_transition_edge_features,
    collect_chronological_split_active,
    collect_chronological_split_passive,
    combine_chronological_datasets,
    compute_median_observed_step,
    compute_support_reference_step,
    farthest_point_landmarks,
    sample_exact_unbiased_bounded_cost,
    select_public_entry_states,
)
from .kriging_cost_certificate import (
    KrigingCostCertificate,
    compute_kriging_cost_bounds,
    verify_finite_feature_cost_contract,
)
from .kriging_transition_certificate import (
    KrigingTransitionCertificate,
    build_kriging_transition_certificate,
    certify_lower_triangular_min_sv,
    compute_bohning_global_hessian_bound,
    compute_row_bohning_matrix,
    solve_whitened_with_residual_bound,
    verify_finite_feature_transition_contract,
)
from .multistep_certificates_and_spql import (
    KrigingGreenSPQLPlanner,
    certify_true_optimal_value_interval,
    certify_true_policy_value_interval,
    deserialize_policy_csr,
    serialize_policy_csr,
    evaluate_global_coupled_policy_upper_bound,
    evaluate_kriging_green_policy_upper_bound,
    solve_kriging_green_robust_policy,
    solve_multistep_optimistic_lower_bound,
)

__all__ = [
    "ChronologicalSplitDataset",
    "GraphGreenBasis",
    "SpatialKrigingBasis",
    "TransitionEdgeFeatureTable",
    "_build_exact_categorical_table",
    "_sample_exact_categorical_index",
    "build_graph_green_basis",
    "build_local_radius_support_csr",
    "build_spatial_kriging_basis",
    "build_transition_edge_features",
    "collect_chronological_split_active",
    "collect_chronological_split_passive",
    "combine_chronological_datasets",
    "compute_median_observed_step",
    "compute_support_reference_step",
    "farthest_point_landmarks",
    "sample_exact_unbiased_bounded_cost",
    "select_public_entry_states",
    "KrigingCostCertificate",
    "compute_kriging_cost_bounds",
    "verify_finite_feature_cost_contract",
    "verify_finite_feature_transition_contract",
    "KrigingTransitionCertificate",
    "build_kriging_transition_certificate",
    "certify_lower_triangular_min_sv",
    "compute_bohning_global_hessian_bound",
    "compute_row_bohning_matrix",
    "solve_whitened_with_residual_bound",
    "KrigingGreenSPQLPlanner",
    "certify_true_optimal_value_interval",
    "certify_true_policy_value_interval",
    "deserialize_policy_csr",
    "serialize_policy_csr",
    "evaluate_global_coupled_policy_upper_bound",
    "evaluate_kriging_green_policy_upper_bound",
    "solve_kriging_green_robust_policy",
    "solve_multistep_optimistic_lower_bound",
]
