"""The study helpers (``studies/common.py``) and the 10-PoP baseline's setup."""

from dataclasses import replace

import pytest

from doppler2026.controller import ControllerConfig, DefenderConfig, run
from doppler2026.studies.common import (
    comparison_row,
    layout_averages,
    layout_summary,
)
from doppler2026.synthetic import SyntheticConfig, ensure, generate, write
from doppler2026.topology import load_topology
from doppler2026.variants import overlap_objective
from doppler2026.variants.no_link_loss import defender_config


def _epoch(epoch, links, added=0, removed=0, loss=None):
    row = {
        "epoch": epoch,
        "links": links,
        "transition_added": added,
        "transition_removed": removed,
        "current_mlu": 0.5 + epoch / 10,
        "current_max_stretch": 1.0 + epoch,
    }
    if loss is not None:
        row["stale_benign_loss"] = loss
    return row


def test_layout_summary_counts_moves_links_and_damage():
    rows = [
        _epoch(0, 20),
        _epoch(1, 20, removed=2),
        _epoch(2, 18, added=1, loss=0.1),
        _epoch(3, 19, loss=0.3),
    ]
    summary = layout_summary("n", "doppler", rows)
    assert summary["start_links"] == 20 and summary["end_links"] == 19
    assert summary["lowest_links"] == 18 and summary["links_lost"] == 1
    assert summary["moves"] == 2 and summary["last_move"] == 2
    assert summary["added"] == 1 and summary["removed"] == 2
    assert summary["first_stale_loss"] == 0.1
    assert summary["last_stale_loss"] == summary["max_stale_loss"] == 0.3
    assert summary["max_mlu"] == pytest.approx(0.8)


def test_layout_summary_handles_a_run_without_attacks_or_moves():
    summary = layout_summary("n", "static", [_epoch(0, 20)])
    assert summary["moves"] == 0 and summary["last_move"] is None
    assert summary["max_stale_loss"] is None


def test_layout_averages_are_per_mode_and_skip_missing_values():
    rows = [
        layout_summary("a", "doppler", [_epoch(0, 20), _epoch(1, 18, loss=0.2)]),
        layout_summary("b", "doppler", [_epoch(0, 20), _epoch(1, 20)]),
        layout_summary("a", "static", [_epoch(0, 20)]),
    ]
    averages = {row["mode"]: row for row in layout_averages(rows)}
    assert averages["doppler"]["layouts"] == 2
    assert averages["doppler"]["end_links"] == 19
    assert averages["doppler"]["max_stale_loss"] == pytest.approx(0.2)
    assert "last_move" not in averages["doppler"]
    assert averages["static"]["layouts"] == 1


def test_stored_base_network_matches_its_generator_settings():
    config = SyntheticConfig()
    path = ensure(config)  # refuses a stored file that differs
    graph = load_topology(config.name, gml_dir=path.parent)
    assert path.name == "synthetic10.gml"
    assert graph.number_of_nodes() == 10 and graph.number_of_edges() == 20


def test_comparison_row_reads_csv_values():
    rows = [
        {
            "links": "20",
            "stale_benign_loss": "",
            "stale_transferability": "",
            "transition_added": "0",
            "transition_removed": "1",
            "benign_loss_no_attack": "",
            "transition_worst_benign_loss": "0.5",
            "transition_always_connected": "False",
            "current_mlu": "0.5",
            "current_max_stretch": "1.0",
        },
        {
            "links": "19",
            "stale_benign_loss": "0.1",
            "stale_transferability": "inf",
            "transition_added": "0",
            "transition_removed": "0",
            "benign_loss_no_attack": "0.0",
            "transition_worst_benign_loss": "0.0",
            "transition_always_connected": "True",
            "current_mlu": "0.6",
            "current_max_stretch": "2.0",
        },
    ]
    row = comparison_row("n", "x", rows)
    assert row["end_links"] == 19 and row["moves"] == 1
    assert row["mean_stale_loss"] == pytest.approx(0.1)
    assert row["median_stale_tau"] == float("inf")
    assert row["max_transition_loss"] == 0.5
    assert row["disconnecting_transitions"] == 1


def test_no_link_loss_changes_only_the_link_count_setting():
    variant, current = defender_config(), DefenderConfig()
    assert variant.candidates.keep_link_count
    assert not current.candidates.keep_link_count
    assert replace(variant.candidates, keep_link_count=False) == current.candidates
    assert replace(variant, candidates=current.candidates) == current


def test_no_link_loss_never_lowers_the_link_count(tmp_path):
    write(generate(SyntheticConfig(name="six", nodes=6, mean_degree=3.0)), tmp_path)
    result = run(
        ControllerConfig(
            network="six",
            topology_dir=str(tmp_path),
            epochs=4,
            defender=defender_config(),
        )
    )
    assert {row["links"] for row in result.epochs} == {9}
    assert all(c["links"] >= 9 for c in result.candidates)


def test_overlap_variant_changes_only_its_two_candidate_settings():
    variant, current = overlap_objective.defender_config(), DefenderConfig()
    assert variant.candidates.objective == "min_overlap"
    assert variant.candidates.candidate_set == "expanded"
    assert overlap_objective.MODE == "churn"
    assert (
        replace(
            variant.candidates,
            objective=current.candidates.objective,
            candidate_set=current.candidates.candidate_set,
        )
        == current.candidates
    )


def test_original_networks_load_from_the_topology_zoo_folder():
    from doppler2026.studies.common import _config

    config = _config("ANS", 3, "static")
    assert config.network == "ANS" and config.topology_dir is None
    synthetic = _config(SyntheticConfig(), 3, "doppler")
    assert synthetic.topology_dir == "doppler2026/topologies"
