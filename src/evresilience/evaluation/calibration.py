from __future__ import annotations

import numpy as np
import pandas as pd


def coverage_by_group(
    y: np.ndarray, lo: np.ndarray, hi: np.ndarray, groups: pd.Series, *, nominal: float
) -> pd.DataFrame:
    """Empirical interval coverage by geography/subgroup, next to the nominal level."""
    d = pd.DataFrame({"g": groups.to_numpy(), "hit": (y >= lo) & (y <= hi),
                      "width": hi - lo})
    out = d.groupby("g").agg(n=("hit", "size"), coverage=("hit", "mean"),
                             mean_width=("width", "mean")).reset_index()
    out["nominal"] = nominal
    out["gap"] = out["coverage"] - nominal
    return out
