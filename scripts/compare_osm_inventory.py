"""Independent-inventory check: compare AFDC DC fast records with OpenStreetMap charging sites.

Input: data/raw/osm/osm_dcfast_us.json (Overpass extract, query in data/raw/osm/query.overpassql). OSM sites carry
a CCS, CHAdeMO or Tesla Supercharger socket tag. OSM is volunteered geographic information with its own gaps and
includes sites that may be private or restricted, so an unmatched OSM site is a POSSIBLE registry omission, not
proof of one. Evidence class: reported (third-party). Outputs are small derived tables; raw OSM is not redistributed.
"""

import hashlib
import json

import numpy as np
import pandas as pd
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components
from sklearn.neighbors import BallTree

import _bootstrap  # noqa: F401
from evresilience import national as nat
from evresilience.config import fail, repo_root
from evresilience.guards import write_table
from evresilience.ingestion.afdc_loader import STATES_AND_DC

R = 6371.0088
SITE_M, MATCH_M = 150.0, 250.0


def main() -> int:
    root = repo_root()
    rawp = root / "data" / "raw" / "osm" / "osm_dcfast_us.json"
    inv_p = root / "data" / "processed" / "station_inventory_snapshot.csv"
    cp = root / "data" / "raw" / "census" / "CenPop2020_Mean_TR.txt"
    gz = root / "data" / "raw" / "census" / "2020_Gaz_tracts_national.txt"
    for p in (rawp, inv_p, cp, gz):
        if not p.exists():
            fail(f"{p.relative_to(root)} missing.")
    raw = json.loads(rawp.read_text(encoding="utf-8"))
    sha = hashlib.sha256(rawp.read_bytes()).hexdigest()
    rec = []
    for e in raw["elements"]:
        t = e.get("tags", {})
        lat = e.get("lat", (e.get("center") or {}).get("lat"))
        lon = e.get("lon", (e.get("center") or {}).get("lon"))
        has = [t.get(k, "no") not in ("no", "0", "")
               for k in ("socket:type2_combo", "socket:chademo", "socket:tesla_supercharger")]
        if lat is None or not any(has):
            continue
        rec.append((float(lat), float(lon)))
    osm = pd.DataFrame(rec, columns=["latitude", "longitude"])
    n_elements = len(osm)
    # collapse elements within SITE_M into one site
    tr = BallTree(np.radians(osm.to_numpy()), metric="haversine")
    nb = tr.query_radius(np.radians(osm.to_numpy()), r=SITE_M / 1000 / R)
    rows = np.repeat(np.arange(len(nb)), [len(x) for x in nb])
    cols = np.concatenate(nb)
    _, lab = connected_components(coo_matrix((np.ones(len(rows)), (rows, cols)), shape=(len(nb),) * 2), directed=False)
    osm["site"] = lab
    sites = osm.groupby("site")[["latitude", "longitude"]].mean().reset_index(drop=True)
    origins = nat.in_scope_origins(nat.load_tract_origins(cp, gz), STATES_AND_DC)
    otree = BallTree(np.radians(origins[["latitude", "longitude"]].to_numpy()), metric="haversine")
    od, oi = otree.query(np.radians(sites.to_numpy()), k=1)
    keep = od[:, 0] * R <= 60.0
    sites = sites[keep].reset_index(drop=True)
    sites["state"] = origins["state"].to_numpy()[oi[keep, 0]]
    inv = pd.read_csv(inv_p, low_memory=False)
    afdc_all = inv[inv["in_scope_50_states_dc"] & (inv["ev_dc_fast"].fillna(0) > 0)
                   & inv["latitude"].notna() & inv["longitude"].notna()].reset_index(drop=True)
    elig, _ = nat.eligible_stations(inv, "dc_any")

    def match(a: pd.DataFrame, b: pd.DataFrame) -> np.ndarray:
        t_ = BallTree(np.radians(b[["latitude", "longitude"]].to_numpy()), metric="haversine")
        d_, _ = t_.query(np.radians(a[["latitude", "longitude"]].to_numpy()), k=1)
        return d_[:, 0] * R * 1000 <= MATCH_M

    sites["in_afdc_any_record"] = match(sites, afdc_all)
    sites["in_afdc_eligible"] = match(sites, elig)
    afdc_all["in_osm"] = match(afdc_all, sites)
    elig["in_osm"] = match(elig, sites)
    summ = pd.DataFrame([{
        "osm_dcfast_elements": n_elements, "osm_dcfast_sites_in_scope": len(sites),
        "afdc_dcfast_records_all": len(afdc_all), "afdc_dcfast_eligible": len(elig),
        "share_osm_sites_with_afdc_dcfast_record_within_250m": float(sites["in_afdc_any_record"].mean()),
        "share_osm_sites_with_eligible_afdc_within_250m": float(sites["in_afdc_eligible"].mean()),
        "share_afdc_records_with_osm_site_within_250m": float(afdc_all["in_osm"].mean()),
        "share_afdc_eligible_with_osm_site_within_250m": float(elig["in_osm"].mean()),
    }])
    # state table
    st = sites.groupby("state").agg(osm_sites=("state", "size"), osm_matched=("in_afdc_any_record", "mean")).reset_index()
    ac = afdc_all.groupby("state").agg(afdc_records=("state", "size"), afdc_in_osm=("in_osm", "mean")).reset_index()
    by_state = st.merge(ac, on="state", how="outer")
    by_state["evidence_class"] = "reported"
    by_state["is_synthetic_fixture"] = False
    r_sp = float(by_state[["osm_sites", "afdc_records"]].corr(method="spearman").iloc[0, 1])
    summ["spearman_state_counts_osm_vs_afdc"] = r_sp
    # coverage sensitivity: add OSM sites with no AFDC DC-fast record of any status within MATCH_M
    extra = sites[~sites["in_afdc_any_record"]][["latitude", "longitude"]]
    base = elig[["latitude", "longitude"]]
    pop = origins["population"].astype(float).to_numpy()
    X = np.radians(origins[["latitude", "longitude"]].to_numpy())
    for label, st_ in (("afdc_eligible_baseline", base), ("plus_unmatched_osm_sites", pd.concat([base, extra]))):
        d_, _ = BallTree(np.radians(st_.to_numpy()), metric="haversine").query(X, k=1)
        km = d_[:, 0] * R
        for t in (10, 25):
            summ[f"pop_share_within_{t}km__{label}"] = float(pop[km <= t].sum() / pop.sum())
    summ["n_unmatched_osm_sites_added"] = len(extra)
    summ["osm_sha256"] = sha
    summ["osm_timestamp_base"] = raw["osm3s"]["timestamp_osm_base"]
    summ["match_radius_m"] = MATCH_M
    summ["site_merge_radius_m"] = SITE_M
    summ["evidence_class"] = "reported"
    summ["is_synthetic_fixture"] = False
    write_table(summ, root / "paper" / "tables" / "osm_inventory_comparison.csv")
    write_table(by_state, root / "paper" / "tables" / "osm_inventory_comparison_by_state.csv")
    print(summ.T.to_string())
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
