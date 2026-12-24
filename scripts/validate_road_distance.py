"""Road-distance validation sample for the straight-line access proxy.

Routes a seeded sample of tract population centers to their k straight-line-nearest eligible DC fast stations
with the public OSRM demo server (OpenStreetMap data), and compares road distance with straight-line distance.
Design: within each density proxy class, tracts are drawn with probability proportional to population (with
replacement), so each sampled unit stands for a resident and class shares are person-weighted. This is a bounded VALIDATION SAMPLE, not a national road-network analysis: evidence class
is modeled. Raw responses are cached under data/interim/. Requests are rate-limited to be polite to the server.
"""

import argparse
import json
import time
import urllib.request

import numpy as np
import pandas as pd
from sklearn.neighbors import BallTree

import _bootstrap  # noqa: F401
from evresilience import national as nat
from evresilience.config import fail, repo_root
from evresilience.guards import write_table
from evresilience.ingestion.afdc_loader import STATES_AND_DC

OSRM = "https://router.project-osrm.org/table/v1/driving/"
R_EARTH = 6371.0088


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--per-class", type=int, default=500)
    ap.add_argument("--k", type=int, default=8)
    ap.add_argument("--seed", type=int, default=20261224)
    ap.add_argument("--sleep", type=float, default=1.2)
    ap.add_argument("--out", default="road_validation_pairs.csv")
    a = ap.parse_args()
    root = repo_root()
    inv_p = root / "data" / "processed" / "station_inventory_snapshot.csv"
    cp = root / "data" / "raw" / "census" / "CenPop2020_Mean_TR.txt"
    gz = root / "data" / "raw" / "census" / "2020_Gaz_tracts_national.txt"
    for p in (inv_p, cp, gz):
        if not p.exists():
            fail(f"{p.relative_to(root)} missing.")
    inv = pd.read_csv(inv_p, low_memory=False)
    origins = nat.in_scope_origins(nat.load_tract_origins(cp, gz), STATES_AND_DC)
    st, _ = nat.eligible_stations(inv, "dc_any")
    st = st.reset_index(drop=True)
    print("origin columns:", list(origins.columns))
    dcol = "density_class_proxy"
    lat_o = [c for c in origins.columns if c.lower().startswith("lat")][0]
    lon_o = [c for c in origins.columns if c.lower().startswith("lon")][0]
    tree = BallTree(np.radians(st[["latitude", "longitude"]].to_numpy()), metric="haversine")
    rng = np.random.default_rng(a.seed)
    sample = pd.concat(
        [g.sample(n=a.per_class, replace=True, weights=g["population"].astype(float),
                  random_state=int(rng.integers(1 << 31)))
         for _, g in origins[origins[dcol].isin(["sparse", "intermediate", "dense"])].groupby(dcol)]
    ).reset_index(drop=True)
    d, idx = tree.query(np.radians(sample[[lat_o, lon_o]].to_numpy()), k=a.k)
    cache_dir = root / "data" / "interim" / f"osrm_cache_k{a.k}"
    cache_dir.mkdir(parents=True, exist_ok=True)
    rows = []
    for i, r in sample.iterrows():
        oid = str(r.get("origin_id", r.get("geoid", i)))
        cf = cache_dir / f"{oid}.json"
        if cf.exists():
            resp = json.loads(cf.read_text())
        else:
            pts = [(r[lon_o], r[lat_o])] + [(st.loc[j, "longitude"], st.loc[j, "latitude"]) for j in idx[i]]
            coords = ";".join(f"{x:.6f},{y:.6f}" for x, y in pts)
            url = f"{OSRM}{coords}?sources=0&annotations=distance,duration"
            req = urllib.request.Request(url, headers={"User-Agent": "research-client/1.0 (academic validation sample)"})
            try:
                resp = json.load(urllib.request.urlopen(req, timeout=60))
            except Exception as e:
                resp = {"code": f"error:{type(e).__name__}"}
            cf.write_text(json.dumps(resp))
            time.sleep(a.sleep)
        for n, j in enumerate(idx[i]):
            ok = resp.get("code") == "Ok"
            dist = resp["distances"][0][n + 1] if ok else None
            dur = resp["durations"][0][n + 1] if ok else None
            snap = resp["sources"][0].get("distance") if ok else None
            rows.append({"sample_id": int(i), "origin_id": oid, "density_class": r[dcol], "population": float(r["population"]), "rank": n + 1,
                         "station_id": st.loc[j, "station_id"],
                         "straight_km": float(d[i][n] * R_EARTH),
                         "road_km": None if dist is None else dist / 1000.0,
                         "road_min": None if dur is None else dur / 60.0,
                         "origin_snap_m": snap, "osrm_code": resp.get("code"),
                         "evidence_class": "modeled", "is_synthetic_fixture": False})
        if (i + 1) % 50 == 0:
            print(f"{i + 1}/{len(sample)} origins", flush=True)
    pairs = pd.DataFrame(rows)
    write_table(pairs, root / "paper" / "tables" / a.out)
    print("done", len(pairs), "pairs;", pairs["osrm_code"].value_counts().to_dict())
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
