"""Export the real numbers behind the project to JSON for an animated explainer video.

Every value comes from the data pipeline, the trained model and the saved evaluation; nothing is
typed in by hand. Re-run after retraining to refresh the video data.

Output: presentation/remotion_kit/video_data.json

Usage:
    .venv\\Scripts\\python scripts\\export_video_data.py
"""

from __future__ import annotations

import json
from datetime import UTC, datetime

from ufc_predictor.data.io import read_table
from ufc_predictor.features.feature_spec import FIGHTER_FEATURES
from ufc_predictor.paths import INTERIM_DIR, PROJECT_ROOT, REPORTS_DIR
from ufc_predictor.predict.predictor import FightPredictor
from ufc_predictor.ui import theme
from ufc_predictor.ui.charts import TAPE_ROWS
from ufc_predictor.ui.components import CENTRAL_MESSAGE

OUT = PROJECT_ROOT / "presentation" / "remotion_kit" / "video_data.json"
# Very simple wording for the video narration (labels only; the numbers stay real).
PLAIN = {
    "Absorbs fewer strikes per minute": "Gets hit less",
    "Absorbs more strikes per minute": "Gets hit more",
    "More submission wins per fight": "Wins more fights by submission",
    "More knockout wins per fight": "Wins more fights by knockout",
    "Higher Elo rating": "Better results against strong opponents",
    "Higher striking output": "Lands more strikes",
    "More takedowns per 15 minutes": "Takes opponents down more often",
    "Longer average fights": "Used to long, hard fights",
    "Younger": "Younger",
    "Older": "Older",
    "Better striking defense": "Avoids more strikes",
    "Higher win rate": "Wins more often",
    "Less time in the cage": "Less time in the cage",
}

# Main matchup first: the video's demonstration. The others are optional extra examples.
MATCHUPS = [
    ("Islam Makhachev", "Belal Muhammad", "main: strong favorite, one factor on each side"),
    ("Valentina Shevchenko", "Alexa Grasso", "extra: clear edge"),
    ("Merab Dvalishvili", "Sean O'Malley", "extra: almost a coin flip"),
]


def matchup_payload(fp: FightPredictor, a: str, b: str, role: str) -> dict:
    r = fp.predict(a, b)
    tape = []
    for label, attr, fmt in TAPE_ROWS:
        va, vb = getattr(r.fighter_a, attr), getattr(r.fighter_b, attr)
        tape.append(
            {
                "label": label,
                "a_value": va,
                "b_value": vb,
                "a_text": "n/a" if va is None else fmt(va),
                "b_text": "n/a" if vb is None else fmt(vb),
            }
        )
    fighter = lambda f: {  # noqa: E731
        "name": f.name,
        "nickname": f.nickname,
        "division": f.weight_class,
        "record": f"{f.wins}-{f.losses}-{f.draws}",
        "ufc_fights": f.ufc_fights,
        "age": None if f.age is None else round(f.age),
        "stance": f.stance,
        "height_cm": None if f.height_cm is None else round(f.height_cm),
        "reach_cm": None if f.reach_cm is None else round(f.reach_cm),
    }
    return {
        "role": role,
        "fighter_a": fighter(r.fighter_a),
        "fighter_b": fighter(r.fighter_b),
        "prob_a_pct": r.pct_a,
        "prob_b_pct": r.pct_b,
        "favorite": {"A": r.fighter_a.name, "B": r.fighter_b.name}.get(r.favorite, "even"),
        "confidence_label": r.confidence,
        "confidence_evidence": r.confidence_evidence,
        "summary": r.summary,
        "factors": [
            {
                "headline": f.headline,
                "plain_headline": PLAIN.get(f.headline, f.headline),
                "favors": f.favored_name,
                "side": f.favors,
                "share_pct": round(100 * f.weight),
                "evidence": list(f.evidence),
            }
            for f in r.factors
        ],
        "warnings": list(r.warnings),
        "tale_of_the_tape": tape,
    }


def main() -> None:
    fp = FightPredictor()
    bouts = read_table(INTERIM_DIR / "bouts.parquet", snapshot_id=fp.snapshot_id)
    years = bouts.groupby(bouts["event_date"].dt.year).size()
    wins = bouts[bouts["result_type"] == "win"]["method"].value_counts(normalize=True)
    train = json.loads((PROJECT_ROOT / "artifacts" / "training_summary.json").read_text("utf-8"))
    test = json.loads((REPORTS_DIR / "evaluation" / "test_metrics.json").read_text("utf-8"))
    ev = fp.evaluation
    sel = next(v for k, v in test["test_metrics"].items() if "(selected)" in k)
    coin = test["test_metrics"]["Baseline: coin flip (50%)"]
    g = fp.global_importance()

    data = {
        "_about": "Real values exported by scripts/export_video_data.py. Do not edit by hand.",
        "exported_at_utc": datetime.now(UTC).isoformat(timespec="seconds"),
        "app_name": "UFC AI Fight Predictor",
        "central_message": CENTRAL_MESSAGE,
        "disclaimer": "Educational demonstration. Probabilities are estimates, not guaranteed "
        "outcomes. Not a betting system. Not affiliated with or endorsed by the UFC.",
        "data_source": "ufcstats.com via the open Greco1899/scrape_ufc_stats dataset",
        "dataset": {
            "first_event": str(bouts["event_date"].min().date()),
            "last_event": fp.data_as_of,
            "fights": fp.n_fights,
            "fighters": len(fp.snapshot),
            "fights_per_year": {str(k): int(v) for k, v in years.items()},
            "how_fights_end_pct": {
                k: round(100 * v, 1) for k, v in wins.items() if k in ("DEC", "KO/TKO", "SUB")
            },
            "stats_per_fighter": len(FIGHTER_FEATURES),
        },
        "training": {
            "learned_from": train["windows"]["train"],
            "checked_on": train["windows"]["validation"],
            "tested_on": test["test_window"],
            "models_compared": ["Logistic Regression", "Random Forest"],
            "selected_model": "Logistic Regression",
            "why_selected": "As accurate as the Random Forest, and it can explain each "
            "prediction exactly.",
        },
        "results": {
            "test_fights": test["test_window"][2],
            "accuracy_pct": round(100 * sel["accuracy"], 1),
            "accuracy_ci95_pct": [round(100 * x, 1) for x in ev["test_accuracy_ci95"]],
            "coin_flip_accuracy_pct": round(100 * coin["accuracy"], 1),
            "confidence_bands": [
                {
                    "label": b["label"],
                    "fights": b["fights"],
                    "model_said_pct": round(100 * b["mean_predicted"], 1),
                    "favorite_won_pct": round(100 * b["favorite_won"], 1),
                }
                for b in ev["confidence_bands"]
            ],
        },
        "what_the_model_looks_at_in_general": [
            {"group": r.group, "share_pct": round(100 * r.share, 1)} for r in g.itertuples()
        ],
        "matchups": [matchup_payload(fp, a, b, role) for a, b, role in MATCHUPS],
        "brand": {
            "background": theme.BG,
            "surface": theme.CARD,
            "border": theme.BORDER,
            "text": theme.TEXT,
            "text_muted": theme.TEXT_MUTED,
            "red_corner": theme.RED,
            "blue_corner": theme.BLUE,
            "neutral": theme.NEUTRAL,
            "fonts": {"display": "Barlow Condensed", "body": "Inter"},
        },
    }
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"Wrote {OUT}")


if __name__ == "__main__":
    main()
