"""Every candidate of one epoch: where the safe ones are.

Reads a run of ``studies/exhaustive_candidates.py`` (rule 6 in ``CLAUDE.md``)
and writes to ``out/exhaustive_<network>_<run_id>.*`` (synthetic10:
``out/exhaustive_<run_id>.*``). Each τ is shown on
its own candidate space: the link sets inside that defender's local link set
(``in_<τ>_L``; the controller builds it around the defender's own history
targets).

- ``.png`` / ``.pdf``, two rows, one column per τ (traceroute τ, the current
  default; oracle-against-oracle τ, the ``oracle_history`` variant):
  1. T(G') against the fresh plan's damage on the candidate (what an attacker
     who re-measures gets), for candidates that passed the operational filter;
     τ_max drawn, and the same attacker's damage on G_0 (dotted); the
     candidates the real MILP pool sampled ringed.
  2. T(G') against the candidate's largest stretch, for every MILP-feasible
     candidate, whether the operational filter passed it or not: the lower
     left corner (stretch <= S_max, T <= τ_max) is what Doppler accepts; the
     lower right holds candidates that are τ-safe but rejected for stretch.
- ``.md``: per τ, the funnel from link sets to safe candidates; safe
  candidates by change size; τ-safe candidates the stretch limit rejects, by
  how far over it they are; the MILP's sample against the population; and
  the safe candidates with the lowest fresh damage.
- ``_maps/``: G_0 with each history plan, and the listed safe candidates with
  their old and fresh plans (``fig_candidate_graphs`` style), rebuilt from the
  study's own state.

    python -m doppler2026.figures.fig_exhaustive_candidates [RUN]

With no RUN, the newest run of the study on synthetic10. Runs before ``by-tau-L-2026-12-09``
have no ``in_<τ>_L`` columns and T only for operational passes; they are read
as one shared candidate space.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import matplotlib.pyplot as plt
import pandas as pd

from ..results import RESULTS_ROOT
from .common import INK, MUTED, OUT_DIR, SURFACE, save, style

STUDY_DIR = RESULTS_ROOT / "studies" / "exhaustive_candidates_synthetic10"
"""Default: the synthetic10 runs."""
TAU_MAX = 0.5
"""τ_max of the run (D3)."""
S_MAX = 3.0
"""Stretch limit of the operational filter (Eq. 17, D19)."""
T_CAP = 3.0
"""Top of the T axis; larger values are drawn at the top."""
STRETCH_CAP = 8.0
"""Right end of the stretch axis; larger values are drawn at it."""
OVER = (3.5, 4.0, 5.0, 6.0)
"""Stretch levels for the table of τ-safe candidates the limit rejects."""
TAUS = {
    "traceroute": "Traceroute τ (current default)",
    "oracle": "Oracle-against-oracle τ (oracle_history)",
}
SAFE, UNSAFE = "#257de0", "#f47230"
"""Palette slots 1 and 2: safe (T <= τ_max) and failed τ."""
SHOWN = 5
"""Safe candidates listed and drawn per τ."""


def _pct(value) -> str:
    return "-" if pd.isna(value) else f"{100 * value:.1f}%"


def _is(column: pd.Series) -> pd.Series:
    """True where a boolean column is True (empty cells count as False)."""
    return column.astype("string").str.lower() == "true"


def space(frame: pd.DataFrame, tau: str) -> pd.DataFrame:
    """The MILP-feasible candidates in τ's own candidate space."""
    inside = _is(frame[f"in_{tau}_L"]) if f"in_{tau}_L" in frame else True
    return frame[inside & _is(frame.milp_feasible)]


