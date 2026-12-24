from __future__ import annotations

from dataclasses import dataclass

from evresilience.ingestion.base import BaseLoader, SourceSpec

SPEC = SourceSpec(
    key="evwatts",
    name="DOE EV WATTS public",
    access="public",
    evidence_class="observed",
    urls=(
        "https://livewire.energy.gov/publication/2622",
        "https://livewire.energy.gov/api/datasets/evwatts/evwatts.public/files/"
        "dictionary-evwatts.evwatts.public.pdf",
    ),
    caveats=(
        "Described as collected 2019-2022; observations must not be extended to 2023-2026.",
        "Anonymization, geography, and identifier structure are unverified.",
    ),
)


@dataclass
class EvWattsLoader(BaseLoader):
    def __post_init__(self) -> None:
        self.spec = SPEC
        self.canonical_fields = ("session_id", "site_id", "connect_time")
