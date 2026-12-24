"""04_accessibility: straight-line shares and the routed validation sample."""
from __future__ import annotations

from pathlib import Path

import pandas as pd

from .common import ROOT, StageManifest, input_record, require

STAGE = "04_accessibility"


def run(root: Path = ROOT) -> StageManifest:
    t = root / "paper" / "tables"
    nat = pd.read_csv(require(t / "national_coverage.csv"))
    nat = nat[nat["scenario"] == "dc_any"].set_index("threshold_km")
    road = pd.read_csv(require(t / "road_direct_national_estimate.csv"))
    est = road[road["measure"] == "road_best_of_k_difference_est"].set_index("threshold_km")["pop_share"]
    summ = pd.read_csv(require(t / "road_validation_summary.csv"))
    pairs = pd.read_csv(require(t / "road_validation_pairs.csv"))
    pairs20 = pd.read_csv(require(t / "road_validation_pairs_k20.csv"))
    ok = bool((pairs["osrm_code"] == "Ok").all())
    return StageManifest(
        stage=STAGE, title="Accessibility", evidence_class="modeled",
        counts={
            "threshold_short_km": int(min(nat.index)), "threshold_long_km": int(max(nat.index)),
            "straight_10km": float(nat.loc[10.0, "share"]), "straight_25km": float(nat.loc[25.0, "share"]),
            "road_draws": int(summ["n_origins"].sum()), "road_routes": int(len(pairs)),
            "routes_k": int(pairs["rank"].max()), "routes_k20": int(len(pairs20)),
            "road_10km": float(est.loc[10]), "road_25km": float(est.loc[25]),
        },
        inputs=[input_record(t / "national_coverage.csv"), input_record(t / "road_direct_national_estimate.csv")],
        checks={"all_routes_ok": ok, "evidence_class_modeled": set(road["evidence_class"]) == {"modeled"}},
        notes=["Road shares are sample-based estimates from a population-weighted tract sample, not a full routed analysis."],
    )