def figure(frame: pd.DataFrame, reference: dict, title: str) -> plt.Figure:
    style()
    fig, axes = plt.subplots(2, 2, figsize=(9, 6.8))
    for col, (tau, label) in enumerate(TAUS.items()):
        pool = space(frame, tau)
        passed = pool[_is(pool.operational_passed)]
        t = passed[f"{tau}_T"].clip(upper=T_CAP)
        safe = _is(passed[f"{tau}_safe"])
        ax = axes[0, col]
        for mask, color, name in ((~safe, UNSAFE, "failed τ"), (safe, SAFE, "safe")):
            ax.scatter(
                t[mask],
                100 * passed[f"{tau}_fresh_damage"][mask],
                s=6,
                color=color,
                alpha=0.5,
                linewidths=0,
                label=f"{name} ({int(mask.sum()):,})",
            )
        sampled = _is(passed[f"{tau}_milp_sampled"])
        ax.scatter(
            t[sampled],
            100 * passed[f"{tau}_fresh_damage"][sampled],
            s=30,
            facecolors="none",
            edgecolors=INK,
            linewidths=0.8,
            label=f"sampled by the MILP ({int(sampled.sum())})",
        )
        ax.axvline(TAU_MAX, color=INK, linewidth=1, linestyle="--")
        # What the same attacker gets on G_0: above this line, the candidate
        # is easier to attack than staying put.
        on_original = 100 * reference[tau]["damage_on_original"]
        ax.axhline(on_original, color=MUTED, linewidth=1, linestyle=":")
        ax.text(
            T_CAP + 0.1,
            on_original,
            f"G_0: {on_original:.1f}%",
            fontsize=6,
            color=INK,
            ha="right",
            va="bottom",
        )
        ax.set_xlim(-0.05, T_CAP + 0.1)
        ax.set_ylim(bottom=0)
        ax.set_title(label)
        ax.set_xlabel(f"T(G')  (> {T_CAP:g} drawn at {T_CAP:g})")
        if col == 0:
            ax.set_ylabel("Fresh plan's damage on candidate (%)\n(passed operational)")
        ax.legend(loc="upper right")

        ax = axes[1, col]
        scored = pool.dropna(subset=[f"{tau}_T"])
        tt = scored[f"{tau}_T"].clip(upper=T_CAP)
        stretch = scored.max_stretch.clip(upper=STRETCH_CAP)
        safe = _is(scored[f"{tau}_safe"])
        for mask, color, name in ((~safe, UNSAFE, "failed τ"), (safe, SAFE, "safe")):
            ax.scatter(
                stretch[mask],
                tt[mask],
                s=5,
                color=color,
                alpha=0.4,
                linewidths=0,
                label=name,
            )
        ax.axvline(S_MAX, color=INK, linewidth=1, linestyle=":")
        ax.axhline(TAU_MAX, color=INK, linewidth=1, linestyle="--")
        ax.text(S_MAX, T_CAP + 0.1, " S_max", fontsize=6, color=INK, va="top")
        ax.set_xlim(0.9, STRETCH_CAP + 0.2)
        ax.set_ylim(-0.05, T_CAP + 0.1)
        ax.set_xlabel(f"Largest stretch (> {STRETCH_CAP:g} drawn at {STRETCH_CAP:g})")
        if col == 0:
            ax.set_ylabel("T(G')\n(every MILP-feasible candidate)")
    fig.suptitle(title, x=0.01, ha="left", fontsize=9)
    fig.tight_layout()
    fig.patch.set_facecolor(SURFACE)
    return fig


