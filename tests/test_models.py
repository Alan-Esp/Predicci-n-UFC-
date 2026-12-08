"""Unit tests for splits, symmetry, preprocessing, calibration, metrics and the model bundle.

Uses small random arrays (TEST DATA, not UFC records) shaped like the matchup inputs.
"""

from __future__ import annotations

from datetime import date

import numpy as np
import pandas as pd
import pytest

from ufc_predictor.features.feature_spec import matchup_feature_names
from ufc_predictor.models.bundle import (
    BundleCompatibilityError,
    FightOutcomeModel,
    load_model,
    save_model,
)
from ufc_predictor.models.calibration import ProbabilityCalibrator
from ufc_predictor.models.metrics import (
    bootstrap_ci,
    compute_metrics,
    confusion,
    expected_calibration_error,
)
from ufc_predictor.models.pipelines import SymmetricClipper
from ufc_predictor.models.splits import SplitData, assert_chronological, expanding_year_folds
from ufc_predictor.models.symmetric import augment_both_orientations, symmetric_proba
from ufc_predictor.models.train import choose_calibration, fit_pipeline

FEATURES = matchup_feature_names()


def _random_split(n: int, start: str, end: str, seed: int) -> SplitData:
    rng = np.random.default_rng(seed)
    X = pd.DataFrame(rng.normal(size=(n, len(FEATURES))), columns=FEATURES)
    X.iloc[rng.integers(0, n, n // 10), 0] = np.nan  # some missing differences
    signal = X.fillna(0).iloc[:, :3].sum(axis=1).to_numpy()
    y = (rng.random(n) < 1 / (1 + np.exp(-signal))).astype(int)
    dates = pd.Series(
        pd.to_datetime(
            np.sort(
                rng.integers(
                    pd.Timestamp(start).value // 10**9, pd.Timestamp(end).value // 10**9, n
                )
            ),
            unit="s",
        )
    )
    return SplitData(X, y, dates, pd.Series([f"{start}-{i}" for i in range(n)]))


@pytest.fixture(scope="module")
def train() -> SplitData:
    return _random_split(1500, "2010-01-01", "2019-12-31", 1)


@pytest.fixture(scope="module")
def validation() -> SplitData:
    return _random_split(600, "2020-01-01", "2021-12-31", 2)


def test_expanding_folds_never_see_the_future(train: SplitData) -> None:
    for year, fit, evaluate in expanding_year_folds(train, (2016, 2017, 2018)):
        assert fit.dates.max() < pd.Timestamp(f"{year}-01-01") <= evaluate.dates.min()
        assert (evaluate.dates.dt.year == year).all()


def test_assert_chronological(train: SplitData, validation: SplitData) -> None:
    assert_chronological(train, validation)
    with pytest.raises(ValueError):
        assert_chronological(validation, train)


def test_augmentation_mirrors_rows(train: SplitData) -> None:
    X, y = augment_both_orientations(train.X, train.y)
    n = len(train)
    np.testing.assert_allclose(X.iloc[n:].to_numpy(), -train.X.to_numpy(), equal_nan=True)
    np.testing.assert_array_equal(y[n:], 1 - train.y)


def test_clipper_is_antisymmetric() -> None:
    X = np.random.default_rng(0).standard_cauchy(size=(500, 4))
    clip = SymmetricClipper(0.95).fit(np.vstack([X, -X]))
    np.testing.assert_allclose(clip.transform(-X), -clip.transform(X))
    assert np.all(np.abs(clip.transform(X)) <= clip.bounds_)


@pytest.mark.parametrize("name", ["logistic_regression", "random_forest"])
@pytest.mark.parametrize("method", ["identity", "sigmoid", "isotonic"])
def test_final_probabilities_are_complementary(
    name: str, method: str, train: SplitData, validation: SplitData
) -> None:
    params = {"C": 0.1} if name == "logistic_regression" else {"n_estimators": 30, "max_depth": 4}
    pipe = fit_pipeline(name, params, train, seed=0)
    raw = pipe.predict_proba(validation.X)[:, 1]
    cal = ProbabilityCalibrator(method).fit(raw, validation.y)
    model = FightOutcomeModel(name, pipe, cal, FEATURES, {})
    p_ab = model.predict_proba_a(validation.X)
    p_ba = model.predict_proba_a(-validation.X)
    np.testing.assert_allclose(p_ab + p_ba, 1.0, atol=1e-12)
    assert ((p_ab >= 0) & (p_ab <= 1)).all()


def test_lr_without_intercept_is_symmetric_before_symmetrization(train: SplitData) -> None:
    pipe = fit_pipeline("logistic_regression", {"C": 0.1}, train, seed=0)
    p = pipe.predict_proba(train.X)[:, 1]
    p_swapped = pipe.predict_proba(-train.X)[:, 1]
    np.testing.assert_allclose(p + p_swapped, 1.0, atol=1e-12)


def test_calibrators_are_monotone() -> None:
    rng = np.random.default_rng(0)
    p = rng.random(2000)
    y = (rng.random(2000) < p**2).astype(int)  # miscalibrated on purpose
    grid = np.linspace(0.01, 0.99, 50)
    for method in ("sigmoid", "isotonic"):
        out = ProbabilityCalibrator(method).fit(p, y).transform(grid)
        assert np.all(np.diff(out) >= -1e-12)
    assert np.allclose(ProbabilityCalibrator("identity").fit(p, y).transform(grid), grid)


def test_choose_calibration_uses_only_validation(train: SplitData, validation: SplitData) -> None:
    pipe = fit_pipeline("logistic_regression", {"C": 0.1}, train, seed=0)
    choice = choose_calibration(pipe, validation, date(2021, 1, 1), ("sigmoid", "isotonic"))
    assert set(choice.table["method"]) == {"identity", "sigmoid", "isotonic"}
    assert choice.holdout.dates.min() >= pd.Timestamp("2021-01-01")
    assert len(choice.holdout_proba) == len(choice.holdout)


def test_metrics_known_values() -> None:
    y = np.array([1, 0, 1, 0])
    p = np.array([0.9, 0.1, 0.8, 0.3])
    m = compute_metrics(y, p)
    assert m["accuracy"] == 1.0 and m["roc_auc"] == 1.0 and m["f1"] == 1.0
    assert m["brier"] == pytest.approx(np.mean((p - y) ** 2))
    assert compute_metrics(y, np.full(4, 0.5))["log_loss"] == pytest.approx(np.log(2))
    np.testing.assert_array_equal(confusion(y, p), [[2, 0], [0, 2]])
    assert expected_calibration_error(np.array([1, 0] * 50), np.full(100, 0.5)) == pytest.approx(0)


def test_bootstrap_ci_contains_point_estimate() -> None:
    rng = np.random.default_rng(0)
    p = rng.random(400)
    y = (rng.random(400) < p).astype(int)
    ci = bootstrap_ci(y, p, 200, seed=0)
    point = compute_metrics(y, p)
    for name in ("log_loss", "roc_auc", "accuracy"):
        assert ci[name][0] <= point[name] <= ci[name][1]


def test_bundle_round_trip_and_compatibility_checks(tmp_path, train: SplitData) -> None:
    pipe = fit_pipeline("logistic_regression", {"C": 0.1}, train, seed=0)
    cal = ProbabilityCalibrator("identity").fit(np.array([0.2, 0.8]), np.array([0, 1]))
    model = FightOutcomeModel(
        "logistic_regression", pipe, cal, FEATURES, {"snapshot_id": "abc", "is_synthetic": False}
    )
    path = tmp_path / "m.joblib"
    save_model(model, path)
    loaded = load_model(path, snapshot_id="abc")
    np.testing.assert_allclose(loaded.predict_proba_a(train.X), model.predict_proba_a(train.X))
    with pytest.raises(BundleCompatibilityError, match="snapshot"):
        load_model(path, snapshot_id="other")
    with pytest.raises(BundleCompatibilityError, match="is_synthetic"):
        load_model(path, expect_synthetic=True)
    model.metadata["feature_spec_version"] = "0.0.0"
    save_model(model, path)
    with pytest.raises(BundleCompatibilityError, match="feature spec"):
        load_model(path)


def test_symmetric_proba_of_asymmetric_function() -> None:
    X = pd.DataFrame({"d_x": [1.0, -2.0, 0.0]})
    p = symmetric_proba(lambda Z: np.full(len(Z), 0.7), X)  # biased toward A everywhere
    np.testing.assert_allclose(p, 0.5)
