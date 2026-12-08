"""Matchup rows: fighter A vs fighter B with antisymmetric difference features.

The raw listing order leaks the result (the first-listed fighter won 100% of decided bouts
before 2010), so A/B are assigned by a stable hash of the bout id, independent of listing order
and result. Every model input is ``A - B``, so swapping A and B negates the inputs and maps the
target y -> 1 - y (``swap_orientation``).
"""

from __future__ import annotations

import hashlib

import numpy as np
import pandas as pd

from ufc_predictor.config import SplitConfig
from ufc_predictor.features.feature_spec import (
    MISSING_INDICATOR_FEATURES,
    model_fighter_features,
)

SPLITS = ("history", "train", "validation", "test")


def orientation_a_is_side_1(bout_id: str, seed: int) -> bool:
    """Deterministic coin flip per bout, unrelated to listing order or result."""
    digest = hashlib.sha256(f"{seed}:{bout_id}".encode()).digest()
    return digest[0] % 2 == 0


def assign_split(dates: pd.Series, splits: SplitConfig) -> pd.Series:
    """Label each date as history / train / validation / test (inclusive bounds)."""
    d = dates.dt.normalize()
    ts = pd.Timestamp
    test_end = ts(splits.test_end) if splits.test_end else d.max()
    label = np.select(
        [
            d < ts(splits.train_start),
            d <= ts(splits.train_end),
            d.between(ts(splits.validation_start), ts(splits.validation_end)),
            d.between(ts(splits.test_start), test_end),
        ],
        ["history", "train", "validation", "test"],
        default="excluded",
    )
    return pd.Series(label, index=dates.index, name="split")


def add_difference_features(df: pd.DataFrame) -> pd.DataFrame:
    """Add d_<f> = a_<f> - b_<f> and d_<f>_missing = isna(a) - isna(b)."""
    diffs = {f"d_{f}": df[f"a_{f}"] - df[f"b_{f}"] for f in model_fighter_features()}
    for f in MISSING_INDICATOR_FEATURES:
        diffs[f"d_{f}_missing"] = df[f"a_{f}"].isna().astype(float) - df[f"b_{f}"].isna().astype(
            float
        )
    return pd.concat([df, pd.DataFrame(diffs, index=df.index)], axis=1)


def build_matchups(
    bouts: pd.DataFrame,
    side_features: pd.DataFrame,
    splits: SplitConfig,
    seed: int,
) -> pd.DataFrame:
    """One row per bout with both fighters resolved.

    Args:
        bouts: canonical bouts.
        side_features: features indexed by (bout_id, side) for side in {1, 2}, computed as of
            the bout date (strictly prior fights only).
    """
    resolved = bouts[bouts["is_resolved"]].copy()
    a_is_1 = resolved["bout_id"].map(lambda b: orientation_a_is_side_1(b, seed))
    a_side = np.where(a_is_1, 1, 2)
    b_side = 3 - a_side

    base = pd.DataFrame(
        {
            "bout_id": resolved["bout_id"].to_numpy(),
            "event_date": resolved["event_date"].to_numpy(),
            "weight_class": resolved["weight_class"].to_numpy(),
            "gender": resolved["gender"].to_numpy(),
            "is_title_bout": resolved["is_title_bout"].to_numpy(),
            "scheduled_rounds": resolved["scheduled_rounds"].to_numpy(),
            "result_type": resolved["result_type"].to_numpy(),
            "method": resolved["method"].to_numpy(),
            "a_listed_side": a_side,
        }
    )
    for prefix, side in (("a", a_side), ("b", b_side)):
        ids = np.where(side == 1, resolved["fighter_1_id"], resolved["fighter_2_id"])
        names = np.where(side == 1, resolved["fighter_1_name"], resolved["fighter_2_name"])
        base[f"fighter_{prefix}_id"] = ids
        base[f"fighter_{prefix}_name"] = names
        feats = side_features.reindex(pd.MultiIndex.from_arrays([base["bout_id"], side]))
        feats.columns = [f"{prefix}_{c}" for c in feats.columns]
        base = pd.concat([base, feats.reset_index(drop=True)], axis=1)

    winner = resolved["winner_side"].to_numpy()
    base["target"] = np.where(
        resolved["result_type"].eq("win").to_numpy(), (winner == a_side).astype(float), np.nan
    )
    base["split"] = assign_split(base["event_date"], splits)
    base["is_model_row"] = base["result_type"].eq("win") & base["split"].isin(
        ["train", "validation", "test"]
    )
    out = add_difference_features(base)
    return out.sort_values(["event_date", "bout_id"], ignore_index=True)


def swap_orientation(df: pd.DataFrame) -> pd.DataFrame:
    """Return the same matchups seen from the other corner: A<->B, d -> -d, y -> 1-y."""
    out = df.copy()
    a_cols = [c for c in df.columns if c.startswith("a_")]
    for a_col in a_cols:
        b_col = "b_" + a_col[2:]
        if b_col in df.columns:
            out[a_col], out[b_col] = df[b_col].to_numpy(), df[a_col].to_numpy()
    for x in ("id", "name"):
        out[f"fighter_a_{x}"], out[f"fighter_b_{x}"] = df[f"fighter_b_{x}"], df[f"fighter_a_{x}"]
    d_cols = [c for c in df.columns if c.startswith("d_")]
    out[d_cols] = -df[d_cols]
    out["target"] = 1 - df["target"]
    if "a_listed_side" in df.columns:
        out["a_listed_side"] = 3 - df["a_listed_side"]
    return out
