"""Typed, validated project configuration loaded from YAML."""

from __future__ import annotations

import itertools
import re
from dataclasses import dataclass
from datetime import date
from pathlib import Path
from typing import Any

import yaml

from ufc_predictor.paths import DEFAULT_CONFIG_PATH

_SHA_PATTERN = re.compile(r"^[0-9a-f]{40}$")


class ConfigError(ValueError):
    """Raised when the configuration file is missing values or internally inconsistent."""


@dataclass(frozen=True)
class DataSourceConfig:
    repo: str
    commit_sha: str | None
    files: tuple[str, ...]


@dataclass(frozen=True)
class SplitConfig:
    """Chronological split bounds (inclusive). ``test_end=None`` means the end of the snapshot."""

    train_start: date
    train_end: date
    validation_start: date
    validation_end: date
    test_start: date
    test_end: date | None


@dataclass(frozen=True)
class EloConfig:
    initial_rating: float
    k_factor: float


@dataclass(frozen=True)
class FeatureConfig:
    shrinkage_k: float
    recent_form_window: int
    elo: EloConfig


@dataclass(frozen=True)
class ModelConfig:
    cv_validation_years: tuple[int, ...]
    logistic_regression: dict[str, list[Any]]
    random_forest: dict[str, list[Any]]


@dataclass(frozen=True)
class CalibrationConfig:
    methods: tuple[str, ...]
    selection_split_date: date


@dataclass(frozen=True)
class EvaluationConfig:
    bootstrap_replicates: int
    ece_bins: int
    leakage_alert_accuracy: float
    leakage_alert_auc: float


@dataclass(frozen=True)
class ProjectConfig:
    random_seed: int
    data_source: DataSourceConfig
    splits: SplitConfig
    features: FeatureConfig
    models: ModelConfig
    calibration: CalibrationConfig
    evaluation: EvaluationConfig


def load_config(path: Path | str = DEFAULT_CONFIG_PATH) -> ProjectConfig:
    """Load and validate the project configuration.

    Raises:
        ConfigError: if a required key is missing or values are inconsistent.
    """
    path = Path(path)
    if not path.is_file():
        raise ConfigError(f"Config file not found: {path}")
    with path.open(encoding="utf-8") as fh:
        raw = yaml.safe_load(fh)
    if not isinstance(raw, dict):
        raise ConfigError(f"Config root must be a mapping: {path}")
    try:
        config = _build(raw)
    except KeyError as exc:
        raise ConfigError(f"Missing config key: {exc}") from exc
    _validate(config)
    return config


def _parse_date(value: Any, key: str) -> date:
    if isinstance(value, date):
        return value
    try:
        return date.fromisoformat(str(value))
    except ValueError as exc:
        raise ConfigError(f"{key} must be an ISO date (YYYY-MM-DD), got {value!r}") from exc


def _build(raw: dict[str, Any]) -> ProjectConfig:
    src, spl, feat, mdl = raw["data_source"], raw["splits"], raw["features"], raw["models"]
    ev = raw["evaluation"]
    return ProjectConfig(
        random_seed=int(raw["random_seed"]),
        data_source=DataSourceConfig(
            repo=str(src["repo"]),
            commit_sha=src["commit_sha"],
            files=tuple(src["files"]),
        ),
        splits=SplitConfig(
            train_start=_parse_date(spl["train_start"], "splits.train_start"),
            train_end=_parse_date(spl["train_end"], "splits.train_end"),
            validation_start=_parse_date(spl["validation_start"], "splits.validation_start"),
            validation_end=_parse_date(spl["validation_end"], "splits.validation_end"),
            test_start=_parse_date(spl["test_start"], "splits.test_start"),
            test_end=(
                None if spl["test_end"] is None else _parse_date(spl["test_end"], "splits.test_end")
            ),
        ),
        features=FeatureConfig(
            shrinkage_k=float(feat["shrinkage_k"]),
            recent_form_window=int(feat["recent_form_window"]),
            elo=EloConfig(
                initial_rating=float(feat["elo"]["initial_rating"]),
                k_factor=float(feat["elo"]["k_factor"]),
            ),
        ),
        models=ModelConfig(
            cv_validation_years=tuple(int(y) for y in mdl["cv_validation_years"]),
            logistic_regression=dict(mdl["logistic_regression"]),
            random_forest=dict(mdl["random_forest"]),
        ),
        calibration=CalibrationConfig(
            methods=tuple(raw["calibration"]["methods"]),
            selection_split_date=_parse_date(
                raw["calibration"]["selection_split_date"], "calibration.selection_split_date"
            ),
        ),
        evaluation=EvaluationConfig(
            bootstrap_replicates=int(ev["bootstrap_replicates"]),
            ece_bins=int(ev["ece_bins"]),
            leakage_alert_accuracy=float(ev["leakage_alert_accuracy"]),
            leakage_alert_auc=float(ev["leakage_alert_auc"]),
        ),
    )


def _validate(config: ProjectConfig) -> None:
    sha = config.data_source.commit_sha
    if sha is not None and not _SHA_PATTERN.match(sha):
        raise ConfigError(f"data_source.commit_sha must be a 40-char hex SHA, got {sha!r}")
    if not config.data_source.files:
        raise ConfigError("data_source.files must not be empty")

    # Splits must be strictly ordered and non-overlapping: train < validation < test.
    s = config.splits
    ordered = [s.train_start, s.train_end, s.validation_start, s.validation_end, s.test_start]
    if s.test_end is not None:
        ordered.append(s.test_end)
    if any(a > b for a, b in itertools.pairwise(ordered)):
        raise ConfigError(f"Split dates are not chronologically ordered: {ordered}")
    if not (s.train_end < s.validation_start and s.validation_end < s.test_start):
        raise ConfigError("Train, validation and test windows must not overlap")

    # CV folds must stay inside the training window so they never see validation/test data.
    years = config.models.cv_validation_years
    if not years or list(years) != sorted(set(years)):
        raise ConfigError("models.cv_validation_years must be non-empty, unique and ascending")
    if years[0] <= s.train_start.year or years[-1] > s.train_end.year:
        raise ConfigError("models.cv_validation_years must lie strictly inside the train window")

    if config.features.shrinkage_k < 0:
        raise ConfigError("features.shrinkage_k must be >= 0")
    if config.features.recent_form_window < 1:
        raise ConfigError("features.recent_form_window must be >= 1")
    if config.features.elo.k_factor <= 0:
        raise ConfigError("features.elo.k_factor must be > 0")

    if not (s.validation_start < config.calibration.selection_split_date <= s.validation_end):
        raise ConfigError("calibration.selection_split_date must lie inside the validation window")

    allowed = {"sigmoid", "isotonic"}
    if not config.calibration.methods or not set(config.calibration.methods) <= allowed:
        raise ConfigError(f"calibration.methods must be a non-empty subset of {sorted(allowed)}")

    ev = config.evaluation
    if ev.bootstrap_replicates < 100 or ev.ece_bins < 2:
        raise ConfigError("evaluation.bootstrap_replicates >= 100 and ece_bins >= 2 required")
