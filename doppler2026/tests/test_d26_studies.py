"""The study helpers (``studies/common.py``) and the 10-PoP baseline's setup."""

from dataclasses import replace

import networkx as nx
import pytest

from doppler2026.controller import ControllerConfig, DefenderConfig, run
from doppler2026.studies.common import (
    comparison_row,
    layout_averages,
    layout_summary,
)
from doppler2026.synthetic import SyntheticConfig, ensure, generate, write
from doppler2026.topology import load_topology
from doppler2026.variants import no_link_loss, one_spare, overlap_objective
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


def test_one_spare_gives_every_pop_one_extra_transponder():
    from doppler2026 import candidates as cand
    from doppler2026.topology import load_topology

    variant = one_spare.defender_config()
    graph = load_topology("synthetic10", gml_dir=ensure(SyntheticConfig()).parent)
    txp = cand.transponders(graph, variant.candidates)
    assert all(txp[v] == graph.degree(v) + 1 for v in graph)
    combined = no_link_loss.defender_config(variant)
    assert combined.candidates.keep_link_count
    assert combined.candidates.spare_transponders == 1


def test_compare_with_baseline_labels_each_mode_of_the_variant(tmp_path):
    import csv

    from doppler2026.results import write_csv
    from doppler2026.studies.common import compare_with_baseline

    def rows(network, mode):
        return [
            {
                "network": network,
                "mode": mode,
                "epoch": e,
                "links": 5,
                "transition_added": 0,
                "transition_removed": 0,
                "current_mlu": 0.5,
                "current_max_stretch": 1.0,
            }
            for e in range(3)
        ]

    baseline, variant = tmp_path / "baseline", tmp_path / "variant"
    baseline.mkdir()
    variant.mkdir()
    write_csv(
        baseline,
        "epochs.csv",
        rows("n", "static") + rows("n", "doppler") + rows("n", "churn"),
    )
    write_csv(variant, "epochs.csv", rows("n", "doppler")[:2] + rows("n", "churn")[:2])
    compare_with_baseline(variant, baseline, "x")
    with open(variant / "comparison.csv", newline="") as handle:
        labels = [row["mode"] for row in csv.DictReader(handle)]
    assert labels == [
        "static",
        "doppler_current",
        "churn_current",
        "doppler_x",
        "churn_x",
    ]


def test_run_summary_takes_static_from_the_baseline_when_missing(tmp_path):
    from doppler2026.figures.table_run_summary import summary_table
    from doppler2026.results import write_csv

    def rows(mode, links, loss):
        return [
            {
                "network": "ANS",
                "mode": mode,
                "epoch": e,
                "links": links[e],
                "transition_added": 0,
                "transition_removed": int(links[e + 1] < links[e]) if e < 3 else 0,
                "stale_benign_loss": "" if e < 2 else loss,
                "current_mlu": 0.5,
                "current_max_stretch": 1.0,
            }
            for e in range(4)
        ]

    baseline, variant = tmp_path / "b", tmp_path / "v"
    baseline.mkdir()
    variant.mkdir()
    write_csv(baseline, "epochs.csv", rows("static", [5, 5, 5, 5, 5], 0.02))
    write_csv(
        variant,
        "epochs.csv",
        rows("doppler", [5, 4, 3, 4, 4], 0.1) + rows("churn", [5, 5, 5, 5, 5], 0.3),
    )
    table = summary_table(variant, baseline)
    first = table.iloc[0]
    assert first["Static mean damage"] == "2.0%"
    assert first["Doppler links"] == "5 → 4 (lowest 3)"
    assert first["Doppler moves"] == "2"
    assert first["Churn links"] == "5 → 5"
    assert table.iloc[-1]["Network"] == "Average"


def test_stretch_slack_admits_short_detours_only():
    from doppler2026.filters import (
        OperationalConfig,
        operational_check,
        reference_lengths,
    )
    from doppler2026.model import RoutingConfig
    from doppler2026.variants import stretch_slack

    # Three PoPs on a line, 10 km apart; demand only between a and b.
    graph = nx.Graph()
    for name, lon in (("a", 0.0), ("b", 0.09), ("c", 0.18)):
        graph.add_node(name, Latitude=0.0, Longitude=lon)
    graph.add_edge("a", "b", capacity=100.0)
    graph.add_edge("b", "c", capacity=100.0)
    graph.add_edge("a", "c", capacity=100.0)
    demand = {("a", "b"): 1.0}
    routing = RoutingConfig()
    reference = reference_lengths(graph, demand, routing, "km")
    detour = graph.copy()
    detour.remove_edge("a", "b")  # a -> c -> b: about 30 km instead of 10
    strict = operational_check(detour, demand, reference, routing, OperationalConfig())
    assert strict.max_stretch == pytest.approx(3.0, rel=0.01)  # reported as a ratio
    tight = OperationalConfig(s_max=2.0)
    assert (
        "stretch"
        in operational_check(detour, demand, reference, routing, tight).reasons
    )
    loose = OperationalConfig(s_max=2.0, s_slack=15.0)
    assert (
        "stretch"
        not in operational_check(detour, demand, reference, routing, loose).reasons
    )
    variant = stretch_slack.defender_config(slack_km=250.0)
    assert variant.operational.s_slack == 250.0
    assert replace(variant.operational, s_slack=0.0) == DefenderConfig().operational


