"""Training protocol. The test window is never touched here.

1. Hyperparameters: expanding-window CV by year *inside the training window* (log loss).
2. Final base model: refit with the best parameters on the whole training window.
3. Calibration method: fit each candidate on validation fights before the selection split date,
   compare on validation fights after it, keep the best (simplest on near-ties), then refit the
   chosen calibrator on the whole validation window.
4. Model selection: calibrated log loss on the later validation part, with a paired bootstrap;
   if the difference is not significant, prefer logistic regression (simpler, exact explanations).
"""

from __future__ import annotations

import logging
from dataclasses import dataclass, field
from datetime import date
from typing import Any

import numpy as np
import pandas as pd
from sklearn.metrics import log_loss
from sklearn.model_selection import ParameterGrid
from sklearn.pipeline import Pipeline

from ufc_predictor.models.calibration import ProbabilityCalibrator
from ufc_predictor.models.metrics import compute_metrics, paired_bootstrap_diff
from ufc_predictor.models.pipelines import MODEL_FACTORIES
from ufc_predictor.models.splits import SplitData, expanding_year_folds
from ufc_predictor.models.symmetric import augment_both_orientations, symmetric_proba

logger = logging.getLogger(__name__)

# Simpler methods win near-ties (log-loss difference below this).
CALIBRATION_TIE_TOLERANCE = 0.001
CALIBRATION_ORDER = ("identity", "sigmoid", "isotonic")


def fit_pipeline(name: str, params: dict[str, Any], data: SplitData, seed: int) -> Pipeline:
    """Fit on both orientations of every fight in ``data``."""
    pipe = MODEL_FACTORIES[name](**params, seed=seed)
    X_aug, y_aug = augment_both_orientations(data.X, data.y)
    pipe.fit(X_aug, y_aug)
    return pipe


def _raw(pipe: Pipeline):
    return lambda Z: pipe.predict_proba(Z)[:, 1]


def tune(
    name: str,
    grid: dict[str, list[Any]],
    train: SplitData,
    cv_years: tuple[int, ...],
    seed: int,
) -> tuple[dict[str, Any], pd.DataFrame]:
    """Grid search scored by mean log loss over expanding yearly folds within training data."""
    candidates = list(ParameterGrid(grid))
    rows = []
    for params in candidates:
        losses, per_fold = [], {}
        for year, fit, evaluate in expanding_year_folds(train, cv_years):
            pipe = fit_pipeline(name, params, fit, seed)
            p = symmetric_proba(_raw(pipe), evaluate.X)
            loss = log_loss(evaluate.y, p, labels=[0, 1])
            losses.append(loss)
            per_fold[f"log_loss_{year}"] = float(loss)
            per_fold[f"accuracy_{year}"] = float(((p >= 0.5) == (evaluate.y == 1)).mean())
            per_fold[f"n_{year}"] = len(evaluate)
        rows.append(
            {
                "params": str(params),
                "cv_log_loss": float(np.mean(losses)),
                "cv_log_loss_std": float(np.std(losses)),
                **per_fold,
            }
        )
        logger.info("%s %s -> CV log loss %.4f", name, params, rows[-1]["cv_log_loss"])
    best = candidates[int(np.argmin([r["cv_log_loss"] for r in rows]))]
    table = pd.DataFrame(rows).sort_values("cv_log_loss", ignore_index=True)
    return best, table


@dataclass
class CalibrationChoice:
    method: str
    calibrator: ProbabilityCalibrator  # refitted on the whole validation window
    table: pd.DataFrame  # holdout comparison of every method
    holdout_proba: np.ndarray  # P(A) on the holdout part, calibrator fitted on the early part
    holdout: SplitData = field(repr=False)


def choose_calibration(
    pipe: Pipeline,
    validation: SplitData,
    split_date: date,
    methods: tuple[str, ...],
) -> CalibrationChoice:
    early_mask = validation.dates < pd.Timestamp(split_date)
    early, late = validation.subset(early_mask), validation.subset(~early_mask)
    raw = _raw(pipe)
    rows, probas = [], {}
    for method in ("identity", *methods):
        cal = ProbabilityCalibrator(method).fit(raw(early.X), early.y)
        p = symmetric_proba(lambda Z, c=cal: c.transform(raw(Z)), late.X)
        probas[method] = p
        rows.append({"method": method, **compute_metrics(late.y, p)})
    table = pd.DataFrame(rows)
    best_loss = table["log_loss"].min()
    near = table[table["log_loss"] <= best_loss + CALIBRATION_TIE_TOLERANCE]["method"]
    chosen = min(near, key=CALIBRATION_ORDER.index)
    final = ProbabilityCalibrator(chosen).fit(raw(validation.X), validation.y)
    return CalibrationChoice(chosen, final, table, probas[chosen], late)


@dataclass
class CandidateResult:
    name: str
    params: dict[str, Any]
    cv_table: pd.DataFrame
    pipeline: Pipeline
    calibration: CalibrationChoice


def train_candidate(
    name: str,
    grid: dict[str, list[Any]],
    train: SplitData,
    validation: SplitData,
    cv_years: tuple[int, ...],
    calibration_split: date,
    calibration_methods: tuple[str, ...],
    seed: int,
) -> CandidateResult:
    params, cv_table = tune(name, grid, train, cv_years, seed)
    logger.info("%s best params: %s", name, params)
    pipe = fit_pipeline(name, params, train, seed)
    calib = choose_calibration(pipe, validation, calibration_split, calibration_methods)
    logger.info("%s calibration: %s", name, calib.method)
    return CandidateResult(name, params, cv_table, pipe, calib)


def select_model(
    candidates: dict[str, CandidateResult], n_replicates: int, seed: int
) -> tuple[str, dict[str, Any]]:
    """Pick the best calibrated holdout log loss; prefer LR unless RF is significantly better."""
    lr, rf = candidates["logistic_regression"], candidates["random_forest"]
    y = lr.calibration.holdout.y
    diff, lo, hi = paired_bootstrap_diff(
        y, rf.calibration.holdout_proba, lr.calibration.holdout_proba, n_replicates, seed
    )
    rf_better = hi < 0  # whole CI below zero: RF has significantly lower log loss
    chosen = "random_forest" if rf_better else "logistic_regression"
    reason = (
        "Random Forest has a significantly lower calibrated log loss on the validation holdout."
        if rf_better
        else "Random Forest is not significantly better than Logistic Regression on the "
        "validation holdout (95% CI of the log-loss difference includes 0 or favors LR), so the "
        "simpler, fully explainable Logistic Regression is selected."
    )
    return chosen, {
        "rf_minus_lr_log_loss": diff,
        "ci95": [lo, hi],
        "chosen": chosen,
        "reason": reason,
    }
