"""Train, tune, calibrate and select the fight-outcome model. Does NOT touch the test window.

Outputs:
    artifacts/model_bundle.joblib                 selected model (preprocessing + calibrator)
    artifacts/candidates/<name>.joblib            every candidate, for the comparison report
    artifacts/training_summary.json               CV results, calibration choice, selection
    reports/evaluation/cv_<name>.csv              full hyperparameter search tables

Usage:
    .venv\\Scripts\\python scripts\\train_model.py
"""

from __future__ import annotations

import argparse
import json
import logging
import time
from datetime import UTC, datetime

from ufc_predictor.config import load_config
from ufc_predictor.data.io import read_meta, read_table
from ufc_predictor.features.feature_spec import FEATURE_SPEC_VERSION, matchup_feature_names
from ufc_predictor.models.baselines import EloBaseline, ExperienceBaseline, coin_flip
from ufc_predictor.models.bundle import FightOutcomeModel, save_model
from ufc_predictor.models.metrics import compute_metrics
from ufc_predictor.models.splits import assert_chronological, model_rows
from ufc_predictor.models.train import select_model, train_candidate
from ufc_predictor.paths import ARTIFACTS_DIR, EVALUATION_REPORTS_DIR, PROCESSED_DIR

logger = logging.getLogger(__name__)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--config", default=None)
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")
    started = time.time()

    config = load_config(args.config) if args.config else load_config()
    path = PROCESSED_DIR / "matchups.parquet"
    meta = read_meta(path)
    if meta.get("feature_spec_version") != FEATURE_SPEC_VERSION:
        raise SystemExit("matchups.parquet was built with another feature spec; rebuild it")
    matchups = read_table(path, snapshot_id=meta["snapshot_id"])  # real data only

    train = model_rows(matchups, "train")
    validation = model_rows(matchups, "validation")
    test = model_rows(matchups, "test")
    assert_chronological(train, validation, test)
    logger.info(
        "Rows: train %d, validation %d (test %d untouched)", len(train), len(validation), len(test)
    )

    grids = {
        "logistic_regression": config.models.logistic_regression,
        "random_forest": config.models.random_forest,
    }
    candidates = {
        name: train_candidate(
            name,
            grid,
            train,
            validation,
            config.models.cv_validation_years,
            config.calibration.selection_split_date,
            config.calibration.methods,
            config.random_seed,
        )
        for name, grid in grids.items()
    }
    chosen, selection = select_model(
        candidates, config.evaluation.bootstrap_replicates, config.random_seed
    )
    logger.info("Selected: %s (%s)", chosen, selection["reason"])

    # Baselines fitted on training data, compared on the same validation holdout.
    holdout = candidates[chosen].calibration.holdout
    exp_b = ExperienceBaseline().fit(train.X, train.y)
    elo_b = EloBaseline().fit(train.X, train.y)
    baseline_holdout = {
        "coin_flip": compute_metrics(holdout.y, coin_flip(holdout.X)),
        "more_experience": compute_metrics(holdout.y, exp_b.predict_proba_a(holdout.X)),
        "elo_only": compute_metrics(holdout.y, elo_b.predict_proba_a(holdout.X)),
    }

    trained_at = datetime.now(UTC).isoformat(timespec="seconds")
    EVALUATION_REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    summary: dict = {
        "trained_at_utc": trained_at,
        "snapshot_id": meta["snapshot_id"],
        "is_synthetic": False,
        "feature_spec_version": FEATURE_SPEC_VERSION,
        "features": matchup_feature_names(),
        "windows": {
            "train": [str(train.dates.min().date()), str(train.dates.max().date()), len(train)],
            "validation": [
                str(validation.dates.min().date()),
                str(validation.dates.max().date()),
                len(validation),
            ],
            "validation_holdout_from": str(config.calibration.selection_split_date),
            "cv_validation_years": list(config.models.cv_validation_years),
        },
        "candidates": {},
        "baselines_validation_holdout": baseline_holdout,
        "selection": selection,
        "selected_model": chosen,
    }
    for name, cand in candidates.items():
        cand.cv_table.to_csv(EVALUATION_REPORTS_DIR / f"cv_{name}.csv", index=False)
        model = FightOutcomeModel(
            name=name,
            pipeline=cand.pipeline,
            calibrator=cand.calibration.calibrator,
            feature_names=matchup_feature_names(),
            metadata={
                "snapshot_id": meta["snapshot_id"],
                "is_synthetic": False,
                "trained_at_utc": trained_at,
                "params": cand.params,
                "calibration": cand.calibration.method,
                "train_window": summary["windows"]["train"],
                "calibration_window": summary["windows"]["validation"],
            },
        )
        save_model(model, ARTIFACTS_DIR / "candidates" / f"{name}.joblib")
        if name == chosen:
            save_model(model, ARTIFACTS_DIR / "model_bundle.joblib")
        summary["candidates"][name] = {
            "best_params": cand.params,
            "best_cv_log_loss": float(cand.cv_table["cv_log_loss"].iloc[0]),
            "best_cv_per_fold": {
                k: v for k, v in cand.cv_table.iloc[0].items() if k.split("_")[-1].isdigit()
            },
            "calibration_method": cand.calibration.method,
            "calibration_holdout_table": cand.calibration.table.to_dict("records"),
        }

    (ARTIFACTS_DIR / "training_summary.json").write_text(
        json.dumps(summary, indent=2, default=str), encoding="utf-8"
    )
    logger.info("Training finished in %.0f s", time.time() - started)


if __name__ == "__main__":
    main()
