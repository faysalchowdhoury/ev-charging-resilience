from __future__ import annotations

from dataclasses import dataclass

from evresilience.ingestion.base import BaseLoader, SourceSpec

SPEC = SourceSpec(
    key="afdc_history",
    name="AFDC historical stations",
    access="public",
    evidence_class="reported",
    urls=(
        "https://afdc.energy.gov/data_download/historical_stations_format",
        "https://afdc.energy.gov/data_download",
    ),
    caveats=("Query limits and historical coverage are unverified.",),
)


@dataclass
class AfdcHistoryLoader(BaseLoader):
    def __post_init__(self) -> None:
        self.spec = SPEC
        self.canonical_fields = ("station_id", "event_date")
