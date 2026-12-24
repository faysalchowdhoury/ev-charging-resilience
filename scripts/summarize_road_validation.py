"""Summarize the road-distance validation (modeled evidence).

Inputs: paper/tables/road_validation_pairs.csv (OSRM routes; sample drawn with probability proportional to
population within each density proxy class, k nearest stations by straight line per tract) and the tract tables.

Outputs
- road_validation_summary.csv: per-class summaries (person-weighted by design).
- road_direct_national_estimate.csv: post-stratified national shares within 10 and 25 km by straight line (same
  sample, and exact full-population value) and by road (best of k, and best of the first 3), with stratified
  bootstrap intervals over sampled tracts. The interval reflects sampling of tracts, not routing error.
- road_adjusted_national_sensitivity.csv: straight-line distances rescaled by the class median ratio.
- road_adjustment_split_half.csv: calibrate the ratio on half the sample, predict the other half, compare with
  observed road shares. Measures the error of the extrapolation.
"""

import numpy as np
import pandas as pd

import _bootstrap  # noqa: F401
from evresilience import national as nat
from evresilience.config import fail, repo_root
from evresilience.guards import write_table
from evresilience.ingestion.afdc_loader import STATES_AND_DC

CLASSES = ["dense", "intermediate", "sparse"]
TH = (10, 25)


def unit_table(p: pd.DataFrame) -> pd.DataFrame:
    """One row per sampled tract. A tract with no road route to any candidate (for example one with no road link
    to the network) keeps its row with road distance set to infinity, so it counts as outside every threshold."""
    ok = p[p["osrm_code"] == "Ok"].dropna(subset=["road_km"]).copy()
    r1 = p[p["rank"] == 1].set_index("sample_id")
    u = pd.DataFrame({
        "density_class": r1["density_class"], "straight_nearest_km": r1["straight_km"],
        "road_rank1_km": r1["road_km"], "snap_m": r1["origin_snap_m"],
    })
    u["ratio"] = u["road_rank1_km"] / u["straight_nearest_km"].where(u["straight_nearest_km"] > 0.05)
    u["road_bestk_km"] = ok.groupby("sample_id")["road_km"].min()
    u["road_bestk_min"] = ok.loc[ok.groupby("sample_id")["road_km"].idxmin()].set_index("sample_id")["road_min"]
    u["road_best3_km"] = ok[ok["rank"] <= 3].groupby("sample_id")["road_km"].min()
    u["best_rank"] = ok.loc[ok.groupby("sample_id")["road_km"].idxmin()].set_index("sample_id")["rank"]
    u["routed"] = u["road_bestk_km"].notna()
    for c in ("road_bestk_km", "road_best3_km"):
        u[c] = u[c].fillna(np.inf)
    return u


def post_strat(shares: dict[str, float], w: dict[str, float]) -> float:
    return float(sum(w[c] * shares[c] for c in CLASSES))


