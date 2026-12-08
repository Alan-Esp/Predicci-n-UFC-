"""Tests for raw-format parsers. Missing markers must become None, never 0."""

from __future__ import annotations

from datetime import date

import pytest

from ufc_predictor.data import parsing as p


@pytest.mark.parametrize(
    ("value", "expected"),
    [("11 of 25", (11, 25)), ("0 of 0", (0, 0)), (" 3 of 4 ", (3, 4)), ("", None), ("--", None)],
)
def test_parse_x_of_y(value: str, expected: tuple[int, int] | None) -> None:
    assert p.parse_x_of_y(value) == expected


@pytest.mark.parametrize(("value", "expected"), [("44%", 0.44), ("0%", 0.0), ("---", None)])
def test_parse_percent(value: str, expected: float | None) -> None:
    assert p.parse_percent(value) == expected


@pytest.mark.parametrize(("value", "expected"), [("4:58", 298), ("0:00", 0), ("--", None)])
def test_parse_mmss(value: str, expected: int | None) -> None:
    assert p.parse_mmss(value) == expected


@pytest.mark.parametrize(("value", "expected"), [("0", 0), ("1.0", 1), ("12", 12), ("", None)])
def test_parse_count_accepts_both_spellings(value: str, expected: int | None) -> None:
    assert p.parse_count(value) == expected


@pytest.mark.parametrize("bad", ["1.5", "abc", "-1", "11 of", "5:75", "Round"])
def test_malformed_values_raise(bad: str) -> None:
    for parser in (p.parse_count, p.parse_x_of_y, p.parse_mmss):
        with pytest.raises(ValueError):
            parser(bad)


def test_physical_attributes() -> None:
    assert p.parse_height_cm("5' 11\"") == pytest.approx(180.34)
    assert p.parse_reach_cm('72"') == pytest.approx(182.88)
    assert p.parse_weight_lbs("155 lbs.") == 155
    assert p.parse_height_cm("--") is None
    assert p.parse_reach_cm("--") is None


def test_dates() -> None:
    assert p.parse_event_date("November 21, 2026") == date(2026, 11, 21)
    assert p.parse_dob("Jul 03, 1983") == date(1983, 7, 3)
    assert p.parse_dob("--") is None
    with pytest.raises(ValueError):
        p.parse_event_date("2026-11-21")


@pytest.mark.parametrize(
    ("value", "rounds", "seconds"),
    [
        ("3 Rnd (5-5-5)", 3, (300, 300, 300)),
        ("5 Rnd (5-5-5-5-5)", 5, (300,) * 5),
        ("1 Rnd + OT (12-3)", 2, (720, 180)),
        ("3 Rnd + OT (5-5-5-5)", 4, (300,) * 4),
        ("1 Rnd + 2OT (15-3-3)", 3, (900, 180, 180)),
        ("1 Rnd (20)", 1, (1200,)),
        ("3 Rnd (10-5-5)", 3, (600, 300, 300)),
    ],
)
def test_parse_time_format(value: str, rounds: int, seconds: tuple[int, ...]) -> None:
    fmt = p.parse_time_format(value)
    assert fmt.scheduled_rounds == rounds
    assert fmt.round_seconds == seconds
    assert fmt.max_duration_s == sum(seconds)


def test_time_format_no_limit_and_invalid() -> None:
    fmt = p.parse_time_format("No Time Limit")
    assert fmt.scheduled_rounds is None and fmt.max_duration_s is None
    with pytest.raises(ValueError):
        p.parse_time_format("3 Rnd (5-5)")  # declared rounds disagree with lengths


def test_split_bout() -> None:
    assert p.split_bout("Jiri Prochazka vs. Navajo Stirling ") == (
        "Jiri Prochazka",
        "Navajo Stirling",
    )
    with pytest.raises(ValueError):
        p.split_bout("Only One Fighter")


def test_url_id() -> None:
    assert p.url_id("http://ufcstats.com/fighter-details/93fe7332d16c6ad9") == "93fe7332d16c6ad9"
    with pytest.raises(ValueError):
        p.url_id("http://ufcstats.com/fighter-details/")
