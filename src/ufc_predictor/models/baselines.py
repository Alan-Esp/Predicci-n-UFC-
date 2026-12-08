"""Reference predictors every model must beat. All are symmetric by construction."""

from __future__ import annotations

import numpy as np
import pandas as pd
from sklearn.linear_model import LogisticRegression


def coin_flip(X: pd.DataFrame) -> np.ndarray:
    """Always 50%."""
    return np.full(len(X), 0.5)


class ExperienceBaseline:
    """The fighter with more previous UFC fights wins with the win rate seen in training.

    p = q if A has more fights, 1 - q if fewer, 0.5 if equal; q is fitted on training data only.
    """

    def fit(self, X: pd.DataFrame, y: np.ndarray) -> ExperienceBaseline:
        d = X["d_n_fights"].to_numpy()
        differ = d != 0
        self.q_ = float(((d[differ] > 0) == (y[differ] == 1)).mean())
        return self

    def predict_proba_a(self, X: pd.DataFrame) -> np.ndarray:
        s = np.sign(X["d_n_fights"].to_numpy())
        return 0.5 + s * (self.q_ - 0.5)


class EloBaseline:
    """Logistic regression on the Elo difference alone (no intercept, so it is symmetric)."""

    def fit(self, X: pd.DataFrame, y: np.ndarray) -> EloBaseline:
        self.model_ = LogisticRegression(fit_intercept=False, C=1e6, max_iter=1000)
        self.model_.fit(X[["d_elo"]].to_numpy() / 100.0, y)
        return self

    def predict_proba_a(self, X: pd.DataFrame) -> np.ndarray:
        return self.model_.predict_proba(X[["d_elo"]].to_numpy() / 100.0)[:, 1]
