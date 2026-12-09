"""Shared runners for the studies.

``run_study`` runs the controller (§4.14) on one synthetic network in several
modes and prints one summary line per epoch. ``run_layout_study`` does the
same over several networks (synthetic layouts or Topology Zoo networks by
name), in parallel, and adds one summary row per network and mode plus the
average over networks. Both write the summaries and the full
controller output (``docs/results_schema.md``) to
``data/results/doppler2026/studies/<study>/<run_id>/``.
``compare_with_baseline`` sets a variant's run beside a baseline run.
``run_layout_study`` writes each run to ``runs/<network>_<mode>/`` as it
finishes and keeps ``status.json`` current (``docs/results_schema.md``).
"""

from __future__ import annotations

import argparse
import csv
import dataclasses
import json
import multiprocessing
import statistics
from collections.abc import Sequence
from concurrent.futures import ProcessPoolExecutor, as_completed
from datetime import UTC, datetime
from pathlib import Path

from ..controller import ControllerConfig, DefenderConfig, run
from ..results import new_run_dir, write_config, write_csv, write_jsonl
from ..synthetic import TOPOLOGY_DIR, SyntheticConfig, ensure
from ..topology import REPO_ROOT

COLUMNS = {
    "epoch": "epoch",
    "links": "links",
    "transition_added": "added",
    "transition_removed": "removed",
    "safe": "safe",
    "stale_transferability": "stale_tau",
    "selected_transferability": "selected_T",
    "current_mlu": "mlu",
    "current_max_stretch": "max_stretch",
    "current_mean_stretch": "mean_stretch",
    "stale_benign_loss": "stale_loss",
}
"""Controller column -> summary column, in print order."""


def summary_row(mode: str, epoch: dict) -> dict:
    return {"mode": mode, **{new: epoch.get(old) for old, new in COLUMNS.items()}}


def _fmt(value) -> str:
    if value is None or value != value:  # None or NaN
        return "-"
    if isinstance(value, float):
        return f"{value:.3f}"
    return str(value)


def _config(
    network: SyntheticConfig | str,
    epochs: int,
    mode: str,
    defender: DefenderConfig | None = None,
) -> ControllerConfig:
    """A synthetic network from ``topologies/``, or a Topology Zoo network by name."""
    synthetic = isinstance(network, SyntheticConfig)
    return ControllerConfig(
        network=network.name if synthetic else network,
        topology_dir=str(TOPOLOGY_DIR.relative_to(REPO_ROOT)) if synthetic else None,
        epochs=epochs,
        mode=mode,
        defender=defender or DefenderConfig(),
    )


def layout_summary(network: str, mode: str, epochs: Sequence[dict]) -> dict:
    """One layout and mode: how far it sparsified and what the attack did.

    ``end_links`` is the link count in force during the last epoch; a move
    chosen in that epoch has not taken effect yet, but it is counted in
    ``moves``, ``added``, and ``removed``.
    """
    links = [row["links"] for row in epochs]
    moved = [
        row["epoch"]
        for row in epochs
        if row["transition_added"] + row["transition_removed"] > 0
    ]
    losses = [row["stale_benign_loss"] for row in epochs if "stale_benign_loss" in row]
    return {
        "network": network,
        "mode": mode,
        "start_links": links[0],
        "end_links": links[-1],
        "lowest_links": min(links),
        "links_lost": links[0] - links[-1],
        "moves": len(moved),
        "last_move": moved[-1] if moved else None,
        "added": sum(row["transition_added"] for row in epochs),
        "removed": sum(row["transition_removed"] for row in epochs),
        "first_stale_loss": losses[0] if losses else None,
        "last_stale_loss": losses[-1] if losses else None,
        "max_stale_loss": max(losses) if losses else None,
        "max_mlu": max(row["current_mlu"] for row in epochs),
        "max_stretch": max(row["current_max_stretch"] for row in epochs),
    }


def layout_averages(rows: Sequence[dict]) -> list[dict]:
    """Mean of each ``layout_summary`` number over the layouts, per mode.

    ``last_move`` is left out: layouts that never moved have none.
    """
    averages = []
    for mode in dict.fromkeys(row["mode"] for row in rows):
        group = [row for row in rows if row["mode"] == mode]
        average = {"mode": mode, "layouts": len(group)}
        for key in group[0]:
            if key in ("network", "mode", "last_move"):
                continue
            values = [row[key] for row in group if row[key] is not None]
            average[key] = sum(values) / len(values) if values else None
        averages.append(average)
    return averages


def _number(value) -> float | None:
    """A result value as a float; empty, ``None``, and NaN become ``None``."""
    if value is None or value == "":
        return None
    number = float(value)
    return None if number != number else number


