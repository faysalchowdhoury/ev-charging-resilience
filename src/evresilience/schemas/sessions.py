"""Sessions are utilization. Only attempt tables with outcomes support reliability."""

from __future__ import annotations

from datetime import datetime
from enum import Enum

from pydantic import Field, field_validator, model_validator

from evresilience.schemas.common import RecordBase, _require_utc


class AttemptOutcome(str, Enum):
    SUCCESS = "success"
    FAILED = "failed"
    UNKNOWN = "unknown"


class ChargingSession(RecordBase):
    site_id: str
    evse_id: str | None = None
    session_id: str
    timezone_original: str
    connect_utc: datetime
    disconnect_utc: datetime | None = None
    energy_kwh_original: float | None = Field(default=None, ge=0)
    energy_unit_original: str | None = None
    energy_kwh: float | None = Field(default=None, ge=0)

    @field_validator("connect_utc", "disconnect_utc")
    @classmethod
    def _utc(cls, v: datetime | None) -> datetime | None:
        return None if v is None else _require_utc(v, "session timestamp")

    @model_validator(mode="after")
    def _order(self) -> ChargingSession:
        if self.disconnect_utc is not None and self.disconnect_utc < self.connect_utc:
            raise ValueError("disconnect_utc precedes connect_utc")
        return self


class ChargingAttempt(RecordBase):
    """Only instantiate when the source records attempt outcomes and an eligibility rule."""

    site_id: str
    evse_id: str | None = None
    attempt_id: str
    timezone_original: str
    attempt_utc: datetime
    outcome: AttemptOutcome
    eligible: bool
    failure_reason: str | None = None

    @field_validator("attempt_utc")
    @classmethod
    def _utc(cls, v: datetime) -> datetime:
        return _require_utc(v, "attempt_utc")
