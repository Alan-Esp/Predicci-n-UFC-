"""Turn the raw all-string tables into typed canonical tables keyed by stable IDs.

Outputs (see DATA_DICTIONARY.md / FEATURES.md):
    events          one row per event
    bouts           one row per unique fight (keyed by fight URL id)
    fighter_bouts   one row per fighter per bout with that fighter's summed round stats
    fighters        one row per fighter with static attributes

Every row that is dropped or altered is recorded in ``CleaningLog`` with a reason.
"""

from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np
import pandas as pd

from ufc_predictor.data import parsing as p
from ufc_predictor.data.identity import IdentityIndex, build_identity_index

# Longest names first so "Light Heavyweight" wins over "Heavyweight".
DIVISIONS = [
    "Women's Strawweight",
    "Women's Flyweight",
    "Women's Bantamweight",
    "Women's Featherweight",
    "Super Heavyweight",
    "Light Heavyweight",
    "Heavyweight",
    "Middleweight",
    "Welterweight",
    "Lightweight",
    "Featherweight",
    "Bantamweight",
    "Flyweight",
    "Strawweight",
    "Catch Weight",
    "Open Weight",
]

METHOD_MAP = {
    "KO/TKO": "KO/TKO",
    "TKO - Doctor's Stoppage": "KO/TKO",
    "Submission": "SUB",
    "Decision - Unanimous": "DEC",
    "Decision - Split": "DEC",
    "Decision - Majority": "DEC",
    "DQ": "DQ",
    "Overturned": "OVERTURNED",
    "Could Not Continue": "CNC",
    "Other": "OTHER",
}

STAT_COUNT_COLUMNS = {"KD": "kd", "SUB.ATT": "sub_att", "REV.": "rev"}
STAT_PAIR_COLUMNS = {
    "SIG.STR.": "sig",
    "TOTAL STR.": "total",
    "TD": "td",
    "HEAD": "head",
    "BODY": "body",
    "LEG": "leg",
    "DISTANCE": "distance",
    "CLINCH": "clinch",
    "GROUND": "ground",
}


@dataclass
class CleaningLog:
    """Rows dropped or modified during cleaning, with reasons."""

    entries: list[dict] = field(default_factory=list)

    def add(self, table: str, key: str, reason: str, detail: str = "") -> None:
        self.entries.append({"table": table, "key": key, "reason": reason, "detail": detail})

    def to_frame(self) -> pd.DataFrame:
        return pd.DataFrame(self.entries, columns=["table", "key", "reason", "detail"])


@dataclass
class CanonicalTables:
    events: pd.DataFrame
    bouts: pd.DataFrame
    fighter_bouts: pd.DataFrame
    fighters: pd.DataFrame
    identity: IdentityIndex
    log: CleaningLog


def parse_weight_class(raw: str) -> tuple[str, bool, str]:
    """'UFC Women's Bantamweight Title Bout' -> ("Women's Bantamweight", True, 'F')."""
    text = raw.strip()
    division = next((d for d in DIVISIONS if d.lower() in text.lower()), "Unknown")
    is_title = "title" in text.lower() or "championship" in text.lower()
    gender = "F" if "women" in text.lower() else "M"
    return division, is_title, gender


def fight_duration_s(round_: int, time_s: int, fmt: p.TimeFormat) -> int:
    """Elapsed fight time: completed scheduled rounds plus time in the final round."""
    if fmt.round_seconds is None:  # "No Time Limit": a single open-ended period
        return time_s
    return sum(fmt.round_seconds[: round_ - 1]) + time_s


def build_events(raw_events: pd.DataFrame) -> pd.DataFrame:
    return pd.DataFrame(
        {
            "event_id": raw_events["URL"].map(p.url_id),
            "event_name": raw_events["EVENT"].str.strip(),
            "event_date": pd.to_datetime(raw_events["DATE"].map(p.parse_event_date)),
            "location": raw_events["LOCATION"].str.strip(),
        }
    ).sort_values(["event_date", "event_id"], ignore_index=True)


