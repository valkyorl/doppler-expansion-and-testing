"""Study: every candidate of one epoch, not just the MILP's 50.

Question. Doppler's MILP returns at most K = 50 candidates per epoch (D3), drawn
by random change weights (D22). Is Doppler stuck because no candidate in the
whole candidate space is safe, or because the 50 it samples miss the safe ones?
And what does a candidate that passes τ_max look like?

Setup (decided by the user, 2026-12-09; first on ``synthetic10``, then on
bellCanada and CRL with at most 2 changes):

- One network (``--network``: ``synthetic10``, 10 PoPs and 20 links, by
  default; or a Topology Zoo network by name), epoch 1 of a Doppler run: the
  topology in force is the original G_0, and the history holds the plan
  learned at epoch 0 (Eq. 19, lag L = 2, D30). Benign demand, attack budget,
  and seeds as in the controller (history plan seed 0, fresh plans seed 2 =
  t + 1, I21).
- Candidate space of the ``one_spare`` + ``no_link_loss`` variants with the
  local link set (D23), one spare transponder at every PoP, at least 20
  active links. The local set is built around each defender's own history
  targets, as the controller does, so it differs by τ (on synthetic10: with
  traceroute τ, target 1-5, the MILP's link variables L are the 20 current
  links and 10 that may be added; with oracle τ, target 2-9, three more: 0-2,
  1-2, 2-4).
  The union of the two (the oracle's L, which contains the traceroute's) is
  listed: every subset within the transponder limits (Eq. 11) and the link
  count, the current topology excluded, and with ``--max-changes`` at most
  that many links changed. Each row records which τ's L it lies in
  (``in_<τ>_L``). A set is a candidate if the MILP's own constraints hold
  with those links fixed: benign flow routed at utilization <= U_max (Eq.
  12-16). These are exactly the topologies the MILP could return.
- Every candidate goes through the operational filter (§4.11), and every
  candidate, whether it passes or not, gets T(G') for each τ whose L it lies
  in: the traceroute attacker's τ (the current default, O3 option e) and the
  benign-aware oracle's τ (the ``oracle_history`` variant: old and fresh plan
  both the oracle's). (Run ``by-tau-L-2026-12-09`` computed both τ for every
  set.) T of a candidate the operational filter rejects answers whether
  a looser limit (stretch) would have let it through as safe; Doppler itself
  never computes it.
- Per candidate, besides T: the old and fresh plans' damage under both
  attackers (absolute damage), the real attacker's damage (the traceroute
  attack that runs on the candidate at epoch 2 is the plan learned at epoch 0,
  so it equals the traceroute old plan; after re-measuring it is the
  traceroute fresh plan), the size of the change, and whether it touches each
  history plan's target link.
- The real MILP pool of that epoch (50 candidates, ``controller.run`` for two
  epochs, once per τ) is run too, and the candidates it sampled are marked.

The listing replaces the MILP's sampling for this study only; Doppler itself is
unchanged.

    python -m doppler2026.studies.exhaustive_candidates [--network NAME]
        [--run-id ID] [--jobs N] [--limit N] [--max-changes N]

Runs of synthetic10: ``first-2026-12-09`` (no change limit, one L for both τ built from the
traceroute target only, T for operational passes only: its oracle columns
cover the wrong candidate space); ``by-tau-L-2026-12-09`` (each τ's own L, at
most 4 changes as the user chose, T for every candidate).

``--limit`` evaluates only the first N link sets (for timing). Output:
``data/results/doppler2026/studies/exhaustive_candidates_<network>/<run_id>/``
with ``candidates.csv``, ``reference.json``, and ``config.json``
(``docs/results_schema.md``).
"""

from __future__ import annotations

import argparse
import dataclasses
import json
import time
from concurrent.futures import ProcessPoolExecutor
from dataclasses import dataclass, replace

import highspy
import networkx as nx
import numpy as np

