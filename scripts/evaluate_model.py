"""Evaluate the frozen models ONCE on the chronological test window and write the report.

Model and calibration choices were fixed by train_model.py before this script runs; nothing
here feeds back into model selection.

Outputs:
    reports/evaluation/MODEL_REPORT.md     comparison, metrics with CIs, figures, limitations
    reports/evaluation/figures/*.png       confusion matrix, ROC, calibration, importance
    reports/evaluation/test_metrics.json   machine-readable results
    artifacts/evaluation_summary.json      headline numbers for the app

Usage:
    .venv\\Scripts\\python scripts\\evaluate_model.py
"""

from __future__ import annotations

import hashlib
import json
import logging
from datetime import UTC, datetime

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from sklearn.metrics import roc_curve

from ufc_predictor.config import load_config
from ufc_predictor.data.io import read_meta, read_table
from ufc_predictor.features.feature_spec import feature_by_name
from ufc_predictor.models.baselines import EloBaseline, ExperienceBaseline, coin_flip
from ufc_predictor.models.bundle import load_model
from ufc_predictor.models.metrics import (
    bootstrap_ci,
    compute_metrics,
    confusion,
    paired_bootstrap_diff,
    reliability_table,
)
from ufc_predictor.models.splits import model_rows
from ufc_predictor.paths import ARTIFACTS_DIR, EVALUATION_REPORTS_DIR, PROCESSED_DIR

logger = logging.getLogger(__name__)
FIG_DIR = EVALUATION_REPORTS_DIR / "figures"
RED, GREY, DARK, LIGHT = "#C8102E", "#8A8D91", "#1F1F23", "#D9D9DC"
LABELS = {
    "logistic_regression": "Logistic Regression",
    "random_forest": "Random Forest",
    "elo_only": "Baseline: Elo only",
    "more_experience": "Baseline: more experience wins",
    "coin_flip": "Baseline: coin flip (50%)",
}
CONFIDENCE_BANDS = [
    (0.50, 0.55, "close to a coin flip"),
    (0.55, 0.65, "slight edge"),
    (0.65, 0.75, "clear edge"),
    (0.75, 1.01, "strong favorite"),
]


def _save(fig: plt.Figure, name: str) -> str:
    FIG_DIR.mkdir(parents=True, exist_ok=True)
    fig.tight_layout()
    fig.savefig(FIG_DIR / f"{name}.png", dpi=130)
    plt.close(fig)
    return f"figures/{name}.png"


def _style(ax: plt.Axes, title: str) -> None:
    ax.set_title(title, loc="left", fontsize=11, color=DARK)
    ax.spines[["top", "right"]].set_visible(False)
    ax.grid(alpha=0.25)


def md_table(df: pd.DataFrame, fmt: str = "{:.3f}") -> str:
    def cell(v: object) -> str:
        if isinstance(v, float | np.floating):
            return "" if pd.isna(v) else fmt.format(v)
        return str(v)

    out = "| " + " | ".join(map(str, df.columns)) + " |\n|" + "---|" * len(df.columns) + "\n"
    return (
        out
        + "\n".join(
            "| " + " | ".join(cell(v) for v in r) + " |" for r in df.itertuples(index=False)
        )
        + "\n"
    )