def build_bouts(
    raw_results: pd.DataFrame, events: pd.DataFrame, identity: IdentityIndex, log: CleaningLog
) -> pd.DataFrame:
    """One row per unique fight URL, dated through the events table."""
    res = raw_results.rename(columns={"TIME FORMAT": "TIME_FORMAT"}).assign(
        event_name=raw_results["EVENT"].str.strip(),
        bout_id=raw_results["URL"].map(p.url_id),
    )
    res = res.merge(events[["event_name", "event_id", "event_date"]], on="event_name", how="left")

    # Renamed events: the same fight URL listed twice. Keep the listing that has a date.
    res = res.sort_values("event_date", na_position="last")
    dup = res.duplicated("bout_id", keep="first")
    for _, row in res[dup].iterrows():
        log.add("bouts", row["bout_id"], "duplicate listing (renamed event)", row["event_name"])
    res = res[~dup]
    undated = res["event_date"].isna()
    for _, row in res[undated].iterrows():
        log.add("bouts", row["bout_id"], "event not in events table (no date)", row["event_name"])
    res = res[~undated]

    rows = []
    for row in res.itertuples(index=False):
        name_1, name_2 = p.split_bout(row.BOUT)
        fmt = p.parse_time_format(row.TIME_FORMAT)
        finish_round = p.parse_count(row.ROUND)
        finish_time = p.parse_mmss(row.TIME)
        division, is_title, gender = parse_weight_class(row.WEIGHTCLASS)
        id_1, id_2 = identity.resolve(name_1), identity.resolve(name_2)
        for name, fid in ((name_1, id_1), (name_2, id_2)):
            if fid is None:
                reason = (
                    "ambiguous fighter name"
                    if name in identity.ambiguous_names
                    else "unknown fighter name"
                )
                log.add("bouts", row.bout_id, reason, name)

        outcome = row.OUTCOME.strip()
        if outcome == "W/L":
            result_type, winner_side = "win", 1
        elif outcome == "L/W":
            result_type, winner_side = "win", 2
        elif outcome == "D/D":
            result_type, winner_side = "draw", 0
        else:
            result_type, winner_side = "nc", 0
        rows.append(
            {
                "bout_id": row.bout_id,
                "event_id": row.event_id,
                "event_date": row.event_date,
                "fighter_1_name": name_1,
                "fighter_2_name": name_2,
                "fighter_1_id": id_1,
                "fighter_2_id": id_2,
                "result_type": result_type,
                "winner_side": winner_side,  # 1 or 2 in listing order, 0 = no winner
                "method": METHOD_MAP.get(row.METHOD.strip(), "OTHER"),
                "method_raw": row.METHOD.strip(),
                "finish_round": finish_round,
                "finish_time_s": finish_time,
                "duration_s": fight_duration_s(finish_round, finish_time, fmt),
                "time_format": row.TIME_FORMAT.strip(),
                "scheduled_rounds": fmt.scheduled_rounds,
                "weight_class": division,
                "is_title_bout": is_title,
                "gender": gender,
            }
        )
    bouts = pd.DataFrame(rows)
    bouts["fighter_1_id"] = bouts["fighter_1_id"].astype("string")
    bouts["fighter_2_id"] = bouts["fighter_2_id"].astype("string")
    bouts["scheduled_rounds"] = bouts["scheduled_rounds"].astype("Int64")
    bouts["is_resolved"] = bouts["fighter_1_id"].notna() & bouts["fighter_2_id"].notna()
    return bouts.sort_values(["event_date", "bout_id"], ignore_index=True)


