"""Frontiers 1A & 2 (`learned_portal_phase3.or_r1_upgrades.coupled_lower_bound`):
Non-Rectangular Subspace-Polytope Coupled Lower Certification, Upper-vs-Lower
Structural Asymmetry Diagnostics, and Proposition 5 Constrained-Policy Certification.

Mathematical Summary
--------------------
1. **Pairwise row-intersection lower bounds**
   `L_intersect = max(L_base, L_box_cap_kg_kl, L_box_cap_tab_kl)`. One solve
   certifies a Box-and-Tabular-Row-KL lower bound. A separate solve certifies a
   Box-and-KG-Row-KL lower bound when the KG row table is available. Both use
   the planner's existing joint confidence event, so the maximum with the
   baseline costs no extra `delta`.

2. **Subspace-polytope coupled lower bound (`L_poly`)**
   On Track 2A (known support `S(i)` with `r_unobs = 0`), let `u^* = L_P^T (theta^* - theta_hat) / R_ell in B_2^{p}(1)`
   be the whitened transition parameter error on `E_P` (where `P_cert = L_P L_P^T`). By convexity of the row
   log-partition function `A_i(theta) = log sum_j exp(base_{ij} + phi_{ij}^T theta)` at `theta_hat`,
   for EVERY proper policy `pi` and EVERY state `i`:
       `D_KL(pi_i || P^*_i) >= D_KL(pi_i || P_hat_i) - sum_j pi_{ij} (D_{ij}^T u^* + 2 eps_logit)`,
   where `D_{ij} = R_ell L_P^{-1} (phi_{ij} - bar_phi_{i,hat})` are the centered whitened edge features.
   For ANY empirical matrix `U in R^{p x k}` (`1 <= k <= min(4, p)`) and ANY outer polytope
   `P_k = conv(V_k) supseteq B_2^k(sigma_max_hi(U))`:
     - Exact 1D interval (`2` verts, `R=1.000`),
     - Circumscribed 2D regular 12-gon (`12` verts, `R=1.035`),
     - Circumscribed 3D regular dodecahedron (`20` verts, `R=1.258`),
     - Circumscribed 4D regular 24-cell (`24` verts, `R=1.414`),
   decompose `D_{ij}^T u^* <= (U^T D_{ij})^T a^* + r_{ij,perp}` with `a^* = U^T u^* in conv(V_k)`
   and `r_{ij,perp} = ||D_{ij} - U(U^T D_{ij})||_2`.
   For any FIXED (vertex-independent) blending weights `alpha_i in [0, 1]`, the relaxed
   per-policy objective `F_alpha(pi; a)` is **exactly affine** in `a`, hence
   `G_alpha(a) = inf_{pi in Pi_prop} F_alpha(pi; a)` is **exactly concave** in `a`.
   Consequently:
       `V^*(s_0) >= G_alpha(a^*) >= min_{v in V_k} G_alpha(v) >= min_{v in V_k} L_cert(v)`,
   where every vertex bound `L_cert(v)` is outward IEEE-754 certified via either:
     - the frozen `solve_multistep_optimistic_lower_bound` kernel (when `alpha_i == 1` everywhere), or
     - a Hölder-based subsolution correction for mixed `alpha`. The sum-of-logarithms
       Bellman operator allows each term its own routing distribution, giving the
       safe lower relaxation `T_relaxed <= T_shared`. With `q_eff >= q_0 > 0`, the
       corrected subsolution certifies `L_cert(v) <= G_alpha(v)` without assuming
       a Banach sup-norm contraction.

3. **Spectral asymmetry**
   In the U-corridor the projection spans all three parameter directions. In the
   evaluated high-dimensional RKHS instances, small projected subspaces capture
   only a small fraction of the whitened transition feature energy. The large
   certified orthogonal remainder limits the tightness of this polytope relaxation.
   Fixed-policy upper evaluation uses a single occupancy-weighted parameter
   direction. Once the occupancy vector and certificate factors are available,
   the parameter-space support-function computation costs `O(p^2)`.

4. **Proposition 5 — Constrained-Policy Certification Extension**:
   Theorem 6 (`evaluate_global_coupled_policy_upper_bound`) certifies ANY proper operational
   policy `pi in Pi_ops` (without requiring unconstrained Cole-Hopf optimality), including:
     - A relative routing-probability restriction (`pi_ij <= kappa * P_hat_ij`)
       that caps expediting on each link at 1.5 or 2 times its nominal probability,
     - Blocked-corridor routing that closes eligible links to high-cost destinations
       while preserving goal reachability,
     - A conservative mixing rule using `0.65 * pi_SPQL + 0.35 * P_hat`.
   The reported Tabular `+inf` rates are empirical frequencies on the evaluated instances.
"""
from __future__ import annotations

import argparse
import os
for _k in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "VECLIB_MAXIMUM_THREADS", "NUMEXPR_NUM_THREADS"):
    os.environ[_k] = "1"

from concurrent.futures import ProcessPoolExecutor
from itertools import combinations, product
import math
from pathlib import Path
import platform
import time
from typing import Any, Dict, List, Optional, Sequence, Tuple

import mpmath
import numpy as np
import scipy
import scipy.linalg as la
import scipy.sparse as sp
import scipy.sparse.linalg as spla
from scipy.sparse.csgraph import dijkstra

from green_response.core import enforce_single_thread_env
from learned_portal_phase3.kriging_green_certificates import (
    KrigingGreenSPQLPlanner,
    certify_true_optimal_value_interval,
    certify_true_policy_value_interval,
    evaluate_global_coupled_policy_upper_bound,
)
from learned_portal_phase3.kriging_green_certificates.basis_and_priors import (
    build_spatial_kriging_basis,
    build_transition_edge_features,
    collect_chronological_split_passive,
    compute_support_reference_step,
)
from learned_portal_phase3.kriging_green_certificates.kriging_cost_certificate import (
    _scaled_row_l2_hi,
)
from learned_portal_phase3.kriging_green_certificates.kriging_transition_certificate import (
    solve_whitened_with_residual_bound,
)
from learned_portal_phase3.kriging_green_certificates.multistep_certificates_and_spql import (
    _canonical_policy_sha256,
    _exp_nonpositive_enclosure,
    _greedy_box_row_max_weights,
    _weak_dual_row_kl_max_weights,
    solve_multistep_optimistic_lower_bound,
)
from learned_portal_phase3.or_supplementary.exp2_or_fulfillment_network import (
    DEFAULT_NETWORK_SEEDS as FULFILLMENT_DEFAULT_SEEDS,
    build_multi_hub_fulfillment_ssp,
    sample_fulfillment_od_tasks,
)
from learned_portal_phase3.or_supplementary.oracle_and_utils import (
    ROOT,
    _fmt,
    finite_or_none,
    post_seal_structural_witnesses,
    sanitize_for_json,
    sha256_file,
    verify_frozen_packages_untouched,
    write_strict_json,
    write_text_atomic,
)
from learned_portal_phase3.row_confidence_study.row_kl_certificates import _log_enclosure
from learned_portal_phase3.spql_core import (
    ETA_SUB_F64,
    U_MACH_F64,
    UnknownDiscreteKLEnv,
    _dn1,
    _up1,
    _up2,
    backward_reachable_mask,
    build_curved_3d_cave_env,
    sample_unseen_goal_tasks,
)


# ---------------------------------------------------------------------------
# 1. Exact Circumscribed Outer Polytopes P_k supseteq B_2^k(radius_scale)
# ---------------------------------------------------------------------------

def circumscribed_unit_ball_polytope(
    dim: int,
    radius_scale: float = 1.0,
    n_2d_sides: int = 12,
) -> Tuple[np.ndarray, Dict[str, Any]]:
    """Return analytic vertices enclosing the Euclidean ball of radius `radius_scale`.

    Interval arithmetic encloses the analytic constants before conversion to
    binary64. Independent sign symmetry lets the 3D and 4D vertices round away
    from zero. The polygon instead budgets for coordinate rounding by expanding
    the inradius before conversion.
    """
    if dim < 1 or dim > 4:
        raise ValueError(f"Supported polytope dimensions are 1..4, got {dim}.")
    if not math.isfinite(radius_scale) or radius_scale <= 0.0:
        raise ValueError(f"radius_scale must be positive finite, got {radius_scale}.")

    if dim == 1:
        verts = np.array([[-radius_scale], [radius_scale]], dtype=float)
        name = "interval_1d"
        inrad_unscaled = 1.0
    else:
        from mpmath.ctx_iv import MPIntervalContext

        iv = MPIntervalContext()
        iv.dps = 30
        radius = iv.mpf(float(radius_scale))

        def ceil_f64(endpoint):
            value = float(endpoint)
            return math.nextafter(value, math.inf) if iv.mpf(value) < endpoint else value

        if dim == 2:
            m = max(6, int(n_2d_sides))
            name = f"regular_{m}gon_2d"
            half_angle = iv.pi / m
            normalization_hi = (1 / iv.cos(half_angle).a).b
            # A vertex can move at most the sum of its coordinate errors.
            # Budget relative roundoff and absolute subnormal rounding separately.
            padding = 16 * U_MACH_F64 * radius + 4 * iv.mpf(ETA_SUB_F64)
            circumradius = (radius + padding) * normalization_hi
            verts = np.empty((m, 2), dtype=float)
            for j in range(m):
                angle = 2 * j * half_angle
                point = [circumradius * iv.cos(angle), circumradius * iv.sin(angle)]
                row = [float(x.mid) for x in point]
                if not all(map(math.isfinite, row)):
                    raise ValueError(f"Scaled vertices of {name} overflow float64.")
                error = sum(abs(iv.mpf(x) - coord).b for x, coord in zip(row, point))
                if error.b > padding.a:
                    raise ArithmeticError("Polygon vertex roundoff exceeds the radial padding.")
                verts[j] = row
            inrad_unscaled = 1.0
        else:
            if dim == 3:
                name = "regular_dodecahedron_3d"
                phi = (1 + iv.sqrt(5)) / 2
                normal_scale = iv.sqrt(1 + phi**2)
                inradius = phi**2 / normal_scale
                raw = list(product((-1, 1), repeat=3))
                normals = []
                for s1, s2 in product((-1, 1), repeat=2):
                    raw.extend([(0, s1 / phi, s2 * phi), (s2 * phi, 0, s1 / phi), (s1 / phi, s2 * phi, 0)])
                    a, b = s1 * phi / normal_scale, s2 / normal_scale
                    normals.extend([(0, a, b), (b, 0, a), (a, b, 0)])
            else:
                name = "regular_24cell_4d"
                sqrt_two = iv.sqrt(2)
                inradius = iv.mpf(1)
                raw = [tuple(s / sqrt_two for s in signs) for signs in product((-1, 1), repeat=4)]
                raw.extend(
                    tuple(sign * sqrt_two if i == j else 0 for i in range(4))
                    for j, sign in product(range(4), (-1, 1))
                )
                normals = [
                    tuple(s1 / sqrt_two if i == j else s2 / sqrt_two if i == k else 0 for i in range(4))
                    for j, k in combinations(range(4), 2)
                    for s1, s2 in product((-1, 1), repeat=2)
                ]
            # These are all facet normals. Check their support directly on the
            # unscaled vertices, keeping the lower endpoint for normalization.
            support_lo = min(max(sum(a * b for a, b in zip(n, v)).a for v in raw) for n in normals)
            inrad_lo = min(inradius.a, support_lo)
            inrad_unscaled = float(inradius.mid)

            def scale_outward(x):
                if not x:
                    return 0.0
                magnitude_hi = ceil_f64((abs(x) * radius / inrad_lo).b)
                return -magnitude_hi if x < 0 else magnitude_hi

            verts = np.array([[scale_outward(x) for x in row] for row in raw], dtype=float)
            if not np.all(np.isfinite(verts)):
                raise ValueError(f"Scaled vertices of {name} overflow float64.")

    # The Euclidean radius can overflow even when every vertex entry is finite.
    circ = max(math.hypot(*row) for row in verts)
    circ_ratio = max(math.hypot(*(x / radius_scale for x in row)) for row in verts)
    return verts, {
        "name": name,
        "dim": int(dim),
        "n_vertices": len(verts),
        "radius_scale": float(radius_scale),
        "verified_inradius": float(radius_scale),
        "circumradius": circ,
        "circumradius_over_target": circ_ratio,
        "inrad_unscaled": inrad_unscaled,
    }


