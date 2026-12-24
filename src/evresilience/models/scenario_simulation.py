"""Counterfactual scenarios. Every output row is evidence_class='simulated' and lives in its own
table; nothing here may be written to an observed outcome table (guards.write_table enforces)."""

from __future__ import annotations

import numpy as np
import pandas as pd

from evresilience.harmonization.spatial_linkage import haversine_km
from evresilience.metrics.accessibility import potential_accessibility

SIM_CLASS = "simulated"


def localized_removal_ids(
    stations: pd.DataFrame, center_lat: float, center_lon: float, radius_km: float
) -> list[str]:
    d = haversine_km(stations["latitude"], stations["longitude"], center_lat, center_lon)
    return stations.loc[d <= radius_km, "station_id"].tolist()


def random_removal_ids(stations: pd.DataFrame, frac: float, seed: int) -> list[str]:
    rng = np.random.default_rng(seed)
    n = int(round(frac * len(stations)))
    return sorted(rng.choice(stations["station_id"].to_numpy(), size=n, replace=False).tolist())


def derate(stations: pd.DataFrame, factor: float) -> pd.DataFrame:
    if not 0 < factor <= 1:
        raise ValueError("derating factor must be in (0, 1]")
    out = stations.copy()
    out["n_ports"] = out["n_ports"] * factor   # effective ports; fractional by construction
    return out


def simulate_removal(
    od: pd.DataFrame,
    stations: pd.DataFrame,
    origins: list[str],
    removed: list[str],
    *,
    scenario_id: str,
    scenario_type: str,
    max_minutes: float,
    beta: float,
    seed: int | None = None,
) -> pd.DataFrame:
    """Per-origin potential accessibility before vs after removal. Output is simulated."""
    base = potential_accessibility(od, stations, origins, max_minutes=max_minutes, beta=beta)
    after = potential_accessibility(
        od, stations[~stations["station_id"].isin(removed)], origins,
        max_minutes=max_minutes, beta=beta,
    )
    out = pd.DataFrame({
        "origin_id": base["origin_id"],
        "scenario_id": scenario_id,
        "scenario_type": scenario_type,
        "n_removed": len(removed),
        "n_alternatives_before": base["n_within"],
        "decay_sum_before": base["decay_sum"],
        "decay_sum_after": after["decay_sum"],
        "nearest_min_before": base["nearest_min"],
        "nearest_min_after": after["nearest_min"],
        "seed": seed,
    })
    out["relative_loss"] = np.where(
        out["decay_sum_before"] > 0, 1 - out["decay_sum_after"] / out["decay_sum_before"], np.nan
    )
    out["evidence_class"] = SIM_CLASS
    out["is_synthetic_fixture"] = False
    return out


def assert_all_simulated(df: pd.DataFrame) -> None:
    if "evidence_class" not in df.columns or not (df["evidence_class"] == SIM_CLASS).all():
        raise ValueError("simulation output must be entirely evidence_class='simulated'")
