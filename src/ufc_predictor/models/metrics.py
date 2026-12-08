"""Evaluation metrics for probabilistic binary predictions (target: 1 = fighter A won)."""

from __future__ import annotations

import numpy as np
import pandas as pd
from sklearn.metrics import (
    accuracy_score,
    brier_score_loss,
    confusion_matrix,
    f1_score,
    log_loss,
    precision_score,
    recall_score,
    roc_auc_score,
)

METRIC_NAMES = ("log_loss", "brier", "roc_auc", "accuracy", "precision", "recall", "f1", "ece")
LOWER_IS_BETTER = {"log_loss", "brier", "ece"}


def expected_calibration_error(y: np.ndarray, p: np.ndarray, n_bins: int = 10) -> float:
    """ECE with equal-frequency bins: weighted mean |observed win rate - mean predicted|."""
    order = np.argsort(p, kind="stable")
    bins = np.array_split(order, n_bins)
    total = len(p)
    return float(sum(len(b) / total * abs(y[b].mean() - p[b].mean()) for b in bins if len(b)))


def reliability_table(y: np.ndarray, p: np.ndarray, n_bins: int = 10) -> pd.DataFrame:
    """Mean predicted vs observed frequency per equal-frequency bin."""
    order = np.argsort(p, kind="stable")
    rows = [
        {"mean_predicted": p[b].mean(), "observed": y[b].mean(), "n": len(b)}
        for b in np.array_split(order, n_bins)
        if len(b)
    ]
    return pd.DataFrame(rows)


def compute_metrics(y: np.ndarray, p: np.ndarray, n_bins: int = 10) -> dict[str, float]:
    """All report metrics. Class predictions use the natural 0.5 threshold."""
    y = np.asarray(y, dtype=int)
    p = np.clip(np.asarray(p, dtype=float), 1e-15, 1 - 1e-15)
    pred = (p >= 0.5).astype(int)
    return {
        "log_loss": float(log_loss(y, p, labels=[0, 1])),
        "brier": float(brier_score_loss(y, p)),
        "roc_auc": float(roc_auc_score(y, p)),
        "accuracy": float(accuracy_score(y, pred)),
        "precision": float(precision_score(y, pred, zero_division=0)),
        "recall": float(recall_score(y, pred, zero_division=0)),
        "f1": float(f1_score(y, pred, zero_division=0)),
        "ece": expected_calibration_error(y, p, n_bins),
        "n": len(y),
    }


def bootstrap_ci(
    y: np.ndarray,
    p: np.ndarray,
    n_replicates: int,
    seed: int,
    n_bins: int = 10,
    alpha: float = 0.05,
) -> dict[str, tuple[float, float]]:
    """Percentile bootstrap confidence intervals, resampling fights with replacement."""
    rng = np.random.default_rng(seed)
    n = len(y)
    draws: dict[str, list[float]] = {m: [] for m in METRIC_NAMES}
    for _ in range(n_replicates):
        idx = rng.integers(0, n, n)
        if y[idx].min() == y[idx].max():
            continue  # AUC undefined for a single-class resample
        m = compute_metrics(y[idx], p[idx], n_bins)
        for name in METRIC_NAMES:
            draws[name].append(m[name])
    return {
        name: (float(np.quantile(v, alpha / 2)), float(np.quantile(v, 1 - alpha / 2)))
        for name, v in draws.items()
    }


def paired_bootstrap_diff(
    y: np.ndarray,
    p_a: np.ndarray,
    p_b: np.ndarray,
    n_replicates: int,
    seed: int,
) -> tuple[float, float, float]:
    """Log-loss difference (a - b) with a 95% paired bootstrap CI over the same resamples."""
    rng = np.random.default_rng(seed)
    n = len(y)
    pa, pb = np.clip(p_a, 1e-15, 1 - 1e-15), np.clip(p_b, 1e-15, 1 - 1e-15)
    la = -(y * np.log(pa) + (1 - y) * np.log(1 - pa))
    lb = -(y * np.log(pb) + (1 - y) * np.log(1 - pb))
    diffs = [
        float((la[i] - lb[i]).mean()) for i in (rng.integers(0, n, n) for _ in range(n_replicates))
    ]
    return (
        float((la - lb).mean()),
        float(np.quantile(diffs, 0.025)),
        float(np.quantile(diffs, 0.975)),
    )


def confusion(y: np.ndarray, p: np.ndarray) -> np.ndarray:
    """2x2 confusion matrix [[TN, FP], [FN, TP]] at threshold 0.5."""
    return confusion_matrix(
        np.asarray(y, dtype=int), (np.asarray(p) >= 0.5).astype(int), labels=[0, 1]
    )
