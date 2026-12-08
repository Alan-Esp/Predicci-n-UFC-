"""UFC AI Fight Predictor - Streamlit entry point.

Run:  .venv\\Scripts\\streamlit run app.py

The app only loads artifacts produced by the offline pipeline (see README); it never trains,
downloads or invents data.
"""

from __future__ import annotations

import streamlit as st

from ufc_predictor.predict.predictor import FightPredictor
from ufc_predictor.ui import components, theme
from ufc_predictor.ui.views import about, matchup

st.set_page_config(page_title="UFC AI Fight Predictor", page_icon="🥊", layout="wide")
theme.inject_css()


@st.cache_resource(show_spinner="Loading the trained model and fighter statistics…")
def load_predictor() -> FightPredictor:
    return FightPredictor()


def main() -> None:
    try:
        predictor = load_predictor()
    except FileNotFoundError as exc:
        components.html('<div class="hero-title">UFC AI <span>Fight</span> Predictor</div>')
        st.error(
            "The model and fighter statistics have not been built yet, so there is nothing real "
            "to show. Run the pipeline first:\n\n"
            "```\n.venv\\Scripts\\python scripts\\download_data.py\n"
            ".venv\\Scripts\\python scripts\\build_dataset.py\n"
            ".venv\\Scripts\\python scripts\\train_model.py\n"
            ".venv\\Scripts\\python scripts\\evaluate_model.py\n```"
        )
        st.caption(f"Missing file: {exc.filename}")
        return
    except Exception as exc:  # incompatible or corrupted artifacts: never show partial data
        st.error(f"The saved model could not be loaded safely: {exc}")
        return

    roster = predictor.snapshot
    components.header(
        data_as_of=predictor.data_as_of,
        n_fights=predictor.n_fights,
        n_fighters=len(roster),
        synthetic=predictor.is_synthetic,
    )
    tab_predict, tab_how, tab_model = st.tabs(
        ["Fight predictor", "How the AI works", "Model & data"]
    )
    with tab_predict:
        matchup.render(predictor)
    with tab_how:
        about.render_how_it_works(predictor)
    with tab_model:
        about.render_model_and_data(predictor)
    components.footer()


main()
