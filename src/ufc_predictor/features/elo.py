"""Sequential Elo ratings computed strictly in date order.

All bouts on the same date use ratings from before that date, and updates are applied only
after the whole date is processed. So a fighter's rating for a bout never reflects that bout,
nor any other bout on the same day (early tournaments had several bouts per night).
"""

from __future__ import annotations

import pandas as pd


def expected_score(rating_a: float, rating_b: float) -> float:
    return 1.0 / (1.0 + 10 ** ((rating_b - rating_a) / 400.0))


def compute_elo_history(
    bouts: pd.DataFrame, initial_rating: float, k_factor: float
) -> pd.DataFrame:
    """Return each fighter's rating *after* every date on which they fought.

    Args:
        bouts: canonical bouts (needs event_date, fighter_1_id, fighter_2_id, result_type,
            winner_side). Only bouts with both fighters resolved and a win/draw result update
            ratings; no contests and unresolved bouts leave ratings unchanged.

    Returns:
        DataFrame [fighter_id, event_date, elo_after], one row per fighter per fight date.
    """
    ratings: dict[str, float] = {}
    rows: list[dict] = []
    scored = bouts[bouts["is_resolved"] & bouts["result_type"].isin(["win", "draw"])]
    for date, day in scored.sort_values(["event_date", "bout_id"]).groupby("event_date"):
        deltas: dict[str, float] = {}
        for bout in day.itertuples(index=False):
            a, b = bout.fighter_1_id, bout.fighter_2_id
            ra, rb = ratings.get(a, initial_rating), ratings.get(b, initial_rating)
            score_a = 0.5 if bout.result_type == "draw" else float(bout.winner_side == 1)
            change = k_factor * (score_a - expected_score(ra, rb))
            deltas[a] = deltas.get(a, 0.0) + change
            deltas[b] = deltas.get(b, 0.0) - change
        for fighter, delta in deltas.items():
            ratings[fighter] = ratings.get(fighter, initial_rating) + delta
            rows.append({"fighter_id": fighter, "event_date": date, "elo_after": ratings[fighter]})
    return pd.DataFrame(rows, columns=["fighter_id", "event_date", "elo_after"])


def elo_before(history: pd.DataFrame, queries: pd.DataFrame, initial_rating: float) -> pd.Series:
    """Rating of each (fighter_id, ref_date) query using only dates strictly before ref_date."""
    q = queries[["fighter_id", "ref_date"]].reset_index()
    h = history.rename(columns={"event_date": "ref_date"}).sort_values("ref_date")
    merged = pd.merge_asof(
        q.sort_values("ref_date"),
        h,
        on="ref_date",
        by="fighter_id",
        allow_exact_matches=False,  # strictly before the reference date
        direction="backward",
    )
    out = merged.set_index("index")["elo_after"].reindex(queries.index)
    return out.fillna(initial_rating).rename("elo")
