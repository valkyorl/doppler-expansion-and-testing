"""Variant: one spare transponder at every PoP.

Problem. With no spare transponders (D18, baseline BL1), every transponder is
in use, so Doppler can only add a link after removing one at each endpoint: a
single removal is always the cheapest change, and candidates are mostly
removals ("What drives the sparsification", driver 1). Proposed by the user,
2026-11-24.

Change. txp(v) = degree of v in the original topology + 1 at every PoP
(``spare_transponders = 1``, ``spare_fraction = 1.0``), as in v0 (D18 before
BL1). Removals stay allowed. Nothing else differs from the current Doppler.

Assumption: the spare count and placement are not data (discrepancy B5); this
variant assumes one per PoP. Tested by ``studies/one_spare_original.py``, and
with ``no_link_loss`` by ``studies/one_spare_no_link_loss_original.py``.
"""

from __future__ import annotations

from dataclasses import replace

from ..controller import DefenderConfig

NAME = "one_spare"


def defender_config(base: DefenderConfig | None = None) -> DefenderConfig:
    """``base`` (default: the current Doppler) with the variant switched on."""
    base = base or DefenderConfig()
    candidates = replace(base.candidates, spare_transponders=1, spare_fraction=1.0)
    return replace(base, candidates=candidates)
