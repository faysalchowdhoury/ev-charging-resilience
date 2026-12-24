"""File manifests with SHA-256 and deterministic manifest digests."""

from __future__ import annotations

import hashlib
import json
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import pandas as pd

VOLATILE_KEYS = ("generated_at_utc",)


def sha256_file(path: str | Path, chunk: int = 1 << 20) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for block in iter(lambda: fh.read(chunk), b""):
            h.update(block)
    return h.hexdigest()


def canonical_json(obj: Any) -> str:
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), default=str)


def manifest_digest(manifest: dict[str, Any]) -> str:
    """Digest over content only, so re-generating an identical manifest gives the same hash."""
    stable = {k: v for k, v in manifest.items() if k not in VOLATILE_KEYS and k != "digest"}
    return hashlib.sha256(canonical_json(stable).encode("utf-8")).hexdigest()


def missingness(df: pd.DataFrame) -> dict[str, float]:
    n = len(df)
    return {c: (float(df[c].isna().sum()) / n if n else float("nan")) for c in df.columns}


def build_file_manifest(
    path: str | Path,
    *,
    source_key: str,
    source_name: str,
    source_release: str | None,
    access: str,
    license_note: str | None,
    origin: str,
    df: pd.DataFrame | None = None,
    time_col: str | None = None,
    geo_note: str | None = None,
    schema_version: str | None = None,
    validation: dict[str, Any] | None = None,
    retrieved_at: str | None = None,
) -> dict[str, Any]:
    p = Path(path)
    m: dict[str, Any] = {
        "source_key": source_key,
        "source_name": source_name,
        "origin": origin,
        "file": p.name,
        "size_bytes": p.stat().st_size,
        "sha256": sha256_file(p),
        "source_release": source_release or "UNSPECIFIED",
        "retrieved_at": retrieved_at or "UNSPECIFIED",
        "access": access,
        "license_note": license_note or "UNSPECIFIED",
        "schema_or_dictionary_version": schema_version or "UNVERIFIED",
        "geographic_coverage": geo_note or "UNVERIFIED",
        "validation": validation or {},
        "generated_at_utc": datetime.now(UTC).isoformat(),
    }
    if df is not None:
        m["row_count"] = int(len(df))
        m["missingness"] = missingness(df)
        if time_col and time_col in df.columns:
            ts = pd.to_datetime(df[time_col], utc=True, errors="coerce")
            m["observed_min_timestamp"] = None if ts.isna().all() else ts.min().isoformat()
            m["observed_max_timestamp"] = None if ts.isna().all() else ts.max().isoformat()
    m["digest"] = manifest_digest(m)
    return m


def write_manifest(manifest: dict[str, Any], out: str | Path) -> Path:
    out = Path(out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(manifest, indent=2, sort_keys=True, default=str), encoding="utf-8")
    return out
