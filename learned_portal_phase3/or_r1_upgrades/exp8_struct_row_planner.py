"""Experiment 8 (`learned_portal_phase3.or_r1_upgrades.exp8_struct_row_planner`):
Complete End-to-End Structural Row-Projected Planner Baseline (`Struct-Row-RDP`, Frontier 4B).

Closes the *Operations Research* reviewer critique that `U_struct_row` was previously reported only
as a post-hoc diagnostic on fixed `PQ-KG` / `FS-KG` policies rather than as a standalone end-to-end
robust planning baseline.

Mathematical & Zero-Cheating Contract
-------------------------------------
`StructRowRDPPlanner` uses the same statistical Kriging-Green ambiguity objects
(`q_lo`, `q_hi`, `q_map_safe`, `P_lo_int_csr`, `P_hi_int_csr`, `tabular_table`, `kg_row_table`)
and spectral portal decomposition as `KG-Global` (`KrigingGreenSPQLPlanner`), under the identical
failure budget `delta = 0.05`, **projected strictly onto `s`-rectangular rows**:
  1. **Zero Global Occupancy Coupling**: Never solves `(I - Pi_{X_G, X_G}^T) nu = e_{s0}` for
     cross-state parameter coupling and never invokes `evaluate_global_coupled_policy_upper_bound`,
     `V_hat`, `Psi_basis`, `L_P`, or `ellipsoid_radius_R`.
  2. **End-to-End `s`-Rectangular Synthesis & Candidate Selection**:
     - Evaluates every candidate policy strictly via the Higham-certified `s`-rectangular Bellman-KL
       upper bound `evaluate_kriging_green_policy_upper_bound` (`U_struct_row`). Its frozen
       Bellman operator takes the row-wise minimum of the Box and KL upper operators,
       which upper-bounds the Bellman operator over the exact row intersection.
     - Supports both matched 0-round candidate-pool selection (`min_{pi in {pes, MAP}} U_struct_row(pi)`)
       and active `s`-rectangular structural Bellman policy improvement (`solve_kriging_green_robust_policy`
       seeded from both pessimistic and MAP anchors),
     - Deploys `hat{pi}_SR = argmin_pi U_struct_row(pi)` and reports `U = U_struct_row(hat{pi}_SR)`.
  3. **Matched-Pool Attribution and Bellman-Polished Comparison**
     The attribution follows `Tabular-RDP -> Struct-Row-RDP (Matched) -> KG-Global`.
     The Bellman-polished arm applies the `s`-rectangular operator to both anchors,
     with a 1-round PQ budget and a 1- or 2-round FS budget. Its comparison with KG-Global
     incorporates both candidate generation and upper-bound evaluation. Both benchmarks cover
       - Six-Hub Stochastic Fulfillment Suite (`seeds 7000..7003`, `64` queries in `--full`; `seed 7000` in `--smoke`),
       - 3D Multi-Chamber Bottleneck Dev Cohort (`seeds 5000..5003`, `96` queries in `--full`; `seed 5000` in `--smoke`),
     verifying **100% of candidate and deployed policies** via `verify_planner_mode_result_zero_slack`
     (`0` violations, `0` undecided).
"""
from __future__ import annotations

import argparse
import os
for _k in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "VECLIB_MAXIMUM_THREADS", "NUMEXPR_NUM_THREADS"):
    os.environ[_k] = "1"

from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from copy import copy
from dataclasses import replace
from fractions import Fraction
import math
from pathlib import Path
import time
from typing import Any, Dict, List, Optional, Sequence, Tuple

import numpy as np
import scipy.sparse as sp

from green_response.core import enforce_single_thread_env
from learned_portal_phase3.kriging_green_certificates import (
    KrigingGreenSPQLPlanner,
    evaluate_kriging_green_policy_upper_bound,
    solve_kriging_green_robust_policy,
)
from learned_portal_phase3.kriging_green_certificates.basis_and_priors import (
    collect_chronological_split_passive,
)
from learned_portal_phase3.kriging_green_certificates.multistep_certificates_and_spql import (
    _canonical_policy_sha256,
    _dataset_sha256,
    _query_timing,
    _synthesize_clean_mmatrix_policy,
)
from learned_portal_phase3.or_supplementary.exp2_or_fulfillment_network import (
    DEFAULT_NETWORK_SEEDS as FULFILLMENT_DEFAULT_SEEDS,
    build_multi_hub_fulfillment_ssp,
    sample_fulfillment_od_tasks,
)
from learned_portal_phase3.or_supplementary.oracle_and_utils import (
    ROOT,
    _fmt,
    exact_width_ratio,
    finite_or_none,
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
    UnknownDiscreteKLEnv,
    _SingleMMatrixPortalChannel,
    build_curved_3d_cave_env,
    sample_unseen_goal_tasks,
)

CAVE3D_DEV_SEEDS: Tuple[int, ...] = (5000, 5001, 5002, 5003)

TABULAR_RDP = "Tabular_RDP"
STRUCT_ROW_RDP = "Struct_Row_RDP"
STRUCT_ROW_RDP_POLISHED = "Struct_Row_RDP_BellmanOpt"
KG_GLOBAL = "KG_Global"


