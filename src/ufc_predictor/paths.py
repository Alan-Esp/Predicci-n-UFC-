"""Canonical project paths, resolved from the repository root."""

from __future__ import annotations

from pathlib import Path

# src/ufc_predictor/paths.py -> repository root is two levels above the package directory.
PROJECT_ROOT = Path(__file__).resolve().parents[2]

CONFIG_DIR = PROJECT_ROOT / "configs"
DEFAULT_CONFIG_PATH = CONFIG_DIR / "default.yaml"

DATA_DIR = PROJECT_ROOT / "data"
RAW_DIR = DATA_DIR / "raw"
INTERIM_DIR = DATA_DIR / "interim"
PROCESSED_DIR = DATA_DIR / "processed"
# Demonstration data is kept physically separate from real data.
SYNTHETIC_DIR = DATA_DIR / "synthetic"

ARTIFACTS_DIR = PROJECT_ROOT / "artifacts"
REPORTS_DIR = PROJECT_ROOT / "reports"
DATA_QUALITY_REPORTS_DIR = REPORTS_DIR / "data_quality"
EVALUATION_REPORTS_DIR = REPORTS_DIR / "evaluation"


def raw_snapshot_dir(snapshot_id: str) -> Path:
    """Return the immutable directory holding one raw data snapshot."""
    if not snapshot_id or any(sep in snapshot_id for sep in ("/", "\\", "..")):
        raise ValueError(f"Invalid snapshot id: {snapshot_id!r}")
    return RAW_DIR / snapshot_id