def main() -> int:
    root = repo_root()
    pp = root / "paper" / "tables" / "road_validation_pairs.csv"
    if not pp.exists():
        fail("road_validation_pairs.csv missing; run validate_road_distance.py first.")
    p = pd.read_csv(pp, dtype={"origin_id": str})
    n_pairs, n_ok = len(p), int((p["osrm_code"] == "Ok").sum())
    u = unit_table(p)
    cp = root / "data" / "raw" / "census" / "CenPop2020_Mean_TR.txt"
    gz = root / "data" / "raw" / "census" / "2020_Gaz_tracts_national.txt"
    org = nat.in_scope_origins(nat.load_tract_origins(cp, gz), STATES_AND_DC)
    acc = pd.read_csv(root / "data" / "processed" / "tract_accessibility.csv", dtype={"origin_id": str})
    acc = acc[acc["scenario"] == "dc_any"][["origin_id", "nearest_km"]]
    m = org.merge(acc, on="origin_id", how="inner")
    pop = m["population"].astype(float)
    wcls = m.groupby("density_class_proxy")["population"].sum()
    wcls = (wcls[CLASSES] / wcls[CLASSES].sum()).to_dict()
    rows = []
    for c in CLASSES:
        g = u[u["density_class"] == c]
        a = g["ratio"].dropna()
        r = {"density_class": c, "n_origins": int(len(g)), "ratio_median": a.median(),
             "ratio_p25": a.quantile(.25), "ratio_p75": a.quantile(.75),
             "share_ratio_above_1p3": float((a > 1.3).mean()),
             "road_km_bestk_median": g["road_bestk_km"].median(), "road_min_bestk_median": g["road_bestk_min"].median(),
             "snap_m_median": g["snap_m"].median(),
             "share_best_is_straight_nearest": float((g["best_rank"] == 1).mean()),
             "share_best_within_first3": float((g["best_rank"] <= 3).mean())}
        for t in TH:
            s_in = g["straight_nearest_km"] <= t
            r_in = g["road_bestk_km"] <= t
            r[f"straight_within_{t}km"] = float(s_in.mean())
            r[f"road_within_{t}km"] = float(r_in.mean())
            r[f"road3_within_{t}km"] = float((g["road_best3_km"] <= t).mean())
            r[f"straight_in_road_out_{t}km"] = float((s_in & ~r_in).mean())
        rows.append(r)
    summ = pd.DataFrame(rows)
    summ["evidence_class"] = "modeled"
    summ["is_synthetic_fixture"] = False
    write_table(summ, root / "paper" / "tables" / "road_validation_summary.csv")

    # representation: weighted sample share by state against population share
    su = p[p["rank"] == 1][["sample_id", "origin_id", "density_class"]].merge(
        org[["origin_id", "state"]], on="origin_id", how="left")
    ncls = su.groupby("density_class").size()
    su["w"] = su["density_class"].map(lambda c: wcls[c] / ncls[c])
    samp = su.groupby("state")["w"].sum()
    popst = m.groupby("state")["population"].sum() / pop.sum()
    rep = pd.DataFrame({"pop_share": popst, "sample_share": samp}).fillna({"sample_share": 0.0}).reset_index()
    rep["tracts_sampled"] = rep["state"].map(su.groupby("state").size()).fillna(0).astype(int)
    rep["evidence_class"] = "modeled"
    rep["is_synthetic_fixture"] = False
    write_table(rep, root / "paper" / "tables" / "road_sample_representation.csv")
    rep_stats = pd.DataFrame([{
        "n_states_with_no_sampled_tract": int((rep["tracts_sampled"] == 0).sum()),
        "spearman_state_share": float(rep[["pop_share", "sample_share"]].corr(method="spearman").iloc[0, 1]),
        "max_abs_share_gap_pts": float((rep["pop_share"] - rep["sample_share"]).abs().max() * 100),
        "pop_share_of_unsampled_states_pct": float(rep.loc[rep["tracts_sampled"] == 0, "pop_share"].sum() * 100),
        "n_units": int(len(su)), "evidence_class": "modeled", "is_synthetic_fixture": False}])
    write_table(rep_stats, root / "paper" / "tables" / "road_sample_representation_summary.csv")

    rng = np.random.default_rng(20261224)
    exact = {t: float(pop[m["nearest_km"] <= t].sum() / pop.sum()) for t in TH}
    meas = {"straight_same_sample": ("straight_nearest_km", 10), "road_best_of_k": ("road_bestk_km", 10),
            "road_best_of_3": ("road_best3_km", 10)}
    est = []
    for name, (col, _) in meas.items():
        for t in TH:
            pc = {c: float((u.loc[u["density_class"] == c, col] <= t).mean()) for c in CLASSES}
            pt = post_strat(pc, wcls)
            bs = []
            for _ in range(2000):
                b = {c: float((rng.choice(u.loc[u["density_class"] == c, col].to_numpy(),
                                          size=int((u["density_class"] == c).sum())) <= t).mean()) for c in CLASSES}
                bs.append(post_strat(b, wcls))
            est.append({"measure": name, "threshold_km": t, "pop_share": pt,
                        "ci_lo": float(np.percentile(bs, 2.5)), "ci_hi": float(np.percentile(bs, 97.5)),
                        "n_tracts_routed": int(len(u))})
    # difference estimator: exact full-population straight-line share + sample mean of the paired
    # (road within t) minus (straight within t) indicator. Robust to the sample's own straight-line share
    # departing from the known population value.
    for name, col in (("road_best_of_k_difference_est", "road_bestk_km"), ("road_best_of_3_difference_est", "road_best3_km")):
        for t in TH:
            dcls = {c: (u.loc[u["density_class"] == c, col] <= t).astype(float).to_numpy()
                    - (u.loc[u["density_class"] == c, "straight_nearest_km"] <= t).astype(float).to_numpy() for c in CLASSES}
            pt = exact[t] + post_strat({c: float(dcls[c].mean()) for c in CLASSES}, wcls)
            bs = [exact[t] + post_strat({c: float(rng.choice(dcls[c], size=len(dcls[c])).mean()) for c in CLASSES}, wcls)
                  for _ in range(2000)]
            est.append({"measure": name, "threshold_km": t, "pop_share": pt,
                        "ci_lo": float(np.percentile(bs, 2.5)), "ci_hi": float(np.percentile(bs, 97.5)),
                        "n_tracts_routed": int(len(u))})
    for t in TH:
        est.append({"measure": "straight_full_population_exact", "threshold_km": t, "pop_share": exact[t],
                    "ci_lo": np.nan, "ci_hi": np.nan, "n_tracts_routed": int(len(m))})
    est = pd.DataFrame(est)
    est["evidence_class"] = "modeled"
    est["is_synthetic_fixture"] = False
    write_table(est, root / "paper" / "tables" / "road_direct_national_estimate.csv")

    # ratio-adjusted sensitivity (full tract table)
    out = []
    for label, col in (("median", "ratio_median"), ("p75", "ratio_p75")):
        rmap = summ.set_index("density_class")[col]
        r = m["density_class_proxy"].map(rmap).fillna(1.3)
        for t in TH:
            out.append({"ratio_basis": label, "threshold_km_road": t,
                        "pop_share_road_adjusted": float(pop[m["nearest_km"] * r <= t].sum() / pop.sum())})
    for t in TH:
        out.append({"ratio_basis": "straight_line", "threshold_km_road": t, "pop_share_road_adjusted": exact[t]})
    adj = pd.DataFrame(out)
    adj["evidence_class"] = "modeled"
    adj["is_synthetic_fixture"] = False
    write_table(adj, root / "paper" / "tables" / "road_adjusted_national_sensitivity.csv")

    # split-half test of the extrapolation: calibrate median ratio on A, predict B road share from straight distance
    errs = {t: [] for t in TH}
    for _ in range(500):
        a_idx, b_idx = [], []
        for c in CLASSES:
            ids = u.index[u["density_class"] == c].to_numpy()
            rng.shuffle(ids)
            h = len(ids) // 2
            a_idx += list(ids[:h])
            b_idx += list(ids[h:])
        A, B = u.loc[a_idx], u.loc[b_idx]
        med = A.groupby("density_class")["ratio"].median()
        for t in TH:
            pred, obs = {}, {}
            for c in CLASSES:
                gb = B[B["density_class"] == c]
                pred[c] = float((gb["straight_nearest_km"] * med[c] <= t).mean())
                obs[c] = float((gb["road_bestk_km"] <= t).mean())
            errs[t].append(post_strat(pred, wcls) - post_strat(obs, wcls))
    sh = pd.DataFrame([{"threshold_km": t, "mean_error_pts": float(np.mean(errs[t]) * 100),
                        "p5_error_pts": float(np.percentile(errs[t], 5) * 100),
                        "p95_error_pts": float(np.percentile(errs[t], 95) * 100),
                        "mean_abs_error_pts": float(np.mean(np.abs(errs[t])) * 100), "n_splits": 500}
                       for t in TH])
    sh["evidence_class"] = "modeled"
    sh["is_synthetic_fixture"] = False
    write_table(sh, root / "paper" / "tables" / "road_adjustment_split_half.csv")
    print(f"pairs={n_pairs} ok={n_ok} units={len(u)}")
    for tbl, nd in ((summ.T, 3), (est, 4), (adj, 4), (sh, 3), (rep_stats.T, 3)):
        print(tbl.round(nd).to_string())
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
