"""Load the immutable raw snapshot exactly as published, without any interpretation.

Every column is read as a string and no token is converted to NaN, so audits see the raw
missing-value markers ("--", "---", "") rather than pandas' guesses.
"""

from __future__ import annotations

from pathlib import Path

import pandas as pd

from ufc_predictor.data.download import verify_snapshot

# Short table name -> raw file name.
RAW_TABLES: dict[str, str] = {
    "events": "ufc_event_details.csv",
    "fight_details": "ufc_fight_details.csv",
    "fight_results": "ufc_fight_results.csv",
    "fight_stats": "ufc_fight_stats.csv",
    "fighter_details": "ufc_fighter_details.csv",
    "fighter_tott": "ufc_fighter_tott.csv",
}

EXPECTED_COLUMNS: dict[str, list[str]] = {
    "events": ["EVENT", "URL", "DATE", "LOCATION"],
    "fight_details": ["EVENT", "BOUT", "URL"],
    "fight_results": [
        "EVENT",
        "BOUT",
        "OUTCOME",
        "WEIGHTCLASS",
        "METHOD",
        "ROUND",
        "TIME",
        "TIME FORMAT",
        "REFEREE",
        "DETAILS",
        "URL",
    ],
    "fight_stats": [
        "EVENT",
        "BOUT",
        "ROUND",
        "FIGHTER",
        "KD",
        "SIG.STR.",
        "SIG.STR. %",
        "TOTAL STR.",
        "TD",
        "TD %",
        "SUB.ATT",
        "REV.",
        "CTRL",
        "HEAD",
        "BODY",
        "LEG",
        "DISTANCE",
        "CLINCH",
        "GROUND",
    ],
    "fighter_details": ["FIRST", "LAST", "NICKNAME", "URL"],
    "fighter_tott": ["FIGHTER", "HEIGHT", "WEIGHT", "REACH", "STANCE", "DOB", "URL"],
}


class RawSchemaError(ValueError):
    """Raised when a raw file does not have the expected columns."""


def load_raw_tables(snapshot_dir: Path, verify: bool = True) -> dict[str, pd.DataFrame]:
    """Load all raw tables of a snapshot as all-string DataFrames.

    Args:
        snapshot_dir: Directory produced by ``download_snapshot``.
        verify: Recompute file hashes against the manifest before loading.

    Raises:
        RawSchemaError: if any file's header differs from ``EXPECTED_COLUMNS``.
    """
    if verify:
        verify_snapshot(snapshot_dir)
    tables: dict[str, pd.DataFrame] = {}
    for name, filename in RAW_TABLES.items():
        df = pd.read_csv(
            snapshot_dir / filename, dtype=str, keep_default_na=False, encoding="utf-8"
        )
        if list(df.columns) != EXPECTED_COLUMNS[name]:
            raise RawSchemaError(
                f"{filename}: expected columns {EXPECTED_COLUMNS[name]}, got {list(df.columns)}"
            )
        tables[name] = df
    return tables
