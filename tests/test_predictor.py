"""Prediction engine on the REAL artifacts (skipped if the pipeline has not been run)."""

from __future__ import annotations

import math

import numpy as np
import pandas as pd
import pytest

from ufc_predictor.explain.attribution import explain_prediction, linear_contributions
from ufc_predictor.explain.narrative import BANNED_PHRASES, DISCLAIMER
from ufc_predictor.paths import ARTIFACTS_DIR
from ufc_predictor.predict.predictor import (
    FightPredictor,
    IncompatibleMatchupError,
    SameFighterError,
    UnknownFighterError,
)

pytestmark = pytest.mark.slow


@pytest.fixture(scope="module")
def fp() -> FightPredictor:
    if not (ARTIFACTS_DIR / "model_bundle.joblib").exists():
        pytest.skip("model not trained")
    return FightPredictor()


def _pick(fp: FightPredictor, **conditions) -> str:
    s = fp.snapshot
    mask = pd.Series(True, index=s.index)
    for col, test in conditions.items():
        mask &= s[col].map(test)
    assert mask.any(), conditions
    return str(s[mask].sort_values("name").index[0])


def test_a_vs_b_probabilities_sum_to_100(fp: FightPredictor) -> None:
    r = fp.predict("Islam Makhachev", "Charles Oliveira")
    assert r.prob_a + r.prob_b == pytest.approx(1.0, abs=1e-12)
    assert r.pct_a + r.pct_b == pytest.approx(100.0, abs=1e-9)
    assert 0 < r.prob_a < 1
    assert r.fighter_a.name == "Islam Makhachev" and r.fighter_b.name == "Charles Oliveira"
    assert r.disclaimer == DISCLAIMER and not r.is_synthetic


def test_swapping_fighters_reverses_probabilities_and_factors(fp: FightPredictor) -> None:
    ab = fp.predict("Islam Makhachev", "Charles Oliveira")
    ba = fp.predict("Charles Oliveira", "Islam Makhachev")
    assert ab.prob_a == pytest.approx(ba.prob_b, abs=1e-12)
    assert ab.pct_a == ba.pct_b
    assert [f.group for f in ab.factors] == [f.group for f in ba.factors]
    for f_ab, f_ba in zip(ab.factors, ba.factors, strict=True):
        assert f_ab.contribution == pytest.approx(-f_ba.contribution)
        assert f_ab.favored_name == f_ba.favored_name


@pytest.mark.parametrize("seed", range(5))
def test_swap_symmetry_on_random_pairs(fp: FightPredictor, seed: int) -> None:
    rng = np.random.default_rng(seed)
    men = fp.snapshot[fp.snapshot["gender"] == "M"].index.to_numpy()
    a, b = rng.choice(men, 2, replace=False)
    assert fp.predict(a, b).prob_a == pytest.approx(1 - fp.predict(b, a).prob_a, abs=1e-12)


def test_same_fighter_twice_is_rejected(fp: FightPredictor) -> None:
    with pytest.raises(SameFighterError):
        fp.predict("Jon Jones", "jon jones")


@pytest.mark.parametrize("name", ["Not A Real Fighter", "", "Bruno Silva"])
def test_unknown_or_ambiguous_fighters_are_rejected(fp: FightPredictor, name: str) -> None:
    # "Bruno Silva" is two different people; neither can be identified, so neither is offered.
    with pytest.raises(UnknownFighterError):
        fp.predict(name, "Jon Jones")


def test_cross_gender_matchup_is_blocked(fp: FightPredictor) -> None:
    woman = _pick(fp, gender=lambda g: g == "F")
    with pytest.raises(IncompatibleMatchupError):
        fp.predict(woman, "Jon Jones")


