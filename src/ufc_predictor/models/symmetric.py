"""Orientation symmetry for matchup models.

Model inputs are antisymmetric (``d_x = A - B``), so viewing a fight from the other corner is
exactly ``X -> -X``. Two tools enforce P(A beats B) + P(B beats A) = 1:

- ``augment_both_orientations``: training sees every fight from both corners.
- ``symmetric_proba``: p = 0.5 * [f(X) + 1 - f(-X)], which makes any model's output exactly
  complementary under a swap, including models (random forests, calibrators) that are not
  symmetric by construction.
"""

from __future__ import annotations

from collections.abc import Callable

import numpy as np
import pandas as pd


def augment_both_orientations(X: pd.DataFrame, y: np.ndarray) -> tuple[pd.DataFrame, np.ndarray]:
    """Stack (X, y) with its mirror (-X, 1 - y). Both copies belong to the same split."""
    X_aug = pd.concat([X, -X], ignore_index=True)
    y_aug = np.concatenate([y, 1 - y])
    return X_aug, y_aug


def symmetric_proba(predict: Callable[[pd.DataFrame], np.ndarray], X: pd.DataFrame) -> np.ndarray:
    """Symmetrize a function returning P(A wins) for each row of X."""
    return 0.5 * (predict(X) + 1.0 - predict(-X))
