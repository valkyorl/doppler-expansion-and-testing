"""Variant: choose topologies by edge overlap instead of transferability.

Problem. Doppler's candidates come from a MILP that minimizes changes, and a
security filter on T(G') (Eq. 21-22) then decides. This variant tests the older
idea the paper contrasts with (§4.8, Eq. 18): maximize structural change.
Proposed by the user, 2026-11-18 (version A).

Change, using existing settings only:

- The MILP minimizes |E_t ∩ E'| (``objective = "min_overlap"``), the objective
  of the repository's older Gurobi Doppler.
- There is no security filter, and the candidate with the least overlap is
  selected: the controller's ``churn`` mode (``MODE``).
- Candidates may use every feasible link (``candidate_set = "expanded"``).
- The operational limits (U_max, stretch, connectivity) stay on, and link loss
  is allowed.

This is not a reproduction of the older code, whose flow model, capacity limits,
and control loop differ. It departs from the paper's design on purpose: T(G') is
not used. Its study on the synthetic layouts was removed on 2026-11-24 (git
history): there, no candidate passed the stretch limit.
"""

from __future__ import annotations

from dataclasses import replace

from ..controller import DefenderConfig

NAME = "overlap_objective"
MODE = "churn"
"""Controller mode giving no security filter and selection by least overlap."""


def defender_config(base: DefenderConfig | None = None) -> DefenderConfig:
    """``base`` (default: the current Doppler) with the variant switched on."""
    base = base or DefenderConfig()
    candidates = replace(
        base.candidates, objective="min_overlap", candidate_set="expanded"
    )
    return replace(base, candidates=candidates)