# ---------------------------------------------------------------------------
# 2. Maximum of pairwise row-intersection bounds and baseline (L_intersect)
# ---------------------------------------------------------------------------

def certify_intersected_lower_bound(
    planner: KrigingGreenSPQLPlanner,
    s0: int,
    goal_mask: np.ndarray,
    phi_goal: float = 0.0,
    howard_iters: int = 30,
    bellman_polish_iters: int = 16,
) -> Dict[str, Any]:
    """Certify `L_intersect = max(L_base, L_box_cap_kg_kl, L_box_cap_tab_kl) <= V^*(s0)`.

    Separate solves certify the Box-and-Tabular-Row-KL bound and, when the KG
    row table is available, the Box-and-KG-Row-KL bound. Taking their maximum
    with the baseline on the planner's existing joint confidence event uses no extra `delta`.
    """
    t0 = time.perf_counter()
    gm = np.asarray(goal_mask, dtype=bool)
    pair = planner.certify_lower_bounds_pair(s0, gm, phi_goal=phi_goal, include_row_kl_bound=True)
    L_base = float(pair["L"])
    L_direct = float(pair["L_direct"])
    L_row = float(pair["L_row"])

    if bool(gm[s0]) or planner.lower_support_csr is None:
        return {
            "L_intersect": L_base,
            "L_base": L_base,
            "L_direct": L_direct,
            "L_row": L_row,
            "L_box_cap_kg_kl": L_base,
            "L_box_cap_tab_kl": L_base,
            "gain_vs_base": 0.0,
            "status": pair.get("status", "fallback"),
            "eval_ms": 1000.0 * (time.perf_counter() - t0),
        }

    # Tabular KL conditions on observed edges, even when KG models the full support.
    obs = planner.tabular_table.P_hat_csr > 0.0
    support = (planner.lower_support_csr > 0.0).astype(np.int8)
    unobserved = support - support.multiply(obs)
    unobserved_hi = planner.lower_P_hi_csr.multiply(unobserved).tocsr()
    rho_tab = np.zeros(planner.N, dtype=float)
    for i in np.flatnonzero(np.diff(unobserved.indptr)):
        start, end = unobserved_hi.indptr[i:i + 2]
        rho_tab[i] = min(1.0, _up2(math.fsum(unobserved_hi.data[start:end])))
    if planner.regime == "regime_b2_track2b" and planner.trans_cert is not None:
        rho_tab = np.minimum(rho_tab, planner.trans_cert.rho_unobs_hi)

    L_int_tab, diag_tab = solve_multistep_optimistic_lower_bound(
        planner.lower_support_csr,
        planner.lower_P_lo_csr,
        planner.lower_P_hi_csr,
        planner.q_lo,
        planner.q_min,
        planner.lam,
        gm,
        s0,
        phi_goal=phi_goal,
        obs_row_kl_table=planner.tabular_table,
        obs_support_csr=planner.tabular_table.P_hat_csr,
        rho_unobs_hi=rho_tab,
        howard_iters=howard_iters,
        bellman_polish_iters=bellman_polish_iters,
    )

    # Pair the same box with the KG row table when it is available.
    L_int_kg = -float("inf")
    diag_kg: Dict[str, Any] = {"status": "no_kg_row_table"}
    if planner.kg_row_table is not None:
        if planner.regime == "regime_b2_track2a":
            rho_kg = np.zeros(planner.N, dtype=float)
        else:
            r_un = planner.trans_cert.r_unobs_kl_hi
            rho_kg = np.where(
                np.isfinite(r_un),
                np.minimum(1.0, np.nextafter(-np.expm1(-r_un), float("inf"))),
                1.0,
            )
        L_int_kg, diag_kg = solve_multistep_optimistic_lower_bound(
            planner.lower_support_csr,
            planner.lower_P_lo_csr,
            planner.lower_P_hi_csr,
            planner.q_lo,
            planner.q_min,
            planner.lam,
            gm,
            s0,
            phi_goal=phi_goal,
            obs_row_kl_table=planner.kg_row_table,
            obs_support_csr=planner.kg_row_table.P_hat_csr,
            rho_unobs_hi=rho_kg,
            howard_iters=howard_iters,
            bellman_polish_iters=bellman_polish_iters,
        )

    L_intersect = max(L_base, float(L_int_tab), float(L_int_kg))
    return {
        "L_intersect": float(L_intersect),
        "L_base": L_base,
        "L_direct": L_direct,
        "L_row": L_row,
        "L_box_cap_kg_kl": float(L_int_kg) if math.isfinite(L_int_kg) else None,
        "L_box_cap_tab_kl": float(L_int_tab) if math.isfinite(L_int_tab) else None,
        "gain_vs_base": float(L_intersect - L_base),
        "status_kg": diag_kg.get("status", ""),
        "status_tab": diag_tab.get("status", ""),
        "eval_ms": 1000.0 * (time.perf_counter() - t0),
    }


# ---------------------------------------------------------------------------
# 3. Exact Outward-Certified Subspace-Polytope Coupled Lower Bound (L_poly)
# ---------------------------------------------------------------------------

def _certify_holder_blended_vertex_v_space(
    support_csr: sp.csr_matrix,
    P_lo_csr: sp.csr_matrix,
    P_hi_csr: sp.csr_matrix,
    W_hi_e: np.ndarray,
    Z_hi_r_full: np.ndarray,
    alpha_full: np.ndarray,
    q_lo_full: np.ndarray,
    q_eff_min_lo: float,
    lam: float,
    goal_mask: np.ndarray,
    s0: int,
    phi_goal: float = 0.0,
    obs_row_kl_table=None,
    n_vi_iters: int = 80,
) -> Tuple[float, Dict[str, Any]]:
    """Certify the mixed-alpha vertex bound using a subsolution in value space.

    The sum-of-logarithms operator optimizes its two terms independently, giving
    a safe lower relaxation `T_relaxed <= T_shared` of the shared-policy backup.
        `(T_relaxed V)_i = q_lo[i] - lam*(1 - alpha_i)*log(s_i^int(e^{-V/lam}))
                                   - lam*alpha_i*log(sum_j W_hi[i,j] e^{-V_j/lam})`.

    For `0 < gamma <= 1`, Hölder's inequality gives
        `T_relaxed(gamma V) >= (1 - gamma) * q_eff + gamma * T_relaxed(V)`.
    Here `q_eff[i] = q_lo[i] - alpha_i * lam * log Z_hi[i]` on non-goal
    states, with certified floor `q_eff >= q_0 > 0` (`q_0 = q_eff_min_lo`).
    Given an outward bound `V - T_relaxed(V) <= eta_max`, rounding
    `eps = eta_max / (q_0 + eta_max)` upward makes `(1 - eps) V` a
    subsolution. Its outward-rounded start value including the goal offset
    certifies `L_cert(v) <= G_alpha(v)` without a Banach sup-norm contraction.
    """
    t0 = time.perf_counter()
    gm = np.asarray(goal_mask, dtype=bool)
    N = len(gm)
    if bool(gm[s0]):
        return float(phi_goal), {"status": "goal_at_start", "eval_ms": 1000.0 * (time.perf_counter() - t0)}
    if not (math.isfinite(q_eff_min_lo) and q_eff_min_lo > 0.0):
        return -float("inf"), {"status": "nonpositive_q_eff_min", "eval_ms": 1000.0 * (time.perf_counter() - t0)}

    S_csr = support_csr.tocsr()
    reach_mask = backward_reachable_mask(S_csr, gm)
    if not bool(reach_mask[s0]):
        return _dn1(float(phi_goal) + float(q_lo_full[s0])), {"status": "unreachable"}

    ext_r = np.flatnonzero((~gm) & reach_mask)
    n_ext = len(ext_r)
    s0_loc = int(np.searchsorted(ext_r, s0))

    S_ext = S_csr[ext_r].tocsr()
    P_lo_ext = P_lo_csr[ext_r].tocsr()
    P_hi_ext = P_hi_csr[ext_r].tocsr()
    deg = np.diff(S_ext.indptr)
    starts = S_ext.indptr[:-1]
    row_ids = np.repeat(np.arange(n_ext, dtype=np.int64), deg)
    cols = S_ext.indices

    # Slice W_hi_e onto ext_r rows (S_csr and model_support_csr have identical structure on Track 2A!)
    st_full = S_csr.indptr[ext_r]
    loc_off = np.arange(len(cols), dtype=np.int64) - np.repeat(starts, deg)
    e_slice = np.repeat(st_full, deg) + loc_off
    W_ext = W_hi_e[e_slice]
    alpha_r = alpha_full[ext_r]
    q_lo_r = q_lo_full[ext_r]
    lo_dat = P_lo_ext.data
    hi_dat = P_hi_ext.data

    deg_groups = {}
    for kd in np.unique(deg):
        rk = np.flatnonzero(deg == kd)
        eg = starts[rk][:, None] + np.arange(kd, dtype=np.int64)[None, :]
        deg_groups[int(kd)] = (rk, eg)

    use_kl = obs_row_kl_table is not None
    rho_zero = np.zeros(n_ext, dtype=float)

    # Phase 1: Fast Howard-accelerated candidate fixed point V (unrounded; certified rigorously in Phase 2!)
    # Initialize V via fast z-space linear solve on nominal W_ext/Z_ext + Howard sweeps on box/linear blend
    Z_ext = np.add.reduceat(W_ext, starts)
    P_lin = sp.csr_matrix((W_ext / np.maximum(Z_ext[row_ids], 1e-300), cols.copy(), S_ext.indptr.copy()), shape=(n_ext, N))
    q_eff_init = np.maximum(q_eff_min_lo, q_lo_r - alpha_r * float(lam) * np.log(np.maximum(1.0, Z_ext)))
    gam_init = np.exp(-q_eff_init / float(lam))
    M_init = sp.diags(gam_init) @ P_lin
    try:
        z_init = np.clip(
            spla.spsolve((sp.eye(n_ext, format="csr") - M_init[:, ext_r]).tocsc(), np.asarray(M_init[:, gm].sum(axis=1)).ravel()),
            1e-300,
            1.0,
        )
        V = np.zeros(N, dtype=float)
        V[ext_r] = -float(lam) * np.log(z_init)
    except Exception:
        V = np.zeros(N, dtype=float)
        V[ext_r] = q_lo_r

    # Fast box-only warm-up (pure vectorized numpy, ~0.001s/iter)
    for _ in range(25):
        v_nb = V[cols]
        v_min = np.minimum.reduceat(v_nb, starts)
        w_e = np.exp(-np.maximum(0.0, v_nb - v_min[row_ids]) / float(lam))
        s_box, _ = _greedy_box_row_max_weights(deg_groups, lo_dat, hi_dat, w_e, n_ext, len(cols), outward_round=False)
        s_lin = np.add.reduceat(W_ext * w_e, starts)
        V_new = np.maximum(
            0.0,
            q_lo_r + v_min - float(lam) * ((1.0 - alpha_r) * np.log(np.maximum(s_box, 1e-300)) + alpha_r * np.log(np.maximum(s_lin, 1e-300))),
        )
        diff = float(np.max(np.abs(V_new - V[ext_r])))
        V[ext_r] = V_new
        if diff < 1e-8:
            break

    # Polish the candidate using both box and Row-KL weight bounds.
    n_kl_iters = min(int(n_vi_iters), 18) if use_kl else min(int(n_vi_iters), 40)
    for _ in range(n_kl_iters):
        v_nb = V[cols]
        v_min = np.minimum.reduceat(v_nb, starts)
        w_e = np.exp(-np.maximum(0.0, v_nb - v_min[row_ids]) / float(lam))
        s_box, _ = _greedy_box_row_max_weights(deg_groups, lo_dat, hi_dat, w_e, n_ext, len(cols), outward_round=False)
        if use_kl:
            s_kl = _weak_dual_row_kl_max_weights(
                obs_row_kl_table, ext_r, rho_zero, np.zeros(n_ext, dtype=float), V, v_min, float(lam), outward_round=False
            )
            s_int = np.minimum(s_box, s_kl)
        else:
            s_int = s_box
        s_lin = np.add.reduceat(W_ext * w_e, starts)
        V_new = np.maximum(
            0.0,
            q_lo_r + v_min - float(lam) * ((1.0 - alpha_r) * np.log(np.maximum(s_int, 1e-300)) + alpha_r * np.log(np.maximum(s_lin, 1e-300))),
        )
        diff = float(np.max(np.abs(V_new - V[ext_r])))
        V[ext_r] = V_new
        if diff < 1e-10:
            break

    # Phase 2: Certify the scaled subsolution using Hölder's inequality.
    v_nb = V[cols]
    v_min = np.minimum.reduceat(v_nb, starts)
    dv_dn = np.maximum(0.0, np.nextafter(v_nb - v_min[row_ids], -np.inf))
    arg_dn = np.maximum(0.0, np.nextafter(dv_dn / float(lam), -np.inf))
    w_hi = np.minimum(1.0, np.nextafter(np.exp(-arg_dn) * (1.0 + 4.0 * U_MACH_F64), np.inf))

    s_box_hi, _ = _greedy_box_row_max_weights(deg_groups, lo_dat, hi_dat, w_hi, n_ext, len(cols), outward_round=True)
    if use_kl:
        s_kl_hi = _weak_dual_row_kl_max_weights(
            obs_row_kl_table, ext_r, rho_zero, np.zeros(n_ext, dtype=float), V, v_min, float(lam), outward_round=True
        )
        s_int_hi = np.minimum(s_box_hi, s_kl_hi)
    else:
        s_int_hi = s_box_hi

    prod_hi = np.nextafter(W_ext * w_hi, np.inf)
    s_lin_hi = np.nextafter(
        np.add.reduceat(prod_hi, starts) * (1.0 + (2.0 * deg.astype(float) + 8.0) * U_MACH_F64) + deg.astype(float) * ETA_SUB_F64,
        np.inf,
    )
    if np.any(s_int_hi <= 0.0) or np.any(s_lin_hi <= 0.0) or np.any(~np.isfinite(s_int_hi)) or np.any(~np.isfinite(s_lin_hi)):
        return -float("inf"), {"status": "nonpositive_weight_holder"}

    _, log_sint_hi = _log_enclosure(s_int_hi)
    _, log_slin_hi = _log_enclosure(s_lin_hi)
    # Upper bound on (1 - alpha_r)*log_sint_hi + alpha_r*log_slin_hi (handling signed logs carefully!)
    one_m_a_hi = np.nextafter(1.0 - alpha_r, np.inf)
    one_m_a_lo = np.maximum(0.0, np.nextafter(1.0 - alpha_r, -np.inf))
    t1_hi = np.where(log_sint_hi >= 0.0, np.nextafter(one_m_a_hi * log_sint_hi, np.inf), np.nextafter(one_m_a_lo * log_sint_hi, np.inf))
    t2_hi = np.nextafter(alpha_r * log_slin_hi, np.inf)
    comb_log_hi = np.nextafter(t1_hi + t2_hi, np.inf)
    lam_log_hi = np.nextafter(float(lam) * comb_log_hi, np.inf)
    B_lo = np.nextafter(q_lo_r + np.nextafter(v_min - lam_log_hi, -np.inf), -np.inf)
    defects_hi = np.nextafter(V[ext_r] - B_lo, np.inf)
    eta_max = max(0.0, float(np.max(defects_hi)))
    if not math.isfinite(eta_max):
        return -float("inf"), {"status": "nonfinite_defect"}
    if eta_max == 0.0:
        eps_fl = 0.0
    else:
        denom_lo = _dn1(q_eff_min_lo + eta_max)
        if denom_lo <= 0.0:
            return -float("inf"), {"status": "zero_denom_holder"}
        eps_fl = _up2(eta_max / denom_lo)
    if eps_fl >= 1.0:
        return -float("inf"), {"status": "holder_defect_exceeded", "eta_max": eta_max, "eps_fl": eps_fl}

    scale_lo = 1.0 if eps_fl == 0.0 else _dn1(1.0 - eps_fl)
    v_cert_s0 = _dn1(scale_lo * float(V[ext_r[s0_loc]]))
    lo_cert = _dn1(float(phi_goal) + v_cert_s0)
    return float(lo_cert), {
        "status": "certified_holder_blended_v_space",
        "eta_max": float(eta_max),
        "eps_fl": float(eps_fl),
        "eval_ms": 1000.0 * (time.perf_counter() - t0),
    }


