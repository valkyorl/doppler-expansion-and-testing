"""Study: one spare per PoP, no net link loss, and 1,000 km of stretch slack.

Question. On the five evaluation networks, how does ``one_spare`` combined with ``no_link_loss`` and ``stretch_slack`` compare with the
current Doppler, the static network, and churn from the baseline run: links
kept, how often Doppler moves, the stale attack's damage and τ, and the
operational cost?

Setup (requested by the user, 2026-11-24): one spare transponder at every PoP, no net loss of links, and a
stretch slack of ``SLACK_KM`` (l(P') <= 3 l(P⁰) + 1,000 km), in ``doppler`` and ``churn`` modes
(churn under the same constraints) on the
networks, epochs, and defaults of ``baseline_original``; the other
configurations are read from ``BASELINE_RUN``.

Recorded: the usual controller output for the variant, ``comparison.csv``, and
``comparison_averages.csv``.

    python -m doppler2026.studies.stretch_slack_one_spare_no_link_loss_original [--run-id ID] [--jobs N]

Output: ``data/results/doppler2026/studies/stretch_slack_one_spare_no_link_loss_original/<run_id>/``.
"""

from __future__ import annotations

from ..results import RESULTS_ROOT
from ..variants import no_link_loss, one_spare, stretch_slack
from .baseline_original import EPOCHS, NETWORKS
from .baseline_original import STUDY as BASELINE_STUDY
from .common import compare_with_baseline, run_layout_study

STUDY = "stretch_slack_one_spare_no_link_loss_original"
SLACK_KM = 1000.0
"""Chosen by the user, 2026-11-24: one value for every network."""
BASELINE_RUN = RESULTS_ROOT / "studies" / BASELINE_STUDY / "baseline-2026-11-24"


def main() -> None:
    run_dir = run_layout_study(
        STUDY,
        NETWORKS,
        EPOCHS,
        ("doppler", "churn"),
        __doc__.split("\n")[0],
        jobs=5,
        defender=stretch_slack.defender_config(
            no_link_loss.defender_config(one_spare.defender_config()), SLACK_KM
        ),
    )
    compare_with_baseline(run_dir, BASELINE_RUN, "slack1000_one_spare_no_link_loss")


if __name__ == "__main__":
    main()
