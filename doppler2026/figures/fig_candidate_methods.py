"""Candidate pools by generation method: T(G'), stretch, and benign disruption by change size.

Reads a run of ``studies/candidate_methods.py`` (rule 6 in ``CLAUDE.md``) and
writes, per τ in ``TAUS`` (oracle against oracle, D35),
``out/methods_<network>_<run_id>_<τ>.pdf`` and
``.png``: one column per method, x = number of links changed (added plus
removed), rows:

1. Candidates by fate, stacked: safe (passed both filters), failed τ
   (T(G') > τ_max, Eq. 22), rejected by the operational filter for stretch
   (Eq. 17), or for another operational reason (MLU, connectivity). As in the
   epoch-by-epoch figure, with change size in place of the epoch.
2. T(G') of every candidate, whether the operational filter passed it or not
   (rejected ones in grey); τ_max drawn. Values above the axis are drawn at
   its top.
3. Largest stretch l(P')/l(P⁰) (Eq. 17), S_max drawn.
4. Mean extra distance of benign traffic over G_0 (km, demand-weighted,
   ECMP paths by share): what makes round trips slower.
5. Share of benign traffic on a longer path than on G_0.

A topology drawn more than once (in several repeats) is shown once per method.
A run covers one link space for the random methods (its ``space``: the local
L or all of E*); the output names include it. Doppler's MILP is the same in
both.

Also ``out/methods_<network>_<space>_<run_id>.pdf`` and ``.md``: one table
row per method, and per bucket for ``bucketed`` (pools, candidates, change sizes, filter outcomes, T, and benign
disruption, including traffic lost to or queued at overloaded links).

    python -m doppler2026.figures.fig_candidate_methods [RUN]

With no RUN, the newest run on surfNet.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.ticker import MaxNLocator

from ..results import RESULTS_ROOT
from .common import (
    INK,
    MUTED,
    SURFACE,
    save,
    save_table,
    save_table_pdf,
    style,
)

STUDY = "candidate_methods"
T_CAP = 2.0
"""Top of the T(G') axis; larger values are drawn at the top."""
STRETCH_CAP = 10.0
"""Top of the stretch axis; larger values are drawn at the top."""
TAUS = {"oracle": "Oracle-against-oracle τ (D35)"}
"""The τ drawn. Run ``first-2026-12-16`` also holds ``tau = traceroute`` rows
(τ between traceroute plans), which the user retired; they are not drawn."""
SPACE_LABELS = {"local": "local L", "expanded": "all of E*"}
METHOD_LABELS = {
    "doppler": "Doppler MILP\n(fewest changes, local L)",
    "random_draw": "Random draw\n({space}{limit})",
    "random_sign": "Random-sign MILP\n({space}{limit})",
    "bucketed": "Bucketed random-sign\n({space})",
    "random_local": "Random-sign MILP\n(local L)",
    "random_expanded": "Random-sign MILP\n(all of E*)",
}
"""Column order and titles; ``{space}`` is the run's link space. The last two
are the methods of run ``first-2026-12-16``, from before ``--space``."""


RANDOM_LIMIT: int | None = None
"""The run's ``random_max_changes`` (set by ``main``), shown in titles of the
random methods."""


def method_label(method: str, space: str | None) -> str:
    limit = f", 1-{RANDOM_LIMIT} changes" if RANDOM_LIMIT else ""
    return METHOD_LABELS[method].format(
        space=SPACE_LABELS.get(space, space), limit=limit
    )


FATES = ("safe", "failed τ", "stretch", "other operational")
FATE_COLORS = dict(
    zip(FATES, ("#257de0", "#f47230", "#00b894", "#f2a600"), strict=True)
)
"""Same fates and colours as ``fig_epoch_diagnostics``."""
PASSED = "#257de0"


def _bool(column: pd.Series) -> pd.Series:
    return column.astype("string").str.lower() == "true"


def _fate(row: pd.Series) -> str:
    if row.safe:
        return "safe"
    if row.operational_passed:
        return "failed τ"
    return (
        "stretch" if "stretch" in str(row.operational_reasons) else "other operational"
    )


def load(run_dir: Path) -> pd.DataFrame:
    frame = pd.read_csv(run_dir / "candidates.csv")
    for column in ("operational_passed", "security_passed", "safe"):
        frame[column] = _bool(frame[column])
    frame["fate"] = frame.apply(_fate, axis=1)
    return frame


def distinct(frame: pd.DataFrame) -> pd.DataFrame:
    """One row per method, τ, and topology (repeats can draw the same one)."""
    return frame.drop_duplicates(["method", "tau", "topology_id"])


def _jitter(n: int, seed: int = 0) -> np.ndarray:
    return np.random.default_rng(seed).uniform(-0.25, 0.25, n)


def figure(
    frame: pd.DataFrame, tau: str, reference: dict, title: str, space: str | None
) -> plt.Figure:
    style()
    methods = [m for m in METHOD_LABELS if m in set(frame.method)]
    data = distinct(frame[frame.tau == tau])
    fig, axes = plt.subplots(
        5, len(methods), figsize=(2.6 * len(methods) + 1.2, 9.0), sharey="row"
    )
    axes = np.asarray(axes).reshape(5, -1)
    tau_max = reference["tau_max"]
    s_max = reference["s_max"]
    for col, method in enumerate(methods):
        pool = data[data.method == method]
        x = pool.changes + _jitter(len(pool), col)
        passed = pool.operational_passed

        ax = axes[0, col]
        counts = (
            pool.groupby(["changes", "fate"])
            .size()
            .unstack(fill_value=0)
            .reindex(columns=list(FATES), fill_value=0)
        )
        bottom = np.zeros(len(counts))
        for fate in FATES:
            ax.bar(
                counts.index,
                counts[fate],
                bottom=bottom,
                width=0.8,
                color=FATE_COLORS[fate],
                edgecolor=SURFACE,
                linewidth=0.5,
                label=fate,
            )
            bottom += counts[fate].to_numpy()
        ax.set_title(method_label(method, space))

        def scatter(ax, values, cap=None, x=x, passed=passed):
            shown = values.clip(upper=cap) if cap else values
            ax.scatter(
                x[~passed],
                shown[~passed],
                s=8,
                color=MUTED,
                alpha=0.6,
                linewidths=0,
                label="rejected by operational filter",
            )
            ax.scatter(
                x[passed],
                shown[passed],
                s=8,
                color=PASSED,
                linewidths=0,
                label="passed operational filter",
            )

        ax = axes[1, col]
        scatter(ax, pool["T"], T_CAP)
        ax.axhline(tau_max, color=INK, linewidth=1, linestyle="--")
        ax.set_ylim(-0.05, T_CAP + 0.1)

        ax = axes[2, col]
        scatter(ax, pool.max_stretch, STRETCH_CAP)
        if s_max:
            ax.axhline(s_max, color=INK, linewidth=1, linestyle="--")
        ax.set_ylim(0.9, STRETCH_CAP + 0.4)

        ax = axes[3, col]
        scatter(ax, pool.extra_km)
        ax.axhline(0, color=INK, linewidth=0.5)

        ax = axes[4, col]
        scatter(ax, 100 * pool.longer_share)
        ax.set_ylim(-2, 102)
        ax.set_xlabel("Links changed (added + removed)")
        for row in range(5):
            axes[row, col].xaxis.set_major_locator(MaxNLocator(nbins=5, integer=True))

    labels = (
        "Candidates",
        f"T(G')\n(> {T_CAP:g} drawn at top)",
        f"Largest stretch\n(> {STRETCH_CAP:g} drawn at top)",
        "Mean extra distance\nof benign traffic (km)",
        "Benign traffic on a\nlonger path (%)",
    )
    for row, label in enumerate(labels):
        axes[row, 0].set_ylabel(label)
    for row, note in ((1, "τ_max"), (2, "S_max")):
        axes[row, -1].text(
            1.02,
            tau_max if row == 1 else s_max,
            note,
            transform=axes[row, -1].get_yaxis_transform(),
            fontsize=6,
            color=INK,
            va="center",
        )
    for row in (0, 1):
        handles, names = axes[row, 0].get_legend_handles_labels()
        axes[row, -1].legend(
            handles, names, loc="upper left", bbox_to_anchor=(1.12, 1.0)
        )
    fig.suptitle(title, x=0.01, ha="left", fontsize=9)
    fig.tight_layout()
    return fig


def _pct(value: float) -> str:
    return "-" if pd.isna(value) else f"{100 * value:.1f}%"


def _groups(frame: pd.DataFrame, pools: pd.DataFrame, space: str | None):
    """(label, candidates, pools) per method, and per bucket for ``bucketed``."""
    for method in METHOD_LABELS:
        data = frame[frame.method == method]
        made = pools[pools.method == method]
        if data.empty:
            continue
        label = method_label(method, space).replace("\n", " ")
        yield label, data, made
        if "bucket" in frame and method == "bucketed":
            for bucket in sorted(data.bucket.dropna().unique()):
                yield (
                    f"  bucket k = {bucket:g}",
                    data[data.bucket == bucket],
                    made[made.bucket == bucket],
                )


def summary(
    frame: pd.DataFrame, pools: pd.DataFrame, tau: str, space: str | None
) -> pd.DataFrame:
    rows = []
    frame = frame[frame.tau == tau]
    pools = pools[pools.tau.isin([tau, "both"])]
    for label, data, made in _groups(frame, pools, space):
        data = distinct(data)
        passed = data[data.operational_passed]
        rows.append(
            {
                "Method": label,
                "Pools": len(made),
                "Candidates (distinct)": len(data),
                "Links changed, median [min-max]": (
                    f"{data.changes.median():g} "
                    f"[{data.changes.min()}-{data.changes.max()}]"
                ),
                "Passed operational": len(passed),
                "τ-safe (T <= τ_max)": int(data.security_passed.sum()),
                "Safe (both filters)": int(data.safe.sum()),
                "τ-safe, rejected for stretch": int(
                    (
                        data.security_passed
                        & data.operational_reasons.astype(str).str.contains("stretch")
                    ).sum()
                ),
                "Lowest T (passed operational)": (
                    f"{passed['T'].min():.2f}" if len(passed) else "-"
                ),
                "Median T (all)": f"{data['T'].median():.2f}",
                "Median fresh damage": _pct(data.fresh_damage.median()),
                "Median extra km": f"{data.extra_km.median():.1f}",
                "Median traffic on longer path": _pct(data.longer_share.median()),
                "With benign loss": int((data.benign_loss > 1e-9).sum()),
                "Most traffic queued (> U_max)": _pct(data.congested_share.max()),
            }
        )
    return pd.DataFrame(rows)


def latest_run() -> Path:
    runs = sorted(
        (RESULTS_ROOT / "studies" / f"{STUDY}_surfNet").glob("*/candidates.csv"),
        key=lambda p: p.stat().st_mtime,
    )
    if not runs:
        raise SystemExit("No finished run of the study")
    return runs[-1].parent


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("run", nargs="?", type=Path)
    args = parser.parse_args()
    run_dir = args.run or latest_run()
    config = json.loads((run_dir / "config.json").read_text())["config"]
    reference = json.loads((run_dir / "reference.json").read_text())
    network = config["network"]
    frame = load(run_dir)
    pools = pd.read_csv(run_dir / "pools.csv")
    space = config.get("space")
    global RANDOM_LIMIT
    RANDOM_LIMIT = config.get("random_max_changes")
    name = f"methods_{network}_{space + '_' if space else ''}{run_dir.name}"
    scope = f"random methods on {SPACE_LABELS[space]}; " if space else ""
    for tau, label in TAUS.items():
        if tau not in set(frame.tau):
            continue
        target = reference["history"][tau]["target"]
        title = (
            f"{network}, epoch-1 candidate pools by method; {scope}{label}; "
            f"history target {target}; {config['repeats']} pools per method "
            f"({run_dir.name})"
        )
        save(figure(frame, tau, reference, title, space), f"{name}_{tau}", run_dir)
        table = summary(frame, pools, tau, space)
        caption = (
            f"{network}, epoch-1 candidate pools by generation method; {scope}"
            f"{label} ({run_dir.name}). Candidates counted once per method. "
            f"τ_max {reference['tau_max']:g}, S_max {reference['s_max']:g}. "
            "Fresh damage: the oracle's fresh plan on the candidate (G_0: "
            f"{100 * reference['history'][tau]['damage_on_original']:.1f}%). "
            "Extra km: demand-weighted mean path length of benign traffic minus "
            f"G_0's ({reference['original']['mean_km']:.0f} km); no attack."
        )
        save_table(table, name, caption)
        # Transposed for the page: one column per method (and bucket).
        wide = table.assign(
            Method=table["Method"].str.strip().str.replace(" (", "\n(", regex=False)
        )
        wide = wide.set_index("Method").T.reset_index(names="")
        save_table_pdf(wide, name, caption)


if __name__ == "__main__":
    main()
