"""Regularized/GLM/tree models as sklearn Pipelines: imputers and scalers fit on training data
only because they live inside the pipeline that is fit on the training frame."""

from __future__ import annotations

from sklearn.ensemble import HistGradientBoostingRegressor, RandomForestRegressor
from sklearn.impute import SimpleImputer
from sklearn.linear_model import PoissonRegressor, Ridge
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler


def make_ridge(alpha: float = 1.0) -> Pipeline:
    return Pipeline([("impute", SimpleImputer(strategy="median")),
                     ("scale", StandardScaler()), ("model", Ridge(alpha=alpha))])


def make_poisson_glm(alpha: float = 1.0) -> Pipeline:
    """For nonnegative counts (e.g., sessions per interval); a utilization model, not reliability."""
    return Pipeline([("impute", SimpleImputer(strategy="median")),
                     ("scale", StandardScaler()), ("model", PoissonRegressor(alpha=alpha))])


def make_random_forest(seed: int, n_estimators: int = 300, min_samples_leaf: int = 5) -> Pipeline:
    return Pipeline([("impute", SimpleImputer(strategy="median")),
                     ("model", RandomForestRegressor(n_estimators=n_estimators, random_state=seed,
                                                     min_samples_leaf=min_samples_leaf, n_jobs=1))])


def make_gradient_boosting(seed: int) -> Pipeline:
    # HistGradientBoosting handles NaN natively; no imputation needed.
    return Pipeline([("model", HistGradientBoostingRegressor(random_state=seed))])


def require_min_rows(n: int, minimum: int, what: str) -> None:
    if n < minimum:
        raise ValueError(f"{what}: {n} rows < minimum {minimum}; model not justified")
