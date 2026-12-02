"""Experiment 7 (`exp7_nonoracle_calibration`, Frontier 4A):
Practical Non-Oracle Prefix-Holdout + Asymmetric Safety-Factor Calibration Protocol.

The prefix supplies a zero-oracle empirical tuning prescription. The formal finite-sample
guarantee holds conditional on the calibrated prior containing the true field and the frozen
certificate's other assumptions. Distribution-free all-state coverage, including unvisited
states, cannot be established from the prefix tuning rule. The goodness-of-fit (GoF) fallback
provides an empirical safeguard when it detects misspecification. A GoF pass leaves prior
containment unverified.

  1. **Strict Chronological Prefix-Holdout Partition (`ZERO` Post-Selection Leakage)**:
     Partition a single `T`-step trajectory stream into:
       - **Calibration Prefix (`[0, T_cal)`, default `20%` of `T`, internally split `70% / 30%` into
         `cal_fit` and `cal_val`)**: Selects `(n_cost_basis, B_q_hat, eps_trunc_q_hat, B_theta_hat, eps_logit_hat)`.
       - **Disjoint Certification Suffix (`[T_cal, T)`, remaining `80%` of `T`)**: Passed to
         `KrigingGreenSPQLPlanner` (never overlapping `cal_prefix` in `cost_cert`, `trans_cert`, or `tabular_table`!).
         For Track 2B (`unknown_support_local_radius`), the `80%` suffix is itself chronologically split into
         `suffix_warmup` (`45%` of suffix = `36%` of `T`) + `suffix_inference` (`55%` of suffix = `44%` of `T`)
         inside a verified `ChronologicalSplitDataset`. The calibrated hyperparameters are measurable at
         `T_cal`, and the warmup support is measurable before suffix transition inference starts.

  2. **Zero-Oracle Sieve & Cross-Validated Ridge/MAP Estimation (`NEVER` touches `env.q_true` or `env.P_true`)**:
     - Select `F_0`-measurable `n_cost_basis` from `coords` alone via certified Nystrom Gram conditioning
       (`gram_cert_scale <= 1.001`).
     - Fit cross-validated ridge cost estimator on `(cal_fit, cal_val)` with 1-step iterated Tikhonov
       de-attenuation to obtain `B_q_raw`. Estimate `eps_trunc_q_raw` from the median absolute
       held-out state-mean residual of the fit-only cost model.
     - Fit cross-validated 16-landmark softmax MAP estimator (`B_theta_raw`) and higher-resolution Matern-5/2
       smooth sieve (`p_sieve in {28, 36}`) on `(cal_fit, cal_val)` to estimate the held-out smooth-sieve
       logit-residual 95th-percentile `eps_logit_raw` (using `known_support_csr` in Track 2A and prefix-observed
       Conditional-IIA support `O_fit(i)` in Track 2B).
     - Apply asymmetric safety factor `kappa_safe in {1.25, 1.50, 2.00}` with smooth-regime
       ceilings `(6 * sigma_q, 0.10 * sigma_q, 3.5, 0.08)`. The residual ceilings preserve
       the GoF guard's ability to reject a rough field.

  3. **Fine-Grained Multi-Core Parallelism & Resumable Checkpoints**:
     Parallelizes across all `(env_key, arm_key)` evaluations (`33` independent jobs across 3 environments) with
     atomic per-job JSON checkpoints under `<out_dir>/checkpoints_exp7/` for fast local `--smoke` (`< 20s`) and
     128-core cluster `--full` execution.
"""
from __future__ import annotations

import os
for _k in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "VECLIB_MAXIMUM_THREADS", "NUMEXPR_NUM_THREADS"):
    os.environ[_k] = "1"

import argparse
from concurrent.futures import ProcessPoolExecutor, as_completed
from dataclasses import dataclass
import hashlib
import json
import math
from pathlib import Path
import time
from typing import Any, Dict, List, Optional, Sequence, Tuple

import numpy as np
import scipy.linalg as la
import scipy.sparse as sp

from green_response.core import enforce_single_thread_env
from learned_portal_phase3.kriging_green_certificates import (
    ChronologicalSplitDataset,
    KrigingGreenSPQLPlanner,
    build_spatial_kriging_basis,
    build_transition_edge_features,
    compute_median_observed_step,
    compute_support_reference_step,
)
from learned_portal_phase3.kriging_green_certificates.basis_and_priors import (
    _collect_passive_splits,
    _require_independent_datasets,
)
from learned_portal_phase3.kriging_green_certificates.kriging_transition_certificate import (
    _align_counts_to_support,
    _fit_softmax_map,
)
from learned_portal_phase3.kriging_green_certificates.multistep_certificates_and_spql import (
    _dataset_sha256,
)
from learned_portal_phase3.kriging_green_certificates.run_option_b_dev_benchmark import (
    build_adversarial_cliff_2d_env,
)
from learned_portal_phase3.or_supplementary.exp2_or_fulfillment_network import (
    build_multi_hub_fulfillment_ssp,
    sample_fulfillment_od_tasks,
)
from learned_portal_phase3.or_supplementary.oracle_and_utils import (
    PASS,
    ROOT,
    UNDECIDED,
    VIOLATION,
    _fmt,
    exact_width_ratio,
    post_seal_structural_witnesses,
    sanitize_for_json,
    sha256_file,
    summarize_verified_task_records,
    verify_frozen_packages_untouched,
    verify_planner_mode_result_zero_slack,
    write_strict_json,
    write_text_atomic,
)
from learned_portal_phase3.spql_core import (
    EmpiricalTrajectoryDataset,
    UnknownDiscreteKLEnv,
    build_curved_3d_cave_env,
    sample_unseen_goal_tasks,
)

SMOOTH_3D_ENV = "smooth_3d_seed_5000"
FULFILLMENT_ENV = "fulfillment_seed_7000"
CLIFF_ENV = "adversarial_cliff_seed_9100"
VALID_ENVS: Tuple[str, ...] = (SMOOTH_3D_ENV, FULFILLMENT_ENV, CLIFF_ENV)

DEFAULT_KAPPAS: Tuple[float, ...] = (1.25, 1.50, 2.00)
CALIBRATION_GUARANTEE_SCOPE = "empirical_prefix_heuristic_conditional_on_calibrated_prior_plus_gof_guard"

TRACK_2A = "regime_b2_track2a"
TRACK_2B = "regime_b2_track2b"
TABULAR_KNOWN = "regime_0_tabular_multistep_known"
TABULAR_RADIUS = "regime_0_tabular_multistep_radius"

REFERENCE_ARM_KEYS: Tuple[str, ...] = (
    "tabular_known_100pct_T",
    "tabular_radius_100pct_T",
    "tabular_known_suffix_T",
    "tabular_radius_suffix_T",
    "fixed_default_2a_100pct_T",
)


@dataclass(frozen=True)
class CalibrationTrajectoryBundle:
    """Disjoint chronological partition of a single `T`-step trajectory stream into:
      - `cal_fit_dataset` (`[0, T_fit)`),
      - `cal_val_dataset` (`[T_fit, T_cal)`),
      - `cal_full_dataset` (`[0, T_cal)`),
      - `suffix_full_dataset` (`[T_cal, T)` — 100% disjoint from `cal_full_dataset`!),
      - `suffix_split_2b` (`ChronologicalSplitDataset` partitioning `[T_cal, T)` into `suffix_warmup` + `suffix_inference`),
      - `total_full_dataset` (`[0, T)` — used ONLY for fixed-prior / tabular 100%-budget comparators).
    """
    cal_fit_dataset: EmpiricalTrajectoryDataset
    cal_val_dataset: EmpiricalTrajectoryDataset
    cal_full_dataset: EmpiricalTrajectoryDataset
    suffix_full_dataset: EmpiricalTrajectoryDataset
    suffix_split_2b: ChronologicalSplitDataset
    total_full_dataset: EmpiricalTrajectoryDataset
    cal_frac: float
    cal_fit_subfrac: float
    suffix_track2b_warmup_subfrac: float

    def verify_zero_overlap(self) -> None:
        """Verify memory independence, step additivity, and zero transition overlap between calibration & suffix."""
        _require_independent_datasets(self.cal_fit_dataset, self.cal_val_dataset)
        _require_independent_datasets(self.cal_full_dataset, self.suffix_full_dataset)
        _require_independent_datasets(self.cal_full_dataset, self.suffix_split_2b.warmup_dataset)
        _require_independent_datasets(self.cal_full_dataset, self.suffix_split_2b.inference_dataset)
        self.suffix_split_2b.verify()

        if self.cal_fit_dataset.total_steps + self.cal_val_dataset.total_steps != self.cal_full_dataset.total_steps:
            raise ValueError("Calibration fit + val steps do not sum to cal_full_dataset.total_steps.")
        if self.cal_full_dataset.total_steps + self.suffix_full_dataset.total_steps != self.total_full_dataset.total_steps:
            raise ValueError("Calibration + suffix steps do not sum to total_full_dataset.total_steps.")
        if not np.array_equal(
            self.cal_fit_dataset.visit_counts + self.cal_val_dataset.visit_counts,
            self.cal_full_dataset.visit_counts,
        ):
            raise ValueError("Calibration fit + val visit_counts mismatch.")
        if (self.cal_fit_dataset.trans_counts + self.cal_val_dataset.trans_counts != self.cal_full_dataset.trans_counts).nnz != 0:
            raise ValueError("Calibration fit + val trans_counts mismatch.")
        if not np.array_equal(
            self.cal_full_dataset.visit_counts + self.suffix_full_dataset.visit_counts,
            self.total_full_dataset.visit_counts,
        ):
            raise ValueError("Calibration + suffix visit_counts mismatch.")
        if (self.cal_full_dataset.trans_counts + self.suffix_full_dataset.trans_counts != self.total_full_dataset.trans_counts).nnz != 0:
            raise ValueError("Calibration + suffix trans_counts mismatch.")


