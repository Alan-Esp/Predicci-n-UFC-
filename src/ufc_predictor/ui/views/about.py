"""'How the AI works' and 'Model & data' views. Numbers come from saved evaluation artifacts."""

from __future__ import annotations

from html import escape

import streamlit as st

from ufc_predictor.predict.predictor import FightPredictor
from ufc_predictor.ui import charts, components

STEPS = [
    (
        "1",
        "Historical data",
        "Thousands of real UFC fights since 1994: who fought, who won, and "
        "round-by-round statistics.",
    ),
    (
        "2",
        "Only the past",
        "For every fight, each fighter's statistics are rebuilt using only the "
        "fights that happened before it — never the result being predicted.",
    ),
    (
        "3",
        "Find patterns",
        "The model compares the two fighters and learns which differences went "
        "together with winning in older fights.",
    ),
    (
        "4",
        "Estimate a probability",
        "For a new matchup it turns those patterns into a win "
        "probability for each fighter. It is an estimate, not a certainty.",
    ),
]


def render_how_it_works(predictor: FightPredictor) -> None:
    components.html(f'<div class="message">{escape(components.CENTRAL_MESSAGE)}</div>')
    cells = "".join(
        f'<div class="step"><i>{n}</i><b>{escape(t)}</b><p>{escape(d)}</p></div>'
        for n, t, d in STEPS
    )
    components.html(f'<div class="steps">{cells}</div>')

    components.section(
        "What the model looks at in general",
        "Share of the model's total weight across all fights. This is the general picture — "
        "it is not the explanation of any single prediction.",
    )
    g = predictor.global_importance()
    st.plotly_chart(
        charts.global_importance_chart(g["group"].tolist(), g["share"].tolist()),
        config=charts.PLOTLY_CONFIG,
        key="global",
    )

    components.section("Why probabilities, not certainties?")
    st.markdown(
        "Fights are decided by many things that no dataset records: injuries, weight cuts, "
        "game plans, a single punch. The model can only learn from patterns in past statistics, "
        "so it gives **chances**, not guarantees. A 70% favorite is expected to lose about "
        "3 times out of 10."
    )


def render_model_and_data(predictor: FightPredictor) -> None:
    ev = predictor.evaluation
    components.section(
        "How well does it work?",
        "Measured once on fights the model never saw (the most recent period).",
    )
    if ev:
        lo, hi = ev["test_accuracy_ci95"]
        label = ev.get("model_label", predictor.model.name)
        w = ev["test_window"]
        components.tiles(
            [
                (
                    "Correct winner picked",
                    f"{ev['test_accuracy']:.1%}",
                    f"95% range {lo:.0%}–{hi:.0%}, {w[2]:,} fights",
                ),
                ("Test period", f"{w[0][:4]}–{w[1][:4]}", f"{w[0]} → {w[1]}"),
                ("Coin flip would get", "≈50%", "the baseline to beat"),
                (
                    "Model",
                    label.split()[0],
                    " ".join([*label.split()[1:], "· chosen on 2022–2023 data"]),
                ),
            ]
        )
        components.section(
            "When the model is confident, is it right more often?",
            "Grouped by how strongly the model favored one fighter (test period).",
        )
        st.plotly_chart(
            charts.reliability_chart(ev["confidence_bands"]),
            config=charts.PLOTLY_CONFIG,
            key="reliability",
        )
    else:
        st.info("Evaluation results are not available. Run scripts/evaluate_model.py.")

    components.section("Data source")
    meta = predictor.model.metadata
    st.markdown(
        f"""
- **Fight data:** real historical records from [ufcstats.com](http://ufcstats.com), via the open
  [Greco1899/scrape_ufc_stats](https://github.com/Greco1899/scrape_ufc_stats) dataset
  (snapshot `{escape(predictor.snapshot_id)}`, events up to the data cut-off date).
- **Records shown are UFC records in this dataset**, not full professional records.
- **Training window:** {escape(" → ".join(meta.get("train_window", ["?", "?"])[:2]))};
  calibration window {escape(" → ".join(meta.get("calibration_window", ["?", "?"])[:2]))}.
- **Method:** {escape(predictor.model.name.replace("_", " ").title())} on differences between
  the two fighters' pre-fight statistics, chosen over a Random Forest because it was as accurate
  and can explain each prediction exactly.
"""
    )
    components.section("Limitations")
    st.markdown(
        """
- Only UFC fights are included; fighters with few UFC fights are judged mostly on averages.
- No information about injuries, weight cuts, training camps or short-notice replacements.
- Matchups across divisions, or with long-inactive fighters, go beyond the fights the model
  learned from.
- Factors are statistical associations from past fights, not proof of cause.
- **Educational demonstration — not betting advice.**
"""
    )
