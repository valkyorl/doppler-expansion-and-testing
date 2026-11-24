"""Study: how does an edge-overlap objective compare with current Doppler?

Question. On the eight baseline layouts (BN1), how does the
``overlap_objective`` variant (``variants/overlap_objective.py``) compare with
the current Doppler, the static network, and the churn baseline: links kept,
how often it can move, the stale attack's damage and τ, and operational cost?

Setup (decided by the user, 2026-11-18): the MILP minimizes |E_t ∩ E'| over
the expanded candidate links, with the current operational limits, no security
filter, selection by least overlap, and link loss allowed; 30 epochs on
``synthetic10_s0`` ... ``_s7``. The other configurations are read from the
baseline run, cut to the same number of epochs. Use ``--epochs 15`` for a
quicker comparison.

Recorded: the usual controller output for the variant, ``comparison.csv``, and
``comparison_averages.csv``.

    python -m doppler2026.studies.overlap_objective_synthetic10 \\
        [--run-id ID] [--epochs N] [--jobs N]

Output: ``data/results/doppler2026/studies/overlap_objective_synthetic10/<run_id>/``.
"""

from __future__ import annotations

from ..results import RESULTS_ROOT
from ..variants.overlap_objective import MODE, NAME, defender_config
from .common import compare_with_baseline, run_layout_study
from .sparsification_synthetic10 import EPOCHS, LAYOUTS
from .sparsification_synthetic10 import STUDY as BASELINE_STUDY

STUDY = "overlap_objective_synthetic10"
BASELINE_RUN = RESULTS_ROOT / "studies" / BASELINE_STUDY / "baseline-2026-11-18"


def main() -> None:
    run_dir = run_layout_study(
        STUDY,
        LAYOUTS,
        EPOCHS,
        (MODE,),
        __doc__.split("\n")[0],
        defender=defender_config(),
    )
    compare_with_baseline(run_dir, BASELINE_RUN, NAME)


if __name__ == "__main__":
    main()
