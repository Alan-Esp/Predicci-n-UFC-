"""Identity resolution and cleaning rules (fictional TEST DATA)."""

from __future__ import annotations

import pandas as pd
import pytest

from tests.fixtures.mini_league import FIGHTERS, raw_tables
from ufc_predictor.data.clean import build_canonical_tables, fight_duration_s, parse_weight_class
from ufc_predictor.data.identity import build_identity_index, is_spelling_variant
from ufc_predictor.data.parsing import parse_time_format


@pytest.mark.parametrize(
    ("a", "b", "expected"),
    [
        ("Kai Kamaka III", "Kai Kamaka", True),
        ("Colley Bradford", "ColleyBradford", True),
        ("Waldo Cortes Acosta", "Waldo Cortes-Acosta", True),
        ("Tyrell Fortune", "Regina Malpica", False),
        ("John Mitchell", "Alexander Trujillo", False),
    ],
)
def test_spelling_variants(a: str, b: str, expected: bool) -> None:
    assert is_spelling_variant(a, b) is expected


def _fighter_tables(details_rows, tott_rows):
    u = "http://ufcstats.com/fighter-details/{}"
    details = pd.DataFrame(
        [[first, last, "", u.format(i)] for first, last, i in details_rows],
        columns=["FIRST", "LAST", "NICKNAME", "URL"],
    )
    tott = pd.DataFrame(
        [[n, "--", "--", "--", "", "--", u.format(i)] for n, i in tott_rows],
        columns=["FIGHTER", "HEIGHT", "WEIGHT", "REACH", "STANCE", "DOB", "URL"],
    )
    return details, tott


def test_identity_rules() -> None:
    details, tott = _fighter_tables(
        [
            ("Same", "Name", "1" * 16),
            ("Same", "Name", "2" * 16),
            ("Kai", "Kamaka III", "3" * 16),
            ("Tyrell", "Fortune", "4" * 16),
        ],
        [
            ("Same Name", "1" * 16),
            ("Same Name", "2" * 16),
            ("Kai Kamaka", "3" * 16),
            ("Regina Malpica", "4" * 16),
        ],
    )
    ix = build_identity_index(details, tott)
    assert ix.resolve("Same Name") is None  # ambiguous: never guessed
    assert "Same Name" in ix.ambiguous_names
    assert ix.resolve("Kai Kamaka") == "3" * 16  # accepted spelling variant
    assert ix.resolve("Regina Malpica") is None  # another person's name: rejected
    assert ix.resolve("Tyrell Fortune") == "4" * 16
    assert "4" * 16 not in ix.tott_trusted  # its tott attributes are not used


def test_unresolved_side_is_kept_for_the_other_fighter_but_not_resolved() -> None:
    raw = raw_tables()
    raw["fighter_details"] = raw["fighter_details"][
        raw["fighter_details"]["LAST"] != "Four"
    ].reset_index(drop=True)
    raw["fighter_tott"] = raw["fighter_tott"][raw["fighter_tott"]["FIGHTER"] != "Delta Four"]
    t = build_canonical_tables(raw)
    bout = t.bouts.set_index("bout_id").loc["f000000000000004"]
    assert not bout["is_resolved"] and bout["fighter_1_id"] == FIGHTERS["Alpha One"]
    assert (t.log.to_frame()["reason"] == "unknown fighter name").sum() == 1


def test_weight_class_parsing() -> None:
    assert parse_weight_class("UFC Women's Bantamweight Title Bout") == (
        "Women's Bantamweight",
        True,
        "F",
    )
    assert parse_weight_class("Light Heavyweight Bout") == ("Light Heavyweight", False, "M")
    assert parse_weight_class("Catch Weight Bout")[0] == "Catch Weight"


def test_fight_duration() -> None:
    assert fight_duration_s(2, 60, parse_time_format("3 Rnd (5-5-5)")) == 360
    assert fight_duration_s(2, 30, parse_time_format("1 Rnd + OT (12-3)")) == 750
    assert fight_duration_s(1, 949, parse_time_format("No Time Limit")) == 949


def test_stats_are_summed_per_fighter_per_bout() -> None:
    t = build_canonical_tables(raw_tables())
    fb = t.fighter_bouts.set_index(["bout_id", "side"])
    alpha_e2 = fb.loc[("f000000000000002", 2)]  # Alpha listed second in E2
    assert (alpha_e2["sig_landed"], alpha_e2["sig_att"]) == (10, 20)
    assert (alpha_e2["opp_td_landed"], alpha_e2["opp_td_att"]) == (3, 3)
    assert alpha_e2["result"] == "L"
