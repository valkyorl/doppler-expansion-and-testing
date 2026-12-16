"""Study: candidate pools from different generation methods, side by side.

Question. Doppler's MILP pool prefers the fewest changes (random change weights
U(1, 3), D22), and earlier studies found its candidates too small and too
local to move the attacker (``exhaustive_candidates``). How do T(G'), stretch,
and the disruption to benign traffic depend on the number of links changed, and
on how the pool is generated? A skeleton: more methods will be added.

Setup (decided by the user, 2026-12-16):

- One network (``--network``, default ``surfNet``), one starting state: epoch 1
  of a Doppler run, as in ``exhaustive_candidates`` (whose ``build_state`` is
  reused). The topology in force is the original G_0 and the history holds
  the plan learned at epoch 0. No epochs follow: each method only generates a
  pool from that state. Other starting topologies may be added later.
- Doppler configuration of the ``one_spare`` + ``no_link_loss`` variants (one
  spare transponder at every PoP, no net loss of links), with τ oracle
  against oracle (D35). Run ``first-2026-12-16`` also computed τ between
  traceroute plans, which the user has since retired (its ``tau =
  traceroute`` rows are no longer drawn).
- Link space (``--space``, decided by the user 2026-12-16): the random
  methods draw from either ``local``, Doppler's local link set L (D23, built
  around the defender's history target; the same space as Doppler's MILP), or
  ``expanded``, all of E* (every fiber-feasible link within 2 fiber hops,
  D16) plus the current links. One run covers one space; Doppler's MILP is
  the same in both, as the reference.
- Methods (``METHODS``):

  - ``doppler``: ``candidates.generate`` exactly as the controller calls it
    at epoch 1 (K = 50, T_opt = 60 s, local L). Repeat 0 uses the
    controller's seed, so it is the real epoch-1 pool (up to the wall-clock
    time limit).
  - ``random_draw`` (since 2026-12-16; replaces ``random_sign`` in the
    comparison, the user's choices): for each candidate, draw the number of
    changes k uniformly from 1 to ``--random-max-changes`` (default: the
    largest bucket, 16), then k distinct changes (removing a current link or
    adding another link of the space) uniformly at random. A draw is kept only
    if it is new in the pool and passes the MILP's constraints: transponders
    (Eq. 11), no net link loss, connected, and benign flow routed at
    utilization <= U_max (Eq. 12-16, the MILP's LP with the links fixed).
    Otherwise another set of the same size k is drawn, so every size keeps
    equal weight even where most draws fail. K = 50 per pool, T_opt = 60 s.
    Within a size, every feasible change set is equally likely.
  - ``bucketed``: a MILP over the chosen space with random-sign change weights
    (each link's change costs w_e ~ U(-1, 1) per solve; MLU only as a
    constraint) and exactly k links changed (added plus removed), for each k in ``BUCKETS`` (``--buckets``;
    default 1, 2, 4, 8, 16). Each bucket is its own pool with K = 50 and
    T_opt = 60 s (the user's choices, 2026-12-16), so a bucket may hold
    fewer than 50 if fewer exist or time runs out.

  Run ``first-2026-12-16`` predates ``--space``: its methods are ``doppler``,
  ``random_local`` (the random-sign MILP on the local L, without the change
  limit), and ``random_expanded`` (on E*). Runs ``local-``/``expanded-`` and
  ``limited-*-2026-12-16`` have ``random_sign``, the random-sign MILP with no
  limit and with at most 16 changes; it favoured the largest changes the
  constraints allowed (under the limit, exactly 16).

  Every method keeps the MILP's constraints (transponders Eq. 11, benign flow
  routed at utilization <= U_max Eq. 12-16, no net link loss), never returns
  G_0 itself, and returns no candidate twice in a pool. Each method's
  pool is drawn ``--repeats`` times (default 4, so up to 200 candidates per
  method and per bucket; 1 in the ``limited-*-2026-12-16`` runs) with seeds
  ``controller seed + 1000 x repeat`` (+ k for bucket k).
- Every candidate, whatever the operational filter says, gets: the operational
  filter's results (§4.11; MLU, stretch, Eq. 16-17); T(G') with the old and
  fresh oracle plans' damage (Eq. 1, 21); and the disruption to benign traffic with no
  attack, against G_0 (``benign_disruption``):

  - ``mean_km``, ``extra_km``: demand-weighted mean great-circle length of
    benign traffic's paths (ECMP paths weighted by their share), and its
    increase over G_0, in km. The user cares whether round trips get
    slower, which is what path length measures, not whether the route changed.
  - ``longer_share``: share of benign traffic whose mean path is longer
    than on G_0 (by more than 1 m).
  - ``benign_loss``: share of benign traffic dropped by overloaded links
    with no attack (the loss model, D1).
  - ``congested_share``: share of benign traffic crossing a link loaded
    above U_max, where it would queue (a flow-level proxy for delay; the
    model has no queues).

    python -m doppler2026.studies.candidate_methods [--network NAME]
        [--space local|expanded] [--buckets K ...] [--run-id ID] [--jobs N]
        [--repeats N] [--methods M ...]

Output: ``data/results/doppler2026/studies/candidate_methods_<network>/<run_id>/``
with ``candidates.csv`` (one row per candidate per pool and τ), ``pools.csv``
(one row per pool), ``reference.json`` (G_0's values), and ``config.json``
(``docs/results_schema.md``).
"""

