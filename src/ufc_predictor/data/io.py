"""Read/write derived tables as Parquet with a provenance sidecar (``<name>.meta.json``)."""

from __future__ import annotations

import json
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import pandas as pd

import ufc_predictor


class ProvenanceError(ValueError):
    """Raised when a table's metadata is missing or inconsistent with what the caller expects."""


def meta_path(path: Path) -> Path:
    return path.with_suffix(".meta.json")


def write_table(
    df: pd.DataFrame,
    path: Path,
    *,
    snapshot_id: str,
    is_synthetic: bool,
    extra: dict[str, Any] | None = None,
) -> None:
    """Write ``df`` to Parquet plus a metadata sidecar recording its provenance."""
    path.parent.mkdir(parents=True, exist_ok=True)
    df.to_parquet(path, index=False)
    meta = {
        "snapshot_id": snapshot_id,
        "is_synthetic": is_synthetic,
        "rows": len(df),
        "columns": list(df.columns),
        "created_at_utc": datetime.now(UTC).isoformat(timespec="seconds"),
        "package_version": ufc_predictor.__version__,
        "pandas_version": pd.__version__,
        **(extra or {}),
    }
    meta_path(path).write_text(json.dumps(meta, indent=2, default=str), encoding="utf-8")


def read_meta(path: Path) -> dict[str, Any]:
    mp = meta_path(path)
    if not mp.is_file():
        raise ProvenanceError(f"Missing provenance metadata for {path}")
    return json.loads(mp.read_text(encoding="utf-8"))


def read_table(
    path: Path, *, expect_synthetic: bool = False, snapshot_id: str | None = None
) -> pd.DataFrame:
    """Read a table, refusing it if its provenance does not match expectations.

    Real and synthetic data must never be mixed, so callers state which one they expect.
    """
    meta = read_meta(path)
    if meta.get("is_synthetic") is not expect_synthetic:
        raise ProvenanceError(
            f"{path}: is_synthetic={meta.get('is_synthetic')} but caller expects {expect_synthetic}"
        )
    if snapshot_id is not None and meta.get("snapshot_id") != snapshot_id:
        raise ProvenanceError(
            f"{path}: snapshot {meta.get('snapshot_id')} does not match expected {snapshot_id}"
        )
    return pd.read_parquet(path)
