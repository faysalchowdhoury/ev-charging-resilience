"""Keep synthetic fixtures and simulated values out of empirical outputs."""

from __future__ import annotations

from pathlib import Path

import pandas as pd

from evresilience.config import repo_root

EMPIRICAL_DIRS = ("data/interim", "data/processed", "paper/tables", "paper/figures")
FIXTURE_COL = "is_synthetic_fixture"
FIXTURE_PREFIX = "SYNTHETIC_FIXTURE"


class FixtureLeakError(RuntimeError):
    pass


def is_simulated_path(path: str | Path) -> bool:
    """A path inside a directory literally named 'simulated' is the sanctioned home for
    counterfactual outputs (data/simulated/, paper/tables/simulated/, ...)."""
    return "simulated" in Path(path).resolve().parts


def is_empirical_path(path: str | Path) -> bool:
    p = Path(path).resolve()
    root = repo_root()
    if is_simulated_path(p):
        return False
    return any(p.is_relative_to((root / d).resolve()) for d in EMPIRICAL_DIRS)


def has_fixture_rows(df: pd.DataFrame) -> bool:
    if FIXTURE_COL in df.columns and df[FIXTURE_COL].fillna(False).astype(bool).any():
        return True
    if "source_name" in df.columns:
        return bool(df["source_name"].astype(str).str.startswith(FIXTURE_PREFIX).any())
    return False


def guard_empirical_write(df: pd.DataFrame, path: str | Path) -> None:
    """Raise if fixture rows would land in an empirical path, or simulated rows in observed ones."""
    if is_simulated_path(path):
        if has_fixture_rows(df) and "dry_run" not in Path(path).resolve().parts:
            raise FixtureLeakError(f"synthetic fixture rows may not be written to {path}")
        if "evidence_class" not in df.columns or not (df["evidence_class"] == "simulated").all():
            raise FixtureLeakError(f"only evidence_class='simulated' rows may be written under simulated/: {path}")
        return
    if not is_empirical_path(path):
        return
    if has_fixture_rows(df):
        raise FixtureLeakError(f"synthetic fixture rows may not be written to empirical path {path}")
    if "evidence_class" in df.columns and (df["evidence_class"] == "simulated").any():
        raise FixtureLeakError(f"simulated rows may not be written to observed path {path}")


def write_table(df: pd.DataFrame, path: str | Path) -> Path:
    """The only sanctioned way for scripts to write tables."""
    guard_empirical_write(df, path)
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    if p.suffix == ".parquet":
        df.to_parquet(p, index=False)
    else:
        df.to_csv(p, index=False)
    return p