from __future__ import annotations

import argparse
import dataclasses
import json
import math
import os
import time
from collections.abc import Callable, Mapping
from concurrent.futures import ProcessPoolExecutor
from dataclasses import dataclass, replace
from itertools import pairwise

import highspy
import networkx as nx
import numpy as np

from .. import candidates as cand
from ..damage import benign_baseline
from ..feasibility import feasible_links
from ..filters import operational_check, path_length
from ..model import Pair
from ..recon.inferred import edge_key
from ..results import new_run_dir, write_config, write_csv
from ..routing import Route, directed, route
from ..security import attack_guidance, security_check
from .exhaustive_candidates import EPOCH, State, build_state, defenders

STUDY = "candidate_methods"
"""Results go to ``studies/candidate_methods_<network>/``."""
NETWORK = "surfNet"
REPEATS = 4
"""Pools per method (and bucket); repeat r uses seed controller seed +
SEED_STRIDE x r (repeat 0 is the controller's own seed). The user's choice: 4
(200 candidates per bucket); the ``limited-*-2026-12-16`` runs used 1."""
DRAW_ATTEMPTS = 100_000
"""``random_draw``: draws of one size k before that size is given up and a
new k is drawn (only when no new feasible set of size k is left to find)."""
SEED_STRIDE = 1000
RANDOM_WEIGHTS = (-1.0, 1.0)
"""Range of the random-sign change weights (``random_*`` methods)."""
SPACES = ("local", "expanded")
"""Link spaces of the random methods (``--space``)."""
BUCKETS = (1, 2, 4, 8, 16)
"""Numbers of links changed, one bucket each (``bucketed``; ``--buckets``)."""
LONGER_KM = 1e-3
"""A demand's path counts as longer when it grows by more than this (1 m)."""


# --- Generation methods ------------------------------------------------------


@dataclass(frozen=True)
class Pool:
    """One generated pool, whatever the method."""

    candidates: tuple[cand.Candidate, ...]
    status: str
    solves: int
    wall_time: float
    variable_links: int


def _pool_config(tau: str, repeat: int) -> cand.CandidateConfig:
    """The defender's pool settings with the controller's epoch-1 seed (+ repeat)."""
    config = defenders()[tau].candidates
    return replace(config, seed=config.seed + EPOCH + SEED_STRIDE * repeat)


def doppler_pool(state: State, tau: str, repeat: int) -> Pool:
    """``candidates.generate`` exactly as ``controller.defender_step`` calls it."""
    defender = defenders()[tau]
    history = state.history[tau]
    pool = cand.generate(
        state.original,
        state.original,
        feasible_links(state.original, defender.feasibility),
        state.benign,
        _pool_config(tau, repeat),
        targets=[e.plan.target for e in history if e.plan.target],
        guidance=lambda links: attack_guidance(
            state.original,
            state.original,
            links,
            [e.plan for e in history],
            defender.routing,
        ),
    )
    return Pool(
        pool.candidates,
        pool.status,
        pool.solves,
        pool.wall_time,
        len(pool.variable_links),
    )


