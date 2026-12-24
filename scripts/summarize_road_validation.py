"""Summarize the road-distance validation sample and a road-calibrated national sensitivity (modeled).

Inputs: paper/tables/road_validation_pairs.csv (OSRM routes, sample) and data/processed/tract_accessibility.csv.
The sample is tract-level and stratified by density class; class summaries are unweighted over sampled tracts.
The national sensitivity rescales the straight-line threshold by the measured class median ratio; it is an
approximation calibrated on a sample, not a routed national result.
"""

import pandas as pd

import _bootstrap  # noqa: F401
from evresilience import national as nat
from evresilience.config import fail, repo_root
from evresilience.guards import write_table
from evresilience.ingestion.afdc_loader import STATES_AND_DC


def main() -> int:
    root = repo_root()
    pp = root / "paper" / "tables" / "road_validation_pairs.csv"
    if not pp.exists():
        fail("road_validation_pairs.csv missing; run validate_road_distance.py first.")
    p = pd.read_csv(pp, dtype={"origin_id": str})
    ok = p[p["osrm_code"] == "Ok"].dropna(subset=["road_km"]).copy()
    n_pairs, n_ok = len(p), len(ok)
    ok["ratio"] = ok["road_km"] / ok["straight_km"].where(ok["straight_km"] > 0.05)
    r1 = ok[ok["rank"] == 1]
    best = ok.sort_values("road_km").groupby("origin_id", as_index=False).first()
    near = ok.sort_values("straight_km").groupby("origin_id", as_index=False).first()
    rows = []
    for cls in ["dense", "intermediate", "sparse"]:
        a = r1[r1["density_class"] == cls]["ratio"].dropna()
        b = best[best["density_class"] == cls]
        n_ = near[near["density_class"] == cls]
        rows.append({
            "density_class": cls, "n_origins": int(n_["origin_id"].nunique()),
            "ratio_median": a.median(), "ratio_p25": a.quantile(.25), "ratio_p75": a.quantile(.75),
            "share_ratio_above_1p3": float((a > 1.3).mean()),
            "road_km_best3_median": b["road_km"].median(),
            "road_min_best3_median": b["road_min"].median(),
            "snap_m_median": n_["origin_snap_m"].median(),
        })
        for t in (10, 25):
            s_in = (n_["straight_km"] <= t)
            r_in = n_["origin_id"].map(best.set_index("origin_id")["road_km"]) <= t
            rows[-1][f"straight_within_{t}km"] = float(s_in.mean())
            rows[-1][f"road_within_{t}km"] = float(r_in.mean())
            rows[-1][f"straight_in_road_out_{t}km"] = float((s_in & ~r_in).mean())
    summ = pd.DataFrame(rows)
    summ["evidence_class"] = "modeled"
    summ["is_synthetic_fixture"] = False
    write_table(summ, root / "paper" / "tables" / "road_validation_summary.csv")
    # Road-calibrated national sensitivity
    cp = root / "data" / "raw" / "census" / "CenPop2020_Mean_TR.txt"
    gz = root / "data" / "raw" / "census" / "2020_Gaz_tracts_national.txt"
    org = nat.in_scope_origins(nat.load_tract_origins(cp, gz), STATES_AND_DC)
    acc = pd.read_csv(root / "data" / "processed" / "tract_accessibility.csv", dtype={"origin_id": str})
    acc = acc[acc["scenario"] == "dc_any"][["origin_id", "nearest_km"]]
    m = org.merge(acc, on="origin_id", how="inner")
    pop = m["population"].astype(float)
    out = []
    for label, col in (("median", "ratio_median"), ("p75", "ratio_p75")):
        rmap = summ.set_index("density_class")[col]
        r = m["density_class_proxy"].map(rmap).fillna(1.3)
        for t in (10, 25):
            share = float(pop[m["nearest_km"] * r <= t].sum() / pop.sum())
            out.append({"ratio_basis": label, "threshold_km_road": t, "pop_share_road_adjusted": share})
    for t in (10, 25):
        out.append({"ratio_basis": "straight_line", "threshold_km_road": t,
                    "pop_share_road_adjusted": float(pop[m["nearest_km"] <= t].sum() / pop.sum())})
    adj = pd.DataFrame(out)
    adj["evidence_class"] = "modeled"
    adj["is_synthetic_fixture"] = False
    write_table(adj, root / "paper" / "tables" / "road_adjusted_national_sensitivity.csv")
    print(f"pairs={n_pairs} ok={n_ok}")
    print(summ.round(3).to_string())
    print(adj.round(4).to_string())
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
