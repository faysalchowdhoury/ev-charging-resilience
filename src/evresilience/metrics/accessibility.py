"""Potential (inventory-based) and status-adjusted accessibility from a supplied OD travel-time table.

No routing engine is bundled: travel times must be supplied and their basis recorded.
"""

from __future__ import annotations

import numpy as np
import pandas as pd


def compatible_stations(
    stations: pd.DataFrame,
    connector: str,
    *,
    allowed_classes: set[str] | None = None,
    public_only: bool = True,
) -> pd.DataFrame:
    """Filter by connector, charging class and access. Requires verified canonical columns:
    connector_types (list[str]), charging_class, public_access (bool)."""
    m = stations["connector_types"].apply(lambda c: connector in c)
    if allowed_classes is not None:
        m &= stations["charging_class"].isin(allowed_classes)
    if public_only:
        m &= stations["public_access"].fillna(False).astype(bool)
    return stations[m]


def potential_accessibility(
    od: pd.DataFrame,
    stations: pd.DataFrame,
    origins: list[str],
    *,
    max_minutes: float,
    beta: float,
) -> pd.DataFrame:
    """Per-origin inventory-based potential accessibility.

    od: origin_id, station_id, travel_time_min. stations: station_id, n_ports.
    Outputs: nearest_min (NaN when none within reach; never 0), n_within (redundancy count),
    ports_within, decay_sum = sum(n_ports * exp(-beta t)).
    Adding a compatible station can only add terms: n_within/decay_sum cannot fall and
    nearest_min cannot rise.
    """
    ports = stations.set_index("station_id")["n_ports"]
    d = od[od["station_id"].isin(ports.index)].dropna(subset=["travel_time_min"]).copy()
    d["ports"] = d["station_id"].map(ports).fillna(0)
    reach = d[d["travel_time_min"] <= max_minutes]
    reach = reach.assign(w=reach["ports"] * np.exp(-beta * reach["travel_time_min"]))
    g = reach.groupby("origin_id")
    out = pd.DataFrame({"origin_id": origins}).set_index("origin_id")
    out["nearest_min"] = d.groupby("origin_id")["travel_time_min"].min()
    out["n_within"] = g["station_id"].nunique()
    out["ports_within"] = g["ports"].sum()
    out["decay_sum"] = g["w"].sum()
    out[["n_within", "ports_within", "decay_sum"]] = out[
        ["n_within", "ports_within", "decay_sum"]
    ].fillna(0)  # zero is a legitimate count/sum here: no compatible station in reach
    out["accessibility_type"] = "potential_inventory"
    out["evidence_class"] = "modeled"
    return out.reset_index()


def status_adjusted_accessibility(
    od: pd.DataFrame,
    stations: pd.DataFrame,
    status_latest: pd.DataFrame,
    origins: list[str],
    *,
    max_minutes: float,
    beta: float,
    min_status_coverage: float,
) -> pd.DataFrame:
    """Drop stations observed 'down'; keep unknown-status stations and report coverage.

    status_latest: station_id, status in {available, occupied, down, planned_outage, unknown}.
    Rows where the share of in-reach stations with observed (non-unknown) status is below
    ``min_status_coverage`` return NaN adjusted values: no claim is made there.
    """
    st = status_latest.set_index("station_id")["status"]
    base = potential_accessibility(od, stations, origins, max_minutes=max_minutes, beta=beta)
    in_reach = od[(od["travel_time_min"] <= max_minutes) & od["station_id"].isin(stations["station_id"])]
    in_reach = in_reach.assign(status=in_reach["station_id"].map(st).fillna("unknown"))
    in_reach["observed"] = in_reach["status"] != "unknown"
    cov = in_reach.groupby("origin_id")["observed"].mean()
    keep_ids = stations.loc[
        ~stations["station_id"].map(st).isin(["down", "planned_outage"]), "station_id"
    ]
    adj = potential_accessibility(
        od, stations[stations["station_id"].isin(keep_ids)], origins,
        max_minutes=max_minutes, beta=beta,
    )
    out = base[["origin_id"]].copy()
    out["status_coverage"] = out["origin_id"].map(cov)
    ok = out["status_coverage"] >= min_status_coverage
    for col in ("nearest_min", "n_within", "ports_within", "decay_sum"):
        out[f"{col}_adj"] = np.where(ok, adj[col].to_numpy(), np.nan)
    out["accessibility_type"] = "status_adjusted"
    out["evidence_class"] = "modeled"
    return out


# ---------------------------------------------------------------------------------------------
# National-scale potential accessibility from coordinates (no OD table).
# Travel time is a STRAIGHT-LINE PROXY, not road time: minutes = km * circuity / speed * 60.
# Results must be labelled travel_time_basis="euclidean_proxy".
# ---------------------------------------------------------------------------------------------
EARTH_RADIUS_KM = 6371.0088


def geo_accessibility(
    origins: pd.DataFrame,
    stations: pd.DataFrame,
    *,
    radius_km: float,
    thresholds_km: tuple[float, ...] = (10.0, 25.0),
    beta: float,
    circuity: float,
    speed_kmh: float,
    chunk: int = 2000,
) -> pd.DataFrame:
    """Per-origin potential accessibility. origins: origin_id, latitude, longitude.
    stations: latitude, longitude, n_ports (no missing coordinates/ports; filter beforehand).

    nearest_km is the true nearest distance (NaN only if there are no stations). Counts and
    decay sums cover stations within ``radius_km``; zero there means none in reach.
    Adding a station can only raise counts/decay and lower nearest_km (monotone).
    """
    from sklearn.neighbors import BallTree

    if stations[["latitude", "longitude", "n_ports"]].isna().any().any():
        raise ValueError("stations must have no missing coordinates or n_ports")
    out = pd.DataFrame({"origin_id": origins["origin_id"].to_numpy()})
    n_o = len(origins)
    nearest = np.full(n_o, np.nan)
    counts = {t: np.zeros(n_o, dtype=np.int64) for t in thresholds_km}
    ports_in = np.zeros(n_o)
    decay = np.zeros(n_o)
    if len(stations):
        tree = BallTree(np.radians(stations[["latitude", "longitude"]].to_numpy(float)), metric="haversine")
        ports = stations["n_ports"].to_numpy(float)
        pts = np.radians(origins[["latitude", "longitude"]].to_numpy(float))
        d1, _ = tree.query(pts, k=1)
        nearest = d1[:, 0] * EARTH_RADIUS_KM
        for s in range(0, n_o, chunk):
            ind, dist = tree.query_radius(pts[s:s + chunk], r=radius_km / EARTH_RADIUS_KM, return_distance=True)
            for k, (ix, dd) in enumerate(zip(ind, dist, strict=True)):
                if len(ix) == 0:
                    continue
                km = dd * EARTH_RADIUS_KM
                i = s + k
                for t in thresholds_km:
                    counts[t][i] = int((km <= t).sum())
                ports_in[i] = ports[ix].sum()
                decay[i] = float((ports[ix] * np.exp(-beta * km * circuity / speed_kmh * 60.0)).sum())
    out["nearest_km"] = nearest
    out["nearest_min_proxy"] = nearest * circuity / speed_kmh * 60.0
    for t in thresholds_km:
        out[f"n_within_{t:g}km"] = counts[t]
    out["ports_within_radius"] = ports_in
    out["decay_sum"] = decay
    out["accessibility_type"] = "potential_inventory"
    out["travel_time_basis"] = "euclidean_proxy"
    out["evidence_class"] = "modeled"
    return out