def random_sign_pool(
    state: State,
    links: tuple,
    config: cand.CandidateConfig,
    changes: int | None = None,
    max_changes: int | None = None,
) -> Pool:
    """The MILP over ``links`` with random-sign change weights and no MLU term.

    The loop of ``candidates.generate`` (K candidates or T_opt, no-good cuts,
    G_0 excluded) with a different objective: sum_e w_e [e changes], w_e ~
    U(RANDOM_WEIGHTS) drawn afresh before every solve. With ``changes``,
    only topologies with exactly that many links changed (``bucketed``);
    with ``max_changes``, at most that many (``random_sign``).
    """
    started = time.perf_counter()
    capacities = cand.link_capacities(state.original, links)
    current = frozenset(edge_key(u, v) for u, v in state.original.edges)
    model = cand._Model(
        current,
        links,
        capacities,
        cand.transponders(state.original, config),
        state.benign,
        config.u_max,
        min_links=len(current) if config.keep_link_count else 0,
    )
    highs = highspy.Highs()
    highs.setOptionValue("output_flag", False)
    highs.setOptionValue("random_seed", config.seed)
    highs.passModel(model.lp)
    rng = np.random.default_rng(config.seed)
    x_cols = np.arange(len(links), dtype=np.int32)
    all_cols = np.arange(model.n_cols, dtype=np.int32)

    def exclude(selected: frozenset) -> None:
        coeffs, low = model.no_good_cut(selected)
        nonzero = np.nonzero(coeffs)[0].astype(np.int32)
        highs.addRow(low, math.inf, nonzero.size, x_cols[nonzero], coeffs[nonzero])

    exclude(current)
    # [e changes] is 1 - x_e for a current link and x_e for another, so the
    # number of changes is sum over new links of x_e - sum over current links
    # of x_e + |current|.
    coeffs = np.array([-1.0 if e in current else 1.0 for e in links])
    base = sum(e in current for e in links)
    if changes is not None:
        level = float(changes - base)
        highs.addRow(level, level, len(links), x_cols, coeffs)
    if max_changes is not None:
        highs.addRow(-math.inf, float(max_changes - base), len(links), x_cols, coeffs)
    found: list[cand.Candidate] = []
    status, solves = "time_limit", 0
    while len(found) < config.pool_size:
        remaining = config.time_limit - (time.perf_counter() - started)
        if remaining <= 0:
            break
        weights = rng.uniform(*RANDOM_WEIGHTS, size=len(links))
        cost, offset = model.change_costs(dict(zip(links, weights, strict=True)))
        cost[model.mlu_col] = 0.0  # MLU is a constraint here, not a goal
        highs.changeColsCost(model.n_cols, all_cols, cost)
        highs.setOptionValue("time_limit", max(remaining, 0.01))
        if highs.run() == highspy.HighsStatus.kError:
            raise RuntimeError("HiGHS refused to solve")
        solves += 1
        model_status = highs.getModelStatus()
        if model_status == highspy.HighsModelStatus.kInfeasible:
            status = "exhausted" if found else "infeasible"
            break
        values = np.array(highs.getSolution().col_value)
        if values.size == 0 or not highs.getInfo().primal_solution_status:
            break
        selected = frozenset(e for e, x in zip(links, values, strict=False) if x > 0.5)
        graph = cand.build_topology(state.original, selected, capacities)
        found.append(
            cand.Candidate(
                links=selected,
                added=selected - current,
                dropped=current - selected,
                milp_mlu=float(values[model.mlu_col]),
                objective=float(cost @ values + offset),
                solve_index=solves,
                proven_optimal=model_status == highspy.HighsModelStatus.kOptimal,
                topology_id=cand.compute_topology_id(graph),
            )
        )
        exclude(selected)
    else:
        status = "pool_full"
    return Pool(tuple(found), status, solves, time.perf_counter() - started, len(links))


def link_space(state: State, tau: str, space: str) -> tuple:
    """The links a random method may choose from (``SPACES``)."""
    if space == "local":
        return state.local_links[tau]
    defender = defenders()[tau]
    current = {edge_key(u, v) for u, v in state.original.edges}
    return tuple(
        sorted(current | set(feasible_links(state.original, defender.feasibility)))
    )


