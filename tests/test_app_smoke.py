"""End-to-end interaction tests of the Streamlit app (headless, real artifacts)."""

from __future__ import annotations

import pytest

from ufc_predictor.paths import ARTIFACTS_DIR, PROJECT_ROOT

pytestmark = pytest.mark.slow

APP = str(PROJECT_ROOT / "app.py")


@pytest.fixture
def at():
    if not (ARTIFACTS_DIR / "model_bundle.joblib").exists():
        pytest.skip("model not trained")
    from streamlit.testing.v1 import AppTest

    app = AppTest.from_file(APP, default_timeout=60)
    app.run()
    assert not app.exception
    return app


@pytest.fixture(scope="module")
def predictor():
    from ufc_predictor.predict.predictor import FightPredictor

    return FightPredictor()


def _markdown(at) -> str:
    return "\n".join(m.value for m in at.markdown)


def test_initial_page(at) -> None:
    assert [t.label for t in at.tabs] == ["Fight predictor", "How the AI works", "Model & data"]
    text = _markdown(at)
    assert "Real historical data" in text and "DEMONSTRATION DATA" not in text
    assert "Machine Learning learns from historical data" in text
    assert at.info[0].value.startswith("Select two fighters")


def test_featured_matchup_then_prediction(at, predictor) -> None:
    a, b = predictor.resolve("Alex Pereira"), predictor.resolve("Tom Aspinall")
    at.button(key=f"feat_{a}_{b}").click().run()
    assert at.selectbox(key="fighter_a").value == a
    assert at.selectbox(key="fighter_b").value == b
    text = _markdown(at)
    assert "ALEX PEREIRA" in text.upper() and "Fighter profiles" in text
    assert "Why does the AI predict this?" not in text  # nothing predicted before the click

    at.button(key="predict").click().run()
    assert not at.exception
    expected = predictor.predict(a, b)
    text = _markdown(at)
    assert f"{expected.pct_a:.1f}%" in text and f"{expected.pct_b:.1f}%" in text
    assert expected.pct_a + expected.pct_b == pytest.approx(100.0)
    assert "Why does the AI predict this?" in text
    assert expected.factors[0].headline in text


def test_swapping_fighters_in_the_ui_reverses_the_result(at, predictor) -> None:
    a, b = predictor.resolve("Islam Makhachev"), predictor.resolve("Belal Muhammad")
    at.selectbox(key="fighter_a").set_value(a).run()
    at.selectbox(key="fighter_b").set_value(b).run()
    at.button(key="predict").click().run()
    first = predictor.predict(a, b)
    assert f"{first.pct_a:.1f}%" in _markdown(at)

    at.selectbox(key="fighter_a").set_value(b).run()
    at.selectbox(key="fighter_b").set_value(a).run()
    # A stale result for the old pair must not be shown.
    assert "Why does the AI predict this?" not in _markdown(at)
    at.button(key="predict").click().run()
    text = _markdown(at)
    assert f"{first.pct_b:.1f}%" in text  # now in fighter A's slot


def test_same_fighter_twice_shows_a_friendly_warning(at, predictor) -> None:
    a = predictor.resolve("Jon Jones")
    at.selectbox(key="fighter_a").set_value(a).run()
    at.selectbox(key="fighter_b").set_value(a).run()
    assert any("two different fighters" in w.value for w in at.warning)
    assert not any(b.key == "predict" for b in at.button)


def test_cross_gender_prediction_is_explained_not_crashing(at, predictor) -> None:
    at.selectbox(key="fighter_a").set_value(predictor.resolve("Jon Jones")).run()
    at.selectbox(key="fighter_b").set_value(predictor.resolve("Valentina Shevchenko")).run()
    at.button(key="predict").click().run()
    assert not at.exception
    assert any("separate" in w.value for w in at.warning)


def test_division_filter_limits_choices(at) -> None:
    at.selectbox(key="division").set_value("Women's Strawweight").run()
    options = at.selectbox(key="fighter_a").options
    assert options and all("Women's Strawweight" in o for o in options)


def test_other_tabs_render_real_evaluation_numbers(at) -> None:
    import json

    ev = json.loads((ARTIFACTS_DIR / "evaluation_summary.json").read_text(encoding="utf-8"))
    text = _markdown(at)
    assert f"{ev['test_accuracy']:.1%}" in text
    assert "What the model looks at in general" in text
    assert "not betting advice" in text.lower()
