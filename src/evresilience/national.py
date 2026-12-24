"""National descriptive pipeline on the real AFDC snapshot + Census 2020 tract population centers.

Everything produced here is either REPORTED (inventory observability) or MODELED (potential
accessibility with a straight-line travel proxy), or SIMULATED (counterfactual removals).
Nothing here measures uptime, failed sessions, or real outages.
"""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

from evresilience.metrics.accessibility import geo_accessibility
from evresilience.models.uncertainty import cluster_bootstrap_ci

CENPOP_COLS = ["STATEFP", "COUNTYFP", "TRACTCE", "POPULATION", "LATITUDE", "LONGITUDE"]
GAZ_COLS = ["USPS", "GEOID", "ALAND", "AWATER", "ALAND_SQMI", "AWATER_SQMI", "INTPTLAT", "INTPTLONG"]
# Density classes are a PROXY, not the Census 2020 urban/rural classification.
DENSITY_BINS = [(-np.inf, 100.0, "sparse"), (100.0, 1000.0, "intermediate"), (1000.0, np.inf, "dense")]
SNAPSHOT_DATE = pd.Timestamp("2026-12-23", tz="UTC")

SCENARIOS = {  # name -> (description, station filter, ports column)
    "dc_any": "public DC fast, any connector",
    "dc_ccs": "public DC fast with CCS (J1772COMBO)",
    "dc_nacs": "public DC fast with NACS (TESLA/J3400)",
    "l2plus": "public Level 2 or DC fast, any connector",
}


class HeaderMismatch(ValueError):
    pass


def load_tract_origins(cenpop: Path, gaz: Path) -> pd.DataFrame:
    cp = pd.read_csv(cenpop, dtype=str, encoding="utf-8-sig")
    if list(cp.columns) != CENPOP_COLS:
        raise HeaderMismatch(f"CenPop header changed: {list(cp.columns)}")
    gz = pd.read_csv(gaz, sep="\t", dtype=str)
    gz.columns = [c.strip() for c in gz.columns]
    if list(gz.columns) != GAZ_COLS:
        raise HeaderMismatch(f"Gazetteer header changed: {list(gz.columns)}")
    o = pd.DataFrame({
        "origin_id": cp["STATEFP"] + cp["COUNTYFP"] + cp["TRACTCE"],
        "state_fips": cp["STATEFP"],
        "population": pd.to_numeric(cp["POPULATION"], errors="coerce"),
        "latitude": pd.to_numeric(cp["LATITUDE"], errors="coerce"),
        "longitude": pd.to_numeric(cp["LONGITUDE"], errors="coerce"),
    })
    g = pd.DataFrame({"origin_id": gz["GEOID"], "state": gz["USPS"],
                      "land_sqmi": pd.to_numeric(gz["ALAND_SQMI"], errors="coerce")})
    o = o.merge(g, on="origin_id", how="left", validate="one_to_one")
    # Population density only where land area is positive; never 0 for water-only tracts.
    o["density_per_sqmi"] = np.where(o["land_sqmi"] > 0, o["population"] / o["land_sqmi"], np.nan)
    cls = pd.Series("unknown", index=o.index)
    for lo, hi, name in DENSITY_BINS:
        cls[(o["density_per_sqmi"] >= lo) & (o["density_per_sqmi"] < hi)] = name
    o["density_class_proxy"] = cls
    o["evidence_class"] = "reported"
    return o


def in_scope_origins(o: pd.DataFrame, states_dc: frozenset[str]) -> pd.DataFrame:
    m = o["state"].isin(states_dc) & o["latitude"].notna() & o["longitude"].notna() & o["population"].notna()
    return o[m].reset_index(drop=True)


