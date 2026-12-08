"""UFC AI Fight Predictor - Streamlit entry point.

Run:  .venv\\Scripts\\streamlit run app.py

The app only loads artifacts produced by the offline pipeline (see README); it never trains,
downloads or invents data.
"""

from __future__ import annotations

import os
from pathlib import Path

import streamlit as st

from ufc_predictor.paths import ARTIFACTS_DIR
from ufc_predictor.predict.predictor import ArtifactsMissingError, FightPredictor
from ufc_predictor.ui import components, theme
from ufc_predictor.ui.views import about, matchup

st.set_page_config(page_title="UFC AI Fight Predictor", page_icon="🥊", layout="wide")
theme.inject_css()


# Loaded once per server process and shared by all sessions; the app never retrains.
@st.cache_resource(show_spinner="Loading the trained model and fighter statistics…")
def load_predictor(artifacts_dir: str) -> FightPredictor:
    root = Path(artifacts_dir)
    return FightPredictor(
        root / "fighter_snapshot.parquet",
        root / "model_bundle.joblib",
        root / "evaluation_summary.json",
    )


def main() -> None:
    try:
        # UFC_PREDICTOR_ARTIFACTS_DIR lets tests point the app at another artifacts folder.
        predictor = load_predictor(
            os.environ.get("UFC_PREDICTOR_ARTIFACTS_DIR", str(ARTIFACTS_DIR))
        )
    except ArtifactsMissingError as exc:
        components.html('<div class="hero-title">UFC AI <span>Fight</span> Predictor</div>')
        st.error(
            "The model and fighter statistics have not been built yet, so there is nothing real "
            "to show. Run the pipeline first:\n\n"
            "```\n.venv\\Scripts\\python scripts\\download_data.py\n"
            ".venv\\Scripts\\python scripts\\build_dataset.py\n"
            ".venv\\Scripts\\python scripts\\train_model.py\n"
            ".venv\\Scripts\\python scripts\\evaluate_model.py\n```"
        )
        st.caption(str(exc))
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
