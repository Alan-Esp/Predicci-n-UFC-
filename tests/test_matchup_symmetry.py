"""Matchup representation is antisymmetric: swapping A and B negates inputs and flips y."""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from tests.fixtures.mini_league import raw_tables
from ufc_predictor.config import load_config
from ufc_predictor.data.clean import build_canonical_tables
from ufc_predictor.features.build import side_features
from ufc_predictor.features.feature_spec import matchup_feature_names, model_fighter_features
from ufc_predictor.features.matchup import (
    assign_split,
    build_matchups,
    orientation_a_is_side_1,
    swap_orientation,
)

CONFIG = load_config()


@pytest.fixture(scope="module")
def matchups() -> pd.DataFrame:
    t = build_canonical_tables(raw_tables())
    sf = side_features(t.fighter_bouts, t.bouts, t.fighters, CONFIG.features)
    return build_matchups(t.bouts, sf, CONFIG.splits, CONFIG.random_seed)


def test_differences_are_a_minus_b(matchups: pd.DataFrame) -> None:
    for f in model_fighter_features():
        np.testing.assert_allclose(
            matchups[f"d_{f}"], matchups[f"a_{f}"] - matchups[f"b_{f}"], equal_nan=True
        )


def test_swap_negates_inputs_and_flips_target(matchups: pd.DataFrame) -> None:
    swapped = swap_orientation(matchups)
    cols = matchup_feature_names()
    np.testing.assert_allclose(swapped[cols], -matchups[cols], equal_nan=True)
    decided = matchups["target"].notna()
    np.testing.assert_array_equal(
        swapped.loc[decided, "target"], 1 - matchups.loc[decided, "target"]
    )
    assert (swapped["fighter_a_id"] == matchups["fighter_b_id"]).all()
    pd.testing.assert_frame_equal(swap_orientation(swapped), matchups)


def test_other_seed_gives_same_or_swapped_rows(matchups: pd.DataFrame) -> None:
    t = build_canonical_tables(raw_tables())
    sf = side_features(t.fighter_bouts, t.bouts, t.fighters, CONFIG.features)
    other = build_matchups(t.bouts, sf, CONFIG.splits, seed=CONFIG.random_seed + 1)
    cols = matchup_feature_names()
    swapped = swap_orientation(matchups)
    for i in range(len(matchups)):
        same = np.allclose(
            other.loc[i, cols].astype(float), matchups.loc[i, cols].astype(float), equal_nan=True
        )
        flipped = np.allclose(
            other.loc[i, cols].astype(float), swapped.loc[i, cols].astype(float), equal_nan=True
        )
        assert same or flipped


def test_orientation_is_deterministic_and_balanced() -> None:
    ids = [f"{i:016x}" for i in range(2000)]
    flips = [orientation_a_is_side_1(b, 42) for b in ids]
    assert flips == [orientation_a_is_side_1(b, 42) for b in ids]
    assert 0.45 < np.mean(flips) < 0.55


def test_draws_have_no_target_and_are_not_model_rows(matchups: pd.DataFrame) -> None:
    draws = matchups[matchups["result_type"] == "draw"]
    assert len(draws) == 1
    assert draws["target"].isna().all() and not draws["is_model_row"].any()


def test_assign_split_boundaries() -> None:
    dates = pd.Series(
        pd.to_datetime(
            [
                "2004-12-31",
                "2005-01-01",
                "2021-12-31",
                "2022-01-01",
                "2023-12-31",
                "2024-01-01",
                "2026-11-21",
            ]
        )
    )
    labels = assign_split(dates, CONFIG.splits).tolist()
    assert labels == ["history", "train", "train", "validation", "validation", "test", "test"]
