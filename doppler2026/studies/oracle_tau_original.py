"""Study: τ against the oracles, next to the traceroute τ Doppler uses.

Question. Since O3 option (e), T(G') compares an old traceroute plan with a
fresh traceroute plan of the candidate. How would T, and which candidates are
safe, differ if the fresh plan came from the benign-aware oracle (D15) or the
paper's oracle (§3.2) instead? Requested by the user, 2026-12-08.

Setup: the ``one_spare`` + ``no_link_loss`` variant in ``doppler`` mode on the
networks, epochs, and defaults of ``baseline_original``, with
``SecurityConfig.oracle_comparisons`` on. That only records extra columns
(``oracle_benign_ratio``, ``oracle_ratio``) in ``transferability.csv``;
Doppler's decisions use the traceroute τ as before, so the run should repeat
``one_spare_no_link_loss_original/with-churn-2026-11-24`` exactly in Doppler
mode. Slow: the benign-aware oracle simulates one attack per link.

    python -m doppler2026.studies.oracle_tau_original [--run-id ID] [--jobs N]

Output: ``data/results/doppler2026/studies/oracle_tau_original/<run_id>/``.
"""

from __future__ import annotations

from dataclasses import replace

from ..variants import no_link_loss, one_spare
from .baseline_original import EPOCHS, NETWORKS
from .common import run_layout_study

STUDY = "oracle_tau_original"


def main() -> None:
    defender = no_link_loss.defender_config(one_spare.defender_config())
    defender = replace(
        defender, security=replace(defender.security, oracle_comparisons=True)
    )
    run_layout_study(
        STUDY,
        NETWORKS,
        EPOCHS,
        ("doppler",),
        __doc__.split("\n")[0],
        jobs=5,
        defender=defender,
    )


if __name__ == "__main__":
    main()
