from __future__ import annotations

from dataclasses import dataclass

import pandas as pd

from evresilience.ingestion.base import BaseLoader, SourceSpec

SPEC = SourceSpec(
    key="npmrds",
    name="NPMRDS via RITIS (licensed local drop)",
    access="licensed",
    evidence_class="observed",
    urls=("https://ritis.org/access", "https://files.ritis.org/public/pda/help/NPMRDS.pdf"),
    auto_fetch_allowed=False,
    license_note="Data-sharing agreement / authorized account may be required.",
    caveats=("NHS coverage only.", "Missing probe bins stay missing; never zero speed."),
)


@dataclass
class NpmrdsLoader(BaseLoader):
    def __post_init__(self) -> None:
        self.spec = SPEC
        self.canonical_fields = ("tmc_id", "measurement_time", "speed")

    def post_process(self, df: pd.DataFrame) -> pd.DataFrame:
        # Numeric parse only; unparseable/blank -> NaN, flagged. Never fillna(0).
        speed = pd.to_numeric(df["speed"], errors="coerce")
        df["probe_missing"] = speed.isna()
        df["speed"] = speed
        return df
