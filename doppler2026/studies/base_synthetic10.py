"""Study: basic behaviour of Doppler and its baselines on ``synthetic10``.

Question. Does the current code run end to end and reconfigure as expected on
a small, fast network? This is a check of base functionality, not a research
result: the synthetic networks lack the details of the real ones.

Setup (decided by the user, 2026-11-24): the network ``synthetic10`` from
``doppler2026.synthetic`` with its defaults (10 PoPs in the 1,500 km Midwest
square, average degree 4, 20 links of 100 Gb/s, layout seed 6; Doppler moves
on it throughout a run). 30 epochs each of ``static``, ``doppler``, and
``churn``; every other setting is the controller's default.

Recorded per epoch and mode (``summary.csv``, also printed): links, links added
and removed, safe candidates, stale τ, selected T(G'), MLU, stretch, and the
stale attack's damage, plus the full controller output.

    python -m doppler2026.studies.base_synthetic10 [--run-id ID]

Output: ``data/results/doppler2026/studies/base_synthetic10/<run_id>/``.
"""

from __future__ import annotations

from ..synthetic import SyntheticConfig
from .common import run_study

STUDY = "base_synthetic10"
NETWORK = SyntheticConfig()
EPOCHS = 30
MODES = ("static", "doppler", "churn")


def main() -> None:
    run_study(STUDY, NETWORK, EPOCHS, MODES, __doc__.split("\n")[0])


if __name__ == "__main__":
    main()
