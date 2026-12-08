"""scikit-learn pipelines. All preprocessing is fitted inside the pipeline on its training data.

Every step preserves antisymmetry (f(-X) = -f(X) for transforms), so the matchup representation
stays symmetric after preprocessing:
- missing differences -> 0 ("no information favoring either fighter"),
- symmetric clipping at a quantile of |x| learned on the fitting data,
- scaling without centering (centering would break antisymmetry; doubled data is centered anyway).
"""

from __future__ import annotations

from typing import Any

import numpy as np
from sklearn.base import BaseEstimator, TransformerMixin
from sklearn.ensemble import RandomForestClassifier
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler


class SymmetricClipper(TransformerMixin, BaseEstimator):
    """Clip each column to [-c, c], where c is a quantile of |x| on the fitting data.

    Tames extreme values (e.g. 9 years of inactivity) without breaking x -> -x symmetry.
    """

    def __init__(self, quantile: float = 0.99) -> None:
        self.quantile = quantile

    def fit(self, X: Any, y: Any = None) -> SymmetricClipper:
        arr = np.asarray(X, dtype=float)
        bounds = np.nanquantile(np.abs(arr), self.quantile, axis=0)
        # A column that is almost always 0 would get bound 0; keep its full range instead.
        self.bounds_ = np.where(bounds > 0, bounds, np.nanmax(np.abs(arr), axis=0))
        self.n_features_in_ = arr.shape[1]
        return self

    def transform(self, X: Any) -> np.ndarray:
        arr = np.asarray(X, dtype=float)
        return np.clip(arr, -self.bounds_, self.bounds_)


def _imputer() -> SimpleImputer:
    return SimpleImputer(strategy="constant", fill_value=0.0, keep_empty_features=True)


def make_logistic_regression(C: float = 1.0, seed: int = 42) -> Pipeline:
    return Pipeline(
        [
            ("impute", _imputer()),
            ("clip", SymmetricClipper(0.99)),
            ("scale", StandardScaler(with_mean=False)),
            # No intercept: with antisymmetric inputs this makes P(A) + P(B) = 1 exactly.
            (
                "model",
                LogisticRegression(C=C, fit_intercept=False, max_iter=5000, random_state=seed),
            ),
        ]
    )


def make_random_forest(
    n_estimators: int = 300,
    max_depth: int | None = 8,
    min_samples_leaf: int = 25,
    max_features: str | float = "sqrt",
    seed: int = 42,
) -> Pipeline:
    return Pipeline(
        [
            ("impute", _imputer()),
            (
                "model",
                RandomForestClassifier(
                    n_estimators=n_estimators,
                    max_depth=max_depth,
                    min_samples_leaf=min_samples_leaf,
                    max_features=max_features,
                    n_jobs=-1,
                    random_state=seed,
                ),
            ),
        ]
    )


MODEL_FACTORIES = {
    "logistic_regression": make_logistic_regression,
    "random_forest": make_random_forest,
}