class StructRowRDPPlanner:
    """Standalone end-to-end `s`-rectangular Structural Row-Projected Robust DP Planner (`Struct-Row-RDP`).

    Consumes ONLY the row-projected Kriging-Green confidence tables (`tabular_table`, `kg_row_table`),
    row-wise cost envelopes (`q_lo`, `q_hi`, `q_map_safe`), and local/portal M-matrix synthesis channels.
    Performs **zero** global occupancy solves and **zero** cross-state parameter coupling.
    """

    def __init__(self, base_kg_planner: KrigingGreenSPQLPlanner) -> None:
        if base_kg_planner.regime not in ("regime_b2_track2a", "regime_b2_track2b"):
            raise ValueError(f"StructRowRDPPlanner requires a spatial KG planner, got {base_kg_planner.regime!r}.")
        self._base = copy(base_kg_planner)
        self._base._lower_cache = {}
        self.regime = f"{base_kg_planner.regime}_struct_row_rdp"
        self.N = int(base_kg_planner.N)
        self.lam = float(base_kg_planner.lam)
        self.q_min = float(base_kg_planner.q_min)
        self.delta = float(base_kg_planner.delta)
        self.eps_tol = float(base_kg_planner.eps_tol)
        self.offline_init_ms = float(base_kg_planner.offline_init_ms)

        # Row-projected tables ONLY (no coupled V_hat, Psi_basis, L_P, or ellipsoid_radius_R references)
        self.tabular_table = base_kg_planner.tabular_table
        self.kg_row_table = base_kg_planner.kg_row_table
        if base_kg_planner.cost_cert is not None and base_kg_planner.cost_cert.q_hi_kt is not None:
            self._pure_tabular_kt_table = replace(
                self.tabular_table,
                q_lo=base_kg_planner.cost_cert.q_lo_kt,
                q_hi=base_kg_planner.cost_cert.q_hi_kt,
            )
        else:
            self._pure_tabular_kt_table = self.tabular_table

        self.P_lo_policy_csr = base_kg_planner.P_lo_policy_csr
        self.q_hi = base_kg_planner.q_hi
        self.has_map_channel = bool(base_kg_planner.has_map_channel)
        self.P_map_safe_csr = base_kg_planner.P_map_safe_csr
        self.q_map_safe = base_kg_planner.q_map_safe
        self.M_pes_kg = base_kg_planner.M_pes_kg
        self.M_map_kg = base_kg_planner.M_map_kg
        self.pes_portal_chan = self._base.pes_portal_chan = _SingleMMatrixPortalChannel(
            base_kg_planner.A_pes_kg, base_kg_planner.dec, b_source=None, enable_pou_conservation=True
        )
        self.map_portal_chan = self._base.map_portal_chan = (
            _SingleMMatrixPortalChannel(
                base_kg_planner.A_map_kg, base_kg_planner.dec, b_source=None, enable_pou_conservation=True
            ) if self.has_map_channel else None
        )

    def certify_lower_bounds_pair(
        self,
        s0: int,
        goal_mask: np.ndarray,
        phi_goal: float = 0.0,
        include_row_kl_bound: bool = True,
    ) -> Dict[str, Any]:
        """Certifies the identical `s`-rectangular `L = max(L_poly, L_row)` lower bound."""
        return self._base.certify_lower_bounds_pair(
            s0, goal_mask, phi_goal=phi_goal, include_row_kl_bound=include_row_kl_bound
        )

    def evaluate_struct_row_upper(
        self,
        Pi_ext_csr: Optional[sp.csr_matrix],
        gm: np.ndarray,
        phi_goal: float,
        s0: int,
    ) -> Tuple[float, Dict[str, Any]]:
        """Evaluate the frozen Bellman-KL upper bound of the exact row intersection.

        The operator takes the row-wise minimum of the separate Box and KL upper operators.
        """
        if Pi_ext_csr is None:
            return math.inf, {
                "U_best": math.inf,
                "U_row": math.inf,
                "U_struct_row": math.inf,
                "U_tabular_row": math.inf,
                "U_global": math.inf,
                "eval_ms": 0.0,
            }
        u_sr, eval_ms = evaluate_kriging_green_policy_upper_bound(
            self.tabular_table,
            self.kg_row_table,
            Pi_ext_csr,
            gm,
            float(phi_goal),
            int(s0),
            self.lam,
            outward_higham_certify=True,
        )
        u_tab, tab_ms = evaluate_kriging_green_policy_upper_bound(
            self._pure_tabular_kt_table,
            None,
            Pi_ext_csr,
            gm,
            float(phi_goal),
            int(s0),
            self.lam,
            outward_higham_certify=True,
        )
        return float(u_sr), {
            "U_best": float(u_sr),
            "U_row": float(u_sr),
            "U_struct_row": float(u_sr),
            "U_tabular_row": float(u_tab),
            "U_global": math.inf,
            "eval_ms": float(eval_ms + tab_ms),
        }

    @staticmethod
    def _goal_at_start_record(
        phi_goal: float,
        full_portal_dofs: Optional[int],
        t0: float,
        lo_info: Dict[str, Any],
        reused_lower: bool,
        extra: Dict[str, Any],
    ) -> Dict[str, Any]:
        rec: Dict[str, Any] = {
            "Pi_ext_csr": None,
            "Pi_row_csr": None,
            "Pi_row_cand_csr": None,
            "Pi_map_csr": None,
            "policy_sha256": "",
            "row_policy_sha256": "",
            "row_cand_policy_sha256": "",
            "map_policy_sha256": "",
            "selected_candidate": "goal_at_start",
            "row_cand_available": False,
            "map_available": False,
            "U": float(phi_goal),
            "U_global": float(phi_goal),
            "U_row": float(phi_goal),
            "U_row_cand": float(phi_goal),
            "U_map_cand": float(phi_goal),
            "U_map_global": float(phi_goal),
            "L": float(phi_goal),
            "L_direct": float(phi_goal),
            "L_row": float(phi_goal),
            "width": 0.0,
            "width_row": 0.0,
            "within_eps_tol": True,
            "solver_status": "goal_at_start",
            "U_tabular_row": float(phi_goal),
            "U_struct_row": float(phi_goal),
            "global_upper_fallback": False,
            "info_row": {},
            "info_map": {},
            **extra,
            **_query_timing(t0, lo_info, reused_lower),
        }
        if full_portal_dofs is not None:
            rec["active_portal_dofs"] = 0
            rec["full_portal_dofs"] = int(full_portal_dofs)
            rec["query_lu_rhs"] = 0
        return rec

    def _finalize_selection(
        self,
        *,
        Pi_pes: Optional[sp.csr_matrix],
        u_pes: float,
        info_row: Dict[str, Any],
        Pi_map: Optional[sp.csr_matrix],
        u_map: float,
        info_map: Dict[str, Any],
        lo_info: Dict[str, Any],
        t0: float,
        reused_lower: bool,
        status_map: str,
        status_row: str,
        extra: Dict[str, Any],
    ) -> Dict[str, Any]:
        lo_cert = float(lo_info["L"])
        lo_direct = float(lo_info["L_direct"])
        lo_row = float(lo_info["L_row"])

        if u_map < u_pes:
            Pi_out = Pi_map
            u_cert = float(u_map)
            sel_cand = "map"
            selected_info = info_map
            u_status = status_map
        else:
            Pi_out = Pi_pes
            u_cert = float(u_pes)
            sel_cand = "row_robust"
            selected_info = info_row
            u_status = status_row if math.isfinite(u_cert) else "certificate_unavailable"

        u_row_best = min(float(info_row["U_row"]), float(info_map["U_row"]))
        Pi_row_best = Pi_pes if float(info_row["U_row"]) <= float(info_map["U_row"]) else Pi_map

        width = (
            float(np.nextafter(u_cert - lo_cert, np.inf))
            if (math.isfinite(u_cert) and math.isfinite(lo_cert) and u_cert > lo_cert)
            else (0.0 if u_cert == lo_cert else math.inf)
        )
        width_row = (
            float(np.nextafter(u_row_best - lo_row, np.inf))
            if (math.isfinite(u_row_best) and math.isfinite(lo_row) and u_row_best > lo_row)
            else math.inf
        )

        return {
            "Pi_ext_csr": Pi_out,
            "Pi_row_csr": Pi_row_best,
            "Pi_row_cand_csr": Pi_pes,
            "Pi_map_csr": Pi_map,
            "policy_sha256": _canonical_policy_sha256(Pi_out) if Pi_out is not None else "",
            "row_policy_sha256": _canonical_policy_sha256(Pi_row_best) if Pi_row_best is not None else "",
            "row_cand_policy_sha256": _canonical_policy_sha256(Pi_pes) if Pi_pes is not None else "",
            "map_policy_sha256": _canonical_policy_sha256(Pi_map) if Pi_map is not None else "",
            "selected_candidate": sel_cand,
            "row_cand_available": bool(Pi_pes is not None and math.isfinite(u_pes)),
            "map_available": bool(Pi_map is not None and math.isfinite(u_map)),
            "U": u_cert,
            "U_global": math.inf,
            "U_row": u_row_best,
            "U_row_cand": float(u_pes),
            "U_map_cand": float(u_map),
            "U_map_global": math.inf,
            "L": lo_cert,
            "L_direct": lo_direct,
            "L_row": lo_row,
            "width": width,
            "width_row": width_row,
            "within_eps_tol": bool(width <= self.eps_tol),
            "solver_status": u_status,
            "U_tabular_row": float(selected_info["U_tabular_row"]),
            "U_struct_row": float(selected_info["U_struct_row"]),
            "global_upper_fallback": bool(math.isfinite(u_cert)),
            "info_row": info_row,
            "info_map": info_map,
            **extra,
            **_query_timing(t0, lo_info, reused_lower),
        }

    def solve_coarse_spql_policy(
        self,
        s0: int,
        goal_mask: np.ndarray,
        phi_goal: float = 0.0,
        max_rounds: int = 8,
        m_cap: int = 256,
        polish_rounds: int = 0,
        polish_map_anchor: bool = False,
        precomputed_lower: Optional[Dict[str, Any]] = None,
        include_row_kl_lower: Optional[bool] = None,
    ) -> Dict[str, Any]:
        """Synthesizes `PQ-Struct-Row-RDP` policies and selects strictly by `U_struct_row`."""
        gm = np.asarray(goal_mask, dtype=bool)
        lo_info = self._base._resolve_lower_cache(precomputed_lower, s0, gm, phi_goal, include_row_kl_lower)
        t0 = time.perf_counter()
        eff_pol = int(polish_rounds)
        if bool(gm[s0]):
            return self._goal_at_start_record(
                phi_goal,
                self.pes_portal_chan.n_g,
                t0,
                lo_info,
                precomputed_lower is not None,
                {"effective_polish_rounds": 0},
            )

        Pi_pes, act_dofs, lu_rhs = self._base._synthesize_coarse_on_channel(
            self.pes_portal_chan, self.M_pes_kg, s0, gm, phi_goal, max_rounds, m_cap
        )
        if Pi_pes is not None and eff_pol > 0:
            rob_p = solve_kriging_green_robust_policy(
                self.tabular_table,
                self.kg_row_table,
                Pi_pes,
                gm,
                s0,
                self.lam,
                phi_goal=phi_goal,
                improvement_rounds=eff_pol,
            )
            Pi_pes = rob_p["Pi_ext_csr"]
        u_pes, info_row = self.evaluate_struct_row_upper(Pi_pes, gm, phi_goal, s0)

        Pi_map = None
        u_map = math.inf
        info_map = {
            "U_best": math.inf,
            "U_row": math.inf,
            "U_struct_row": math.inf,
            "U_tabular_row": math.inf,
            "U_global": math.inf,
            "eval_ms": 0.0,
        }
        if self.has_map_channel and self.map_portal_chan is not None and self.M_map_kg is not None:
            Pi_map, dofs_m, rhs_m = self._base._synthesize_coarse_on_channel(
                self.map_portal_chan, self.M_map_kg, s0, gm, phi_goal, max_rounds, m_cap
            )
            lu_rhs += rhs_m
            act_dofs = max(act_dofs, dofs_m)
            if Pi_map is not None and polish_map_anchor and eff_pol > 0:
                rob_m = solve_kriging_green_robust_policy(
                    self.tabular_table,
                    self.kg_row_table,
                    Pi_map,
                    gm,
                    s0,
                    self.lam,
                    phi_goal=phi_goal,
                    improvement_rounds=eff_pol,
                )
                Pi_map = rob_m["Pi_ext_csr"]
            if Pi_map is not None:
                u_map, info_map = self.evaluate_struct_row_upper(Pi_map, gm, phi_goal, s0)

        return self._finalize_selection(
            Pi_pes=Pi_pes,
            u_pes=u_pes,
            info_row=info_row,
            Pi_map=Pi_map,
            u_map=u_map,
            info_map=info_map,
            lo_info=lo_info,
            t0=t0,
            reused_lower=precomputed_lower is not None,
            status_map="certified_struct_row_pq_map",
            status_row="certified_struct_row_pq_rob",
            extra={
                "active_portal_dofs": int(act_dofs),
                "full_portal_dofs": int(self.pes_portal_chan.n_g),
                "query_lu_rhs": int(lu_rhs),
                "effective_polish_rounds": eff_pol,
            },
        )

    def solve_full_resolution_policy(
        self,
        s0: int,
        goal_mask: np.ndarray,
        phi_goal: float = 0.0,
        improvement_rounds: Optional[int] = None,
        polish_map_anchor: bool = False,
        precomputed_lower: Optional[Dict[str, Any]] = None,
        include_row_kl_lower: Optional[bool] = None,
    ) -> Dict[str, Any]:
        """Synthesizes `FS-Struct-Row-RDP` policies and selects strictly by `U_struct_row`."""
        gm = np.asarray(goal_mask, dtype=bool)
        lo_info = self._base._resolve_lower_cache(precomputed_lower, s0, gm, phi_goal, include_row_kl_lower)
        t0 = time.perf_counter()
        eff_imp = (1 if self.N >= 5000 else 2) if improvement_rounds is None else int(improvement_rounds)
        if bool(gm[s0]):
            return self._goal_at_start_record(
                phi_goal,
                None,
                t0,
                lo_info,
                precomputed_lower is not None,
                {"effective_improvement_rounds": 0, "improvement_proposals_evaluated": 0},
            )

        Pi_anc, _, _ = _synthesize_clean_mmatrix_policy(self.P_lo_policy_csr, self.q_hi, self.lam, gm, s0)
        rob = solve_kriging_green_robust_policy(
            self.tabular_table,
            self.kg_row_table,
            Pi_anc,
            gm,
            s0,
            self.lam,
            phi_goal=phi_goal,
            improvement_rounds=eff_imp,
            stop_on_stall=improvement_rounds is None,
        )
        Pi_row = rob["Pi_ext_csr"]
        u_row, info_row = self.evaluate_struct_row_upper(Pi_row, gm, phi_goal, s0)
        proposals = int(rob["iterations"])

        Pi_map = None
        u_map = math.inf
        info_map = {
            "U_best": math.inf,
            "U_row": math.inf,
            "U_struct_row": math.inf,
            "U_tabular_row": math.inf,
            "U_global": math.inf,
            "eval_ms": 0.0,
        }
        if self.has_map_channel and self.P_map_safe_csr is not None and self.q_map_safe is not None:
            Pi_map, _, _ = _synthesize_clean_mmatrix_policy(self.P_map_safe_csr, self.q_map_safe, self.lam, gm, s0)
            if Pi_map is not None and polish_map_anchor and eff_imp > 0:
                rob_m = solve_kriging_green_robust_policy(
                    self.tabular_table,
                    self.kg_row_table,
                    Pi_map,
                    gm,
                    s0,
                    self.lam,
                    phi_goal=phi_goal,
                    improvement_rounds=eff_imp,
                )
                Pi_map = rob_m["Pi_ext_csr"]
                proposals += int(rob_m["iterations"])
            if Pi_map is not None:
                u_map, info_map = self.evaluate_struct_row_upper(Pi_map, gm, phi_goal, s0)

        return self._finalize_selection(
            Pi_pes=Pi_row,
            u_pes=u_row,
            info_row=info_row,
            Pi_map=Pi_map,
            u_map=u_map,
            info_map=info_map,
            lo_info=lo_info,
            t0=t0,
            reused_lower=precomputed_lower is not None,
            status_map="certified_struct_row_fs_map",
            status_row=str(rob["solver_status"]),
            extra={
                "effective_improvement_rounds": eff_imp,
                "improvement_proposals_evaluated": proposals,
            },
        )


