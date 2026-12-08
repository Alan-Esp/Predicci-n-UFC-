"""The deployable model: preprocessing + estimator + calibrator + symmetry, saved with joblib.

``FightOutcomeModel.predict_proba_a(X)`` returns P(fighter A wins) for matchup rows. It is the
only object the app needs: imputation, clipping and scaling live inside the fitted pipeline.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import joblib
import numpy as np
import pandas as pd
import sklearn
from sklearn.pipeline import Pipeline

from ufc_predictor.features.feature_spec import FEATURE_SPEC_VERSION
from ufc_predictor.models.calibration import ProbabilityCalibrator
from ufc_predictor.models.symmetric import symmetric_proba


class BundleCompatibilityError(RuntimeError):
    """Raised when a saved model does not match the current code or data."""


@dataclass
class FightOutcomeModel:
    name: str
    pipeline: Pipeline
    calibrator: ProbabilityCalibrator
    feature_names: list[str]
    metadata: dict[str, Any] = field(default_factory=dict)

    def raw_proba_a(self, X: pd.DataFrame) -> np.ndarray:
        """Uncalibrated, unsymmetrized base-model probability (for diagnostics)."""
        return self.pipeline.predict_proba(X[self.feature_names])[:, 1]

    def uncalibrated_proba_a(self, X: pd.DataFrame) -> np.ndarray:
        return symmetric_proba(self.raw_proba_a, X[self.feature_names])

    def predict_proba_a(self, X: pd.DataFrame) -> np.ndarray:
        """Calibrated P(A wins); P(A wins) for (A, B) + P(A wins) for (B, A) = 1 exactly."""
        X = X[self.feature_names]

        def calibrated(Z: pd.DataFrame) -> np.ndarray:
            return self.calibrator.transform(self.raw_proba_a(Z))

        return symmetric_proba(calibrated, X)


def save_model(model: FightOutcomeModel, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    model.metadata.setdefault("feature_spec_version", FEATURE_SPEC_VERSION)
    model.metadata.setdefault("sklearn_version", sklearn.__version__)
    joblib.dump(model, path)


def load_model(
    path: Path, *, snapshot_id: str | None = None, expect_synthetic: bool = False
) -> FightOutcomeModel:
    """Load a saved model, refusing one built for another feature spec, library or snapshot.

    Real and demonstration (synthetic) models are never interchangeable: the caller states which
    one it expects.
    """
    model = joblib.load(path)
    if not isinstance(model, FightOutcomeModel):
        raise BundleCompatibilityError(f"{path} does not contain a FightOutcomeModel")
    meta = model.metadata
    if meta.get("feature_spec_version") != FEATURE_SPEC_VERSION:
        raise BundleCompatibilityError(
            f"model feature spec {meta.get('feature_spec_version')} != code {FEATURE_SPEC_VERSION}"
        )
    if meta.get("sklearn_version") != sklearn.__version__:
        raise BundleCompatibilityError(
            f"model trained with scikit-learn {meta.get('sklearn_version')}, "
            f"running {sklearn.__version__}"
        )
    if snapshot_id is not None and meta.get("snapshot_id") != snapshot_id:
        raise BundleCompatibilityError(
            f"model snapshot {meta.get('snapshot_id')} != data snapshot {snapshot_id}"
        )
    if meta.get("is_synthetic") is not expect_synthetic:
        raise BundleCompatibilityError(
            f"model is_synthetic={meta.get('is_synthetic')} but caller expects {expect_synthetic}"
        )
    return model
