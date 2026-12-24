"""Status-observability: how much eligible port-time has *known* status evidence.

Unknown status is its own category. It is never counted as up, down, or covered.
"""

from __future__ import annotations

import pandas as pd

KNOWN = ("available", "occupied", "down", "planned_outage")


def build_status_intervals(
    obs: pd.DataFrame,
    window_start: pd.Timestamp,
    window_end: pd.Timestamp,
    stale_after: pd.Timedelta,
) -> pd.DataFrame:
    """Turn point observations into held intervals.

    Each observation holds until the next observation of the same port, capped at
    ``stale_after`` and at ``window_end``. Time beyond the cap is *unobserved*, not carried over.
    Required columns: port_id, timestamp_utc (tz-aware), status.
    """
    if window_end <= window_start:
        raise ValueError("window_end must be after window_start")
    df = obs.sort_values(["port_id", "timestamp_utc"]).copy()
    nxt = df.groupby("port_id")["timestamp_utc"].shift(-1)
    cap = df["timestamp_utc"] + stale_after
    end = pd.concat([nxt.fillna(window_end), cap, pd.Series(window_end, index=df.index)], axis=1)
    df["interval_end"] = end.min(axis=1)
    df["interval_start"] = df["timestamp_utc"].clip(lower=window_start)
    df["interval_end"] = df["interval_end"].clip(upper=window_end)
    df = df[df["interval_end"] > df["interval_start"]]
    df["seconds"] = (df["interval_end"] - df["interval_start"]).dt.total_seconds()
    return df[["port_id", "status", "interval_start", "interval_end", "seconds"]]


def observability_summary(
    obs: pd.DataFrame,
    eligible_ports: pd.DataFrame,
    window_start: pd.Timestamp,
    window_end: pd.Timestamp,
    stale_after: pd.Timedelta,
    group_cols: list[str] | None = None,
) -> pd.DataFrame:
    """Telemetry coverage by group. eligible_ports: port_id plus group columns."""
    group_cols = group_cols or []
    iv = build_status_intervals(obs, window_start, window_end, stale_after)
    window_s = (window_end - window_start).total_seconds()
    known_s = iv[iv["status"].isin(KNOWN)].groupby("port_id")["seconds"].sum()
    unk_s = iv[iv["status"] == "unknown"].groupby("port_id")["seconds"].sum()
    ports = eligible_ports.drop_duplicates("port_id").copy()
    ports["known_s"] = ports["port_id"].map(known_s).fillna(0.0)
    ports["unknown_status_s"] = ports["port_id"].map(unk_s).fillna(0.0)
    ports["has_any_obs"] = ports["port_id"].isin(obs["port_id"])
    ports["window_s"] = window_s
    if group_cols:
        g = ports.groupby(group_cols, dropna=False)
    else:
        ports["_all"] = "all"
        g = ports.groupby("_all")
    out = g.agg(
        n_eligible_ports=("port_id", "nunique"),
        n_ports_with_any_observation=("has_any_obs", "sum"),
        known_status_seconds=("known_s", "sum"),
        unknown_status_seconds=("unknown_status_s", "sum"),
        eligible_seconds=("window_s", "sum"),
    ).reset_index()
    out["port_observation_rate"] = out["n_ports_with_any_observation"] / out["n_eligible_ports"]
    out["known_time_coverage"] = out["known_status_seconds"] / out["eligible_seconds"]
    return out