def tables(frame: pd.DataFrame, reference: dict, config: dict) -> list[str]:
    limit = config.get("max_changes")
    lines = [
        "Each τ on its own candidate space: the link sets inside that defender's "
        "local link set (built around its own history target)"
        + (f", at most {limit} links changed." if limit else "."),
        "",
        "Reference, the topology in force (G_0): "
        + "; ".join(
            f"the {tau} history plan targets {reference[tau]['target']} and does "
            f"{_pct(reference[tau]['damage_on_original'])}"
            for tau in TAUS
        )
        + ".",
        "",
        "## From link sets to safe candidates",
        "",
        "| Step | " + " | ".join(TAUS) + " |",
        "|---|---|---|",
    ]
    pools = {tau: space(frame, tau) for tau in TAUS}

    def inside(tau: str) -> pd.DataFrame:
        return frame[_is(frame[f"in_{tau}_L"])] if f"in_{tau}_L" in frame else frame

    def row(label: str, values) -> None:
        lines.append(f"| {label} | " + " | ".join(f"{v:,}" for v in values) + " |")

    row(
        "Link sets within transponder limits and link count",
        [len(inside(t)) for t in TAUS],
    )
    row("Allowed by the MILP's flow constraints", [len(pools[t]) for t in TAUS])
    passed = {t: p[_is(p.operational_passed)] for t, p in pools.items()}
    rejected = {t: p[~_is(p.operational_passed)] for t, p in pools.items()}
    row("Passed the operational filter", [len(passed[t]) for t in TAUS])
    row("Rejected by the operational filter", [len(rejected[t]) for t in TAUS])
    row(
        f"Safe (T <= {TAU_MAX:g}) and passed operational",
        [int(_is(passed[t][f"{t}_safe"]).sum()) for t in TAUS],
    )
    if all(rejected[t][f"{t}_T"].notna().any() for t in TAUS):
        row(
            f"Safe (T <= {TAU_MAX:g}) but rejected by the operational filter",
            [int(_is(rejected[t][f"{t}_safe"]).sum()) for t in TAUS],
        )
    reasons = sorted(
        {
            r
            for t in TAUS
            for x in rejected[t].operational_reasons.dropna()
            for r in x.split(";")
        }
    )
    lines += ["", f"Operational rejections were for: {', '.join(reasons) or 'none'}."]

    lines += [
        "",
        "## Candidates that passed the operational filter, by links changed",
        "",
        "| Changed | "
        + " | ".join(
            f"{t}: candidates | {t}: safe | {t}: median T | {t}: median fresh damage of safe"
            for t in TAUS
        )
        + " |",
        "|---|" + "---|" * (4 * len(TAUS)),
    ]
    sizes = sorted(set().union(*(set(passed[t].changes) for t in TAUS)))
    for k in sizes:
        cells = []
        for t in TAUS:
            group = passed[t][passed[t].changes == k]
            safe = group[_is(group[f"{t}_safe"])]
            cells += [
                f"{len(group):,}",
                f"{len(safe):,}",
                f"{group[f'{t}_T'].median():.2f}" if len(group) else "-",
                _pct(safe[f"{t}_fresh_damage"].median()) if len(safe) else "-",
            ]
        lines.append(f"| {int(k)} | " + " | ".join(cells) + " |")

    if all(rejected[t][f"{t}_T"].notna().any() for t in TAUS):
        lines += [
            "",
            "## τ-safe candidates the stretch limit rejects",
            "",
            f"Candidates rejected by the operational filter (all for stretch, S_max = "
            f"{S_MAX:g}) with T <= {TAU_MAX:g}, by their largest stretch. In "
            "brackets: how many of them leave the same attacker's fresh plan below "
            "its damage on G_0.",
            "",
            "| Largest stretch at most | " + " | ".join(TAUS) + " |",
            "|---|---|---|",
        ]
        for level in (*OVER, None):
            cells = []
            for t in TAUS:
                bad = rejected[t][_is(rejected[t][f"{t}_safe"])]
                if level is not None:
                    bad = bad[bad.max_stretch <= level]
                below = int(
                    (
                        bad[f"{t}_fresh_damage"] < reference[t]["damage_on_original"]
                    ).sum()
                )
                cells.append(f"{len(bad):,} ({below:,})")
            lines.append(
                f"| {'any' if level is None else level:} | " + " | ".join(cells) + " |"
            )
        lines += ["", "Share safe among those passed and those rejected:"]
        for t in TAUS:
            p, r = passed[t], rejected[t]
            lines.append(
                f"- {t}: {100 * _is(p[f'{t}_safe']).mean():.0f}% of passed, "
                f"{100 * _is(r[f'{t}_safe']).mean():.0f}% of rejected"
            )

    lines += [
        "",
        "## The MILP's sample against the whole population",
        "",
        "| τ | Sampled | Passed operational | Safe | Changes in sample | "
        "Safe in population |",
        "|---|---|---|---|---|---|",
    ]
    for t in TAUS:
        sample = pools[t][_is(pools[t][f"{t}_milp_sampled"])]
        ok = sample[_is(sample.operational_passed)]
        sizes = ", ".join(
            f"{int(k)}: {n}"
            for k, n in sample.changes.value_counts().sort_index().items()
        )
        lines.append(
            f"| {t} | {len(sample)} | {len(ok)} | {int(_is(ok[f'{t}_safe']).sum())} "
            f"| {sizes} | {int(_is(passed[t][f'{t}_safe']).sum()):,} |"
        )

    for t in TAUS:
        safe = passed[t][_is(passed[t][f"{t}_safe"])].sort_values(
            [f"{t}_fresh_damage", "changes"]
        )
        lines += [
            "",
            f"## Safe under {t} τ: the {SHOWN} with the lowest fresh damage",
            "",
            "Old / fresh: this τ's history plan and fresh plan on the candidate. "
            "Real attack: the traceroute plan that would run on the candidate "
            "(learned at epoch 0), then after it re-measures. Oracle fresh: what "
            "the benign-aware oracle gets on the candidate.",
            "",
            "| # | Changes | T | Old / fresh damage | Fresh target "
            "| Real attack, stale / re-measured | Oracle fresh | Largest stretch "
            "| MILP sampled |",
            "|---|---|---|---|---|---|---|---|---|",
        ]
        for i, (_, r) in enumerate(safe.head(SHOWN).iterrows(), 1):
            lines.append(
                f"| {i} | {_changes(r)} | {r[f'{t}_T']:.2f} "
                f"| {_pct(r[f'{t}_old_damage'])} / {_pct(r[f'{t}_fresh_damage'])} "
                f"| {r[f'{t}_fresh_target']} "
                f"| {_pct(r.traceroute_old_damage)} / {_pct(r.traceroute_fresh_damage)} "
                f"| {_pct(r.oracle_fresh_damage)} | {r.max_stretch:.2f} "
                f"| {'yes' if str(r[f'{t}_milp_sampled']).lower() == 'true' else 'no'} |"
            )
    return lines


