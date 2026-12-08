"""Per-fighter features as of a reference date, using only fights strictly before that date.

The single entry point ``compute_fighter_features`` answers *queries* ``(fighter_id, ref_date)``.
Training rows query each fighter at their bout's date; the app queries every fighter at the day
after the last event. Using one function for both prevents training/serving skew.

Leakage rule: every aggregate uses ``event_date < ref_date`` (strictly earlier *date*), never row
order, so a fighter's own bout and any other bout on the same day are excluded.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from ufc_predictor.config import FeatureConfig
from ufc_predictor.features.elo import compute_elo_history, elo_before

# Additive per-bout quantities that are accumulated over a fighter's history.
SUM_COLUMNS = [
    "fights",
    "decided",
    "wins",
    "losses",
    "draws",
    "no_contests",
    "ko_wins",
    "sub_wins",
    "dec_wins",
    "ko_losses",
    "title_fights",
    "seconds",
    "stat_fights",
    "stat_seconds",
    "sig_landed",
    "sig_att",
    "opp_sig_landed",
    "opp_sig_att",
    "td_landed",
    "td_att",
    "opp_td_landed",
    "opp_td_att",
    "kd",
    "sub_att",
    "ctrl_fights",
    "ctrl_num",
    "ctrl_den",
    "opp_elo_known",
    "opp_elo_sum",
]


def bout_contributions(
    fighter_bouts: pd.DataFrame, bouts: pd.DataFrame, opp_elo: pd.Series
) -> pd.DataFrame:
    """One row per (resolved fighter, bout) with the quantities that bout adds to history."""
    fb = fighter_bouts[fighter_bouts["fighter_id"].notna()].merge(
        bouts[["bout_id", "method", "duration_s", "is_title_bout"]], on="bout_id", how="left"
    )
    res, method = fb["result"], fb["method"]
    has = fb["has_stats"]
    stat = lambda col: fb[col].where(has, 0.0).fillna(0.0)  # noqa: E731
    ctrl_known = has & fb["ctrl_s"].notna()
    out = pd.DataFrame(
        {
            "fighter_id": fb["fighter_id"].astype(str),
            "event_date": fb["event_date"],
            "bout_id": fb["bout_id"],
            "result": res,
            "fights": 1.0,
            "decided": res.isin(["W", "L"]).astype(float),
            "wins": res.eq("W").astype(float),
            "losses": res.eq("L").astype(float),
            "draws": res.eq("D").astype(float),
            "no_contests": res.eq("NC").astype(float),
            "ko_wins": (res.eq("W") & method.eq("KO/TKO")).astype(float),
            "sub_wins": (res.eq("W") & method.eq("SUB")).astype(float),
            "dec_wins": (res.eq("W") & method.eq("DEC")).astype(float),
            "ko_losses": (res.eq("L") & method.eq("KO/TKO")).astype(float),
            "title_fights": fb["is_title_bout"].astype(float),
            "seconds": fb["duration_s"].astype(float),
            "stat_fights": has.astype(float),
            "stat_seconds": fb["duration_s"].where(has, 0).astype(float),
            "sig_landed": stat("sig_landed"),
            "sig_att": stat("sig_att"),
            "opp_sig_landed": stat("opp_sig_landed"),
            "opp_sig_att": stat("opp_sig_att"),
            "td_landed": stat("td_landed"),
            "td_att": stat("td_att"),
            "opp_td_landed": stat("opp_td_landed"),
            "opp_td_att": stat("opp_td_att"),
            "kd": stat("kd"),
            "sub_att": stat("sub_att"),
            "ctrl_fights": ctrl_known.astype(float),
            "ctrl_num": fb["ctrl_s"].where(ctrl_known, 0.0).fillna(0.0),
            "ctrl_den": fb["duration_s"].where(ctrl_known, 0).astype(float),
        }
    )
    known = opp_elo.reindex(fb.index)
    out["opp_elo_known"] = known.notna().astype(float).to_numpy()
    out["opp_elo_sum"] = known.fillna(0.0).to_numpy()
    return out


def _sums_before(table: pd.DataFrame, queries: pd.DataFrame, by: str | None) -> pd.DataFrame:
    """Cumulative SUM_COLUMNS over rows with event_date strictly before each query's ref_date."""
    keys = ["event_date"] if by is None else [by, "event_date"]
    day = table.groupby(keys, as_index=False)[SUM_COLUMNS].sum()
    if by is None:
        cum = day.sort_values("event_date")
        cum[SUM_COLUMNS] = cum[SUM_COLUMNS].cumsum()
    else:
        cum = day.sort_values([by, "event_date"])
        cum[SUM_COLUMNS] = cum.groupby(by)[SUM_COLUMNS].cumsum()
    q = queries.reset_index().rename(columns={"ref_date": "event_date"})
    merged = pd.merge_asof(
        q.sort_values("event_date"),
        cum.sort_values("event_date"),
        on="event_date",
        by=by,
        allow_exact_matches=False,  # strictly earlier dates only
        direction="backward",
    )
    return merged.set_index("index")[SUM_COLUMNS].reindex(queries.index).fillna(0.0)


