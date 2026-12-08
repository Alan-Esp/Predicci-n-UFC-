"""Data-quality audit of the raw snapshot.

The audit only *measures* problems (missing values, duplicates, inconsistent names, invalid
values, coverage, ordering bias). It never modifies or repairs data; repairs are decisions
made explicitly in the cleaning stage.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import date
from typing import Any

import pandas as pd

from ufc_predictor.data import parsing as p

# (table, column) -> parser used to check validity. Parsers raise ValueError when invalid.
ColumnParser = Callable[[str], Any]

COLUMN_PARSERS: dict[str, dict[str, ColumnParser]] = {
    "events": {"DATE": p.parse_event_date, "URL": p.url_id},
    "fight_details": {"BOUT": p.split_bout, "URL": p.url_id},
    "fight_results": {
        "BOUT": p.split_bout,
        "ROUND": p.parse_count,
        "TIME": p.parse_mmss,
        "TIME FORMAT": p.parse_time_format,
        "URL": p.url_id,
    },
    "fight_stats": {
        "BOUT": p.split_bout,
        "ROUND": p.parse_round_label,
        "KD": p.parse_count,
        "SIG.STR.": p.parse_x_of_y,
        "SIG.STR. %": p.parse_percent,
        "TOTAL STR.": p.parse_x_of_y,
        "TD": p.parse_x_of_y,
        "TD %": p.parse_percent,
        "SUB.ATT": p.parse_count,
        "REV.": p.parse_count,
        "CTRL": p.parse_mmss,
        "HEAD": p.parse_x_of_y,
        "BODY": p.parse_x_of_y,
        "LEG": p.parse_x_of_y,
        "DISTANCE": p.parse_x_of_y,
        "CLINCH": p.parse_x_of_y,
        "GROUND": p.parse_x_of_y,
    },
    "fighter_details": {"URL": p.url_id},
    "fighter_tott": {
        "HEIGHT": p.parse_height_cm,
        "WEIGHT": p.parse_weight_lbs,
        "REACH": p.parse_reach_cm,
        "DOB": p.parse_dob,
        "URL": p.url_id,
    },
}

X_OF_Y_COLUMNS = [
    "SIG.STR.",
    "TOTAL STR.",
    "TD",
    "HEAD",
    "BODY",
    "LEG",
    "DISTANCE",
    "CLINCH",
    "GROUND",
]
VALID_OUTCOMES = {"W/L", "L/W", "D/D", "NC/NC"}


@dataclass
class AuditResult:
    """Summary numbers (JSON-serializable) plus detailed issue tables for CSV export."""

    summary: dict[str, Any] = field(default_factory=dict)
    issues: dict[str, pd.DataFrame] = field(default_factory=dict)


def _strip(series: pd.Series) -> pd.Series:
    return series.str.strip()


def column_profile(df: pd.DataFrame, parsers: dict[str, ColumnParser]) -> pd.DataFrame:
    """Per-column counts of missing markers, distinct values and parse failures."""
    rows = []
    for col in df.columns:
        values = _strip(df[col])
        missing = values.isin(p.MISSING_TOKENS)
        n_invalid, examples = 0, []
        parser = parsers.get(col)
        if parser is not None:
            for value in values[~missing].unique():
                try:
                    parser(value)
                except ValueError:
                    n_invalid += int((values == value).sum())
                    if len(examples) < 3:
                        examples.append(value)
        rows.append(
            {
                "column": col,
                "n_rows": len(values),
                "n_missing": int(missing.sum()),
                "pct_missing": round(100 * missing.mean(), 2),
                "missing_tokens": ", ".join(
                    f"{tok!r}={n}" for tok, n in values[missing].value_counts().items()
                ),
                "n_unique": int(values.nunique()),
                "parser": parser.__name__ if parser else "text",
                "n_invalid": n_invalid,
                "invalid_examples": "; ".join(examples),
            }
        )
    return pd.DataFrame(rows)


def build_event_dates(events: pd.DataFrame) -> pd.DataFrame:
    return pd.DataFrame(
        {
            "event": _strip(events["EVENT"]),
            "event_date": pd.to_datetime(_strip(events["DATE"]), format="%B %d, %Y"),
        }
    )


def audit_events(events: pd.DataFrame, snapshot_date: date) -> dict[str, Any]:
    dates = build_event_dates(events)
    return {
        "n_events": len(events),
        "first_event_date": str(dates["event_date"].min().date()),
        "last_event_date": str(dates["event_date"].max().date()),
        "n_future_events": int((dates["event_date"].dt.date > snapshot_date).sum()),
        "n_duplicate_event_names": int(dates["event"].duplicated().sum()),
        "n_duplicate_event_urls": int(events["URL"].duplicated().sum()),
    }


def audit_results(
    results: pd.DataFrame, events: pd.DataFrame
) -> tuple[dict[str, Any], dict[str, pd.DataFrame]]:
    """Outcomes, methods, event linkage, duplicates and finish-time consistency."""
    res = results.assign(event=_strip(results["EVENT"]), bout=_strip(results["BOUT"]))
    known_events = set(_strip(events["EVENT"]))
    unlinked = res[~res["event"].isin(known_events)]

    dup_url = res[res["URL"].duplicated(keep=False)].sort_values(["URL", "event"])
    dup_url_unlinked = dup_url.groupby("URL")["event"].apply(
        lambda s: (~s.isin(known_events)).any()
    )

    # Finish round/time must be consistent with the scheduled format.
    bad_finish = []
    for idx, row in res.iterrows():
        fmt = p.parse_time_format(row["TIME FORMAT"])
        rnd, secs = p.parse_count(row["ROUND"]), p.parse_mmss(row["TIME"])
        if fmt.round_seconds is None:
            continue
        if rnd is None or rnd < 1 or rnd > len(fmt.round_seconds):
            bad_finish.append((idx, "round outside scheduled rounds"))
        elif secs is None or secs > fmt.round_seconds[rnd - 1]:
            bad_finish.append((idx, "finish time exceeds round length"))
    bad_finish_df = res.loc[
        [i for i, _ in bad_finish], ["event", "bout", "ROUND", "TIME", "TIME FORMAT"]
    ]
    bad_finish_df = bad_finish_df.assign(reason=[r for _, r in bad_finish])

    summary = {
        "n_result_rows": len(res),
        "outcome_counts": res["OUTCOME"].value_counts().to_dict(),
        "n_invalid_outcomes": int((~res["OUTCOME"].isin(VALID_OUTCOMES)).sum()),
        "method_counts": _strip(res["METHOD"]).value_counts().to_dict(),
        "time_format_counts": _strip(res["TIME FORMAT"]).value_counts().to_dict(),
        "weight_class_counts": _strip(res["WEIGHTCLASS"]).value_counts().to_dict(),
        "n_rows_event_not_in_events_table": len(unlinked),
        "events_not_in_events_table": sorted(unlinked["event"].unique()),
        "n_duplicate_fight_urls": int(res["URL"].duplicated().sum()),
        "n_duplicate_fight_urls_explained_by_renamed_event": int(dup_url_unlinked.sum()),
        "n_duplicate_event_bout_pairs": int(res.duplicated(["event", "bout"]).sum()),
        "n_inconsistent_finish": len(bad_finish_df),
    }
    issues = {
        "results_duplicate_fight_urls": dup_url[["event", "bout", "OUTCOME", "METHOD", "URL"]],
        "results_unlinked_events": unlinked[["event", "bout", "URL"]],
        "results_duplicate_event_bout": res[res.duplicated(["event", "bout"], keep=False)][
            ["event", "bout", "OUTCOME", "METHOD", "ROUND", "TIME", "URL"]
        ],
        "results_inconsistent_finish": bad_finish_df,
    }
    return summary, issues


def audit_stats(
    stats: pd.DataFrame, results: pd.DataFrame
) -> tuple[dict[str, Any], dict[str, pd.DataFrame]]:
    """Per-round stats: blank rows, duplicates, linkage, landed <= attempted, round counts."""
    st = stats.assign(
        event=_strip(stats["EVENT"]),
        bout=_strip(stats["BOUT"]),
        fighter=_strip(stats["FIGHTER"]),
        round_label=_strip(stats["ROUND"]),
    )
    blank = st["fighter"].eq("") | st["round_label"].eq("")
    exact_dup = st.duplicated(keep="first")
    valid = st[~blank & ~exact_dup]

    # landed <= attempted for every "X of Y" column.
    violations = []
    for col in X_OF_Y_COLUMNS:
        parsed = valid[col].map(p.parse_x_of_y)
        bad = parsed.map(lambda t: t is not None and t[0] > t[1])
        for idx in parsed[bad].index:
            violations.append({"row": idx, "column": col, "value": valid.loc[idx, col]})

    # Fighter in a stats row must be one of the two names in the bout string.
    sides = valid["bout"].map(p.split_bout)
    not_in_bout = valid[[f not in s for f, s in zip(valid["fighter"], sides, strict=True)]]

    # Expected: 2 rows (one per fighter) per round actually fought.
    res = results.assign(event=_strip(results["EVENT"]), bout=_strip(results["BOUT"]))
    per_bout = (
        valid.assign(rnd=valid["round_label"].map(p.parse_round_label))
        .groupby(["event", "bout"])
        .agg(n_rows=("rnd", "size"), max_round=("rnd", "max"), n_fighters=("fighter", "nunique"))
        .reset_index()
    )
    merged = res.merge(per_bout, on=["event", "bout"], how="left")
    merged["finish_round"] = merged["ROUND"].map(p.parse_count)
    # A bout listed under two event names (renamed events) has stats if either listing matches,
    # so coverage is judged per fight URL.
    has_stats = merged.groupby("URL")["n_rows"].transform(lambda s: s.notna().any())
    no_stats = merged[~has_stats].drop_duplicates("URL")
    with_stats = merged[merged["n_rows"].notna()]
    round_mismatch = with_stats[
        (with_stats["max_round"] != with_stats["finish_round"])
        | (with_stats["n_rows"] != 2 * with_stats["finish_round"])
        | (with_stats["n_fighters"] != 2)
    ]
    orphan = per_bout.merge(
        res[["event", "bout"]], on=["event", "bout"], how="left", indicator=True
    )
    orphan = orphan[orphan["_merge"] == "left_only"]

    summary = {
        "n_stat_rows": len(st),
        "n_blank_fighter_or_round_rows": int(blank.sum()),
        "n_exact_duplicate_rows": int(exact_dup.sum()),
        "n_landed_gt_attempted": len(violations),
        "n_fighter_not_in_bout_string": len(not_in_bout),
        "n_bouts_without_stats": len(no_stats),
        "n_bouts_round_count_mismatch": len(round_mismatch),
        "n_stats_bouts_not_in_results": len(orphan),
        "n_ctrl_missing": int(_strip(stats["CTRL"]).eq("--").sum()),
    }
    issues = {
        "stats_blank_rows": st[blank][["event", "bout", "round_label", "fighter"]],
        "stats_exact_duplicates": st[exact_dup][["event", "bout", "round_label", "fighter"]],
        "stats_landed_gt_attempted": pd.DataFrame(violations),
        "stats_fighter_not_in_bout": not_in_bout[["event", "bout", "round_label", "fighter"]],
        "stats_missing_for_bout": no_stats[["event", "bout", "OUTCOME", "METHOD"]],
        "stats_round_count_mismatch": round_mismatch[
            ["event", "bout", "ROUND", "n_rows", "max_round", "n_fighters"]
        ],
    }
    return summary, issues


def build_name_aliases(details: pd.DataFrame, tott: pd.DataFrame) -> pd.DataFrame:
    """All (name, fighter_id, origin) pairs from both fighter tables.

    The same fighter can be spelled differently in the two tables (e.g. 'Kai Kamaka III' vs
    'Kai Kamaka'), and bouts may use either spelling.
    """
    det = pd.DataFrame(
        {
            "name": (_strip(details["FIRST"]) + " " + _strip(details["LAST"])).str.strip(),
            "fighter_id": details["URL"].map(p.url_id),
            "origin": "fighter_details",
        }
    )
    tot = pd.DataFrame(
        {
            "name": _strip(tott["FIGHTER"]),
            "fighter_id": tott["URL"].map(p.url_id),
            "origin": "fighter_tott",
        }
    )
    return pd.concat([det, tot], ignore_index=True)


def audit_fighters(
    details: pd.DataFrame,
    tott: pd.DataFrame,
    results: pd.DataFrame,
    stats: pd.DataFrame,
    events: pd.DataFrame,
) -> tuple[dict[str, Any], dict[str, pd.DataFrame]]:
    """Name collisions, alias conflicts, unresolvable bout names and attribute coverage."""
    aliases = build_name_aliases(details, tott)
    ids_per_name = aliases.groupby("name")["fighter_id"].nunique()
    ambiguous_names = set(ids_per_name[ids_per_name > 1].index)

    det_ids = set(details["URL"].map(p.url_id))
    tott_ids = set(tott["URL"].map(p.url_id))
    det_names = aliases[aliases["origin"] == "fighter_details"].set_index("fighter_id")["name"]
    tot_names = aliases[aliases["origin"] == "fighter_tott"].set_index("fighter_id")["name"]
    common = sorted(det_ids & tott_ids)
    spelled_differently = pd.DataFrame(
        {
            "fighter_id": common,
            "details_name": det_names[common].to_numpy(),
            "tott_name": tot_names[common].to_numpy(),
        }
    )
    spelled_differently = spelled_differently[
        spelled_differently["details_name"] != spelled_differently["tott_name"]
    ]

    res = results.assign(event=_strip(results["EVENT"]), bout=_strip(results["BOUT"]))
    sides = res["bout"].map(p.split_bout)
    bout_sides = pd.concat(
        [
            res.assign(name=sides.str[0], side="first"),
            res.assign(name=sides.str[1], side="second"),
        ]
    )[["event", "bout", "URL", "name", "side"]]
    known = set(aliases["name"])
    unknown_sides = bout_sides[~bout_sides["name"].isin(known)]
    ambiguous_sides = bout_sides[bout_sides["name"].isin(ambiguous_names)]
    stat_names = _strip(stats["FIGHTER"])
    stat_names = stat_names[stat_names != ""]

    # Same name fighting twice on one date is legitimate only in early tournaments.
    dates = build_event_dates(events)
    dated = bout_sides.merge(dates, on="event", how="left")
    same_day = dated.drop_duplicates(["URL", "name"]).groupby(["name", "event_date"]).size()
    same_day = same_day[same_day > 1].reset_index(name="n_bouts")

    dob = tott["DOB"].map(p.parse_dob)
    tott_attrs = {
        col: int(_strip(tott[col]).isin(p.MISSING_TOKENS).sum())
        for col in ["HEIGHT", "WEIGHT", "REACH", "STANCE", "DOB"]
    }
    summary = {
        "n_fighter_details": len(details),
        "n_fighter_tott": len(tott),
        "n_ids_only_in_tott": len(tott_ids - det_ids),
        "n_ids_only_in_details": len(det_ids - tott_ids),
        "n_ids_spelled_differently": len(spelled_differently),
        "n_ambiguous_names": len(ambiguous_names),
        "ambiguous_names": sorted(ambiguous_names),
        "n_bout_sides": len(bout_sides),
        "n_bout_sides_unknown_name": len(unknown_sides),
        "unknown_bout_names": sorted(unknown_sides["name"].unique()),
        "n_bout_sides_ambiguous_name": len(ambiguous_sides),
        "n_bouts_with_unresolvable_side": int(
            pd.concat([unknown_sides, ambiguous_sides])["URL"].nunique()
        ),
        "n_stat_rows_unknown_name": int((~stat_names.isin(known)).sum()),
        "n_same_name_same_date_multi_bout": len(same_day),
        "tott_missing_counts": tott_attrs,
        "stance_counts": _strip(tott["STANCE"]).replace("", "(missing)").value_counts().to_dict(),
        "dob_min": str(min(d for d in dob if d is not None)),
        "dob_max": str(max(d for d in dob if d is not None)),
    }
    issues = {
        "fighters_ambiguous_names": aliases[aliases["name"].isin(ambiguous_names)]
        .drop_duplicates()
        .sort_values(["name", "fighter_id"]),
        "fighters_spelled_differently": spelled_differently,
        "fighters_unknown_bout_names": unknown_sides,
        "fighters_ambiguous_bout_sides": ambiguous_sides,
        "fighters_same_name_same_date": same_day,
    }
    return summary, issues


def audit_coverage(
    results: pd.DataFrame, stats: pd.DataFrame, events: pd.DataFrame, tott: pd.DataFrame
) -> dict[str, pd.DataFrame]:
    """Year-level coverage: bouts, stat availability, outcome types and listing-order bias."""
    dates = build_event_dates(events)
    res = results.assign(event=_strip(results["EVENT"]), bout=_strip(results["BOUT"]))
    res = res.drop_duplicates("URL").merge(dates, on="event", how="inner")
    res["year"] = res["event_date"].dt.year

    st = stats.assign(event=_strip(stats["EVENT"]), bout=_strip(stats["BOUT"]))
    st = st[_strip(st["FIGHTER"]) != ""]
    st_bouts = st.groupby(["event", "bout"]).agg(
        ctrl_missing=("CTRL", lambda s: _strip(s).eq("--").any())
    )
    res = res.merge(st_bouts.reset_index(), on=["event", "bout"], how="left")
    res["has_stats"] = res["ctrl_missing"].notna()

    decided = res["OUTCOME"].isin(["W/L", "L/W"])
    by_year = (
        res.assign(
            decided=decided,
            first_listed_won=res["OUTCOME"].eq("W/L"),
            draw_or_nc=~decided,
            ctrl_recorded=res["has_stats"] & res["ctrl_missing"].eq(False),
        )
        .groupby("year")
        .agg(
            bouts=("URL", "size"),
            draw_or_nc=("draw_or_nc", "sum"),
            pct_with_round_stats=("has_stats", "mean"),
            pct_with_control_time=("ctrl_recorded", "mean"),
        )
    )
    first_won = res[decided].groupby("year")["OUTCOME"].apply(lambda s: s.eq("W/L").mean())
    by_year["pct_first_listed_won"] = first_won
    for col in ["pct_with_round_stats", "pct_with_control_time", "pct_first_listed_won"]:
        by_year[col] = (100 * by_year[col]).round(1)

    # Physical-attribute coverage of fighters, by year of their first UFC bout.
    sides = res["bout"].map(p.split_bout)
    first_year = (
        pd.concat([res.assign(name=sides.str[0]), res.assign(name=sides.str[1])])
        .groupby("name")["year"]
        .min()
    )
    t = tott.assign(name=_strip(tott["FIGHTER"]))
    t["debut_year"] = t["name"].map(first_year)
    t = t.dropna(subset=["debut_year"])
    t["debut_period"] = (t["debut_year"] // 5 * 5).astype(int)
    attr = (
        t.groupby("debut_period")
        .agg(
            fighters=("name", "size"),
            pct_height=("HEIGHT", lambda s: 100 * (~_strip(s).isin(p.MISSING_TOKENS)).mean()),
            pct_reach=("REACH", lambda s: 100 * (~_strip(s).isin(p.MISSING_TOKENS)).mean()),
            pct_dob=("DOB", lambda s: 100 * (~_strip(s).isin(p.MISSING_TOKENS)).mean()),
            pct_stance=("STANCE", lambda s: 100 * (~_strip(s).isin(p.MISSING_TOKENS)).mean()),
        )
        .round(1)
    )
    return {
        "coverage_by_year": by_year.reset_index(),
        "attributes_by_debut_period": attr.reset_index(),
    }


def run_audit(tables: dict[str, pd.DataFrame], snapshot_date: date) -> AuditResult:
    """Run every audit check over the raw tables."""
    result = AuditResult()
    result.summary["tables"] = {
        name: {
            "rows": len(df),
            "columns": len(df.columns),
            "exact_duplicate_rows": int(df.duplicated().sum()),
        }
        for name, df in tables.items()
    }
    for name, df in tables.items():
        result.issues[f"profile_{name}"] = column_profile(df, COLUMN_PARSERS.get(name, {}))

    result.summary["events"] = audit_events(tables["events"], snapshot_date)
    s, i = audit_results(tables["fight_results"], tables["events"])
    result.summary["results"], result.issues = s, {**result.issues, **i}
    s, i = audit_stats(tables["fight_stats"], tables["fight_results"])
    result.summary["stats"], result.issues = s, {**result.issues, **i}
    s, i = audit_fighters(
        tables["fighter_details"],
        tables["fighter_tott"],
        tables["fight_results"],
        tables["fight_stats"],
        tables["events"],
    )
    result.summary["fighters"], result.issues = s, {**result.issues, **i}
    result.issues.update(
        audit_coverage(
            tables["fight_results"], tables["fight_stats"], tables["events"], tables["fighter_tott"]
        )
    )
    fd, fr = tables["fight_details"], tables["fight_results"]
    result.summary["fight_details_vs_results"] = {
        "same_urls": set(fd["URL"]) == set(fr["URL"]),
        "same_row_count": len(fd) == len(fr),
    }
    return result
