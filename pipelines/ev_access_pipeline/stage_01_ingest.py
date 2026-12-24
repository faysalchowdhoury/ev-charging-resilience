"""01_ingest: AFDC snapshot, Census 2020 tract centers and land area, OSM extract."""
from __future__ import annotations

import json
from pathlib import Path

import pandas as pd

from .common import ROOT, StageManifest, input_record, require, sha256_of

STAGE = "01_ingest"


def run(root: Path = ROOT) -> StageManifest:
    t = root / "paper" / "tables"
    funnel = pd.read_csv(require(t / "station_funnel.csv"))
    dens = pd.read_csv(require(t / "coverage_by_density_proxy.csv"))
    nat = pd.read_csv(require(t / "national_coverage.csv"))
    osm = pd.read_csv(require(t / "osm_inventory_comparison.csv")).iloc[0]
    inv = json.loads(require(root / "reports" / "run_manifests" / "manifest_afdc_current_alt_fuel_stations_elec_us.csv.json").read_text())

    afdc_rows = int(funnel.loc[funnel["step"] == "all AFDC electric rows", "n_stations"].iloc[0])
    tracts = int(dens.loc[dens["scenario"] == "dc_any", "n_tracts"].sum())
    pop = int(nat.loc[nat["scenario"] == "dc_any", "population"].iloc[0])
    checks = {"afdc_rows_match_funnel": afdc_rows == int(funnel["n_stations"].max())}

    osm_raw = root / "data" / "raw" / "osm" / "osm_dcfast_us.json"
    if osm_raw.exists():
        checks["osm_sha256_matches_recorded"] = sha256_of(osm_raw) == str(osm["osm_sha256"])
    notes = [] if osm_raw.exists() else ["raw OSM file absent locally; checksum recorded in table only, not re-verified"]

    return StageManifest(
        stage=STAGE, title="Ingest", evidence_class="reported",
        counts={
            "afdc_rows": afdc_rows, "tracts": tracts, "population": pop,
            "osm_elements": int(osm["osm_dcfast_elements"]),
            "afdc_snapshot_date": str(inv["retrieved_at"])[:10],
            "afdc_file_sha256": str(inv["sha256"]), "osm_sha256": str(osm["osm_sha256"]),
        },
        inputs=[input_record(t / "station_funnel.csv"), input_record(t / "osm_inventory_comparison.csv")],
        checks=checks, notes=notes,
    )
