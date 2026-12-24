from __future__ import annotations

from dataclasses import dataclass

from evresilience.ingestion.base import BaseLoader, SourceSpec

SPEC = SourceSpec(
    key="hpms",
    name="FHWA HPMS",
    access="public",
    evidence_class="reported",
    urls=("https://highways.dot.gov/policy/policy-information/data-programs/hpms",),
    caveats=("Respect universe vs sample section distinctions and annual vintages.",),
)


@dataclass
class HpmsLoader(BaseLoader):
    def __post_init__(self) -> None:
        self.spec = SPEC
        self.canonical_fields = ("section_id", "data_year")
