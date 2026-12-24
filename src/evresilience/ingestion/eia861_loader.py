from __future__ import annotations

from dataclasses import dataclass

from evresilience.ingestion.base import BaseLoader, SourceSpec

SPEC = SourceSpec(
    key="eia861",
    name="EIA Form 861",
    access="public",
    evidence_class="reported",
    urls=("https://www.eia.gov/electricity/data/eia861/",),
    caveats=("Annual utility/service-territory context only; not event-level outage telemetry.",),
)


@dataclass
class Eia861Loader(BaseLoader):
    def __post_init__(self) -> None:
        self.spec = SPEC
        self.canonical_fields = ("utility_id", "data_year")