def build_fighter_bouts(
    raw_stats: pd.DataFrame,
    raw_results: pd.DataFrame,
    bouts: pd.DataFrame,
    events: pd.DataFrame,
    log: CleaningLog,
) -> pd.DataFrame:
    """Sum round stats per fighter per bout. One row per (bout, side) for every bout.

    Bouts without usable stats still get rows (stats NaN) so fight counts and results are complete.
    """
    st = raw_stats.assign(
        event_name=raw_stats["EVENT"].str.strip(),
        bout_name=raw_stats["BOUT"].str.strip(),
        fighter_name=raw_stats["FIGHTER"].str.strip(),
        round_label=raw_stats["ROUND"].str.strip(),
    )
    blank = st["fighter_name"].eq("") | st["round_label"].eq("")
    for _, row in st[blank].iterrows():
        log.add("fight_stats", f"{row['event_name']} | {row['bout_name']}", "blank stats row")
    st = st[~blank]
    dup = st.duplicated(keep="first")
    for _, row in st[dup].iterrows():
        log.add(
            "fight_stats",
            f"{row['event_name']} | {row['bout_name']}",
            "exact duplicate stats row",
            row["round_label"],
        )
    st = st[~dup]

    # Map (event name, bout name) -> fight URL using every results listing (incl. renamed ones).
    keys = pd.DataFrame(
        {
            "event_name": raw_results["EVENT"].str.strip(),
            "bout_name": raw_results["BOUT"].str.strip(),
            "bout_id": raw_results["URL"].map(p.url_id),
        }
    ).drop_duplicates()
    n_ids = keys.groupby(["event_name", "bout_name"])["bout_id"].nunique()
    shared = n_ids[n_ids > 1].index
    for event_name, bout_name in shared:
        log.add(
            "fight_stats",
            f"{event_name} | {bout_name}",
            "one stats key covers several bouts; stats discarded",
        )
    keys = keys.set_index(["event_name", "bout_name"]).drop(index=shared).reset_index()
    st = st.merge(keys, on=["event_name", "bout_name"], how="inner")
    st = st[st["bout_id"].isin(bouts["bout_id"])]

    # Renamed events carry the same bout's stats under two event names. Use one listing per
    # bout (prefer the canonical event name) so stats are never counted twice.
    names_per_bout = st.groupby("bout_id")["event_name"].nunique()
    for bout_id in names_per_bout[names_per_bout > 1].index:
        log.add("fight_stats", bout_id, "stats listed under two event names; one copy kept")
    preferred = (
        st["bout_id"]
        .map(bouts.set_index("bout_id")["event_id"])
        .map(events.set_index("event_id")["event_name"])
    )
    st = st.assign(_pref=st["event_name"].eq(preferred))
    chosen = st.sort_values("_pref", ascending=False).groupby("bout_id")["event_name"].first()
    st = st[st["event_name"].eq(st["bout_id"].map(chosen))].drop(columns="_pref")
    repeated = st.duplicated(["bout_id", "fighter_name", "round_label"], keep=False)
    if repeated.any():
        raise ValueError(f"Repeated (bout, fighter, round) stats rows: {st[repeated].head()}")

    parsed = pd.DataFrame({"bout_id": st["bout_id"], "fighter_name": st["fighter_name"]})
    parsed["round"] = st["round_label"].map(p.parse_round_label)
    for raw_col, col in STAT_COUNT_COLUMNS.items():
        parsed[col] = st[raw_col].map(p.parse_count).astype(float)
    for raw_col, col in STAT_PAIR_COLUMNS.items():
        pairs = st[raw_col].map(p.parse_x_of_y)
        parsed[f"{col}_landed"] = pairs.map(lambda t: np.nan if t is None else t[0])
        parsed[f"{col}_att"] = pairs.map(lambda t: np.nan if t is None else t[1])
    parsed["ctrl_s"] = st["CTRL"].map(p.parse_mmss).astype(float)

    stat_cols = [c for c in parsed.columns if c not in ("bout_id", "fighter_name", "round")]
    # min_count=1 keeps "not recorded" (all-NaN) as NaN instead of 0; control time is NaN if any
    # round is missing it, because a partial sum would understate it.
    totals = parsed.groupby(["bout_id", "fighter_name"])[stat_cols].sum(min_count=1)
    ctrl_incomplete = parsed.groupby(["bout_id", "fighter_name"])["ctrl_s"].apply(
        lambda s: s.isna().any()
    )
    totals.loc[ctrl_incomplete, "ctrl_s"] = np.nan
    totals["n_rounds_recorded"] = parsed.groupby(["bout_id", "fighter_name"])["round"].nunique()
    totals = totals.reset_index()

    sides = []
    for side in (1, 2):
        opp = 2 if side == 1 else 1
        sides.append(
            bouts[["bout_id", "event_date"]].assign(
                side=side,
                fighter_name=bouts[f"fighter_{side}_name"],
                fighter_id=bouts[f"fighter_{side}_id"],
                opponent_name=bouts[f"fighter_{opp}_name"],
                opponent_id=bouts[f"fighter_{opp}_id"],
                result=np.select(
                    [
                        bouts["winner_side"].eq(side),
                        bouts["winner_side"].eq(opp),
                        bouts["result_type"].eq("draw"),
                    ],
                    ["W", "L", "D"],
                    default="NC",
                ),
            )
        )
    fb = pd.concat(sides, ignore_index=True)
    fb = fb.merge(totals, on=["bout_id", "fighter_name"], how="left")
    fb["has_stats"] = fb["n_rounds_recorded"].notna()

    # Opponent's stats in the same bout (needed for absorbed strikes and takedown defense).
    opp_cols = ["sig_landed", "sig_att", "td_landed", "td_att", "kd", "ctrl_s"]
    opp = fb[["bout_id", "side", *opp_cols]].assign(side=lambda d: 3 - d["side"])
    opp = opp.rename(columns={c: f"opp_{c}" for c in opp_cols})
    fb = fb.merge(opp, on=["bout_id", "side"], how="left")
    return fb.sort_values(["event_date", "bout_id", "side"], ignore_index=True)


