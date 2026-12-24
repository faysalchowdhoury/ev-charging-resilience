from __future__ import annotations

import pandas as pd

from evresilience.harmonization.spatial_linkage import linkage_diagnostics, nearest_link


def linkage_threshold_sensitivity(
    points: pd.DataFrame, targets: pd.DataFrame, *, point_id: str, target_id: str,
    thresholds_km: list[float],
) -> pd.DataFrame:
    """Match rate and distance diagnostics at each geographic matching threshold."""
    rows = []
    for t in thresholds_km:
        link = nearest_link(points, targets, point_id=point_id, target_id=target_id, max_km=t)
        rows.append({"threshold_km": t, **linkage_diagnostics(link)})
    return pd.DataFrame(rows)


def missing_data_sensitivity(df: pd.DataFrame, col: str, stat, fracs: list[float],
                             seed: int) -> pd.DataFrame:
    """Re-estimate a statistic after dropping random fractions of rows (missingness stress)."""
    rows = []
    for f in fracs:
        sub = df.sample(frac=1 - f, random_state=seed)
        rows.append({"dropped_frac": f, "n": len(sub), "value": float(stat(sub[col]))})
    return pd.DataFrame(rows)
