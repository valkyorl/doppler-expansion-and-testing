"""Study: the current Doppler and its baselines on the original networks.

Question. Under the current code and defaults (baseline BL1, recon lag 2 with
the Eq. 19 history, ECMP with every equal-cost path), what do Doppler, the
static network, and the churn baseline do on the five evaluation networks:
links over time, how often Doppler moves, the stale attack's damage and τ, and
the operational cost? This is the reference that fixes are compared against.
Results from before D10, D30, and D34 changed are not comparable with it.

Setup (the user asked for new baselines, 2026-11-24; the settings repeat the v0
controller runs): sprint, ANS, CRL, bellCanada, surfNet (Comcast is excluded,
``docs/gaps.md``); ``static``, ``doppler``, ``churn``; 10 epochs; every other
setting at its default (``docs/decisions.md``).

The solver's time budget T_opt is measured on the wall clock, so a run that hits
it could find fewer candidates when other runs compete for the CPU. Check
``pool_status`` in ``epochs.csv`` for ``time_limit``, and lower ``--jobs`` if
it appears.

Recorded: ``layouts.csv`` (one row per network and mode), ``averages.csv``,
``summary.csv`` (per epoch), and the full controller output.

    python -m doppler2026.studies.baseline_original [--run-id ID] [--epochs N] [--jobs N]

Output: ``data/results/doppler2026/studies/baseline_original/<run_id>/``.
"""

from __future__ import annotations

from .common import run_layout_study

STUDY = "baseline_original"
NETWORKS = ("bellCanada", "surfNet", "CRL", "ANS", "sprint")
"""Largest first, so the long runs start first when run in parallel."""
EPOCHS = 10
MODES = ("static", "doppler", "churn")


def main() -> None:
    run_layout_study(STUDY, NETWORKS, EPOCHS, MODES, __doc__.split("\n")[0], jobs=5)


if __name__ == "__main__":
    main()