def comparison_row(network: str, config: str, epochs: Sequence[dict]) -> dict:
    """One layout under one configuration, from its ``epochs.csv`` rows.

    Damage and τ cover the epochs with an attack. ``mean_stale_loss`` weights
    those epochs equally. No-attack loss is benign loss without any attack;
    transition loss is the worst intermediate state of any transition.
    """

    def values(key: str) -> list[float]:
        found = (_number(row.get(key)) for row in epochs)
        return [v for v in found if v is not None]

    links = values("links")
    losses = values("stale_benign_loss")
    taus = values("stale_transferability")
    added, removed = values("transition_added"), values("transition_removed")
    return {
        "network": network,
        "mode": config,
        "end_links": links[-1],
        "lowest_links": min(links),
        "moves": sum(a + r > 0 for a, r in zip(added, removed, strict=True)),
        "mean_stale_loss": statistics.fmean(losses) if losses else None,
        "max_stale_loss": max(losses, default=None),
        "median_stale_tau": statistics.median(taus) if taus else None,
        "max_no_attack_loss": max(values("benign_loss_no_attack"), default=None),
        "max_transition_loss": max(
            values("transition_worst_benign_loss"), default=None
        ),
        "max_mlu": max(values("current_mlu")),
        "max_stretch": max(values("current_max_stretch")),
        "disconnecting_transitions": sum(
            str(row.get("transition_always_connected")) == "False" for row in epochs
        ),
    }


def run_files(run_dir: Path, name: str) -> list[Path]:
    """Where a run's ``name`` file (e.g. ``epochs.csv``) is, finished or not.

    The combined file once the study is complete; before that, the copy in each
    finished run's ``runs/<network>_<mode>/`` folder. Empty if nothing has
    finished yet.
    """
    if (run_dir / name).exists():
        return [run_dir / name]
    return sorted((run_dir / "runs").glob(f"*/{name}"))


def run_progress(run_dir: Path) -> str:
    """``""`` for a complete run (or one without ``status.json``), else a note
    such as ``"partial: 4 of 5 runs finished"`` for titles and captions."""
    path = run_dir / "status.json"
    if (run_dir / "epochs.csv").exists() or not path.exists():
        return ""
    status = json.loads(path.read_text())
    return f"partial: {len(status['finished'])} of {status['runs']} runs finished"


def _epoch_rows(run_dir: Path) -> dict[tuple[str, str], list[dict]]:
    rows = []
    for path in run_files(run_dir, "epochs.csv"):
        with open(path, newline="") as handle:
            rows += list(csv.DictReader(handle))
    grouped: dict[tuple[str, str], list[dict]] = {}
    for row in rows:
        grouped.setdefault((row["network"], row["mode"]), []).append(row)
    return grouped


def compare_with_baseline(run_dir: Path, baseline_dir: Path, name: str) -> None:
    """Write a variant's run beside the baseline's three modes.

    Per network: ``static``, ``doppler_current``, and ``churn_current`` from the
    baseline, then one row per mode the variant ran in, labelled
    ``<mode>_<name>`` (for example ``churn_no_link_loss``: churn under the
    variant's constraints). The baseline is cut to the variant's number of
    epochs, so a short run is compared with the same epochs of the reference.
    """
    variant = _epoch_rows(run_dir)
    baseline = _epoch_rows(baseline_dir)
    epochs = max(int(row["epoch"]) for rows in variant.values() for row in rows) + 1
    labels = {
        "static": "static",
        "doppler": "doppler_current",
        "churn": "churn_current",
    }
    rows = []
    for network in dict.fromkeys(network for network, _ in variant):
        for mode, label in labels.items():
            reference = baseline[(network, mode)]
            cut = [row for row in reference if int(row["epoch"]) < epochs]
            rows.append(comparison_row(network, label, cut))
        for (other, mode), own in variant.items():
            if other == network:
                rows.append(comparison_row(network, f"{mode}_{name}", own))
    averages = layout_averages(rows)
    write_csv(run_dir, "comparison.csv", rows)
    write_csv(run_dir, "comparison_averages.csv", averages)
    print("== comparison, average over layouts", flush=True)
    for average in averages:
        print("  ".join(f"{k}={_fmt(v)}" for k, v in average.items()), flush=True)


def _write_status(run_dir: Path, status: dict) -> None:
    """``status.json``: how many runs, which have finished, and whether all did."""
    (run_dir / "status.json").write_text(json.dumps(status, indent=2) + "\n")


def _write_run(run_dir: Path, config: ControllerConfig, result) -> str:
    """One finished run's files in ``runs/<network>_<mode>/``; returns that name."""
    name = f"{config.network}_{config.mode}"
    folder = run_dir / "runs" / name
    folder.mkdir(parents=True, exist_ok=True)
    write_csv(folder, "epochs.csv", result.epochs)
    write_csv(folder, "candidates.csv", result.candidates)
    write_csv(folder, "transferability.csv", result.transferability)
    write_jsonl(
        folder,
        "transitions.jsonl",
        [{"mode": config.mode, **t} for t in result.transitions],
    )
    write_csv(
        folder,
        "summary.csv",
        [
            {"network": config.network, **summary_row(config.mode, row)}
            for row in result.epochs
        ],
    )
    return name