def _shrunk(num: pd.Series, den: pd.Series, prior: pd.Series, pseudo_den: pd.Series) -> pd.Series:
    """(num + pseudo_den * prior) / (den + pseudo_den); NaN if nothing is known at all."""
    total = den + pseudo_den
    return ((num + pseudo_den * prior) / total).where(total > 0)


def _ratio(num: pd.Series, den: pd.Series) -> pd.Series:
    return (num / den).where(den > 0)


def _sequential_features(contrib: pd.DataFrame, queries: pd.DataFrame, window: int) -> pd.DataFrame:
    """Streak, recent form and days since last fight, each from fights before ref_date."""
    out = pd.DataFrame(
        index=queries.index,
        columns=["streak", "recent_wins", "recent_n", "last_fight_date"],
        dtype=object,
    )
    hist = contrib.sort_values(["fighter_id", "event_date", "bout_id"])
    by_fighter = {fid: g for fid, g in hist.groupby("fighter_id", sort=False)}
    for fid, qs in queries.sort_values("ref_date").groupby("fighter_id", sort=False):
        g = by_fighter.get(fid)
        dates = g["event_date"].to_numpy() if g is not None else np.array([], dtype="M8[ns]")
        results = g["result"].to_numpy() if g is not None else np.array([])
        pos, streak, decided, last_date = 0, 0, [], pd.NaT
        for idx, ref in zip(qs.index, qs["ref_date"].to_numpy(), strict=True):
            while pos < len(dates) and dates[pos] < ref:
                r = results[pos]
                if r == "W":
                    streak = streak + 1 if streak > 0 else 1
                    decided.append(1)
                elif r == "L":
                    streak = streak - 1 if streak < 0 else -1
                    decided.append(0)
                elif r == "D":
                    streak = 0
                last_date = dates[pos]
                pos += 1
            recent = decided[-window:]
            out.loc[idx] = [streak, sum(recent), len(recent), last_date]
    out["streak"] = out["streak"].astype(float)
    out["recent_wins"] = out["recent_wins"].astype(float)
    out["recent_n"] = out["recent_n"].astype(float)
    out["last_fight_date"] = pd.to_datetime(out["last_fight_date"]).astype("datetime64[ns]")
    return out