from .. import candidates as cand
from ..controller import ControllerConfig, DefenderConfig, run
from ..damage import evaluate_damage
from ..feasibility import feasible_links
from ..filters import operational_check, reference_lengths
from ..recon.inferred import edge_key
from ..results import new_run_dir, write_config, write_csv
from ..security import (
    attack_config,
    defender_history_plan,
    fresh_plans,
    history_entry,
    history_plan,
    security_check,
)
from ..synthetic import TOPOLOGY_DIR, SyntheticConfig, ensure
from ..topology import REPO_ROOT, load_topology
from ..topology import topology_id as compute_topology_id
from ..traffic import benign_demand
from ..variants import no_link_loss, one_spare, oracle_history

STUDY = "exhaustive_candidates"
"""Results go to ``studies/exhaustive_candidates_<network>/``."""
SYNTHETIC = SyntheticConfig()
"""``synthetic10``, the default network."""
EPOCH = 1
"""The epoch studied: G_0 in force, one history plan (learned at epoch 0)."""


def defenders() -> dict[str, DefenderConfig]:
    """The two defenders compared: traceroute τ and oracle-against-oracle τ."""
    base = no_link_loss.defender_config(one_spare.defender_config())
    return {"traceroute": base, "oracle": oracle_history.defender_config(base)}


def controller_config(
    defender: DefenderConfig, epochs: int, network: str = SYNTHETIC.name
) -> ControllerConfig:
    synthetic = network == SYNTHETIC.name
    return ControllerConfig(
        network=network,
        topology_dir=str(TOPOLOGY_DIR.relative_to(REPO_ROOT)) if synthetic else None,
        epochs=epochs,
        mode="doppler",
        defender=defender,
    )


@dataclass
class State:
    """The epoch-1 state, rebuilt exactly as ``controller.run`` builds it."""

    original: nx.Graph
    benign: dict
    reference: dict
    attack: object
    history: dict  # τ name -> [HistoryEntry]
    links: tuple
    capacities: dict
    txp: dict
    min_links: int
    local_links: dict = dataclasses.field(default_factory=dict)
    """τ name -> that defender's own L (its history targets widen the local set)."""


def build_state(network: str = SYNTHETIC.name) -> State:
    base = defenders()["traceroute"]
    config = controller_config(base, EPOCH + 1, network)
    if network == SYNTHETIC.name:
        ensure(SYNTHETIC)
        original = load_topology(network, gml_dir=TOPOLOGY_DIR)
    else:
        original = load_topology(network)
    routing, damage = base.routing, base.damage
    benign = benign_demand(
        original, config.benign_utilization, routing, seed=config.benign_seed
    )
    reference = reference_lengths(
        original, benign, routing, base.operational.stretch_metric
    )
    attack = attack_config(original, base.security)
    history = {}
    for name, defender in defenders().items():
        # Epoch 0's plan: the attacker's traceroute plan, or the oracle's in
        # the oracle_history variant (controller.run, step 1).
        plan = defender_history_plan(
            original, benign, attack, routing, damage, defender.security, seed=0
        )
        history[name] = [history_entry(original, plan, benign, routing, damage)]
    pool = replace(base.candidates, seed=base.candidates.seed + EPOCH)
    feasible = feasible_links(original, base.feasibility)
    local_links = {
        name: cand.variable_links(
            original,
            feasible,
            [e.plan.target for e in history[name] if e.plan.target],
            pool,
        )
        for name in defenders()
    }
    links = tuple(sorted(set().union(*local_links.values())))
    return State(
        original=original,
        benign=benign,
        reference=reference,
        attack=attack,
        history=history,
        links=links,
        capacities=cand.link_capacities(original, links),
        txp=cand.transponders(original, pool),
        min_links=original.number_of_edges() if pool.keep_link_count else 0,
        local_links=local_links,
    )


def link_sets(state: State, max_changes: int | None = None) -> list[tuple]:
    """Every subset of L within the transponder limits and the link count (Eq. 11).

    Depth-first over the links in sorted order; the current topology itself
    is left out (the MILP excludes it: at least one change). With
    ``max_changes``, only sets that add and remove at most that many links
    in all.
    """
    links = state.links
    current = frozenset(edge_key(u, v) for u, v in state.original.edges)
    limit = len(links) if max_changes is None else max_changes
    out: list[tuple] = []
    caps = dict(state.txp)
    chosen: list = []

    def walk(i: int, changes: int) -> None:
        if changes > limit:
            return
        if len(chosen) + (len(links) - i) < state.min_links:
            return
        if i == len(links):
            if changes:
                out.append(tuple(chosen))
            return
        u, v = links[i]
        here = links[i] in current
        walk(i + 1, changes + here)  # leave out: a change if it is a current link
        if caps[u] > 0 and caps[v] > 0:
            caps[u] -= 1
            caps[v] -= 1
            chosen.append(links[i])
            walk(i + 1, changes + (not here))  # take: a change if it is new
            chosen.pop()
            caps[u] += 1
            caps[v] += 1

    walk(0, 0)
    return out