def confidence_table(y: np.ndarray, p: np.ndarray) -> pd.DataFrame:
    """How often the model's favorite won, by how confident the model was."""
    fav_p = np.maximum(p, 1 - p)
    fav_won = np.where(p >= 0.5, y == 1, y == 0)
    rows = []
    for lo, hi, label in CONFIDENCE_BANDS:
        m = (fav_p >= lo) & (fav_p < hi)
        if m.any():
            rows.append(
                {
                    "favorite_probability": f"{lo:.0%}–{min(hi, 1):.0%}",
                    "label": label,
                    "fights": int(m.sum()),
                    "mean_predicted": float(fav_p[m].mean()),
                    "favorite_won": float(fav_won[m].mean()),
                }
            )
    return pd.DataFrame(rows)


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")
    config = load_config()
    path = PROCESSED_DIR / "matchups.parquet"
    snapshot_id = read_meta(path)["snapshot_id"]
    matchups = read_table(path, snapshot_id=snapshot_id)
    summary = json.loads((ARTIFACTS_DIR / "training_summary.json").read_text(encoding="utf-8"))
    chosen = summary["selected_model"]
    train, test = model_rows(matchups, "train"), model_rows(matchups, "test")
    seed, n_boot = config.random_seed, config.evaluation.bootstrap_replicates

    models = {
        n: load_model(ARTIFACTS_DIR / "candidates" / f"{n}.joblib", snapshot_id=snapshot_id)
        for n in ("logistic_regression", "random_forest")
    }
    probs = {n: m.predict_proba_a(test.X) for n, m in models.items()}
    uncal = {n: m.uncalibrated_proba_a(test.X) for n, m in models.items()}
    probs["elo_only"] = EloBaseline().fit(train.X, train.y).predict_proba_a(test.X)
    probs["more_experience"] = ExperienceBaseline().fit(train.X, train.y).predict_proba_a(test.X)
    probs["coin_flip"] = coin_flip(test.X)

    rows, cis = [], {}
    for name, p in probs.items():
        m = compute_metrics(test.y, p, config.evaluation.ece_bins)
        if name in models:
            cis[name] = bootstrap_ci(test.y, p, n_boot, seed, config.evaluation.ece_bins)
        rows.append({"model": LABELS[name] + (" (selected)" if name == chosen else ""), **m})
    table = pd.DataFrame(rows)
    uncal_rows = [
        {"model": LABELS[n] + " (uncalibrated)", **compute_metrics(test.y, p)}
        for n, p in uncal.items()
    ]
    diff = paired_bootstrap_diff(
        test.y, probs["random_forest"], probs["logistic_regression"], n_boot, seed
    )
    sel = compute_metrics(test.y, probs[chosen])
    leakage_alert = (
        sel["accuracy"] > config.evaluation.leakage_alert_accuracy
        or sel["roc_auc"] > config.evaluation.leakage_alert_auc
    )

    # ---- Figures
    figs = {}
    cm = confusion(test.y, probs[chosen])
    fig, ax = plt.subplots(figsize=(4.4, 3.8))
    ax.imshow(cm, cmap="Reds")
    for (i, j), v in np.ndenumerate(cm):
        ax.text(
            j,
            i,
            f"{v}\n({v / cm.sum():.0%})",
            ha="center",
            va="center",
            color="white" if v > 0.7 * cm.max() else DARK,
        )
    ax.set_xticks([0, 1], ["Predicted B wins", "Predicted A wins"])
    ax.set_yticks([0, 1], ["B won", "A won"])
    ax.set_title(f"Confusion matrix — {LABELS[chosen]} (test)", loc="left", fontsize=10)
    figs["confusion"] = _save(fig, "confusion_matrix")

    fig, ax = plt.subplots(figsize=(5.2, 4.6))
    styles = {
        "logistic_regression": (RED, "-"),
        "random_forest": (DARK, "-"),
        "elo_only": (GREY, "--"),
        "more_experience": (LIGHT, ":"),
    }
    for name, (color, ls) in styles.items():
        fpr, tpr, _ = roc_curve(test.y, probs[name])
        auc = compute_metrics(test.y, probs[name])["roc_auc"]
        ax.plot(fpr, tpr, color=color, ls=ls, lw=2, label=f"{LABELS[name]} (AUC {auc:.3f})")
    ax.plot([0, 1], [0, 1], color=GREY, lw=1, alpha=0.6)
    ax.set_xlabel("False positive rate")
    ax.set_ylabel("True positive rate")
    ax.legend(frameon=False, fontsize=8, loc="lower right")
    _style(ax, "ROC curves (test)")
    figs["roc"] = _save(fig, "roc_curves")

    fig, axes = plt.subplots(1, 2, figsize=(9.5, 4.3), sharey=True)
    for ax, name in zip(axes, ("logistic_regression", "random_forest"), strict=True):
        for p, color, label in (
            (uncal[name], GREY, "uncalibrated"),
            (probs[name], RED, "calibrated"),
        ):
            rel = reliability_table(test.y, p, config.evaluation.ece_bins)
            ax.plot(rel["mean_predicted"], rel["observed"], "o-", color=color, label=label)
        ax.plot([0, 1], [0, 1], color=DARK, lw=1, ls="--", label="perfect calibration")
        ax.set_xlabel("Predicted P(A wins)")
        ax.legend(frameon=False, fontsize=8)
        _style(ax, f"{LABELS[name]} — calibration (test)")
    axes[0].set_ylabel("Observed frequency A won")
    figs["calibration"] = _save(fig, "calibration_curves")

    lr = models["logistic_regression"].pipeline
    coefs = pd.Series(
        lr.named_steps["model"].coef_[0], index=models["logistic_regression"].feature_names
    )
    top = coefs.reindex(coefs.abs().sort_values(ascending=False).index)[:15][::-1]
    fig, ax = plt.subplots(figsize=(8.5, 5))
    ax.barh(
        [_label(n) for n in top.index],
        top.to_numpy(),
        color=[RED if v > 0 else GREY for v in top],
    )
    ax.axvline(0, color=DARK, lw=1)
    _style(ax, "Logistic Regression: coefficients (top 15)")
    figs["lr_coefficients"] = _save(fig, "lr_coefficients")

    rf = models["random_forest"].pipeline
    imp = pd.Series(
        rf.named_steps["model"].feature_importances_, index=models["random_forest"].feature_names
    ).sort_values()[-15:]
    fig, ax = plt.subplots(figsize=(8.5, 5))
    ax.barh(
        [_label(n) for n in imp.index],
        imp.to_numpy(),
        color=DARK,
    )
    _style(ax, "Random Forest: impurity importance (top 15)")
    figs["rf_importance"] = _save(fig, "rf_importance")

    conf = confidence_table(test.y, probs[chosen])
    bundle_sha = hashlib.sha256((ARTIFACTS_DIR / "model_bundle.joblib").read_bytes()).hexdigest()
    evaluated_at = datetime.now(UTC).isoformat(timespec="seconds")

    # ---- Machine-readable outputs
    result = {
        "evaluated_at_utc": evaluated_at,
        "snapshot_id": snapshot_id,
        "selected_model": chosen,
        "model_bundle_sha256": bundle_sha,
        "test_window": [str(test.dates.min().date()), str(test.dates.max().date()), len(test)],
        "test_metrics": {r["model"]: {k: r[k] for k in r if k != "model"} for r in rows},
        "test_ci95": cis,
        "rf_minus_lr_test_log_loss": {"diff": diff[0], "ci95": [diff[1], diff[2]]},
        "confidence_bands": conf.to_dict("records"),
        "leakage_alert": leakage_alert,
    }
    EVALUATION_REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    (EVALUATION_REPORTS_DIR / "test_metrics.json").write_text(
        json.dumps(result, indent=2, default=str), encoding="utf-8"
    )
    (ARTIFACTS_DIR / "evaluation_summary.json").write_text(
        json.dumps(
            {
                "selected_model": chosen,
                "model_label": LABELS[chosen],
                "snapshot_id": snapshot_id,
                "test_window": result["test_window"],
                "test_accuracy": sel["accuracy"],
                "test_accuracy_ci95": cis[chosen]["accuracy"],
                "test_log_loss": sel["log_loss"],
                "test_roc_auc": sel["roc_auc"],
                "test_brier": sel["brier"],
                "test_ece": sel["ece"],
                "confidence_bands": conf.to_dict("records"),
                "model_bundle_sha256": bundle_sha,
            },
            indent=2,
            default=str,
        ),
        encoding="utf-8",
    )

    # ---- Report
    report = render_report(
        summary, table, uncal_rows, cis, diff, conf, figs, chosen, result, leakage_alert, config
    )
    (EVALUATION_REPORTS_DIR / "MODEL_REPORT.md").write_text(report, encoding="utf-8")
    logger.info(
        "Test evaluation written (selected %s, accuracy %.3f, log loss %.4f)",
        chosen,
        sel["accuracy"],
        sel["log_loss"],
    )
    if leakage_alert:
        logger.warning("LEAKAGE ALERT: test results exceed plausibility bounds; investigate.")


