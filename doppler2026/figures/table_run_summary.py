"""One summary table per study run: static, Doppler, and churn per network.

The same layout for the baseline and for every variant, so their tables can be
read side by side: per network, the static network's mean stale damage, then
Doppler's and churn's links (first -> last, with the lowest count when it
differs), Doppler's number of moves, and each mode's mean stale damage, plus
an average row (each network counts equally).

Doppler and churn come from the run itself, so for a variant they run under the
variant's constraints. A variant run has no static mode (static does not depend
on Doppler's settings), so static comes from ``--baseline``, cut to the run's
number of epochs. Mean stale damage is ``mean_stale_loss`` of
``studies.common.comparison_row``: the mean share of benign traffic lost to the
running attack over the epochs with an attack.

Reads ``epochs.csv`` and ``config.json`` of each run (rule 6 in ``CLAUDE.md``)
and writes ``out/summary_<study>_<run_id>.md`` and ``.tex``.

    python -m doppler2026.figures.table_run_summary [RUN ...] [--baseline RUN]

With no RUN, the baseline and the variant runs in ``DEFAULT_RUNS`` that exist.
"""

from __future__ import annotations

import argparse
import json
import statistics
from pathlib import Path

import pandas as pd

from ..results import RESULTS_ROOT
from ..studies.common import _epoch_rows, comparison_row
from .common import networks_in, save_table

STUDIES = RESULTS_ROOT / "studies"
BASELINE = STUDIES / "baseline_original" / "baseline-2026-11-24"
DEFAULT_RUNS = (
    BASELINE,
    STUDIES / "no_link_loss_original" / "with-churn-2026-11-24",
    STUDIES / "one_spare_original" / "with-churn-2026-11-24",
    STUDIES / "one_spare_no_link_loss_original" / "with-churn-2026-11-24",
    STUDIES / "stretch_slack_one_spare_no_link_loss_original" / "first-2026-11-24",
)
LABELS = {
    "baseline_original": "Current Doppler (baseline)",
    "no_link_loss_original": "Variant: no_link_loss",
    "one_spare_original": "Variant: one_spare",
    "one_spare_no_link_loss_original": "Variant: one_spare + no_link_loss",
    "stretch_slack_one_spare_no_link_loss_original": (
        "Variant: stretch_slack (1,000 km) + one_spare + no_link_loss"
    ),
}
"""Table titles by study; other studies are titled by their study name."""


def _percent(value: float | None) -> str:
    return "-" if value is None else f"{100 * value:.1f}%"


def _links(rows: list[dict]) -> str:
    links = [int(row["links"]) for row in rows]
    text = f"{links[0]} → {links[-1]}"
    return text if min(links) == links[-1] else f"{text} (lowest {min(links)})"


def summary_table(run_dir: Path, baseline_dir: Path) -> pd.DataFrame:
    """The table for one run, with an average row last."""
    own = _epoch_rows(run_dir)
    reference = _epoch_rows(baseline_dir)
    epochs = max(int(row["epoch"]) for rows in own.values() for row in rows) + 1
    networks = networks_in(pd.DataFrame({"network": [n for n, _ in own]}))
    records = []
    for network in networks:
        static = own.get((network, "static")) or [
            row for row in reference[(network, "static")] if int(row["epoch"]) < epochs
        ]
        doppler, churn = own[(network, "doppler")], own[(network, "churn")]
        records.append(
            {
                "network": network,
                "static": comparison_row(network, "static", static)["mean_stale_loss"],
                "doppler_links": _links(doppler),
                "moves": comparison_row(network, "doppler", doppler)["moves"],
                "doppler": comparison_row(network, "doppler", doppler)[
                    "mean_stale_loss"
                ],
                "churn_links": _links(churn),
                "churn": comparison_row(network, "churn", churn)["mean_stale_loss"],
            }
        )
    rows = [
        {
            "Network": r["network"],
            "Static mean damage": _percent(r["static"]),
            "Doppler links": r["doppler_links"],
            "Doppler moves": str(r["moves"]),
            "Doppler mean damage": _percent(r["doppler"]),
            "Churn links": r["churn_links"],
            "Churn mean damage": _percent(r["churn"]),
        }
        for r in records
    ]

    def mean(key: str) -> float:
        return statistics.fmean(r[key] for r in records)

    rows.append(
        {
            "Network": "Average",
            "Static mean damage": _percent(mean("static")),
            "Doppler links": "",
            "Doppler moves": f"{mean('moves'):.1f}",
            "Doppler mean damage": _percent(mean("doppler")),
            "Churn links": "",
            "Churn mean damage": _percent(mean("churn")),
        }
    )
    return pd.DataFrame(rows)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("runs", nargs="*", type=Path, help="study run folders")
    parser.add_argument("--baseline", type=Path, default=BASELINE)
    args = parser.parse_args()
    runs = args.runs or [run for run in DEFAULT_RUNS if (run / "epochs.csv").exists()]
    for run_dir in runs:
        study = json.loads((run_dir / "config.json").read_text())["config"]["study"]
        epochs = 1 + max(
            int(row["epoch"]) for rows in _epoch_rows(run_dir).values() for row in rows
        )
        caption = (
            f"{LABELS.get(study, study)}. Run {study}/{run_dir.name}, {epochs} "
            "epochs. Doppler and churn from this run; static from "
            f"{args.baseline.parent.name}/{args.baseline.name}. Mean damage: mean "
            "share of benign traffic lost to the running attack over the epochs "
            "with an attack."
        )
        name = f"summary_{study}_{run_dir.name}"
        save_table(summary_table(run_dir, args.baseline), name, caption)
        print(f"out/{name}.md")


if __name__ == "__main__":
    main()