# --- Worker side: each process builds the state and the MILP once. ---------

_WORKER: dict = {}


def _init(network: str) -> None:
    state = build_state(network)
    base = defenders()["traceroute"]
    model = cand._Model(
        frozenset(edge_key(u, v) for u, v in state.original.edges),
        state.links,
        state.capacities,
        state.txp,
        state.benign,
        base.candidates.u_max,
        min_links=state.min_links,
    )
    # Only feasibility is asked: the link variables are fixed per set, so the
    # flow part is a linear program.
    model.lp.integrality_ = [highspy.HighsVarType.kContinuous] * model.n_cols
    highs = highspy.Highs()
    highs.setOptionValue("output_flag", False)
    highs.passModel(model.lp)
    _WORKER.update(state=state, highs=highs, n_x=len(state.links))


def _milp_feasible(selected: frozenset) -> bool:
    """The MILP's constraints (Eq. 11-16) hold with exactly ``selected`` active."""
    state, highs, n_x = _WORKER["state"], _WORKER["highs"], _WORKER["n_x"]
    x = np.array([1.0 if e in selected else 0.0 for e in state.links])
    highs.changeColsBounds(n_x, np.arange(n_x, dtype=np.int32), x, x)
    highs.run()
    return highs.getModelStatus() == highspy.HighsModelStatus.kOptimal


def _touch(changes: set, target) -> tuple[bool, bool]:
    """(the target link itself changes, a change shares a PoP with it)."""
    if not target:
        return False, False
    key = edge_key(*target)
    return key in changes, any(set(e) & set(key) for e in changes)


def _evaluate(batch: list[tuple]) -> list[dict]:
    state: State = _WORKER["state"]
    current = frozenset(edge_key(u, v) for u, v in state.original.edges)
    rows = []
    for chosen in batch:
        selected = frozenset(chosen)
        added, dropped = selected - current, current - selected
        graph = cand.build_topology(state.original, selected, state.capacities)
        row = {
            "links": len(selected),
            "added": len(added),
            "dropped": len(dropped),
            "changes": len(added) + len(dropped),
            "added_links": ";".join(f"{u}-{v}" for u, v in sorted(added)),
            "dropped_links": ";".join(f"{u}-{v}" for u, v in sorted(dropped)),
            "connected": nx.is_connected(graph),
            **{
                f"in_{name}_L": selected <= current | set(local)
                for name, local in state.local_links.items()
            },
        }
        rows.append(row)
        # Positive demand between every pair: a disconnected set cannot route it.
        row["milp_feasible"] = row["connected"] and _milp_feasible(selected)
        if not row["milp_feasible"]:
            continue
        base = defenders()["traceroute"]
        routing, damage = base.routing, base.damage
        operational = operational_check(
            graph, state.benign, state.reference, routing, base.operational
        )
        row.update(
            topology_id=compute_topology_id(graph),
            operational_passed=operational.passed,
            operational_reasons=";".join(operational.reasons),
            mlu=operational.mlu,
            max_stretch=operational.max_stretch,
        )
        # T for every candidate, also those the operational filter rejects.
        for name, defender in defenders().items():
            if not row[f"in_{name}_L"]:
                continue  # not a candidate this defender's MILP could return
            history = state.history[name]
            security = security_check(
                graph,
                history,
                state.benign,
                state.attack,
                routing,
                damage,
                defender.security,
                seed=EPOCH + 1,
            )
            comparison = security.comparisons[-1]
            fresh = fresh_plans(
                graph,
                [history[-1].plan],
                state.benign,
                state.attack,
                routing,
                damage,
                defender.security,
                seed=EPOCH + 1,
            ).by_mechanism[history[-1].plan.mechanism]
            changes = added | dropped
            target_changed, near_target = _touch(changes, history[-1].plan.target)
            row.update(
                {
                    f"{name}_T": security.transferability,
                    f"{name}_safe": security.passed,
                    f"{name}_old_damage": comparison.numerator,
                    f"{name}_fresh_damage": comparison.denominator,
                    f"{name}_fresh_target": "-".join(fresh.target or ()),
                    f"{name}_target_changed": target_changed,
                    f"{name}_near_target": near_target,
                }
            )
    return rows


