"""Parsers for the raw ufcstats text formats.

Every parser returns ``None`` (scalar) for a missing marker, never 0: "not recorded" and
"zero" are different facts. Malformed values raise ``ValueError`` so they are never
silently accepted.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import date, datetime

MISSING_TOKENS = frozenset({"", "--", "---"})

_X_OF_Y = re.compile(r"^(\d+) of (\d+)$")
_PERCENT = re.compile(r"^(\d+)%$")
_MMSS = re.compile(r"^(\d+):([0-5]\d)$")
_COUNT = re.compile(r"^(\d+)(?:\.0)?$")
_ROUND_LABEL = re.compile(r"^Round (\d+)$")
_HEIGHT = re.compile(r"^(\d+)' (\d+)\"$")
_REACH = re.compile(r"^(\d+(?:\.\d+)?)\"$")
_WEIGHT = re.compile(r"^(\d+) lbs\.$")
# "3 Rnd (5-5-5)", "1 Rnd + OT (12-3)", "1 Rnd + 2OT (15-3-3)", "1 Rnd (20)"
_TIME_FORMAT = re.compile(r"^(\d+) Rnd(?: \+ (\d*)OT)? \((\d+(?:-\d+)*)\)$")

CM_PER_INCH = 2.54


def is_missing(value: str) -> bool:
    return value.strip() in MISSING_TOKENS


def _match(pattern: re.Pattern[str], value: str, kind: str) -> re.Match[str] | None:
    value = value.strip()
    if value in MISSING_TOKENS:
        return None
    match = pattern.match(value)
    if match is None:
        raise ValueError(f"Invalid {kind}: {value!r}")
    return match


def parse_x_of_y(value: str) -> tuple[int, int] | None:
    """'11 of 25' -> (11, 25): landed, attempted."""
    m = _match(_X_OF_Y, value, "'X of Y' value")
    return None if m is None else (int(m.group(1)), int(m.group(2)))


def parse_percent(value: str) -> float | None:
    """'44%' -> 0.44. '---' (no attempts) -> None."""
    m = _match(_PERCENT, value, "percentage")
    return None if m is None else int(m.group(1)) / 100


def parse_mmss(value: str) -> int | None:
    """'4:58' -> 298 seconds."""
    m = _match(_MMSS, value, "M:SS time")
    return None if m is None else int(m.group(1)) * 60 + int(m.group(2))


def parse_count(value: str) -> int | None:
    """'0' or '1.0' -> integer count (the source mixes both spellings)."""
    m = _match(_COUNT, value, "count")
    return None if m is None else int(m.group(1))


def parse_round_label(value: str) -> int | None:
    """'Round 2' -> 2."""
    m = _match(_ROUND_LABEL, value, "round label")
    return None if m is None else int(m.group(1))


def parse_height_cm(value: str) -> float | None:
    """5' 11\" -> 180.34 cm."""
    m = _match(_HEIGHT, value, "height")
    return None if m is None else (int(m.group(1)) * 12 + int(m.group(2))) * CM_PER_INCH


def parse_reach_cm(value: str) -> float | None:
    """'72\"' -> 182.88 cm."""
    m = _match(_REACH, value, "reach")
    return None if m is None else float(m.group(1)) * CM_PER_INCH


def parse_weight_lbs(value: str) -> int | None:
    """'155 lbs.' -> 155."""
    m = _match(_WEIGHT, value, "weight")
    return None if m is None else int(m.group(1))


def parse_event_date(value: str) -> date:
    """'November 21, 2026' -> date. Event dates are never missing."""
    return datetime.strptime(value.strip(), "%B %d, %Y").date()


def parse_dob(value: str) -> date | None:
    """'Jul 13, 1978' -> date."""
    value = value.strip()
    if value in MISSING_TOKENS:
        return None
    return datetime.strptime(value, "%b %d, %Y").date()


@dataclass(frozen=True)
class TimeFormat:
    """Scheduled round structure. ``round_seconds`` is None for 'No Time Limit' bouts."""

    scheduled_rounds: int | None
    round_seconds: tuple[int, ...] | None

    @property
    def max_duration_s(self) -> int | None:
        return None if self.round_seconds is None else sum(self.round_seconds)


def parse_time_format(value: str) -> TimeFormat:
    """Parse the TIME FORMAT column.

    Overtime periods count as extra rounds: '1 Rnd + OT (12-3)' -> 2 rounds of (720, 180) s.
    """
    value = value.strip()
    if value == "No Time Limit":
        return TimeFormat(scheduled_rounds=None, round_seconds=None)
    m = _TIME_FORMAT.match(value)
    if m is None:
        raise ValueError(f"Invalid time format: {value!r}")
    regular = int(m.group(1))
    overtime = 0 if m.group(2) is None else int(m.group(2) or 1)
    minutes = tuple(int(x) for x in m.group(3).split("-"))
    if len(minutes) != regular + overtime:
        raise ValueError(f"Round count does not match round lengths: {value!r}")
    return TimeFormat(scheduled_rounds=len(minutes), round_seconds=tuple(60 * x for x in minutes))


def split_bout(value: str) -> tuple[str, str]:
    """'Jiri Prochazka vs. Navajo Stirling' -> ('Jiri Prochazka', 'Navajo Stirling')."""
    parts = value.strip().split(" vs. ")
    if len(parts) != 2 or not all(p.strip() for p in parts):
        raise ValueError(f"Invalid bout string: {value!r}")
    return parts[0].strip(), parts[1].strip()


def url_id(url: str) -> str:
    """'http://ufcstats.com/fighter-details/93fe7332d16c6ad9' -> '93fe7332d16c6ad9'."""
    url = url.strip().rstrip("/")
    ident = url.rsplit("/", 1)[-1]
    if not re.fullmatch(r"[0-9a-f]{16}", ident):
        raise ValueError(f"Invalid ufcstats URL: {url!r}")
    return ident
