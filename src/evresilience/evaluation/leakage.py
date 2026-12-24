"""Explicit leakage checks and split manifests."""

from __future__ import annotations

import json
import re
from collections.abc import Iterable, Mapping
from pathlib import Path

import pandas as pd

from evresilience.provenance import manifest_digest

IDENTITY_COLUMNS = ("site_id", "station_id", "port_id", "evse_id", "session_id")
FUTURE_PATTERN = re.compile(r"(^|_)(future|next|lead|forecast_actual)(_|$)", re.I)


class LeakageError(AssertionError):
    pass


def assert_no_overlap(a: Iterable, b: Iterable, what: str) -> None:
    inter = set(a) & set(b)
    if inter:
        raise LeakageError(f"{what}: {len(inter)} shared ids, e.g. {sorted(map(str, inter))[:3]}")


def assert_no_identity_features(feature_cols: Iterable[str]) -> None:
    bad = [c for c in feature_cols if c in IDENTITY_COLUMNS or c.endswith("_id")]
    if bad:
        raise LeakageError(f"identity columns used as features: {bad}")


def assert_no_future_named_features(feature_cols: Iterable[str]) -> None:
    bad = [c for c in feature_cols if FUTURE_PATTERN.search(c)]
    if bad:
        raise LeakageError(f"features look forward in time: {bad}")


def assert_features_not_after_target(feature_time: pd.Series, target_time: pd.Series) -> None:
    """Every feature timestamp must be <= its row's target timestamp."""
    late = (pd.to_datetime(feature_time, utc=True) > pd.to_datetime(target_time, utc=True)).sum()
    if late:
        raise LeakageError(f"{int(late)} rows use features timestamped after the target time")


def write_split_manifest(splits: Mapping[str, Iterable], path: str | Path, meta: dict) -> dict:
    body = {"meta": meta, "splits": {k: sorted(map(str, v)) for k, v in splits.items()}}
    # pairwise overlap test recorded in the manifest
    names = sorted(body["splits"])
    overlaps = {
        f"{a}&{b}": len(set(body["splits"][a]) & set(body["splits"][b]))
        for i, a in enumerate(names) for b in names[i + 1:]
    }
    body["pairwise_overlap"] = overlaps
    body["digest"] = manifest_digest(body)
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(body, indent=2, sort_keys=True), encoding="utf-8")
    if any(overlaps.values()):
        raise LeakageError(f"split overlap: {overlaps}")
    return body