def _subtract_window_datasets(
    cum_hi: EmpiricalTrajectoryDataset,
    cum_lo: EmpiricalTrajectoryDataset,
) -> EmpiricalTrajectoryDataset:
    """Form an independent disjoint window dataset `cum_hi - cum_lo` from cumulative prefix splits."""
    N = int(cum_hi.n_states)
    steps = int(cum_hi.total_steps - cum_lo.total_steps)
    if steps <= 0:
        raise ValueError(f"Expected strictly positive window steps, got {steps}.")
    v_diff = np.asarray(cum_hi.visit_counts, dtype=np.int64) - np.asarray(cum_lo.visit_counts, dtype=np.int64)
    c_diff = np.asarray(cum_hi.cost_sums, dtype=float) - np.asarray(cum_lo.cost_sums, dtype=float)
    T_diff = (cum_hi.trans_counts.tocsr() - cum_lo.trans_counts.tocsr()).tocsr()
    T_diff.sum_duplicates()
    T_diff.eliminate_zeros()
    T_diff.sort_indices()
    if np.any(v_diff < 0) or np.any(T_diff.data < 0):
        raise ValueError("Negative counts encountered in cumulative trajectory subtraction.")
    return EmpiricalTrajectoryDataset(
        N, steps, v_diff.copy(), T_diff.copy(), c_diff.copy(),
        float(cum_hi.q_min), float(cum_hi.q_max), float(cum_hi.lam),
    )


def _clone_dataset(ds: EmpiricalTrajectoryDataset) -> EmpiricalTrajectoryDataset:
    T_cp = ds.trans_counts.tocsr(copy=True)
    T_cp.sort_indices()
    return EmpiricalTrajectoryDataset(
        int(ds.n_states),
        int(ds.total_steps),
        np.asarray(ds.visit_counts, dtype=np.int64).copy(),
        T_cp,
        np.asarray(ds.cost_sums, dtype=float).copy(),
        float(ds.q_min),
        float(ds.q_max),
        float(ds.lam),
    )


def collect_calibration_trajectory_bundle(
    env: UnknownDiscreteKLEnv,
    total_steps: int,
    *,
    cal_frac: float = 0.20,
    cal_fit_subfrac: float = 0.70,
    suffix_track2b_warmup_subfrac: float = 0.45,
    episode_len: int = 90,
    seed: int = 4242,
    ambient_reset_prob: float = 0.12,
) -> CalibrationTrajectoryBundle:
    """Collect a single passive stream of `total_steps` and partition it chronologically into
    calibration `(fit, val)` and a 100% disjoint inference suffix (with an internal Track-2B split).
    """
    if not (0.05 <= float(cal_frac) <= 0.50):
        raise ValueError(f"cal_frac must lie in [0.05, 0.50], got {cal_frac}")
    f1 = float(cal_frac) * float(cal_fit_subfrac)
    f2 = float(cal_frac)
    f3 = float(cal_frac) + (1.0 - float(cal_frac)) * float(suffix_track2b_warmup_subfrac)

    sp1, sp2, sp3 = _collect_passive_splits(
        env,
        total_steps=int(total_steps),
        prefix_fracs=(f1, f2, f3),
        episode_len=int(episode_len),
        seed=int(seed),
        ambient_reset_prob=float(ambient_reset_prob),
    )
    cal_fit = _clone_dataset(sp1.warmup_dataset)
    cal_full = _clone_dataset(sp2.warmup_dataset)
    cal_val = _subtract_window_datasets(sp2.warmup_dataset, sp1.warmup_dataset)

    suf_full = _clone_dataset(sp2.inference_dataset)
    suf_warm = _subtract_window_datasets(sp3.warmup_dataset, sp2.warmup_dataset)
    suf_inf = _clone_dataset(sp3.inference_dataset)
    suf_split_2b = ChronologicalSplitDataset._from_collection(
        suf_warm, suf_inf, _clone_dataset(suf_full), suf_warm.total_steps, suf_inf.total_steps
    )
    tot_full = _clone_dataset(sp2.full_dataset)

    bundle = CalibrationTrajectoryBundle(
        cal_fit_dataset=cal_fit,
        cal_val_dataset=cal_val,
        cal_full_dataset=cal_full,
        suffix_full_dataset=suf_full,
        suffix_split_2b=suf_split_2b,
        total_full_dataset=tot_full,
        cal_frac=float(cal_frac),
        cal_fit_subfrac=float(cal_fit_subfrac),
        suffix_track2b_warmup_subfrac=float(suffix_track2b_warmup_subfrac),
    )
    bundle.verify_zero_overlap()
    return bundle


