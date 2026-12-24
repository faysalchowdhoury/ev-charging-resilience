"""Inventory-side tables. Inventory is potential supply, not operational evidence."""

from __future__ import annotations

from datetime import date, datetime
from typing import Annotated, Literal

from pydantic import Field, field_validator

from evresilience.schemas.common import GeoMixin, RecordBase, _require_utc

State = Annotated[str, Field(pattern=r"^[A-Z]{2}$")]
CountyFips = Annotated[str, Field(pattern=r"^\d{5}$")]


class StationInventorySnapshot(RecordBase, GeoMixin):
    station_id: str
    snapshot_date: date
    state: State | None = None
    county_fips: CountyFips | None = None
    operator: str | None = None
    access_restriction: str | None = None        # source value preserved, not interpreted
    status_reported: str | None = None           # operator-reported; NOT port uptime
    n_ports: int | None = Field(default=None, ge=0)
    connector_types: list[str] = Field(default_factory=list)
    charging_class: str | None = None


class PortInventory(RecordBase):
    station_id: str
    port_id: str
    snapshot_date: date
    connector_type: str | None = None
    power_kw: float | None = Field(default=None, ge=0)


class StationHistoryEvent(RecordBase):
    """known_at_utc is when the information became available; it gates as-of reconstruction."""

    station_id: str
    event_type: Literal["opened", "closed", "attribute_change"]
    event_date: date
    known_at_utc: datetime | None = None
    field: str | None = None
    new_value: str | None = None

    @field_validator("known_at_utc")
    @classmethod
    def _utc(cls, v: datetime | None) -> datetime | None:
        return None if v is None else _require_utc(v, "known_at_utc")


class CensusGeographyVintage(RecordBase):
    geoid: str
    geography_level: Literal["state", "county", "tract", "block_group", "urban_area"]
    acs_vintage_end_year: int | None = Field(default=None, ge=2009)
    acs_period_years: Literal[5] | None = None   # 5-year estimates are multi-year, not annual
    urban_rural_vintage: Literal[2010, 2020] | None = None
    urban_rural_class: str | None = None


class SiteCorridorLink(RecordBase):
    station_id: str
    tmc_id: str | None = None
    distance_m: float | None = Field(default=None, ge=0)
    match_method: str
    threshold_m: float = Field(gt=0)
    matched: bool
