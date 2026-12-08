"""Build canonical tables, leak-free features, the ML matchup dataset and the fighter snapshot.

Outputs:
    data/interim/{events,bouts,fighter_bouts,fighters}.parquet   canonical tables
    data/processed/fighter_bout_features.parquet                  features per (bout, side)
    data/processed/matchups.parquet                               ML dataset (one row per bout)
    artifacts/fighter_snapshot.parquet                            current stats per fighter
    reports/data_quality/cleaning_log.csv                         every dropped/altered row
    reports/data_quality/feature_summary.csv                      missingness and ranges

Usage:
    .venv\\Scripts\\python scripts\\build_dataset.py
"""

from __future__ import annotations

import argparse
import logging

import pandas as pd

from ufc_predictor.config import load_config
from ufc_predictor.data.clean import build_canonical_tables
from ufc_predictor.data.download import load_manifest, snapshot_id_for
from ufc_predictor.data.io import write_table
from ufc_predictor.data.raw import load_raw_tables
from ufc_predictor.data.validate import validate_canonical
from ufc_predictor.features.build import (
    build_fighter_snapshot,
    side_features,
    validate_fighter_features,
)
from ufc_predictor.features.feature_spec import (
    FEATURE_SPEC_VERSION,
    matchup_feature_names,
    model_fighter_features,
)
from ufc_predictor.features.matchup import build_matchups
from ufc_predictor.paths import (
    ARTIFACTS_DIR,
    DATA_QUALITY_REPORTS_DIR,
    INTERIM_DIR,
    PROCESSED_DIR,
    raw_snapshot_dir,
)

logger = logging.getLogger(__name__)


def feature_summary(matchups: pd.DataFrame) -> pd.DataFrame:
    """Missingness and range of every model input on model rows, per split."""
    rows = []
    model_rows = matchups[matchups["is_model_row"]]
    for split, df in model_rows.groupby("split"):
        for col in matchup_feature_names():
            s = df[col]
            rows.append(
                {
                    "split": split,
                    "feature": col,
                    "n": len(s),
                    "n_missing": int(s.isna().sum()),
                    "pct_missing": round(100 * s.isna().mean(), 2),
                    "mean": s.mean(),
                    "std": s.std(),
                    "min": s.min(),
                    "max": s.max(),
                }
            )
    return pd.DataFrame(rows)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--config", default=None)
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")

    config = load_config(args.config) if args.config else load_config()
    snapshot_id = snapshot_id_for(config.data_source.commit_sha)
    snapshot_dir = raw_snapshot_dir(snapshot_id)
    manifest = load_manifest(snapshot_dir)
    raw = load_raw_tables(snapshot_dir)

    logger.info("Building canonical tables")
    tables = build_canonical_tables(raw)
    snapshot_date = pd.Timestamp(manifest["downloaded_at_utc"]).tz_localize(None)
    validate_canonical(
        tables.events, tables.bouts, tables.fighter_bouts, tables.fighters, snapshot_date
    )
    meta = {"snapshot_id": snapshot_id, "is_synthetic": False}
    for name in ("events", "bouts", "fighter_bouts", "fighters"):
        write_table(getattr(tables, name), INTERIM_DIR / f"{name}.parquet", **meta)

    logger.info("Computing pre-fight features")
    sf = side_features(tables.fighter_bouts, tables.bouts, tables.fighters, config.features)
    # Rates are undefined only on the very first event date (no league history yet).
    validate_fighter_features(sf, allow_missing_rates=True)
    feat_meta = {**meta, "extra": {"feature_spec_version": FEATURE_SPEC_VERSION}}
    write_table(sf.reset_index(), PROCESSED_DIR / "fighter_bout_features.parquet", **feat_meta)

    matchups = build_matchups(tables.bouts, sf, config.splits, config.random_seed)
    model_rows = matchups[matchups["is_model_row"]]
    model_inputs = model_rows[[f"d_{f}" for f in model_fighter_features()]]
    if (
        model_inputs.drop(
            columns=[f"d_{f}" for f in ("age", "height_cm", "reach_cm", "days_since_last_fight")]
        )
        .isna()
        .any()
        .any()
    ):
        raise ValueError("unexpected missing model inputs on model rows")
    write_table(
        matchups,
        PROCESSED_DIR / "matchups.parquet",
        **{
            **meta,
            "extra": {
                "feature_spec_version": FEATURE_SPEC_VERSION,
                "model_inputs": matchup_feature_names(),
                "orientation_seed": config.random_seed,
                "split_counts": model_rows["split"].value_counts().to_dict(),
            },
        },
    )

    logger.info("Building current fighter snapshot")
    snap = build_fighter_snapshot(
        tables.fighter_bouts, tables.bouts, tables.fighters, config.features
    )
    validate_fighter_features(snap, max_age=100)
    snap_meta = {
        **meta,
        "extra": {
            "feature_spec_version": FEATURE_SPEC_VERSION,
            "n_bouts": len(tables.bouts),
            "last_event_date": str(tables.bouts["event_date"].max().date()),
        },
    }
    write_table(snap, ARTIFACTS_DIR / "fighter_snapshot.parquet", **snap_meta)

    DATA_QUALITY_REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    tables.log.to_frame().to_csv(DATA_QUALITY_REPORTS_DIR / "cleaning_log.csv", index=False)
    feature_summary(matchups).to_csv(
        DATA_QUALITY_REPORTS_DIR / "feature_summary.csv", index=False, float_format="%.4f"
    )
    counts = model_rows["split"].value_counts().to_dict()
    logger.info(
        "Done. Bouts: %d, matchups: %d, model rows: %s, snapshot fighters: %d",
        len(tables.bouts),
        len(matchups),
        counts,
        len(snap),
    )


if __name__ == "__main__":
    main()
