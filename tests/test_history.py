"""Hand-computed checks of pre-fight fighter statistics on the mini test league (TEST DATA)."""

from __future__ import annotations

import pandas as pd
import pytest

from tests.fixtures.mini_league import BOUTS, FIGHTERS, raw_tables
from ufc_predictor.config import load_config
from ufc_predictor.data.clean import build_canonical_tables
from ufc_predictor.data.validate import validate_canonical
from ufc_predictor.features.build import side_features
from ufc_predictor.features.history import compute_fighter_features

ALPHA, BRAVO, CHARLIE, DELTA = (
    FIGHTERS[n] for n in ("Alpha One", "Bravo Two", "Charlie Three", "Delta Four")
)


@pytest.fixture(scope="module")
def league():
    return build_canonical_tables(raw_tables())


@pytest.fixture(scope="module")
def config():
    return load_config().features


def features_at(league, config, fighter_id: str, date: str) -> pd.Series:
    q = pd.DataFrame({"fighter_id": [fighter_id], "ref_date": [pd.Timestamp(date)]})
    return compute_fighter_features(
        league.fighter_bouts, league.bouts, league.fighters, q, config
    ).iloc[0]


def test_fixture_passes_validation(league) -> None:
    validate_canonical(league.events, league.bouts, league.fighter_bouts, league.fighters)
    assert league.bouts["is_resolved"].all()


def test_alpha_before_event_3_matches_hand_computation(league, config) -> None:
    """Alpha before 2021-01-01 has fought E1 (KO win, 2:00) and E2 (sub loss, 6:00)."""
    f = features_at(league, config, ALPHA, "2021-01-01")
    assert (f["n_fights"], f["wins"], f["losses"]) == (2, 1, 1)
    assert (f["ko_wins"], f["sub_wins"], f["dec_wins"]) == (1, 0, 0)
    assert f["minutes_fought"] == pytest.approx(8.0)
    assert f["avg_fight_min_raw"] == pytest.approx(4.0)
    assert f["slpm_raw"] == pytest.approx(20 / 8)  # (10 + 6 + 4) landed in 8 minutes
    assert f["sig_acc_raw"] == pytest.approx(20 / 40)
    assert f["sapm_raw"] == pytest.approx(15 / 8)  # opponents landed 5 + 8 + 2
    assert f["sig_def_raw"] == pytest.approx(1 - 15 / 30)
    assert f["td_acc_raw"] == pytest.approx(1 / 3)
    assert f["td_def_raw"] == pytest.approx(1 - 3 / 6)  # Bravo 0 of 3, Charlie 3 of 3
    assert f["streak"] == -1  # W then L
    assert f["recent_win_rate"] == pytest.approx((1 + 0.5) / (2 + 1))
    assert (
        f["days_since_last_fight"] == (pd.Timestamp("2021-01-01") - pd.Timestamp("2020-06-01")).days
    )
    assert f["age"] == pytest.approx(31.0, abs=0.01)
    assert f["is_debut"] == 0


def test_debut_fighter_has_prior_rates_and_no_history(league, config) -> None:
    f = features_at(league, config, DELTA, "2021-01-01")
    assert f["n_fights"] == 0 and f["is_debut"] == 1
    assert pd.isna(f["slpm_raw"]) and pd.isna(f["days_since_last_fight"])
    assert f["win_rate"] == pytest.approx(0.5)  # no decided fights: shrunk value = prior
    assert pd.isna(f["age"])  # DOB unknown stays unknown, never imputed as a real value
    assert f["elo"] == pytest.approx(load_config().features.elo.initial_rating)


def test_shrinkage_moves_rates_toward_league_prior(league, config) -> None:
    f = features_at(league, config, ALPHA, "2021-01-01")
    # League before 2021-01-01: 2 bouts, 4 fighter-bouts, wins 2 / decided 4.
    k = config.shrinkage_k
    assert f["win_rate"] == pytest.approx((1 + k * 0.5) / (2 + k))
    raw, shrunk = f["sig_acc_raw"], f["sig_acc"]
    league_acc = (10 + 5 + 10 + 10) / (20 + 10 + 20 + 20)
    assert min(raw, league_acc) <= shrunk <= max(raw, league_acc)


def test_same_date_bouts_do_not_see_each_other(config) -> None:
    """Tournament night: Alpha fights Delta, then Echo, on the same date (E3)."""
    league = build_canonical_tables(
        raw_tables(
            extra_bouts=[
                (
                    "Test Event 3",
                    "Alpha One",
                    "Echo Five",
                    "W/L",
                    "KO/TKO",
                    "1",
                    "1:00",
                    "f000000000000099",
                )
            ],
            extra_stats=[
                ("Test Event 3", "Alpha One", 1, "2", "7 of 7", "0 of 0", "0:00", "Echo Five"),
                ("Test Event 3", "Echo Five", 1, "0", "0 of 3", "0 of 0", "0:00"),
            ],
        )
    )
    sf = side_features(league.fighter_bouts, league.bouts, league.fighters, config)
    on_e3 = sf.loc[[("f000000000000004", 1), ("f000000000000099", 1)]]  # Alpha is listed first
    # Both same-day bouts see exactly the two earlier fights, not each other.
    assert (on_e3["n_fights"] == 2).all()
    assert on_e3.iloc[0].equals(on_e3.iloc[1])


def test_bout_result_does_not_affect_its_own_features(config) -> None:
    """Flipping the E3 Alpha-Delta result must not change any feature of that bout."""
    flipped_bouts = [(*b[:3], "L/W", *b[4:]) if b[-1] == "f000000000000004" else b for b in BOUTS]
    base = build_canonical_tables(raw_tables())
    flipped = build_canonical_tables(raw_tables(bouts=flipped_bouts))
    a = side_features(base.fighter_bouts, base.bouts, base.fighters, config)
    b = side_features(flipped.fighter_bouts, flipped.bouts, flipped.fighters, config)
    same_bout = [("f000000000000004", 1), ("f000000000000004", 2)]
    pd.testing.assert_frame_equal(a.loc[same_bout], b.loc[same_bout])
    # ...but Alpha's next bout does change: the result enters history afterwards.
    alpha_next = ("f000000000000005", 2)
    assert a.loc[alpha_next, "wins"] == 2 and b.loc[alpha_next, "wins"] == 1
