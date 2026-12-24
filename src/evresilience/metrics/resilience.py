"""Resilience metrics: baseline, disruption interval, performance function, loss, minimum
performance, recovery, area-under-loss. The same math serves empirical and simulated series;
the evidence class is carried on the result and must match the data's provenance."""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd


@dataclass(frozen=True)
class ResilienceResult:
    baseline: float
    min_performance_rel: float
    time_of_min: pd.Timestamp
    max_loss_rel: float
    area_under_loss_rel_hours: float
    recovery_hours: float | None      # None = not recovered by end of series (right-censored)
    recovered: bool
    n_missing_in_window: int
    evidence_class: str               # 'observed' (empirical) or 'simulated'


def pre_event_baseline(
    t: pd.Series, perf: pd.Series, disruption_start: pd.Timestamp, window_hours: float
) -> float:
    m = (t < disruption_start) & (t >= disruption_start - pd.Timedelta(hours=window_hours))
    vals = perf[m].dropna()
    if vals.empty:
        raise ValueError("no pre-event observations in baseline window")
    return float(vals.median())


def resilience_metrics(
    t: pd.Series,
    perf: pd.Series,
    *,
    baseline: float,
    disruption_start: pd.Timestamp,
    disruption_end: pd.Timestamp,
    evidence_class: str,
    recovery_threshold: float = 0.95,
    allow_missing: bool = False,
) -> ResilienceResult:
    """Relative performance P = perf / baseline. Loss L = max(0, 1 - P).
    Missing performance values are never interpolated; if any fall in the evaluation window
    the call fails unless ``allow_missing`` (then they are skipped and counted)."""
    if baseline <= 0 or not np.isfinite(baseline):
        raise ValueError("baseline must be positive and finite")
    if evidence_class not in ("observed", "simulated"):
        raise ValueError("evidence_class must be 'observed' or 'simulated'")
    df = pd.DataFrame({"t": pd.to_datetime(t).to_numpy(), "p": perf.to_numpy(float) / baseline})
    df = df[df["t"] >= disruption_start].sort_values("t")
    win = df[df["t"] <= disruption_end]
    n_missing = int(df["p"].isna().sum())
    if n_missing and not allow_missing:
        raise ValueError(f"{n_missing} missing performance values after disruption start")
    df = df.dropna(subset=["p"])
    win = df[df["t"] <= disruption_end]
    if win.empty:
        raise ValueError("no observations inside the disruption window")
    i_min = df["p"].idxmin()
    t_min, p_min = df.loc[i_min, "t"], float(df.loc[i_min, "p"])
    loss = (1 - df["p"]).clip(lower=0)
    after_min = df[df["t"] >= t_min]
    rec = after_min[after_min["p"] >= recovery_threshold]
    rec_t = rec["t"].iloc[0] if len(rec) else None
    end = rec_t if rec_t is not None else df["t"].iloc[-1]
    seg = df[(df["t"] <= end)]
    hours = (seg["t"] - seg["t"].iloc[0]).dt.total_seconds().to_numpy() / 3600
    seg_loss = (1 - seg["p"]).clip(lower=0).to_numpy()
    auc = float(np.trapezoid(seg_loss, hours)) if len(seg) > 1 else 0.0
    return ResilienceResult(
        baseline=baseline,
        min_performance_rel=p_min,
        time_of_min=pd.Timestamp(t_min),
        max_loss_rel=float(loss.max()),
        area_under_loss_rel_hours=auc,
        recovery_hours=None if rec_t is None else float((rec_t - disruption_start).total_seconds() / 3600),
        recovered=rec_t is not None,
        n_missing_in_window=n_missing,
        evidence_class=evidence_class,
    )
