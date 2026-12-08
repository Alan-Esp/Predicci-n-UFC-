"""Build the leak-free feature tables from canonical tables.

- ``side_features``: features of each fighter in each bout, as of the bout date.
- ``build_fighter_snapshot``: features of every fighter as of the day after the last event
  (what the app uses for a hypothetical next fight).
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from ufc_predictor.config import FeatureConfig
from ufc_predictor.features.feature_spec import FIGHTER_FEATURES, model_fighter_features
from ufc_predictor.features.history import compute_fighter_features


class FeatureValidationError(ValueError):
    """Raised when computed features contain invalid values."""


def side_features(
    fighter_bouts: pd.DataFrame,
    bouts: pd.DataFrame,
    fighters: pd.DataFrame,
    config: FeatureConfig,
) -> pd.DataFrame:
    """Features for every resolved (bout, side), indexed by (bout_id, side)."""
    rows = fighter_bouts[fighter_bouts["fighter_id"].notna()]
    queries = pd.DataFrame(
        {
            "fighter_id": rows["fighter_id"].astype(str).to_numpy(),
            "ref_date": rows["event_date"].to_numpy(),
        },
        index=pd.MultiIndex.from_arrays([rows["bout_id"], rows["side"]], names=["bout_id", "side"]),
    )
    return compute_fighter_features(fighter_bouts, bouts, fighters, queries, config)


def build_fighter_snapshot(
    fighter_bouts: pd.DataFrame,
    bouts: pd.DataFrame,
    fighters: pd.DataFrame,
    config: FeatureConfig,
) -> pd.DataFrame:
    """Current features for every fighter with at least one resolved UFC bout."""
    as_of = bouts["event_date"].max() + pd.Timedelta(days=1)
    fb = fighter_bouts[fighter_bouts["fighter_id"].notna()].copy()
    fb["fighter_id"] = fb["fighter_id"].astype(str)
    ids = sorted(fb["fighter_id"].unique())
    queries = pd.DataFrame({"fighter_id": ids, "ref_date": as_of})
    feats = compute_fighter_features(fighter_bouts, bouts, fighters, queries, config)

    last = fb.merge(bouts[["bout_id", "weight_class", "gender"]], on="bout_id")
    last = last.sort_values(["event_date", "bout_id"]).groupby("fighter_id").last()
    info = fighters.set_index("fighter_id")
    snap = pd.DataFrame(
        {
            "fighter_id": ids,
            "name": [info.loc[i, "name"] for i in ids],
            "nickname": [info.loc[i, "nickname"] for i in ids],
            "last_weight_class": last.loc[ids, "weight_class"].to_numpy(),
            # Display only (not a model input); None when the profile has no stance.
            "stance": [
                info.loc[i, "stance"] if pd.notna(info.loc[i, "stance"]) else None for i in ids
            ],
            "gender": last.loc[ids, "gender"].to_numpy(),
            "as_of_date": as_of,
        }
    )
    return pd.concat([snap, feats.reset_index(drop=True)], axis=1)


# Valid ranges for model features (inclusive). Accuracy-type features are probabilities.
_UNIT_INTERVAL = {
    "win_rate",
    "recent_win_rate",
    "ko_win_rate",
    "sub_win_rate",
    "ko_loss_rate",
    "sig_acc",
    "sig_def",
    "td_acc",
    "td_def",
    "ctrl_share",
    "is_debut",
    "is_southpaw",
    "is_switch",
}
_NON_NEGATIVE = {
    "n_fights",
    "minutes_fought",
    "title_fights",
    "slpm",
    "sapm",
    "kd_per15",
    "td_per15",
    "sub_att_per15",
    "avg_fight_min",
    "days_since_last_fight",
}
# Features allowed to be missing (unknown attribute or no previous fight).
_MAY_BE_MISSING = {"age", "height_cm", "reach_cm", "days_since_last_fight"}


def validate_fighter_features(
    feats: pd.DataFrame, *, allow_missing_rates: bool = False, max_age: float = 65.0
) -> None:
    """Check value ranges, infinities and unexpected missing values.

    Args:
        allow_missing_rates: rates are NaN only before any league history exists (the very
            first event date); pass True for tables that include that date.
        max_age: upper bound for age. Age at a fight date must be plausible for an active
            fighter; the current-day snapshot also contains long-retired fighters.
    """
    names = model_fighter_features()
    values = feats[names].astype(float)
    if np.isinf(values.to_numpy()).any():
        raise FeatureValidationError("infinite feature value")
    for col in names:
        s = values[col].dropna()
        if col in _UNIT_INTERVAL and not s.between(0, 1).all():
            raise FeatureValidationError(f"{col} outside [0, 1]")
        if col in _NON_NEGATIVE and (s < 0).any():
            raise FeatureValidationError(f"{col} negative")
        if col not in _MAY_BE_MISSING and not allow_missing_rates and values[col].isna().any():
            raise FeatureValidationError(f"{col} has unexpected missing values")
    age = values["age"].dropna()
    if not age.between(16, max_age).all():
        raise FeatureValidationError(f"age outside 16-{max_age:g} years")
    known = {f.name for f in FIGHTER_FEATURES}
    if set(names) - known:
        raise FeatureValidationError("feature list out of sync with FEATURE_SPEC")