def calibrate_structural_hyperparameters_from_prefix(
    cal_fit_dataset: EmpiricalTrajectoryDataset,
    cal_val_dataset: EmpiricalTrajectoryDataset,
    cal_full_dataset: EmpiricalTrajectoryDataset,
    coords: np.ndarray,
    *,
    support_track: str = "known_local_support",
    known_support_csr: Optional[sp.csr_matrix] = None,
    prior_sigma0: float = 0.40,
    prior_sigma0_self: float = 0.50,
    self_base_logit: float = -1.75,
    sieve_quantile: float = 0.95,
) -> Dict[str, Any]:
    """100% Zero-Oracle Prefix-Holdout Structural Calibrator.

    Accepts ONLY prefix sufficient statistics `(cal_fit_dataset, cal_val_dataset, cal_full_dataset)`
    and public state features `coords` (plus `known_support_csr` in Track 2A). NEVER accepts `env`,
    `q_true`, or `P_true`!

    Returns raw prefix estimates `(n_cost_basis, B_q_raw, eps_trunc_q_raw, B_theta_raw, eps_logit_raw)` and smooth-regime
    admissibility diagnostics, ready for scaling by any safety multiplier `kappa_safe >= 1.0`.
    """
    t0 = time.perf_counter()
    _require_independent_datasets(cal_fit_dataset, cal_val_dataset)
    X = np.asarray(coords, dtype=float)
    N, dim = X.shape
    if X.ndim != 2 or N != int(cal_full_dataset.n_states) or np.any(~np.isfinite(X)):
        raise ValueError("Invalid coords passed to zero-oracle prefix calibrator.")

    q_min = float(cal_full_dataset.q_min)
    q_max = float(cal_full_dataset.q_max)
    q_mid = 0.5 * (q_min + q_max)
    sigma_q = max(1e-6, 0.5 * (q_max - q_min))

    # 1. F_0-measurable Cost Nystrom Landmark Conditioning Guard (purely from `coords`, ZERO data!)
    ell_cost = 0.28 if dim == 2 else 0.40
    cand_cost_landmarks = (96, 64) if dim == 2 else (180, 120, 96)
    selected_cb = None
    for p_try in cand_cost_landmarks:
        cb_try = build_spatial_kriging_basis(
            X, n_landmarks=int(p_try), kernel_kind="rbf", lengthscale=ell_cost, c0_sq=0.25
        )
        selected_cb = cb_try
        if math.isfinite(cb_try.gram_cert_scale) and cb_try.gram_cert_scale <= 1.001:
            break
    assert selected_cb is not None
    Psi_cost = selected_cb.Psi
    p_eff_cost = Psi_cost.shape[1]

    # 2. Cross-Validated Prefix Cost Ridge + 1-Step Iterated Tikhonov De-Attenuation
    v_fit = np.asarray(cal_fit_dataset.visit_counts, dtype=float)
    c_fit = np.asarray(cal_fit_dataset.cost_sums, dtype=float)
    v_val = np.asarray(cal_val_dataset.visit_counts, dtype=float)
    c_val = np.asarray(cal_val_dataset.cost_sums, dtype=float)
    v_cal = np.asarray(cal_full_dataset.visit_counts, dtype=float)
    c_cal = np.asarray(cal_full_dataset.cost_sums, dtype=float)

    vis_f = v_fit > 0.0
    vis_v = v_val > 0.0
    vis_c = v_cal > 0.0

    # Evaluate from stronger to weaker regularization so flat/low-sample validation prefers smooth fits
    lam_grid_q = (10.0, 5.0, 2.5, 1.0, 0.50, 0.25, 0.10, 0.05)
    best_lam_q = 1.0
    best_val_mse = float("inf")
    eps_trunc_q_raw = 0.0
    if np.any(vis_f) and np.any(vis_v):
        w_Psi_f = Psi_cost[vis_f] * np.sqrt(v_fit[vis_f])[:, None]
        G_f = w_Psi_f.T @ w_Psi_f
        b_f = Psi_cost[vis_f].T @ (c_fit[vis_f] - v_fit[vis_f] * q_mid)
        y_val_mean = (c_val[vis_v] / v_val[vis_v]) - q_mid
        for lam_try in lam_grid_q:
            w_try = la.solve(G_f + float(lam_try) * np.eye(p_eff_cost), b_f, assume_a="pos")
            pred_v = Psi_cost[vis_v] @ w_try
            mse = float(np.sum(v_val[vis_v] * ((y_val_mean - pred_v) ** 2)))
            if mse < best_val_mse - 1e-12:
                best_val_mse = mse
                best_lam_q = float(lam_try)
        V_fit = G_f + best_lam_q * np.eye(p_eff_cost)
        w_fit = la.solve(V_fit, b_f, assume_a="pos")
        w_fit += la.solve(V_fit, b_f - G_f @ w_fit, assume_a="pos")
        # A median across visited validation states limits the effect of noisy single visits.
        eps_trunc_q_raw = float(np.median(np.abs(y_val_mean - Psi_cost[vis_v] @ w_fit)))

    if np.any(vis_c):
        w_Psi_c = Psi_cost[vis_c] * np.sqrt(v_cal[vis_c])[:, None]
        G_c = w_Psi_c.T @ w_Psi_c
        b_c = Psi_cost[vis_c].T @ (c_cal[vis_c] - v_cal[vis_c] * q_mid)
        V_c = G_c + best_lam_q * np.eye(p_eff_cost)
        w_ridge = la.solve(V_c, b_c, assume_a="pos")
        w_debias = w_ridge + la.solve(V_c, b_c - (G_c @ w_ridge), assume_a="pos")
        w_ridge_norm = float(np.linalg.norm(w_ridge))
        w_debias_norm = float(np.linalg.norm(w_debias))
    else:
        w_ridge_norm = 0.0
        w_debias_norm = 0.0

    b_q_floor = 0.50 * sigma_q
    b_q_ceiling = 6.0 * sigma_q
    b_q_raw = max(w_debias_norm, b_q_floor)
    eps_trunc_q_ceiling = 0.10 * sigma_q

    # 3. Prefix Transition Support Construction (`known_support_csr` in 2A, Conditional-IIA `O_fit(i)` in 2B)
    if support_track == "known_local_support":
        if known_support_csr is None:
            raise ValueError("known_local_support calibration requires known_support_csr.")
        M_cal = known_support_csr.tocsr(copy=True)
        M_cal.sum_duplicates()
        M_cal.eliminate_zeros()
        M_cal.sort_indices()
        M_cal.data[:] = 1.0
        h_ref = compute_support_reference_step(X, M_cal)
        _, k_fit_m = _align_counts_to_support(cal_fit_dataset.trans_counts, M_cal)
        _, k_val_m = _align_counts_to_support(cal_val_dataset.trans_counts, M_cal)
        _, k_cal_m = _align_counts_to_support(cal_full_dataset.trans_counts, M_cal)
        v_fit_m = np.asarray(cal_fit_dataset.visit_counts, dtype=np.int64)
        v_val_m = np.asarray(cal_val_dataset.visit_counts, dtype=np.int64)
        v_cal_m = np.asarray(cal_full_dataset.visit_counts, dtype=np.int64)
    elif support_track == "unknown_support_local_radius":
        h_ref = compute_median_observed_step(X, cal_fit_dataset.trans_counts)
        T_fit_csr = cal_fit_dataset.trans_counts.tocsr(copy=True)
        T_fit_csr.sum_duplicates()
        T_fit_csr.eliminate_zeros()
        T_fit_csr.sort_indices()
        deg_fit = np.diff(T_fit_csr.indptr)
        has_o_fit = deg_fit >= 1
        if np.all(has_o_fit):
            M_cal = T_fit_csr.copy()
            M_cal.data[:] = 1.0
        else:
            f_coo = T_fit_csr.tocoo()
            empty_r = np.flatnonzero(~has_o_fit).astype(np.int64)
            r_cat = np.concatenate([f_coo.row.astype(np.int64), empty_r])
            c_cat = np.concatenate([f_coo.col.astype(np.int64), empty_r])
            M_cal = sp.csr_matrix((np.ones(len(r_cat), dtype=float), (r_cat, c_cat)), shape=(N, N))
            M_cal.sum_duplicates()
            M_cal.data[:] = 1.0
            M_cal.sort_indices()

        m_deg = np.diff(M_cal.indptr)
        m_rows = np.repeat(np.arange(N, dtype=np.int64), m_deg)
        m_keys = m_rows * N + M_cal.indices.astype(np.int64)

        def _extract_in_mcal(T_src: sp.csr_matrix) -> Tuple[np.ndarray, np.ndarray]:
            T_c = T_src.tocsr(copy=True)
            T_c.sum_duplicates()
            T_c.eliminate_zeros()
            T_c.sort_indices()
            k_out = np.zeros(M_cal.nnz, dtype=float)
            if T_c.nnz > 0:
                td = np.diff(T_c.indptr)
                tr = np.repeat(np.arange(N, dtype=np.int64), td)
                valid = has_o_fit[tr]
                if np.any(valid):
                    tk = tr[valid] * N + T_c.indices[valid].astype(np.int64)
                    locs = np.searchsorted(m_keys, tk)
                    in_m = (locs < len(m_keys)) & (m_keys[np.minimum(locs, len(m_keys) - 1)] == tk)
                    if np.any(in_m):
                        k_out[locs[in_m]] = T_c.data[valid][in_m]
            v_in = np.where(has_o_fit, np.rint(np.add.reduceat(k_out, M_cal.indptr[:-1])).astype(np.int64), 0)
            return k_out, v_in

        k_fit_m, v_fit_m = _extract_in_mcal(cal_fit_dataset.trans_counts)
        k_val_m, v_val_m = _extract_in_mcal(cal_val_dataset.trans_counts)
        k_cal_m, v_cal_m = _extract_in_mcal(cal_full_dataset.trans_counts)
    else:
        raise ValueError(f"Unknown support_track: {support_track}")

    deg_m = np.diff(M_cal.indptr)
    multi_row = deg_m > 1

    # 4. Cross-Validated Coarse (16-landmark) & Smooth-Sieve (28/36-landmark Matern-5/2) Transition Fits
    ell_tr = 0.42 if dim == 2 else 0.48
    tb_16 = build_spatial_kriging_basis(X, n_landmarks=16, kernel_kind="rbf", lengthscale=ell_tr, c0_sq=0.25)
    et_16 = build_transition_edge_features(M_cal, X, tb_16.Psi, h_med=h_ref, self_base_logit=float(self_base_logit))

    p_sieve = 28 if dim == 2 else 36
    tb_sv = build_spatial_kriging_basis(
        X, n_landmarks=p_sieve, kernel_kind="matern52", lengthscale=1.15 * ell_tr, c0_sq=0.25
    )
    et_sv = build_transition_edge_features(M_cal, X, tb_sv.Psi, h_med=h_ref, self_base_logit=float(self_base_logit))

    v_fit_eff = np.where(multi_row, v_fit_m, 0)
    k_fit_eff = np.where(multi_row[et_16.row_ids], k_fit_m, 0.0)
    v_val_eff = np.where(multi_row, v_val_m, 0)
    k_val_eff = np.where(multi_row[et_16.row_ids], k_val_m, 0.0)
    v_cal_eff = np.where(multi_row, v_cal_m, 0)
    k_cal_eff = np.where(multi_row[et_16.row_ids], k_cal_m, 0.0)

    def _prior_inv_diag(et) -> Tuple[np.ndarray, np.ndarray]:
        ps = np.full(et.p_total, float(prior_sigma0), dtype=float)
        ps[et.dim * et.p_drift:] = float(prior_sigma0_self)
        return ps, (1.0 / ps) ** 2

    def _eval_cond_val_nll(et, theta_vec: np.ndarray) -> float:
        if not np.any(v_val_eff > 0):
            return 0.0
        logits = et.base_logits + (et.Phi_edges @ theta_vec)
        rs = et.support_csr.indptr[:-1]
        mx = np.maximum.reduceat(logits, rs)
        lse = mx + np.log(np.add.reduceat(np.exp(logits - mx[et.row_ids]), rs))
        vis_mask = v_val_eff > 0
        return -float(np.dot(k_val_eff, logits) - np.dot(v_val_eff[vis_mask], lse[vis_mask]))

    ps_16, inv_16 = _prior_inv_diag(et_16)
    alpha_grid_16 = (32.0, 16.0, 8.0, 4.0, 2.0, 1.0, 0.5)
    best_alpha_16 = alpha_grid_16[0]
    best_nll_16 = float("inf")
    for a in alpha_grid_16:
        nll_a = _eval_cond_val_nll(et_16, _fit_softmax_map(et_16, k_fit_eff, v_fit_eff, inv_16 * float(a))[0])
        if nll_a < best_nll_16 - 1e-9:
            best_nll_16 = nll_a
            best_alpha_16 = float(a)
    th_16, _, _, _ = _fit_softmax_map(et_16, k_cal_eff, v_cal_eff, inv_16 * best_alpha_16)
    theta_whitened_norm = float(np.linalg.norm(th_16 / ps_16))

    ps_sv, inv_sv = _prior_inv_diag(et_sv)
    alpha_grid_sv = (64.0, 32.0, 16.0, 8.0, 4.0, 2.0, 1.0)
    best_alpha_sv = alpha_grid_sv[0]
    best_nll_sv = float("inf")
    for a in alpha_grid_sv:
        nll_a = _eval_cond_val_nll(et_sv, _fit_softmax_map(et_sv, k_fit_eff, v_fit_eff, inv_sv * float(a))[0])
        if nll_a < best_nll_sv - 1e-9:
            best_nll_sv = nll_a
            best_alpha_sv = float(a)
    th_sv, _, _, _ = _fit_softmax_map(et_sv, k_cal_eff, v_cal_eff, inv_sv * best_alpha_sv)

    diff_sieve = (et_sv.Phi_edges @ th_sv) - (et_16.Phi_edges @ th_16)
    m_starts = M_cal.indptr[:-1]
    row_spans = 0.5 * (np.maximum.reduceat(diff_sieve, m_starts) - np.minimum.reduceat(diff_sieve, m_starts))
    well_obs_rows = multi_row & (v_cal_eff >= 3)
    checked_spans = row_spans[well_obs_rows] if np.any(well_obs_rows) else row_spans[multi_row]
    if len(checked_spans) > 0:
        sieve_q = float(np.quantile(checked_spans, float(sieve_quantile)))
        sieve_max = float(np.max(checked_spans))
    else:
        sieve_q = 0.015
        sieve_max = 0.015

    b_theta_floor = 0.45
    b_theta_ceiling = 3.50
    eps_logit_floor = 0.010
    eps_logit_ceiling = 0.080

    b_theta_raw = max(theta_whitened_norm, b_theta_floor)
    eps_logit_raw = max(sieve_q, eps_logit_floor)

    roughness_warning = bool(
        w_debias_norm > b_q_ceiling
        or theta_whitened_norm > b_theta_ceiling
        or sieve_q > eps_logit_ceiling
    )

    return {
        "support_track": support_track,
        "n_cost_basis_selected": int(selected_cb.n_landmarks_requested),
        "cost_gram_cert_scale": float(selected_cb.gram_cert_scale),
        "best_lam_q_cv": best_lam_q,
        "w_ridge_norm": w_ridge_norm,
        "w_debias_norm": w_debias_norm,
        "B_q_raw": b_q_raw,
        "B_q_smooth_ceiling": b_q_ceiling,
        "eps_trunc_q_raw": eps_trunc_q_raw,
        "eps_trunc_q_smooth_ceiling": eps_trunc_q_ceiling,
        "best_alpha_theta16_cv": float(best_alpha_16),
        "best_alpha_sieve_cv": float(best_alpha_sv),
        "p_sieve_landmarks": int(p_sieve),
        "theta_whitened_norm": theta_whitened_norm,
        "B_theta_raw": b_theta_raw,
        "B_theta_smooth_ceiling": b_theta_ceiling,
        "sieve_quantile_level": float(sieve_quantile),
        "sieve_logit_q": sieve_q,
        "sieve_logit_max": sieve_max,
        "eps_logit_raw": eps_logit_raw,
        "eps_logit_smooth_ceiling": eps_logit_ceiling,
        "prefix_roughness_warning": roughness_warning,
        "calibration_ms": 1000.0 * (time.perf_counter() - t0),
    }


