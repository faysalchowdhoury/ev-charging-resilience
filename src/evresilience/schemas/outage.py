from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import Field, field_validator

from evresilience.schemas.common import RecordBase, _require_utc
from evresilience.schemas.station import CountyFips


class CountyOutageInterval(RecordBase):
    """County aggregate only. There is deliberately no station/port field: county exposure
    is not evidence that any specific charger lost power."""

    county_fips: CountyFips
    interval_start_utc: datetime
    timezone_original: str
    customers_out: int | None = Field(default=None, ge=0)
    customers_tracked: int | None = Field(default=None, ge=0)
    scope: Literal["county_aggregate"] = "county_aggregate"

    @field_validator("interval_start_utc")
    @classmethod
    def _utc(cls, v: datetime) -> datetime:
        return _require_utc(v, "interval_start_utc")
