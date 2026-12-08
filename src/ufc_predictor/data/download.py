"""Download the raw UFC data snapshot from a pinned commit and record its provenance.

Raw snapshots are immutable: once a snapshot directory has a manifest, its files are never
rewritten. A re-run only verifies the stored hashes.
"""

from __future__ import annotations

import csv
import hashlib
import json
import logging
import os
import stat
from collections.abc import Callable
from dataclasses import asdict, dataclass
from datetime import UTC, datetime
from pathlib import Path

import requests

from ufc_predictor.config import DataSourceConfig
from ufc_predictor.paths import raw_snapshot_dir

logger = logging.getLogger(__name__)

MANIFEST_NAME = "manifest.json"
RAW_URL_TEMPLATE = "https://raw.githubusercontent.com/{repo}/{sha}/{filename}"
REPO_URL_TEMPLATE = "https://github.com/{repo}/tree/{sha}"
_CHUNK_SIZE = 1 << 20
_TIMEOUT_S = 60

# Fetches a URL and returns its bytes. Injected so tests never touch the network.
Fetcher = Callable[[str], bytes]


class SnapshotIntegrityError(RuntimeError):
    """Raised when a stored raw snapshot no longer matches its manifest."""


@dataclass(frozen=True)
class FileRecord:
    filename: str
    url: str
    sha256: str
    size_bytes: int
    n_rows: int


def snapshot_id_for(commit_sha: str) -> str:
    """Short, stable snapshot identifier derived from the pinned commit."""
    return commit_sha[:12]


def build_raw_url(repo: str, commit_sha: str, filename: str) -> str:
    return RAW_URL_TEMPLATE.format(repo=repo, sha=commit_sha, filename=filename)


def http_fetch(url: str) -> bytes:
    """Download ``url`` and return its content, failing loudly on any HTTP error."""
    response = requests.get(url, timeout=_TIMEOUT_S)
    response.raise_for_status()
    return response.content


def sha256_of(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(_CHUNK_SIZE), b""):
            digest.update(chunk)
    return digest.hexdigest()


def count_csv_rows(path: Path) -> int:
    """Count data rows (excluding the header) with a real CSV parser.

    Line counting would be wrong because quoted fields may contain newlines.
    """
    with path.open(encoding="utf-8", newline="") as fh:
        reader = csv.reader(fh)
        next(reader, None)
        return sum(1 for _ in reader)


def download_snapshot(
    source: DataSourceConfig,
    dest_dir: Path | None = None,
    fetch: Fetcher = http_fetch,
) -> Path:
    """Download every configured file at the pinned commit into an immutable snapshot directory.

    If the snapshot already exists, its files are verified against the manifest instead of
    being downloaded again.

    Returns:
        The snapshot directory.

    Raises:
        ValueError: if no commit SHA is pinned.
        SnapshotIntegrityError: if an existing snapshot fails verification or is incomplete.
    """
    if source.commit_sha is None:
        raise ValueError("data_source.commit_sha must be pinned before downloading")
    sha = source.commit_sha
    dest_dir = dest_dir or raw_snapshot_dir(snapshot_id_for(sha))

    if (dest_dir / MANIFEST_NAME).exists():
        logger.info("Snapshot %s already exists; verifying instead of downloading", dest_dir)
        verify_snapshot(dest_dir)
        return dest_dir
    if dest_dir.exists() and any(dest_dir.iterdir()):
        raise SnapshotIntegrityError(
            f"{dest_dir} contains files but no manifest; refusing to overwrite. "
            "Inspect and delete it manually if it is a failed partial download."
        )

    dest_dir.mkdir(parents=True, exist_ok=True)
    records: list[FileRecord] = []
    for filename in source.files:
        url = build_raw_url(source.repo, sha, filename)
        logger.info("Downloading %s", url)
        content = fetch(url)
        if not content.strip():
            raise SnapshotIntegrityError(f"Downloaded file is empty: {url}")
        target = dest_dir / filename
        # Write to a temp name first so an interrupted download never looks complete.
        tmp = target.with_suffix(target.suffix + ".part")
        tmp.write_bytes(content)
        tmp.replace(target)
        records.append(
            FileRecord(
                filename=filename,
                url=url,
                sha256=sha256_of(target),
                size_bytes=target.stat().st_size,
                n_rows=count_csv_rows(target),
            )
        )

    manifest = {
        "source_repo": source.repo,
        "source_repo_url": REPO_URL_TEMPLATE.format(repo=source.repo, sha=sha),
        "commit_sha": sha,
        "snapshot_id": snapshot_id_for(sha),
        "downloaded_at_utc": datetime.now(UTC).isoformat(timespec="seconds"),
        "is_synthetic": False,
        "files": [asdict(r) for r in records],
    }
    (dest_dir / MANIFEST_NAME).write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    _make_read_only(dest_dir)
    logger.info("Snapshot written to %s (%d files)", dest_dir, len(records))
    return dest_dir


def load_manifest(snapshot_dir: Path) -> dict:
    path = snapshot_dir / MANIFEST_NAME
    if not path.is_file():
        raise SnapshotIntegrityError(f"No manifest in {snapshot_dir}")
    return json.loads(path.read_text(encoding="utf-8"))


def verify_snapshot(snapshot_dir: Path) -> dict:
    """Recompute file hashes and compare them with the manifest.

    Returns:
        The manifest, if every file matches.
    """
    manifest = load_manifest(snapshot_dir)
    if manifest.get("is_synthetic") is not False:
        raise SnapshotIntegrityError("Raw snapshot manifest must declare is_synthetic: false")
    for record in manifest["files"]:
        path = snapshot_dir / record["filename"]
        if not path.is_file():
            raise SnapshotIntegrityError(f"Missing raw file: {path}")
        actual = sha256_of(path)
        if actual != record["sha256"]:
            raise SnapshotIntegrityError(
                f"Hash mismatch for {path}: manifest {record['sha256']}, actual {actual}"
            )
    return manifest


def _make_read_only(directory: Path) -> None:
    """Mark raw files read-only as a guard against accidental modification."""
    for path in directory.iterdir():
        if path.is_file():
            os.chmod(path, stat.S_IREAD | stat.S_IRGRP | stat.S_IROTH)