def _milp_samples(network: str) -> dict[str, set]:
    """Topology ids in the real epoch-1 MILP pool, per τ (controller.run)."""
    out = {}
    for name, defender in defenders().items():
        result = run(controller_config(defender, EPOCH + 1, network))
        out[name] = {c["topology_id"] for c in result.candidates if c["epoch"] == EPOCH}
    return out


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--network", default=SYNTHETIC.name)
    parser.add_argument("--run-id")
    parser.add_argument("--jobs", type=int, default=10)
    parser.add_argument("--limit", type=int)
    parser.add_argument("--max-changes", type=int)
    args = parser.parse_args()

    started = time.perf_counter()
    state = build_state(args.network)
    sets = link_sets(state, args.max_changes)
    print(f"{len(sets):,} link sets within the transponder limits and link count")
    if args.limit:
        sets = sets[: args.limit]
    run_dir = new_run_dir(f"studies/{STUDY}_{args.network}", args.run_id)
    write_config(
        run_dir,
        {
            "study": f"{STUDY}_{args.network}",
            "network": dataclasses.asdict(SYNTHETIC)
            if args.network == SYNTHETIC.name
            else args.network,
            "epoch": EPOCH,
            "link_sets": len(sets),
            "limit": args.limit,
            "max_changes": args.max_changes,
            "variable_links": ["-".join(e) for e in state.links],
            "local_links": {
                name: ["-".join(e) for e in local]
                for name, local in state.local_links.items()
            },
            "transponders": state.txp,
            "min_links": state.min_links,
            "defenders": {
                name: dataclasses.asdict(d) for name, d in defenders().items()
            },
        },
    )
    # Small batches on large networks, so the work spreads over the workers.
    size = 500 if state.original.number_of_nodes() <= 20 else 10
    batches = [sets[i : i + size] for i in range(0, len(sets), size)]
    rows: list[dict] = []
    with ProcessPoolExecutor(
        max_workers=args.jobs, initializer=_init, initargs=(args.network,)
    ) as pool:
        for done, part in enumerate(pool.map(_evaluate, batches), 1):
            rows += part
            if done % max(1, len(batches) // 20) == 0 or done == len(batches):
                print(
                    f"{done}/{len(batches)} batches, "
                    f"{time.perf_counter() - started:.0f} s",
                    flush=True,
                )
    sampled = _milp_samples(args.network)
    for row in rows:
        for name, ids in sampled.items():
            row[f"{name}_milp_sampled"] = row.get("topology_id") in ids
    # Every row gets every column (rows that stop early leave them empty).
    columns = list(dict.fromkeys(k for row in rows for k in row))
    write_csv(run_dir, "candidates.csv", [{c: r.get(c) for c in columns} for r in rows])

    # The topology in force, for reference: each history plan on G_0.
    base = defenders()["traceroute"]
    reference = {
        name: {
            "target": "-".join(h[-1].plan.target or ()),
            "damage_on_original": h[-1].own_damage,
        }
        for name, h in state.history.items()
    }
    traceroute_now = history_plan(
        state.original, state.attack, base.routing, base.security, seed=EPOCH + 1
    )
    reference["traceroute_fresh_on_original"] = {
        "target": "-".join(traceroute_now.target or ()),
        "damage": evaluate_damage(
            state.original, state.benign, traceroute_now, base.routing, base.damage
        ).benign_loss,
    }
    reference["milp_sampled"] = {k: len(v) for k, v in sampled.items()}
    reference["seconds"] = round(time.perf_counter() - started)
    (run_dir / "reference.json").write_text(json.dumps(reference, indent=2) + "\n")
    print(run_dir)


if __name__ == "__main__":
    main()
