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
A study still running is tabled from the runs that have finished: unfinished
modes read "(running)", and the average covers only networks where every mode
has finished (the caption says so).
"""

from __future__ import annotations

import argparse
import json
import statistics
from pathlib import Path

import pandas as pd

from ..results import RESULTS_ROOT
from ..studies.common import _epoch_rows, comparison_row, run_files, run_progress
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
    "oracle_history_one_spare_no_link_loss_original": (
        "Variant: oracle_history + one_spare + no_link_loss"
    ),
    "stretch_slack_one_spare_no_link_loss_original": (
        "Variant: stretch_slack (1,000 km) + one_spare + no_link_loss"
    ),
}
"""Table titles by study; other studies are titled by their study name."""


RUNNING = "(running)"
"""Cell text for a mode that has not finished in a study still running."""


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
            row
            for row in reference.get((network, "static"), [])
            if int(row["epoch"]) < epochs
        ]
        doppler, churn = own.get((network, "doppler")), own.get((network, "churn"))
        records.append(
            {
                "network": network,
                "static": comparison_row(network, "static", static)["mean_stale_loss"]
                if static
                else None,
                "doppler_links": _links(doppler) if doppler else None,
                "moves": comparison_row(network, "doppler", doppler)["moves"]
                if doppler
                else None,
                "doppler": comparison_row(network, "doppler", doppler)[
                    "mean_stale_loss"
                ]
                if doppler
                else None,
                "churn_links": _links(churn) if churn else None,
                "churn": comparison_row(network, "churn", churn)["mean_stale_loss"]
                if churn
                else None,
            }
        )
    rows = [
        {
            "Network": r["network"],
            "Static mean damage": _percent(r["static"]),
            "Doppler links": r["doppler_links"] or RUNNING,
            "Doppler moves": RUNNING if r["moves"] is None else str(r["moves"]),
            "Doppler mean damage": _percent(r["doppler"])
            if r["doppler_links"]
            else RUNNING,
            "Churn links": r["churn_links"] or RUNNING,
            "Churn mean damage": _percent(r["churn"]) if r["churn_links"] else RUNNING,
        }
        for r in records
    ]
    # The average covers only networks where every mode has finished, so that
    # its columns are averages over the same networks.
    done = [r for r in records if r["doppler_links"] and r["churn_links"]]
    if not done:
        return pd.DataFrame(rows)
    label = "Average" if len(done) == len(records) else f"Average ({len(done)} finished)"

    def mean(key: str) -> float | None:
        values = [r[key] for r in done if r[key] is not None]
        return statistics.fmean(values) if values else None

    rows.append(
        {
            "Network": label,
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
    runs = args.runs or [r for r in DEFAULT_RUNS if run_files(r, "epochs.csv")]
    for run_dir in runs:
        study = json.loads((run_dir / "config.json").read_text())["config"]["study"]
        epochs = 1 + max(
            int(row["epoch"]) for rows in _epoch_rows(run_dir).values() for row in rows
        )
        progress = run_progress(run_dir)
        partial = (
            f" ({progress}; the average covers the networks where every mode "
            "has finished)"
            if progress
            else ""
        )
        caption = (
            f"{LABELS.get(study, study)}. Run {study}/{run_dir.name}, {epochs} "
            f"epochs{partial}. Doppler and churn from this run; static from "
            f"{args.baseline.parent.name}/{args.baseline.name}. Mean damage: mean "
            "share of benign traffic lost to the running attack over the epochs "
            "with an attack."
        )
        name = f"summary_{study}_{run_dir.name}"
        save_table(summary_table(run_dir, args.baseline), name, caption)
        print(f"out/{name}.md")


if __name__ == "__main__":
    main()