def run_layout_study(
    study: str,
    networks: Sequence[SyntheticConfig | str],
    epochs: int,
    modes: Sequence[str],
    description: str,
    jobs: int = 6,
    defender: DefenderConfig | None = None,
) -> Path:
    """Command-line entry point of a study over several networks.

    ``networks`` are synthetic layouts or Topology Zoo network names.

    Each run is its own process, so results do not depend on ``--jobs``.
    ``defender`` replaces the default Doppler settings (for a variant). Returns
    the run folder.
    """
    parser = argparse.ArgumentParser(description=description)
    parser.add_argument("--run-id")
    parser.add_argument("--epochs", type=int, default=epochs)
    parser.add_argument("--jobs", type=int, default=jobs)
    args = parser.parse_args()

    for network in networks:
        if isinstance(network, SyntheticConfig):
            ensure(network)
    configs = [
        _config(n, args.epochs, mode, defender) for n in networks for mode in modes
    ]
    run_dir = new_run_dir(f"studies/{study}", args.run_id)
    write_config(
        run_dir,
        {
            "study": study,
            "networks": [
                dataclasses.asdict(n) if isinstance(n, SyntheticConfig) else n
                for n in networks
            ],
            "runs": [dataclasses.asdict(c) for c in configs],
        },
    )

    # Each run is written to runs/<network>_<mode>/ as soon as it finishes, and
    # status.json lists the finished runs, so partial results survive an
    # interrupted study. The combined files below are written only at the end,
    # in the configured order, so they do not depend on which run finished first.
    status = {"runs": len(configs), "finished": [], "complete": False}
    _write_status(run_dir, status)
    results: dict[int, object] = {}
    context = multiprocessing.get_context("spawn")
    with ProcessPoolExecutor(
        args.jobs, mp_context=context, max_tasks_per_child=1
    ) as pool:
        futures = {pool.submit(run, config): i for i, config in enumerate(configs)}
        for future in as_completed(futures):
            i = futures[future]
            config, result = configs[i], future.result()
            results[i] = result
            name = _write_run(run_dir, config, result)
            status["finished"].append(
                {"run": name, "at": datetime.now(UTC).isoformat(timespec="seconds")}
            )
            _write_status(run_dir, status)
            print(
                "  ".join(
                    f"{k}={_fmt(v)}"
                    for k, v in layout_summary(
                        config.network, config.mode, result.epochs
                    ).items()
                ),
                flush=True,
            )

    rows, candidates, transfers, transitions, summary, layouts = [], [], [], [], [], []
    for i, config in enumerate(configs):
        result, mode = results[i], config.mode
        rows += result.epochs
        candidates += result.candidates
        transfers += result.transferability
        transitions += [{"mode": mode, **t} for t in result.transitions]
        summary += [
            {"network": config.network, **summary_row(mode, row)}
            for row in result.epochs
        ]
        layouts.append(layout_summary(config.network, mode, result.epochs))

    averages = layout_averages(layouts)
    print("== average over layouts", flush=True)
    for average in averages:
        print("  ".join(f"{k}={_fmt(v)}" for k, v in average.items()), flush=True)
    write_csv(run_dir, "layouts.csv", layouts)
    write_csv(run_dir, "averages.csv", averages)
    write_csv(run_dir, "summary.csv", summary)
    write_csv(run_dir, "epochs.csv", rows)
    write_csv(run_dir, "candidates.csv", candidates)
    write_csv(run_dir, "transferability.csv", transfers)
    write_jsonl(run_dir, "transitions.jsonl", transitions)
    status["complete"] = True
    _write_status(run_dir, status)
    print(run_dir)
    return run_dir


def run_study(
    study: str,
    network: SyntheticConfig,
    epochs: int,
    modes: Sequence[str],
    description: str,
) -> None:
    """Command-line entry point of a study: parse ``--run-id``, run, write."""
    parser = argparse.ArgumentParser(description=description)
    parser.add_argument("--run-id")
    args = parser.parse_args()

    ensure(network)
    configs = {mode: _config(network, epochs, mode) for mode in modes}
    run_dir = new_run_dir(f"studies/{study}", args.run_id)
    write_config(
        run_dir,
        {
            "study": study,
            "network": dataclasses.asdict(network),
            "runs": {m: dataclasses.asdict(c) for m, c in configs.items()},
        },
    )

    rows, candidates, transfers, transitions, summary = [], [], [], [], []
    for mode, config in configs.items():
        print(f"== {mode}", flush=True)
        print("  ".join(f"{c:>12}" for c in COLUMNS.values()), flush=True)

        def progress(row: dict, mode: str = mode) -> None:
            values = list(summary_row(mode, row).values())[1:]  # drop the mode
            print("  ".join(f"{_fmt(v):>12}" for v in values), flush=True)

        result = run(config, progress=progress)
        rows += result.epochs
        candidates += result.candidates
        transfers += result.transferability
        transitions += [{"mode": mode, **t} for t in result.transitions]
        summary += [summary_row(mode, row) for row in result.epochs]

    write_csv(run_dir, "summary.csv", summary)
    write_csv(run_dir, "epochs.csv", rows)
    write_csv(run_dir, "candidates.csv", candidates)
    write_csv(run_dir, "transferability.csv", transfers)
    write_jsonl(run_dir, "transitions.jsonl", transitions)
    print(run_dir)
