"""Main view: choose two fighters, compare them, predict, and explain the prediction."""

from __future__ import annotations

from html import escape

import pandas as pd
import streamlit as st

from ufc_predictor.predict.predictor import FightPredictor, PredictionError, PredictionResult
from ufc_predictor.ui import charts, components

ALL = "All divisions"
# Suggested pairings for a quick demo. Only names are listed here; every statistic and
# probability shown for them comes from the data pipeline and the trained model.
FEATURED = [
    ("Alex Pereira", "Tom Aspinall", "Pereira vs Aspinall"),
    ("Islam Makhachev", "Belal Muhammad", "Makhachev vs Belal"),
    ("Merab Dvalishvili", "Sean O'Malley", "Merab vs O'Malley"),
    ("Dricus Du Plessis", "Khamzat Chimaev", "Du Plessis vs Chimaev"),
    ("Valentina Shevchenko", "Alexa Grasso", "Shevchenko vs Grasso"),
]


def _set_pair(a_id: str, b_id: str) -> None:
    st.session_state["division"] = ALL
    st.session_state["fighter_a"] = a_id
    st.session_state["fighter_b"] = b_id


def _selectors(predictor: FightPredictor, roster: pd.DataFrame) -> tuple[str | None, str | None]:
    featured = []
    for a, b, label in FEATURED:
        try:
            featured.append((predictor.resolve(a), predictor.resolve(b), label))
        except PredictionError:
            continue  # a suggested name missing from this data snapshot is simply not offered
    if featured:
        components.section("Featured matchups", "One click to load a real pairing.")
        cols = st.columns(len(featured))
        for col, (a_id, b_id, label) in zip(cols, featured, strict=True):
            col.button(
                label,
                help=f"Load {predictor.fighter_stats(a_id).name} vs "
                f"{predictor.fighter_stats(b_id).name}",
                key=f"feat_{a_id}_{b_id}",
                width="stretch",
                on_click=_set_pair,
                args=(a_id, b_id),
            )

    components.section(
        "Choose the fighters", "Type to search. Filter by division to shorten the list."
    )
    divisions = [ALL, *sorted(roster["weight_class"].unique())]
    division = st.selectbox("Division", divisions, key="division")
    pool = roster if division == ALL else roster[roster["weight_class"] == division]
    labels = {
        r.fighter_id: f"{r.name}  ·  {r.weight_class}  ·  {r.ufc_fights} UFC fights"
        for r in roster.itertuples()
    }
    options = pool["fighter_id"].tolist()
    # Keep a selected fighter available even if the division filter would hide them.
    for key in ("fighter_a", "fighter_b"):
        chosen = st.session_state.get(key)
        if chosen and chosen not in options:
            options = [chosen, *options]

    col_a, col_vs, col_b = st.columns([5, 1, 5], vertical_alignment="bottom")
    with col_a:
        a_id = st.selectbox(
            "Fighter A · red corner",
            options,
            index=None,
            key="fighter_a",
            format_func=labels.get,
            placeholder="Search a fighter…",
        )
    with col_vs:
        components.vs_marker()
    with col_b:
        b_id = st.selectbox(
            "Fighter B · blue corner",
            options,
            index=None,
            key="fighter_b",
            format_func=labels.get,
            placeholder="Search a fighter…",
        )
    return a_id, b_id


def render(predictor: FightPredictor) -> None:
    roster = predictor.fighters()
    a_id, b_id = _selectors(predictor, roster)
    if not a_id or not b_id:
        st.info("Select two fighters, or load a featured matchup, to see their statistics.")
        return
    if a_id == b_id:
        st.warning("Please choose two different fighters.")
        return

    a, b = predictor.fighter_stats(a_id), predictor.fighter_stats(b_id)
    components.section("Fighter profiles")
    col_a, col_vs, col_b = st.columns([5, 1, 5])
    with col_a:
        components.fighter_card(a, "A")
    with col_vs:
        components.vs_marker()
    with col_b:
        components.fighter_card(b, "B")

    components.section(
        "Statistical comparison",
        "UFC career statistics in the dataset. Bars are scaled to the larger value "
        "in each row; n/a means the statistic is not available.",
    )
    components.tale_of_the_tape(a, b)

    pair = (a_id, b_id)
    _, mid, _ = st.columns([1, 2, 1])
    if mid.button("Generate prediction", type="primary", width="stretch", key="predict"):
        with st.spinner("The model is analyzing both fighters' history…"):
            try:
                st.session_state["result"] = (pair, predictor.predict(a_id, b_id))
            except PredictionError as exc:
                st.session_state["result"] = (pair, exc)

    stored = st.session_state.get("result")
    if not stored or stored[0] != pair:
        st.caption("Press **Generate prediction** to run the trained model on this matchup.")
        return
    result = stored[1]
    if isinstance(result, PredictionError):
        st.warning(str(result))
        return
    _render_result(result)


def _render_result(r: PredictionResult) -> None:
    components.section("Prediction")
    with st.container(border=True):
        components.result_header(r)
        st.plotly_chart(
            charts.probability_bar(r.fighter_a, r.fighter_b, r.pct_a, r.pct_b),
            config=charts.PLOTLY_CONFIG,
            key="probbar",
        )
        components.result_footer(r)

    components.section(
        "Why does the AI predict this?",
        "The factors that moved THIS estimate, from the model's own calculation.",
    )
    components.html(f'<div class="why"><div class="why-summary">{escape(r.summary)}</div></div>')
    if r.factors:
        left, right = st.columns([6, 5])
        with left:
            st.plotly_chart(
                charts.factor_chart(list(r.factors), r.fighter_a.name, r.fighter_b.name),
                config=charts.PLOTLY_CONFIG,
                key="factors",
            )
        with right:
            components.factor_cards(list(r.factors))
    components.html(
        f'<div class="disclaimer">{escape(r.disclaimer)} Bar length shows each '
        "factor's share of the influence shown here.</div>"
    )
