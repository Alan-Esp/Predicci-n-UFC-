"""Download the pinned raw UFC data snapshot (or verify it if already present).

Usage:
    .venv\\Scripts\\python scripts\\download_data.py [--config configs/default.yaml]
"""

from __future__ import annotations

import argparse
import logging

from ufc_predictor.config import load_config
from ufc_predictor.data.download import download_snapshot, load_manifest
from ufc_predictor.paths import DEFAULT_CONFIG_PATH


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--config", default=str(DEFAULT_CONFIG_PATH))
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")

    config = load_config(args.config)
    snapshot_dir = download_snapshot(config.data_source)
    manifest = load_manifest(snapshot_dir)
    print(f"Snapshot {manifest['snapshot_id']} at {snapshot_dir}")
    for record in manifest["files"]:
        print(f"  {record['filename']:<26} {record['n_rows']:>8} rows  {record['sha256'][:16]}")


if __name__ == "__main__":
    main()
