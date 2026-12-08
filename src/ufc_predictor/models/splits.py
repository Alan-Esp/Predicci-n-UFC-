"""Chronological data splits. Nothing here ever shuffles across time."""

from __future__ import annotations

import itertools
from collections.abc import Iterator
from dataclasses import dataclass

import numpy as np
import pandas as pd

from ufc_predictor.features.feature_spec import matchup_feature_names


@dataclass(frozen=True)
class SplitData:
    """Model inputs, target and dates for one chronological window (one row per fight)."""

    X: pd.DataFrame
    y: np.ndarray
    dates: pd.Series
    bout_ids: pd.Series

    def __len__(self) -> int:
        return len(self.y)

    def subset(self, mask: np.ndarray | pd.Series) -> SplitData:
        m = np.asarray(mask, dtype=bool)
        return SplitData(self.X[m], self.y[m], self.dates[m], self.bout_ids[m])


def model_rows(matchups: pd.DataFrame, split: str) -> SplitData:
    """Decided fights of one split, ordered by date."""
    rows = matchups[matchups["is_model_row"] & matchups["split"].eq(split)]
    rows = rows.sort_values(["event_date", "bout_id"])
    return SplitData(
        X=rows[matchup_feature_names()].reset_index(drop=True),
        y=rows["target"].to_numpy(dtype=int),
        dates=rows["event_date"].reset_index(drop=True),
        bout_ids=rows["bout_id"].reset_index(drop=True),
    )


def expanding_year_folds(
    train: SplitData, validation_years: tuple[int, ...]
) -> Iterator[tuple[int, SplitData, SplitData]]:
    """Expanding-window folds inside the training window.

    For each year Y: fit on training fights before Jan 1 of Y, evaluate on fights in Y.
    """
    years = train.dates.dt.year.to_numpy()
    for year in validation_years:
        fit, evaluate = years < year, years == year
        if not fit.any() or not evaluate.any():
            raise ValueError(f"empty fold for year {year}")
        yield year, train.subset(fit), train.subset(evaluate)


def assert_chronological(*splits: SplitData) -> None:
    """Each split must end strictly before the next one starts, with no shared fights."""
    for earlier, later in itertools.pairwise(splits):
        if not earlier.dates.max() < later.dates.min():
            raise ValueError("splits overlap in time")
        if set(earlier.bout_ids) & set(later.bout_ids):
            raise ValueError("a fight appears in two splits")
