"""Shared record contract. Every canonical record carries provenance and an evidence class.

Missing values are ``None``; there are no zero defaults for measured quantities.
"""

from __future__ import annotations

from datetime import datetime, timedelta
from enum import Enum
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

SCHEMA_VERSION = "0.1.0"
FIXTURE_SOURCE_PREFIX = "SYNTHETIC_FIXTURE"


class EvidenceClass(str, Enum):
    OBSERVED = "observed"      # direct measurement of the quantity named
    REPORTED = "reported"      # stated by an operator/agency, not independently measured
    INFERRED = "inferred"      # derived from observations by a documented rule
    MODELED = "modeled"        # model output on real inputs
    SIMULATED = "simulated"    # counterfactual scenario output
    MISSING = "missing"        # source should have it; absent
    UNKNOWN = "unknown"        # cannot tell


Lat = Annotated[float, Field(ge=-90, le=90)]
Lon = Annotated[float, Field(ge=-180, le=180)]


def _require_aware(v: datetime, name: str) -> datetime:
    if v.tzinfo is None or v.utcoffset() is None:
        raise ValueError(f"{name} must be timezone-aware")
    return v


def _require_utc(v: datetime, name: str) -> datetime:
    _require_aware(v, name)
    if v.utcoffset() != timedelta(0):
        raise ValueError(f"{name} must be normalized to UTC")
    return v


class RecordBase(BaseModel):
    """Provenance fields required on every record."""

    model_config = ConfigDict(extra="forbid")

    source_name: str = Field(min_length=1)
    source_release: str = Field(min_length=1)
    retrieval_timestamp: datetime
    source_record_id: str = Field(min_length=1)
    schema_version: str = SCHEMA_VERSION
    evidence_class: EvidenceClass
    quality_flags: list[str] = Field(default_factory=list)
    is_synthetic_fixture: bool = False

    @field_validator("retrieval_timestamp")
    @classmethod
    def _retrieval_aware(cls, v: datetime) -> datetime:
        return _require_aware(v, "retrieval_timestamp")

    @model_validator(mode="after")
    def _fixture_marking(self) -> RecordBase:
        starts = self.source_name.startswith(FIXTURE_SOURCE_PREFIX)
        if self.is_synthetic_fixture != starts:
            raise ValueError(
                f"is_synthetic_fixture must be True exactly when source_name starts with "
                f"'{FIXTURE_SOURCE_PREFIX}'"
            )
        return self


class UtcTimeMixin(BaseModel):
    """Original timezone plus normalized UTC instant."""

    timezone_original: str = Field(min_length=1)
    timestamp_utc: datetime

    @field_validator("timestamp_utc")
    @classmethod
    def _utc(cls, v: datetime) -> datetime:
        return _require_utc(v, "timestamp_utc")


class GeoMixin(BaseModel):
    latitude: Lat | None = None
    longitude: Lon | None = None
    coordinate_quality: str | None = None
    geoid: str | None = None


class AccessibilityOdInterval(RecordBase):
    """Origin-destination accessibility value. Potential vs status-adjusted is explicit."""

    origin_id: str
    station_id: str
    interval_start_utc: datetime
    travel_time_min: float | None = Field(default=None, ge=0)
    travel_time_basis: Literal["free_flow", "observed_speed", "user_supplied"]
    accessibility_type: Literal["potential_inventory", "status_adjusted"]

    @field_validator("interval_start_utc")
    @classmethod
    def _utc(cls, v: datetime) -> datetime:
        return _require_utc(v, "interval_start_utc")

    @model_validator(mode="after")
    def _not_observed(self) -> AccessibilityOdInterval:
        if self.evidence_class in (EvidenceClass.OBSERVED, EvidenceClass.SIMULATED):
            raise ValueError("accessibility values are modeled/inferred, never observed/simulated")
        return self


class SimulationScenarioResult(RecordBase):
    """Counterfactual output. Evidence class is forced to simulated."""

    scenario_id: str
    scenario_type: Literal[
        "station_removal", "localized_removal", "derating", "corridor_closure", "demand_surge"
    ]
    scenario_params: dict[str, float | int | str | list[str]]
    metric_name: str
    metric_baseline: float | None
    metric_scenario: float | None
    seed: int | None = None

    @model_validator(mode="after")
    def _must_be_simulated(self) -> SimulationScenarioResult:
        if self.evidence_class is not EvidenceClass.SIMULATED:
            raise ValueError("SimulationScenarioResult.evidence_class must be 'simulated'")
        return self