def _label(input_name: str) -> str:
    """Plain-English label of a model input (d_<feature> or d_<feature>_missing)."""
    if input_name == "d_days_since_last_fight_missing":
        return "Debut (no previous fight)"
    return feature_by_name(input_name.removeprefix("d_")).label


def render_report(
    summary, table, uncal_rows, cis, diff, conf, figs, chosen, result, leakage_alert, config
) -> str:
    w_ = summary["windows"]
    holdout_from = w_["validation_holdout_from"]
    ev = config.evaluation
    sel_label = LABELS[chosen]
    out: list[str] = []
    w = out.append
    w("# Model Evaluation Report\n")
    w(
        f"Generated {result['evaluated_at_utc']} by `scripts/evaluate_model.py` from real data "
        f"snapshot `{result['snapshot_id']}`. Selected model: **{sel_label}** "
        f"(bundle SHA-256 `{result['model_bundle_sha256'][:16]}…`).\n"
    )
    w("## 1. Task and target\n")
    w(
        "- **Target:** `1` if fighter A won, `0` if fighter B won. Draws and no contests are "
        "excluded (a two-outcome model cannot score them); they still count in fighter history.\n"
        f"- **Inputs:** {len(summary['features'])} antisymmetric A − B differences of strictly "
        "pre-fight statistics (see `FEATURES.md`). A/B orientation is a stable hash, independent "
        "of listing order.\n"
        "- **Missing values:** a missing difference becomes 0 (no information for either side). "
        "Missingness of current-profile attributes (reach, height, DOB) is deliberately *not* an "
        "input: it reveals short future careers (see FEATURES.md). Imputation, clipping and "
        "scaling are fitted inside the pipeline on training data only.\n"
        "- **Symmetry:** every model is trained on both corners of each fight and its output is "
        "symmetrized after calibration, so P(A beats B) + P(B beats A) = 100% exactly.\n"
    )

    w("## 2. Chronological protocol (no leakage)\n")
    w(
        md_table(
            pd.DataFrame(
                [
                    {
                        "window": "Train",
                        "dates": f"{w_['train'][0]} → {w_['train'][1]}",
                        "fights": w_["train"][2],
                        "used for": "fitting; hyperparameter CV (expanding yearly folds "
                        f"{w_['cv_validation_years'][0]}–{w_['cv_validation_years'][-1]})",
                    },
                    {
                        "window": "Validation",
                        "dates": f"{w_['validation'][0]} → {w_['validation'][1]}",
                        "fights": w_["validation"][2],
                        "used for": f"calibration fit (before {holdout_from}), calibration and "
                        f"model choice (from {holdout_from}); final calibrator refit on the "
                        "whole window",
                    },
                    {
                        "window": "Test",
                        "dates": f"{result['test_window'][0]} → {result['test_window'][1]}",
                        "fights": result["test_window"][2],
                        "used for": "evaluated once, after selection",
                    },
                ]
            )
        )
    )
    w(
        "\nNo fight is ever shuffled across windows; hyperparameters are tuned only inside the "
        "training window; the calibrator never sees test fights.\n"
    )

    w("## 3. Model selection (decided before the test window was evaluated)\n")
    rows = []
    for name, c in summary["candidates"].items():
        hold = {r["method"]: r for r in c["calibration_holdout_table"]}
        rows.append(
            {
                "model": LABELS[name],
                "best params": str(c["best_params"]),
                "CV log loss (train)": c["best_cv_log_loss"],
                "calibration": c["calibration_method"],
                "holdout log loss": hold[c["calibration_method"]]["log_loss"],
                "holdout accuracy": hold[c["calibration_method"]]["accuracy"],
            }
        )
    for name, m in summary["baselines_validation_holdout"].items():
        rows.append(
            {
                "model": LABELS[name],
                "best params": "",
                "CV log loss (train)": np.nan,
                "calibration": "",
                "holdout log loss": m["log_loss"],
                "holdout accuracy": m["accuracy"],
            }
        )
    w(md_table(pd.DataFrame(rows), "{:.4f}"))
    s = summary["selection"]
    w(
        f"\nRF − LR calibrated holdout log loss: {s['rf_minus_lr_log_loss']:+.4f} "
        f"(95% CI {s['ci95'][0]:+.4f} to {s['ci95'][1]:+.4f}). **Decision:** {s['reason']}\n"
    )
    w("Calibration methods compared on the validation holdout:\n")
    for name, c in summary["candidates"].items():
        t = pd.DataFrame(c["calibration_holdout_table"])[["method", "log_loss", "brier", "ece"]]
        w(f"\n*{LABELS[name]}*\n")
        w(md_table(t, "{:.4f}"))

    w("\n## 4. Test results (evaluated once)\n")
    cols = ["model", "log_loss", "brier", "roc_auc", "accuracy", "precision", "recall", "f1", "ece"]
    w(md_table(table[cols], "{:.4f}"))
    w("\n95% bootstrap confidence intervals (1,000 resamples of test fights):\n")
    ci_rows = [
        {
            "model": LABELS[n],
            **{
                k: f"{v[0]:.3f} – {v[1]:.3f}"
                for k, v in ci.items()
                if k in ("log_loss", "brier", "roc_auc", "accuracy", "ece")
            },
        }
        for n, ci in cis.items()
    ]
    w(md_table(pd.DataFrame(ci_rows)))
    w(
        f"\nRF − LR test log loss: {diff[0]:+.4f} (95% CI {diff[1]:+.4f} to {diff[2]:+.4f}). "
        "Reported for transparency only; it did not influence the choice.\n"
    )
    w("\nBefore calibration (same models, symmetrized but uncalibrated):\n")
    w(md_table(pd.DataFrame(uncal_rows)[cols], "{:.4f}"))
    w(
        '\nPrecision, recall and F1 treat "fighter A won" as the positive class. Because A is '
        "assigned at random, they measure how well the model picks winners in general.\n"
    )
    if leakage_alert:
        w(
            "\n> **LEAKAGE ALERT:** results exceed the plausibility bounds in the configuration. "
            "They must be investigated before being trusted.\n"
        )
    else:
        w(
            f"\nSanity check: accuracy and AUC are below the leakage-alert bounds "
            f"({ev.leakage_alert_accuracy:.0%} / {ev.leakage_alert_auc:.2f}) "
            "and in the range reported for pre-fight UFC prediction.\n"
        )

    w("\n### How often the favorite won, by model confidence (selected model, test)\n")
    w(
        md_table(
            conf.assign(
                mean_predicted=conf["mean_predicted"].map("{:.1%}".format),
                favorite_won=conf["favorite_won"].map("{:.1%}".format),
            )
        )
    )

    w("\n## 5. Figures\n")
    w(f"![Confusion matrix]({figs['confusion']})\n\n![ROC curves]({figs['roc']})\n")
    w(f"![Calibration curves]({figs['calibration']})\n")
    w(f"![LR coefficients]({figs['lr_coefficients']})\n")
    w(f"![RF importance]({figs['rf_importance']})\n")
    w(
        "Coefficients are on standardized inputs (A − B differences). Positive = a larger value "
        "for A than for B is associated with a higher estimated chance for A, holding the other "
        "inputs fixed. Correlated inputs share credit, so individual coefficients are not causal "
        "effects.\n"
    )

    w("## 6. Limitations\n")
    for item in LIMITATIONS:
        w(f"- {item}")
    return "\n".join(out) + "\n"


LIMITATIONS = [
    "**Modest accuracy is expected.** Fights are highly uncertain; public pre-fight models "
    "typically reach roughly 60–70% accuracy. The model estimates probabilities, it does not "
    "guarantee outcomes.",
    "**UFC-only history.** Fights outside the UFC are missing, so debut fighters and fighters "
    "with few UFC fights are judged mostly on league averages, age and physical attributes.",
    "**No information beyond statistics.** Injuries, weight cuts, camp changes, short-notice "
    "replacements, style matchups and betting markets are not in the data.",
    "**Associations, not causes.** Coefficients and importances describe statistical "
    "associations learned from past fights; they do not prove that a factor causes a win.",
    "**Changing sport.** The sport evolves (e.g. more decisions since 2010); the model is "
    "trained on 2005–2021 and its calibration was fitted on 2022–2023.",
    "**Data quality.** 0.6% of fights were excluded because a fighter name is ambiguous or "
    "unknown; some physical attributes are missing (reach for ~11% of training fights).",
    "**Hypothetical matchups.** In the app, predictions for fighters from different divisions, "
    "or long-inactive fighters, extrapolate beyond the fights the model learned from.",
    "**Not for betting.** This is an educational demonstration.",
]


if __name__ == "__main__":
    main()