def compute_whitened_transition_diagnostics(planner: KrigingGreenSPQLPlanner) -> Dict[str, Any]:
    """Computes outward-certified centered whitened transition edge features `D_phi_w`,
    exact error bounds, and spectral participation-ratio diagnostics (`eff_rank_P`, `eff_rank_Q`).
    """
    tc = planner.trans_cert
    cc = planner.cost_cert
    out: Dict[str, Any] = {
        "has_coupled_trans": False,
        "p_theta": int(tc.p_total) if tc is not None else 0,
        "eff_rank_P": None,
        "eff_rank_Q": None,
        "top_k_energy_P": {},
        "R_ell": float(tc.ellipsoid_radius_R) if tc is not None else None,
        "eps_logit_inf": float(tc.eps_logit_inf) if tc is not None else None,
    }
    if cc is not None and cc.gof_passed and cc.V_hat is not None and cc.Psi_basis is not None:
        try:
            L_q = la.cholesky(cc.V_hat, lower=True)
            M_noise = la.solve_triangular(L_q, cc.Psi_basis.T, lower=True).T * cc.beta_noise_hi
            sv_q = la.svdvals(M_noise)
            e_q = (sv_q ** 2) / max(float(np.sum(sv_q ** 2)), 1e-300)
            out["eff_rank_Q"] = float(1.0 / max(float(np.sum(e_q ** 2)), 1e-300))
            out["p_cost"] = int(cc.n_basis)
        except Exception:
            pass

    if (
        tc is None
        or not tc.gof_passed
        or tc.L_P is None
        or tc.edge_table is None
        or tc.model_support_csr is None
        or tc.sigma_min_LP_lo <= 0.0
        or not math.isfinite(tc.ellipsoid_radius_R)
    ):
        return out

    M_csr = tc.model_support_csr.tocsr()
    M_csr.sort_indices()
    et = tc.edge_table
    N = planner.N
    deg = np.diff(M_csr.indptr)
    starts = M_csr.indptr[:-1]
    r_ids = np.repeat(np.arange(N, dtype=np.int64), deg)
    p_tot = int(et.p_total)
    n_edges = int(M_csr.nnz)
    Phi = et.Phi_edges
    abs_Phi = np.abs(Phi)
    sv_lo = float(tc.sigma_min_LP_lo)
    R_ell = float(tc.ellipsoid_radius_R)

    # Outward-enclosed reference probabilities p_ref_lo <= p_ref_exact <= p_ref_hi
    base = et.base_logits
    l_hat = base + Phi @ tc.theta_hat
    l_err = np.nextafter(
        ((2.0 * p_tot + 8.0) * U_MACH_F64) * (abs_Phi @ np.abs(tc.theta_hat))
        + 2.0 * U_MACH_F64 * np.abs(base) + (p_tot + 2.0) * ETA_SUB_F64,
        np.inf,
    )
    row_l_err = np.maximum.reduceat(l_err, starts)
    shift = l_hat - np.maximum.reduceat(l_hat, starts)[r_ids]
    logit_pad = row_l_err[r_ids]
    shift_lo = np.nextafter(np.nextafter(shift, -np.inf) - 2.0 * logit_pad, -np.inf)
    shift_hi = np.minimum(0.0, np.nextafter(shift, np.inf))
    exp_lo, _ = _exp_nonpositive_enclosure(shift_lo)
    _, exp_hi = _exp_nonpositive_enclosure(shift_hi)
    deg_f = deg.astype(float)
    sum_pad = (2.0 * deg_f + 4.0) * U_MACH_F64
    mass_lo = np.nextafter(np.add.reduceat(exp_lo, starts) * (1.0 - sum_pad), 0.0)
    mass_hi = np.nextafter(np.add.reduceat(exp_hi, starts) * (1.0 + sum_pad), np.inf)
    p_ref_lo = np.nextafter(exp_lo / mass_hi[r_ids], 0.0)
    p_ref_hi = np.minimum(1.0, np.nextafter(exp_hi / mass_lo[r_ids], np.inf))
    exp_nom = np.exp(shift)
    p_ref_e = exp_nom / np.add.reduceat(exp_nom, starts)[r_ids]
    p_ref_abs_err = np.nextafter(np.maximum(p_ref_e - p_ref_lo, p_ref_hi - p_ref_e), np.inf)

    # Exact forward-residual whitened edge features: V_phi approx L_P^{-1} Phi^T -> (p_tot, n_edges)
    V_phi_T, err_v_phi = solve_whitened_with_residual_bound(tc.L_P, Phi.T, sv_lo)
    V_phi = V_phi_T.T  # (n_edges, p_tot)
    # Row-mean whitened vectors bar_v[i] = sum_j p_ref_e[i,j] V_phi[i,j]
    bar_v = np.add.reduceat(V_phi * p_ref_e[:, None], starts, axis=0)  # (N, p_tot)
    v_norms_hi = _scaled_row_l2_hi(V_phi)
    # Row-mean L2 error bound: sum_j (p_ref_abs_err * ||v|| + p_ref_hi * err_v + roundoff)
    per_edge_bar_err = np.nextafter(
        p_ref_abs_err * v_norms_hi
        + p_ref_hi * err_v_phi
        + ((4.0 * deg_f[r_ids] + 16.0) * U_MACH_F64) * p_ref_hi * v_norms_hi
        + (p_tot + 2.0) * ETA_SUB_F64,
        np.inf,
    )
    bar_v_err_l2 = np.nextafter(
        np.add.reduceat(per_edge_bar_err, starts) * (1.0 + (2.0 * deg_f + 8.0) * U_MACH_F64) + deg_f * ETA_SUB_F64,
        np.inf,
    )

    D_raw = V_phi - bar_v[r_ids]
    D_phi_w = R_ell * D_raw
    d_raw_norm_hi = _scaled_row_l2_hi(D_raw)
    err_D_e = np.nextafter(
        R_ell * (
            err_v_phi
            + bar_v_err_l2[r_ids]
            + (4.0 * U_MACH_F64) * (v_norms_hi + _scaled_row_l2_hi(bar_v)[r_ids] + d_raw_norm_hi)
            + 4.0 * ETA_SUB_F64
        ),
        np.inf,
    )

    sv_p = la.svdvals(D_phi_w)
    tot_energy = max(float(np.sum(sv_p ** 2)), 1e-300)
    e_p = (sv_p ** 2) / tot_energy
    eff_rank_p = float(1.0 / max(float(np.sum(e_p ** 2)), 1e-300))
    top_k_e = {
        str(k): float(np.sum(e_p[:k])) if k <= len(e_p) else None
        for k in (1, 2, 3, 4)
    }

    d_norms_hi = _scaled_row_l2_hi(D_phi_w)
    out.update({
        "has_coupled_trans": True,
        "eff_rank_P": eff_rank_p,
        "top_k_energy_P": top_k_e,
        "median_edge_whitened_norm": float(np.median(d_norms_hi)),
        "max_edge_whitened_norm": float(np.max(d_norms_hi)),
        "_internal": {
            "M_csr": M_csr,
            "D_phi_w": D_phi_w,
            "err_D_e": err_D_e,
            "p_ref_hi": p_ref_hi,
            "r_ids": r_ids,
            "starts": starts,
            "deg": deg,
            "eps_logit_inf": float(tc.eps_logit_inf),
        },
    })
    return out


