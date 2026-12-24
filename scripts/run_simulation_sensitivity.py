"""Sensitivity of the SIMULATED removal results (counterfactual; never written to observed tables).

A. Random removal at 5%, 10% and 20% (5 seeds each) against the independent-removal expectation p^k.
B. Localized removal with an independent second draw of 300 station centers (new seed), compared with the main draw.
(Resampling stability and grouping by center density are in run_simulation_stability.py.)
Outputs go only to paper/tables/simulated/.
"""

import numpy as np
import pandas as pd

import _bootstrap  # noqa: F401
from evresilience import national as nat
from evresilience.config import fail, load_yaml, repo_root
from evresilience.guards import write_table
from evresilience.harmonization.spatial_linkage import haversine_km
from evresilience.ingestion.afdc_loader import STATES_AND_DC
from evresilience.models.scenario_simulation import localized_removal_ids, random_removal_ids

NOTE = "counterfactual sensitivity of removal results; not observed outages"


def lab(df: pd.DataFrame) -> pd.DataFrame:
    df = df.copy()
    df["evidence_class"] = "simulated"
    df["is_synthetic_fixture"] = False
    df["note"] = NOTE
    return df


def main() -> int:
    root = repo_root()
    P = {**load_yaml("accessibility.yaml")["potential"], **load_yaml("accessibility.yaml")["national"]}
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
    before = nat.run_accessibility(origins, st, P)
    rc = "n_within_25km"
    sim_dir = root / "paper" / "tables" / "simulated"

    # A. random removal at several rates
    rows = []
    for pr in (0.05, 0.10, 0.20):
        frames = []
        for seed in range(sim["seed"], sim["seed"] + 5):
            removed = random_removal_ids(st, pr, seed)
            after = nat.run_accessibility(origins, st[~st["station_id"].isin(removed)], P)
            frames.append(nat.removal_loss_table(before, after, origins, f"random{pr}_seed{seed}", rc).assign(scenario_type="station_removal"))
            print(f"random {pr:.0%} seed={seed}", flush=True)
        loss = pd.concat(frames, ignore_index=True)
        chk = nat.independent_removal_check(loss, pr)
        chk.insert(0, "removal_probability", pr)
        rows.append(chk)
    rnd = lab(pd.concat(rows, ignore_index=True))
    write_table(rnd, sim_dir / "simulated_random_sensitivity.csv")

    # B/C. localized removal with an independent draw of centers
    seed2 = sim["seed"] + 1000
    rng = np.random.default_rng(seed2)
    centers = st.iloc[rng.choice(len(st), size=sim["n_localized_centers"], replace=False)]
    otree_lat, otree_lon = origins["latitude"], origins["longitude"]
    frames = []
    for r in sim["localized_radius_km"]:
        for _, c in centers.iterrows():
            removed = localized_removal_ids(st, c["latitude"], c["longitude"], r)
            d = haversine_km(otree_lat, otree_lon, c["latitude"], c["longitude"])
            sub = origins[d <= r + P["radius_km"] + 1].reset_index(drop=True)
            if sub.empty:
                continue
            after = nat.run_accessibility(sub, st[~st["station_id"].isin(removed)], P)
            f = nat.removal_loss_table(before[before["origin_id"].isin(sub["origin_id"])], after, sub,
                                       f"localized_r{r:g}km_center{c['station_id']}", rc)
            frames.append(f.assign(scenario_type=f"localized_removal_r{r:g}km"))
        print(f"localized r={r}", flush=True)
    loss2 = pd.concat(frames, ignore_index=True)
    ev2 = nat.summarize_by_event(loss2)
    dist2 = nat.summarize_event_distribution(ev2).assign(draw="second_draw_new_seed")
    ev1 = pd.read_csv(sim_dir / "simulated_event_level.csv")
    dist1 = nat.summarize_event_distribution(ev1).assign(draw="main_draw")
    write_table(lab(pd.concat([dist1, dist2], ignore_index=True)), sim_dir / "simulated_event_sensitivity.csv")

    print("done")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