def random_draw_pool(
    state: State,
    links: tuple,
    config: cand.CandidateConfig,
    max_changes: int,
) -> Pool:
    """K uniform random candidates: size k ~ U{1..max_changes}, then k changes.

    See ``random_draw`` in the module docstring. Cheap checks (no net link
    loss, transponders, connectivity) run first; the flow LP only on what
    passes them.
    """
    started = time.perf_counter()
    rng = np.random.default_rng(config.seed)
    capacities = cand.link_capacities(state.original, links)
    current = frozenset(edge_key(u, v) for u, v in state.original.edges)
    txp = cand.transponders(state.original, config)
    min_links = len(current) if config.keep_link_count else 0
    universe = sorted(current) + sorted(set(links) - current)
    model = cand._Model(
        current,
        links,
        capacities,
        txp,
        state.benign,
        config.u_max,
        min_links=min_links,
    )
    # Feasibility only: with the links fixed the flow part is a linear program.
    model.lp.integrality_ = [highspy.HighsVarType.kContinuous] * model.n_cols
    highs = highspy.Highs()
    highs.setOptionValue("output_flag", False)
    highs.passModel(model.lp)
    n_x = len(links)
    x_cols = np.arange(n_x, dtype=np.int32)

    def feasible(selected: frozenset) -> bool:
        if len(selected) < min_links:
            return False
        degree: dict = {}
        for u, v in selected:
            degree[u] = degree.get(u, 0) + 1
            degree[v] = degree.get(v, 0) + 1
        if any(n > txp[v] for v, n in degree.items()):
            return False
        if not nx.is_connected(
            cand.build_topology(state.original, selected, capacities)
        ):
            return False
        x = np.array([1.0 if e in selected else 0.0 for e in links])
        highs.changeColsBounds(n_x, x_cols, x, x)
        highs.run()
        return highs.getModelStatus() == highspy.HighsModelStatus.kOptimal

    found: list[cand.Candidate] = []
    seen: set = {current}
    attempts, status = 0, "time_limit"
    while len(found) < config.pool_size:
        if time.perf_counter() - started > config.time_limit:
            break
        k = int(rng.integers(1, max_changes + 1))
        for _ in range(DRAW_ATTEMPTS):
            if time.perf_counter() - started > config.time_limit:
                break
            attempts += 1
            picks = rng.choice(len(universe), size=k, replace=False)
            changed = {universe[i] for i in picks}
            selected = frozenset((current - changed) | (changed - current))
            if selected in seen:
                continue
            seen.add(selected)
            if not feasible(selected):
                continue
            graph = cand.build_topology(state.original, selected, capacities)
            found.append(
                cand.Candidate(
                    links=selected,
                    added=selected - current,
                    dropped=current - selected,
                    milp_mlu=math.nan,
                    objective=math.nan,
                    solve_index=attempts,
                    proven_optimal=False,
                    topology_id=cand.compute_topology_id(graph),
                )
            )
            break
    else:
        status = "pool_full"
    return Pool(
        tuple(found), status, attempts, time.perf_counter() - started, len(links)
    )


def random_pool(state: State, tau: str, repeat: int, space: str, bucket) -> Pool:
    """``random_draw``; ``bucket`` carries the largest size allowed (``main``)."""
    return random_draw_pool(
        state, link_space(state, tau, space), _pool_config(tau, repeat), bucket
    )


def bucketed_pool(state: State, tau: str, repeat: int, space: str, bucket) -> Pool:
    config = _pool_config(tau, repeat)
    return random_sign_pool(
        state,
        link_space(state, tau, space),
        replace(config, seed=config.seed + bucket),
        changes=bucket,
    )


@dataclass(frozen=True)
class Method:
    name: str
    pool: Callable[..., Pool]
    """(state, τ name, repeat, space, bucket) -> pool."""
    bucketed: bool = False
    """One pool per bucket in ``BUCKETS``."""


METHODS = {
    m.name: m
    for m in (
        Method(
            "doppler",
            lambda state, tau, repeat, space, bucket: doppler_pool(state, tau, repeat),
        ),
        Method("random_draw", random_pool),
        Method("bucketed", bucketed_pool, bucketed=True),
    )
}


# --- Benign disruption -------------------------------------------------------


def mean_lengths(
    topology: nx.Graph, routes: Mapping[Pair, list[Route]]
) -> dict[Pair, float]:
    """Each demand's mean path length in km, its ECMP paths weighted by share."""
    return {
        pair: sum(share * path_length(topology, path, "km") for path, share in paths)
        for pair, paths in routes.items()
        if paths
    }


