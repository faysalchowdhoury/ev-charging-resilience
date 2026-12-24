"""Operational availability: only with timestamped status evidence and an eligible-time denominator."""

from __future__ import annotations

from dataclasses import dataclass

import pandas as pd

from evresilience.harmonization.observability import build_status_intervals


class InsufficientEvidence(RuntimeError):
    """Raised instead of returning a number the evidence cannot support."""


@dataclass(frozen=True)
class AvailabilityResult:
    availability: float
    up_s: float
    down_s: float
    planned_s: float
    unknown_status_s: float
    unobserved_s: float
    telemetry_coverage: float     # known-status time / eligible time
    n_ports: int
    evidence_class: str


def operational_availability(
    obs: pd.DataFrame,
    n_eligible_ports: int,
    window_start: pd.Timestamp,
    window_end: pd.Timestamp,
    *,
    stale_after: pd.Timedelta,
    min_coverage: float,
    evidence_class: str,
) -> AvailabilityResult:
    """availability = up / (up + down) over time with known status.

    - occupied counts as up; available counts as up.
    - planned outages are excluded from the denominator and reported separately.
    - unknown and unobserved (stale / no observation) time is excluded and reported; it is
      never treated as up or down.
    - Refuses to report when known-status coverage is below ``min_coverage``.
    """
    if n_eligible_ports <= 0:
        raise InsufficientEvidence("no eligible ports: denominator undefined")
    if obs.empty:
        raise InsufficientEvidence("no status observations")
    iv = build_status_intervals(obs, window_start, window_end, stale_after)
    s = iv.groupby("status")["seconds"].sum()
    up = float(s.get("available", 0.0) + s.get("occupied", 0.0))
    down = float(s.get("down", 0.0))
    planned = float(s.get("planned_outage", 0.0))
    unknown = float(s.get("unknown", 0.0))
    eligible_s = n_eligible_ports * (window_end - window_start).total_seconds()
    known = up + down + planned
    unobserved = max(eligible_s - known - unknown, 0.0)
    coverage = known / eligible_s
    if coverage < min_coverage:
        raise InsufficientEvidence(
            f"known-status coverage {coverage:.3f} below required {min_coverage:.3f}"
        )
    if up + down <= 0:
        raise InsufficientEvidence("no up/down time after exclusions")
    return AvailabilityResult(
        availability=up / (up + down), up_s=up, down_s=down, planned_s=planned,
        unknown_status_s=unknown, unobserved_s=unobserved, telemetry_coverage=coverage,
        n_ports=n_eligible_ports, evidence_class=evidence_class,
    )
