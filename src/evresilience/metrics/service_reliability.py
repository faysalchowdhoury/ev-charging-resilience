"""Service reliability needs observed success AND failed eligible attempts.
Utilization (sessions, energy, occupied time) is reported separately and is not uptime."""

from __future__ import annotations

import math
from dataclasses import dataclass

import pandas as pd

from evresilience.metrics.operational_availability import InsufficientEvidence


@dataclass(frozen=True)
class ReliabilityResult:
    success_rate: float
    ci_low: float
    ci_high: float
    n_eligible: int
    n_success: int
    n_failed: int
    n_unknown_excluded: int


def wilson_interval(k: int, n: int, z: float = 1.96) -> tuple[float, float]:
    if n <= 0:
        raise InsufficientEvidence("n=0")
    p = k / n
    denom = 1 + z**2 / n
    centre = (p + z**2 / (2 * n)) / denom
    half = z * math.sqrt(p * (1 - p) / n + z**2 / (4 * n**2)) / denom
    return max(0.0, centre - half), min(1.0, centre + half)


def service_reliability(attempts: pd.DataFrame, *, min_eligible: int) -> ReliabilityResult:
    """Columns required: outcome in {success, failed, unknown}, eligible (bool).

    Completed-session tables have no ``outcome`` column and are rejected: they cannot
    supply failed attempts or a denominator.
    """
    if "outcome" not in attempts.columns or "eligible" not in attempts.columns:
        raise InsufficientEvidence(
            "attempt outcomes + eligibility required; completed sessions alone are insufficient"
        )
    elig = attempts[attempts["eligible"].astype(bool)]
    ok = elig[elig["outcome"].isin(["success", "failed"])]
    k = int((ok["outcome"] == "success").sum())
    f = int((ok["outcome"] == "failed").sum())
    if k == 0 or f == 0:
        raise InsufficientEvidence(
            "both successful and failed eligible attempts must be observed; one class absent "
            "suggests failures are not recorded rather than absent"
        )
    if len(ok) < min_eligible:
        raise InsufficientEvidence(f"{len(ok)} eligible attempts < required {min_eligible}")
    lo, hi = wilson_interval(k, len(ok))
    return ReliabilityResult(k / len(ok), lo, hi, len(ok), k, f,
                             int((elig["outcome"] == "unknown").sum()))


def utilization_summary(sessions: pd.DataFrame) -> dict[str, float | int]:
    """Utilization only. Missing energy/disconnect stay missing and are counted."""
    dur = (pd.to_datetime(sessions["disconnect_utc"]) - pd.to_datetime(sessions["connect_utc"]))
    return {
        "n_sessions": int(len(sessions)),
        "energy_kwh_sum_known": float(sessions["energy_kwh"].sum(skipna=True)),
        "n_energy_missing": int(sessions["energy_kwh"].isna().sum()),
        "occupied_hours_sum_known": float(dur.dt.total_seconds().sum(skipna=True) / 3600),
        "n_duration_missing": int(dur.isna().sum()),
    }
