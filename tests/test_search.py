"""Fighter name search (engine and UI) on the real fighter snapshot."""

from __future__ import annotations

import pytest

from ufc_predictor.paths import ARTIFACTS_DIR, PROJECT_ROOT

pytestmark = pytest.mark.slow


@pytest.fixture(scope="module")
def fp():
    if not (ARTIFACTS_DIR / "model_bundle.joblib").exists():
        pytest.skip("model not trained")
    from ufc_predictor.predict.predictor import FightPredictor

    return FightPredictor()


@pytest.mark.parametrize(
    ("query", "first"),
    [
        ("jon jones", "Jon Jones"),
        ("JON JONES", "Jon Jones"),
        ("pereira", None),  # several Pereiras: all returned, more UFC fights first
        ("josé aldo", "Jose Aldo"),  # accents ignored
        ("bones", "Jon Jones"),  # nickname
        ("mcgregor", "Conor McGregor"),
        ("  khabib  ", "Khabib Nurmagomedov"),  # surrounding spaces ignored
    ],
)
def test_search_finds_fighters(fp, query: str, first: str | None) -> None:
    found = fp.search(query)
    assert not found.empty
    if first:
        assert found["name"].iloc[0] == first
    else:
        assert found["name"].str.contains("Pereira").all()
        assert found["ufc_fights"].is_monotonic_decreasing


def test_exact_name_ranks_first(fp) -> None:
    assert fp.search("jones")["name"].iloc[0] == "Jon Jones"  # most UFC fights among Joneses
    assert fp.search("Alex Pereira")["name"].iloc[0] == "Alex Pereira"


def test_no_match_and_typo_suggestions(fp) -> None:
    assert fp.search("zzzz qqqq").empty
    assert fp.search("").empty
    assert "Conor McGregor" in fp.suggest("conor mcgreggor")
    assert fp.suggest("") == []


def test_resolve_ignores_case_and_accents(fp) -> None:
    assert fp.resolve("josé aldo") == fp.resolve("Jose Aldo")


def _app():
    from streamlit.testing.v1 import AppTest

    at = AppTest.from_file(str(PROJECT_ROOT / "app.py"), default_timeout=60)
    at.run()
    return at


def test_typing_a_name_and_pressing_enter_selects_the_fighter(fp) -> None:
    at = _app()
    at.text_input(key="search_a").input("pereira").run()
    at.text_input(key="search_b").input("aspinall").run()
    assert at.selectbox(key="fighter_a").value == fp.search("pereira")["fighter_id"].iloc[0]
    assert at.selectbox(key="fighter_b").value == fp.resolve("Tom Aspinall")
    assert any("found" in c.value for c in at.caption)
    assert not at.exception


def test_search_with_typo_offers_did_you_mean(fp) -> None:
    at = _app()
    at.text_input(key="search_a").input("conor mcgreggor").run()
    assert any("No fighter matches" in w.value for w in at.warning)
    suggestion = next(b for b in at.button if b.label == "Did you mean Conor McGregor?")
    suggestion.click().run()
    assert at.selectbox(key="fighter_a").value == fp.resolve("Conor McGregor")
    assert at.text_input(key="search_a").value == ""
