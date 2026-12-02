"""Thorough Unit, Topology, Witness, CLI, and Zero-Slack Oracle Tests for
Workstream 4: Stochastic Sioux Falls Congestion-Routing SSP (`tests/test_or_r1_sioux.py`).
"""
from __future__ import annotations

import json
import math
from pathlib import Path
import time

import numpy as np
import pytest
from scipy.sparse.csgraph import connected_components

from learned_portal_phase3.or_r1_upgrades import exp9_sioux_falls_network as exp9
from learned_portal_phase3.or_r1_upgrades.exp9_sioux_falls_network import (
    DEFAULT_LOGGING_SEEDS,
    PLUGIN_CE,
    ROWKL_OPTION_A,
    SIOUX_FALLS_DIRECTED_LINKS,
    SIOUX_FALLS_NODE_COORDS,
    TABULAR_KNOWN,
    TABULAR_RADIUS,
    TRACK2A_KNOWN,
    TRACK2B_RADIUS,
    build_arg_parser,
    build_sioux_falls_congestion_ssp,
    format_exp9_markdown,
    get_sioux_falls_public_topology,
    main as exp9_cli_main,
    sample_sioux_falls_od_queries,
    verify_sioux_falls_ssp_contracts,
)
from learned_portal_phase3.or_supplementary.oracle_and_utils import (
    UNAVAILABLE,
    sha256_file,
    verify_frozen_packages_untouched,
)


def test_sioux_falls_public_topology_24_nodes_76_links_scc_and_symmetry():
    """Verify exact canonical 24-node, 76-link Sioux Falls topology, SCC, symmetry, and BPR weights."""
    topo = get_sioux_falls_public_topology()
    assert topo.n_nodes == 24
    assert topo.n_directed_links == 76
    assert topo.n_undirected_corridors == 38
    assert len(SIOUX_FALLS_NODE_COORDS) == 24
    assert len(SIOUX_FALLS_DIRECTED_LINKS) == 76

    assert topo.node_coords_lonlat.shape == (24, 2)
    assert topo.node_coords_norm.shape == (24, 2)
    assert float(np.min(topo.node_coords_norm)) >= 0.0
    assert float(np.max(topo.node_coords_norm)) <= 1.0

    adj = topo.adjacency_csr
    assert adj.shape == (24, 24)
    assert int(adj.nnz) == 76
    n_scc, _ = connected_components(adj, directed=True, connection="strong")
    assert n_scc == 1

    # Exact bidirectional symmetry across all 76 links (38 corridors)
    assert int((adj - adj.T).nnz) == 0
    np.testing.assert_allclose(topo.capacity_csr.toarray(), topo.capacity_csr.T.toarray(), rtol=0.0, atol=1e-12)
    np.testing.assert_allclose(
        topo.free_flow_time_csr.toarray(), topo.free_flow_time_csr.T.toarray(), rtol=0.0, atol=1e-12
    )
    np.testing.assert_allclose(topo.length_csr.toarray(), topo.length_csr.T.toarray(), rtol=0.0, atol=1e-12)

    # Canonical LeBlanc et al. (1975) / TransportationNetworks spot-checks
    out_deg = np.diff(adj.indptr)
    assert int(out_deg[0]) == 2    # Node 1 -> {2, 3}
    assert int(out_deg[9]) == 5    # Downtown Node 10 -> {9, 11, 15, 16, 17}
    assert int(out_deg[12]) == 2   # SW Node 13 -> {12, 24}
    assert float(topo.capacity_csr[0, 1]) == pytest.approx(25900.20064)
    assert float(topo.free_flow_time_csr[0, 1]) == pytest.approx(6.0)
    assert float(topo.capacity_csr[7, 8]) == pytest.approx(5050.193156)
    assert float(topo.free_flow_time_csr[7, 8]) == pytest.approx(10.0)
    assert float(np.max(topo.zone_hop_distances)) >= 5.0

    # BPR vulnerability: low-capacity bypass/downtown Node 8 > high-capacity Interstate Node 1
    assert float(topo.node_bpr_severity[7]) > float(topo.node_bpr_severity[0])