def eligible_stations(
    inv: pd.DataFrame, scenario: str, *, include_temporarily_unavailable: bool = False,
    exclude_approximate_geocode: bool = False,
) -> tuple[pd.DataFrame, dict[str, int]]:
    """Station subset + counts of exclusions (documented, never silent)."""
    d = inv[inv["in_scope_50_states_dc"]].copy()
    rep = {"in_scope": len(d)}
    ok_status = d["status_code"].isin(["E", "T"] if include_temporarily_unavailable else ["E"])
    d = d[ok_status]
    rep["after_status_filter"] = len(d)
    d = d[d["public_access"].astype("boolean").fillna(False).astype(bool)]
    rep["after_public_unrestricted"] = len(d)
    d = d[d["latitude"].notna() & d["longitude"].notna()]
    rep["after_coordinates"] = len(d)
    if exclude_approximate_geocode:
        d = d[~d["quality_flags"].fillna("").str.contains("geocode_approximate")]
    conn = d["connector_types"].fillna("")
    dc = d["ev_dc_fast"].fillna(0) > 0
    if scenario == "dc_any":
        d, ports = d[dc], d["ev_dc_fast"]
    elif scenario == "dc_ccs":
        m = dc & conn.str.contains("J1772COMBO")
        d, ports = d[m], d["ev_dc_fast"]
    elif scenario == "dc_nacs":
        m = dc & conn.str.contains("TESLA")
        d, ports = d[m], d["ev_dc_fast"]
    elif scenario == "l2plus":
        m = dc | (d["ev_level2"].fillna(0) > 0)
        d = d[m]
        ports = d["ev_level2"].fillna(0) + d["ev_dc_fast"].fillna(0)
    else:
        raise ValueError(scenario)
    d = d.assign(n_ports=ports.reindex(d.index).astype(float))
    rep["after_scenario_filter"] = len(d)
    return d.reset_index(drop=True), rep


def run_accessibility(origins: pd.DataFrame, stations: pd.DataFrame, params: dict) -> pd.DataFrame:
    return geo_accessibility(
        origins, stations, radius_km=params["radius_km"], thresholds_km=tuple(params["thresholds_km"]),
        beta=params["decay_beta_per_min"], circuity=params["circuity"], speed_kmh=params["speed_kmh"])


def weighted_quantile(x: np.ndarray, w: np.ndarray, q: float) -> float:
    m = np.isfinite(x) & np.isfinite(w) & (w > 0)
    if not m.any():
        return float("nan")
    x, w = x[m], w[m]
    i = np.argsort(x)
    cw = np.cumsum(w[i]) / w.sum()
    return float(x[i][np.searchsorted(cw, q)])


def coverage_by_state(acc: pd.DataFrame, origins: pd.DataFrame, thresholds: list[float]) -> pd.DataFrame:
    d = origins[["origin_id", "state", "population", "density_class_proxy"]].merge(acc, on="origin_id")
    rows = []
    for st, g in d.groupby("state"):
        r = {"state": st, "population": g["population"].sum(), "n_tracts": len(g)}
        for t in thresholds:
            r[f"pop_within_{t:g}km"] = g.loc[g[f"n_within_{t:g}km"] > 0, "population"].sum()
        r["median_nearest_km_popweighted"] = weighted_quantile(
            g["nearest_km"].to_numpy(), g["population"].to_numpy(), 0.5)
        rows.append(r)
    out = pd.DataFrame(rows)
    for t in thresholds:
        out[f"share_pop_within_{t:g}km"] = out[f"pop_within_{t:g}km"] / out["population"]
    return out


def national_share_ci(by_state: pd.DataFrame, t: float, *, n_boot: int, seed: int) -> dict[str, float]:
    """Cluster bootstrap over states (~51 clusters). Resamples states, not tracts."""
    def stat(df: pd.DataFrame) -> float:
        return float(df[f"pop_within_{t:g}km"].sum() / df["population"].sum())
    pt, lo, hi = cluster_bootstrap_ci(by_state, "state", stat, n_boot=n_boot, seed=seed)
    return {"threshold_km": t, "share": pt, "ci_low": lo, "ci_high": hi, "n_state_clusters": len(by_state)}


def coverage_by_density(acc: pd.DataFrame, origins: pd.DataFrame, thresholds: list[float]) -> pd.DataFrame:
    d = origins[["origin_id", "population", "density_class_proxy"]].merge(acc, on="origin_id")
    rows = []
    for k, g in d.groupby("density_class_proxy"):
        r = {"density_class_proxy": k, "population": g["population"].sum(), "n_tracts": len(g)}
        for t in thresholds:
            r[f"share_pop_within_{t:g}km"] = g.loc[g[f"n_within_{t:g}km"] > 0, "population"].sum() / g["population"].sum()
        r["median_nearest_km_popweighted"] = weighted_quantile(
            g["nearest_km"].to_numpy(), g["population"].to_numpy(), 0.5)
        rows.append(r)
    return pd.DataFrame(rows)