def build_fighters(
    raw_details: pd.DataFrame, raw_tott: pd.DataFrame, identity: IdentityIndex, log: CleaningLog
) -> pd.DataFrame:
    det = pd.DataFrame(
        {
            "fighter_id": raw_details["URL"].map(p.url_id),
            "name": (
                raw_details["FIRST"].str.strip() + " " + raw_details["LAST"].str.strip()
            ).str.strip(),
            "nickname": raw_details["NICKNAME"].str.strip().replace("", pd.NA),
        }
    )
    tott = pd.DataFrame(
        {
            "fighter_id": raw_tott["URL"].map(p.url_id),
            "tott_name": raw_tott["FIGHTER"].str.strip(),
            "height_cm": raw_tott["HEIGHT"].map(p.parse_height_cm).astype(float),
            "reach_cm": raw_tott["REACH"].map(p.parse_reach_cm).astype(float),
            "stance": raw_tott["STANCE"].str.strip().replace("", pd.NA),
            "dob": pd.to_datetime(raw_tott["DOB"].map(p.parse_dob)),
        }
    )
    # IDs present only in tott get their tott name as display name.
    only_tott = tott[~tott["fighter_id"].isin(det["fighter_id"])]
    det = pd.concat(
        [det, only_tott[["fighter_id"]].assign(name=only_tott["tott_name"], nickname=pd.NA)],
        ignore_index=True,
    )
    fighters = det.merge(tott, on="fighter_id", how="left")
    untrusted = ~fighters["fighter_id"].isin(identity.tott_trusted) & fighters["tott_name"].notna()
    for _, row in fighters[untrusted].iterrows():
        log.add(
            "fighters",
            row["fighter_id"],
            "tott attributes discarded: tott row names a different person",
            f"{row['name']} vs tott '{row['tott_name']}'",
        )
    attr_cols = ["height_cm", "reach_cm", "stance", "dob"]
    fighters.loc[untrusted, attr_cols] = pd.NA
    fighters["height_cm"] = fighters["height_cm"].astype(float)
    fighters["reach_cm"] = fighters["reach_cm"].astype(float)
    fighters["dob"] = pd.to_datetime(fighters["dob"])
    return fighters.drop(columns=["tott_name"]).sort_values("fighter_id", ignore_index=True)


def build_canonical_tables(raw: dict[str, pd.DataFrame]) -> CanonicalTables:
    """Run the full cleaning step on raw tables loaded by ``load_raw_tables``."""
    log = CleaningLog()
    identity = build_identity_index(raw["fighter_details"], raw["fighter_tott"])
    events = build_events(raw["events"])
    bouts = build_bouts(raw["fight_results"], events, identity, log)
    fighter_bouts = build_fighter_bouts(
        raw["fight_stats"], raw["fight_results"], bouts, events, log
    )
    fighters = build_fighters(raw["fighter_details"], raw["fighter_tott"], identity, log)
    return CanonicalTables(events, bouts, fighter_bouts, fighters, identity, log)
