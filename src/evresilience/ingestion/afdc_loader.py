"""AFDC current-station adapter.

Column names for the *file format* were verified on 2026-12-23 against (a) the official field
dictionary at https://afdc.energy.gov/data_download/alt_fuel_stations_format and (b) the header
of an actual CSV returned by the AFDC station API. The CSV uses display-style headers
("EV DC Fast Count"), not the dictionary's snake_case names, so the map lives in
configs/datasets.yaml, not here.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd

from evresilience.ingestion.base import BaseLoader, SourceSpec

STATES_AND_DC = frozenset(
    "AL AK AZ AR CA CO CT DE DC FL GA HI ID IL IN IA KS KY LA ME MD MA MI MN MS MO MT NE NV NH NJ "
    "NM NY NC ND OH OK OR PA RI SC SD TN TX UT VT VA WA WV WI WY".split()
)
# Dictionary: GPS, 200-9 (point), 200-8 (address) are address-level or better.
PRECISE_GEOCODE = frozenset({"GPS", "200-9", "200-8"})

SPEC = SourceSpec(
    key="afdc_current",
    name="AFDC current stations",
    access="public",
    evidence_class="reported",
    urls=(
        "https://afdc.energy.gov/data_download/alt_fuel_stations_format",
        "https://afdc.energy.gov/stations/release-notes",
    ),
    caveats=(
        "A current snapshot is not a 2020 snapshot.",
        "Status codes E/P/T are inventory status, not continuous port uptime.",
    ),
)

CANONICAL = (
    "station_id", "latitude", "longitude", "state", "operator", "status_code", "access_code",
    "restricted_access", "ev_level1", "ev_level2", "ev_dc_fast", "connector_types_raw",
    "geocode_status", "open_date", "date_last_confirmed", "updated_at", "fuel_type_code",
    "country", "facility_type",
)


@dataclass
class AfdcLoader(BaseLoader):
    def __post_init__(self) -> None:
        self.spec = SPEC
        self.canonical_fields = CANONICAL

    def post_process(self, df: pd.DataFrame) -> pd.DataFrame:
        df = df.copy()
        df["station_id"] = df["station_id"].astype(str)
        for c in ("latitude", "longitude", "ev_level1", "ev_level2", "ev_dc_fast"):
            df[c] = pd.to_numeric(df[c], errors="coerce")           # unparseable -> NaN, never 0
        counts = df[["ev_level1", "ev_level2", "ev_dc_fast"]]
        # n_ports = sum of REPORTED level counts (NaN if none reported). A null level count may
        # mean "none" or "not reported"; the dictionary does not say, so n_ports can be a lower bound.
        df["n_ports"] = counts.sum(axis=1, min_count=1)
        df["connector_types"] = df["connector_types_raw"].apply(
            lambda s: s.split() if isinstance(s, str) and s.strip() else [])
        df["charging_class"] = np.select(
            [df["ev_dc_fast"].fillna(0) > 0, df["ev_level2"].fillna(0) > 0, df["ev_level1"].fillna(0) > 0],
            ["dc_fast", "l2", "l1"], default="unknown")
        acc, res = df["access_code"], df["restricted_access"]
        pub = pd.Series(pd.NA, index=df.index, dtype="boolean")
        pub[acc == "private"] = False
        pub[(acc == "public") & (res == "true")] = False           # conservative: patron-only
        pub[(acc == "public") & (res == "false")] = True           # unknown restriction stays NA
        df["public_access"] = pub
        df["operating_reported"] = df["status_code"] == "E"
        df["in_scope_50_states_dc"] = df["state"].isin(STATES_AND_DC)
        df["updated_at"] = pd.to_datetime(
            df["updated_at"].astype("string").str.replace(" UTC", "", regex=False), utc=True, errors="coerce")
        flags = pd.DataFrame({
            "lat_lon_missing": df["latitude"].isna() | df["longitude"].isna(),
            "port_counts_missing": df["n_ports"].isna(),
            "connector_missing": df["connector_types"].str.len() == 0,
            "geocode_approximate": ~df["geocode_status"].isin(PRECISE_GEOCODE),
            "public_access_unknown": df["public_access"].isna(),
        })
        df["quality_flags"] = flags.apply(lambda r: ";".join(flags.columns[r.to_numpy()]), axis=1)
        return df