def apply_asymmetric_safety_factor(
    cal_info: Dict[str, Any],
    kappa_safe: float,
) -> Dict[str, Any]:
    """Inflate prefix estimates by `kappa_safe >= 1.0` and apply the smooth-regime ceilings."""
    kap = float(kappa_safe)
    if not math.isfinite(kap) or kap < 1.0:
        raise ValueError(f"kappa_safe must be >= 1.0, got {kappa_safe}")
    b_q_hat = min(kap * float(cal_info["B_q_raw"]), float(cal_info["B_q_smooth_ceiling"]))
    eps_trunc_q_hat = min(kap * float(cal_info["eps_trunc_q_raw"]), float(cal_info["eps_trunc_q_smooth_ceiling"]))
    b_theta_hat = min(kap * float(cal_info["B_theta_raw"]), float(cal_info["B_theta_smooth_ceiling"]))
    eps_logit_hat = min(kap * float(cal_info["eps_logit_raw"]), float(cal_info["eps_logit_smooth_ceiling"]))
    return {
        "kappa_safe": kap,
        "n_cost_basis": int(cal_info["n_cost_basis_selected"]),
        "B_q_hat": b_q_hat,
        "eps_trunc_q_hat": eps_trunc_q_hat,
        "B_theta_hat": b_theta_hat,
        "eps_logit_hat": eps_logit_hat,
        "capped_by_smooth_ceiling": bool(
            kap * float(cal_info["B_q_raw"]) > float(cal_info["B_q_smooth_ceiling"])
            or kap * float(cal_info["eps_trunc_q_raw"]) > float(cal_info["eps_trunc_q_smooth_ceiling"])
            or kap * float(cal_info["B_theta_raw"]) > float(cal_info["B_theta_smooth_ceiling"])
            or kap * float(cal_info["eps_logit_raw"]) > float(cal_info["eps_logit_smooth_ceiling"])
        ),
    }


def _build_env_instance(env_key: str, smoke: bool):
    """Construct canonical environment, tasks, and trajectory collection parameters."""
    if env_key == SMOOTH_3D_ENV:
        gn = 20 if smoke else 38
        total_steps = 40_000 if smoke else 460_000
        n_tasks = 2 if smoke else 24
        goal_rad = 6 if smoke else 12
        env = build_curved_3d_cave_env(seed=5000, gn=gn)
        tasks = sample_unseen_goal_tasks(env, n_tasks=n_tasks, seed=5600, goal_radius_nodes=goal_rad, avoid_states=None)
        r_max = 1.05 * (2.0 / float(gn - 1))
        episode_len = 100
        traj_seed = 5300
        amb_reset = 0.12
    elif env_key == FULFILLMENT_ENV:
        spec = build_multi_hub_fulfillment_ssp(seed=7000, small_smoke=False)
        env = spec.env
        total_steps = 32_000 if smoke else 240_000
        n_tasks = 2 if smoke else 16
        goal_rad = 8
        tasks = sample_fulfillment_od_tasks(spec, n_tasks=n_tasks, seed=7800, goal_radius_nodes=goal_rad)
        r_max = 1.05 * spec.h_op
        episode_len = 90
        traj_seed = 7400
        amb_reset = 0.12
    elif env_key == CLIFF_ENV:
        grid_n = 20 if smoke else 24
        total_steps = 24_000 if smoke else 60_000
        n_tasks = 2 if smoke else 24
        goal_rad = 4 if smoke else 5
        env = build_adversarial_cliff_2d_env(seed=9100, grid_n=grid_n)
        tasks = sample_unseen_goal_tasks(env, n_tasks=n_tasks, seed=9300, goal_radius_nodes=goal_rad, avoid_states=None)
        r_max = 1.05 * (2.0 / float(grid_n - 1))
        episode_len = 80
        traj_seed = 9200
        amb_reset = 1.0
    else:
        raise ValueError(f"Unknown env_key: {env_key}")

    sup_true = (env.P_true > 0).astype(float).tocsr()
    sup_true.sort_indices()
    return env, sup_true, tasks, r_max, total_steps, episode_len, traj_seed, amb_reset