def inventory_observability(inv: pd.DataFrame, by: str, *, min_n: int = 1) -> pd.DataFrame:
    """What the REPORTED inventory tells us about its own quality. No uptime is implied."""
    d = inv[inv["in_scope_50_states_dc"]].copy()
    conf = pd.to_datetime(d["date_last_confirmed"], utc=True, errors="coerce")
    d["days_since_confirmed"] = (SNAPSHOT_DATE - conf).dt.days
    fl = d["quality_flags"].fillna("")
    d["f_ports_missing"] = fl.str.contains("port_counts_missing")
    d["f_connector_missing"] = fl.str.contains("connector_missing")
    d["f_geocode_approx"] = fl.str.contains("geocode_approximate")
    d["f_public_unknown"] = fl.str.contains("public_access_unknown")
    g = d.groupby(by, dropna=False)
    out = g.agg(
        n_stations=("station_id", "size"),
        share_status_temporarily_unavailable=("status_code", lambda s: (s == "T").mean()),
        share_status_planned=("status_code", lambda s: (s == "P").mean()),
        share_never_confirmed_missing_date=("days_since_confirmed", lambda s: s.isna().mean()),
        median_days_since_confirmed=("days_since_confirmed", "median"),
        share_not_confirmed_365d=("days_since_confirmed", lambda s: (s > 365).mean()),
        share_port_counts_missing=("f_ports_missing", "mean"),
        share_connector_missing=("f_connector_missing", "mean"),
        share_geocode_approximate=("f_geocode_approx", "mean"),
    ).reset_index()
    out["port_status_time_series_available"] = False   # AFDC provides none
    return out[out["n_stations"] >= min_n].sort_values("n_stations", ascending=False)


def redundancy_bin(n: pd.Series) -> pd.Series:
    return pd.cut(n, bins=[0, 1, 4, 9, 19, np.inf], labels=["1", "2-4", "5-9", "10-19", "20+"])


def removal_loss_table(before: pd.DataFrame, after: pd.DataFrame, origins: pd.DataFrame,
                       scenario_id: str, redundancy_col: str) -> pd.DataFrame:
    """Per-tract before/after for a SIMULATED removal. Only tracts with baseline reach (>0)."""
    m = before[["origin_id", redundancy_col, "decay_sum", "nearest_km"]].merge(
        after[["origin_id", redundancy_col, "decay_sum", "nearest_km"]], on="origin_id", suffixes=("_before", "_after"))
    m = m.merge(origins[["origin_id", "state", "population", "density_class_proxy"]], on="origin_id")
    m = m[m["decay_sum_before"] > 0].copy()
    m["relative_loss"] = 1 - m["decay_sum_after"] / m["decay_sum_before"]
    m["lost_all_reach"] = (m[f"{redundancy_col}_before"] > 0) & (m[f"{redundancy_col}_after"] == 0)
    m["redundancy_bin"] = redundancy_bin(m[f"{redundancy_col}_before"])
    m["scenario_id"] = scenario_id
    m["evidence_class"] = "simulated"
    m["is_synthetic_fixture"] = False
    return m


def summarize_losses(loss: pd.DataFrame) -> pd.DataFrame:
    def agg(g: pd.DataFrame) -> pd.Series:
        w = g["population"]
        return pd.Series({
            "n_tract_draws": len(g), "population_weight": w.sum(),
            "mean_relative_loss_popweighted": np.average(g["relative_loss"], weights=w) if w.sum() > 0 else np.nan,
            "share_pop_losing_all_reach": g.loc[g["lost_all_reach"], "population"].sum() / w.sum() if w.sum() > 0 else np.nan,
        })
    return loss.groupby(["scenario_type", "redundancy_bin"], observed=True).apply(agg, include_groups=False).reset_index()