def test_history_holds_oracle_plans_while_traceroute_attacks(tmp_path):
    """D35: the defender's history and τ use the benign-aware oracle; the attack
    that runs each epoch is still the traceroute attacker's."""
    write(generate(SyntheticConfig(name="six", nodes=6, mean_degree=3.0)), tmp_path)
    result = run(ControllerConfig(network="six", topology_dir=str(tmp_path), epochs=3))
    security = [t for t in result.transferability if t["role"] == "security"]
    assert security
    assert {t["plan_mechanism"] for t in security} == {"oracle_benign"}
    assert {t["reference"] for t in security} == {"oracle_benign"}
    stale = [t for t in result.transferability if t["role"] == "stale_attack"]
    assert {t["plan_mechanism"] for t in stale} == {"traceroute"}


def test_layout_study_writes_each_run_as_it_finishes(tmp_path, monkeypatch):
    import csv
    import json
    import sys

    from doppler2026.studies import common

    original_new_run_dir = common.new_run_dir
    monkeypatch.setattr(
        common,
        "new_run_dir",
        lambda experiment, run_id=None: original_new_run_dir(
            experiment, run_id, root=tmp_path
        ),
    )
    monkeypatch.setattr(sys, "argv", ["study", "--run-id", "t", "--jobs", "2"])
    run_dir = common.run_layout_study("t", ("sprint", "ANS"), 2, ("static",), "t")
    status = json.loads((run_dir / "status.json").read_text())
    assert status["complete"] and status["runs"] == 2
    assert {r["run"] for r in status["finished"]} == {"sprint_static", "ANS_static"}

    def read(path):
        with open(path, newline="") as handle:
            return list(csv.DictReader(handle))

    per_run = read(run_dir / "runs/sprint_static/epochs.csv") + read(
        run_dir / "runs/ANS_static/epochs.csv"
    )
    assert read(run_dir / "epochs.csv") == per_run  # configured order, not finish order


def test_figures_read_a_study_that_is_still_running(tmp_path):
    import json

    from doppler2026.figures.common import read_run_csv
    from doppler2026.figures.table_run_summary import summary_table
    from doppler2026.results import write_csv
    from doppler2026.studies.common import run_progress

    def rows(network, mode, loss):
        return [
            {
                "network": network,
                "mode": mode,
                "epoch": e,
                "links": 5,
                "transition_added": 0,
                "transition_removed": 0,
                "stale_benign_loss": "" if e < 2 else loss,
                "current_mlu": 0.5,
                "current_max_stretch": 1.0,
            }
            for e in range(4)
        ]

    baseline, study = tmp_path / "b", tmp_path / "s"
    baseline.mkdir()
    write_csv(
        baseline, "epochs.csv", rows("ANS", "static", 0.02) + rows("CRL", "static", 0.1)
    )
    # ANS has finished in both modes, CRL only in churn; no combined files yet.
    for network, mode, loss in (
        ("ANS", "doppler", 0.04),
        ("ANS", "churn", 0.06),
        ("CRL", "churn", 0.2),
    ):
        folder = study / "runs" / f"{network}_{mode}"
        folder.mkdir(parents=True)
        write_csv(folder, "epochs.csv", rows(network, mode, loss))
    (study / "status.json").write_text(
        json.dumps({"runs": 4, "finished": [{}, {}, {}], "complete": False})
    )

    assert run_progress(study) == "partial: 3 of 4 runs finished"
    assert len(read_run_csv(study, "epochs.csv")) == 12
    table = summary_table(study, baseline).set_index("Network")
    assert table.loc["CRL", "Doppler mean damage"] == "(running)"
    assert table.loc["CRL", "Churn mean damage"] == "20.0%"
    # The average leaves CRL out: only ANS has every mode finished.
    assert table.loc["Average (1 finished)", "Doppler mean damage"] == "4.0%"
    assert table.loc["Average (1 finished)", "Static mean damage"] == "2.0%"

    write_csv(study, "epochs.csv", rows("ANS", "doppler", 0.04))
    assert run_progress(study) == ""  # complete: the combined file wins
    assert len(read_run_csv(study, "epochs.csv")) == 4


