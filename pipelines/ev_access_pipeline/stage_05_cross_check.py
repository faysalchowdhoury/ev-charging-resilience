"""05_cross_check: OSM site merge, matching to AFDC records, and the effect on national coverage."""
from __future__ import annotations

from pathlib import Path

import pandas as pd

from .common import ROOT, StageManifest, input_record, require

STAGE = "05_cross_check"


def run(root: Path = ROOT) -> StageManifest:
    p = require(root / "paper" / "tables" / "osm_inventory_comparison.csv")
    r = pd.read_csv(p).iloc[0]
    return StageManifest(
        stage=STAGE, title="Inventory cross-check", evidence_class="modeled",
        counts={
            "osm_sites": int(r["osm_dcfast_sites_in_scope"]),
            "matched_share": float(r["share_osm_sites_with_afdc_dcfast_record_within_250m"]),
            "unmatched_added": int(r["n_unmatched_osm_sites_added"]),
            "match_radius_m": float(r["match_radius_m"]), "merge_radius_m": float(r["site_merge_radius_m"]),
            "delta_10km_pts": 100 * float(r["pop_share_within_10km__plus_unmatched_osm_sites"] - r["pop_share_within_10km__afdc_eligible_baseline"]),
            "delta_25km_pts": 100 * float(r["pop_share_within_25km__plus_unmatched_osm_sites"] - r["pop_share_within_25km__afdc_eligible_baseline"]),
        },
        inputs=[input_record(p)], checks={"is_not_synthetic": not bool(r["is_synthetic_fixture"])},
        notes=["The OSM extract is sparse; the check supports robustness to added sites, not registry completeness."],
    )