def _compute_three_way_progression_metrics(
    tab_records: Sequence[Dict[str, Any]],
    sr_records: Sequence[Dict[str, Any]],
    kg_records: Sequence[Dict[str, Any]],
) -> Dict[str, Any]:
    """Attribute the matched-pool progression `Tabular-RDP -> Struct-Row-RDP -> KG-Global`."""
    n = len(kg_records)
    if not (len(tab_records) == len(sr_records) == n and n > 0):
        raise ValueError("Mismatched task record counts across 3-way progression.")

    w_tab = [float(r["W"]) for r in tab_records]
    w_sr = [float(r["W"]) for r in sr_records]
    w_kg = [float(r["W"]) for r in kg_records]

    u_tab = [finite_or_none(r.get("U")) for r in tab_records]
    u_sr = [finite_or_none(r.get("U")) for r in sr_records]
    u_kg = [finite_or_none(r.get("U")) for r in kg_records]

    j_tab = [finite_or_none(r.get("J")) for r in tab_records]
    j_sr = [finite_or_none(r.get("J")) for r in sr_records]
    j_kg = [finite_or_none(r.get("J")) for r in kg_records]

    all_w_fin = all(math.isfinite(x) for x in (*w_tab, *w_sr, *w_kg))
    if all_w_fin:
        mean_w_tab = float(sum(Fraction(x) for x in w_tab) / n)
        mean_w_sr = float(sum(Fraction(x) for x in w_sr) / n)
        mean_w_kg = float(sum(Fraction(x) for x in w_kg) / n)
        prior_w_gain = float(sum(Fraction(t) - Fraction(s) for t, s in zip(w_tab, w_sr)) / n)
        coupling_w_gain = float(sum(Fraction(s) - Fraction(g) for s, g in zip(w_sr, w_kg)) / n)
        total_w_gain = float(sum(Fraction(t) - Fraction(g) for t, g in zip(w_tab, w_kg)) / n)
        prior_share = (prior_w_gain / total_w_gain) if total_w_gain > 0.0 else None
        coupling_share = (coupling_w_gain / total_w_gain) if total_w_gain > 0.0 else None
        coupling_pct_of_sr_w = (100.0 * coupling_w_gain / mean_w_sr) if mean_w_sr > 0.0 else None
    else:
        mean_w_tab = mean_w_sr = mean_w_kg = None
        prior_w_gain = coupling_w_gain = total_w_gain = None
        prior_share = coupling_share = coupling_pct_of_sr_w = None

    all_u_fin = None not in (*u_tab, *u_sr, *u_kg)
    mean_u_tab = float(np.mean(u_tab)) if all_u_fin else None
    mean_u_sr = float(np.mean(u_sr)) if all_u_fin else None
    mean_u_kg = float(np.mean(u_kg)) if all_u_fin else None
    coupling_u_drop_pct = (
        100.0 * (mean_u_sr - mean_u_kg) / mean_u_sr
        if (mean_u_sr is not None and mean_u_kg is not None and mean_u_sr > 0.0)
        else None
    )

    all_j_fin = None not in (*j_tab, *j_sr, *j_kg)
    mean_j_tab = float(np.mean(j_tab)) if all_j_fin else None
    mean_j_sr = float(np.mean(j_sr)) if all_j_fin else None
    mean_j_kg = float(np.mean(j_kg)) if all_j_fin else None

    diff_policy_count = sum(
        1 for rs, rg in zip(sr_records, kg_records) if rs.get("deployed_sha256") != rg.get("deployed_sha256")
    )
    sr_map_sel = sum(1 for rs in sr_records if rs.get("recomputed_winner") == "map")
    kg_map_sel = sum(1 for rg in kg_records if rg.get("recomputed_winner") == "map")
    kg_strictly_tighter_w = sum(
        1 for ws, wg in zip(w_sr, w_kg) if math.isfinite(ws) and math.isfinite(wg) and wg < ws
    )

    return {
        "n_tasks": n,
        "mean_W_tabular_rdp": mean_w_tab,
        "mean_W_struct_row_rdp": mean_w_sr,
        "mean_W_kg_global": mean_w_kg,
        "W_ratio_struct_row_over_tabular": exact_width_ratio(w_sr, w_tab),
        "W_ratio_kg_global_over_struct_row": exact_width_ratio(w_kg, w_sr),
        "W_ratio_kg_global_over_tabular": exact_width_ratio(w_kg, w_tab),
        "mean_smooth_prior_width_gain": prior_w_gain,
        "mean_occupancy_coupling_width_gain": coupling_w_gain,
        "mean_total_width_gain": total_w_gain,
        "smooth_prior_share_of_total_gain": prior_share,
        "occupancy_coupling_share_of_total_gain": coupling_share,
        "occupancy_coupling_pct_width_reduction_vs_struct_row": coupling_pct_of_sr_w,
        "mean_U_tabular_rdp": mean_u_tab,
        "mean_U_struct_row_rdp": mean_u_sr,
        "mean_U_kg_global": mean_u_kg,
        "occupancy_coupling_pct_upper_reduction_vs_struct_row": coupling_u_drop_pct,
        "mean_J_tabular_rdp": mean_j_tab,
        "mean_J_struct_row_rdp": mean_j_sr,
        "mean_J_kg_global": mean_j_kg,
        "delta_J_struct_row_minus_kg_global": (
            mean_j_sr - mean_j_kg if (mean_j_sr is not None and mean_j_kg is not None) else None
        ),
        "policy_divergence_count_struct_row_vs_kg_global": int(diff_policy_count),
        "policy_divergence_rate": float(diff_policy_count / n),
        "struct_row_map_selection_rate": float(sr_map_sel / n),
        "kg_global_map_selection_rate": float(kg_map_sel / n),
        "kg_global_strictly_tighter_W_count": int(kg_strictly_tighter_w),
    }