def test_exhaustive_link_sets_match_brute_force():
    from itertools import combinations

    from doppler2026.studies.exhaustive_candidates import State, link_sets

    original = nx.Graph([("a", "b"), ("b", "c"), ("c", "d"), ("d", "a")])
    links = (("a", "b"), ("a", "c"), ("a", "d"), ("b", "c"), ("b", "d"), ("c", "d"))
    txp = {"a": 3, "b": 2, "c": 3, "d": 2}
    current = {("a", "b"), ("b", "c"), ("c", "d"), ("a", "d")}
    for min_links, max_changes in ((0, None), (4, None), (0, 2), (4, 3)):
        state = State(original, {}, {}, None, {}, links, {}, txp, min_links)
        expected = {
            frozenset(s)
            for k in range(len(links) + 1)
            for s in combinations(links, k)
            if k >= min_links
            and all(sum(v in e for e in s) <= txp[v] for v in txp)
            and set(s) != current
            and (max_changes is None or len(set(s) ^ current) <= max_changes)
        }
        found = [frozenset(s) for s in link_sets(state, max_changes)]
        assert len(found) == len(set(found))  # no set listed twice
        assert set(found) == expected


def test_benign_disruption_measures_extra_distance_and_loss():
    from doppler2026.controller import DefenderConfig
    from doppler2026.routing import directed, route
    from doppler2026.studies.candidate_methods import benign_disruption, mean_lengths
    from doppler2026.topology import great_circle_km

    # a and c on the equator, about 222 km apart; b one degree north of the
    # midpoint, so a-b-c is longer than a-c.
    original = nx.Graph()
    for node, lat, lon in (("a", 0.0, 0.0), ("b", 1.0, 1.0), ("c", 0.0, 2.0)):
        original.add_node(node, Latitude=lat, Longitude=lon)
    original.add_edge("a", "b", capacity=10.0)
    original.add_edge("b", "c", capacity=10.0)
    original.add_edge("a", "c", capacity=10.0)
    detour = original.copy()
    detour.remove_edge("a", "c")
    detour.edges["a", "b"]["capacity"] = 1.0
    benign = {("a", "c"): 2.0, ("a", "b"): 2.0}
    defender = DefenderConfig()
    routing, damage = defender.routing, defender.damage
    base_routes = route(directed(original), benign, routing)
    reference = mean_lengths(original, base_routes)

    same = benign_disruption(
        original, base_routes, benign, reference, 0.8, routing, damage
    )
    assert same["extra_km"] == pytest.approx(0.0)
    assert same["longer_share"] == 0.0
    assert same["benign_loss"] == pytest.approx(0.0)

    routes = route(directed(detour), benign, routing)
    worse = benign_disruption(detour, routes, benign, reference, 0.8, routing, damage)
    # a-c (half the traffic) now goes the longer way a-b-c; a-b is unchanged.
    # Link a-b (capacity 1) carries 4: 3 of 4 units are dropped, and all
    # traffic crosses it.
    detour_km = (
        great_circle_km(original, "a", "b") + great_circle_km(original, "b", "c")
    ) - great_circle_km(original, "a", "c")
    assert worse["extra_km"] == pytest.approx(detour_km / 2)
    assert worse["longer_share"] == pytest.approx(0.5)
    assert worse["benign_loss"] == pytest.approx(0.75)
    assert worse["congested_share"] == pytest.approx(1.0)


def test_random_sign_pool_is_distinct_within_transponders():
    from doppler2026.recon.inferred import edge_key
    from doppler2026.studies.candidate_methods import (
        _pool_config,
        build_state,
        random_sign_pool,
    )

    state = build_state()  # synthetic10
    config = replace(_pool_config("oracle", 0), pool_size=5, time_limit=30.0)
    pool = random_sign_pool(state, state.local_links["oracle"], config)
    current = frozenset(edge_key(u, v) for u, v in state.original.edges)
    sets = [c.links for c in pool.candidates]
    assert len(sets) == 5 and len(set(sets)) == 5
    assert current not in sets
    for links in sets:
        assert len(links) >= state.min_links
        for v, cap in state.txp.items():
            assert sum(v in e for e in links) <= cap
    # A bucket: exactly k links changed.
    bucket = random_sign_pool(state, state.local_links["oracle"], config, changes=3)
    assert bucket.candidates
    assert {len(c.links ^ current) for c in bucket.candidates} == {3}
    # The random-sign limit: at most k links changed.
    capped = random_sign_pool(state, state.local_links["oracle"], config, max_changes=2)
    assert capped.candidates
    assert all(1 <= len(c.links ^ current) <= 2 for c in capped.candidates)


def test_random_draw_pool_is_distinct_feasible_and_bounded():
    from doppler2026.recon.inferred import edge_key
    from doppler2026.studies.candidate_methods import (
        _pool_config,
        build_state,
        random_draw_pool,
    )

    state = build_state()  # synthetic10
    config = replace(_pool_config("oracle", 0), pool_size=8, time_limit=30.0)
    pool = random_draw_pool(state, state.local_links["oracle"], config, 4)
    current = frozenset(edge_key(u, v) for u, v in state.original.edges)
    sets = [c.links for c in pool.candidates]
    assert len(sets) == 8 and len(set(sets)) == 8 and current not in sets
    for links in sets:
        assert 1 <= len(links ^ current) <= 4
        assert len(links) >= state.min_links
        for v, cap in state.txp.items():
            assert sum(v in e for e in links) <= cap
