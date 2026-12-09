"""Study: one spare per PoP, no net link loss, and an oracle-modelled attacker.

Question. On the five evaluation networks, how does ``one_spare`` combined with ``no_link_loss`` and ``oracle_history`` compare with the
current Doppler, the static network, and churn from the baseline run: links
kept, how often Doppler moves, the stale attack's damage and τ, and the
operational cost?

Setup (requested by the user, 2026-11-24): one spare transponder at every PoP, no net loss of links, and τ
computed between the benign-aware oracle's old and fresh plans (the attack
that runs stays the traceroute attacker's), in ``doppler`` and ``churn`` modes
(churn under the same constraints) on the
networks, epochs, and defaults of ``baseline_original``; the other
configurations are read from ``BASELINE_RUN``.

Recorded: the usual controller output for the variant, ``comparison.csv``, and
``comparison_averages.csv``.

    python -m doppler2026.studies.oracle_history_one_spare_no_link_loss_original [--run-id ID] [--jobs N]

Output: ``data/results/doppler2026/studies/oracle_history_one_spare_no_link_loss_original/<run_id>/``.
"""

from __future__ import annotations

from ..results import RESULTS_ROOT
from ..variants import no_link_loss, one_spare, oracle_history
from .baseline_original import EPOCHS, NETWORKS
from .baseline_original import STUDY as BASELINE_STUDY
from .common import compare_with_baseline, run_layout_study

STUDY = "oracle_history_one_spare_no_link_loss_original"
BASELINE_RUN = RESULTS_ROOT / "studies" / BASELINE_STUDY / "baseline-2026-11-24"


def main() -> None:
    run_dir = run_layout_study(
        STUDY,
        NETWORKS,
        EPOCHS,
        ("doppler", "churn"),
        __doc__.split("\n")[0],
        jobs=5,
        defender=oracle_history.defender_config(
            no_link_loss.defender_config(one_spare.defender_config())
        ),
    )
    compare_with_baseline(
        run_dir, BASELINE_RUN, "oracle_history_one_spare_no_link_loss"
    )


if __name__ == "__main__":
    main()