def _changes(r) -> str:
    return " ".join(
        [f"+{x}" for x in str(r.added_links).split(";") if "-" in x]
        + [f"-{x}" for x in str(r.dropped_links).split(";") if "-" in x]
    )


def maps(frame: pd.DataFrame, out: Path, network: str) -> None:
    """The original and the listed safe candidates, with old and fresh plans."""
    from .. import candidates as cand
    from ..recon.inferred import edge_key
    from ..security import fresh_plans
    from ..studies import exhaustive_candidates as study
    from .fig_candidate_graphs import _attack_loads, _benign_util, _draw, _legend

    out.mkdir(parents=True, exist_ok=True)
    state = study.build_state(network)
    base = study.defenders()["traceroute"]
    routing, damage = base.routing, base.damage
    positions = {
        v: (d["Longitude"], d["Latitude"]) for v, d in state.original.nodes(data=True)
    }
    style()
    fig, axes = plt.subplots(1, 2, figsize=(9.5, 5.2))
    for ax, tau in zip(axes, TAUS, strict=True):
        plan = state.history[tau][-1].plan
        _draw(
            ax,
            state.original,
            positions,
            _benign_util(state.original, state.benign, routing),
            _attack_loads(state.original, plan, routing),
            plan,
            f"G_0 with the {tau} history plan (target {'-'.join(plan.target)}): "
            f"{_pct(state.history[tau][-1].own_damage)} lost",
        )
    _legend(fig, plt.Normalize(0, 1))
    fig.savefig(out / "original.png", dpi=200, bbox_inches="tight")
    plt.close(fig)
    current = {edge_key(u, v) for u, v in state.original.edges}
    for tau, defender in study.defenders().items():
        pool = space(frame, tau)
        passed = pool[_is(pool.operational_passed)]
        safe = passed[_is(passed[f"{tau}_safe"])].sort_values(
            [f"{tau}_fresh_damage", "changes"]
        )
        old = state.history[tau][-1].plan
        for i, (_, r) in enumerate(safe.head(SHOWN).iterrows(), 1):
            added = {
                edge_key(*x.split("-"))
                for x in str(r.added_links).split(";")
                if "-" in x
            }
            dropped = {
                edge_key(*x.split("-"))
                for x in str(r.dropped_links).split(";")
                if "-" in x
            }
            links = (current - dropped) | added
            graph = cand.build_topology(state.original, links, state.capacities)
            fresh = fresh_plans(
                graph,
                [old],
                state.benign,
                state.attack,
                routing,
                damage,
                defender.security,
                seed=study.EPOCH + 1,
            ).by_mechanism[old.mechanism]
            util = _benign_util(graph, state.benign, routing)
            fig, axes = plt.subplots(1, 2, figsize=(9.5, 5.2))
            for ax, plan, label, value in (
                (axes[0], old, "Old plan", r[f"{tau}_old_damage"]),
                (axes[1], fresh, "Fresh plan", r[f"{tau}_fresh_damage"]),
            ):
                _draw(
                    ax,
                    graph,
                    positions,
                    util,
                    _attack_loads(graph, plan, routing),
                    plan,
                    f"{label} (target {'-'.join(plan.target)}): {_pct(value)} lost",
                    added,
                    dropped,
                )
            fig.suptitle(
                f"Safe under {tau} τ, #{i}: T(G') = {r[f'{tau}_T']:.2f}   "
                f"changes: {_changes(r)}",
                fontsize=8,
            )
            _legend(fig, plt.Normalize(0, 1))
            fig.savefig(out / f"{tau}_safe_{i}.png", dpi=200, bbox_inches="tight")
            plt.close(fig)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("run", nargs="?", type=Path)
    args = parser.parse_args()
    run_dir = args.run or max(STUDY_DIR.glob("*/"), key=lambda p: p.stat().st_mtime)
    frame = pd.read_csv(run_dir / "candidates.csv", low_memory=False)
    reference = json.loads((run_dir / "reference.json").read_text())
    config = json.loads((run_dir / "config.json").read_text())
    config = config.get("config", config)
    limit = config.get("max_changes")
    network = config["network"]
    network = network["name"] if isinstance(network, dict) else network
    title = (
        f"{network}, epoch 1: every candidate (one_spare + no_link_loss, local link "
        f"set{f', at most {limit} changes' if limit else ''}), run {run_dir.name}"
    )
    synthetic = network == "synthetic10"
    name = f"exhaustive_{'' if synthetic else network + '_'}{run_dir.name}"
    save(figure(frame, reference, title), name, run_dir)
    lines = [f"# {title}", "", *tables(frame, reference, config), ""]
    (OUT_DIR / f"{name}.md").write_text("\n".join(lines))
    maps(frame, OUT_DIR / f"{name}_maps", network)
    print(OUT_DIR / f"{name}.md")


if __name__ == "__main__":
    main()