def test_missing_statistics_are_handled_and_reported(fp: FightPredictor) -> None:
    no_reach = _pick(
        fp, reach_cm=lambda v: pd.isna(v), gender=lambda g: g == "M", n_fights=lambda n: n >= 3
    )
    r = fp.predict(no_reach, "Jon Jones")
    assert r.fighter_a.reach_cm is None
    assert any("Not recorded" in w and "reach" in w for w in r.warnings)
    assert math.isfinite(r.prob_a)
    # Missing reach is a neutral 0 difference, never an advantage.
    assert r.extra["model_inputs"]["d_reach_cm"] != r.extra["model_inputs"]["d_reach_cm"]  # NaN


def test_insufficient_history_is_flagged(fp: FightPredictor) -> None:
    rookie = _pick(fp, n_fights=lambda n: n == 1, gender=lambda g: g == "M")
    r = fp.predict(rookie, "Jon Jones")
    assert any("Limited UFC history" in w for w in r.warnings)
    assert r.fighter_a.ufc_fights == 1
    assert math.isfinite(r.prob_a)


def test_explanation_is_exact_for_the_linear_model(fp: FightPredictor) -> None:
    a, b = fp.resolve("Alex Pereira"), fp.resolve("Jon Jones")
    row = fp.matchup_row(a, b)
    attribution = explain_prediction(fp.model, row)
    assert attribution.method == "linear"
    total = linear_contributions(fp.model, row).sum()
    p_uncal = fp.model.uncalibrated_proba_a(row)[0]
    assert total == pytest.approx(math.log(p_uncal / (1 - p_uncal)), abs=1e-9)
    assert sum(g.contribution for g in attribution.groups) == pytest.approx(total, abs=1e-9)


def test_factors_point_to_the_side_the_model_actually_leans(fp: FightPredictor) -> None:
    r = fp.predict("Alex Pereira", "Jon Jones")
    for f in r.factors:
        assert (f.contribution > 0) == (f.favors == "A")
        assert f.favored_name == (r.fighter_a.name if f.favors == "A" else r.fighter_b.name)
    assert 0 < len(r.factors) <= 4
    assert sum(f.weight for f in r.factors) == pytest.approx(1.0)


def test_evidence_quotes_real_values(fp: FightPredictor) -> None:
    r = fp.predict("Alex Pereira", "Jon Jones")
    elo_a, elo_b = round(r.fighter_a.elo), round(r.fighter_b.elo)
    elo_lines = [e for f in r.factors for e in f.evidence if e.startswith("Elo rating")]
    for line in elo_lines:
        assert f"{elo_a}" in line and f"{elo_b}" in line


@pytest.mark.parametrize(
    "pair", [("Islam Makhachev", "Charles Oliveira"), ("Alex Pereira", "Jon Jones")]
)
def test_no_causal_or_certain_language(fp: FightPredictor, pair: tuple[str, str]) -> None:
    r = fp.predict(*pair)
    text = " ".join(
        [r.summary, *(e for f in r.factors for e in (f.headline, *f.evidence)), *r.warnings]
    ).lower()
    for phrase in BANNED_PHRASES:
        assert phrase not in text, phrase


def test_global_importance_is_separate_and_sums_to_one(fp: FightPredictor) -> None:
    g = fp.global_importance()
    assert g["share"].sum() == pytest.approx(1.0)
    assert set(g.columns) == {"group", "share"}


def test_fighter_stats_match_snapshot_display_values(fp: FightPredictor) -> None:
    s = fp.fighter_stats("Khabib Nurmagomedov")
    assert (s.wins, s.losses, s.record) == (13, 0, "13-0-0")
    assert s.takedown_defense is not None and 0 <= s.takedown_defense <= 1


def test_prediction_is_fast(fp: FightPredictor) -> None:
    import time

    fp.predict("Alex Pereira", "Jon Jones")  # warm-up
    start = time.perf_counter()
    for _ in range(10):
        fp.predict("Alex Pereira", "Jon Jones")
    assert (time.perf_counter() - start) / 10 < 0.2
