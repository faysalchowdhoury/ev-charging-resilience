"""Nearest-neighbour linkage with explicit distance thresholds and diagnostics."""

from __future__ import annotations

import numpy as np
import pandas as pd

EARTH_RADIUS_KM = 6371.0088


def haversine_km(lat1, lon1, lat2, lon2):
    lat1, lon1, lat2, lon2 = map(np.radians, (lat1, lon1, lat2, lon2))
    a = np.sin((lat2 - lat1) / 2) ** 2 + np.cos(lat1) * np.cos(lat2) * np.sin((lon2 - lon1) / 2) ** 2
    return 2 * EARTH_RADIUS_KM * np.arcsin(np.sqrt(a))


def nearest_link(
    points: pd.DataFrame,
    targets: pd.DataFrame,
    *,
    point_id: str,
    target_id: str,
    max_km: float,
    lat: str = "latitude",
    lon: str = "longitude",
) -> pd.DataFrame:
    """For each point find the nearest target. Beyond ``max_km`` the match is left unmatched
    (NaN id, matched=False) rather than forced. Distance is always reported."""
    if max_km <= 0:
        raise ValueError("max_km must be positive")
    if targets.empty:
        return pd.DataFrame(
            {point_id: points[point_id], f"{target_id}_nearest": np.nan,
             "distance_km": np.nan, "matched": False}
        )
    plat, plon = points[lat].to_numpy(float)[:, None], points[lon].to_numpy(float)[:, None]
    tlat, tlon = targets[lat].to_numpy(float)[None, :], targets[lon].to_numpy(float)[None, :]
    d = haversine_km(plat, plon, tlat, tlon)
    d = np.where(np.isnan(d), np.inf, d)  # missing coordinates never match
    idx = d.argmin(axis=1)
    dist = d[np.arange(len(points)), idx]
    ok = np.isfinite(dist) & (dist <= max_km)
    return pd.DataFrame(
        {
            point_id: points[point_id].to_numpy(),
            f"{target_id}_nearest": np.where(ok, targets[target_id].to_numpy()[idx], None),
            "distance_km": np.where(np.isfinite(dist), dist, np.nan),
            "matched": ok,
        }
    )


def linkage_diagnostics(link: pd.DataFrame) -> dict[str, float]:
    d = link["distance_km"].dropna()
    return {
        "n": int(len(link)),
        "match_rate": float(link["matched"].mean()) if len(link) else float("nan"),
        "median_distance_km": float(d.median()) if len(d) else float("nan"),
        "p95_distance_km": float(d.quantile(0.95)) if len(d) else float("nan"),
    }
