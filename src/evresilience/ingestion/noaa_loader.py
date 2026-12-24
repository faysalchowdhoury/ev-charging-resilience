from __future__ import annotations

from dataclasses import dataclass

from evresilience.ingestion.base import BaseLoader, SourceSpec

SPEC = SourceSpec(
    key="noaa_isd",
    name="NOAA NCEI Integrated Surface Database",
    access="public",
    evidence_class="observed",
    urls=(
        "https://www.ncei.noaa.gov/products/land-based-station/integrated-surface-database",
    ),
    caveats=(
        "Preserve QC flags, source station, units. Missing-value sentinels must come from the "
        "official format document via missing_sentinels config.",
        "Nearest-station joins need distance and representativeness diagnostics.",
    ),
)


@dataclass
class NoaaIsdLoader(BaseLoader):
    def __post_init__(self) -> None:
        self.spec = SPEC
        self.canonical_fields = ("weather_station_id", "observation_time")
