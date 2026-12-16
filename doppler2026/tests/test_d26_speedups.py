"""The 2026-12-08 speed-ups leave results unchanged.

- numpy delivery (``onset.te.engine._capacity_constrained_delivery_numpy``)
  matches the original loop, under both sharing rules;
- ``damage.benign_loss_bound`` is never below the real benign loss;
- the benign-aware oracle (baseline reuse and pruning) picks the same link as
  trying every link with the original loop.
"""

import math
import random
from dataclasses import replace

import networkx as nx
import pytest

from doppler2026.damage import benign_baseline, benign_loss_bound, evaluate_damage
from doppler2026.model import AttackConfig, DamageConfig, RoutingConfig
from doppler2026.recon.oracle import (
    BENIGN_MECHANISM,
    benign_oracle_plan,
    make_plan,
    rank_links,
)
from doppler2026.synthetic import SyntheticConfig, generate
from doppler2026.traffic import benign_demand
from onset.te.engine import (
    _capacity_constrained_delivery,
    _capacity_constrained_delivery_numpy,
)


@pytest.mark.parametrize("sharing", ["proportional", "max_min"])
def test_numpy_delivery_matches_the_original_loop(sharing):
    rng = random.Random(7)
    for trial in range(15):
        graph = nx.gnm_random_graph(10, 24, seed=trial).to_directed()
        for edge in graph.edges:
            graph.edges[edge]["capacity"] = rng.uniform(1, 10)
        flows = [((0,), 1.0)]  # a flow with no links is delivered in full
        for _ in range(60):
            s, d = rng.sample(list(graph.nodes), 2)
            if nx.has_path(graph, s, d):
                flows.append((tuple(nx.shortest_path(graph, s, d)), rng.uniform(0, 4)))
        old, old_loads = _capacity_constrained_delivery(graph, flows, sharing)
        new, new_loads = _capacity_constrained_delivery_numpy(graph, flows, sharing)
        assert new == pytest.approx(old, rel=1e-9, abs=1e-9)
        assert new_loads.keys() == old_loads.keys()
        for edge, load in old_loads.items():
            assert new_loads[edge] == pytest.approx(load, rel=1e-9, abs=1e-9)


def test_delivery_setting_is_validated():
    with pytest.raises(ValueError, match="delivery"):
        DamageConfig(delivery="fortran")


def _setup(budget):
    topology = generate(SyntheticConfig(name="ten", nodes=10, mean_degree=3.0))
    routing = RoutingConfig()
    benign = benign_demand(topology, 0.4, routing, 0)
    return topology, routing, benign, AttackConfig(budget=budget, n_pairs=4)


@pytest.mark.parametrize("sharing", ["proportional", "max_min"])
@pytest.mark.parametrize("budget", [5.0, 40.0])
def test_oracle_choice_and_bound_unchanged_by_speedups(sharing, budget):
    topology, routing, benign, attack = _setup(budget)
    damage = DamageConfig(sharing=sharing)
    original = replace(damage, delivery="python")
    baseline = benign_baseline(topology, benign, routing, damage)
    best, best_value = None, -math.inf
    for candidate in rank_links(topology, attack, routing):
        plan = make_plan(
            candidate.pairs,
            attack.budget,
            mechanism=BENIGN_MECHANISM,
            topology_id="t",
            target=candidate.link,
        )
        loss = evaluate_damage(topology, benign, plan, routing, original).benign_loss
        assert benign_loss_bound(topology, plan, routing, damage, baseline) >= loss
        if loss > best_value + damage.zero_tolerance:
            best, best_value = candidate.link, loss
    chosen = benign_oracle_plan(topology, benign, attack, routing, damage)
    assert chosen.target == best
