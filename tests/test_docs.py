"""Documentation stays in sync with the feature spec."""

from __future__ import annotations

from ufc_predictor.features.feature_spec import FIGHTER_FEATURES, matchup_feature_names
from ufc_predictor.paths import PROJECT_ROOT


def test_every_feature_is_documented() -> None:
    doc = (PROJECT_ROOT / "FEATURES.md").read_text(encoding="utf-8")
    missing = [f.name for f in FIGHTER_FEATURES if f"`{f.name}`" not in doc]
    assert not missing, f"features missing from FEATURES.md: {missing}"


def test_model_inputs_are_unique_and_antisymmetric_by_name() -> None:
    names = matchup_feature_names()
    assert len(names) == len(set(names))
    assert all(n.startswith("d_") for n in names)
