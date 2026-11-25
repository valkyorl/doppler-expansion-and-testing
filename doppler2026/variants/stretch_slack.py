"""Variant: the stretch limit gets an additive allowance (slack).

Problem. The stretch limit (Eq. 17, S_max = 3) rejects most candidates, and
the pair that breaks it is usually the two endpoints of a removed link: a short
pair whose detour is a large multiple of a small distance (for example 12 km to
59 km on surfNet, 4.7 times, about 0.2 ms more). Proposed by the user,
2026-11-24 (option B of the stretch discussion).

Change. A demand passes when l(P') <= S_max x l(P⁰) + slack, with l in km
along the path (D19), instead of l(P') / l(P⁰) <= S_max
(``OperationalConfig.s_slack``). Long pairs stay bound by the ratio; short
pairs get room for detours up to the slack.

Departure from the paper: Eq. 17's form changes (the "Possible paper changes"
note in ``docs/decisions.md`` proposes it). The slack value is a parameter,
``SLACK_KM``. A km slack does not mean the same on every network: on surfNet
(median link 28 km, longest pair about 500 km) 500 km removes the limit almost
entirely, while on sprint or CRL (pairs up to 7,600-14,300 km) it frees few
candidates.
"""

from __future__ import annotations

from dataclasses import replace

from ..controller import DefenderConfig

NAME = "stretch_slack"
SLACK_KM = 500.0
"""Default slack in km (about 2.5 ms of propagation at 200 km/ms in fiber)."""


def defender_config(
    base: DefenderConfig | None = None, slack_km: float = SLACK_KM
) -> DefenderConfig:
    """``base`` (default: the current Doppler) with ``slack_km`` of stretch slack."""
    base = base or DefenderConfig()
    return replace(base, operational=replace(base.operational, s_slack=slack_km))
