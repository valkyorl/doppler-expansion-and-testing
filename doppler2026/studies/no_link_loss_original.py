"""Study: does forbidding link loss stop Doppler sparsifying on the original networks?

Question. On the five evaluation networks, how does the ``no_link_loss``
variant (``variants/no_link_loss.py``) compare with the current Doppler, the
static network, and churn from the baseline run: links kept, how often Doppler
can still move, the stale attack's damage and τ, and the operational cost?

Setup (requested by the user, 2026-11-24): the variant in ``doppler`` and ``churn`` modes
(churn under the same constraints) on
the networks, epochs, and defaults of ``baseline_original``. Static, the
current Doppler, and the unconstrained churn are read from ``BASELINE_RUN``. With no spare transponders,
every PoP keeps its number of links, so candidates can only re-pair links.

Recorded: the usual controller output for the variant, ``comparison.csv`` (one
row per network and configuration), and ``comparison_averages.csv``.

    python -m doppler2026.studies.no_link_loss_original [--run-id ID] [--jobs N]

Output: ``data/results/doppler2026/studies/no_link_loss_original/<run_id>/``.
"""

from __future__ import annotations

from ..results import RESULTS_ROOT
from ..variants.no_link_loss import NAME, defender_config
from .baseline_original import EPOCHS, NETWORKS
from .baseline_original import STUDY as BASELINE_STUDY
from .common import compare_with_baseline, run_layout_study

STUDY = "no_link_loss_original"
BASELINE_RUN = RESULTS_ROOT / "studies" / BASELINE_STUDY / "baseline-2026-11-24"


def main() -> None:
    run_dir = run_layout_study(
        STUDY,
        NETWORKS,
        EPOCHS,
        ("doppler", "churn"),
        __doc__.split("\n")[0],
        jobs=5,
        defender=defender_config(),
    )
    compare_with_baseline(run_dir, BASELINE_RUN, NAME)


if __name__ == "__main__":
    main()