def compute_fighter_features(
    fighter_bouts: pd.DataFrame,
    bouts: pd.DataFrame,
    fighters: pd.DataFrame,
    queries: pd.DataFrame,
    config: FeatureConfig,
) -> pd.DataFrame:
    """Features for each query row ``(fighter_id, ref_date)`` from fights strictly before ref_date.

    Returns:
        DataFrame aligned to ``queries.index`` with every FIGHTER_FEATURES column plus the
        unshrunk DISPLAY_STATS.
    """
    original_index = queries.index
    # One datetime resolution everywhere: merge_asof refuses mixed units (pandas 3).
    queries = (
        queries[["fighter_id", "ref_date"]]
        .astype({"fighter_id": str, "ref_date": "datetime64[ns]"})
        .reset_index(drop=True)
    )
    bouts = bouts.astype({"event_date": "datetime64[ns]"})
    fighter_bouts = fighter_bouts.astype({"event_date": "datetime64[ns]"})
    elo_cfg = config.elo
    elo_hist = compute_elo_history(bouts, elo_cfg.initial_rating, elo_cfg.k_factor)

    # Opponent's pre-fight Elo in each past bout (for strength of schedule).
    fb = fighter_bouts
    opp_q = fb.loc[
        fb["opponent_id"].notna() & fb["fighter_id"].notna(), ["opponent_id", "event_date"]
    ]
    opp_q = opp_q.rename(columns={"opponent_id": "fighter_id", "event_date": "ref_date"})
    opp_q["fighter_id"] = opp_q["fighter_id"].astype(str)
    opp_elo = elo_before(elo_hist, opp_q, elo_cfg.initial_rating)

    contrib = bout_contributions(fighter_bouts, bouts, opp_elo)
    own = _sums_before(contrib, queries, by="fighter_id")
    league = _sums_before(contrib, queries, by=None)
    k = config.shrinkage_k

    def per_fight(col: str) -> pd.Series:
        return _shrunk(
            own[col],
            own["fights"],
            _ratio(league[col], league["fights"]),
            pd.Series(k, index=own.index),
        )

    def per_stat_minute(col: str, scale: float = 1.0) -> pd.Series:
        minutes, lg_minutes = own["stat_seconds"] / 60, league["stat_seconds"] / 60
        prior = _ratio(league[col], lg_minutes) * scale
        pseudo = k * _ratio(lg_minutes, league["stat_fights"])
        return _shrunk(own[col] * scale, minutes, prior, pseudo)

    def accuracy(landed: str, att: str) -> pd.Series:
        prior = _ratio(league[landed], league[att])
        pseudo = k * _ratio(league[att], league["stat_fights"])
        return _shrunk(own[landed], own[att], prior, pseudo)

    f = pd.DataFrame(index=queries.index)
    f["n_fights"] = own["fights"]
    f["minutes_fought"] = own["seconds"] / 60
    f["title_fights"] = own["title_fights"]
    f["win_rate"] = _shrunk(
        own["wins"], own["decided"], pd.Series(0.5, index=own.index), pd.Series(k, index=own.index)
    )
    f["ko_win_rate"] = per_fight("ko_wins")
    f["sub_win_rate"] = per_fight("sub_wins")
    f["ko_loss_rate"] = per_fight("ko_losses")
    f["slpm"] = per_stat_minute("sig_landed")
    f["sapm"] = per_stat_minute("opp_sig_landed")
    f["kd_per15"] = per_stat_minute("kd", 15.0)
    f["td_per15"] = per_stat_minute("td_landed", 15.0)
    f["sub_att_per15"] = per_stat_minute("sub_att", 15.0)
    f["sig_acc"] = accuracy("sig_landed", "sig_att")
    f["sig_def"] = 1 - accuracy("opp_sig_landed", "opp_sig_att")
    f["td_acc"] = accuracy("td_landed", "td_att")
    f["td_def"] = 1 - accuracy("opp_td_landed", "opp_td_att")
    f["ctrl_share"] = _shrunk(
        own["ctrl_num"],
        own["ctrl_den"],
        _ratio(league["ctrl_num"], league["ctrl_den"]),
        k * _ratio(league["ctrl_den"], league["ctrl_fights"]),
    )
    f["avg_fight_min"] = _shrunk(
        own["seconds"] / 60,
        own["fights"],
        _ratio(league["seconds"] / 60, league["fights"]),
        pd.Series(k, index=own.index),
    )
    f["elo"] = elo_before(elo_hist, queries, elo_cfg.initial_rating)
    f["opp_elo_mean"] = _shrunk(
        own["opp_elo_sum"],
        own["opp_elo_known"],
        pd.Series(elo_cfg.initial_rating, index=own.index),
        pd.Series(k, index=own.index),
    )

    seq = _sequential_features(contrib, queries, config.recent_form_window)
    f["streak"] = seq["streak"]
    f["recent_win_rate"] = (seq["recent_wins"] + 0.5) / (seq["recent_n"] + 1.0)
    f["days_since_last_fight"] = (queries["ref_date"] - seq["last_fight_date"]).dt.days.astype(
        float
    )

    attrs = fighters.set_index("fighter_id")
    fid = queries["fighter_id"]
    dob = fid.map(attrs["dob"])
    f["age"] = ((queries["ref_date"] - dob).dt.days / 365.25).astype(float)
    f["height_cm"] = fid.map(attrs["height_cm"]).astype(float)
    f["reach_cm"] = fid.map(attrs["reach_cm"]).astype(float)
    stance = fid.map(attrs["stance"])
    f["is_southpaw"] = stance.eq("Southpaw").astype(float)
    f["is_switch"] = stance.eq("Switch").astype(float)
    f["is_debut"] = own["fights"].eq(0).astype(float)

    # Unshrunk display stats (NaN when there is no denominator).
    minutes = own["stat_seconds"] / 60
    f["wins"], f["losses"] = own["wins"], own["losses"]
    f["draws"], f["no_contests"] = own["draws"], own["no_contests"]
    f["ko_wins"], f["sub_wins"], f["dec_wins"] = own["ko_wins"], own["sub_wins"], own["dec_wins"]
    f["slpm_raw"] = _ratio(own["sig_landed"], minutes)
    f["sapm_raw"] = _ratio(own["opp_sig_landed"], minutes)
    f["sig_acc_raw"] = _ratio(own["sig_landed"], own["sig_att"])
    f["sig_def_raw"] = 1 - _ratio(own["opp_sig_landed"], own["opp_sig_att"])
    f["td_acc_raw"] = _ratio(own["td_landed"], own["td_att"])
    f["td_def_raw"] = 1 - _ratio(own["opp_td_landed"], own["opp_td_att"])
    f["td_per15_raw"] = _ratio(own["td_landed"] * 15, minutes)
    f["avg_fight_min_raw"] = _ratio(own["seconds"] / 60, own["fights"])
    f["last_fight_date"] = seq["last_fight_date"]
    f.index = original_index
    return f
