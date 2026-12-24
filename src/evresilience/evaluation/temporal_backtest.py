from __future__ import annotations

import pandas as pd

from evresilience.evaluation.leakage import LeakageError


def chronological_split(
    df: pd.DataFrame,
    time_col: str,
    *,
    train_end: str,
    val_end: str,
    purge_gap: pd.Timedelta | None = None,
    group_col: str | None = None,
) -> dict[str, pd.DataFrame]:
    """train < val < test by time, with a purge gap before each later partition.

    If ``group_col`` is given (session/event id), each group is assigned wholly by its
    *earliest* timestamp, so no session straddles a boundary. Groups whose span crosses into
    the purge gap are dropped, not split.
    """
    purge_gap = pd.Timedelta(0) if purge_gap is None else purge_gap
    t = pd.to_datetime(df[time_col], utc=True)
    te, ve = pd.Timestamp(train_end), pd.Timestamp(val_end)
    if te.tzinfo is None or ve.tzinfo is None:
        raise ValueError("boundaries must be timezone-aware")
    if not te < ve:
        raise ValueError("train_end must precede val_end")
    key_t = t if group_col is None else t.groupby(df[group_col]).transform("min")
    end_t = t if group_col is None else t.groupby(df[group_col]).transform("max")
    part = pd.Series("drop", index=df.index)
    part[(key_t <= te) & (end_t <= te)] = "train"
    part[(key_t >= te + purge_gap) & (key_t <= ve) & (end_t <= ve)] = "val"
    part[(key_t >= ve + purge_gap)] = "test"
    return {k: df[part == k] for k in ("train", "val", "test")}


def assert_temporal_isolation(splits: dict[str, pd.DataFrame], time_col: str) -> None:
    tr, va, te = (pd.to_datetime(splits[k][time_col], utc=True) for k in ("train", "val", "test"))
    for a, b, na, nb in ((tr, va, "train", "val"), (va, te, "val", "test")):
        if len(a) and len(b) and a.max() >= b.min():
            raise LeakageError(f"{na} max time >= {nb} min time")