def _evaluate_planner_on_tasks(
    env: UnknownDiscreteKLEnv,
    sup_true: sp.csr_matrix,
    tasks: Sequence[Tuple[int, np.ndarray]],
    planner: KrigingGreenSPQLPlanner,
) -> Dict[str, Any]:
    coarse_recs: List[Dict[str, Any]] = []
    full_recs: List[Dict[str, Any]] = []
    v_star_cache: Dict[int, Tuple[Any, Any]] = {}
    for t_idx, (s0, gm) in enumerate(tasks):
        lo_pair = planner.certify_lower_bounds_pair(s0, gm, include_row_kl_bound=True)
        rc = planner.solve_coarse_spql_policy(
            s0, gm, precomputed_lower=lo_pair, include_row_kl_lower=True, polish_rounds=0
        )
        rf = planner.solve_full_resolution_policy(
            s0, gm, precomputed_lower=lo_pair, include_row_kl_lower=True, improvement_rounds=1
        )
        coarse_recs.append(
            verify_planner_mode_result_zero_slack(
                env, sup_true, s0, gm, rc, v_star_cache=v_star_cache, cache_key=t_idx
            )
        )
        full_recs.append(
            verify_planner_mode_result_zero_slack(
                env, sup_true, s0, gm, rf, v_star_cache=v_star_cache, cache_key=t_idx
            )
        )

    cc = planner.cost_cert
    tc = planner.trans_cert
    is_tabular = str(planner.regime).startswith("regime_0_tabular")
    coarse_sum = summarize_verified_task_records(coarse_recs)
    full_sum = summarize_verified_task_records(full_recs)
    return {
        "regime": planner.regime,
        "offline_init_ms": float(planner.offline_init_ms),
        "effective_config": dict(planner.effective_config),
        "cost_gof_passed": bool(cc.gof_passed) if cc is not None else None,
        "cost_gof_fallback": bool(cc.gof_fallback_triggered) if cc is not None else False,
        "cost_gof_reason": str(cc.gof_reason) if cc is not None else "tabular_kt",
        "trans_gof_passed": bool(tc.gof_passed) if tc is not None else None,
        "trans_gof_fallback": bool(tc.gof_fallback_triggered) if tc is not None else False,
        "trans_gof_reason": str(tc.gof_reason) if tc is not None else "tabular_row_kl_cp",
        "post_seal_witnesses": None if is_tabular else post_seal_structural_witnesses(env, planner),
        "deployed_value_oracle": {
            mode: {
                status: sum(rec["upper_checks"]["deployed"]["U"] == status for rec in records)
                for status in (PASS, VIOLATION, UNDECIDED)
            }
            for mode, records in (("coarse_spql", coarse_recs), ("full_res", full_recs))
        },
        "oracle_pass_count": int(coarse_sum["oracle_pass_count"] + full_sum["oracle_pass_count"]),
        "zero_slack_violations": int(coarse_sum["zero_slack_violations"] + full_sum["zero_slack_violations"]),
        "undecided_checks": int(coarse_sum["undecided_checks"] + full_sum["undecided_checks"]),
        "coarse_spql": {
            "summary": coarse_sum,
            "tasks": coarse_recs,
        },
        "full_res": {
            "summary": full_sum,
            "tasks": full_recs,
        },
    }


def _checkpoint_binding(bundle: CalibrationTrajectoryBundle, arm_config: Dict[str, Any]) -> Dict[str, Any]:
    return {
        "source_sha256": sha256_file(Path(__file__).resolve()),
        "job_spec_sha256": hashlib.sha256(
            json.dumps(arm_config, sort_keys=True, allow_nan=False).encode("utf-8")
        ).hexdigest(),
        "dataset_digests": {
            "prefix_dataset_sha256": _dataset_sha256(bundle.cal_full_dataset),
            "prefix_fit_dataset_sha256": _dataset_sha256(bundle.cal_fit_dataset),
            "prefix_val_dataset_sha256": _dataset_sha256(bundle.cal_val_dataset),
            "suffix_dataset_sha256": _dataset_sha256(bundle.suffix_full_dataset),
            "suffix_warmup_dataset_sha256": _dataset_sha256(bundle.suffix_split_2b.warmup_dataset),
            "suffix_inference_dataset_sha256": _dataset_sha256(bundle.suffix_split_2b.inference_dataset),
            "total_dataset_sha256": _dataset_sha256(bundle.total_full_dataset),
        },
    }


