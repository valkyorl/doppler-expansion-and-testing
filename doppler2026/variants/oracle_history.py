"""Variant: the defender assumes a perfect opponent (the benign-aware oracle).

Problem. T(G') compares an old traceroute plan with a fresh traceroute plan of
the candidate (O3 option e). The traceroute attacker ranks links by
betweenness (Eq. 6) and cannot see damage, so small changes can send its fresh
plan to a much weaker link, and T rises above 1 for reasons unrelated to the
candidate (surfNet, epoch 1). Proposed by the user, 2026-12-08.

Change. The defender's history holds the benign-aware oracle's plan (D15) for
each past topology, and τ's fresh plan is the same oracle on the candidate:
τ(A_i, G') = D(oracle plan of G_i, G') / D(oracle plan of G', G')
(``SecurityConfig.history_mechanism = "oracle_benign"``). An unchanged topology
still scores τ = 1. The candidate pool's attacked-link targets (D23) follow the
oracle's plans. The attack that runs each epoch, and the running τ and damage
reported for it, stay the traceroute attacker's.

Departures and assumptions: D7 changes for this variant (the history plans come
from the oracle, which §3.2 describes as a baseline rather than reconnaissance),
and I18 no longer holds (the defender models a different attacker from the one
that attacks). Slow: the benign-aware oracle simulates one attack per link.
"""

from __future__ import annotations

from dataclasses import replace

from ..controller import DefenderConfig

NAME = "oracle_history"


def defender_config(base: DefenderConfig | None = None) -> DefenderConfig:
    """``base`` (default: the current Doppler) with the variant switched on."""
    base = base or DefenderConfig()
    return replace(
        base, security=replace(base.security, history_mechanism="oracle_benign")
    )
