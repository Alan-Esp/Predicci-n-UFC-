"""Post-hoc probability calibration fitted on a held-out (later) window.

- ``identity``: no calibration.
- ``sigmoid``: Platt scaling on the logit of the base probability.
- ``isotonic``: monotone non-parametric mapping.

Calibrators are fitted on both orientations of each fight (p and 1 - p), so the learned
mapping is itself close to symmetric; the final output is symmetrized exactly anyway.
"""

from __future__ import annotations

import numpy as np
from sklearn.isotonic import IsotonicRegression
from sklearn.linear_model import LogisticRegression

_EPS = 1e-6


def _logit(p: np.ndarray) -> np.ndarray:
    p = np.clip(p, _EPS, 1 - _EPS)
    return np.log(p / (1 - p))


class ProbabilityCalibrator:
    """Maps uncalibrated P(A wins) to calibrated P(A wins)."""

    def __init__(self, method: str) -> None:
        if method not in {"identity", "sigmoid", "isotonic"}:
            raise ValueError(f"unknown calibration method {method!r}")
        self.method = method

    def fit(self, p: np.ndarray, y: np.ndarray) -> ProbabilityCalibrator:
        # Mirror every fight so the calibrator sees both corners.
        p_all = np.concatenate([p, 1 - p])
        y_all = np.concatenate([y, 1 - y])
        if self.method == "sigmoid":
            self.model_ = LogisticRegression(C=1e6, max_iter=1000)
            self.model_.fit(_logit(p_all).reshape(-1, 1), y_all)
        elif self.method == "isotonic":
            self.model_ = IsotonicRegression(y_min=0.0, y_max=1.0, out_of_bounds="clip")
            self.model_.fit(p_all, y_all)
        return self

    def transform(self, p: np.ndarray) -> np.ndarray:
        if self.method == "identity":
            return np.asarray(p, dtype=float)
        if self.method == "sigmoid":
            return self.model_.predict_proba(_logit(np.asarray(p)).reshape(-1, 1))[:, 1]
        return self.model_.predict(np.asarray(p, dtype=float))
