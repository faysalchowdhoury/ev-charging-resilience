from __future__ import annotations

from pydantic import Field, model_validator

from evresilience.schemas.common import EvidenceClass, RecordBase, UtcTimeMixin


class TrafficTmcInterval(RecordBase, UtcTimeMixin):
    """Probe-speed interval. A missing probe bin is missing (None), never 0 mph."""

    tmc_id: str
    interval_seconds: int = Field(gt=0)
    vehicle_class: str | None = None
    speed_mph_original: float | None = Field(default=None, ge=0)
    speed_mph: float | None = Field(default=None, ge=0)
    travel_time_sec: float | None = Field(default=None, ge=0)
    source_quality_flag: str | None = None
    probe_missing: bool = False

    @model_validator(mode="after")
    def _missing_consistency(self) -> TrafficTmcInterval:
        if self.probe_missing and (self.speed_mph is not None or self.travel_time_sec is not None):
            raise ValueError("probe_missing=True requires speed and travel time to be None")
        if self.probe_missing and self.evidence_class is EvidenceClass.OBSERVED:
            raise ValueError("a missing probe bin cannot have evidence_class 'observed'")
        return self
