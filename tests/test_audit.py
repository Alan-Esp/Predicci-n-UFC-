"""Tests for the raw-data audit.

Unit tests use tiny hand-made tables with fictional fighters (TEST DATA, not UFC records).
The `slow` tests run against the real downloaded snapshot and are skipped if it is absent.
"""

from __future__ import annotations

from datetime import date

import pandas as pd
import pytest

from ufc_predictor.config import load_config
from ufc_predictor.data import audit
from ufc_predictor.data.download import snapshot_id_for
from ufc_predictor.data.raw import EXPECTED_COLUMNS, load_raw_tables
from ufc_predictor.paths import raw_snapshot_dir


def _frame(name: str, rows: list[list[str]]) -> pd.DataFrame:
    return pd.DataFrame(rows, columns=EXPECTED_COLUMNS[name])


def _stat_row(event: str, bout: str, rnd: str, fighter: str, sig: str = "5 of 10") -> list[str]:
    return [
        event,
        bout,
        rnd,
        fighter,
        "0",
        sig,
        "50%",
        sig,
        "0 of 0",
        "---",
        "0",
        "0",
        "0:10",
        sig,
        "0 of 0",
        "0 of 0",
        sig,
        "0 of 0",
        "0 of 0",
    ]


@pytest.fixture
def tables() -> dict[str, pd.DataFrame]:
    u = "http://ufcstats.com/{}/{:016x}"
    events = _frame(
        "events",
        [
            ["Test Event 1", u.format("event-details", 1), "January 01, 2020", "Nowhere"],
            ["Test Event 2", u.format("event-details", 2), "February 01, 2020", "Nowhere"],
        ],
    )
    results = _frame(
        "fight_results",
        [
            [
                "Test Event 1 ",
                "Alpha One vs. Bravo Two",
                "W/L",
                "Lightweight Bout",
                "KO/TKO ",
                "1",
                "2:00",
                "3 Rnd (5-5-5)",
                "Ref",
                "",
                u.format("fight-details", 1),
            ],
            [
                "Test Event 2",
                "Alpha One vs. Twin Name",
                "L/W",
                "Lightweight Bout",
                "Submission ",
                "2",
                "1:00",
                "3 Rnd (5-5-5)",
                "Ref",
                "",
                u.format("fight-details", 2),
            ],
            # Same bout listed under a renamed event that is missing from the events table.
            [
                "Renamed Event",
                "Alpha One vs. Twin Name",
                "L/W",
                "Lightweight Bout",
                "Submission ",
                "2",
                "1:00",
                "3 Rnd (5-5-5)",
                "Ref",
                "",
                u.format("fight-details", 2),
            ],
            # Finish time beyond the round length: inconsistent.
            [
                "Test Event 2",
                "Bravo Two vs. Ghost Fighter",
                "D/D",
                "Lightweight Bout",
                "Decision ",
                "3",
                "5:30",
                "3 Rnd (5-5-5)",
                "Ref",
                "",
                u.format("fight-details", 3),
            ],
        ],
    )
    stats = _frame(
        "fight_stats",
        [
            _stat_row("Test Event 1", "Alpha One vs. Bravo Two", "Round 1", "Alpha One"),
            _stat_row("Test Event 1", "Alpha One vs. Bravo Two", "Round 1", "Bravo Two", "9 of 3"),
            _stat_row("Test Event 2", "Alpha One vs. Twin Name", "Round 1", "Alpha One"),
            _stat_row("Test Event 2", "Alpha One vs. Twin Name", "Round 1", "Twin Name"),
            _stat_row(
                "Test Event 2", "Alpha One vs. Twin Name", "Round 1", "Twin Name"
            ),  # exact dup
            ["Test Event 2", "Alpha One vs. Twin Name", "", "", *[""] * 15],  # blank row
        ],
    )
    details = _frame(
        "fighter_details",
        [
            ["Alpha", "One", "", u.format("fighter-details", 1)],
            ["Bravo", "Two", "", u.format("fighter-details", 2)],
            ["Twin", "Name", "", u.format("fighter-details", 3)],
            ["Twin", "Name", "", u.format("fighter-details", 4)],
        ],
    )
    tott = _frame(
        "fighter_tott",
        [
            [
                "Alpha One",
                "5' 11\"",
                "155 lbs.",
                '72"',
                "Orthodox",
                "Jan 01, 1990",
                u.format("fighter-details", 1),
            ],
            ["Bravo 2", "--", "155 lbs.", "--", "", "--", u.format("fighter-details", 2)],
            ["Twin Name", "--", "155 lbs.", "--", "", "--", u.format("fighter-details", 3)],
            ["Twin Name", "--", "155 lbs.", "--", "", "--", u.format("fighter-details", 4)],
        ],
    )
    fight_details = results[["EVENT", "BOUT", "URL"]].copy()
    return {
        "events": events,
        "fight_details": fight_details,
        "fight_results": results,
        "fight_stats": stats,
        "fighter_details": details,
        "fighter_tott": tott,
    }


