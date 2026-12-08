"""Tests for configuration loading and validation."""

from __future__ import annotations

from datetime import date
from pathlib import Path

import pytest
import yaml

from ufc_predictor.config import ConfigError, load_config
from ufc_predictor.paths import DEFAULT_CONFIG_PATH


def _write_variant(tmp_path: Path, **overrides: dict) -> Path:
    raw = yaml.safe_load(DEFAULT_CONFIG_PATH.read_text(encoding="utf-8"))
    for section, values in overrides.items():
        if isinstance(values, dict):
            raw[section].update(values)
        else:
            raw[section] = values
    path = tmp_path / "config.yaml"
    path.write_text(yaml.safe_dump(raw), encoding="utf-8")
    return path


def test_default_config_loads() -> None:
    config = load_config()
    assert config.splits.train_end < config.splits.validation_start
    assert config.splits.validation_end < config.splits.test_start
    assert config.splits.test_start == date(2024, 1, 1)
    assert set(config.calibration.methods) <= {"sigmoid", "isotonic"}


def test_missing_file_raises(tmp_path: Path) -> None:
    with pytest.raises(ConfigError, match="not found"):
        load_config(tmp_path / "nope.yaml")


def test_overlapping_splits_rejected(tmp_path: Path) -> None:
    path = _write_variant(tmp_path, splits={"validation_start": "2021-06-01"})
    with pytest.raises(ConfigError):
        load_config(path)


def test_cv_years_outside_train_window_rejected(tmp_path: Path) -> None:
    path = _write_variant(tmp_path, models={"cv_validation_years": [2020, 2022]})
    with pytest.raises(ConfigError, match="train window"):
        load_config(path)


def test_invalid_commit_sha_rejected(tmp_path: Path) -> None:
    path = _write_variant(tmp_path, data_source={"commit_sha": "main"})
    with pytest.raises(ConfigError, match="commit_sha"):
        load_config(path)


def test_unknown_calibration_method_rejected(tmp_path: Path) -> None:
    path = _write_variant(tmp_path, calibration={"methods": ["beta"]})
    with pytest.raises(ConfigError, match="calibration"):
        load_config(path)


def test_missing_key_raises_config_error(tmp_path: Path) -> None:
    raw = yaml.safe_load(DEFAULT_CONFIG_PATH.read_text(encoding="utf-8"))
    del raw["evaluation"]
    path = tmp_path / "config.yaml"
    path.write_text(yaml.safe_dump(raw), encoding="utf-8")
    with pytest.raises(ConfigError, match="Missing config key"):
        load_config(path)
