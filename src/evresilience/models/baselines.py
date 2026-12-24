"""Transparent baselines. All statistics are computed from the training frame only."""

from __future__ import annotations

import numpy as np
import pandas as pd


class GlobalMeanBaseline:
    def fit(self, y: pd.Series) -> GlobalMeanBaseline:
        self.mean_ = float(y.mean())
        return self

    def predict(self, n: int) -> np.ndarray:
        return np.full(n, self.mean_)


class TimeOfWeekBaseline:
    """Mean by (local day-of-week, local hour); unseen cells fall back to the training mean."""

    def __init__(self, tz: str):
        self.tz = tz

    def _key(self, ts_utc: pd.Series) -> pd.DataFrame:
        loc = pd.to_datetime(ts_utc, utc=True).dt.tz_convert(self.tz)
        return pd.DataFrame({"dow": loc.dt.dayofweek.to_numpy(), "hour": loc.dt.hour.to_numpy()})

    def fit(self, ts_utc: pd.Series, y: pd.Series) -> TimeOfWeekBaseline:
        k = self._key(ts_utc)
        k["y"] = y.to_numpy()
        self.table_ = k.groupby(["dow", "hour"])["y"].mean()
        self.global_ = float(np.nanmean(y.to_numpy()))
        return self

    def predict(self, ts_utc: pd.Series) -> np.ndarray:
        k = self._key(ts_utc)
        idx = pd.MultiIndex.from_frame(k[["dow", "hour"]])
        return self.table_.reindex(idx).fillna(self.global_).to_numpy()
