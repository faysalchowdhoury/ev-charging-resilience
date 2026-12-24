"""Timezone/DST-safe UTC normalization and no-future joins."""

from __future__ import annotations

import numpy as np
import pandas as pd


def to_utc_with_flags(local_naive: pd.Series, tz: str) -> pd.DataFrame:
    """Localize naive wall-clock times in ``tz`` and convert to UTC.

    Ambiguous (fall-back) and nonexistent (spring-forward) wall times are NOT guessed: they
    become NaT with an explicit flag, so downstream code cannot silently shift records.
    """
    s = pd.to_datetime(local_naive, errors="coerce")
    n = len(s)
    as_dst = s.dt.tz_localize(tz, ambiguous=np.ones(n, dtype=bool), nonexistent="NaT")
    as_std = s.dt.tz_localize(tz, ambiguous=np.zeros(n, dtype=bool), nonexistent="NaT")
    ambiguous = as_dst.notna() & as_std.notna() & (as_dst != as_std)
    nonexistent = s.notna() & as_dst.isna()
    utc = as_std.dt.tz_convert("UTC").where(~ambiguous, pd.NaT)
    flag = pd.Series("ok", index=s.index, dtype="object")
    flag[ambiguous] = "ambiguous_dst"
    flag[nonexistent] = "nonexistent_dst"
    flag[s.isna()] = "unparseable_or_missing"
    return pd.DataFrame({"timestamp_utc": utc, "tz_original": tz, "tz_quality_flag": flag})


def floor_interval(ts_utc: pd.Series, freq: str) -> pd.Series:
    return ts_utc.dt.floor(freq)


def asof_join_no_future(
    left: pd.DataFrame,
    right: pd.DataFrame,
    *,
    on: str,
    by: str | None = None,
    tolerance: pd.Timedelta | None = None,
) -> pd.DataFrame:
    """Attach the most recent right-hand record at or before each left timestamp (never later)."""
    return pd.merge_asof(
        left.sort_values(on),
        right.sort_values(on),
        on=on,
        by=by,
        direction="backward",
        tolerance=tolerance,
    )
