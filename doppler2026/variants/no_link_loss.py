"""Variant: Doppler may rewire links but may not reduce how many are active.

Problem. Under the current defaults Doppler sparsifies: its candidates are
mostly link removals (``docs/decisions.md``, "What drives the sparsification";
baseline BN1). Proposed by the user, 2026-11-18.

Change. Every candidate topology must have at least as many active links as
the current one, using the existing MILP constraint
``CandidateConfig.keep_link_count``. Nothing else differs from the current
Doppler, and the real defaults are untouched.

What it implies with no spare transponders (D18). Every transponder starts in
use, so the link count cannot grow either, and each PoP keeps exactly its
original number of links: a candidate can only re-pair transponders. The rule
applies to the topologies Doppler selects. During a transition some links may
be down briefly, because a transponder must be freed before it is reused (D31).

Departure from the paper: none new beyond A7, the same constraint (Eq. 11 only
bounds links from above). Its study on the synthetic layouts was removed on
2026-11-24 (git history); it can be run on the original networks.
"""

from __future__ import annotations

from dataclasses import replace

from ..controller import DefenderConfig

NAME = "no_link_loss"


def defender_config(base: DefenderConfig | None = None) -> DefenderConfig:
    """``base`` (default: the current Doppler) with the variant switched on."""
    base = base or DefenderConfig()
    return replace(base, candidates=replace(base.candidates, keep_link_count=True))
