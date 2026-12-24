"""02_funnel_and_qc: eligibility rules with record-conservation assertions (DC fast, any connector)."""
from __future__ import annotations

from pathlib import Path

import pandas as pd

from .common import ROOT, StageManifest, input_record, require

STAGE = "02_funnel_and_qc"
SCENARIO = "dc_any"


def run(root: Path = ROOT) -> StageManifest:
    path = require(root / "paper" / "tables" / "station_funnel.csv")
    f = pd.read_csv(path)
    out = {}
    all_ok = True
    for scen, g in f.groupby("scenario", sort=False):
        g = g.reset_index(drop=True)
        steps_ok = all(int(g.loc[i - 1, "n_stations"]) - int(g.loc[i, "n_removed_at_step"]) == int(g.loc[i, "n_stations"])
                       for i in range(1, len(g)))
        total_ok = int(g.loc[0, "n_stations"]) - int(g["n_removed_at_step"].sum()) == int(g.loc[len(g) - 1, "n_stations"])
        out[scen] = steps_ok and total_ok
        all_ok = all_ok and out[scen]
    g = f[f["scenario"] == SCENARIO].reset_index(drop=True)
    total, final = int(g.loc[0, "n_stations"]), int(g.loc[len(g) - 1, "n_stations"])
    if not out[SCENARIO]:
        raise AssertionError("record conservation failed for the dc_any funnel")
    return StageManifest(
        stage=STAGE, title="Eligibility funnel", evidence_class="reported",
        counts={"total": total, "final": final, "excluded": int(g["n_removed_at_step"].sum()), "unaccounted": total - final - int(g["n_removed_at_step"].sum()), "n_steps": int(len(g) - 1)},
        inputs=[input_record(path)],
        checks={f"conserved_{k}": v for k, v in out.items()} | {"conserved_all": all_ok},
    )
