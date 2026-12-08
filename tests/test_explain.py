"""Attribution and narrative unit tests on small models fitted to random TEST DATA."""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from ufc_predictor.explain.attribution import (
    Attribution,
    FeatureContribution,
    GroupContribution,
    explain_prediction,
    input_group,
    linear_contributions,
)
from ufc_predictor.explain.narrative import (
    BANNED_PHRASES,
    build_factors,
    build_summary,
    confidence_label,
    format_value,
)
from ufc_predictor.features.feature_spec import FIGHTER_FEATURES, matchup_feature_names
from ufc_predictor.features.matchup import add_difference_features
from ufc_predictor.models.bundle import FightOutcomeModel
from ufc_predictor.models.calibration import ProbabilityCalibrator
from ufc_predictor.models.splits import SplitData
from ufc_predictor.models.train import fit_pipeline

FEATURES = [f.name for f in FIGHTER_FEATURES]


def _fighters(n: int, seed: int) -> pd.DataFrame:
    rng = np.random.default_rng(seed)
    return pd.DataFrame(rng.normal(size=(n, len(FEATURES))), columns=FEATURES)


def _matchups(n: int, seed: int) -> pd.DataFrame:
    a, b = _fighters(n, seed), _fighters(n, seed + 100)
    a.loc[a.index[: n // 5], "reach_cm"] = np.nan  # missing values occur
    row = pd.concat([a.add_prefix("a_"), b.add_prefix("b_")], axis=1)
    return add_difference_features(row)


@pytest.fixture(scope="module")
def models() -> dict[str, FightOutcomeModel]:
    m = _matchups(1200, 0)
    X = m[matchup_feature_names()]
    y = (X["d_elo"].fillna(0) + X["d_age"].fillna(0) * -0.5 > 0).astype(int).to_numpy()
    data = SplitData(
        X, y, pd.Series(pd.date_range("2010", periods=1200, freq="D")), pd.Series(range(1200))
    )
    out = {}
    for name, params in (
        ("logistic_regression", {"C": 1.0}),
        ("random_forest", {"n_estimators": 30, "max_depth": 4}),
    ):
        pipe = fit_pipeline(name, params, data, seed=0)
        out[name] = FightOutcomeModel(
            name, pipe, ProbabilityCalibrator("identity"), matchup_feature_names(), {}
        )
    return out


def test_linear_attribution_is_exact_and_antisymmetric(models) -> None:
    model = models["logistic_regression"]
    row = _matchups(1, 7)
    att = explain_prediction(model, row)
    p = model.predict_proba_a(row)[0]
    assert att.method == "linear"
    assert att.total_logit == pytest.approx(np.log(p / (1 - p)), abs=1e-9)
    swapped = row.copy()
    for f in FEATURES:
        swapped[f"a_{f}"], swapped[f"b_{f}"] = row[f"b_{f}"], row[f"a_{f}"]
    swapped = add_difference_features(swapped[[c for c in swapped if not c.startswith("d_")]])
    np.testing.assert_allclose(
        linear_contributions(model, swapped), -linear_contributions(model, row), atol=1e-12
    )


def test_identical_fighters_get_no_factors_and_even_odds(models) -> None:
    model = models["logistic_regression"]
    a = _fighters(1, 3)
    row = add_difference_features(pd.concat([a.add_prefix("a_"), a.add_prefix("b_")], axis=1))
    att = explain_prediction(model, row)
    assert att.total_logit == pytest.approx(0.0, abs=1e-12)
    assert build_factors(att, "Alpha", "Bravo") == []
    summary = build_summary("Alpha", "Bravo", 0.5, [])
    assert "even matchup" in summary


def test_neutralize_attribution_for_tree_models(models) -> None:
    att = explain_prediction(models["random_forest"], _matchups(1, 9))
    assert att.method == "neutralize"
    assert {g.group for g in att.groups} == {input_group(n) for n in matchup_feature_names()}
    factors = build_factors(att, "Alpha", "Bravo")
    # No per-feature attribution exists, so no feature values are quoted as evidence.
    assert all(f.evidence == () for f in factors)


def test_factor_direction_and_evidence_follow_contributions() -> None:
    fc_good = FeatureContribution(
        "d_sig_def", "sig_def", "Striking defense", "Striking defense", 0.4, 0.62, 0.51
    )
    fc_against = FeatureContribution(
        "d_slpm", "slpm", "Significant strikes landed per minute", "Striking output", -0.2, 3.0, 4.0
    )
    att = Attribution(
        "linear",
        0.2,
        (
            GroupContribution("Striking defense", 0.4, (fc_good,)),
            GroupContribution("Striking output", -0.2, (fc_against,)),
        ),
    )
    factors = build_factors(att, "Alpha", "Bravo")
    assert [f.favored_name for f in factors] == ["Alpha", "Bravo"]
    assert factors[0].headline == "Better striking defense"
    assert factors[0].evidence == ("Striking defense: Alpha 62% vs Bravo 51%",)
    assert factors[1].headline == "Higher striking output"  # Bravo has the higher value
    text = build_summary("Alpha", "Bravo", 0.6, factors).lower()
    assert "alpha" in text and "60%" in text
    assert not any(p in text for p in BANNED_PHRASES)


def test_missing_values_are_reported_not_invented() -> None:
    assert format_value("reach_cm", None) == "not recorded"
    assert format_value("age", float("nan")) == "not recorded"
    assert format_value("streak", -2.0) == "2-fight losing streak"
    assert format_value("sig_acc", 0.456) == "46%"


@pytest.mark.parametrize(
    ("p", "label"),
    [
        (0.5, "close to a coin flip"),
        (0.6, "slight edge"),
        (0.7, "clear edge"),
        (0.8, "strong favorite"),
    ],
)
def test_confidence_labels(p: float, label: str) -> None:
    assert confidence_label(p) == label