def test_lifted_sioux_falls_ssp_contracts_separator_witnesses_and_64_od_queries():
    """Verify N in [2400, 2800], exact 76-link quotient, |Gamma|/N << 1, honest witnesses, and 64 OD tasks."""
    spec = build_sioux_falls_congestion_ssp()
    env = spec.env

    assert 2400 <= env.n_states <= 2800
    assert env.coords.shape == (env.n_states, 3)
    assert float(np.min(env.coords)) >= 0.0
    assert float(np.max(env.coords)) <= 1.0
    assert float(np.min(env.q_true)) > env.q_min
    assert float(np.max(env.q_true)) < env.q_max

    row_sums = np.asarray(env.P_true.sum(axis=1)).ravel()
    np.testing.assert_allclose(row_sums, 1.0, rtol=0.0, atol=1e-13)

    # Non-corridor intersection grid centroids match canonical normalized Sioux Falls coordinates
    for u in range(24):
        z_mask = (spec.zone_ids == u) & (~spec.is_corridor_interior)
        assert int(np.sum(z_mask)) == spec.n_approach_lanes * spec.n_congestion_tiers
        np.testing.assert_allclose(
            np.mean(env.coords[z_mask, :2], axis=0),
            spec.topology.node_coords_norm[u],
            rtol=0.0,
            atol=1e-12,
        )

    contracts = verify_sioux_falls_ssp_contracts(spec)
    assert contracts["quotient_projection_exact_76_links"] is True
    assert contracts["missed_true_edges_in_radius"] == 0
    assert 0.005 < contracts["true_spectral_separator"]["separator_ratio"] < 0.03

    cw = contracts["ground_truth_cost_witness"]
    tw = contracts["ground_truth_transition_witness"]
    assert cw["passed"] is True
    assert 0.05 < cw["w_norm_hi"] <= cw["B_q"] == pytest.approx(0.50)
    assert cw["max_abs_residual_hi"] < 1e-4

    assert tw["passed"] is True
    assert 0.10 < tw["whitened_norm_hi"] <= tw["B_theta"] == pytest.approx(1.30)
    assert 0.0 < tw["max_abs_logit_residual_hi"] <= tw["eps_logit_inf"] == pytest.approx(0.028)

    # Verify full 4 seeds x 16 O-D cross-city query sampling (64 queries, all arterial_hops >= 3, finite V*)
    total_queries = 0
    for sd in DEFAULT_LOGGING_SEEDS:
        tasks, meta = sample_sioux_falls_od_queries(spec, n_queries=16, seed=sd + 800, min_zone_hops=3)
        assert len(tasks) == len(meta) == 16
        pair_set = {(m["origin_node_1based"], m["dest_node_1based"]) for m in meta}
        assert len(pair_set) == 16
        assert all(m["arterial_hops"] >= 3 for m in meta)
        total_queries += len(tasks)
    assert total_queries == 64

    tasks0, _ = sample_sioux_falls_od_queries(spec, n_queries=4, seed=DEFAULT_LOGGING_SEEDS[0] + 800)
    _, v_vec = env.true_desirability_and_value(tasks0[0][1], 0.0)
    assert np.all(np.isfinite(v_vec))


