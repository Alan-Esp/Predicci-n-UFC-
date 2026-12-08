"""A tiny hand-made league in the raw ufcstats format.

TEST DATA ONLY. Fictional fighters and events, not real UFC records. Values are chosen so that
expected pre-fight statistics can be computed by hand in tests/test_history.py.

Timeline (all fights scheduled 3 x 5 min):
  E1 2020-01-01  Alpha One beats Bravo Two      KO/TKO R1 2:00
  E2 2020-06-01  Charlie Three beats Alpha One  Submission R2 1:00
  E3 2021-01-01  Bravo Two vs Charlie Three     Draw (3 full rounds)
  E3 2021-01-01  Alpha One beats Delta Four     Unanimous decision (3 full rounds)
  E4 2021-06-01  Bravo Two beats Alpha One      KO/TKO R1 3:00
"""

from __future__ import annotations

import pandas as pd

from ufc_predictor.data.raw import EXPECTED_COLUMNS

FIGHTERS = {
    "Alpha One": "a1a1a1a1a1a1a1a1",
    "Bravo Two": "b2b2b2b2b2b2b2b2",
    "Charlie Three": "c3c3c3c3c3c3c3c3",
    "Delta Four": "d4d4d4d4d4d4d4d4",
    "Echo Five": "e5e5e5e5e5e5e5e5",
}
EVENTS = {
    "Test Event 1": ("0000000000000001", "January 01, 2020"),
    "Test Event 2": ("0000000000000002", "June 01, 2020"),
    "Test Event 3": ("0000000000000003", "January 01, 2021"),
    "Test Event 4": ("0000000000000004", "June 01, 2021"),
}

# (event, first, second, outcome, method, round, time, fight_id)
BOUTS = [
    ("Test Event 1", "Alpha One", "Bravo Two", "W/L", "KO/TKO", "1", "2:00", "f000000000000001"),
    (
        "Test Event 2",
        "Charlie Three",
        "Alpha One",
        "W/L",
        "Submission",
        "2",
        "1:00",
        "f000000000000002",
    ),
    (
        "Test Event 3",
        "Bravo Two",
        "Charlie Three",
        "D/D",
        "Decision - Split",
        "3",
        "5:00",
        "f000000000000003",
    ),
    (
        "Test Event 3",
        "Alpha One",
        "Delta Four",
        "W/L",
        "Decision - Unanimous",
        "3",
        "5:00",
        "f000000000000004",
    ),
    ("Test Event 4", "Bravo Two", "Alpha One", "W/L", "KO/TKO", "1", "3:00", "f000000000000005"),
]

# (event, fighter, round, kd, sig, td, ctrl[, opponent])
STATS = [
    ("Test Event 1", "Alpha One", 1, "1", "10 of 20", "1 of 2", "0:30"),
    ("Test Event 1", "Bravo Two", 1, "0", "5 of 10", "0 of 3", "0:00"),
    ("Test Event 2", "Alpha One", 1, "0", "6 of 10", "0 of 1", "0:00"),
    ("Test Event 2", "Alpha One", 2, "0", "4 of 10", "0 of 0", "0:00"),
    ("Test Event 2", "Charlie Three", 1, "0", "8 of 16", "2 of 2", "1:00"),
    ("Test Event 2", "Charlie Three", 2, "0", "2 of 4", "1 of 1", "0:40"),
    *[
        ("Test Event 3", f, r, "0", "5 of 10", "0 of 0", "0:00")
        for f in ("Bravo Two", "Charlie Three")
        for r in (1, 2, 3)
    ],
    *[
        ("Test Event 3", "Alpha One", r, "0", "10 of 20", "0 of 0", "0:00", "Delta Four")
        for r in (1, 2, 3)
    ],
    *[("Test Event 3", "Delta Four", r, "0", "10 of 30", "0 of 0", "0:00") for r in (1, 2, 3)],
    ("Test Event 4", "Bravo Two", 1, "1", "9 of 12", "0 of 0", "0:00"),
    ("Test Event 4", "Alpha One", 1, "0", "3 of 9", "0 of 0", "0:00"),
]

TOTT = {
    "Alpha One": ("5' 11\"", "155 lbs.", '72"', "Orthodox", "Jan 01, 1990"),
    "Bravo Two": ("5' 9\"", "155 lbs.", '70"', "Southpaw", "Jan 01, 1992"),
    "Charlie Three": ("6' 0\"", "155 lbs.", "--", "Orthodox", "Jan 01, 1988"),
    "Delta Four": ("5' 10\"", "155 lbs.", '71"', "Switch", "--"),
    "Echo Five": ("5' 10\"", "155 lbs.", '71"', "Orthodox", "Jan 01, 1991"),
}


def _url(kind: str, ident: str) -> str:
    return f"http://ufcstats.com/{kind}/{ident}"


def raw_tables(
    extra_bouts: list | None = None,
    extra_stats: list | None = None,
    bouts: list | None = None,
) -> dict[str, pd.DataFrame]:
    """Raw all-string tables in the exact ufcstats CSV layout.

    ``bouts`` replaces the default BOUTS list (e.g. to flip one result).
    """
    bouts = (BOUTS if bouts is None else bouts) + (extra_bouts or [])
    stats = STATS + (extra_stats or [])
    frame = lambda name, rows: pd.DataFrame(rows, columns=EXPECTED_COLUMNS[name])  # noqa: E731
    events = frame(
        "events", [[n, _url("event-details", i), d, "Testville"] for n, (i, d) in EVENTS.items()]
    )
    results = frame(
        "fight_results",
        [
            [
                e,
                f"{a} vs. {b}",
                o,
                "Lightweight Bout",
                m,
                r,
                t,
                "3 Rnd (5-5-5)",
                "Ref",
                "",
                _url("fight-details", fid),
            ]
            for e, a, b, o, m, r, t, fid in bouts
        ],
    )

    def bout_of(event: str, fighter: str, opponent: str | None) -> str:
        # A fighter may fight twice on one date, so the opponent can be given explicitly.
        matches = [
            f"{a} vs. {b}"
            for e, a, b, *_ in bouts
            if e == event and fighter in (a, b) and (opponent is None or opponent in (a, b))
        ]
        if len(matches) != 1:
            raise ValueError(f"stats row matches {len(matches)} bouts: {event} {fighter}")
        return matches[0]

    fight_stats = frame(
        "fight_stats",
        [
            [
                e,
                bout_of(e, f, opp[0] if opp else None),
                f"Round {r}",
                f,
                kd,
                sig,
                "50%",
                sig,
                td,
                "---",
                "0",
                "0",
                ctrl,
                sig,
                "0 of 0",
                "0 of 0",
                sig,
                "0 of 0",
                "0 of 0",
            ]
            for e, f, r, kd, sig, td, ctrl, *opp in stats
        ],
    )
    details = frame(
        "fighter_details",
        [[n.split()[0], n.split()[1], "", _url("fighter-details", i)] for n, i in FIGHTERS.items()],
    )
    tott = frame(
        "fighter_tott", [[n, *TOTT[n], _url("fighter-details", FIGHTERS[n])] for n in FIGHTERS]
    )
    return {
        "events": events,
        "fight_details": results[["EVENT", "BOUT", "URL"]].copy(),
        "fight_results": results,
        "fight_stats": fight_stats,
        "fighter_details": details,
        "fighter_tott": tott,
    }