def _compute_bellman_opt_comparison(opt_records, kg_records) -> Dict[str, Any]:
    """Compare end-to-end outcomes when Bellman-Opt expands the candidate pool."""
    if len(opt_records) != len(kg_records) or not kg_records:
        raise ValueError("Mismatched task record counts in Bellman-Opt comparison.")
    w_opt = [float(r["W"]) for r in opt_records]
    w_kg = [float(r["W"]) for r in kg_records]
    j_opt = [finite_or_none(r.get("J")) for r in opt_records]
    j_kg = [finite_or_none(r.get("J")) for r in kg_records]
    n = len(kg_records)
    return {
        "n_tasks": n,
        "W_ratio_kg_global_over_bellman_opt": exact_width_ratio(w_kg, w_opt),
        "mean_W_bellman_opt": float(np.mean(w_opt)) if all(map(math.isfinite, w_opt)) else None,
        "mean_W_kg_global": float(np.mean(w_kg)) if all(map(math.isfinite, w_kg)) else None,
        "delta_J_bellman_opt_minus_kg_global": (
            float(np.mean(np.asarray(j_opt) - np.asarray(j_kg))) if None not in (*j_opt, *j_kg) else None
        ),
        "policy_divergence_rate": sum(
            opt.get("deployed_sha256") != kg.get("deployed_sha256") for opt, kg in zip(opt_records, kg_records)
        ) / n,
    }


