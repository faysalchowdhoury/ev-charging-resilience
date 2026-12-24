from __future__ import annotations

from pydantic import Field

from evresilience.schemas.common import GeoMixin, RecordBase, UtcTimeMixin


class WeatherStationInterval(RecordBase, UtcTimeMixin, GeoMixin):
    """Long format (one variable per row) so per-variable QC flags and units survive."""

    weather_station_id: str
    variable: str = Field(min_length=1)
    value_original: float | None = None
    unit_original: str | None = None
    value_normalized: float | None = None
    unit_normalized: str | None = None
    qc_flag: str | None = None
