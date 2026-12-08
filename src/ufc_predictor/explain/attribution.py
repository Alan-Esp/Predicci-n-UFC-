"""Attribution of ONE prediction to its input factors (local explanation).

Two methods, chosen by the model type:

- ``linear`` (exact, used for the selected Logistic Regression): the model's log-odds for
  "A wins" is a sum over inputs, ``logit = sum_j coef_j * z_j``, where ``z`` is the input after
  the fitted imputation, clipping and scaling. Each term is that input's contribution; the terms
  add up exactly to the model's logit (no intercept). Calibration, if any, is a monotone map
  applied afterwards, so it never changes which side a factor favors.
- ``neutralize`` (approximate, any model): for each factor group, set its A - B differences to
  0 ("as if both fighters were equal on this factor") and measure how much the log-odds change.
  Contributions do not add up exactly and correlated groups share credit.

Global importance (what the model looks at *in general*) is a different question and lives in
``global_importance``; it must not be presented as the reason for a specific prediction.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd
from sklearn.linear_model import LogisticRegression

from ufc_predictor.features.feature_spec import feature_by_name
from ufc_predictor.models.bundle import FightOutcomeModel

# The only missing indicator is the debut flag: days since last fight is missing exactly when a
# fighter has no previous UFC fight.
_INDICATOR_FEATURE = {"d_days_since_last_fight_missing": "is_debut"}


def input_to_feature(input_name: str) -> str:
    """Model input name (d_<feature>[_missing]) -> fighter feature it describes."""
    if input_name in _INDICATOR_FEATURE:
        return _INDICATOR_FEATURE[input_name]
    return input_name.removeprefix("d_")


def input_group(input_name: str) -> str:
    return feature_by_name(input_to_feature(input_name)).group


def _logit(p: np.ndarray | float) -> np.ndarray:
    p = np.clip(p, 1e-12, 1 - 1e-12)
    return np.log(p / (1 - p))


@dataclass(frozen=True)
class FeatureContribution:
    input_name: str
    feature: str
    label: str
    group: str
    contribution: float  # log-odds toward fighter A (negative = toward B)
    a_value: float | None
    b_value: float | None


@dataclass(frozen=True)
class GroupContribution:
    group: str
    contribution: float  # log-odds toward fighter A (negative = toward B)
    features: tuple[FeatureContribution, ...]

    @property
    def favors(self) -> str:
        return "A" if self.contribution > 0 else "B"


@dataclass(frozen=True)
class Attribution:
    method: str  # "linear" (exact) or "neutralize" (approximate)
    total_logit: float  # model log-odds that A wins (before calibration for "linear")
    groups: tuple[GroupContribution, ...]  # sorted by |contribution|, largest first


def is_linear_without_intercept(model: FightOutcomeModel) -> bool:
    est = model.pipeline.steps[-1][1]
    return isinstance(est, LogisticRegression) and not est.fit_intercept


def linear_contributions(model: FightOutcomeModel, X: pd.DataFrame) -> pd.Series:
    """Exact per-input log-odds contributions for a single matchup row."""
    if len(X) != 1:
        raise ValueError("explain one matchup at a time")
    z = model.pipeline[:-1].transform(X[model.feature_names])
    coef = model.pipeline.steps[-1][1].coef_[0]
    return pd.Series(coef * np.asarray(z)[0], index=model.feature_names)


def neutralization_contributions(model: FightOutcomeModel, X: pd.DataFrame) -> pd.Series:
    """Per-group log-odds change when the group's differences are set to 0 (equal fighters)."""
    base = float(_logit(model.predict_proba_a(X))[0])
    out = {}
    groups = pd.Series({n: input_group(n) for n in model.feature_names})
    for group, names in groups.groupby(groups).groups.items():
        neutral = X.copy()
        neutral[list(names)] = 0.0
        out[group] = base - float(_logit(model.predict_proba_a(neutral))[0])
    return pd.Series(out)


def explain_prediction(model: FightOutcomeModel, matchup: pd.DataFrame) -> Attribution:
    """Local explanation of one matchup row (needs d_*, a_* and b_* columns)."""
    row = matchup.iloc[0]

    def values(name: str) -> tuple[float | None, float | None]:
        feat = input_to_feature(name)
        a, b = row.get(f"a_{feat}"), row.get(f"b_{feat}")
        return (None if pd.isna(a) else float(a)), (None if pd.isna(b) else float(b))

    def feature_contrib(name: str, value: float) -> FeatureContribution:
        feat = input_to_feature(name)
        a, b = values(name)
        return FeatureContribution(
            name, feat, feature_by_name(feat).label, input_group(name), float(value), a, b
        )

    if is_linear_without_intercept(model):
        per_input = linear_contributions(model, matchup)
        method, total = "linear", float(per_input.sum())
        by_group: dict[str, list[FeatureContribution]] = {}
        for name, value in per_input.items():
            fc = feature_contrib(name, value)
            by_group.setdefault(fc.group, []).append(fc)
        groups = [
            GroupContribution(
                g,
                float(sum(f.contribution for f in fs)),
                tuple(sorted(fs, key=lambda f: -abs(f.contribution))),
            )
            for g, fs in by_group.items()
        ]
    else:
        per_group = neutralization_contributions(model, matchup)
        method = "neutralize"
        total = float(_logit(model.predict_proba_a(matchup))[0])
        groups = []
        for g, value in per_group.items():
            # Per-feature evidence for display only (no per-feature attribution claimed).
            fs = tuple(feature_contrib(n, 0.0) for n in model.feature_names if input_group(n) == g)
            groups.append(GroupContribution(str(g), float(value), fs))
    groups.sort(key=lambda gc: -abs(gc.contribution))
    return Attribution(method, total, tuple(groups))


def global_importance(model: FightOutcomeModel) -> pd.DataFrame:
    """What the model relies on IN GENERAL (not for a specific fight).

    For the linear model: sum of |standardized coefficient| per factor group, as a share.
    """
    if not is_linear_without_intercept(model):
        raise NotImplementedError("global importance is implemented for the linear model")
    coef = pd.Series(model.pipeline.steps[-1][1].coef_[0], index=model.feature_names)
    groups = coef.abs().groupby(coef.index.map(input_group)).sum()
    share = (groups / groups.sum()).sort_values(ascending=False)
    return pd.DataFrame({"group": share.index, "share": share.to_numpy()})
