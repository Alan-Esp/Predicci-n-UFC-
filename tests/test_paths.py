"""Tests for project path helpers."""

from __future__ import annotations

import pytest

from ufc_predictor.paths import PROJECT_ROOT, RAW_DIR, raw_snapshot_dir


def test_project_root_contains_markers() -> None:
    assert (PROJECT_ROOT / "pyproject.toml").is_file()
    assert (PROJECT_ROOT / "PROJECT_SPEC.md").is_file()


def test_raw_snapshot_dir_is_under_raw() -> None:
    assert raw_snapshot_dir("abc123").parent == RAW_DIR


@pytest.mark.parametrize("bad", ["", "../x", "a/b", "a\\b"])
def test_raw_snapshot_dir_rejects_path_traversal(bad: str) -> None:
    with pytest.raises(ValueError):
        raw_snapshot_dir(bad)