def benign_disruption(
    topology: nx.Graph,
    routes: Mapping[Pair, list[Route]],
    benign: Mapping[Pair, float],
    reference_km: Mapping[Pair, float],
    u_max: float,
    routing,
    damage,
) -> dict[str, float]:
    """How the benign traffic fares on ``topology`` compared with G_0 (no attack).

    ``reference_km`` is ``mean_lengths`` on G_0. Distances are demand-weighted
    over the demands routed on both topologies.
    """
    demands = {p: a for p, a in benign.items() if a > 0}
    total = sum(demands.values())
    lengths = mean_lengths(topology, routes)
    both = [p for p in demands if p in lengths and p in reference_km]
    weight = sum(demands[p] for p in both)
    mean_km = sum(demands[p] * lengths[p] for p in both) / weight
    base_km = sum(demands[p] * reference_km[p] for p in both) / weight
    longer = sum(demands[p] for p in both if lengths[p] > reference_km[p] + LONGER_KM)
    baseline = benign_baseline(topology, benign, routing, damage)
    graph = directed(topology)
    hot = {
        e
        for e, load in baseline.loads.items()
        if load > u_max * graph.edges[e]["capacity"]
    }
    congested = sum(
        demands[p] * share
        for p in demands
        for path, share in routes.get(p, ())
        if any(e in hot for e in pairwise(path))
    )
    return {
        "mean_km": mean_km,
        "extra_km": mean_km - base_km,
        "extra_km_ratio": mean_km / base_km - 1 if base_km else math.nan,
        "longer_share": longer / total,
        "benign_loss": 1 - baseline.delivered / total if total else 0.0,
        "congested_share": congested / total,
    }


# --- Worker side: each process builds the epoch-1 state once. ----------------

_WORKER: dict = {}


def _init(network: str) -> None:
    state = build_state(network)
    base = defenders()["oracle"]
    routes = route(directed(state.original), state.benign, base.routing)
    _WORKER.update(state=state, reference_km=mean_lengths(state.original, routes))


def _generate(task: tuple) -> tuple[tuple, Pool]:
    method, tau, repeat, space, bucket = task
    return task, METHODS[method].pool(_WORKER["state"], tau, repeat, space, bucket)


