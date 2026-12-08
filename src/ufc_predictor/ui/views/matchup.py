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
        "Choose the fighters",
        "Type a fighter's name (or nickname) and press Enter. Accents and capitals don't matter.",
    )
    divisions = [ALL, *sorted(roster["weight_class"].unique())]
    division = st.selectbox("Division (optional filter)", divisions, key="division")
    labels = {
        r.fighter_id: f"{r.name}  ·  {r.weight_class}  ·  {r.ufc_fights} UFC fights"
        for r in roster.itertuples()
    }

    col_a, col_vs, col_b = st.columns([5, 1, 5])
    with col_a:
        a_id = _corner_picker(predictor, roster, labels, division, "a", "Fighter A · red corner")
    with col_vs:
        components.vs_marker()
    with col_b:
        b_id = _corner_picker(predictor, roster, labels, division, "b", "Fighter B · blue corner")
    return a_id, b_id


def _matches(predictor: FightPredictor, roster: pd.DataFrame, query: str, division: str) -> list:
    """Fighter ids for a search query (all fighters when empty), within the division filter."""
    found = predictor.search(query, limit=200) if query.strip() else roster
    if division != ALL:
        found = found[found["weight_class"] == division]
    return found["fighter_id"].tolist()


def _on_search(predictor: FightPredictor, roster: pd.DataFrame, corner: str) -> None:
    """Pressing Enter in a search box selects the best match for that corner."""
    query = st.session_state.get(f"search_{corner}", "")
    ids = _matches(predictor, roster, query, st.session_state.get("division", ALL))
    if query.strip() and ids:
        st.session_state[f"fighter_{corner}"] = ids[0]


def _pick(corner: str, fighter_id: str) -> None:
    st.session_state[f"fighter_{corner}"] = fighter_id
    st.session_state[f"search_{corner}"] = ""


def _corner_picker(
    predictor: FightPredictor,
    roster: pd.DataFrame,
    labels: dict[str, str],
    division: str,
    corner: str,
    title: str,
) -> str | None:
    query = st.text_input(
        f"Search {title.split(' ·')[0]}",
        key=f"search_{corner}",
        placeholder="e.g. Pereira, Jon Jones, Bones…",
        on_change=_on_search,
        args=(predictor, roster, corner),
    )
    options = _matches(predictor, roster, query, division)
    if query.strip():
        if options:
            st.caption(f"{len(options)} fighter{'s' if len(options) != 1 else ''} found")
        else:
            st.warning(f"No fighter matches “{query.strip()}”.")
            for name in predictor.suggest(query):
                fid = predictor.resolve(name)
                st.button(
                    f"Did you mean {name}?",
                    key=f"sugg_{corner}_{fid}",
                    on_click=_pick,
                    args=(corner, fid),
                )
    chosen = st.session_state.get(f"fighter_{corner}")
    if chosen and chosen not in options:
        options = [chosen, *options]  # keep the current choice visible
    return st.selectbox(
        title,
        options,
        index=None,
        key=f"fighter_{corner}",
        format_func=labels.get,
        placeholder="Select a fighter…",
    )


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
