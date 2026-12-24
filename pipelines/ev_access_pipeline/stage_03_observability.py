"""03_observability: record freshness by network; the port-uptime gate stays closed without telemetry."""
from __future__ import annotations

from pathlib import Path

import pandas as pd

from .common import ROOT, StageManifest, input_record, require

STAGE = "03_observability"


def run(root: Path = ROOT) -> StageManifest:
    t = root / "paper" / "tables"
    op = pd.read_csv(require(t / "observability_by_operator.csv"))
    cls = pd.read_csv(require(t / "observability_by_charging_class.csv"))
    dc = cls[cls["charging_class"] == "dc_fast"].iloc[0]
    telemetry = bool(op["port_status_time_series_available"].astype(bool).any()
                     or cls["port_status_time_series_available"].astype(bool).any())
    named = op[~op["operator_group"].str.startswith("OTHER")]
    largest = named.sort_values("n_stations", ascending=False).iloc[0]
    nonnet = op[op["operator_group"] == "Non-Networked"].iloc[0]
    return StageManifest(
        stage=STAGE, title="Registry observability audit", evidence_class="reported",
        counts={
            "dc_fast_records": int(dc["n_stations"]),
            "largest_network": str(largest["operator_group"]),
            "stale_largest_network": float(largest["share_not_confirmed_365d"]),
            "stale_non_networked": float(nonnet["share_not_confirmed_365d"]),
            "telemetry_available": telemetry,
            "uptime_computed": False,
        },
        inputs=[input_record(t / "observability_by_operator.csv"), input_record(t / "observability_by_charging_class.csv")],
        checks={"uptime_gate_closed_without_telemetry": not telemetry},
        notes=["Record age is not station quality; no port-status time series exists in the registry."],
    )
