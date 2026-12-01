"""Boundary cases for the floating-point row confidence certificates."""

import math
from fractions import Fraction

import mpmath as mp
import numpy as np
import pytest
from scipy.sparse import csr_matrix

from learned_portal_phase3.row_confidence_study.row_kl_certificates import (
    RowKLConfidenceTable,
    _log_enclosure,
    _vectorized_box_row_kl_step_costs,
    build_row_kl_confidence_table,
    compute_continuous_kt_cost_bounds,
    evaluate_row_kl_policy_upper_bound,
    solve_single_row_kl_worst_case_dual,
)
from learned_portal_phase3.spql_core import EmpiricalTrajectoryDataset


@pytest.mark.parametrize("visits", [100, 1_000_000])
def test_continuous_kt_encloses_exact_symmetric_endpoints(visits):
    data = EmpiricalTrajectoryDataset(
        1, visits, np.array([visits]), csr_matrix([[visits]]), np.array([0.625 * visits]),
        0.125, 1.125, 1.0,
    )
    delta = 0.025
    lower, upper = compute_continuous_kt_cost_bounds(data, delta)
    with mp.workdps(85):
        half = mp.mpf(visits) / 2
        product = (mp.beta(half + 0.5, half + 0.5) * delta / mp.pi) ** (1 / half)
        half_width = mp.sqrt(mp.mpf("0.25") - product)
        assert 0.125 < lower[0] <= mp.mpf("0.625") - half_width
        assert mp.mpf("0.625") + half_width <= upper[0] < 1.125


@pytest.mark.parametrize("certify", [False, True])
def test_zero_cp_floor_uses_kl_dual(certify):
    p_hat = csr_matrix([[0.5, 0.5], [0.5, 0.5]])
    floors = p_hat.copy()
    floors.data[:] = [0., 0.1, 0.2, 0.2]
    pi = csr_matrix([[1., 0.], [1., 0.]])
    radii = np.full(2, 0.1)
    result = _vectorized_box_row_kl_step_costs(
        p_hat, floors, pi, radii, np.zeros(2), 1., outward_round=certify,
    )
    # The first row has no finite CP-only bound, but its KL ball is bounded.
    for row in range(2):
        single, _ = solve_single_row_kl_worst_case_dual(
            pi.getrow(row).toarray().ravel(), p_hat.getrow(row).data, radii[row],
            floors.getrow(row).data, outward_round=certify,
        )
        assert math.log(2.) <= result[row] < math.inf
        assert result[row] == pytest.approx(single, abs=1e-11)


@pytest.mark.parametrize("certify", [False, True])
def test_proper_policy_with_singular_rounded_system_returns_infinite_bound(certify):
    goal_mass = 2.0 ** -54
    pi = csr_matrix([
        [0.5 - goal_mass, 0.5, goal_mass],
        [0.5, 0.5 - goal_mass, goal_mass],
    ])
    assert all(sum(map(Fraction.from_float, pi.getrow(i).data)) == 1 for i in range(2))
    data = EmpiricalTrajectoryDataset(
        3, 60, np.array([30, 30, 0]), csr_matrix([[10, 10, 10], [10, 10, 10], [0, 0, 0]]),
        np.array([30., 30., 0.]), 0.1, 2., 1.,
    )
    table = build_row_kl_confidence_table(data, max_degree_bound=3)
    upper, _ = evaluate_row_kl_policy_upper_bound(
        table, pi, np.array([False, False, True]), 0., 0, 1., outward_higham_certify=certify,
    )
    assert upper == math.inf


def test_hybrid_table_encloses_exact_mixture_and_spends_cp_tail_outwards():
    # Uneven counts, including a one-observation edge, make both spending
    # level and the from-counts representation relevant.
    counts = np.array([[1, 2, 28], [42, 257, 1001], [1, 0, 0]])
    visits = counts.sum(axis=1)
    ds = EmpiricalTrajectoryDataset(3, int(visits.sum()), visits, csr_matrix(counts),
                                    0.625*visits, 0.125, 1.125, 1.)
    table = build_row_kl_confidence_table(ds, max_degree_bound=3, intersect_clopper_pearson=True)
    with mp.workdps(80):
        spend = mp.mpf(0.05) / 4
        for i, row in enumerate(counts):
            m = int(visits[i])
            log_ratio = mp.loggamma(m+1.5) - mp.loggamma(1.5)
            edge = sum(mp.loggamma(int(k)+0.5) - mp.loggamma(0.5)
                       - int(k)*mp.log(mp.mpf(int(k))/m) for k in row if k)
            expected = (mp.log(3/spend) + log_ratio - edge)/m
            assert expected <= table.kl_radii_hi[i] < expected + mp.mpf("1e-10")
            alpha = spend / (9*m*(m+1))
            for j in np.flatnonzero(row):
                floor = table.P_lo_csr[i, j]
                k = int(row[j])
                tail = mp.betainc(k, m-k+1, 0, mp.mpf(float(floor)), regularized=True)
                assert 0 < tail <= alpha
                assert tail / alpha > 0.999999


def test_binary32_rows_use_binary64_enclosures_and_policy_evaluation():
    # The stored inputs are dyadic and sum to one even in real arithmetic.
    probs = np.array([13/256, 243/256], dtype=np.float32)
    lower, upper = _log_enclosure(probs)
    with mp.workdps(70):
        for j, x in enumerate(probs):
            assert lower[j] <= mp.log(float(x)) <= upper[j]
    policy = csr_matrix([[0., 1., 0.]])
    goal = np.array([False, True, True])
    results = []
    for dtype in (np.float32, np.float64):
        p = csr_matrix((probs.astype(dtype), ([0, 0], [1, 2])), shape=(3, 3))
        table = RowKLConfidenceTable(
            3, 0.05, 0.5, 2, False, True, p, p.copy(), np.array([32, 0, 0]),
            np.ones(3, dtype=dtype), np.ones(3, dtype=dtype),
            np.zeros(3, dtype=dtype), np.ones(3, dtype=dtype), 0.,
        )
        val, _ = evaluate_row_kl_policy_upper_bound(table, policy, goal, 0., 0, 1., True)
        results.append(val)
    assert results[0] == results[1]
    with mp.workdps(70):
        assert results[0] >= 1 - mp.log(mp.mpf(13)/256)
