from __future__ import annotations

from dataclasses import dataclass

from evresilience.ingestion.base import BaseLoader, SourceSpec

SPEC = SourceSpec(
    key="eagle_i",
    name="EAGLE-I county outages",
    access="public",
    evidence_class="observed",
    urls=(
        "https://www.nature.com/articles/s41597-024-03095-5",
        "https://www.osti.gov/biblio/3012826",
    ),
    caveats=(
        "County-level customers-out only; not charger-specific.",
        "Continuity for 2023-24 and 2026 unverified; never interpolate missing years.",
    ),
)


@dataclass
class EagleILoader(BaseLoader):
    def __post_init__(self) -> None:
        self.spec = SPEC
        self.canonical_fields = ("county_fips", "interval_start", "customers_out")
