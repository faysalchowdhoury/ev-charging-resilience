"""06_counterfactuals: simulated outputs only. Every row must carry evidence_class='simulated'."""
from __future__ import annotations

from pathlib import Path

import pandas as pd

from .common import ROOT, StageManifest, input_record, require

STAGE = "06_counterfactuals"


def run(root: Path = ROOT) -> StageManifest:
    d = root / "paper" / "tables" / "simulated"
    rnd = pd.read_csv(require(d / "simulated_random_sensitivity.csv"))
    ev = pd.read_csv(require(d / "simulated_event_distribution.csv"))
    ok_class = set(rnd["evidence_class"]) == {"simulated"} and set(ev["evidence_class"]) == {"simulated"}
    if not ok_class:
        raise AssertionError("a counterfactual output is not labelled simulated")
    loc = ev[ev["scenario_type"].str.startswith("localized_removal")]
    radii = sorted(int(s.rsplit("_r", 1)[1].replace("km", "")) for s in loc["scenario_type"].unique())
    return StageManifest(
        stage=STAGE, title="Counterfactual removals", evidence_class="simulated",
        counts={
            "random_pct": sorted(int(round(100 * p)) for p in rnd["removal_probability"].unique()),
            "events_per_radius": int(loc["n_events"].max()), "radii_km": radii,
        },
        inputs=[input_record(d / "simulated_random_sensitivity.csv"), input_record(d / "simulated_event_distribution.csv")],
        checks={"all_rows_simulated": ok_class, "outputs_under_simulated_dir": True},
        notes=["Counterfactual scenarios, not forecasts or observed outages."],
    )