# ---------------------------------------------------------------------------------------------
# Audit-driven additions: station funnel, travel burden, per-event summaries.
# ---------------------------------------------------------------------------------------------
def station_funnel(inv: pd.DataFrame) -> pd.DataFrame:
    """Waterfall from the raw AFDC rows to the stations used in each accessibility scenario.
    The final row of each scenario equals len(eligible_stations(...)) (tested)."""
    rows = []
    for sc in SCENARIOS:
        d = inv
        steps = [("all AFDC electric rows", d)]
        d = d[d["in_scope_50_states_dc"]]
        steps.append(("in 50 states + DC (territories removed)", d))
        conn = d["connector_types"].fillna("")
        dc = d["ev_dc_fast"].fillna(0) > 0
        mask = {"dc_any": dc, "dc_ccs": dc & conn.str.contains("J1772COMBO"),
                "dc_nacs": dc & conn.str.contains("TESLA"),
                "l2plus": dc | (d["ev_level2"].fillna(0) > 0)}[sc]
        d = d[mask]
        steps.append((f"scenario class: {SCENARIOS[sc]} (all statuses, all access)", d))
        d = d[d["status_code"] == "E"]
        steps.append(("reported status E (T and P removed)", d))
        d = d[d["public_access"].astype("boolean").fillna(False).astype(bool)]
        steps.append(("public and unrestricted (private, patron-only, unknown removed)", d))
        d = d[d["latitude"].notna() & d["longitude"].notna()]
        steps.append(("has coordinates", d))
        prev = None
        for name, x in steps:
            rows.append({"scenario": sc, "step": name, "n_stations": len(x),
                         "n_removed_at_step": 0 if prev is None else prev - len(x)})
            prev = len(x)
    return pd.DataFrame(rows)


def delta_nearest(df: pd.DataFrame) -> pd.Series:
    return df["nearest_km_after"] - df["nearest_km_before"]


def burden_stats(g: pd.DataFrame) -> pd.Series:
    """Population-weighted travel-burden summary over tracts that had baseline reach."""
    w = g["population"].to_numpy(float)
    d = g["delta_nearest_km"].to_numpy(float)
    tot = w.sum()
    return pd.Series({
        "population": tot,
        "share_pop_losing_all_reach": g.loc[g["lost_all_reach"], "population"].sum() / tot if tot else np.nan,
        "mean_delta_nearest_km": np.average(d, weights=w) if tot else np.nan,
        "p90_delta_nearest_km": weighted_quantile(d, w, 0.9),
        "share_pop_delta_gt_5km": w[d > 5].sum() / tot if tot else np.nan,
        "share_pop_delta_gt_10km": w[d > 10].sum() / tot if tot else np.nan,
    })


def summarize_by_event(loss: pd.DataFrame) -> pd.DataFrame:
    """One row per disruption event (a seeded random draw or a localized center)."""
    loss = loss.assign(delta_nearest_km=delta_nearest(loss))
    return (loss.groupby(["scenario_type", "scenario_id"]).apply(burden_stats, include_groups=False)
            .reset_index())


def summarize_event_distribution(events: pd.DataFrame) -> pd.DataFrame:
    """Distribution ACROSS events: the unit of analysis for localized disruption."""
    rows = []
    for st, g in events.groupby("scenario_type"):
        for metric in ("share_pop_losing_all_reach", "mean_delta_nearest_km", "share_pop_delta_gt_10km"):
            v = g[metric].dropna()
            rows.append({"scenario_type": st, "metric": metric, "n_events": len(v),
                         "median": v.median(), "p25": v.quantile(0.25), "p75": v.quantile(0.75),
                         "p90": v.quantile(0.9), "max": v.max()})
    return pd.DataFrame(rows)


def summarize_burden_by_bin(loss: pd.DataFrame) -> pd.DataFrame:
    loss = loss.assign(delta_nearest_km=delta_nearest(loss))
    return (loss.groupby(["scenario_type", "redundancy_bin"], observed=True)
            .apply(burden_stats, include_groups=False).reset_index())


def independent_removal_check(loss: pd.DataFrame, p: float) -> pd.DataFrame:
    """Observed share losing all reach vs the analytic expectation p**k for independent removal
    (k = baseline stations in reach). Shows how much of the random-removal result is design."""
    r = loss[loss["scenario_type"] == "station_removal"].copy()
    r["expected"] = p ** r["n_within_25km_before"]
    rows = []
    for b, g in r.groupby("redundancy_bin", observed=True):
        w = g["population"]
        rows.append({"redundancy_bin": b, "population_weight": w.sum(),
                     "observed_share_losing_all": g.loc[g["lost_all_reach"], "population"].sum() / w.sum(),
                     "expected_if_independent_p_pow_k": float(np.average(g["expected"], weights=w))})
    return pd.DataFrame(rows)
