"""Study: does forbidding link loss stop Doppler sparsifying, and at what cost?

Question. On the eight baseline layouts (BN1), how does the ``no_link_loss``
variant (``variants/no_link_loss.py``) compare with the current Doppler, the
static network, and churn: links kept, how often Doppler can still move, the
stale attack's damage and τ, and the operational cost?

Setup (decided by the user, 2026-11-18): the variant runs in ``doppler`` mode
on ``synthetic10_s0`` ... ``_s7`` for 30 epochs, with all other settings at
their defaults. The current Doppler, static, and churn results are read from
the baseline run ``BASELINE_RUN``, cut to the same number of epochs, so churn
stays unconstrained. Use ``--epochs 15`` for a quicker comparison.

Recorded: the usual controller output for the variant, ``comparison.csv``
(one row per layout and configuration), and ``comparison_averages.csv`` (the
mean over the layouts).

    python -m doppler2026.studies.no_link_loss_synthetic10 \\
        [--run-id ID] [--epochs N] [--jobs N]

Output: ``data/results/doppler2026/studies/no_link_loss_synthetic10/<run_id>/``.
"""

from __future__ import annotations

from ..results import RESULTS_ROOT
from ..variants.no_link_loss import NAME, defender_config
from .common import compare_with_baseline, run_layout_study
from .sparsification_synthetic10 import EPOCHS, LAYOUTS
from .sparsification_synthetic10 import STUDY as BASELINE_STUDY

STUDY = "no_link_loss_synthetic10"
BASELINE_RUN = RESULTS_ROOT / "studies" / BASELINE_STUDY / "baseline-2026-11-18"


def main() -> None:
    run_dir = run_layout_study(
        STUDY,
        LAYOUTS,
        EPOCHS,
        ("doppler",),
        __doc__.split("\n")[0],
        defender=defender_config(),
    )
    compare_with_baseline(run_dir, BASELINE_RUN, NAME)


if __name__ == "__main__":
    main()