def test_exp9_cli_args_and_smoke_zero_slack_hierarchy(tmp_path: Path):
    """Verify CLI flags, < 45s smoke execution, 0 zero-slack oracle violations, and hierarchy ordering."""
    parser = build_arg_parser()
    args_full = parser.parse_args(["--full", "--workers", "8", "--seed-offset", "10", "--out-dir", str(tmp_path)])
    assert args_full.full is True and args_full.smoke is False
    assert args_full.workers == 8 and args_full.seed_offset == 10

    out_dir = tmp_path / "exp9_smoke"
    t0 = time.perf_counter()
    rc = exp9_cli_main(["--smoke", "--workers", "4", "--out-dir", str(out_dir)])
    elapsed = time.perf_counter() - t0
    assert rc == 0
    assert elapsed < 45.0

    manifest = json.loads((out_dir / "sha256_manifest.json").read_text(encoding="utf-8"))
    assert manifest["status"] == "PASS"
    assert manifest["zero_slack_violations"] == 0
    assert manifest["undecided_checks"] == 0
    assert manifest["all_witnesses_passed"] is True
    assert manifest["all_verified"] is True
    for fname, digest in manifest["generated_files_sha256"].items():
        assert sha256_file(out_dir / fname) == digest

    summary = json.loads((out_dir / "exp9_sioux_falls_network.json").read_text(encoding="utf-8"))
    assert summary["smoke"] is True
    assert summary["mode"] == "smoke"
    assert summary["total_queries"] == 4
    assert summary["zero_slack_violations"] == 0
    assert summary["undecided_checks"] == 0
    assert summary["all_witnesses_passed"] is True
    assert summary["all_verified"] is True
    assert summary["oracle_pass_count"] > 0
    assert 0.005 < summary["mean_empirical_separator_ratio"] < 0.04

    pm = summary["pooled_methods"]
    for m_key in (PLUGIN_CE, ROWKL_OPTION_A, TABULAR_KNOWN, TABULAR_RADIUS, TRACK2B_RADIUS, TRACK2A_KNOWN):
        assert m_key in pm

    for m_key in (TRACK2B_RADIUS, TRACK2A_KNOWN):
        assert pm[m_key]["cost_gof_fallback_seeds"] == 0
        assert pm[m_key]["trans_gof_fallback_seeds"] == 0
        assert pm[m_key]["post_seal_cost_witness_passed_seeds"] == 1
        assert pm[m_key]["post_seal_trans_witness_passed_seeds"] == 1
        for mode_key in ("coarse_spql", "full_res"):
            assert pm[m_key][mode_key]["zero_slack_violations"] == 0
            assert pm[m_key][mode_key]["undecided_checks"] == 0
            assert math.isfinite(float(pm[m_key][mode_key]["mean_W"]))

    ratios = summary["pooled_ratios"]
    assert 0.0 < ratios["kg_known_over_tabular_known_pq"] < 0.50
    assert 0.0 < ratios["kg_known_over_tabular_known_fs"] < 0.50
    assert 0.0 < ratios["kg_known_pq_over_rowkl_rdp"] < 0.50
    assert 0.0 < ratios["kg_radius_over_tabular_radius_pq"] < 1.0
    assert 0.0 < ratios["kg_radius_over_tabular_radius_fs"] < 1.0

    md_text = (out_dir / "exp9_sioux_falls_network.md").read_text(encoding="utf-8")
    assert md_text == format_exp9_markdown(summary)
    for expected_label in (
        "Plug-In CE",
        "Row-KL RDP (2-rd)",
        "Tabular-RDP (known)",
        "Tabular-RDP (radius)",
        "KG-Radius (50/50)",
        "KG-Known",
    ):
        assert expected_label in md_text

    # Confirm 0 frozen files touched
    frozen = verify_frozen_packages_untouched()
    assert frozen["option_b_confirmation_source_count"] == 11


def test_exp9_unavailable_witness_fails_gate_without_losing_available_metrics(tmp_path, monkeypatch):
    verified_task = {"W": 1.0, "oracle_pass_count": 1}
    mode = {"tasks": [verified_task]}
    methods = {
        PLUGIN_CE: {"offline_init_ms": 0.0, "tasks": []},
        ROWKL_OPTION_A: {"offline_init_ms": 0.0, "tasks": [verified_task]},
    }
    for method in (TABULAR_KNOWN, TABULAR_RADIUS, TRACK2B_RADIUS, TRACK2A_KNOWN):
        methods[method] = {
            "offline_init_ms": 0.0,
            "coarse_spql": mode,
            "full_res": mode,
            "cost_gof_fallback": False,
            "trans_gof_fallback": False,
        }
    verified_witnesses = {
        "cost_contract": {"passed": True, "w_norm_hi": 0.2, "B_q": 0.5},
        "transition_contract": {"passed": True, "n_checked_edges": 42},
    }
    methods[TRACK2A_KNOWN]["post_seal_witnesses"] = verified_witnesses
    methods[TRACK2B_RADIUS]["post_seal_witnesses"] = {
        **verified_witnesses, "transition_contract": {"status": UNAVAILABLE},
    }

    def evaluate_seed(job):
        return {
            "seed": job["seed"],
            "methods": methods,
            "empirical_separator": {"separator_ratio": 0.01, "gamma_size": 25},
        }

    monkeypatch.setattr(exp9, "_evaluate_sioux_logging_seed", evaluate_seed)
    assert exp9_cli_main(["--smoke", "--workers", "1", "--out-dir", str(tmp_path)]) == 1

    summary = json.loads((tmp_path / "exp9_sioux_falls_network.json").read_text(encoding="utf-8"))
    assert summary["zero_slack_violations"] == summary["undecided_checks"] == 0
    assert summary["all_witnesses_passed"] is False
    assert summary["all_verified"] is False
    witness = summary["witness_summary"][TRACK2B_RADIUS]
    assert witness["cost_passed_count"] == 1
    assert witness["max_cost_w_norm_hi"] == 0.2
    assert witness["trans_passed_count"] == 0
    assert witness["max_trans_whitened_norm_hi"] is None
    assert witness["mean_checked_edges"] is None
    assert "N/A" in (tmp_path / "exp9_sioux_falls_network.md").read_text(encoding="utf-8")

    manifest = json.loads((tmp_path / "sha256_manifest.json").read_text(encoding="utf-8"))
    assert manifest["status"] == "FAIL_OR_UNDECIDED"
    assert manifest["all_verified"] is False
