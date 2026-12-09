"""Epoch by epoch: why Doppler moves or gets stuck, per network (§4.10-4.14).

For one study run, Doppler mode only, a figure with one column per network and
three rows, plus a Markdown table per network:

1. What happened to each epoch's candidates: safe (passed both filters),
   failed the security filter (T(G') > τ_max, Eq. 22), rejected by the
   operational filter for stretch (Eq. 17), or rejected for another
   operational reason (MLU, connectivity). Epochs where Doppler moved are
   marked.
2. T(G') of every candidate that reached the security filter, against τ_max;
   the selected candidate is ringed. Values above the plot are drawn at its top.
3. Damage of the running (stale) attack, next to what a freshly measured attack
   would do on the same topology (their ratio is the running τ, Eq. 1).

The table adds, for the candidate with the lowest T in each epoch, the history
plan that set its T (the largest τ over the history, Eq. 21) split into its
two parts: the old plan's damage on the candidate and a fresh plan's damage on
it. A high first part means the old plan still works there; a low second part
means even a fresh attacker does little, which also keeps τ high.

Reads ``epochs.csv``, ``candidates.csv``, and ``transferability.csv`` of a run
(rule 6 in ``CLAUDE.md``) and writes ``out/epochs_<study>_<run_id>.pdf``,
``.png``, and ``.md``. A study that is still running is drawn from the
networks that have finished, and the title says so.

    python -m doppler2026.figures.fig_epoch_diagnostics [RUN ...]

With no RUN, the spares + no-link-loss run in ``DEFAULT_RUN``.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import matplotlib.pyplot as plt
import pandas as pd

from ..results import RESULTS_ROOT
from ..studies.common import run_progress
from .common import (
    INK,
    MUTED,
    OUT_DIR,
    SURFACE,
    networks_in,
    read_run_csv,
    save,
    style,
)
from .table_run_summary import LABELS

DEFAULT_RUN = (
    RESULTS_ROOT
    / "studies"
    / "one_spare_no_link_loss_original"
    / "with-churn-2026-11-24"
)
TAU_MAX = 0.5
"""τ_max of the runs (D3); drawn as the threshold line."""
T_CAP = 2.0
"""Top of the T(G') axis; larger values are drawn at the top."""

FATES = ("safe", "failed τ", "stretch", "other operational")
"""Candidate fates, bottom to top of each bar."""
COLORS = dict(zip(FATES, ("#257de0", "#f47230", "#00b894", "#f2a600"), strict=True))
"""Reference palette slots 1-4 in fixed order (dataviz guidelines)."""
STALE, FRESH = "#257de0", "#f47230"


def _fate(row: pd.Series) -> str:
    if row.safe:
        return "safe"
    if row.operational_passed:
        return "failed τ"
    return (
        "stretch" if "stretch" in str(row.operational_reasons) else "other operational"
    )


def _load(run_dir: Path) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    epochs = read_run_csv(run_dir, "epochs.csv")
    candidates = read_run_csv(run_dir, "candidates.csv")
    transfers = read_run_csv(run_dir, "transferability.csv", low_memory=False)
    epochs = epochs[epochs["mode"] == "doppler"]
    candidates = candidates[candidates["mode"] == "doppler"].copy()
    transfers = transfers[
        (transfers["mode"] == "doppler") & (transfers.role == "security")
    ]
    candidates["fate"] = candidates.apply(_fate, axis=1)
    return epochs, candidates, transfers


def _binding(transfers: pd.DataFrame, network: str, epoch: int, topology: str):
    """The history comparison that set a candidate's T: the largest τ."""
    rows = transfers[
        (transfers.network == network)
        & (transfers.epoch == epoch)
        & (transfers.evaluated_on == topology)
    ]
    return None if rows.empty else rows.loc[rows.ratio.idxmax()]


def _percent(value) -> str:
    return "-" if pd.isna(value) else f"{100 * value:.1f}%"


def table(epochs, candidates, transfers, network: str) -> list[str]:
    """Markdown lines for one network."""
    lines = [
        f"### {network}",
        "",
        "| Epoch | Candidates | Only remove / add links | Rejected for stretch "
        "| Passed operational | Best T (old plan / fresh plan damage) | Safe | Move "
        "| Running τ | Running damage (fresh) |",
        "|" + "---|" * 10,
    ]
    for _, e in epochs[epochs.network == network].sort_values("epoch").iterrows():
        pool = candidates[
            (candidates.network == network) & (candidates.epoch == e.epoch)
        ]
        moved = e.transition_added + e.transition_removed > 0
        move = f"+{e.transition_added} / -{e.transition_removed}" if moved else "-"
        running = (
            "-"
            if pd.isna(e.stale_transferability)
            else f"{e.stale_transferability:.2f}"
        )
        damage = (
            "-"
            if pd.isna(e.stale_benign_loss)
            else f"{_percent(e.stale_benign_loss)} ({_percent(e.fresh_benign_loss)})"
        )
        if pool.empty:
            lines.append(
                f"| {e.epoch} | none (no history yet) | | | | | | {move} "
                f"| {running} | {damage} |"
            )
            continue
        passed = pool[pool.operational_passed]
        best = "-"
        if not passed.empty:
            top = passed.loc[passed.transferability.idxmin()]
            bind = _binding(transfers, network, e.epoch, top.topology_id)
            parts = (
                ""
                if bind is None
                else f" ({_percent(bind.numerator)} / {_percent(bind.denominator)})"
            )
            best = f"{top.transferability:.2f}{parts}"
        removal = int((pool.added == 0).sum())
        lines.append(
            f"| {e.epoch} | {len(pool)} ({e.pool_status}) "
            f"| {removal} / {len(pool) - removal} "
            f"| {int((pool.fate == 'stretch').sum())} | {len(passed)} | {best} "
            f"| {int(pool.safe.sum())} | {move} | {running} | {damage} |"
        )
    return [*lines, ""]


def figure(epochs, candidates, networks: list[str], title: str) -> plt.Figure:
    style()
    fig, axes = plt.subplots(
        3, len(networks), figsize=(2.3 * len(networks), 6.4), sharex=True
    )
    axes = axes.reshape(3, -1)
    for col, network in enumerate(networks):
        ep = epochs[epochs.network == network].sort_values("epoch")
        pool = candidates[candidates.network == network]
        counts = (
            pool.groupby(["epoch", "fate"])
            .size()
            .unstack(fill_value=0)
            .reindex(index=ep.epoch, columns=list(FATES), fill_value=0)
        )
        ax = axes[0, col]
        bottom = pd.Series(0, index=counts.index)
        for fate in FATES:
            ax.bar(
                counts.index,
                counts[fate],
                bottom=bottom,
                width=0.7,
                color=COLORS[fate],
                edgecolor=SURFACE,
                linewidth=1,
                label=fate,
            )
            bottom += counts[fate]
        moved = ep[ep.transition_added + ep.transition_removed > 0]
        ax.scatter(
            moved.epoch,
            bottom.reindex(moved.epoch).fillna(0) + 3,
            marker="v",
            s=18,
            color=INK,
            linewidths=0,
            label="Doppler moved",
            zorder=3,
        )
        ax.set_title(network)
        ax.set_ylim(0, max(55, bottom.max() * 1.15))
        if col == 0:
            ax.set_ylabel("Candidates")

        ax = axes[1, col]
        passed = pool[pool.operational_passed]
        shown = passed.transferability.clip(upper=T_CAP)
        ax.scatter(passed.epoch, shown, s=10, color=MUTED, linewidths=0, zorder=2)
        chosen = passed[passed.selected]
        ax.scatter(
            chosen.epoch,
            chosen.transferability.clip(upper=T_CAP),
            s=40,
            facecolors="none",
            edgecolors=INK,
            linewidths=1,
            zorder=3,
            label="selected",
        )
        ax.axhline(TAU_MAX, color=INK, linewidth=1, linestyle="--")
        ax.text(
            ep.epoch.max() + 0.4,
            TAU_MAX,
            "τ_max",
            fontsize=6,
            color=INK,
            va="center",
            ha="left",
            clip_on=False,
        )
        ax.set_ylim(-0.05, T_CAP + 0.1)
        if col == 0:
            ax.set_ylabel(f"T(G') of candidates\n(> {T_CAP:g} drawn at top)")

        ax = axes[2, col]
        attacked = ep.dropna(subset=["stale_benign_loss"])
        ax.plot(
            attacked.epoch,
            100 * attacked.stale_benign_loss,
            color=STALE,
            marker="o",
            markersize=3,
            label="running (stale) attack",
        )
        ax.plot(
            attacked.epoch,
            100 * attacked.fresh_benign_loss,
            color=FRESH,
            marker="s",
            markersize=3,
            linestyle="--",
            label="fresh attack",
        )
        ax.set_ylim(bottom=0)
        ax.set_xlabel("Epoch")
        if col == 0:
            ax.set_ylabel("Benign traffic lost (%)")
    for row in range(3):
        handles, labels = axes[row, 0].get_legend_handles_labels()
        if row == 1:
            handles, labels = axes[row, 0].get_legend_handles_labels()
        if handles:
            axes[row, -1].legend(
                handles, labels, loc="upper left", bbox_to_anchor=(1.12, 1.0)
            )
    fig.suptitle(title, x=0.01, ha="left", fontsize=9)
    fig.tight_layout()
    return fig


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("runs", nargs="*", type=Path, help="study run folders")
    args = parser.parse_args()
    for run_dir in args.runs or [DEFAULT_RUN]:
        study = json.loads((run_dir / "config.json").read_text())["config"]["study"]
        progress = run_progress(run_dir)
        title = (
            f"{LABELS.get(study, study)}: Doppler epoch by epoch ({run_dir.name}"
            + (f"; {progress}" if progress else "")
            + ")"
        )
        epochs, candidates, transfers = _load(run_dir)
        networks = networks_in(epochs)
        if not networks:
            print(f"{run_dir}: no Doppler run has finished yet")
            continue
        name = f"epochs_{study}_{run_dir.name}"
        save(figure(epochs, candidates, networks, title), name, run_dir)
        lines = [
            f"# {title}",
            "",
            "Best T: the lowest T(G') among candidates that passed the operational "
            "filter; in brackets the old plan's damage on it and a fresh plan's "
            "damage on it, for the history plan that set T. Safe: T <= "
            f"{TAU_MAX:g}. Running τ and damage: the attack running in the epoch "
            "(fresh attack in brackets). Damage is the share of benign traffic lost.",
            "",
        ]
        for network in networks:
            lines += table(epochs, candidates, transfers, network)
        (OUT_DIR / f"{name}.md").write_text("\n".join(lines))
        print(OUT_DIR / f"{name}.md")


if __name__ == "__main__":
    main()