def _evaluate_exp8_instance(job: Dict[str, Any]) -> Dict[str, Any]:
    enforce_single_thread_env(force=True)
    t_inst = time.perf_counter()
    cohort = str(job["cohort"])
    seed = int(job["seed"])
    smoke = bool(job["smoke"])
    steps = int(job["steps"])
    n_tasks = int(job["n_tasks"])
    goal_radius_nodes = int(job["goal_radius_nodes"])
    delta = float(job["delta"])
    eps_tol = float(job["eps_tol"])

    if cohort == "fulfillment_6hub":
        spec = build_multi_hub_fulfillment_ssp(seed=seed, small_smoke=smoke)
        env: UnknownDiscreteKLEnv = spec.env
        split = collect_chronological_split_passive(
            env, total_steps=steps, prefix_frac=0.50, episode_len=90, seed=seed + 400
        )
        ds_full = split.full_dataset
        tasks = sample_fulfillment_od_tasks(
            spec, n_tasks=n_tasks, seed=seed + 800, goal_radius_nodes=goal_radius_nodes
        )
    elif cohort == "cave3d_dev":
        gn = int(job["gn"])
        env = build_curved_3d_cave_env(seed=seed, gn=gn)
        split = collect_chronological_split_passive(
            env, total_steps=steps, prefix_frac=0.20, episode_len=100, seed=seed + 300
        )
        ds_full = split.full_dataset
        tasks = sample_unseen_goal_tasks(
            env, n_tasks=n_tasks, seed=seed + 600, goal_radius_nodes=goal_radius_nodes, avoid_states=None
        )
    else:
        raise ValueError(f"Unknown cohort: {cohort!r}")

    sup_true = (env.P_true > 0).astype(float).tocsr()
    sup_true.sort_indices()

    pl_tab = KrigingGreenSPQLPlanner(
        ds_full,
        regime="regime_0_tabular_multistep_known",
        coords=None,
        known_support_csr=sup_true,
        delta=delta,
        eps_tol=eps_tol,
        max_degree_bound=8,
    )
    pl_kg = KrigingGreenSPQLPlanner(
        ds_full,
        regime="regime_b2_track2a",
        coords=env.coords,
        known_support_csr=sup_true,
        delta=delta,
        eps_tol=eps_tol,
        max_degree_bound=8,
    )
    pl_sr = StructRowRDPPlanner(pl_kg)
    pl_sr_opt = StructRowRDPPlanner(pl_kg)

    arms_pq: Dict[str, List[Dict[str, Any]]] = {
        TABULAR_RDP: [],
        STRUCT_ROW_RDP: [],
        STRUCT_ROW_RDP_POLISHED: [],
        KG_GLOBAL: [],
    }
    arms_fs: Dict[str, List[Dict[str, Any]]] = {
        TABULAR_RDP: [],
        STRUCT_ROW_RDP: [],
        STRUCT_ROW_RDP_POLISHED: [],
        KG_GLOBAL: [],
    }
    fs_imp_default = 1 if env.n_states >= 5000 else 2
    v_star_cache: Dict[int, Tuple[Any, Any]] = {}

    for t_idx, (s0, gm) in enumerate(tasks):
        lo_tab = pl_tab.certify_lower_bounds_pair(s0, gm, include_row_kl_bound=True)
        lo_kg = pl_kg.certify_lower_bounds_pair(s0, gm, include_row_kl_bound=True)
        lo_sr = pl_sr.certify_lower_bounds_pair(s0, gm, include_row_kl_bound=True)
        lo_sr_opt = pl_sr_opt.certify_lower_bounds_pair(s0, gm, include_row_kl_bound=True)

        # 1. Tabular-RDP (PQ 0-rd & FS default)
        r_tab_pq = pl_tab.solve_coarse_spql_policy(
            s0, gm, precomputed_lower=lo_tab, include_row_kl_lower=True, polish_rounds=0
        )
        r_tab_fs = pl_tab.solve_full_resolution_policy(
            s0, gm, precomputed_lower=lo_tab, include_row_kl_lower=True, improvement_rounds=fs_imp_default
        )

        # 2. Struct-Row-RDP:
        #    (a) Matched-pool baseline (`polish_rounds=0` in PQ; `improvement_rounds=fs_imp_default` in FS)
        r_sr_pq = pl_sr.solve_coarse_spql_policy(
            s0, gm, precomputed_lower=lo_sr, include_row_kl_lower=True, polish_rounds=0
        )
        r_sr_fs = pl_sr.solve_full_resolution_policy(
            s0, gm, precomputed_lower=lo_sr, include_row_kl_lower=True, improvement_rounds=fs_imp_default
        )
        #    (b) Bellman-polished baseline with a finite round budget for each anchor.
        r_sr_opt_pq = pl_sr_opt.solve_coarse_spql_policy(
            s0,
            gm,
            precomputed_lower=lo_sr_opt,
            include_row_kl_lower=True,
            polish_rounds=1,
            polish_map_anchor=True,
        )
        r_sr_opt_fs = pl_sr_opt.solve_full_resolution_policy(
            s0,
            gm,
            precomputed_lower=lo_sr_opt,
            include_row_kl_lower=True,
            improvement_rounds=fs_imp_default,
            polish_map_anchor=True,
        )

        # 3. KG-Global (PQ 0-rd & FS default)
        r_kg_pq = pl_kg.solve_coarse_spql_policy(
            s0, gm, precomputed_lower=lo_kg, include_row_kl_lower=True, polish_rounds=0
        )
        r_kg_fs = pl_kg.solve_full_resolution_policy(
            s0, gm, precomputed_lower=lo_kg, include_row_kl_lower=True, improvement_rounds=fs_imp_default
        )

        for key, raw_pq, raw_fs in (
            (TABULAR_RDP, r_tab_pq, r_tab_fs),
            (STRUCT_ROW_RDP, r_sr_pq, r_sr_fs),
            (STRUCT_ROW_RDP_POLISHED, r_sr_opt_pq, r_sr_opt_fs),
            (KG_GLOBAL, r_kg_pq, r_kg_fs),
        ):
            arms_pq[key].append(
                verify_planner_mode_result_zero_slack(
                    env, sup_true, s0, gm, raw_pq, v_star_cache=v_star_cache, cache_key=t_idx
                )
            )
            arms_fs[key].append(
                verify_planner_mode_result_zero_slack(
                    env, sup_true, s0, gm, raw_fs, v_star_cache=v_star_cache, cache_key=t_idx
                )
            )

    methods_summary = {}
    for key in (TABULAR_RDP, STRUCT_ROW_RDP, STRUCT_ROW_RDP_POLISHED, KG_GLOBAL):
        init_ms = float(pl_tab.offline_init_ms if key == TABULAR_RDP else pl_kg.offline_init_ms)
        methods_summary[key] = {
            "offline_init_ms": init_ms,
            "pq": {
                "summary": summarize_verified_task_records(arms_pq[key]),
                "tasks": arms_pq[key],
            },
            "fs": {
                "summary": summarize_verified_task_records(arms_fs[key]),
                "tasks": arms_fs[key],
            },
        }

    return {
        "cohort": cohort,
        "seed": seed,
        "n_states": int(env.n_states),
        "steps": steps,
        "n_tasks": len(tasks),
        "full_dataset_sha256": _dataset_sha256(ds_full),
        "post_seal_witnesses": post_seal_structural_witnesses(env, pl_kg),
        "progression_pq_matched": _compute_three_way_progression_metrics(
            arms_pq[TABULAR_RDP], arms_pq[STRUCT_ROW_RDP], arms_pq[KG_GLOBAL]
        ),
        "bellman_opt_pq_comparison": _compute_bellman_opt_comparison(
            arms_pq[STRUCT_ROW_RDP_POLISHED], arms_pq[KG_GLOBAL]
        ),
        "progression_fs_matched": _compute_three_way_progression_metrics(
            arms_fs[TABULAR_RDP], arms_fs[STRUCT_ROW_RDP], arms_fs[KG_GLOBAL]
        ),
        "bellman_opt_fs_comparison": _compute_bellman_opt_comparison(
            arms_fs[STRUCT_ROW_RDP_POLISHED], arms_fs[KG_GLOBAL]
        ),
        "methods": methods_summary,
        "wall_clock_s": float(time.perf_counter() - t_inst),
    }


