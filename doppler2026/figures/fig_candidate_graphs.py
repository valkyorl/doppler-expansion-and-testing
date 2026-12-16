"""Candidate topologies of one epoch drawn on the map, with benign and attack traffic.

For one network and epoch of a study run (Doppler mode), draws:

- ``original.png``: the topology running in that epoch, links colored by benign
  utilization, the traffic of the history plan that sets the candidates' T
  (Eq. 21) as orange bands, and its target link ringed.
- ``candidate_<rank>_T<value>.png`` for every candidate that reached the
  security filter, ranked by T(G'): two panels on the candidate topology, the
  old (history) plan and the fresh plan the same attacker would build by
  re-measuring it (Eq. 1). Added links are dashed, removed links dotted grey.

Benign demand, attack settings, and routing are those of the run (its
``config.json``). The plans and damage are
recomputed (deterministically) with the benign-aware oracle, the defender's
attacker since D35 (runs that used traceroute τ are refused), and the script checks that each candidate's T
matches the stored value in ``candidates.csv``. Supported only for epochs before
Doppler's first move, while every history plan was learned on the original
topology.

Writes ``out/candidates_<study>_<run_id>_<network>_e<epoch>/`` with the PNGs and
``index.md`` (every candidate: T, both damages, targets, changed links).

    python -m doppler2026.figures.fig_candidate_graphs RUN NETWORK EPOCH
"""

from __future__ import annotations

import argparse
import json
import math
from dataclasses import fields
from itertools import pairwise
from pathlib import Path

import matplotlib.pyplot as plt
import networkx as nx
from matplotlib.collections import LineCollection
from matplotlib.colors import LinearSegmentedColormap, Normalize
from matplotlib.lines import Line2D

from .. import candidates as cand
from ..controller import ControllerConfig, DefenderConfig
from ..damage import evaluate_damage
from ..recon.inferred import edge_key
from ..routing import deliver, directed, route
from ..run import _build
from ..security import attack_config, defender_history_plan
from ..topology import load_topology
from ..traffic import benign_demand
from .common import INK, MUTED, OUT_DIR, read_run_csv, style

BENIGN_CMAP = LinearSegmentedColormap.from_list(
    "benign", ["#cce3fd", "#6aabf1", "#257de0", "#1757ac", "#0e3d7e"]
)
"""Sequential blue ramp of the reference palette: benign utilization."""
ATTACK = "#f47230"
"""Orange (palette slot 2): attack traffic."""
ADDED = "#00b894"
"""Aqua (palette slot 3): links the candidate adds."""


def _controller_config(run_dir: Path, network: str) -> ControllerConfig:
    runs = json.loads((run_dir / "config.json").read_text())["config"]["runs"]
    values = next(r for r in runs if r["network"] == network and r["mode"] == "doppler")
    values = dict(values)
    defender = values.pop("defender")
    # Runs before 2026-12-16 record which attacker filled the history. τ is
    # now always oracle against oracle (D35): such runs can be redrawn, while
    # runs with traceroute τ cannot be rebuilt by the current code.
    mechanism = defender.get("security", {}).pop("history_mechanism", None)
    if mechanism not in (None, "oracle_benign"):
        raise SystemExit(
            f"This run computed τ between {mechanism} plans, which the current "
            "code no longer does (D35); use the git commit in its config.json"
        )
    known = {f.name for f in fields(ControllerConfig)}
    return ControllerConfig(
        **{k: v for k, v in values.items() if k in known and k != "defender"},
        defender=_build(DefenderConfig, defender),
    )


def _links(text) -> set:
    return {edge_key(*x.split("-")) for x in str(text).split(";") if "-" in x}


def _undirected(loads: dict) -> dict:
    out: dict = {}
    for (u, v), value in loads.items():
        key = edge_key(u, v)
        out[key] = max(out.get(key, 0.0), value)
    return out


def _attack_loads(graph: nx.Graph, plan, routing) -> dict:
    """Offered attack traffic per link (largest of the two directions)."""
    loads: dict = {}
    for pair, rate in plan.demands().items():
        for path, share in route(directed(graph), {pair: rate}, routing)[pair]:
            for u, v in pairwise(path):
                loads[(u, v)] = loads.get((u, v), 0.0) + rate * share
    return _undirected(loads)


def _benign_util(graph: nx.Graph, benign: dict, routing) -> dict:
    dg = directed(graph)
    flows = {p: (p, a) for p, a in benign.items() if a > 0}
    loads = deliver(dg, flows, route(dg, benign, routing)).expected_loads
    return _undirected({e: load / dg.edges[e]["capacity"] for e, load in loads.items()})


