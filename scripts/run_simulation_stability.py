"""Stability of the SIMULATED localized-removal results (counterfactual; simulated tables only).

Resampling check of how the median and 90th percentile move with 100, 200 or 300 events, and grouping of the main
draw by the density class of the tract nearest each event center. Reads the main-draw event table.
"""

import numpy as np
import pandas as pd

import _bootstrap  # noqa: F401
from evresilience import national as nat
from evresilience.config import fail, load_yaml, repo_root
from evresilience.guards import write_table
from evresilience.harmonization.spatial_linkage import haversine_km
from evresilience.ingestion.afdc_loader import STATES_AND_DC

NOTE = "counterfactual sensitivity of removal results; not observed outages"


def lab(df: pd.DataFrame) -> pd.DataFrame:
    df = df.copy()
    df["evidence_class"] = "simulated"
    df["is_synthetic_fixture"] = False
    df["note"] = NOTE
    return df


def main() -> int:
    root = repo_root()
    sim = load_yaml("resilience.yaml")["simulation"]
    inv_p = root / "data" / "processed" / "station_inventory_snapshot.csv"
    cp = root / "data" / "raw" / "census" / "CenPop2020_Mean_TR.txt"
    gz = root / "data" / "raw" / "census" / "2020_Gaz_tracts_national.txt"
    for p in (inv_p, cp, gz):
        if not p.exists():
            fail(f"{p.relative_to(root)} missing; run `make panel` first.")
    inv = pd.read_csv(inv_p, low_memory=False)
    origins = nat.in_scope_origins(nat.load_tract_origins(cp, gz), STATES_AND_DC)
    st, _ = nat.eligible_stations(inv, "dc_any")
    st = st[st["n_ports"].notna()].reset_index(drop=True)
    sim_dir = root / "paper" / "tables" / "simulated"
    otree_lat, otree_lon = origins["latitude"], origins["longitude"]
    ev1 = pd.read_csv(sim_dir / "simulated_event_level.csv")
    # resampling check on the main draw: how stable are median and p90 with fewer events
    gen = np.random.default_rng(sim["seed"])
    stab = []
    for scen, g in ev1[ev1["scenario_type"].str.startswith("localized")].groupby("scenario_type"):
        v = g["share_pop_losing_all_reach"].to_numpy()
        for n_ev in (100, 200, 300):
            med, p90 = [], []
            for _ in range(500):
                s_ = gen.choice(v, size=n_ev, replace=(n_ev == 300))
                med.append(np.median(s_))
                p90.append(np.percentile(s_, 90))
            stab.append({"scenario_type": scen, "n_events_drawn": n_ev,
                         "median_p5": np.percentile(med, 5), "median_p95": np.percentile(med, 95),
                         "p90_p5": np.percentile(p90, 5), "p90_p95": np.percentile(p90, 95)})
    write_table(lab(pd.DataFrame(stab)), sim_dir / "simulated_event_resampling_stability.csv")

    # C. by density class of the tract nearest each main-draw center
    sid = ev1["scenario_id"].str.extract(r"center(.+)$")[0]
    pos = st.set_index(st["station_id"].astype(str))[["latitude", "longitude"]]
    lat = sid.map(pos["latitude"])
    lon = sid.map(pos["longitude"])
    cls = []
    for a, b in zip(lat, lon, strict=True):
        d = haversine_km(otree_lat, otree_lon, a, b)
        cls.append(origins["density_class_proxy"].to_numpy()[int(np.argmin(d.to_numpy()))])
    ev1 = ev1.assign(center_density_class=cls)
    by = (ev1.groupby(["scenario_type", "center_density_class"])["share_pop_losing_all_reach"]
          .agg(n_events="size", median="median", p90=lambda x: np.percentile(x, 90), max="max").reset_index())
    write_table(lab(by), sim_dir / "simulated_event_by_center_density.csv")
    print("done")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