def test_column_profile_counts_missing_and_invalid() -> None:
    df = pd.DataFrame({"SIG.STR.": ["1 of 2", "--", "", "bad", "bad"]})
    prof = audit.column_profile(df, {"SIG.STR.": audit.p.parse_x_of_y}).iloc[0]
    assert prof["n_missing"] == 2
    assert prof["n_invalid"] == 2
    assert prof["invalid_examples"] == "bad"


def test_results_audit_detects_linkage_and_duplicates(tables: dict[str, pd.DataFrame]) -> None:
    summary, issues = audit.audit_results(tables["fight_results"], tables["events"])
    assert summary["n_rows_event_not_in_events_table"] == 1
    assert summary["n_duplicate_fight_urls"] == 1
    assert summary["n_duplicate_fight_urls_explained_by_renamed_event"] == 1
    assert summary["n_inconsistent_finish"] == 1
    assert (
        issues["results_inconsistent_finish"]["reason"].iloc[0]
        == "finish time exceeds round length"
    )


def test_stats_audit_detects_bad_rows(tables: dict[str, pd.DataFrame]) -> None:
    summary, _ = audit.audit_stats(tables["fight_stats"], tables["fight_results"])
    assert summary["n_blank_fighter_or_round_rows"] == 1
    assert summary["n_exact_duplicate_rows"] == 1
    # "9 of 3" is used for SIG.STR., TOTAL STR., HEAD and DISTANCE in that row.
    assert summary["n_landed_gt_attempted"] == 4
    assert summary["n_bouts_without_stats"] == 1  # Bravo Two vs. Ghost Fighter
    # Alpha vs Twin finished in round 2 but has only round-1 rows.
    assert summary["n_bouts_round_count_mismatch"] == 1


def test_fighter_audit_detects_name_problems(tables: dict[str, pd.DataFrame]) -> None:
    summary, _ = audit.audit_fighters(
        tables["fighter_details"],
        tables["fighter_tott"],
        tables["fight_results"],
        tables["fight_stats"],
        tables["events"],
    )
    assert summary["ambiguous_names"] == ["Twin Name"]
    assert summary["unknown_bout_names"] == ["Ghost Fighter"]
    assert summary["n_ids_spelled_differently"] == 1  # Bravo Two vs Bravo 2
    assert summary["n_bouts_with_unresolvable_side"] == 2
    assert summary["tott_missing_counts"]["REACH"] == 3


def test_run_audit_end_to_end(tables: dict[str, pd.DataFrame]) -> None:
    result = audit.run_audit(tables, date(2026, 1, 1))
    assert result.summary["events"]["n_future_events"] == 0
    cov = result.issues["coverage_by_year"]
    assert cov["bouts"].sum() == 3  # deduplicated by fight URL, only dated events
    assert set(result.summary["tables"]) == set(tables)


# ---------------------------------------------------------------- real snapshot checks


def _real_snapshot():
    sha = load_config().data_source.commit_sha
    path = raw_snapshot_dir(snapshot_id_for(sha)) if sha else None
    if path is None or not (path / "manifest.json").exists():
        pytest.skip("real snapshot not downloaded")
    return path


@pytest.mark.slow
def test_real_snapshot_loads_with_expected_schema() -> None:
    tables = load_raw_tables(_real_snapshot())
    assert all(list(df.columns) == EXPECTED_COLUMNS[n] for n, df in tables.items())
    assert len(tables["fight_results"]) > 8000


@pytest.mark.slow
def test_real_snapshot_values_are_valid() -> None:
    tables = load_raw_tables(_real_snapshot())
    result = audit.run_audit(tables, date.today())
    # Every non-missing value in a parsed column must match its documented format.
    for name in tables:
        prof = result.issues[f"profile_{name}"]
        bad = prof[prof["n_invalid"] > 0]
        assert bad.empty, f"{name}: {bad[['column', 'invalid_examples']].to_dict('records')}"
    rs = result.summary["results"]
    assert rs["n_invalid_outcomes"] == 0
    assert rs["n_inconsistent_finish"] == 0
    assert result.summary["events"]["n_future_events"] == 0
    assert result.summary["stats"]["n_landed_gt_attempted"] == 0