def certify_subspace_polytope_lower_bound(
    planner: KrigingGreenSPQLPlanner,
    s0: int,
    goal_mask: np.ndarray,
    phi_goal: float = 0.0,
    k_subspace: Optional[int] = None,
    q_keep_frac: float = 0.25,
    cached_diag: Optional[Dict[str, Any]] = None,
    intersect_info: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """Certifies the non-rectangular subspace-polytope coupled lower bound `L_poly <= V^*(s0)`
    and returns `L_coupled = max(L_intersect, L_poly)` with full spectral & Bregman diagnostics.

    Strictly zero-oracle: subspace `U` is chosen exclusively from empirical whitened features `D_phi_w`.

    In Python, early returns that use only the intersection have `L_poly=None`.
    After vertex evaluation, `L_poly` and `L_poly_vertex_max` are floats.
    The all-zero-alpha fallback returns negative infinity for both and uses
    `L_intersect` for `L_coupled`. For JSON, `coupled_lower_result_to_json_record`
    preserves finite values and converts non-finite polytope bounds to null.
    """
    t0 = time.perf_counter()
    gm = np.asarray(goal_mask, dtype=bool)
    inter = intersect_info if intersect_info is not None else certify_intersected_lower_bound(planner, s0, gm, phi_goal=phi_goal)
    L_intersect = float(inter["L_intersect"])
    L_base = float(inter["L_base"])

    diag = cached_diag if cached_diag is not None else compute_whitened_transition_diagnostics(planner)
    base_res = {
        "L_coupled": L_intersect,
        "L_poly": None,
        "L_intersect": L_intersect,
        "L_base": L_base,
        "L_direct": float(inter["L_direct"]),
        "L_row": float(inter["L_row"]),
        "gain_intersect_vs_base": float(L_intersect - L_base),
        "gain_poly_vs_base": 0.0,
        "gain_poly_vs_intersect": 0.0,
        "gain_coupled_vs_base": float(L_intersect - L_base),
        "p_theta": int(diag.get("p_theta", 0)),
        "eff_rank_P": diag.get("eff_rank_P"),
        "eff_rank_Q": diag.get("eff_rank_Q"),
        "top_k_energy_P": diag.get("top_k_energy_P", {}),
        "status": "intersect_only",
        "eval_ms": 1000.0 * (time.perf_counter() - t0),
    }

    if bool(gm[s0]) or not diag.get("has_coupled_trans", False):
        return base_res

    tc = planner.trans_cert
    # Exact Track 2A structural alignment check (model support == lower_support_csr and r_unobs == 0)
    if planner.regime != "regime_b2_track2a" or planner.lower_support_csr is None:
        base_res["status"] = "track2b_uses_intersect"
        return base_res
    if tc.r_unobs_kl_hi is not None and bool(np.any(tc.r_unobs_kl_hi > 0.0)):
        base_res["status"] = "nonzero_unobs_uses_intersect"
        return base_res

    internal = diag["_internal"]
    M_csr: sp.csr_matrix = internal["M_csr"]
    S_lo: sp.csr_matrix = planner.lower_support_csr.tocsr()
    S_lo.sort_indices()
    if not (np.array_equal(M_csr.indptr, S_lo.indptr) and np.array_equal(M_csr.indices, S_lo.indices)):
        base_res["status"] = "support_mismatch_uses_intersect"
        return base_res

    D_phi_w: np.ndarray = internal["D_phi_w"]
    err_D_e: np.ndarray = internal["err_D_e"]
    p_ref_hi: np.ndarray = internal["p_ref_hi"]
    r_ids: np.ndarray = internal["r_ids"]
    starts: np.ndarray = internal["starts"]
    deg: np.ndarray = internal["deg"]
    eps_logit: float = float(internal["eps_logit_inf"])
    p_tot = int(D_phi_w.shape[1])

    # Choose subspace dimension k in 1..min(4, p_tot)
    k = min(3, p_tot) if k_subspace is None else max(1, min(4, int(k_subspace), p_tot))
    if k == p_tot:
        # Exact full-ellipsoid coverage (ZERO orthogonal residual!)
        U = np.eye(p_tot, dtype=float)
        sigma_max_U_hi = 1.0
        r_perp_hi = err_D_e.copy()
        G_edge = D_phi_w.copy()
    else:
        # Empirical top-k right singular vectors of D_phi_w on transient states (zero oracle info!)
        ext_mask_e = ~gm[r_ids]
        D_ext = D_phi_w[ext_mask_e]
        if D_ext.shape[0] == 0:
            base_res["status"] = "no_exterior_edges_fallback"
            return base_res
        k = min(k, int(D_ext.shape[0]))
        _, _, Vt = la.svd(D_ext, full_matrices=False)
        U = Vt[:k].T.copy()  # (p_tot, k)
        # Outward-certified upper bound on ||U||_2 via exact Frobenius bound on U^T U - I_k
        gram_err = float(la.norm(U.T @ U - np.eye(k), ord="fro"))
        sigma_max_U_hi = _up2(math.sqrt(_up2(1.0 + gram_err + (4.0 * p_tot + 16.0) * U_MACH_F64)))
        G_edge = D_phi_w @ U  # (n_edges, k)
        proj = G_edge @ U.T
        resid = D_phi_w - proj
        resid_norm_hi = np.nextafter(
            _scaled_row_l2_hi(resid)
            + ((4.0 * p_tot + 16.0) * U_MACH_F64) * _scaled_row_l2_hi(D_phi_w)
            + (p_tot + 2.0) * ETA_SUB_F64,
            np.inf,
        )
        r_perp_hi = np.nextafter(resid_norm_hi + err_D_e, np.inf)

    verts, poly_meta = circumscribed_unit_ball_polytope(k, radius_scale=sigma_max_U_hi)
    n_verts = len(verts)

    # Precompute vertex edge shifts delta_hi[m, e], weights W_hi[m, e], and row-sum bounds [Z_lo, Z_hi]
    eps_pad = _up2(2.0 * eps_logit)
    abs_G = np.abs(G_edge)
    W_hi_all = []
    Z_lo_all = []
    Z_hi_all = []
    breg_hi_max = np.zeros(planner.N, dtype=float)
    deg_f = deg.astype(float)
    sum_pad = (2.0 * deg_f + 8.0) * U_MACH_F64

    for m in range(n_verts):
        vm = verts[m]
        dot_val = G_edge @ vm
        dot_err = ((2.0 * k + 8.0) * U_MACH_F64) * (abs_G @ np.abs(vm)) + (k + 1.0) * ETA_SUB_F64
        delta_hi = np.nextafter(
            np.nextafter(dot_val + dot_err, np.inf) + np.nextafter(r_perp_hi + eps_pad, np.inf),
            np.inf,
        )
        if np.any(~np.isfinite(delta_hi)) or float(np.max(delta_hi)) > 500.0:
            base_res["status"] = "vertex_shift_overflow"
            return base_res
        exp_hi = np.nextafter(np.exp(delta_hi) * (1.0 + 4.0 * U_MACH_F64), np.inf)
        W_hi = np.nextafter(p_ref_hi * exp_hi, np.inf)
        raw_Z = np.add.reduceat(W_hi, starts)
        Z_lo = np.maximum(ETA_SUB_F64, np.nextafter(raw_Z * (1.0 - sum_pad) - deg_f * ETA_SUB_F64, 0.0))
        Z_hi = np.nextafter(raw_Z * (1.0 + sum_pad) + deg_f * ETA_SUB_F64, np.inf)
        _, log_Z_hi = _log_enclosure(np.maximum(1.0, Z_hi))
        breg_m = np.nextafter(float(planner.lam) * np.maximum(0.0, log_Z_hi), np.inf)
        breg_hi_max = np.maximum(breg_hi_max, breg_m)
        W_hi_all.append(W_hi)
        Z_lo_all.append(Z_lo)
        Z_hi_all.append(Z_hi)

    # Choose FIXED (vertex-independent!) blending weights alpha_i in [0, 1]
    q_keep = _up1(float(q_keep_frac) * float(planner.q_min))
    q_lo = np.asarray(planner.q_lo, dtype=float)
    alpha = np.where(
        breg_hi_max <= 0.0,
        1.0,
        np.where(
            q_lo - breg_hi_max >= q_keep,
            1.0,
            np.where(
                q_lo > q_keep,
                np.clip(np.nextafter((q_lo - q_keep) / breg_hi_max, -np.inf), 0.0, 1.0),
                0.0,
            ),
        ),
    )
    all_full_alpha = bool(np.all(alpha >= 1.0))

    # Certify minimum effective stage cost floor q_eff_min_lo > 0 across all vertices
    eff_floor_vec = np.nextafter(q_lo - np.nextafter(alpha * breg_hi_max, np.inf), -np.inf)
    q_eff_min_lo = float(np.min(eff_floor_vec[~gm])) if np.any(~gm) else float(planner.q_min)

    L_verts: List[float] = []
    cert_mode = "exact_cole_hopf_vertex" if all_full_alpha else "holder_blended_v_space_vertex"
    for m in range(n_verts):
        W_hi = W_hi_all[m]
        Z_lo = Z_lo_all[m]
        Z_hi = Z_hi_all[m]
        if all_full_alpha:
            # Exact reduction to frozen outward-Higham-certified solve_multistep_optimistic_lower_bound!
            P_v_lo_dat = np.maximum(0.0, np.nextafter(W_hi / Z_hi[r_ids], 0.0))
            P_v_hi_dat = np.minimum(1.0, np.nextafter(W_hi / Z_lo[r_ids], np.inf))
            P_v_lo = sp.csr_matrix((P_v_lo_dat, M_csr.indices.copy(), M_csr.indptr.copy()), shape=(planner.N, planner.N))
            P_v_hi = sp.csr_matrix((P_v_hi_dat, M_csr.indices.copy(), M_csr.indptr.copy()), shape=(planner.N, planner.N))
            _, log_Z_hi_m = _log_enclosure(np.maximum(1.0, Z_hi))
            q_eff_m = np.nextafter(q_lo - np.nextafter(float(planner.lam) * np.maximum(0.0, log_Z_hi_m), np.inf), -np.inf)
            q_min_m = float(np.min(q_eff_m[~gm])) if np.any(~gm) else float(planner.q_min)
            if not (math.isfinite(q_min_m) and q_min_m > 0.0):
                L_verts.append(-float("inf"))
            else:
                lv, _ = solve_multistep_optimistic_lower_bound(
                    M_csr, P_v_lo, P_v_hi, q_eff_m, q_min_m, planner.lam, gm, s0, phi_goal=phi_goal,
                    howard_iters=24, bellman_polish_iters=12,
                )
                L_verts.append(float(lv))
        else:
            if float(np.max(alpha[~gm])) <= 0.0:
                # Subspace branch inactive when alpha == 0 on all exterior states; fall back cleanly to L_intersect.
                L_verts.append(-float("inf"))
            else:
                lv, _ = _certify_holder_blended_vertex_v_space(
                    M_csr,
                    planner.lower_P_lo_csr,
                    planner.lower_P_hi_csr,
                    W_hi,
                    Z_hi,
                    alpha,
                    q_lo,
                    q_eff_min_lo,
                    planner.lam,
                    gm,
                    s0,
                    phi_goal=phi_goal,
                    obs_row_kl_table=planner.kg_row_table,
                )
                L_verts.append(float(lv))

    L_poly = float(min(L_verts)) if L_verts else -float("inf")
    L_poly_max = float(max(L_verts)) if L_verts else -float("inf")
    L_coupled = max(L_intersect, L_poly) if math.isfinite(L_poly) else L_intersect

    return {
        "L_coupled": float(L_coupled),
        "L_poly": float(L_poly),
        "L_poly_vertex_max": float(L_poly_max),
        "L_intersect": float(L_intersect),
        "L_base": float(L_base),
        "L_direct": float(inter["L_direct"]),
        "L_row": float(inter["L_row"]),
        "gain_intersect_vs_base": float(L_intersect - L_base),
        "gain_poly_vs_base": float(L_poly - L_base) if math.isfinite(L_poly) else None,
        "gain_poly_vs_intersect": float(L_poly - L_intersect) if math.isfinite(L_poly) else None,
        "gain_coupled_vs_base": float(L_coupled - L_base),
        "p_theta": p_tot,
        "k_subspace": int(k),
        "polytope": poly_meta,
        "cert_mode": cert_mode,
        "all_full_alpha": all_full_alpha,
        "alpha_min": float(np.min(alpha[~gm])) if np.any(~gm) else 1.0,
        "alpha_mean": float(np.mean(alpha[~gm])) if np.any(~gm) else 1.0,
        "max_bregman_shift": float(np.max(breg_hi_max[~gm])) if np.any(~gm) else 0.0,
        "median_bregman_shift": float(np.median(breg_hi_max[~gm])) if np.any(~gm) else 0.0,
        "eff_rank_P": diag.get("eff_rank_P"),
        "eff_rank_Q": diag.get("eff_rank_Q"),
        "top_k_energy_P": diag.get("top_k_energy_P", {}),
        "status": "certified_coupled_polytope" if math.isfinite(L_poly) else "polytope_fallback_to_intersect",
        "eval_ms": 1000.0 * (time.perf_counter() - t0),
    }


def coupled_lower_result_to_json_record(res: Dict[str, Any]) -> Dict[str, Any]:
    """Copy a certificate result with non-finite polytope bounds represented by JSON null."""
    record = res.copy()
    for key in ("L_poly", "L_poly_vertex_max"):
        if key in record:
            record[key] = finite_or_none(record[key])
    return record


# ---------------------------------------------------------------------------
# 4. Proposition 5 — Constrained Operational Policy Builders & Certification
# ---------------------------------------------------------------------------

def _project_row_onto_cap_simplex(pi_row: np.ndarray, ub: np.ndarray) -> np.ndarray:
    """Project onto the capped simplex with bisection and cap-safe rounding."""
    if math.fsum(ub) < 1.0:
        raise ValueError("The coordinate caps do not admit a probability row.")
    if np.all(pi_row >= 0.0) and np.all(pi_row <= ub) and math.fsum(pi_row) == 1.0:
        return pi_row.copy()
    # Keep even the smallest positive exit when the row must shed rounding excess.
    lb = np.where((pi_row > 0.0) & (ub > 0.0), np.minimum(ub, np.nextafter(0.0, 1.0)), 0.0)
    lo_m = float(np.min(pi_row - ub)) - 1.0
    hi_m = float(np.max(pi_row)) + 1.0
    for _ in range(70):
        mid = 0.5 * (lo_m + hi_m)
        if math.fsum(np.clip(pi_row - mid, lb, ub)) > 1.0:
            lo_m = mid
        else:
            hi_m = mid
    p = np.minimum(np.maximum(pi_row - hi_m, lb), ub)
    for j in np.argsort(ub - p)[::-1]:
        residual = 1.0 - math.fsum(p)
        if residual <= 0.0:
            break
        if p[j] < ub[j]:
            p[j] = min(ub[j], p[j] + residual)
    return p


def build_constrained_operational_policies(
    planner: KrigingGreenSPQLPlanner,
    Pi_unconstrained: sp.csr_matrix,
    goal_mask: np.ndarray,
    s0: int,
) -> Dict[str, Dict[str, Any]]:
    """Constructs realistic constrained operational policies `pi in Pi_ops` strictly from
    empirical/nominal planner quantities (ZERO oracle information):
      1. `expedite_cap_1p5` caps each routing probability at 1.5 times its nominal value.
      2. `expedite_cap_2p0` uses the same relative expediting cap with multiplier 2.0.
      3. `blocked_corridor_curfew` considers rows with degree >= 4 and closes the eligible
         link with the highest nominal destination cost while preserving reachability to `G`.
      4. `conservative_blend_0p35` uses the conservative mixing rule `0.65 * Pi_SPQL + 0.35 * P_hat`.
    """
    gm = np.asarray(goal_mask, dtype=bool)
    ext = np.flatnonzero(~gm)
    n_ext = len(ext)
    N = planner.N
    P_nom_ext = planner.trans_cert.P_hat_kg_full_csr[ext].tocsr()
    P_nom_ext.sort_indices()
    Pi_u = Pi_unconstrained.tocsr(copy=True)
    Pi_u.sum_duplicates()
    Pi_u.sort_indices()

    indptr = P_nom_ext.indptr.copy()
    indices = P_nom_ext.indices.copy()

    # Align Pi_u onto P_nom_ext support once
    pi_u_aligned = np.zeros_like(P_nom_ext.data)
    for r in range(n_ext):
        st, en = indptr[r], indptr[r + 1]
        cols_p = indices[st:en]
        c_u = Pi_u.indices[Pi_u.indptr[r]:Pi_u.indptr[r + 1]]
        d_u = Pi_u.data[Pi_u.indptr[r]:Pi_u.indptr[r + 1]]
        if len(c_u) > 0:
            locs = np.searchsorted(cols_p, c_u)
            valid = (locs < len(cols_p)) & (cols_p[np.minimum(locs, len(cols_p) - 1)] == c_u)
            pi_u_aligned[st + locs[valid]] = d_u[valid]
        rs = float(np.sum(pi_u_aligned[st:en]))
        if rs > 0.0:
            pi_u_aligned[st:en] /= rs
        else:
            p_r = P_nom_ext.data[st:en]
            pi_u_aligned[st:en] = p_r / max(float(np.sum(p_r)), 1e-300)

    # Normalize nominal rows cleanly
    p_nom_norm = P_nom_ext.data.copy()
    for r in range(n_ext):
        st, en = indptr[r], indptr[r + 1]
        p_nom_norm[st:en] /= max(float(np.sum(p_nom_norm[st:en])), 1e-300)

    policies: Dict[str, Dict[str, Any]] = {}

    # Classes 1 & 2: Relative routing-probability caps (kappa = 1.5, 2.0)
    for key, kappa in (("expedite_cap_1p5", 1.5), ("expedite_cap_2p0", 2.0)):
        dat = np.zeros_like(pi_u_aligned)
        n_bind = 0
        max_ratio_uncon = 1.0
        for r in range(n_ext):
            st, en = indptr[r], indptr[r + 1]
            p_r = p_nom_norm[st:en]
            pi0 = pi_u_aligned[st:en]
            # Round the cap inward. Since kappa >= 1, p_r itself is feasible
            # even when the predecessor of ub_raw is zero.
            ub_raw = np.minimum((float(kappa) - 1e-11) * p_r, float(kappa) * p_r)
            ub = np.where(p_r > 0.0, np.maximum(p_r, np.nextafter(ub_raw, 0.0)), 0.0)
            pos_p = p_r > 0.0
            if np.any(pos_p):
                max_ratio_uncon = max(max_ratio_uncon, float(np.max(pi0[pos_p] / p_r[pos_p])))
            if np.any(pi0 > ub):
                n_bind += 1
                dat[st:en] = _project_row_onto_cap_simplex(pi0, ub)
            elif abs(math.fsum(pi0) - 1.0) > 0.0:
                dat[st:en] = _project_row_onto_cap_simplex(pi0, ub)
            else:
                dat[st:en] = pi0
        Pi_cap = sp.csr_matrix((dat, indices.copy(), indptr.copy()), shape=(n_ext, N))
        policies[key] = {
            "label": f"Expediting-Cap ({kappa:.1f}x nominal)",
            "Pi_ext_csr": Pi_cap,
            "binding_rows": int(n_bind),
            "binding_frac": float(n_bind / max(1, n_ext)),
            "constraint_param": float(kappa),
            "max_unconstrained_ratio": float(max_ratio_uncon),
        }

    # Class 3: Blocked-Corridor / Curfew Link Closure (zeroes highest-cost non-goal neighbor safely!)
    q_hat_nom = planner.cost_cert.q_hat_kg if planner.cost_cert is not None else planner.q_lo
    full_indptr = np.zeros(N + 1, dtype=Pi_u.indptr.dtype)
    full_indptr[ext + 1] = np.diff(Pi_u.indptr)
    np.cumsum(full_indptr, out=full_indptr)
    pi_u_full = sp.csr_matrix((Pi_u.data, Pi_u.indices, full_indptr), shape=(N, N))
    positive_support = pi_u_full > 0.0
    pi_u_reaches_goal = backward_reachable_mask(positive_support, gm)
    min_hops = dijkstra(
        positive_support.T.tocsr(), directed=True, unweighted=True,
        indices=np.flatnonzero(gm), min_only=True,
    )

    dat_blk = Pi_u.data.copy()
    n_blk = 0
    for r, state in enumerate(ext):
        if indptr[r + 1] - indptr[r] < 4 or not pi_u_reaches_goal[state]:
            continue
        st, en = Pi_u.indptr[r:r + 2]
        cols_r = Pi_u.indices[st:en]
        row = Pi_u.data[st:en]
        positive = row > 0.0
        shortest = positive & (min_hops[cols_r] == min_hops[state] - 1.0)
        eligible = positive & (cols_r != state) & ~gm[cols_r]
        if np.count_nonzero(shortest) == 1:
            eligible &= ~shortest
        candidates = np.flatnonzero(eligible)
        if candidates.size:
            cut = candidates[np.argmax(q_hat_nom[cols_r[candidates]])]
            rem = row.copy()
            rem[cut] = 0.0
            if np.any((rem > 0.0) & (cols_r != state)):
                dat_blk[st:en] = rem / math.fsum(rem)
                n_blk += 1
    Pi_blk_full = sp.csr_matrix((dat_blk, Pi_u.indices, full_indptr), shape=(N, N))
    pi_blk_reaches_goal = backward_reachable_mask(Pi_blk_full, gm)
    if not np.all(pi_blk_reaches_goal[pi_u_reaches_goal]):
        # Restore the baseline if the batch did not preserve reachability,
        # including from s0 whenever the unconstrained policy reaches G there.
        Pi_blk_full = pi_u_full
        n_blk = 0
    Pi_blk = Pi_blk_full[ext].tocsr()
    Pi_blk.eliminate_zeros()
    policies["blocked_corridor_curfew"] = {
        "label": "Blocked-Corridor Curfew",
        "Pi_ext_csr": Pi_blk,
        "binding_rows": int(n_blk),
        "binding_frac": float(n_blk / max(1, n_ext)),
        "constraint_param": 1.0,
    }

    # Class 4: Conservative Operational Blend (0.65 * Pi_SPQL + 0.35 * P_hat)
    beta_blend = 0.35
    dat_mix = (1.0 - beta_blend) * pi_u_aligned + beta_blend * p_nom_norm
    for r in range(n_ext):
        st, en = indptr[r], indptr[r + 1]
        dat_mix[st:en] /= max(float(np.sum(dat_mix[st:en])), 1e-300)
    Pi_mix = sp.csr_matrix((dat_mix, indices.copy(), indptr.copy()), shape=(n_ext, N))
    policies["conservative_blend_0p35"] = {
        "label": "Conservative Operational Blend (beta=0.35)",
        "Pi_ext_csr": Pi_mix,
        "binding_rows": int(n_ext),
        "binding_frac": 1.0,
        "constraint_param": float(beta_blend),
    }

    return policies


def _oracle_json_value(value: float) -> Any:
    return None if math.isnan(value) else sanitize_for_json(float(value))


def certify_constrained_policies_prop5(
    env: UnknownDiscreteKLEnv,
    planner: KrigingGreenSPQLPlanner,
    Pi_unconstrained: sp.csr_matrix,
    goal_mask: np.ndarray,
    s0: int,
    phi_goal: float = 0.0,
) -> Dict[str, Any]:
    """Evaluates Proposition 5 across all constrained policy classes with 100% zero-slack oracle checks."""
    policies = build_constrained_operational_policies(planner, Pi_unconstrained, goal_mask, s0)
    v_lo, v_hi = certify_true_optimal_value_interval(env, goal_mask, phi_goal, s0)
    v_star = finite_or_none(0.5 * float(v_lo) + 0.5 * float(v_hi))

    results: Dict[str, Any] = {}
    pass_count = 0
    violations = 0
    undecided = 0

    for p_key, p_spec in policies.items():
        passes_before = pass_count
        Pi_c = p_spec["Pi_ext_csr"]
        t0 = time.perf_counter()
        u_best, info = evaluate_global_coupled_policy_upper_bound(
            planner.tabular_table,
            planner.cost_cert,
            planner.trans_cert,
            Pi_c,
            goal_mask,
            phi_goal,
            s0,
            planner.lam,
            outward_higham_certify=True,
        )
        eval_ms = 1000.0 * (time.perf_counter() - t0)
        j_lo, j_hi = certify_true_policy_value_interval(env, Pi_c, goal_mask, phi_goal, s0)
        properness_verified = math.isfinite(j_lo) and math.isfinite(j_hi) and (j_lo <= j_hi)
        j_mid = 0.5 * float(j_lo) + 0.5 * float(j_hi) if properness_verified else None

        u_glob = float(info.get("U_global", float("inf")))
        u_srow = float(info.get("U_struct_row", float("inf")))
        u_tab = float(info.get("U_tabular_row", float("inf")))

        pol_viols = 0
        pol_undec = 0
        if not properness_verified:
            pol_viols += 1
        else:
            for u_val in (u_glob, u_srow, u_tab):
                if (math.isfinite(u_val) and j_hi <= u_val) or u_val == math.inf:
                    pass_count += 1
                elif math.isnan(u_val) or u_val < j_lo:
                    pol_viols += 1
                else:
                    pol_undec += 1

            if v_hi <= j_lo:
                pass_count += 1
            elif j_hi < v_lo:
                pol_viols += 1
            else:
                pol_undec += 1
        violations += pol_viols
        undecided += pol_undec

        red_abs = (u_srow - u_glob) if (math.isfinite(u_srow) and math.isfinite(u_glob)) else None
        red_pct = (100.0 * (u_srow - u_glob) / u_srow) if (red_abs is not None and u_srow > 0.0) else None
        excess_srow = u_srow - j_mid if j_mid is not None and math.isfinite(u_srow) else None
        excess_glob = u_glob - j_mid if j_mid is not None and math.isfinite(u_glob) else None
        excess_red_pct = (
            100.0 * (excess_srow - excess_glob) / excess_srow
            if (excess_srow is not None and excess_glob is not None and excess_srow > 1e-12)
            else None
        )

        results[p_key] = {
            "label": p_spec["label"],
            "binding_rows": p_spec["binding_rows"],
            "binding_frac": p_spec["binding_frac"],
            "V_star": v_star,
            "J_true": j_mid,
            "J_suboptimality_vs_uncon_Vstar": j_mid - v_star if j_mid is not None and v_star is not None else None,
            "properness_verified": properness_verified,
            "U_best": finite_or_none(u_best),
            "U_global": finite_or_none(u_glob),
            "U_struct_row": finite_or_none(u_srow),
            "U_tabular_row": finite_or_none(u_tab),
            "U_tabular_is_inf": u_tab == math.inf,
            "U_reduction_vs_struct_row_abs": red_abs,
            "U_reduction_vs_struct_row_pct": red_pct,
            "overestimation_reduction_pct": excess_red_pct,
            "eval_ms": float(eval_ms),
            "zero_slack_violations": int(pol_viols),
            "undecided_checks": int(pol_undec),
            "record": {
                "s0": int(s0),
                "policy_class": p_key,
                "policy_sha256": _canonical_policy_sha256(Pi_c),
                "binding_row_fraction": p_spec["binding_frac"],
                "V_interval": [_oracle_json_value(v_lo), _oracle_json_value(v_hi)],
                "J_true": j_mid,
                "J_interval": [_oracle_json_value(j_lo), _oracle_json_value(j_hi)],
                "tabular_is_inf": u_tab == math.inf,
                "U_tabular_row": _oracle_json_value(u_tab),
                "U_struct_row": _oracle_json_value(u_srow),
                "U_global": _oracle_json_value(u_glob),
                "U_gain_vs_struct_row": red_pct,
                "overestimation_reduction": excess_red_pct,
                "oracle_pass_count": pass_count - passes_before,
                "zero_slack_violations": pol_viols,
                "undecided_checks": pol_undec,
            },
        }

    return {
        "policies": results,
        "oracle_pass_count": int(pass_count),
        "zero_slack_violations": int(violations),
        "undecided_checks": int(undecided),
    }


# ---------------------------------------------------------------------------
# 5. Low-Effective-Dimension Global-Drift U-Corridor SSP (p_theta = 3 exact)
# ---------------------------------------------------------------------------

_UCORRIDOR_TRANS_KERNEL = "rbf"
_UCORRIDOR_TRANS_LENGTHSCALE = 0.42
_UCORRIDOR_EPS_LOGIT_INF = 0.002


def build_global_drift_ucorridor_ssp(seed: int = 9000, nx: int = 24, ny: int = 24) -> Tuple[UnknownDiscreteKLEnv, sp.csr_matrix, Dict[Tuple[int, int], int]]:
    """Constructs a clean 2D U-corridor / barrier SSP with exact 3D parametric transition drift
    (`p_theta = 3`): one spatial drift landmark with two displacement coefficients
    and uniform self-loop stickiness.
    """
    rng = np.random.default_rng(int(seed))
    wall = np.zeros((nx, ny), dtype=bool)
    wall[: int(0.79 * nx), (ny // 2 - 1):(ny // 2 + 1)] = True
    valid = np.argwhere(~wall)
    N = len(valid)
    idx_map = {(int(i), int(j)): k for k, (i, j) in enumerate(valid)}
    coords = valid.astype(float) / float(nx - 1)
    rows: List[int] = []
    cols: List[int] = []
    for k, (i, j) in enumerate(valid):
        rows.append(k)
        cols.append(k)
        for di, dj in ((-1, 0), (1, 0), (0, -1), (0, 1)):
            nb = (int(i) + di, int(j) + dj)
            if nb in idx_map:
                rows.append(k)
                cols.append(idx_map[nb])
    sup = sp.csr_matrix((np.ones(len(rows), dtype=float), (rows, cols)), shape=(N, N))
    sup.sort_indices()
    drift_basis = build_spatial_kriging_basis(
        coords, n_landmarks=1, kernel_kind=_UCORRIDOR_TRANS_KERNEL,
        lengthscale=_UCORRIDOR_TRANS_LENGTHSCALE, c0_sq=0.25,
    )
    edges = build_transition_edge_features(
        sup, coords, drift_basis.Psi, h_med=compute_support_reference_step(coords, sup),
    )

    # Seeded modest prevailing congestion drift + stickiness
    theta_true = np.array([
        float(rng.choice([-1.0, 1.0]) * rng.uniform(0.20, 0.32)),
        float(rng.uniform(-0.22, 0.22)),
        float(rng.uniform(0.10, 0.25)),
    ])
    r_ids = edges.row_ids
    logits = edges.base_logits + edges.Phi_edges @ theta_true
    starts = sup.indptr[:-1]
    lmax = np.maximum.reduceat(logits, starts)
    ex = np.exp(logits - lmax[r_ids])
    probs = ex / np.add.reduceat(ex, starts)[r_ids]
    P_true = sp.csr_matrix((probs, sup.indices.copy(), sup.indptr.copy()), shape=(N, N))

    phase = float(rng.uniform(0.0, math.pi))
    q_true = 0.26 + 0.04 * np.sin(math.pi * coords[:, 0] + phase) * np.cos(math.pi * coords[:, 1])
    env = UnknownDiscreteKLEnv(
        name=f"global_drift_ucorridor_seed{seed}",
        n_states=N,
        coords=coords,
        P_true=P_true,
        q_true=q_true,
        q_min=0.05,
        q_max=0.60,
        lam=1.0,
        cost_noise_std=0.05,
    )
    return env, sup, idx_map


def sample_ucorridor_detour_tasks(idx_map: Dict[Tuple[int, int], int], N: int, n_tasks: int = 4) -> List[Tuple[int, np.ndarray]]:
    """Returns canonical U-turn cross-barrier OD pairs forcing opposite-direction legs."""
    specs = [
        ((2, 3), (1, 4, 18, 21)),
        ((4, 5), (2, 5, 19, 22)),
        ((2, 20), (1, 4, 3, 6)),
        ((6, 4), (3, 6, 18, 21)),
    ]
    tasks = []
    for (si, sj), (gi0, gi1, gj0, gj1) in specs[:n_tasks]:
        s0 = idx_map[(si, sj)]
        gm = np.zeros(N, dtype=bool)
        for i in range(gi0, gi1):
            for j in range(gj0, gj1):
                if (i, j) in idx_map:
                    gm[idx_map[(i, j)]] = True
        tasks.append((s0, gm))
    return tasks


# ---------------------------------------------------------------------------
# 6. Worker Evaluation Functions & Benchmark Suite Orchestrator
# ---------------------------------------------------------------------------

def _eval_ucorridor_seed(args: Tuple[int, int, int]) -> Dict[str, Any]:
    enforce_single_thread_env()
    seed, n_tasks, total_steps = args
    t0 = time.perf_counter()
    env, sup, idx_map = build_global_drift_ucorridor_ssp(seed=seed)
    split = collect_chronological_split_passive(env, total_steps=total_steps, prefix_frac=0.50, episode_len=80, seed=seed + 400)
    pl = KrigingGreenSPQLPlanner(
        split.full_dataset,
        regime="regime_b2_track2a",
        coords=env.coords,
        known_support_csr=sup,
        delta=0.05,
        n_cost_basis=16,
        B_q=0.50,
        n_drift_landmarks=1,
        n_self_landmarks=0,
        B_theta=1.0,
        trans_kernel_kind=_UCORRIDOR_TRANS_KERNEL,
        trans_lengthscale=_UCORRIDOR_TRANS_LENGTHSCALE,
        eps_logit_inf=_UCORRIDOR_EPS_LOGIT_INF,
    )
    diag = compute_whitened_transition_diagnostics(pl)
    tasks = sample_ucorridor_detour_tasks(idx_map, env.n_states, n_tasks=n_tasks)
    records = []
    passes = 0
    viols = 0
    undec = 0
    for q_idx, (s0, gm) in enumerate(tasks):
        v_lo, v_hi = certify_true_optimal_value_interval(env, gm, 0.0, s0)
        v_mid = 0.5 * (v_lo + v_hi)
        res = certify_subspace_polytope_lower_bound(pl, s0, gm, k_subspace=3, cached_diag=diag)
        # Oracle ceiling with true P and certified q_lo (measures exact transition lower-bound gap!)
        L_trueP_qlo, _ = solve_multistep_optimistic_lower_bound(sup, env.P_true, env.P_true, pl.q_lo, pl.q_min, pl.lam, gm, s0)
        # Zero-slack oracle verification for L_base, L_intersect, L_poly, L_coupled
        prev_passes, prev_viols, prev_undec = passes, viols, undec
        for lbl in ("L_base", "L_intersect", "L_poly", "L_coupled"):
            val = res.get(lbl)
            if val is None:
                continue
            if val <= v_lo:
                passes += 1
            elif val > v_hi:
                viols += 1
            else:
                undec += 1
        res_json = coupled_lower_result_to_json_record(res)
        trans_gap_base = max(1e-12, L_trueP_qlo - res["L_base"])
        trans_gap_closed_pct = 100.0 * (res["L_coupled"] - res["L_base"]) / trans_gap_base if L_trueP_qlo > res["L_base"] + 1e-9 else 0.0
        records.append({
            "seed": seed,
            "query_idx": q_idx,
            "oracle_pass_count": passes - prev_passes,
            "zero_slack_violations": viols - prev_viols,
            "undecided_checks": undec - prev_undec,
            "V_star": float(v_mid),
            "L_base": float(res["L_base"]),
            "L_intersect": float(res["L_intersect"]),
            "L_poly": res_json["L_poly"],
            "L_coupled": float(res["L_coupled"]),
            "L_trueP_qlo_ceiling": float(L_trueP_qlo),
            "gain_coupled_vs_base": float(res["gain_coupled_vs_base"]),
            "trans_gap_closed_pct": float(trans_gap_closed_pct),
            "total_gap_closed_pct": float(100.0 * (res["L_coupled"] - res["L_base"]) / max(1e-12, v_mid - res["L_base"])),
            "all_full_alpha": bool(res["all_full_alpha"]),
            "max_bregman_shift": float(res["max_bregman_shift"]),
            "eval_ms": float(res["eval_ms"]),
        })
    return {
        "seed": seed,
        "n_states": int(env.n_states),
        "p_theta": int(pl.trans_cert.p_total),
        "eff_rank_P": diag["eff_rank_P"],
        "eff_rank_Q": diag.get("eff_rank_Q"),
        "top_k_energy_P": diag["top_k_energy_P"],
        "R_ell": float(pl.trans_cert.ellipsoid_radius_R),
        "records": records,
        "post_seal_structural_witnesses": post_seal_structural_witnesses(env, pl),
        "oracle_pass_count": passes,
        "zero_slack_violations": viols,
        "undecided_checks": undec,
        "wall_s": time.perf_counter() - t0,
    }


def _eval_rkhs_domain_seed(args: Tuple[str, int, int, int, bool]) -> Dict[str, Any]:
    enforce_single_thread_env()
    domain, seed, n_tasks, total_steps, run_prop5 = args
    t0 = time.perf_counter()
    if domain == "fulfillment":
        spec = build_multi_hub_fulfillment_ssp(seed=seed, small_smoke=False)
        env = spec.env
        tasks = sample_fulfillment_od_tasks(spec, n_tasks=n_tasks, seed=seed + 800, goal_radius_nodes=4)
    elif domain == "cave3d":
        env = build_curved_3d_cave_env(seed=seed)
        tasks = sample_unseen_goal_tasks(env, n_tasks=n_tasks, seed=seed + 800)
    else:
        raise ValueError(f"Unknown domain {domain}")

    sup_true = (env.P_true > 0).astype(float).tocsr()
    sup_true.sort_indices()
    split = collect_chronological_split_passive(env, total_steps=total_steps, prefix_frac=0.50, episode_len=90, seed=seed + 400)
    pl = KrigingGreenSPQLPlanner(
        split.full_dataset, regime="regime_b2_track2a", coords=env.coords, known_support_csr=sup_true, delta=0.05
    )
    diag = compute_whitened_transition_diagnostics(pl)

    lower_records = []
    prop5_records = []
    passes = 0
    viols = 0
    undec = 0

    for q_idx, (s0, gm) in enumerate(tasks):
        v_lo, v_hi = certify_true_optimal_value_interval(env, gm, 0.0, s0)
        v_mid = 0.5 * (v_lo + v_hi)

        # Frontier 1A: Pairwise row bounds, k=2 polytope and cost/transition gap attribution.
        res_lo = certify_subspace_polytope_lower_bound(pl, s0, gm, k_subspace=2, cached_diag=diag)
        L_trueP_qlo, _ = solve_multistep_optimistic_lower_bound(sup_true, env.P_true, env.P_true, pl.q_lo, pl.q_min, pl.lam, gm, s0)
        L_qtrue_uncP, _ = solve_multistep_optimistic_lower_bound(
            pl.lower_support_csr, pl.lower_P_lo_csr, pl.lower_P_hi_csr, env.q_true, pl.q_min, pl.lam, gm, s0,
            obs_row_kl_table=pl.kg_row_table, obs_support_csr=pl.kg_row_table.P_hat_csr, rho_unobs_hi=np.zeros(pl.N),
        )
        prev_passes, prev_viols, prev_undec = passes, viols, undec
        for lbl in ("L_base", "L_intersect", "L_poly", "L_coupled"):
            val = res_lo.get(lbl)
            if val is None:
                continue
            if val <= v_lo:
                passes += 1
            elif val > v_hi:
                viols += 1
            else:
                undec += 1

        res_lo_json = coupled_lower_result_to_json_record(res_lo)
        lower_records.append({
            "domain": domain,
            "seed": seed,
            "query_idx": q_idx,
            "oracle_pass_count": passes - prev_passes,
            "zero_slack_violations": viols - prev_viols,
            "undecided_checks": undec - prev_undec,
            "V_star": float(v_mid),
            "L_direct": float(res_lo["L_direct"]),
            "L_row": float(res_lo["L_row"]),
            "L_base": float(res_lo["L_base"]),
            "L_intersect": float(res_lo["L_intersect"]),
            "L_poly": res_lo_json["L_poly"],
            "L_coupled": float(res_lo["L_coupled"]),
            "gain_intersect_vs_base": float(res_lo["gain_intersect_vs_base"]),
            "gain_coupled_vs_base": float(res_lo["gain_coupled_vs_base"]),
            "L_trueP_qlo_cost_only_gap": float(v_mid - L_trueP_qlo),
            "L_qtrue_uncP_trans_only_gap": float(v_mid - L_qtrue_uncP),
            "alpha_mean": float(res_lo["alpha_mean"]),
            "max_bregman_shift": float(res_lo["max_bregman_shift"]),
            "eval_ms": float(res_lo["eval_ms"]),
        })

        # Frontier 2: Proposition 5 Constrained-Policy Certification
        if run_prop5:
            res_pq = pl.solve_coarse_spql_policy(s0, gm, include_row_kl_lower=True, polish_rounds=0)
            p5 = certify_constrained_policies_prop5(env, pl, res_pq["Pi_ext_csr"], gm, s0, phi_goal=0.0)
            passes += p5["oracle_pass_count"]
            viols += p5["zero_slack_violations"]
            undec += p5["undecided_checks"]
            prop5_records.append({
                "domain": domain,
                "seed": seed,
                "query_idx": q_idx,
                "V_star": float(v_mid),
                "unconstrained_U_global": finite_or_none(res_pq.get("U_global", res_pq["U"])),
                "unconstrained_U_struct_row": finite_or_none(res_pq.get("U_struct_row")),
                "policies": p5["policies"],
            })

    return {
        "domain": domain,
        "seed": seed,
        "n_states": int(env.n_states),
        "p_theta": int(pl.trans_cert.p_total),
        "eff_rank_P": diag["eff_rank_P"],
        "eff_rank_Q": diag["eff_rank_Q"],
        "top_k_energy_P": diag["top_k_energy_P"],
        "R_ell": float(pl.trans_cert.ellipsoid_radius_R),
        "lower_records": lower_records,
        "prop5_records": prop5_records,
        "post_seal_structural_witnesses": post_seal_structural_witnesses(env, pl),
        "oracle_pass_count": passes,
        "zero_slack_violations": viols,
        "undecided_checks": undec,
        "wall_s": time.perf_counter() - t0,
    }


def _aggregate_prop5(records: List[Dict[str, Any]]) -> Dict[str, Any]:
    if not records:
        return {}
    keys = list(records[0]["policies"].keys())
    out: Dict[str, Any] = {}
    for pk in keys:
        rows = [r["policies"][pk] for r in records]
        u_globs = [r["U_global"] for r in rows if r["U_global"] is not None]
        u_srows = [r["U_struct_row"] for r in rows if r["U_struct_row"] is not None]
        u_tabs = [r["U_tabular_row"] for r in rows if r["U_tabular_row"] is not None]
        v_stars = [r["V_star"] for r in rows if r["V_star"] is not None]
        js = [r["J_true"] for r in rows if r["J_true"] is not None]
        reds_pct = [r["U_reduction_vs_struct_row_pct"] for r in rows if r["U_reduction_vs_struct_row_pct"] is not None]
        ov_reds = [r["overestimation_reduction_pct"] for r in rows if r["overestimation_reduction_pct"] is not None]
        out[pk] = {
            "label": rows[0]["label"],
            "n_queries": len(rows),
            "records": [
                {"domain": r["domain"], "seed": r["seed"], "query_idx": r["query_idx"], **r["policies"][pk]["record"]}
                for r in records
            ],
            "mean_binding_frac": float(np.mean([r["binding_frac"] for r in rows])),
            "mean_V_star": float(np.mean(v_stars)) if v_stars else None,
            "mean_J_true": float(np.mean(js)) if js else None,
            "mean_U_global": float(np.mean(u_globs)) if u_globs else None,
            "mean_U_struct_row": float(np.mean(u_srows)) if u_srows else None,
            "mean_U_tabular_finite": float(np.mean(u_tabs)) if u_tabs else None,
            "tabular_inf_count": int(sum(1 for r in rows if r["U_tabular_is_inf"])),
            "tabular_inf_rate": float(np.mean([1.0 if r["U_tabular_is_inf"] else 0.0 for r in rows])),
            "mean_U_reduction_vs_struct_row_pct": float(np.mean(reds_pct)) if reds_pct else None,
            "mean_overestimation_reduction_pct": float(np.mean(ov_reds)) if ov_reds else None,
            "mean_eval_ms": float(np.mean([r["eval_ms"] for r in rows])),
            "zero_slack_violations": int(sum(r["zero_slack_violations"] for r in rows)),
        }
    return out


def _render_report_markdown(summary: Dict[str, Any]) -> str:
    lines = [
        "# Frontiers 1A & 2: Non-Rectangular Lower Certification, Asymmetry, & Proposition 5 Constrained-Policy Report",
        "",
        f"- Mode: `{summary['mode']}` | Wall clock: `{_fmt(summary['wall_clock_s'], 2, suffix='s')}`",
        f"- Zero-slack oracle checks: **`{summary['oracle_pass_count']}` passed, `{summary['zero_slack_violations']}` violations, `{summary['undecided_checks']}` undecided**",
        f"- Oracle and structural witness gate: **{'PASS' if summary['all_zero_slack_and_witnesses_verified'] else 'FAIL'}**",
        "",
        "| Domain | Seed | Cost witness | Transition witness |",
        "| :--- | ---: | :--- | :--- |",
    ]
    for seed_run in summary["structural_witnesses"]:
        witnesses = seed_run["post_seal_structural_witnesses"]
        statuses = [
            "unavailable" if witness is None else "PASS" if witness.get("passed") else "FAIL"
            for witness in (witnesses["cost_contract"], witnesses["transition_contract"])
        ]
        lines.append(f"| {seed_run['domain']} | {seed_run['seed']} | {statuses[0]} | {statuses[1]} |")
    lines.extend([
        "",
        "## Part A — Frontier 1A: Non-Rectangular Lower Bound (`L_base -> L_intersect -> L_coupled`) & Spectral Asymmetry",
        "",
        "`L_intersect = max(L_base, L_box_cap_kg_kl, L_box_cap_tab_kl)`. Separate solves certify the "
        "Box-and-KG-Row-KL and Box-and-Tabular-Row-KL bounds. Their maximum with the baseline "
        "uses the existing joint confidence event without extra `delta`.",
        "",
        "At each mixed-`alpha` vertex, optimizing the two terms of the sum-of-logarithms Bellman operator "
        "independently gives the safe lower relaxation `T_relaxed <= T_shared`. With `q_eff >= q_0 > 0`, "
        "a Hölder-based subsolution correction certifies `L_cert(v) <= G_alpha(v)` "
        "without assuming a Banach sup-norm contraction.",
        "",
        "On the evaluated high-dimensional RKHS instances, small projected subspaces capture only a small fraction "
        "of the whitened transition feature energy. The large certified orthogonal remainder limits the tightness "
        "of the polytope relaxation. Fixed-policy upper evaluation uses a single occupancy-weighted parameter "
        "direction. Once the occupancy vector and certificate factors are available, the parameter-space "
        "support-function computation costs `O(p^2)`.",
        "",
        "| Regime | `p_theta` | `d_eff(P)` | Top-3 Energy | Queries | Mean `V*` | Mean `L_base` | Mean `L_intersect` | Mean `L_coupled` | Gain vs `L_base` | Trans-Gap Closed |",
        "| :--- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |",
    ])
    uc = summary["frontier_1a"]["ucorridor_lowdim"]
    lines.append(
        f"| `U-Corridor (Low-Dim Drift)` | {uc['p_theta']} | {_fmt(uc['mean_eff_rank_P'], 2)} | 100.0% | "
        f"{uc['n_queries']} | {_fmt(uc['mean_V_star'], 3)} | {_fmt(uc['mean_L_base'], 3)} | "
        f"{_fmt(uc['mean_L_intersect'], 3)} | **{_fmt(uc['mean_L_coupled'], 3)}** | "
        f"**{uc['mean_gain_coupled_vs_base']:+.3f}** | **{_fmt(uc['mean_trans_gap_closed_pct'], 1, suffix='%')}** |"
    )
    for dom_k, dom_lbl in (("fulfillment", "Six-Hub Fulfillment (RKHS)"), ("cave3d", "3D Multi-Chamber (RKHS)")):
        d = summary["frontier_1a"].get(dom_k)
        if not d:
            continue
        lines.append(
            f"| `{dom_lbl}` | {d['p_theta']} | {_fmt(d['mean_eff_rank_P'], 2)} | "
            f"{_fmt(100.0 * d['mean_top3_energy_P'], 1, suffix='%')} | {d['n_queries']} | "
            f"{_fmt(d['mean_V_star'], 3)} | {_fmt(d['mean_L_base'], 3)} | "
            f"{_fmt(d['mean_L_intersect'], 3)} | **{_fmt(d['mean_L_coupled'], 3)}** | "
            f"{d['mean_gain_coupled_vs_base']:+.4f} | — (high `d_eff`) |"
        )

    lines.extend([
        "",
        "## Part B — Frontier 2: Proposition 5 Constrained Operational Policy Certification (`pi in Pi_ops`)",
        "",
        "The expediting cap `pi_ij <= kappa * P_hat_ij` limits each routing probability to 1.5 or 2 times "
        "its nominal value. The conservative mixing rule gives the nominal policy weight 0.35 and the SPQL "
        "policy weight 0.65. The Tabular `+inf` column reports the observed frequency on the evaluated instances.",
        "",
    ])
    for dom_k, dom_lbl in (("fulfillment", "Six-Hub Fulfillment"), ("cave3d", "3D Multi-Chamber")):
        p5 = summary["frontier_2_prop5"].get(dom_k)
        if not p5:
            continue
        lines.extend([
            f"### {dom_lbl}",
            "",
            "| Constrained Policy Class | Binding Rows | Mean `J_true` | Tabular `+inf` | Mean `U_struct_row` | Mean `U_global` | `U` Gain vs Struct-Row | Overest. Reduction | Viols |",
            "| :--- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |",
        ])
        for pk, pv in p5.items():
            lines.append(
                f"| `{pv['label']}` | {_fmt(100.0 * pv['mean_binding_frac'], 1, suffix='%')} | "
                f"{_fmt(pv['mean_J_true'], 3)} | {pv['tabular_inf_count']}/{pv['n_queries']} | "
                f"{_fmt(pv['mean_U_struct_row'], 3)} | **{_fmt(pv['mean_U_global'], 3)}** | "
                f"**{_fmt(pv['mean_U_reduction_vs_struct_row_pct'], 2, suffix='%')}** | "
                f"**{_fmt(pv['mean_overestimation_reduction_pct'], 1, suffix='%')}** | {pv['zero_slack_violations']} |"
            )
        lines.append("")
    return "\n".join(lines)


def _spectral_seed_records(runs: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    return [
        {
            "seed": int(run["seed"]),
            "p_theta": int(run["p_theta"]),
            "effective_rank_d_eff": run["eff_rank_P"],
            "effective_rank_d_eff_P": run["eff_rank_P"],
            "effective_rank_d_eff_Q": run.get("eff_rank_Q"),
            "top3_energy_fraction": run["top_k_energy_P"]["3"],
            "top_k_energy_P": {str(k): run["top_k_energy_P"].get(str(k)) for k in (1, 2, 3, 4)},
        }
        for run in runs
    ]


def run_exp_coupled_lower_and_prop5(
    smoke: bool = True,
    max_workers: int = 4,
    output_dir: Optional[Path] = None,
) -> Dict[str, Any]:
    t_all = time.perf_counter()
    if smoke:
        uc_jobs = [(9000, 2, 12000)]
        rkhs_jobs = [
            ("fulfillment", 7000, 4, 240000, True),
            ("cave3d", 5000, 2, 460000, True),
        ]
    else:
        uc_jobs = [(9000 + s, 4, 15000) for s in range(4)]
        rkhs_jobs = [
            ("fulfillment", int(sd), 8, 240000, True) for sd in FULFILLMENT_DEFAULT_SEEDS
        ] + [
            ("cave3d", int(sd), 8, 460000, True) for sd in (5000, 5001)
        ]

    n_workers = max(1, min(int(max_workers), len(uc_jobs) + len(rkhs_jobs)))
    if n_workers == 1:
        uc_res = [_eval_ucorridor_seed(j) for j in uc_jobs]
        rkhs_res = [_eval_rkhs_domain_seed(j) for j in rkhs_jobs]
    else:
        with ProcessPoolExecutor(max_workers=n_workers) as ex:
            fut_uc = [ex.submit(_eval_ucorridor_seed, j) for j in uc_jobs]
            fut_rk = [ex.submit(_eval_rkhs_domain_seed, j) for j in rkhs_jobs]
            uc_res = [f.result() for f in fut_uc]
            rkhs_res = [f.result() for f in fut_rk]

    uc_recs = [r for s in uc_res for r in s["records"]]
    uc_ranks_q = [s["eff_rank_Q"] for s in uc_res if s["eff_rank_Q"] is not None]
    uc_agg = {
        "seeds": [s["seed"] for s in uc_res],
        "per_seed_records": _spectral_seed_records(uc_res),
        "p_theta": int(uc_res[0]["p_theta"]),
        "mean_eff_rank_P": float(np.mean([s["eff_rank_P"] for s in uc_res])),
        "mean_eff_rank_Q": float(np.mean(uc_ranks_q)) if uc_ranks_q else None,
        "mean_R_ell": float(np.mean([s["R_ell"] for s in uc_res])),
        "n_queries": len(uc_recs),
        "mean_V_star": float(np.mean([r["V_star"] for r in uc_recs])),
        "mean_L_base": float(np.mean([r["L_base"] for r in uc_recs])),
        "mean_L_intersect": float(np.mean([r["L_intersect"] for r in uc_recs])),
        "mean_L_poly": float(np.mean([r["L_poly"] for r in uc_recs if r["L_poly"] is not None])),
        "mean_L_coupled": float(np.mean([r["L_coupled"] for r in uc_recs])),
        "mean_L_trueP_qlo_ceiling": float(np.mean([r["L_trueP_qlo_ceiling"] for r in uc_recs])),
        "mean_gain_coupled_vs_base": float(np.mean([r["gain_coupled_vs_base"] for r in uc_recs])),
        "mean_trans_gap_closed_pct": float(np.mean([r["trans_gap_closed_pct"] for r in uc_recs])),
        "mean_total_gap_closed_pct": float(np.mean([r["total_gap_closed_pct"] for r in uc_recs])),
        "all_full_alpha_rate": float(np.mean([1.0 if r["all_full_alpha"] else 0.0 for r in uc_recs])),
        "records": uc_recs,
    }

    rkhs_f1a: Dict[str, Any] = {}
    rkhs_p5: Dict[str, Any] = {}
    for dom in ("fulfillment", "cave3d"):
        sub = [s for s in rkhs_res if s["domain"] == dom]
        if not sub:
            continue
        l_recs = [r for s in sub for r in s["lower_records"]]
        p_recs = [r for s in sub for r in s["prop5_records"]]
        rkhs_f1a[dom] = {
            "seeds": [s["seed"] for s in sub],
            "per_seed_records": _spectral_seed_records(sub),
            "p_theta": int(sub[0]["p_theta"]),
            "mean_eff_rank_P": float(np.mean([s["eff_rank_P"] for s in sub])),
            "mean_eff_rank_Q": float(np.mean([s["eff_rank_Q"] for s in sub if s["eff_rank_Q"] is not None])),
            "mean_top3_energy_P": float(np.mean([s["top_k_energy_P"]["3"] for s in sub])),
            "mean_R_ell": float(np.mean([s["R_ell"] for s in sub])),
            "n_queries": len(l_recs),
            "mean_V_star": float(np.mean([r["V_star"] for r in l_recs])),
            "mean_L_direct": float(np.mean([r["L_direct"] for r in l_recs])),
            "mean_L_row": float(np.mean([r["L_row"] for r in l_recs])),
            "mean_L_base": float(np.mean([r["L_base"] for r in l_recs])),
            "mean_L_intersect": float(np.mean([r["L_intersect"] for r in l_recs])),
            "mean_L_coupled": float(np.mean([r["L_coupled"] for r in l_recs])),
            "mean_gain_intersect_vs_base": float(np.mean([r["gain_intersect_vs_base"] for r in l_recs])),
            "mean_gain_coupled_vs_base": float(np.mean([r["gain_coupled_vs_base"] for r in l_recs])),
            "mean_cost_only_gap": float(np.mean([r["L_trueP_qlo_cost_only_gap"] for r in l_recs])),
            "mean_trans_only_gap": float(np.mean([r["L_qtrue_uncP_trans_only_gap"] for r in l_recs])),
            "records": l_recs,
        }
        rkhs_p5[dom] = _aggregate_prop5(p_recs)

    total_passes = int(sum(s["oracle_pass_count"] for s in uc_res) + sum(s["oracle_pass_count"] for s in rkhs_res))
    total_viols = int(sum(s["zero_slack_violations"] for s in uc_res) + sum(s["zero_slack_violations"] for s in rkhs_res))
    total_undec = int(sum(s["undecided_checks"] for s in uc_res) + sum(s["undecided_checks"] for s in rkhs_res))

    structural_witnesses = [
        {
            "domain": run.get("domain", "ucorridor"),
            "seed": run["seed"],
            "post_seal_structural_witnesses": run["post_seal_structural_witnesses"],
        }
        for run in uc_res + rkhs_res
    ]
    all_witnesses_passed = all(
        (run["post_seal_structural_witnesses"].get(contract) or {}).get("passed") is True
        for run in structural_witnesses
        for contract in ("cost_contract", "transition_contract")
    )
    all_zero_slack_verified = total_viols == 0 and total_undec == 0

    summary = {
        "experiment": "or_r1_coupled_lower_and_prop5",
        "source_sha256": sha256_file(Path(__file__).resolve()),
        "software_versions": {
            "python": platform.python_version(),
            "numpy": np.__version__,
            "scipy": scipy.__version__,
            "mpmath": mpmath.__version__,
        },
        "mode": "smoke" if smoke else "full",
        "wall_clock_s": float(time.perf_counter() - t_all),
        "oracle_pass_count": total_passes,
        "zero_slack_violations": total_viols,
        "undecided_checks": total_undec,
        "all_zero_slack_verified": all_zero_slack_verified,
        "all_witnesses_passed": all_witnesses_passed,
        "all_zero_slack_and_witnesses_verified": all_zero_slack_verified and all_witnesses_passed,
        "structural_witnesses": structural_witnesses,
        "frozen_boundary_audit": verify_frozen_packages_untouched(),
        "frontier_1a": {
            "ucorridor_lowdim": uc_agg,
            **rkhs_f1a,
        },
        "frontier_2_prop5": rkhs_p5,
    }

    if output_dir is not None:
        out_dir = Path(output_dir).resolve()
        out_dir.mkdir(parents=True, exist_ok=True)
        j_path = out_dir / "coupled_lower_and_prop5_summary.json"
        m_path = out_dir / "coupled_lower_and_prop5_report.md"
        write_strict_json(j_path, sanitize_for_json(summary))
        write_text_atomic(m_path, _render_report_markdown(summary))
        manifest = {
            "files": {
                j_path.name: sha256_file(j_path),
                m_path.name: sha256_file(m_path),
            }
        }
        write_strict_json(out_dir / "sha256_manifest.json", manifest)

    return summary


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(
        description="Frontiers 1A & 2: Non-Rectangular Coupled Lower Certification & Proposition 5 Constrained Policies."
    )
    mode_grp = parser.add_mutually_exclusive_group()
    mode_grp.add_argument("--smoke", action="store_true", help="Fast smoke verification (<45s).")
    mode_grp.add_argument("--full", action="store_true", help="Full multi-seed benchmark (U-corridor + Fulfillment + 3D).")
    parser.add_argument("--out-dir", "--output-dir", dest="out_dir", type=str, default=None, help="Output directory.")
    parser.add_argument("--workers", "--max-workers", dest="workers", type=int, default=4, help="Max worker processes.")
    args = parser.parse_args(argv)

    smoke = True if (args.smoke or not args.full) else False
    out_dir = (
        Path(args.out_dir)
        if args.out_dir is not None
        else ROOT / ".tmp" / f"or_r1_coupled_lower_prop5_{'smoke' if smoke else 'full'}"
    )
    summary = run_exp_coupled_lower_and_prop5(smoke=smoke, max_workers=int(args.workers), output_dir=out_dir)
    print(
        f"[COUPLED-LOWER-PROP5] mode={summary['mode']} passes={summary['oracle_pass_count']} "
        f"violations={summary['zero_slack_violations']} undecided={summary['undecided_checks']} "
        f"elapsed={_fmt(summary['wall_clock_s'], 2, suffix='s')} out={out_dir}",
        flush=True,
    )
    return 0 if summary["all_zero_slack_and_witnesses_verified"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
