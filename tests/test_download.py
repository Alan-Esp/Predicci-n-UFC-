"""Tests for snapshot download, manifest and immutability, using a fake fetcher (no network)."""

from __future__ import annotations

import json
import os
import stat
from pathlib import Path

import pytest

from ufc_predictor.config import DataSourceConfig
from ufc_predictor.data.download import (
    MANIFEST_NAME,
    SnapshotIntegrityError,
    build_raw_url,
    count_csv_rows,
    download_snapshot,
    verify_snapshot,
)

SHA = "a" * 40
# Test fixture content (not real UFC data). Includes a quoted field with an embedded newline.
FILES = {
    "one.csv": b'A,B\n1,"x"\n2,"multi\nline"\n',
    "two.csv": b"C\nfoo\n",
}


def _source() -> DataSourceConfig:
    return DataSourceConfig(repo="owner/repo", commit_sha=SHA, files=tuple(FILES))


def _fake_fetch(calls: list[str]):
    def fetch(url: str) -> bytes:
        calls.append(url)
        return FILES[url.rsplit("/", 1)[-1]]

    return fetch


def _make_writable(directory: Path) -> None:
    for path in directory.iterdir():
        os.chmod(path, stat.S_IWRITE | stat.S_IREAD)


def test_download_writes_files_and_manifest(tmp_path: Path) -> None:
    calls: list[str] = []
    out = download_snapshot(_source(), tmp_path / "snap", fetch=_fake_fetch(calls))
    manifest = json.loads((out / MANIFEST_NAME).read_text(encoding="utf-8"))
    assert manifest["commit_sha"] == SHA
    assert manifest["is_synthetic"] is False
    assert {f["filename"] for f in manifest["files"]} == set(FILES)
    rows = {f["filename"]: f["n_rows"] for f in manifest["files"]}
    assert rows == {"one.csv": 2, "two.csv": 1}  # quoted newline is one row
    assert calls == [build_raw_url("owner/repo", SHA, name) for name in FILES]
    assert all(SHA in url for url in calls)
    _make_writable(out)


def test_rerun_verifies_instead_of_downloading(tmp_path: Path) -> None:
    out = download_snapshot(_source(), tmp_path / "snap", fetch=_fake_fetch([]))
    calls: list[str] = []
    download_snapshot(_source(), out, fetch=_fake_fetch(calls))
    assert calls == []
    _make_writable(out)


def test_raw_files_are_read_only(tmp_path: Path) -> None:
    out = download_snapshot(_source(), tmp_path / "snap", fetch=_fake_fetch([]))
    assert not os.access(out / "one.csv", os.W_OK)
    _make_writable(out)


def test_tampered_file_fails_verification(tmp_path: Path) -> None:
    out = download_snapshot(_source(), tmp_path / "snap", fetch=_fake_fetch([]))
    _make_writable(out)
    (out / "one.csv").write_bytes(b"A,B\n9,9\n")
    with pytest.raises(SnapshotIntegrityError, match="Hash mismatch"):
        verify_snapshot(out)


def test_partial_directory_without_manifest_is_refused(tmp_path: Path) -> None:
    snap = tmp_path / "snap"
    snap.mkdir()
    (snap / "one.csv").write_bytes(b"partial")
    with pytest.raises(SnapshotIntegrityError, match="no manifest"):
        download_snapshot(_source(), snap, fetch=_fake_fetch([]))


def test_unpinned_sha_is_refused(tmp_path: Path) -> None:
    source = DataSourceConfig(repo="owner/repo", commit_sha=None, files=("one.csv",))
    with pytest.raises(ValueError, match="pinned"):
        download_snapshot(source, tmp_path / "snap", fetch=_fake_fetch([]))


def test_empty_download_is_refused(tmp_path: Path) -> None:
    with pytest.raises(SnapshotIntegrityError, match="empty"):
        download_snapshot(_source(), tmp_path / "snap", fetch=lambda url: b"  ")


def test_count_csv_rows(tmp_path: Path) -> None:
    path = tmp_path / "x.csv"
    path.write_bytes(FILES["one.csv"])
    assert count_csv_rows(path) == 2
