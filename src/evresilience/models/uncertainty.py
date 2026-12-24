"""Cluster bootstrap and split-conformal intervals. Calibration data must be disjoint from test."""

from __future__ import annotations

from collections.abc import Callable

import numpy as np
import pandas as pd


def cluster_bootstrap_ci(
    df: pd.DataFrame,
    cluster_col: str,
    stat: Callable[[pd.DataFrame], float],
    *,
    n_boot: int,
    seed: int,
    alpha: float = 0.05,
) -> tuple[float, float, float]:
    """Resample whole clusters (site/state) with replacement. Returns (point, low, high)."""
    rng = np.random.default_rng(seed)
    groups = {k: g for k, g in df.groupby(cluster_col)}
    keys = list(groups)
    if len(keys) < 2:
        raise ValueError("need at least 2 clusters for a cluster bootstrap")
    vals = []
    for _ in range(n_boot):
        pick = rng.choice(len(keys), size=len(keys), replace=True)
        vals.append(stat(pd.concat([groups[keys[i]] for i in pick], ignore_index=True)))
    lo, hi = np.nanquantile(vals, [alpha / 2, 1 - alpha / 2])
    return float(stat(df)), float(lo), float(hi)


class SplitConformal:
    """Absolute-residual split conformal. fit() takes a calibration set that was not used for
    model fitting; interval() applies to anything else. Coverage is empirical, not assumed."""

    def fit(self, y_cal: np.ndarray, pred_cal: np.ndarray, alpha: float,
            cal_ids: np.ndarray | None = None) -> SplitConformal:
        resid = np.abs(np.asarray(y_cal, float) - np.asarray(pred_cal, float))
        n = len(resid)
        if n < int(np.ceil(1 / alpha)):
            raise ValueError("calibration set too small for requested alpha")
        q = np.ceil((n + 1) * (1 - alpha)) / n
        self.q_ = float(np.quantile(resid, min(q, 1.0), method="higher"))
        self.alpha_ = alpha
        self.cal_ids_ = None if cal_ids is None else set(map(str, cal_ids))
        return self

    def interval(self, pred: np.ndarray, test_ids: np.ndarray | None = None):
        if test_ids is not None and self.cal_ids_ is not None:
            overlap = self.cal_ids_ & set(map(str, test_ids))
            if overlap:
                raise ValueError(f"calibration/test overlap: {len(overlap)} ids")
        pred = np.asarray(pred, float)
        return pred - self.q_, pred + self.q_
