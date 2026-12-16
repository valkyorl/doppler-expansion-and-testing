"""T(G') against links changed, every generation method on one plot.

Reads a run of ``studies/candidate_methods.py`` (rule 6 in ``CLAUDE.md``) and
writes ``out/methods_tau_<network>_<space>_<run_id>.pdf``, ``.png``, and
``.md``. Three panels, one per stretch treatment of the operational filter
(§4.6-4.7, Eq. 17), applied afterwards to the stored ``max_stretch``:

1. S_max = 3, the filter as Doppler runs it (D5, D19): only candidates that
   passed it.
2. S_max = 6 (the user's choice, 2026-12-16): the same filter with the
   stretch limit raised. An analysis view only; Doppler is unchanged.
3. Stretch not considered: every candidate that passes the filter's other
   checks (MLU, connectivity).

In each panel, for each method: the candidates as faint points (x jittered),
the median T at each number of links changed (line) and its 25th-75th
percentile band, drawn where at least ``MIN_N`` candidates have that size.
τ_max is dashed. A candidate drawn in several repeats counts once per method.

The stored ``max_stretch`` is the ratio l(P')/l(P⁰) of Eq. 17, and the runs
use no stretch slack, so the refilter is exact.

    python -m doppler2026.figures.fig_methods_tau [RUN ...]

With no RUN, the ``draw-local-2026-12-16`` and ``draw-expanded-2026-12-16`` runs.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from ..results import RESULTS_ROOT
from .common import INK, OUT_DIR, legend_above, save, style
from .fig_candidate_methods import SPACE_LABELS, distinct, load

STUDY_DIR = RESULTS_ROOT / "studies" / "candidate_methods_surfNet"
DEFAULT_RUNS = ("draw-local-2026-12-16", "draw-expanded-2026-12-16")
TAU = "oracle"
STRETCH_VIEWS = (
    ("S_max = 3 (as Doppler runs)", 3.0),
    ("S_max = 6", 6.0),
    ("Stretch not considered", None),
)
METHODS = {
    "doppler": ("Doppler MILP (local L)", "#257de0", "o"),
    "random_draw": ("Random draw", "#f47230", "s"),
    "bucketed": ("Bucketed random-sign", "#00b894", "D"),
}
"""Label, colour (reference palette slots 1-3, fixed order), marker."""
MIN_N = 3
"""Fewest candidates of one size for a median and band to be drawn."""
T_CAP = 1.5
"""Top of the T axis; larger values are drawn at the top."""


def passes(frame: pd.DataFrame, s_max: float | None) -> pd.Series:
    """The operational filter with stretch limit ``s_max`` (None: no limit)."""
    other = (
        frame.operational_reasons.fillna("")
        .astype(str)
        .map(lambda r: not [x for x in r.split(";") if x and x != "stretch"])
    )
    if s_max is None:
        return other
    return other & (frame.max_stretch <= s_max + 1e-9)


def per_size(data: pd.DataFrame) -> pd.DataFrame:
    g = data.groupby("changes")["T"]
    out = pd.DataFrame(
        {
            "n": g.size(),
            "median": g.median(),
            "q25": g.quantile(0.25),
            "q75": g.quantile(0.75),
        }
    )
    return out[out.n >= MIN_N]


def figure(frame: pd.DataFrame, title: str, tau_max: float, space: str):
    style()
    fig, axes = plt.subplots(1, 3, figsize=(11, 3.9), sharey=True)
    rng = np.random.default_rng(0)
    rows = []
    for ax, (view, s_max) in zip(axes, STRETCH_VIEWS, strict=True):
        for method, (label, color, marker) in METHODS.items():
            data = frame[(frame.method == method) & passes(frame, s_max)]
            if method != "doppler":
                label = f"{label} ({SPACE_LABELS.get(space, space)})"
            safe = int((data["T"] <= tau_max).sum())
            rows.append((view, label, len(data), safe))
            if data.empty:
                continue
            x = data.changes + rng.uniform(-0.15, 0.15, len(data))
            ax.scatter(
                x,
                data["T"].clip(upper=T_CAP),
                s=5,
                color=color,
                alpha=0.18,
                linewidths=0,
            )
            stats = per_size(data)
            ax.fill_between(
                stats.index, stats.q25, stats.q75, color=color, alpha=0.18, lw=0
            )
            ax.plot(
                stats.index,
                stats["median"],
                color=color,
                marker=marker,
                markersize=4,
                label=f"{label}: median, 25-75% band",
            )
        ax.axhline(tau_max, color=INK, linewidth=1, linestyle="--")
        ax.text(16.6, tau_max, "τ_max", fontsize=6, color=INK, va="center")
        ax.set_title(view)
        ax.set_xlabel("Links changed (added + removed)")
        ax.set_xticks([1, 2, 4, 8, 12, 16])
        ax.set_xlim(0.3, 16.7)
        ax.set_ylim(-0.03, T_CAP + 0.05)
    axes[0].set_ylabel(f"T(G')  (> {T_CAP:g} drawn at top)")
    legend_above(fig, axes[0])
    fig.suptitle(title, x=0.01, ha="left", fontsize=9, y=1.08)
    return fig, rows


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("runs", nargs="*", type=Path)
    args = parser.parse_args()
    for run_dir in args.runs or [STUDY_DIR / r for r in DEFAULT_RUNS]:
        config = json.loads((run_dir / "config.json").read_text())["config"]
        reference = json.loads((run_dir / "reference.json").read_text())
        network, space = config["network"], config.get("space")
        frame = distinct(load(run_dir))
        frame = frame[frame.tau == TAU]
        title = (
            f"{network}, epoch 1: T(G') against links changed, by generation "
            f"method; random methods on {SPACE_LABELS.get(space, space)}; "
            f"oracle-against-oracle τ (D35) ({run_dir.name})"
        )
        fig, rows = figure(frame, title, reference["tau_max"], space)
        name = f"methods_tau_{network}_{space}_{run_dir.name}"
        save(fig, name, run_dir)
        lines = [
            f"# {title}",
            "",
            f"Median and band drawn where a method has at least {MIN_N} "
            "candidates of one size. Safe here: T <= τ_max among the candidates "
            "the panel's filter keeps.",
            "",
            "| Stretch treatment | Method | Candidates kept | Safe |",
            "|---|---|---|---|",
            *(f"| {v} | {m} | {n} | {s} |" for v, m, n, s in rows),
        ]
        (OUT_DIR / f"{name}.md").write_text("\n".join(lines) + "\n")
        print(OUT_DIR / f"{name}.md")


if __name__ == "__main__":
    main()