def _evaluate(task: tuple[tuple, tuple[str, ...]]) -> dict:
    """Operational filter, benign disruption, and T under each τ in ``taus``."""
    links, taus = task
    state: State = _WORKER["state"]
    base = defenders()["oracle"]
    routing, damage = base.routing, base.damage
    selected = frozenset(links)
    graph = cand.build_topology(
        state.original, selected, cand.link_capacities(state.original, selected)
    )
    operational = operational_check(
        graph, state.benign, state.reference, routing, base.operational
    )
    row = {
        "operational_passed": operational.passed,
        "operational_reasons": ";".join(operational.reasons),
        "mlu": operational.mlu,
        "max_stretch": operational.max_stretch,
        "mean_stretch": operational.mean_stretch,
        "two_edge_connected": operational.two_edge_connected,
        **benign_disruption(
            graph,
            operational.routes,
            state.benign,
            _WORKER["reference_km"],
            base.operational.u_max,
            routing,
            damage,
        ),
    }
    current = frozenset(edge_key(u, v) for u, v in state.original.edges)
    changes = selected ^ current
    for tau in taus:
        defender = defenders()[tau]
        history = state.history[tau]
        security = security_check(
            graph,
            history,
            state.benign,
            state.attack,
            routing,
            damage,
            defender.security,
        )
        comparison = security.comparisons[-1]
        target = history[-1].plan.target
        key = edge_key(*target) if target else None
        row[tau] = {
            "T": security.transferability,
            "security_passed": security.passed,
            "safe": operational.passed and security.passed,
            "old_damage": comparison.numerator,
            "fresh_damage": comparison.denominator,
            "target_changed": key in changes if key else False,
            "near_target": any(set(e) & set(key) for e in changes) if key else False,
        }
    return row


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--network", default=NETWORK)
    parser.add_argument("--run-id")
    parser.add_argument("--jobs", type=int, default=10)
    parser.add_argument("--repeats", type=int, default=REPEATS)
    parser.add_argument("--methods", nargs="+", default=list(METHODS))
    parser.add_argument("--space", choices=SPACES, default="local")
    parser.add_argument("--buckets", nargs="+", type=int, default=list(BUCKETS))
    parser.add_argument(
        "--random-max-changes",
        type=int,
        help="most links random_draw may change (default: the largest bucket)",
    )
    args = parser.parse_args()
    random_max = args.random_max_changes or max(args.buckets)
    taus = tuple(defenders())

    started = time.perf_counter()
    run_dir = new_run_dir(f"studies/{STUDY}_{args.network}", args.run_id)
    state = build_state(args.network)
    write_config(
        run_dir,
        {
            "study": f"{STUDY}_{args.network}",
            "network": args.network,
            "epoch": EPOCH,
            "methods": args.methods,
            "space": args.space,
            "buckets": args.buckets,
            "random_max_changes": random_max,
            "repeats": args.repeats,
            "seed_stride": SEED_STRIDE,
            "random_weights": RANDOM_WEIGHTS,
            "longer_km": LONGER_KM,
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

    # 1. Pools, one task per pool (per bucket for ``bucketed``). A pool is
    # timed on the wall clock (T_opt), so pools run with at most one per two
    # cores to leave HiGHS room.
    tasks = [
        (method, tau, repeat, args.space, bucket)
        for method in args.methods
        for tau in taus
        for repeat in range(args.repeats)
        for bucket in (
            args.buckets
            if METHODS[method].bucketed
            else [random_max]
            if method == "random_draw"
            else [None]
        )
    ]
    with ProcessPoolExecutor(
        max_workers=max(1, min(args.jobs, len(tasks), (os.cpu_count() or 2) // 2)),
        initializer=_init,
        initargs=(args.network,),
    ) as workers:
        pools = dict(workers.map(_generate, tasks))
    print(f"{len(pools)} pools, {time.perf_counter() - started:.0f} s", flush=True)

    # 2. Evaluate each distinct topology once, under every τ that needs it.
    needed: dict[frozenset, set] = {}
    for (_, tau, *_), pool in pools.items():
        for c in pool.candidates:
            needed.setdefault(c.links, set()).add(tau)
    jobs = [(tuple(sorted(links)), tuple(sorted(t))) for links, t in needed.items()]
    with ProcessPoolExecutor(
        max_workers=args.jobs, initializer=_init, initargs=(args.network,)
    ) as workers:
        evaluated = {}
        for done, (job, row) in enumerate(
            zip(jobs, workers.map(_evaluate, jobs), strict=True), 1
        ):
            evaluated[frozenset(job[0])] = row
            if done % max(1, len(jobs) // 20) == 0 or done == len(jobs):
                print(
                    f"{done}/{len(jobs)} topologies, "
                    f"{time.perf_counter() - started:.0f} s",
                    flush=True,
                )

    rows, pool_rows = [], []
    for (method, tau, repeat, space, bucket), pool in pools.items():
        limit = bucket if method == "random_draw" else None
        bucket = bucket if METHODS[method].bucketed else None
        pool_rows.append(
            {
                "method": method,
                "space": "local" if method == "doppler" else space,
                "bucket": bucket,
                "max_changes": limit,
                "tau": tau,
                "repeat": repeat,
                "status": pool.status,
                "solves": pool.solves,
                "wall_time": pool.wall_time,
                "variable_links": pool.variable_links,
                "candidates": len(pool.candidates),
            }
        )
        for c in pool.candidates:
            result = evaluated[c.links]
            rows.append(
                {
                    "method": method,
                    "space": "local" if method == "doppler" else space,
                    "bucket": bucket,
                    "tau": tau,
                    "repeat": repeat,
                    "solve_index": c.solve_index,
                    "proven_optimal": c.proven_optimal,
                    "milp_objective": c.objective,
                    "milp_mlu": c.milp_mlu,
                    "topology_id": c.topology_id,
                    "links": len(c.links),
                    "added": len(c.added),
                    "dropped": len(c.dropped),
                    "changes": len(c.added) + len(c.dropped),
                    "added_links": ";".join(f"{u}-{v}" for u, v in sorted(c.added)),
                    "dropped_links": ";".join(f"{u}-{v}" for u, v in sorted(c.dropped)),
                    **{k: v for k, v in result.items() if k not in taus},
                    **result[tau],
                }
            )
    write_csv(run_dir, "candidates.csv", rows)
    write_csv(run_dir, "pools.csv", pool_rows)

    base = defenders()["oracle"]
    routes = route(directed(state.original), state.benign, base.routing)
    reference_km = mean_lengths(state.original, routes)
    reference = {
        "history": {
            name: {
                "target": "-".join(h[-1].plan.target or ()),
                "damage_on_original": h[-1].own_damage,
            }
            for name, h in state.history.items()
        },
        "original": benign_disruption(
            state.original,
            routes,
            state.benign,
            reference_km,
            base.operational.u_max,
            base.routing,
            base.damage,
        ),
        "tau_max": base.security.tau_max,
        "s_max": base.operational.s_max,
        "seconds": round(time.perf_counter() - started),
    }
    (run_dir / "reference.json").write_text(json.dumps(reference, indent=2) + "\n")
    print(run_dir)


if __name__ == "__main__":
    main()
