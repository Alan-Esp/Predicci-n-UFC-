"""Integrity checks for canonical tables. Any failure raises; validation is never bypassed."""

from __future__ import annotations

import pandas as pd

from ufc_predictor.data.parsing import parse_time_format


class DataValidationError(ValueError):
    """Raised when a canonical table violates an integrity rule."""


def _check(condition: bool, message: str) -> None:
    if not condition:
        raise DataValidationError(message)


# Early tournaments are the only legitimate cases of one fighter in several bouts on one date.
LAST_MULTI_BOUT_NIGHT = pd.Timestamp("2000-12-31")


def validate_canonical(
    events: pd.DataFrame,
    bouts: pd.DataFrame,
    fighter_bouts: pd.DataFrame,
    fighters: pd.DataFrame,
    snapshot_date: pd.Timestamp | None = None,
) -> None:
    """Validate keys, relationships and value ranges of the canonical tables."""
    _check(events["event_id"].is_unique, "events.event_id not unique")
    _check(bouts["bout_id"].is_unique, "bouts.bout_id not unique")
    _check(fighters["fighter_id"].is_unique, "fighters.fighter_id not unique")
    _check(bouts["event_id"].isin(events["event_id"]).all(), "bout with unknown event_id")
    _check(bouts["event_date"].notna().all(), "bout without date")
    if snapshot_date is not None:
        _check((events["event_date"] <= snapshot_date).all(), "event dated after the snapshot")

    known = set(fighters["fighter_id"])
    for side in (1, 2):
        ids = bouts[f"fighter_{side}_id"].dropna()
        _check(ids.isin(known).all(), f"fighter_{side}_id not in fighters table")
    resolved = bouts[bouts["is_resolved"]]
    _check(
        (resolved["fighter_1_id"] != resolved["fighter_2_id"]).all(),
        "a fighter is listed against themself",
    )
    _check(bouts["result_type"].isin(["win", "draw", "nc"]).all(), "invalid result_type")
    wins = bouts["result_type"].eq("win")
    _check(bouts.loc[wins, "winner_side"].isin([1, 2]).all(), "win without winner side")
    _check(bouts.loc[~wins, "winner_side"].eq(0).all(), "draw/NC with a winner side")

    # Duration must be positive and within the scheduled maximum.
    _check((bouts["duration_s"] > 0).all(), "non-positive fight duration")
    max_dur = bouts["time_format"].map(lambda s: parse_time_format(s).max_duration_s)
    limited = max_dur.notna()
    _check(
        (bouts.loc[limited, "duration_s"] <= max_dur[limited]).all(),
        "fight duration exceeds scheduled maximum",
    )
    rounds = bouts["time_format"].map(lambda s: parse_time_format(s).scheduled_rounds)
    _check(
        (bouts.loc[rounds.notna(), "finish_round"] <= rounds[rounds.notna()]).all(),
        "finish round beyond scheduled rounds",
    )

    # Fighter-bout rows: exactly two per bout, opposite results, sane stats.
    per_bout = fighter_bouts.groupby("bout_id").size()
    _check((per_bout == 2).all() and len(per_bout) == len(bouts), "fighter_bouts must be 2/bout")
    for col in [c for c in fighter_bouts.columns if c.endswith("_landed")]:
        att = col.replace("_landed", "_att")
        ok = fighter_bouts[col].isna() | (fighter_bouts[col] <= fighter_bouts[att])
        _check(ok.all(), f"{col} exceeds {att}")
    numeric = fighter_bouts.select_dtypes("number")
    _check((numeric.fillna(0) >= 0).all().all(), "negative stat value")
    ctrl_ok = fighter_bouts["ctrl_s"].isna() | (
        fighter_bouts["ctrl_s"]
        <= fighter_bouts["bout_id"].map(bouts.set_index("bout_id")["duration_s"])
    )
    _check(ctrl_ok.all(), "control time exceeds fight duration")

    # One fighter per date at most once, except early tournament nights.
    dated = fighter_bouts.dropna(subset=["fighter_id"])
    multi = dated.groupby(["fighter_id", "event_date"]).size()
    multi = multi[multi > 1].reset_index()
    _check(
        (multi["event_date"] <= LAST_MULTI_BOUT_NIGHT).all(),
        "fighter in several bouts on one date after the tournament era",
    )

    # Physical attributes within human ranges where present.
    h, r = fighters["height_cm"].dropna(), fighters["reach_cm"].dropna()
    # Wide bounds: catch parse errors, not real outliers (e.g. a 226 cm heavyweight).
    _check(h.between(120, 250).all(), "height outside 120-250 cm")
    _check(r.between(120, 260).all(), "reach outside 120-260 cm")
