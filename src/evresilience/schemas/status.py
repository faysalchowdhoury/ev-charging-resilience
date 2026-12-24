"""Port status observations. Unknown/unmapped status is UNKNOWN, never up or down."""

from __future__ import annotations

from collections.abc import Mapping
from datetime import datetime
from enum import Enum

from pydantic import field_validator

from evresilience.schemas.common import RecordBase, UtcTimeMixin


class PortStatus(str, Enum):
    AVAILABLE = "available"
    OCCUPIED = "occupied"          # in use: port is functioning
    DOWN = "down"                  # source states out of service/faulted
    PLANNED_OUTAGE = "planned_outage"
    UNKNOWN = "unknown"


def normalize_status(raw: object, mapping: Mapping[str, PortStatus | str]) -> PortStatus:
    """Map a raw status via an explicit, verified mapping. Anything else is UNKNOWN."""
    if raw is None:
        return PortStatus.UNKNOWN
    try:
        if raw != raw:  # NaN
            return PortStatus.UNKNOWN
    except Exception:  # noqa: BLE001
        return PortStatus.UNKNOWN
    hit = mapping.get(str(raw))
    return PortStatus(hit) if hit is not None else PortStatus.UNKNOWN


class PortStatusObservation(RecordBase, UtcTimeMixin):
    station_id: str
    port_id: str
    status: PortStatus
    status_raw: str | None = None
    valid_until_utc: datetime | None = None

    @field_validator("valid_until_utc")
    @classmethod
    def _aware(cls, v: datetime | None) -> datetime | None:
        if v is not None and v.tzinfo is None:
            raise ValueError("valid_until_utc must be timezone-aware")
        return v