def _draw(ax, graph, positions, benign_util, attack, plan, title, added=(), removed=()):
    norm = Normalize(0, 1)
    peak = max(attack.values(), default=1.0) or 1.0
    # Attack bands underneath, width by attack traffic.
    bands = [(positions[u], positions[v]) for u, v in attack]
    widths = [1 + 9 * attack[e] / peak for e in attack]
    ax.add_collection(
        LineCollection(bands, linewidths=widths, colors=ATTACK, alpha=0.45, zorder=1)
    )
    for u, v in removed:
        ax.plot(
            *zip(positions[u], positions[v], strict=True),
            linestyle=":",
            color=MUTED,
            linewidth=1,
            zorder=2,
        )
    for u, v in graph.edges:
        key = edge_key(u, v)
        new = key in added
        ax.plot(
            *zip(positions[u], positions[v], strict=True),
            color=BENIGN_CMAP(norm(benign_util.get(key, 0.0))),
            linewidth=1.8,
            linestyle="--" if new else "-",
            zorder=3,
        )
        if new:
            ax.plot(
                *zip(positions[u], positions[v], strict=True),
                color=ADDED,
                linewidth=4,
                alpha=0.35,
                zorder=2,
            )
    xs, ys = zip(*positions.values(), strict=True)
    ax.scatter(xs, ys, s=6, color=INK, zorder=4)
    for name, (x, y) in positions.items():
        ax.annotate(
            name,
            (x, y),
            fontsize=4,
            color=MUTED,
            xytext=(1.5, 1.5),
            textcoords="offset points",
            zorder=5,
        )
    if plan.target:
        a, b = (positions[n] for n in plan.target)
        ax.scatter(
            [(a[0] + b[0]) / 2],
            [(a[1] + b[1]) / 2],
            s=90,
            facecolors="none",
            edgecolors=INK,
            linewidths=1.2,
            zorder=6,
        )
    ax.set_title(title, fontsize=7)
    ax.set_xticks([])
    ax.set_yticks([])
    ax.grid(False)
    mean_lat = sum(ys) / len(ys)
    ax.set_aspect(1 / math.cos(math.radians(mean_lat)))
    return norm


