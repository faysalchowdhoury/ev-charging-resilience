from __future__ import annotations

import numpy as np
import pandas as pd

from evresilience.evaluation.leakage import LeakageError, assert_no_overlap


def group_holdout_split(
    df: pd.DataFrame, group_col: str, *, test_frac: float, seed: int
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Hold out whole groups (sites, states, regions, climate zones). Run separately per unit."""
    groups = np.sort(df[group_col].dropna().unique())
    if len(groups) < 2:
        raise ValueError(f"need at least 2 {group_col} groups to hold one out")
    rng = np.random.default_rng(seed)
    n_test = max(1, int(round(test_frac * len(groups))))
    n_test = min(n_test, len(groups) - 1)
    test_groups = set(rng.choice(groups, size=n_test, replace=False))
    m = df[group_col].isin(test_groups)
    assert_no_overlap(df.loc[~m, group_col], df.loc[m, group_col], f"{group_col} holdout")
    return df[~m], df[m]


def assert_nested_isolation(train: pd.DataFrame, test: pd.DataFrame, cols: list[str]) -> None:
    """Site holdout must also not share the hierarchy key if the experiment is state-level."""
    for c in cols:
        assert_no_overlap(train[c], test[c], c)


def assert_group_integrity(parts: dict[str, pd.DataFrame], group_col: str) -> None:
    """Every session/event id appears in exactly one partition."""
    seen: dict[str, str] = {}
    for name, p in parts.items():
        for g in p[group_col].unique():
            if g in seen and seen[g] != name:
                raise LeakageError(f"{group_col}={g} appears in both {seen[g]} and {name}")
            seen[g] = name
