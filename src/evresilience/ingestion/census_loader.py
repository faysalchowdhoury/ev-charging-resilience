from __future__ import annotations

from dataclasses import dataclass

from evresilience.ingestion.base import BaseLoader, SourceSpec

SPEC = SourceSpec(
    key="census",
    name="Census ACS 5-year and urban/rural",
    access="public",
    evidence_class="reported",
    urls=(
        "https://www.census.gov/data/developers/data-sets/acs-5year.html",
        "https://www.census.gov/programs-surveys/geography/guidance/geo-areas/urban-rural.html",
    ),
    caveats=(
        "ACS 5-year estimates are multi-year, not annual independent observations.",
        "Use 2020 Census urban/rural geography consistently unless justified otherwise.",
    ),
)


@dataclass
class CensusLoader(BaseLoader):
    def __post_init__(self) -> None:
        self.spec = SPEC
        self.canonical_fields = ("geoid", "vintage_end_year")