def _load_matching_checkpoint(path: Optional[Path], binding: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    if path is None:
        return None
    try:
        cached = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    if isinstance(cached, dict) and all(cached.get(key) == value for key, value in binding.items()):
        cached["loaded_from_checkpoint"] = True
        return cached
    return None


def _evaluate_prefix_calibration_job(job: Dict[str, Any]) -> Dict[str, Any]:
    """Phase 1 worker: run zero-oracle prefix calibration `(cal_2a, cal_2b)` for one environment."""
    enforce_single_thread_env(force=True)
    env_key = str(job["env_key"])
    smoke = bool(job["smoke"])
    cal_frac = float(job["cal_frac"])
    ckpt_dir_str = job.get("checkpoint_dir")
    resume = bool(job.get("resume", True))
    ckpt_path = Path(ckpt_dir_str) / f"prefix__{env_key}.json" if ckpt_dir_str else None

    env, sup_true, tasks, _, total_steps, ep_len, traj_seed, amb_reset = _build_env_instance(env_key, smoke)
    bundle = collect_calibration_trajectory_bundle(
        env, total_steps=total_steps, cal_frac=cal_frac, episode_len=ep_len, seed=traj_seed, ambient_reset_prob=amb_reset
    )
    binding = _checkpoint_binding(bundle, {
        "phase": "prefix_cal", "env_key": env_key, "smoke": smoke, "cal_frac": cal_frac,
    })
    cached = _load_matching_checkpoint(ckpt_path, binding) if resume else None
    if cached is not None:
        return cached

    cal_2a = calibrate_structural_hyperparameters_from_prefix(
        bundle.cal_fit_dataset, bundle.cal_val_dataset, bundle.cal_full_dataset,
        env.coords, support_track="known_local_support", known_support_csr=sup_true,
    )
    cal_2b = calibrate_structural_hyperparameters_from_prefix(
        bundle.cal_fit_dataset, bundle.cal_val_dataset, bundle.cal_full_dataset,
        env.coords, support_track="unknown_support_local_radius", known_support_csr=None,
    )
    out = sanitize_for_json({
        "env_key": env_key,
        **binding,
        "loaded_from_checkpoint": False,
        "n_states": int(env.n_states),
        "n_tasks": len(tasks),
        "total_steps": int(total_steps),
        "cal_prefix_steps": int(bundle.cal_full_dataset.total_steps),
        "cal_fit_steps": int(bundle.cal_fit_dataset.total_steps),
        "cal_val_steps": int(bundle.cal_val_dataset.total_steps),
        "suffix_total_steps": int(bundle.suffix_full_dataset.total_steps),
        "suffix_2b_warmup_steps": int(bundle.suffix_split_2b.warmup_budget_steps),
        "suffix_2b_inference_steps": int(bundle.suffix_split_2b.inference_budget_steps),
        "prefix_calibration_raw": {
            TRACK_2A: cal_2a,
            TRACK_2B: cal_2b,
        },
    })
    if ckpt_path is not None:
        write_strict_json(ckpt_path, out)
    return out


def _evaluate_arm_certification_job(job: Dict[str, Any]) -> Dict[str, Any]:
    """Phase 2 worker: certify and oracle-verify one `(env_key, arm_id)` planner slice."""
    enforce_single_thread_env(force=True)
    env_key = str(job["env_key"])
    arm_id = str(job["arm_id"])
    smoke = bool(job["smoke"])
    cal_frac = float(job["cal_frac"])
    delta = float(job["delta"])
    eps_tol = float(job["eps_tol"])
    scaled_hp = job.get("scaled_hp")

    ckpt_dir_str = job.get("checkpoint_dir")
    resume = bool(job.get("resume", True))
    ckpt_path = Path(ckpt_dir_str) / f"arm__{env_key}__{arm_id}.json" if ckpt_dir_str else None

    t_arm = time.perf_counter()
    env, sup_true, tasks, r_max, total_steps, ep_len, traj_seed, amb_reset = _build_env_instance(env_key, smoke)
    bundle = collect_calibration_trajectory_bundle(
        env, total_steps=total_steps, cal_frac=cal_frac, episode_len=ep_len, seed=traj_seed, ambient_reset_prob=amb_reset
    )
    binding = _checkpoint_binding(bundle, {
        "phase": "arm_cert",
        "env_key": env_key,
        "arm_id": arm_id,
        "smoke": smoke,
        "cal_frac": cal_frac,
        "delta": delta,
        "eps_tol": eps_tol,
        "scaled_hp": scaled_hp,
    })
    expected_digests = job.get("prefix_phase_dataset_digests")
    if expected_digests is not None and binding["dataset_digests"] != expected_digests:
        raise RuntimeError(f"Experiment 7 trajectory changed between phases for {env_key}.")
    cached = _load_matching_checkpoint(ckpt_path, binding) if resume else None
    if cached is not None and cached.get("zero_slack_violations") == 0 and cached.get("undecided_checks") == 0:
        return cached

    if arm_id == "tabular_known_100pct_T":
        pl = KrigingGreenSPQLPlanner(
            bundle.total_full_dataset, regime=TABULAR_KNOWN, coords=None, known_support_csr=sup_true, delta=delta, eps_tol=eps_tol
        )
    elif arm_id == "tabular_radius_100pct_T":
        pl = KrigingGreenSPQLPlanner(
            bundle.total_full_dataset, regime=TABULAR_RADIUS, coords=env.coords, known_support_csr=None, r_max=r_max, delta=delta, eps_tol=eps_tol
        )
    elif arm_id == "tabular_known_suffix_T":
        pl = KrigingGreenSPQLPlanner(
            bundle.suffix_full_dataset, regime=TABULAR_KNOWN, coords=None, known_support_csr=sup_true, delta=delta, eps_tol=eps_tol
        )
    elif arm_id == "tabular_radius_suffix_T":
        pl = KrigingGreenSPQLPlanner(
            bundle.suffix_full_dataset, regime=TABULAR_RADIUS, coords=env.coords, known_support_csr=None, r_max=r_max, delta=delta, eps_tol=eps_tol
        )
    elif arm_id == "fixed_default_2a_100pct_T":
        pl = KrigingGreenSPQLPlanner(
            bundle.total_full_dataset, regime=TRACK_2A, coords=env.coords, known_support_csr=sup_true, delta=delta, eps_tol=eps_tol
        )
    elif arm_id.startswith("cal_2a_k"):
        assert scaled_hp is not None
        pl = KrigingGreenSPQLPlanner(
            bundle.suffix_full_dataset,
            regime=TRACK_2A,
            coords=env.coords,
            known_support_csr=sup_true,
            n_cost_basis=int(scaled_hp["n_cost_basis"]),
            B_q=float(scaled_hp["B_q_hat"]),
            eps_trunc_q=float(scaled_hp["eps_trunc_q_hat"]),
            B_theta=float(scaled_hp["B_theta_hat"]),
            eps_logit_inf=float(scaled_hp["eps_logit_hat"]),
            delta=delta,
            eps_tol=eps_tol,
        )
    elif arm_id.startswith("cal_2b_k"):
        assert scaled_hp is not None
        pl = KrigingGreenSPQLPlanner(
            bundle.suffix_split_2b.inference_dataset,
            regime=TRACK_2B,
            coords=env.coords,
            known_support_csr=None,
            r_max=r_max,
            split_dataset=bundle.suffix_split_2b,
            n_cost_basis=int(scaled_hp["n_cost_basis"]),
            B_q=float(scaled_hp["B_q_hat"]),
            eps_trunc_q=float(scaled_hp["eps_trunc_q_hat"]),
            B_theta=float(scaled_hp["B_theta_hat"]),
            eps_logit_inf=float(scaled_hp["eps_logit_hat"]),
            delta=delta,
            eps_tol=eps_tol,
        )
    else:
        raise ValueError(f"Unknown arm_id: {arm_id}")

    eval_res = _evaluate_planner_on_tasks(env, sup_true, tasks, pl)
    out = sanitize_for_json({
        "env_key": env_key,
        "arm_id": arm_id,
        **binding,
        "loaded_from_checkpoint": False,
        "calibrated_hyperparameters": scaled_hp,
        **eval_res,
        "wall_clock_s": float(time.perf_counter() - t_arm),
    })
    if ckpt_path is not None:
        write_strict_json(ckpt_path, out)
    return out


def _kappa_key(kappa: float) -> str:
    return f"kappa_{kappa!r}"


def _calibrated_pass_rates(arms: Sequence[Dict[str, Any]]) -> Dict[str, Any]:
    """Track witness and GoF passes per arm, and oracle passes per conclusive or undecided check."""
    witness_passes = 0
    gof_passes = 0
    oracle_passes = 0
    oracle_checks = 0
    for arm in arms:
        witnesses = arm.get("post_seal_witnesses") or {}
        witness_passes += all(
            (witnesses.get(contract) or {}).get("passed") is True
            for contract in ("cost_contract", "transition_contract")
        )
        gof_passes += arm["cost_gof_passed"] is True and arm["trans_gof_passed"] is True
        oracle_passes += arm["oracle_pass_count"]
        oracle_checks += arm["oracle_pass_count"] + arm["zero_slack_violations"] + arm["undecided_checks"]
    n_arms = len(arms)
    return {
        "empirical_witness_pass_count": witness_passes,
        "empirical_witness_pass_rate": witness_passes / n_arms if n_arms else None,
        "gof_pass_count": gof_passes,
        "gof_pass_rate": gof_passes / n_arms if n_arms else None,
        "calibrated_arm_count": n_arms,
        "zero_slack_oracle_pass_count": oracle_passes,
        "zero_slack_oracle_check_count": oracle_checks,
        "zero_slack_oracle_pass_rate": oracle_passes / oracle_checks if oracle_checks else None,
    }


def run_exp7_nonoracle_calibration(
    *,
    smoke: bool = False,
    max_workers: int = 8,
    output_dir: Optional[Path] = None,
    envs: Optional[Sequence[str]] = None,
    kappas: Optional[Sequence[float]] = None,
    cal_frac: float = 0.20,
    resume: bool = True,
) -> Dict[str, Any]:
    """Execute Frontier 4A Non-Oracle Prefix-Holdout + Asymmetric Safety-Factor Calibration (`exp7`)."""
    enforce_single_thread_env(force=True)
    t0 = time.perf_counter()
    pre_manifest = verify_frozen_packages_untouched()
    source_sha256 = sha256_file(Path(__file__).resolve())

    sel_envs = tuple(envs) if envs is not None else VALID_ENVS
    for ek in sel_envs:
        if ek not in VALID_ENVS:
            raise ValueError(f"Unknown environment `{ek}`; expected subset of {VALID_ENVS}.")
    eff_kappas = tuple(dict.fromkeys(float(k) for k in (kappas if kappas is not None else DEFAULT_KAPPAS)))
    if any(not math.isfinite(k) or k < 1.0 for k in eff_kappas):
        raise ValueError("Safety multipliers must be finite and at least 1.0.")

    ckpt_dir = (Path(output_dir).resolve() / "checkpoints_exp7") if output_dir is not None else None
    if ckpt_dir is not None:
        ckpt_dir.mkdir(parents=True, exist_ok=True)

    # Phase 1: Zero-oracle prefix calibration per environment
    prefix_jobs = [
        {
            "env_key": ek,
            "smoke": bool(smoke),
            "cal_frac": float(cal_frac),
            "checkpoint_dir": str(ckpt_dir) if ckpt_dir is not None else None,
            "resume": bool(resume),
        }
        for ek in sel_envs
    ]
    w_p1 = max(1, min(int(max_workers), len(prefix_jobs)))
    if w_p1 == 1:
        prefix_results = [_evaluate_prefix_calibration_job(jb) for jb in prefix_jobs]
    else:
        with ProcessPoolExecutor(max_workers=w_p1) as ex:
            prefix_results = list(ex.map(_evaluate_prefix_calibration_job, prefix_jobs))
    prefix_by_env = {r["env_key"]: r for r in prefix_results}

    # Phase 2: Fan out all reference + calibrated planner arms across `max_workers`
    arm_jobs: List[Dict[str, Any]] = []
    for ek in sel_envs:
        p_info = prefix_by_env[ek]
        for ref_id in REFERENCE_ARM_KEYS:
            arm_jobs.append({
                "env_key": ek,
                "arm_id": ref_id,
                "smoke": bool(smoke),
                "cal_frac": float(cal_frac),
                "delta": 0.05,
                "eps_tol": 0.15,
                "scaled_hp": None,
                "prefix_phase_dataset_digests": p_info["dataset_digests"],
                "checkpoint_dir": str(ckpt_dir) if ckpt_dir is not None else None,
                "resume": bool(resume),
            })
        for kap in eff_kappas:
            k_tag = _kappa_key(kap)
            hp_2a = apply_asymmetric_safety_factor(p_info["prefix_calibration_raw"][TRACK_2A], kap)
            hp_2b = apply_asymmetric_safety_factor(p_info["prefix_calibration_raw"][TRACK_2B], kap)
            arm_jobs.append({
                "env_key": ek,
                "arm_id": f"cal_2a_{k_tag}",
                "smoke": bool(smoke),
                "cal_frac": float(cal_frac),
                "delta": 0.05,
                "eps_tol": 0.15,
                "scaled_hp": hp_2a,
                "prefix_phase_dataset_digests": p_info["dataset_digests"],
                "checkpoint_dir": str(ckpt_dir) if ckpt_dir is not None else None,
                "resume": bool(resume),
            })
            arm_jobs.append({
                "env_key": ek,
                "arm_id": f"cal_2b_{k_tag}",
                "smoke": bool(smoke),
                "cal_frac": float(cal_frac),
                "delta": 0.05,
                "eps_tol": 0.15,
                "scaled_hp": hp_2b,
                "prefix_phase_dataset_digests": p_info["dataset_digests"],
                "checkpoint_dir": str(ckpt_dir) if ckpt_dir is not None else None,
                "resume": bool(resume),
            })

    w_p2 = max(1, min(int(max_workers), len(arm_jobs)))
    arm_results: List[Dict[str, Any]] = []
    if w_p2 == 1:
        for jb in arm_jobs:
            arm_results.append(_evaluate_arm_certification_job(jb))
    else:
        with ProcessPoolExecutor(max_workers=w_p2) as ex:
            futs = [ex.submit(_evaluate_arm_certification_job, jb) for jb in arm_jobs]
            for fut in as_completed(futs):
                arm_results.append(fut.result())

    if any(r["source_sha256"] != source_sha256 for r in (*prefix_results, *arm_results)):
        raise RuntimeError("Experiment 7 source digest changed during execution.")

    arms_by_env: Dict[Tuple[str, str], Dict[str, Any]] = {
        (r["env_key"], r["arm_id"]): r for r in arm_results
    }

    ordered_envs: Dict[str, Any] = {}
    total_passes = 0
    total_viols = 0
    total_undec = 0
    resumed_jobs = sum(1 for r in arm_results if r.get("loaded_from_checkpoint"))

    for ek in sel_envs:
        p_info = prefix_by_env[ek]
        refs = {rk: arms_by_env[(ek, rk)] for rk in REFERENCE_ARM_KEYS}

        w_tk_full_c = [t["W"] for t in refs["tabular_known_100pct_T"]["coarse_spql"]["tasks"]]
        w_tk_full_f = [t["W"] for t in refs["tabular_known_100pct_T"]["full_res"]["tasks"]]
        w_tr_full_c = [t["W"] for t in refs["tabular_radius_100pct_T"]["coarse_spql"]["tasks"]]
        w_tr_full_f = [t["W"] for t in refs["tabular_radius_100pct_T"]["full_res"]["tasks"]]
        w_fix_c = [t["W"] for t in refs["fixed_default_2a_100pct_T"]["coarse_spql"]["tasks"]]
        w_fix_f = [t["W"] for t in refs["fixed_default_2a_100pct_T"]["full_res"]["tasks"]]

        calibrated_by_kappa: Dict[str, Any] = {}
        env_passes = sum(int(r["oracle_pass_count"]) for r in refs.values())
        env_viols = sum(int(r["zero_slack_violations"]) for r in refs.values())
        env_undec = sum(int(r["undecided_checks"]) for r in refs.values())

        for kap in eff_kappas:
            k_tag = _kappa_key(kap)
            r2a = dict(arms_by_env[(ek, f"cal_2a_{k_tag}")])
            r2b = dict(arms_by_env[(ek, f"cal_2b_{k_tag}")])

            r2a["W_ratio_coarse_vs_tabular_100pct_T"] = exact_width_ratio(
                [t["W"] for t in r2a["coarse_spql"]["tasks"]], w_tk_full_c
            )
            r2a["W_ratio_full_vs_tabular_100pct_T"] = exact_width_ratio(
                [t["W"] for t in r2a["full_res"]["tasks"]], w_tk_full_f
            )
            r2a["W_ratio_coarse_vs_fixed_default_100pct_T"] = exact_width_ratio(
                [t["W"] for t in r2a["coarse_spql"]["tasks"]], w_fix_c
            )
            r2a["W_ratio_full_vs_fixed_default_100pct_T"] = exact_width_ratio(
                [t["W"] for t in r2a["full_res"]["tasks"]], w_fix_f
            )
            r2b["W_ratio_coarse_vs_tabular_100pct_T"] = exact_width_ratio(
                [t["W"] for t in r2b["coarse_spql"]["tasks"]], w_tr_full_c
            )
            r2b["W_ratio_full_vs_tabular_100pct_T"] = exact_width_ratio(
                [t["W"] for t in r2b["full_res"]["tasks"]], w_tr_full_f
            )

            env_passes += int(r2a["oracle_pass_count"] + r2b["oracle_pass_count"])
            env_viols += int(r2a["zero_slack_violations"] + r2b["zero_slack_violations"])
            env_undec += int(r2a["undecided_checks"] + r2b["undecided_checks"])

            calibrated_by_kappa[k_tag] = {
                "kappa_safe": kap,
                "pass_rates": _calibrated_pass_rates([r2a, r2b]),
                TRACK_2A: r2a,
                TRACK_2B: r2b,
            }

        total_passes += env_passes
        total_viols += env_viols
        total_undec += env_undec
        ordered_envs[ek] = {
            **p_info,
            "references": refs,
            "calibrated_by_kappa": calibrated_by_kappa,
            "oracle_pass_count": env_passes,
            "zero_slack_violations": env_viols,
            "undecided_checks": env_undec,
        }

    post_manifest = verify_frozen_packages_untouched()
    if pre_manifest["option_b_source_sha256"] != post_manifest["option_b_source_sha256"]:
        raise RuntimeError("Frozen Option B source digests changed during Experiment 7!")

    summary = sanitize_for_json({
        "experiment": "exp7_nonoracle_calibration",
        "frontier": "4A_nonoracle_prefix_holdout_calibration",
        "smoke": bool(smoke),
        "cal_frac": float(cal_frac),
        "kappas": list(eff_kappas),
        "calibration_guarantee_scope": CALIBRATION_GUARANTEE_SCOPE,
        "calibrated_pass_rates_by_kappa": {
            key: _calibrated_pass_rates([
                env_row["calibrated_by_kappa"][key][track]
                for env_row in ordered_envs.values()
                for track in (TRACK_2A, TRACK_2B)
            ])
            for key in map(_kappa_key, eff_kappas)
        },
        "environments_executed": list(sel_envs),
        "total_arm_jobs": len(arm_jobs),
        "resumed_arm_jobs_from_checkpoint": resumed_jobs,
        "oracle_pass_count": total_passes,
        "zero_slack_violations": total_viols,
        "undecided_checks": total_undec,
        "all_zero_slack_verified": (total_viols == 0 and total_undec == 0),
        "environments": ordered_envs,
        "source_sha256": source_sha256,
        "frozen_immutability_check": post_manifest,
        "wall_clock_s": float(time.perf_counter() - t0),
    })

    if output_dir is not None:
        out_path = Path(output_dir).resolve()
        out_path.mkdir(parents=True, exist_ok=True)
        write_strict_json(out_path / "exp7_nonoracle_calibration.json", summary)
        write_text_atomic(out_path / "exp7_nonoracle_calibration.md", format_exp7_markdown(summary))
    return summary


def format_exp7_markdown(summary: Dict[str, Any]) -> str:
    lines = [
        "# Experiment 7 (Frontier 4A) — Non-Oracle Prefix-Holdout + Asymmetric Safety-Factor Calibration",
        "",
        f"- **Mode**: `{'smoke' if summary['smoke'] else 'full'}` | **Split**: `{_fmt(summary['cal_frac'], 0, scale=100, suffix='%')}` Prefix Calibration / `{_fmt(1.0 - summary['cal_frac'], 0, scale=100, suffix='%')}` Disjoint Suffix Certification | **`kappa_safe`**: `{summary['kappas']}`",
        f"- **Zero-Slack Oracle**: **`{summary['zero_slack_violations']}`** violations, **`{summary['undecided_checks']}`** undecided (`{summary['oracle_pass_count']}` checks passed) in `{_fmt(summary['wall_clock_s'], 2, suffix='s')}`",
        "",
        "Prefix calibration is a zero-oracle empirical tuning prescription. The formal finite-sample guarantee is conditional on the calibrated prior containing the true field and the frozen certificate's other assumptions. Prefix tuning cannot establish distribution-free all-state coverage on unvisited states. The GoF fallback provides an empirical safeguard when it detects misspecification. A GoF pass leaves prior containment unverified.",
        "",
        "The cost truncation allowance uses the median absolute held-out state-mean residual, inflated by `kappa_safe` up to 5% of the bounded cost range.",
        "",
        "Witness and GoF rates count calibrated arms with both cost and transition passes. The zero-slack oracle rate counts individual interval checks on the evaluated tasks.",
        "",
        "| `kappa_safe` | Empirical witness pass rate | GoF pass rate | Zero-slack oracle pass rate |",
        "| ---: | ---: | ---: | ---: |",
    ]
    for kap in summary["kappas"]:
        rates = summary["calibrated_pass_rates_by_kappa"][_kappa_key(kap)]
        witness = _fmt(rates["empirical_witness_pass_rate"], 1, scale=100, suffix="%")
        gof = _fmt(rates["gof_pass_rate"], 1, scale=100, suffix="%")
        oracle = _fmt(rates["zero_slack_oracle_pass_rate"], 1, scale=100, suffix="%")
        lines.append(f"| `{kap}` | {witness} | {gof} | {oracle} |")
    lines.append("")
    titles = {
        SMOOTH_3D_ENV: "1. Smooth 3D Bottleneck Network (`seed = 5000`)",
        FULFILLMENT_ENV: "2. Multi-Hub Stochastic Fulfillment Network (`seed = 7000`)",
        CLIFF_ENV: "3. Adversarial Non-Smooth Cliff & Shear-Vortex (`seed = 9100`)",
    }
    for ek in summary["environments_executed"]:
        ed = summary["environments"][ek]
        lines.extend([
            f"## {titles.get(ek, ek)} (`N = {ed['n_states']}`, `T_total = {ed['total_steps']:,}`, `T_cal = {ed['cal_prefix_steps']:,}`, `T_suf = {ed['suffix_total_steps']:,}`, `tasks = {ed['n_tasks']}`)",
            "",
            "| Arm / `kappa_safe` | Track | `(B_q_hat, eps_trunc_q_hat, B_theta_hat, eps_logit_hat)` | Roughness Warn | GoF Fallback (Cost/Trans) | True Witness (Cost/Trans) | Logit Witness Residual / Budget | PQ `L` | PQ `J` (`Reg`) | PQ `U` | PQ `W` (`vs Tab100%`) | FS `W` (`vs Tab100%`) | Viols |",
            "| :--- | :--- | :---: | :---: | :---: | :---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |",
        ])

        for ref_lbl, ref_key in (
            ("Tabular (`100% T`)", "tabular_known_100pct_T"),
            ("Fixed-Prior KG (`100% T`)", "fixed_default_2a_100pct_T"),
        ):
            rb = ed["references"][ref_key]
            ec = rb["effective_config"]
            hp = "—" if ec.get("B_q") is None else f"({_fmt(ec['B_q'], 3)}, {_fmt(ec['eps_trunc_q'], 4)}, {_fmt(ec['B_theta'], 3)}, {_fmt(ec['eps_logit_inf'], 4)})"
            pw = rb.get("post_seal_witnesses") or {}
            cw = (pw.get("cost_contract") or {}).get("passed")
            tw = pw.get("transition_contract") or {}
            wit = "—" if pw == {} else f"{'PASS' if cw else 'FAIL'}/{'PASS' if tw.get('passed') else 'FAIL'}"
            logit_residual = "—" if not tw else f"{_fmt(tw.get('max_abs_logit_residual_hi'), 5)} / {_fmt(tw.get('eps_logit_inf'), 5)}"
            gof_fb = "—" if rb["cost_gof_passed"] is None else f"{rb['cost_gof_fallback']}/{rb['trans_gof_fallback']}"
            cs = rb["coarse_spql"]["summary"]
            fs = rb["full_res"]["summary"]
            viols = cs["zero_slack_violations"] + fs["zero_slack_violations"]
            lines.append(
                f"| `{ref_lbl}` | `{rb['regime']}` | `{hp}` | — | `{gof_fb}` | `{wit}` | {logit_residual} | "
                f"{_fmt(cs['mean_L'], 3)} | {_fmt(cs['mean_J'], 3)} ({_fmt(cs['mean_regret'], 3)}) | {_fmt(cs['mean_U'], 3)} | "
                f"{_fmt(cs['mean_W'], 3)} (—) | {_fmt(fs['mean_W'], 3)} (—) | `{viols}` |"
            )

        for kd in ed["calibrated_by_kappa"].values():
            k_str = str(kd["kappa_safe"])
            for tr_key in (TRACK_2A, TRACK_2B):
                td = kd[tr_key]
                hp_d = td["calibrated_hyperparameters"]
                raw_d = ed["prefix_calibration_raw"][tr_key]
                hp_s = f"({_fmt(hp_d['B_q_hat'], 3)}, {_fmt(hp_d['eps_trunc_q_hat'], 4)}, {_fmt(hp_d['B_theta_hat'], 3)}, {_fmt(hp_d['eps_logit_hat'], 4)})"
                pw = td.get("post_seal_witnesses") or {}
                cw = (pw.get("cost_contract") or {}).get("passed")
                tw = pw.get("transition_contract") or {}
                wit = f"{'PASS' if cw else 'FAIL'}/{'PASS' if tw.get('passed') else 'FAIL'}"
                logit_residual = f"{_fmt(tw.get('max_abs_logit_residual_hi'), 5)} / {_fmt(tw.get('eps_logit_inf'), 5)}"
                gof_fb = f"{td['cost_gof_fallback']}/{td['trans_gof_fallback']}"
                cs = td["coarse_spql"]["summary"]
                fs = td["full_res"]["summary"]
                wrc = td["W_ratio_coarse_vs_tabular_100pct_T"]
                wrf = td["W_ratio_full_vs_tabular_100pct_T"]
                viols = cs["zero_slack_violations"] + fs["zero_slack_violations"]
                lines.append(
                    f"| **`Calibrated (kappa={k_str})`** | `{tr_key}` | `{hp_s}` | `{raw_d['prefix_roughness_warning']}` | "
                    f"`{gof_fb}` | **`{wit}`** | {logit_residual} | {_fmt(cs['mean_L'], 3)} | {_fmt(cs['mean_J'], 3)} ({_fmt(cs['mean_regret'], 3)}) | "
                    f"{_fmt(cs['mean_U'], 3)} | **{_fmt(cs['mean_W'], 3)}** (`{_fmt(wrc)}`) | **{_fmt(fs['mean_W'], 3)}** (`{_fmt(wrf)}`) | `{viols}` |"
                )
        lines.append("")
    return "\n".join(lines)


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(
        description="Experiment 7 (Frontier 4A): Practical Non-Oracle Prefix-Holdout + Safety-Factor Calibration."
    )
    mode_grp = parser.add_mutually_exclusive_group()
    mode_grp.add_argument("--smoke", action="store_true", help="Fast local verification sweep (< 45s).")
    mode_grp.add_argument("--full", action="store_true", help="Full benchmark evaluation.")
    parser.add_argument("--out-dir", "--output-dir", dest="out_dir", type=str, default=None, help="Output directory.")
    parser.add_argument(
        "--workers", "--max-workers", dest="workers", type=int, default=min(8, os.cpu_count() or 4),
        help="Max worker processes.",
    )
    parser.add_argument(
        "--envs",
        type=str,
        default=",".join(VALID_ENVS),
        help=f"Comma-separated subset of {VALID_ENVS}.",
    )
    parser.add_argument(
        "--kappas",
        type=str,
        default=",".join(map(str, DEFAULT_KAPPAS)),
        help="Comma-separated safety multipliers >= 1.0.",
    )
    parser.add_argument("--cal-frac", type=float, default=0.20, help="Prefix calibration fraction in [0.05, 0.50].")
    parser.add_argument("--no-resume", "--force-recompute", dest="no_resume", action="store_true", help="Ignore checkpoints.")
    args = parser.parse_args(argv)

    smoke = not bool(args.full)
    if args.out_dir is None:
        out_dir = ROOT / ".tmp" / f"or_r1_exp7_{'smoke' if smoke else 'full'}"
    else:
        out_dir = Path(args.out_dir).resolve()
    env_list = [e.strip() for e in str(args.envs).split(",") if e.strip()]
    kappa_list = [float(x.strip()) for x in str(args.kappas).split(",") if x.strip()]

    summary = run_exp7_nonoracle_calibration(
        smoke=smoke,
        max_workers=int(args.workers),
        output_dir=out_dir,
        envs=env_list,
        kappas=kappa_list,
        cal_frac=float(args.cal_frac),
        resume=not bool(args.no_resume),
    )
    print(
        f"[EXP7-CALIB] mode={'smoke' if smoke else 'full'} "
        f"envs={','.join(summary['environments_executed'])} "
        f"jobs={summary['total_arm_jobs']} resumed={summary['resumed_arm_jobs_from_checkpoint']} "
        f"passes={summary['oracle_pass_count']} violations={summary['zero_slack_violations']} "
        f"undecided={summary['undecided_checks']} elapsed={_fmt(summary['wall_clock_s'], 2, suffix='s')} "
        f"out={out_dir}",
        flush=True,
    )
    return 0 if summary["all_zero_slack_verified"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
