"""Elo ratings: zero-sum, date-batched, and strictly pre-fight."""

from __future__ import annotations

import pandas as pd
import pytest

from ufc_predictor.features.elo import compute_elo_history, elo_before, expected_score


def _bouts(rows: list[tuple]) -> pd.DataFrame:
    return pd.DataFrame(
        rows,
        columns=[
            "bout_id",
            "event_date",
            "fighter_1_id",
            "fighter_2_id",
            "result_type",
            "winner_side",
        ],
    ).assign(event_date=lambda d: pd.to_datetime(d["event_date"]), is_resolved=True)


def test_expected_score_symmetry() -> None:
    assert expected_score(1500, 1500) == pytest.approx(0.5)
    assert expected_score(1600, 1400) + expected_score(1400, 1600) == pytest.approx(1.0)


def test_rating_changes_are_zero_sum_and_ignore_no_contests() -> None:
    bouts = _bouts(
        [
            ("b1", "2020-01-01", "x", "y", "win", 1),
            ("b2", "2020-02-01", "y", "z", "draw", 0),
            ("b3", "2020-03-01", "x", "z", "nc", 0),
        ]
    )
    hist = compute_elo_history(bouts, 1500.0, 32.0)
    final = hist.sort_values("event_date").groupby("fighter_id")["elo_after"].last()
    assert final.sum() == pytest.approx(3 * 1500.0)
    assert final["x"] == pytest.approx(1516.0)
    assert pd.Timestamp("2020-03-01") not in set(hist["event_date"])  # NC: no update


def test_same_day_bouts_use_pre_day_ratings() -> None:
    bouts = _bouts(
        [
            ("b1", "2020-01-01", "x", "y", "win", 1),
            ("b2", "2020-01-01", "x", "z", "win", 1),
        ]
    )
    hist = compute_elo_history(bouts, 1500.0, 32.0)
    # Both bouts computed from 1500 vs 1500, so x gains exactly 2 * 16.
    assert hist.loc[hist["fighter_id"] == "x", "elo_after"].iloc[0] == pytest.approx(1532.0)


def test_elo_before_is_strictly_before() -> None:
    bouts = _bouts([("b1", "2020-01-01", "x", "y", "win", 1)])
    hist = compute_elo_history(bouts, 1500.0, 32.0)
    q = pd.DataFrame(
        {"fighter_id": ["x", "x"], "ref_date": pd.to_datetime(["2020-01-01", "2020-01-02"])}
    )
    out = elo_before(hist, q, 1500.0)
    assert out.iloc[0] == pytest.approx(1500.0)  # own bout's date: not yet updated
    assert out.iloc[1] == pytest.approx(1516.0)