def _legend(fig, norm):
    sm = plt.cm.ScalarMappable(cmap=BENIGN_CMAP, norm=norm)
    bar = fig.colorbar(sm, ax=fig.axes, shrink=0.5, pad=0.02)
    bar.set_label("Benign utilization (link color)")
    handles = [
        Line2D([], [], color=ATTACK, alpha=0.45, linewidth=6, label="attack traffic"),
        Line2D(
            [],
            [],
            marker="o",
            linestyle="",
            markerfacecolor="none",
            markeredgecolor=INK,
            markersize=9,
            label="attack target link",
        ),
        Line2D(
            [], [], color=ADDED, alpha=0.35, linewidth=4, label="added link (dashed)"
        ),
        Line2D([], [], color=MUTED, linestyle=":", label="removed link"),
    ]
    fig.legend(handles=handles, loc="lower center", ncol=4, frameon=False)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("run", type=Path)
    parser.add_argument("network")
    parser.add_argument("epoch", type=int)
    args = parser.parse_args()
    run_dir, network, epoch = args.run, args.network, args.epoch

    config = _controller_config(run_dir, network)
    defender = config.defender
    routing, damage, security = defender.routing, defender.damage, defender.security
    epochs = read_run_csv(run_dir, "epochs.csv")
    ours = epochs[(epochs["mode"] == "doppler") & (epochs.network == network)]
    start = ours[ours.epoch == 0].current_topology_id.iloc[0]
    if (ours[ours.epoch <= epoch].current_topology_id != start).any():
        raise SystemExit(
            "Doppler moved before this epoch; only earlier epochs are supported"
        )

    original = load_topology(network)
    benign = benign_demand(
        original, config.benign_utilization, routing, config.benign_seed
    )
    attack = attack_config(original, security)
    first = max(0, epoch - security.history_length)

    def plan_for(topology):
        # The defender's plans: the benign-aware oracle's (D35).
        return defender_history_plan(topology, benign, attack, routing, damage)

    # One history plan per earlier epoch; all on G_0, so all the same plan.
    history = [plan_for(original) for _ in range(first, epoch)]
    fresh_label = "Fresh plan, oracle on candidate"
    positions = {
        v: (d["Longitude"], d["Latitude"]) for v, d in original.nodes(data=True)
    }
    base = {edge_key(u, v) for u, v in original.edges}

    study = json.loads((run_dir / "config.json").read_text())["config"]["study"]
    out = OUT_DIR / f"candidates_{study}_{run_dir.name}_{network}_e{epoch}"
    out.mkdir(parents=True, exist_ok=True)
    style()

    pool = read_run_csv(run_dir, "candidates.csv")
    pool = pool[
        (pool["mode"] == "doppler")
        & (pool.network == network)
        & (pool.epoch == epoch)
        & pool.operational_passed
    ]
    pool = pool.sort_values("transferability").reset_index(drop=True)

    rows = []
    benign_original = _benign_util(original, benign, routing)
    for rank, c in pool.iterrows():
        links = (base - _links(c.dropped_links)) | _links(c.added_links)
        graph = cand.build_topology(
            original, links, cand.link_capacities(original, links)
        )
        fresh = plan_for(graph)
        fresh_loss = evaluate_damage(graph, benign, fresh, routing, damage).benign_loss
        # T is the largest τ over the history (Eq. 21); draw the plan that sets it.
        ratios = []
        for plan in history:
            loss = evaluate_damage(graph, benign, plan, routing, damage).benign_loss
            ratios.append((loss / fresh_loss if fresh_loss else math.inf, loss, plan))
        tau, old_loss, old = max(ratios, key=lambda r: r[0])
        if not math.isclose(tau, c.transferability, rel_tol=1e-6):
            raise SystemExit(
                f"recomputed T {tau} differs from stored {c.transferability}"
            )
        if rank == 0:
            fig, ax = plt.subplots(figsize=(5, 5.6))
            norm = _draw(
                ax,
                original,
                positions,
                benign_original,
                _attack_loads(original, old, routing),
                old,
                f"{network}, epoch {epoch}: topology in force, history plan "
                f"(target {'-'.join(old.target)})\n"
                f"{100 * evaluate_damage(original, benign, old, routing, damage).benign_loss:.1f}% of benign traffic lost",
            )
            _legend(fig, norm)
            fig.savefig(out / "original.png", dpi=200, bbox_inches="tight")
            plt.close(fig)
        util = _benign_util(graph, benign, routing)
        added, removed = _links(c.added_links), _links(c.dropped_links)
        fig, axes = plt.subplots(1, 2, figsize=(9.5, 5.6))
        norm = _draw(
            axes[0],
            graph,
            positions,
            util,
            _attack_loads(graph, old, routing),
            old,
            f"Old plan (target {'-'.join(old.target)}): " f"{100 * old_loss:.1f}% lost",
            added,
            removed,
        )
        _draw(
            axes[1],
            graph,
            positions,
            util,
            _attack_loads(graph, fresh, routing),
            fresh,
            f"{fresh_label} (target {'-'.join(fresh.target)}): "
            f"{100 * fresh_loss:.1f}% lost",
            added,
            removed,
        )
        changes = ", ".join(
            [f"+{u}-{v}" for u, v in sorted(added)]
            + [f"-{u}-{v}" for u, v in sorted(removed)]
        )
        fig.suptitle(
            f"{network}, epoch {epoch}, candidate {rank + 1} of {len(pool)}: "
            f"T(G') = {tau:.2f}   changes: {changes}",
            fontsize=8,
        )
        _legend(fig, norm)
        name = f"candidate_{rank + 1:02d}_T{tau:.2f}.png"
        fig.savefig(out / name, dpi=200, bbox_inches="tight")
        plt.close(fig)
        rows.append(
            f"| {rank + 1} | {tau:.2f} | {100 * old_loss:.1f}% | "
            f"{100 * fresh_loss:.1f}% | {'-'.join(old.target)} | "
            f"{'-'.join(fresh.target)} | {changes} | {name} |"
        )

    (out / "index.md").write_text(
        f"# {network}, epoch {epoch}: candidates that reached the security filter\n\n"
        f"Run {study}/{run_dir.name}. Defender's attacker: the benign-aware "
        "oracle (D35). Old plan: the history plan that sets T "
        "(Eq. 21); fresh plan: the same attacker on the candidate. "
        "Damage: share of benign traffic lost.\n\n"
        "| Rank | T(G') | Old plan damage | Fresh plan damage | Old target "
        "| Fresh target | Changes | File |\n|---|---|---|---|---|---|---|---|\n"
        + "\n".join(rows)
        + "\n"
    )
    print(out)


if __name__ == "__main__":
    main()
