"""Proof that pre-fight features never contain information from the same or later fights.

Two complementary checks on the REAL snapshot (skipped if it is not downloaded):
1. Truncation invariance: features of bouts on date t are identical whether computed from the
   full history or from data truncated to dates <= t.
2. Future perturbation: scrambling every result and stat after date t changes no feature of
   any bout on or before t.
Plus the same checks on the hand-made test league, which always run.
"""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from tests.fixtures.mini_league import raw_tables
from ufc_predictor.config import load_config
from ufc_predictor.data.clean import CanonicalTables, build_canonical_tables
from ufc_predictor.data.download import snapshot_id_for
from ufc_predictor.data.raw import load_raw_tables
from ufc_predictor.features.build import side_features
from ufc_predictor.paths import raw_snapshot_dir

CONFIG = load_config()


def _features(t: CanonicalTables, bouts=None, fighter_bouts=None) -> pd.DataFrame:
    return side_features(
        t.fighter_bouts if fighter_bouts is None else fighter_bouts,
        t.bouts if bouts is None else bouts,
        t.fighters,
        CONFIG.features,
    )


def _truncate(t: CanonicalTables, date: pd.Timestamp):
    return t.bouts[t.bouts["event_date"] <= date], t.fighter_bouts[
        t.fighter_bouts["event_date"] <= date
    ]


def _scramble_after(t: CanonicalTables, date: pd.Timestamp, seed: int = 0):
    """Flip every later result and randomize every later stat."""
    rng = np.random.default_rng(seed)
    bouts, fb = t.bouts.copy(), t.fighter_bouts.copy()
    later_b = bouts["event_date"] > date
    wins = later_b & bouts["result_type"].eq("win")
    bouts.loc[wins, "winner_side"] = 3 - bouts.loc[wins, "winner_side"]
    bouts.loc[later_b, "method"] = "SUB"
    bouts.loc[later_b, "duration_s"] = rng.integers(10, 900, later_b.sum())
    later_f = fb["event_date"] > date
    flip = {"W": "L", "L": "W", "D": "D", "NC": "NC"}
    fb.loc[later_f, "result"] = fb.loc[later_f, "result"].map(flip)
    for col in ("sig_landed", "opp_sig_landed", "td_landed", "opp_td_landed", "kd", "sub_att"):
        fb.loc[later_f, col] = 0.0
    return bouts, fb


def _assert_dates_invariant(t: CanonicalTables, dates: list[pd.Timestamp]) -> None:
    full = _features(t)
    side_dates = t.fighter_bouts.set_index(["bout_id", "side"])["event_date"]
    for date in dates:
        on_or_before = full.index[side_dates.reindex(full.index).le(date).to_numpy()]
        on_date = full.index[side_dates.reindex(full.index).eq(date).to_numpy()]
        assert len(on_date) > 0

        tb, tfb = _truncate(t, date)
        truncated = _features(t, tb, tfb)
        pd.testing.assert_frame_equal(
            full.loc[on_date], truncated.loc[on_date], check_exact=False, rtol=1e-12, atol=1e-9
        )

        sb, sfb = _scramble_after(t, date)
        scrambled = _features(t, sb, sfb)
        pd.testing.assert_frame_equal(
            full.loc[on_or_before],
            scrambled.loc[on_or_before],
            check_exact=False,
            rtol=1e-12,
            atol=1e-9,
        )


def test_mini_league_features_ignore_future() -> None:
    t = build_canonical_tables(raw_tables())
    dates = sorted(t.bouts["event_date"].unique())
    _assert_dates_invariant(t, [pd.Timestamp(d) for d in dates])


def test_scrambling_future_does_change_later_features() -> None:
    """Sanity check that the perturbation is strong enough to be detected if it leaked."""
    t = build_canonical_tables(raw_tables())
    first = pd.Timestamp(sorted(t.bouts["event_date"].unique())[0])
    full = _features(t)
    sb, sfb = _scramble_after(t, first)
    assert not full.equals(_features(t, sb, sfb))


@pytest.fixture(scope="module")
def real_tables() -> CanonicalTables:
    path = raw_snapshot_dir(snapshot_id_for(CONFIG.data_source.commit_sha))
    if not (path / "manifest.json").exists():
        pytest.skip("real snapshot not downloaded")
    return build_canonical_tables(load_raw_tables(path, verify=False))


@pytest.mark.slow
def test_real_features_ignore_future(real_tables: CanonicalTables) -> None:
    # Dates spanning every era: tournament era, early Zuffa, each split boundary, recent.
    candidates = [
        "1995-04-07",
        "2005-08-06",
        "2015-07-11",
        "2021-12-18",
        "2022-01-15",
        "2024-01-13",
        "2026-06-14",
    ]
    available = pd.Series(sorted(real_tables.bouts["event_date"].unique()))
    dates = [available[available >= pd.Timestamp(c)].iloc[0] for c in candidates]
    _assert_dates_invariant(real_tables, dates)


@pytest.mark.slow
def test_listing_order_does_not_drive_orientation() -> None:
    """A/B orientation must be independent of the (result-leaking) listing order."""
    from ufc_predictor.data.io import read_table
    from ufc_predictor.features.feature_spec import matchup_feature_names
    from ufc_predictor.paths import PROCESSED_DIR

    path = PROCESSED_DIR / "matchups.parquet"
    if not path.exists():
        pytest.skip("dataset not built")
    m = read_table(path)
    early = m[(m["event_date"] < "2010-01-01") & m["target"].notna()]
    # Before 2010 the first-listed fighter always won; if A followed listing order the
    # target would be constant. With hash orientation it is close to 50%.
    assert 0.4 < early["target"].mean() < 0.6
    assert 0.45 < (m["a_listed_side"] == 1).mean() < 0.55
    assert not any("listed" in c for c in matchup_feature_names())


def test_profile_attribute_missingness_is_never_a_model_input() -> None:
    """Missing reach/DOB in the CURRENT profile reveals short future careers (leak)."""
    from ufc_predictor.features.feature_spec import (
        MISSING_INDICATOR_FEATURES,
        PROFILE_ATTRIBUTES,
        matchup_feature_names,
    )

    assert not set(PROFILE_ATTRIBUTES) & set(MISSING_INDICATOR_FEATURES)
    inputs = set(matchup_feature_names())
    for attr in PROFILE_ATTRIBUTES:
        assert f"d_{attr}_missing" not in inputs


@pytest.mark.slow
def test_no_model_input_has_an_implausibly_strong_association() -> None:
    """Training split only: no single input may predict the winner too well on its own.

    Pre-fight statistics carry modest signal (best ~57%). A single input whose larger value
    wins more than 75% (or less than 25%) of the time points to leakage, as the removed
    missing-reach indicator did (94.8%).
    """
    from ufc_predictor.data.io import read_table
    from ufc_predictor.features.feature_spec import matchup_feature_names
    from ufc_predictor.paths import PROCESSED_DIR

    path = PROCESSED_DIR / "matchups.parquet"
    if not path.exists():
        pytest.skip("dataset not built")
    m = read_table(path)
    train = m[m["is_model_row"] & m["split"].eq("train")]
    for col in matchup_feature_names():
        d = train[col]
        mask = d.notna() & (d.abs() > 1e-9)
        if mask.sum() < 100:
            continue
        higher_won = ((d[mask] > 0) == (train.loc[mask, "target"] == 1)).mean()
        assert 0.25 <= higher_won <= 0.75, f"{col}: larger value won {higher_won:.1%}"