def _aggregate_cohort(inst_results: Sequence[Dict[str, Any]]) -> Dict[str, Any]:
    pooled_methods: Dict[str, Any] = {}
    viols = 0
    undec = 0
    passes = 0
    for key in (TABULAR_RDP, STRUCT_ROW_RDP, STRUCT_ROW_RDP_POLISHED, KG_GLOBAL):
        pq_all = [t for ir in inst_results for t in ir["methods"][key]["pq"]["tasks"]]
        fs_all = [t for ir in inst_results for t in ir["methods"][key]["fs"]["tasks"]]
        pq_sum = summarize_verified_task_records(pq_all)
        fs_sum = summarize_verified_task_records(fs_all)
        viols += int(pq_sum["zero_slack_violations"] + fs_sum["zero_slack_violations"])
        undec += int(pq_sum["undecided_checks"] + fs_sum["undecided_checks"])
        passes += int(pq_sum["oracle_pass_count"] + fs_sum["oracle_pass_count"])
        pooled_methods[key] = {
            "mean_offline_init_ms": float(np.mean([ir["methods"][key]["offline_init_ms"] for ir in inst_results])),
            "pq": pq_sum,
            "fs": fs_sum,
        }

    pq_tab = [t for ir in inst_results for t in ir["methods"][TABULAR_RDP]["pq"]["tasks"]]
    pq_sr = [t for ir in inst_results for t in ir["methods"][STRUCT_ROW_RDP]["pq"]["tasks"]]
    pq_sro = [t for ir in inst_results for t in ir["methods"][STRUCT_ROW_RDP_POLISHED]["pq"]["tasks"]]
    pq_kg = [t for ir in inst_results for t in ir["methods"][KG_GLOBAL]["pq"]["tasks"]]

    fs_tab = [t for ir in inst_results for t in ir["methods"][TABULAR_RDP]["fs"]["tasks"]]
    fs_sr = [t for ir in inst_results for t in ir["methods"][STRUCT_ROW_RDP]["fs"]["tasks"]]
    fs_sro = [t for ir in inst_results for t in ir["methods"][STRUCT_ROW_RDP_POLISHED]["fs"]["tasks"]]
    fs_kg = [t for ir in inst_results for t in ir["methods"][KG_GLOBAL]["fs"]["tasks"]]

    cost_wit_ok = sum(
        1 for ir in inst_results
        if ((ir.get("post_seal_witnesses") or {}).get("cost_contract") or {}).get("passed") is True
    )
    trans_wit_ok = sum(
        1 for ir in inst_results
        if ((ir.get("post_seal_witnesses") or {}).get("transition_contract") or {}).get("passed") is True
    )

    return {
        "seeds": [int(ir["seed"]) for ir in inst_results],
        "n_networks": len(inst_results),
        "mean_n_states": float(np.mean([ir["n_states"] for ir in inst_results])),
        "steps_per_network": int(inst_results[0]["steps"]),
        "total_tasks": int(sum(ir["n_tasks"] for ir in inst_results)),
        "oracle_pass_count": passes,
        "zero_slack_violations": viols,
        "undecided_checks": undec,
        "cost_witness_passed_networks": int(cost_wit_ok),
        "trans_witness_passed_networks": int(trans_wit_ok),
        "pooled_methods": pooled_methods,
        "progression_pq_matched": _compute_three_way_progression_metrics(pq_tab, pq_sr, pq_kg),
        "bellman_opt_pq_comparison": _compute_bellman_opt_comparison(pq_sro, pq_kg),
        "progression_fs_matched": _compute_three_way_progression_metrics(fs_tab, fs_sr, fs_kg),
        "bellman_opt_fs_comparison": _compute_bellman_opt_comparison(fs_sro, fs_kg),
        "per_network": list(inst_results),
    }


