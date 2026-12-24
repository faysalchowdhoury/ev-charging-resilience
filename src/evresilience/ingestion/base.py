"""Base adapter. Reads only local files; never downloads; never guesses column names."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

from evresilience.provenance import build_file_manifest


class SchemaNotVerifiedError(RuntimeError):
    """Raised when canonicalization is requested before a person verified the source schema."""


class MissingInputError(FileNotFoundError):
    pass


@dataclass(frozen=True)
class SourceSpec:
    key: str
    name: str
    access: str                    # public | registration | licensed | user_provided
    evidence_class: str
    urls: tuple[str, ...] = ()
    license_note: str = "See source terms; not machine-verified."
    auto_fetch_allowed: bool = False
    caveats: tuple[str, ...] = ()


@dataclass
class BaseLoader:
    spec: SourceSpec = field(init=False)
    canonical_fields: tuple[str, ...] = field(init=False)

    column_map: dict[str, str] = field(default_factory=dict)       # canonical -> source column
    schema_verified: bool = False
    source_release: str | None = None
    retrieved_at: str | None = None
    timezone: str | None = None
    missing_sentinels: dict[str, list[Any]] = field(default_factory=dict)  # source col -> values

    # ---- reading -------------------------------------------------------------------------
    def read_raw(self, path: str | Path) -> pd.DataFrame:
        p = Path(path)
        if not p.exists():
            raise MissingInputError(f"{self.spec.key}: input file not found: {p}")
        if p.suffix.lower() == ".parquet":
            return pd.read_parquet(p)
        if p.suffix.lower() in (".csv", ".txt"):
            return pd.read_csv(p, dtype=str)  # strings: no silent numeric coercion on read
        raise ValueError(f"{self.spec.key}: unsupported file type {p.suffix}")

    # ---- canonicalization -----------------------------------------------------------------
    def _check_ready(self, raw: pd.DataFrame) -> None:
        if not self.schema_verified:
            raise SchemaNotVerifiedError(
                f"{self.spec.key}: schema_verified is false. Inspect the official dictionary or a "
                f"real file, fill column_map in configs/datasets.yaml, then set schema_verified."
            )
        missing_canon = [f for f in self.canonical_fields if f not in self.column_map]
        if missing_canon:
            raise SchemaNotVerifiedError(f"{self.spec.key}: column_map lacks {missing_canon}")
        absent = [c for c in self.column_map.values() if c not in raw.columns]
        if absent:
            raise KeyError(f"{self.spec.key}: mapped source columns not in file: {absent}")

    def to_canonical(self, raw: pd.DataFrame) -> pd.DataFrame:
        self._check_ready(raw)
        out = raw[list(self.column_map.values())].copy()
        for col, sentinels in self.missing_sentinels.items():
            if col in out.columns:
                out[col] = out[col].where(~out[col].isin([str(s) for s in sentinels]), np.nan)
        out = out.rename(columns={v: k for k, v in self.column_map.items()})
        out = self.post_process(out)
        out["source_name"] = self.spec.name
        out["source_release"] = self.source_release or "UNSPECIFIED"
        out["retrieval_timestamp"] = self.retrieved_at or datetime.now(UTC).isoformat()
        out["evidence_class"] = self.spec.evidence_class
        out["is_synthetic_fixture"] = False
        return out  # no fillna anywhere: missing stays missing

    def post_process(self, df: pd.DataFrame) -> pd.DataFrame:
        return df

    # ---- manifest -------------------------------------------------------------------------
    def manifest(
        self, path: str | Path, df: pd.DataFrame | None = None, time_col: str | None = None
    ) -> dict[str, Any]:
        return build_file_manifest(
            path,
            source_key=self.spec.key,
            source_name=self.spec.name,
            source_release=self.source_release,
            access=self.spec.access,
            license_note=self.spec.license_note,
            origin=f"local file; official refs: {', '.join(self.spec.urls)}",
            df=df,
            time_col=time_col,
            schema_version="verified-by-user" if self.schema_verified else "UNVERIFIED",
            retrieved_at=self.retrieved_at,
        )
