"""Do the 8 straight-line-nearest stations contain the nearest station by road?

Reads road_validation_pairs_k20.csv (a smaller sample routed to 20 candidates) and reports, by density class, how
often the best road station lies beyond rank 8 and how much road-distance thresholds move when 20 candidates are
used instead of 8. Evidence class: modeled.
"""

import pandas as pd

import _bootstrap  # noqa: F401
from evresilience.config import fail, repo_root
from evresilience.guards import write_table


def main() -> int:
    root = repo_root()
    pp = root / "paper" / "tables" / "road_validation_pairs_k20.csv"
    if not pp.exists():
        fail("road_validation_pairs_k20.csv missing; run validate_road_distance.py --k 20 --out road_validation_pairs_k20.csv.")
    p = pd.read_csv(pp, dtype={"origin_id": str})
    ok = p[p["osrm_code"] == "Ok"].dropna(subset=["road_km"])
    rows = []
    for cls, g in ok.groupby("density_class"):
        best = g.loc[g.groupby("sample_id")["road_km"].idxmin()].set_index("sample_id")
        b8 = g[g["rank"] <= 8].groupby("sample_id")["road_km"].min()
        b3 = g[g["rank"] <= 3].groupby("sample_id")["road_km"].min()
        r = {"density_class": cls, "n_origins": len(best),
             "share_best_beyond_rank8": float((best["rank"] > 8).mean()),
             "share_best_beyond_rank3": float((best["rank"] > 3).mean()),
             "median_extra_km_if_8_used": float((b8 - best["road_km"]).median()),
             "max_extra_km_if_8_used": float((b8 - best["road_km"]).max())}
        for t in (10, 25):
            r[f"road_within_{t}km_best20"] = float((best["road_km"] <= t).mean())
            r[f"road_within_{t}km_best8"] = float((b8 <= t).mean())
            r[f"road_within_{t}km_best3"] = float((b3 <= t).mean())
        rows.append(r)
    out = pd.DataFrame(rows)
    out["evidence_class"] = "modeled"
    out["is_synthetic_fixture"] = False
    write_table(out, root / "paper" / "tables" / "road_candidate_test.csv")
    print(out.round(3).T.to_string())
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