def run_exp8_struct_row_planner(
    *,
    smoke: bool = False,
    max_workers: int = 4,
    output_dir: Optional[Path] = None,
    fulfillment_seeds: Optional[Sequence[int]] = None,
    cave3d_seeds: Optional[Sequence[int]] = None,
) -> Dict[str, Any]:
    """Execute Experiment 8 (`Tabular-RDP -> Struct-Row-RDP -> KG-Global` end-to-end benchmark)."""
    enforce_single_thread_env(force=True)
    t0 = time.perf_counter()
    pre_manifest = verify_frozen_packages_untouched()

    eff_f_seeds = tuple(fulfillment_seeds) if fulfillment_seeds is not None else (
        (7000,) if smoke else FULFILLMENT_DEFAULT_SEEDS
    )
    eff_c_seeds = tuple(cave3d_seeds) if cave3d_seeds is not None else (
        (5000,) if smoke else CAVE3D_DEV_SEEDS
    )

    jobs: List[Dict[str, Any]] = []
    for sd in eff_f_seeds:
        jobs.append({
            "cohort": "fulfillment_6hub",
            "seed": int(sd),
            "smoke": bool(smoke),
            "steps": 30000 if smoke else 240000,
            "n_tasks": 4 if smoke else 16,
            "goal_radius_nodes": 4 if smoke else 8,
            "delta": 0.05,
            "eps_tol": 0.15,
        })
    for sd in eff_c_seeds:
        jobs.append({
            "cohort": "cave3d_dev",
            "seed": int(sd),
            "smoke": bool(smoke),
            "gn": 20 if smoke else 38,
            "steps": 30000 if smoke else 460000,
            "n_tasks": 2 if smoke else 24,
            "goal_radius_nodes": 6 if smoke else 12,
            "delta": 0.05,
            "eps_tol": 0.15,
        })

    workers = max(1, min(int(max_workers), len(jobs)))
    if workers == 1:
        raw_results = [_evaluate_exp8_instance(j) for j in jobs]
    else:
        with ProcessPoolExecutor(max_workers=workers) as ex:
            raw_results = list(ex.map(_evaluate_exp8_instance, jobs))

    f_res = sorted([r for r in raw_results if r["cohort"] == "fulfillment_6hub"], key=lambda d: d["seed"])
    c_res = sorted([r for r in raw_results if r["cohort"] == "cave3d_dev"], key=lambda d: d["seed"])

    cohorts: Dict[str, Any] = {}
    if f_res:
        cohorts["fulfillment_6hub"] = _aggregate_cohort(f_res)
    if c_res:
        cohorts["cave3d_dev"] = _aggregate_cohort(c_res)

    tot_passes = sum(int(c["oracle_pass_count"]) for c in cohorts.values())
    tot_viols = sum(int(c["zero_slack_violations"]) for c in cohorts.values())
    tot_undec = sum(int(c["undecided_checks"]) for c in cohorts.values())
    expected_networks = Counter((j["cohort"], j["seed"]) for j in jobs)
    reported_networks = Counter((r["cohort"], r["seed"]) for r in raw_results)
    all_networks_reported = bool(jobs) and reported_networks == expected_networks
    expected_tasks = {(j["cohort"], j["seed"]): j["n_tasks"] for j in jobs}
    all_queries_completed = all_networks_reported and all(
        r["n_tasks"] == expected_tasks[r["cohort"], r["seed"]] for r in raw_results
    )
    all_witnesses_passed = all_networks_reported and all(
        c["cost_witness_passed_networks"] == c["trans_witness_passed_networks"] == c["n_networks"]
        for c in cohorts.values()
    )
    all_zero_slack_verified = tot_viols == 0 and tot_undec == 0
    all_verified = all_zero_slack_verified and all_witnesses_passed and all_queries_completed

    post_manifest = verify_frozen_packages_untouched()
    if pre_manifest["option_b_source_sha256"] != post_manifest["option_b_source_sha256"]:
        raise RuntimeError("Frozen Option B source digests changed during Experiment 8!")

    summary = sanitize_for_json({
        "experiment": "exp8_struct_row_planner",
        "smoke": bool(smoke),
        "total_tasks": sum(r["n_tasks"] for r in raw_results),
        "expected_total_tasks": sum(j["n_tasks"] for j in jobs),
        "all_queries_completed": all_queries_completed,
        "oracle_pass_count": tot_passes,
        "zero_slack_violations": tot_viols,
        "undecided_checks": tot_undec,
        "all_zero_slack_verified": all_zero_slack_verified,
        "all_witnesses_passed": all_witnesses_passed,
        "all_verified": all_verified,
        "cohorts": cohorts,
        "frozen_immutability_check": post_manifest,
        "wall_clock_s": float(time.perf_counter() - t0),
    })

    if output_dir is not None:
        out_p = Path(output_dir)
        json_sha = write_strict_json(out_p / "exp8_struct_row_planner.json", summary)
        md_sha = write_text_atomic(out_p / "exp8_struct_row_planner.md", format_exp8_markdown(summary))
        write_strict_json(
            out_p / "exp8_sha256_manifest.json",
            {
                "experiment": "exp8_struct_row_planner",
                "status": "PASS" if summary["all_verified"] else "FAIL_OR_UNDECIDED",
                "smoke": bool(smoke),
                "files_sha256": {
                    "exp8_struct_row_planner.json": json_sha,
                    "exp8_struct_row_planner.md": md_sha,
                },
                "source_sha256": sha256_file(Path(__file__).resolve()),
            },
        )
    return summary


def format_exp8_markdown(summary: Dict[str, Any]) -> str:
    lines = [
        "# Experiment 8 — Standalone End-to-End Structural Row-Projected Planner (`Struct-Row-RDP`, Frontier 4B)",
        "",
        f"- **Mode**: `{'smoke' if summary['smoke'] else 'full'}` | **Elapsed**: `{_fmt(summary['wall_clock_s'], 2, suffix='s')}`",
        f"- **Zero-Slack Interval Oracle**: **`{summary['zero_slack_violations']}`** violations, **`{summary['undecided_checks']}`** undecided (`{summary['oracle_pass_count']}` checks passed)",
        f"- **Structural witnesses** `{'PASS' if summary['all_witnesses_passed'] else 'FAIL_OR_UNAVAILABLE'}` (cost and transition for every scheduled network)",
        f"- **Overall verification** `{'PASS' if summary['all_verified'] else 'FAIL_OR_UNDECIDED'}`",
        "",
        "`U_struct_row` is the frozen `s`-rectangular Bellman-KL upper bound. It uses the row-wise minimum of the Box and KL upper operators, which upper-bounds the Bellman operator over their exact row intersection. Each arm starts with a cold portal cache.",
        "",
    ]
    cohort_titles = {
        "fulfillment_6hub": "Six-Hub Stochastic Fulfillment Network Suite",
        "cave3d_dev": "3D Multi-Chamber Bottleneck Development Cohort",
    }
    for c_key, c_data in summary["cohorts"].items():
        pm = c_data["pooled_methods"]
        lines.extend([
            f"## {cohort_titles.get(c_key, c_key)} (`seeds={c_data['seeds']}`, `mean N={_fmt(c_data['mean_n_states'], 1)}`, `{c_data['total_tasks']}` queries)",
            "",
            "| End-to-End Planner | Synthesis | Mean `L` | Mean `J` (`Regret`) | Mean `U` (`U_glob`) | Mean `W` | `MAP` Sel. | Query (ms) | Viols |",
            "| :--- | :---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |",
        ])
        for m_key, m_lbl in (
            (TABULAR_RDP, "Tabular-RDP"),
            (STRUCT_ROW_RDP, "Struct-Row-RDP (Matched)"),
            (STRUCT_ROW_RDP_POLISHED, "Struct-Row-RDP (Bellman-polished)"),
            (KG_GLOBAL, "KG-Global (Coupled)"),
        ):
            for mode_lbl, mk in (("PQ", "pq"), ("FS", "fs")):
                ms = pm[m_key][mk]
                lines.append(
                    f"| `{m_lbl}` | {mode_lbl} | {_fmt(ms['mean_L'], 3)} | "
                    f"{_fmt(ms['mean_J'], 3)} ({_fmt(ms['mean_regret'], 3)}) | "
                    f"{_fmt(ms['mean_U'], 3)} ({_fmt(ms['mean_U_global'], 3)}) | "
                    f"**{_fmt(ms['mean_W'], 3)}** | {_fmt(ms['map_selection_rate'], 1, scale=100.0, suffix='%')} | "
                    f"{_fmt(ms['mean_single_query_ms'], 1)} | {ms['zero_slack_violations']} |"
                )

        lines.extend([
            "",
            "### Matched-Pool Attribution (`Tabular-RDP -> Struct-Row-RDP (Matched) -> KG-Global`)",
            "",
            "The matched Struct-Row-RDP and KG-Global arms evaluate the same candidate policies to isolate the effect of occupancy coupling.",
            "",
            "| Progression Arm | `W(SR)/W(Tab)` | `W(KG)/W(SR)` | `W(KG)/W(Tab)` | Prior Gain (`Share`) | Coupling Gain (`Share`) | Coupling `%` vs SR | Policy Div. Rate | `ΔJ (SR - KG)` |",
            "| :--- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |",
        ])
        for p_lbl, pk in (
            ("PQ (Matched 0-rd)", "progression_pq_matched"),
            ("FS (Matched)", "progression_fs_matched"),
        ):
            pr = c_data[pk]
            lines.append(
                f"| {p_lbl} | {_fmt(pr['W_ratio_struct_row_over_tabular'], 4)} | "
                f"**{_fmt(pr['W_ratio_kg_global_over_struct_row'], 4)}** | "
                f"**{_fmt(pr['W_ratio_kg_global_over_tabular'], 4)}** | "
                f"{_fmt(pr['mean_smooth_prior_width_gain'], 3)} ({_fmt(pr['smooth_prior_share_of_total_gain'], 1, scale=100.0, suffix='%')}) | "
                f"**{_fmt(pr['mean_occupancy_coupling_width_gain'], 3)}** ({_fmt(pr['occupancy_coupling_share_of_total_gain'], 1, scale=100.0, suffix='%')}) | "
                f"**{_fmt(pr['occupancy_coupling_pct_width_reduction_vs_struct_row'], 2, suffix='%')}** | "
                f"{_fmt(pr['policy_divergence_rate'], 1, scale=100.0, suffix='%')} | "
                f"{_fmt(pr['delta_J_struct_row_minus_kg_global'], 3)} |"
            )
        lines.extend([
            "",
            "### Bellman-polished comparison with `KG-Global`",
            "",
            "Both anchors receive a finite polishing budget. PQ has a 1-round budget per anchor. FS has a 2-round budget below 5,000 states and a 1-round budget otherwise. Differences reflect candidate generation as well as upper-bound evaluation.",
            "",
            "| Synthesis | Mean `W(polished)` | Mean `W(KG)` | `W(KG)/W(polished)` | Policy Divergence | `ΔJ (polished - KG)` |",
            "| :--- | ---: | ---: | ---: | ---: | ---: |",
        ])
        for mode in ("pq", "fs"):
            comp = c_data[f"bellman_opt_{mode}_comparison"]
            lines.append(
                f"| {mode.upper()} | {_fmt(comp['mean_W_bellman_opt'], 3)} | {_fmt(comp['mean_W_kg_global'], 3)} | "
                f"{_fmt(comp['W_ratio_kg_global_over_bellman_opt'], 4)} | "
                f"{_fmt(comp['policy_divergence_rate'], 1, scale=100.0, suffix='%')} | "
                f"{_fmt(comp['delta_J_bellman_opt_minus_kg_global'], 3)} |"
            )
        lines.append("")
    return "\n".join(lines)


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(
        description="Experiment 8: Standalone End-to-End Structural Row-Projected Planner Baseline (Struct-Row-RDP)."
    )
    mode_grp = parser.add_mutually_exclusive_group()
    mode_grp.add_argument("--smoke", action="store_true", help="Run fast deterministic smoke verification (<45s).")
    mode_grp.add_argument("--full", action="store_true", help="Run full multi-seed Fulfillment (64q) + 3D Dev (96q) benchmark.")
    parser.add_argument(
        "--out-dir",
        "--output-dir",
        dest="out_dir",
        type=str,
        default=None,
        help="Output directory for JSON, Markdown, and SHA-256 manifest.",
    )
    parser.add_argument("--workers", "--max-workers", dest="workers", type=int, default=4, help="Max worker processes.")
    args = parser.parse_args(argv)

    smoke = True if (args.smoke or not args.full) else False
    out_dir = (
        Path(args.out_dir)
        if args.out_dir is not None
        else ROOT / ".tmp" / f"exp8_struct_row_{'smoke' if smoke else 'full'}"
    )
    res = run_exp8_struct_row_planner(smoke=smoke, max_workers=int(args.workers), output_dir=out_dir)
    print(
        f"[EXP8-STRUCT-ROW] mode={'smoke' if smoke else 'full'} "
        f"passes={res['oracle_pass_count']} "
        f"violations={res['zero_slack_violations']} "
        f"undecided={res['undecided_checks']} "
        f"all_witnesses_passed={res['all_witnesses_passed']} "
        f"all_verified={res['all_verified']} "
        f"elapsed={_fmt(res['wall_clock_s'], 2, suffix='s')} "
        f"out={out_dir}",
        flush=True,
    )
    return 0 if res["all_verified"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
