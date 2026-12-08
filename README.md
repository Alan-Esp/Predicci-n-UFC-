# UFC AI Fight Predictor

An educational Streamlit app that uses Machine Learning to estimate each fighter's chance of
winning a hypothetical UFC fight, and explains in plain English which factors drove the estimate.

> **Machine Learning learns from historical data, identifies patterns, and uses those patterns to
> estimate the probability of future outcomes.**

**Educational demonstration, not a betting system.** Probabilities are estimates, not guaranteed
outcomes. Not affiliated with or endorsed by the UFC.

---

## 1. Overview

- **Data:** 9,013 real UFC fights (1994-03-11 → 2026-11-21) and 2,775 fighters, from ufcstats.com.
- For every historical fight, each fighter's statistics are rebuilt **using only earlier fights**, so the model never sees the future.
- A Logistic Regression and a Random Forest were compared on a chronological split. The **Logistic Regression** was selected: it was as accurate and can explain each prediction exactly.
- **Results on 1,513 unseen fights (2024–2026):** 64.8% correct winners (95% CI 62.2–67.2%), AUC 0.693, well-calibrated probabilities. When the model's favorite was above 75%, that favorite won 84% of the time.

## 2. Main features

- **Fighter search:** type any part of a name or nickname. Accents and capitals don't matter, and typos get "Did you mean…?". There is also a division filter and one-click featured matchups.
- **Fighter cards and statistics:** UFC record, KO and submission wins, significant strikes per minute, striking accuracy, takedown accuracy and defense, average fight duration, age, height, reach and stance.
- **Prediction:** win probability for each fighter, always summing to exactly 100%. It shows the favorite, a confidence level, and how often favorites at that level actually won in the test period.
- **"Why does the AI predict this?":** the factors that moved *this* prediction, computed exactly from the model, with each fighter's real values. The wording describes associations, never causes.
- **Model & data tab:** test accuracy, reliability by confidence level, data source and limitations.
- **Safety:** warnings for different divisions, limited UFC history, long inactivity and unrecorded attributes. Men-vs-women matchups are blocked. Missing or incompatible model files show instructions, never fake data.

## 3. Technologies

Python 3.12 · pandas · NumPy · scikit-learn · Streamlit · Plotly · joblib · PyArrow (Parquet) ·
PyYAML · requests. Development: pytest · ruff · matplotlib (offline report figures only).

## 4. Architecture

```
download_data.py ─► data/raw/<snapshot>/        immutable CSVs + SHA-256 manifest
audit_data.py    ─► reports/data_quality/       data-quality audit
build_dataset.py ─► data/interim/               clean tables keyed by fighter ID
                 ─► data/processed/matchups.parquet   strictly pre-fight features per fight
                 ─► artifacts/fighter_snapshot.parquet  current stats for the app
train_model.py   ─► artifacts/model_bundle.joblib       tuned + calibrated + selected model
evaluate_model.py─► reports/evaluation/                 one-time test evaluation, figures
streamlit run app.py   loads artifacts only (never trains, never downloads)
```

```
src/ufc_predictor/
  data/      download, raw loading, parsing, identity resolution, cleaning, validation
  features/  feature spec, pre-fight history, Elo, matchup differences, app snapshot
  models/    chronological splits, pipelines, calibration, metrics, training, bundle
  predict/   FightPredictor: search, stats, prediction, warnings
  explain/   per-prediction attribution and plain-English explanations
  ui/        theme, Plotly charts, HTML components, Streamlit views
app.py       Streamlit entry point
configs/default.yaml   all tunable settings (split dates, grids, seeds, pinned data commit)
```

Key design decisions are documented in `CLAUDE.md` and `DEVELOPMENT_PLAN.md`. Features are in
`FEATURES.md`, the data in `DATA_SOURCE.md` and `DATA_DICTIONARY.md`.

## 5. Dataset

- **Source:** [ufcstats.com](http://ufcstats.com), through the open
  [Greco1899/scrape_ufc_stats](https://github.com/Greco1899/scrape_ufc_stats) repository,
  **pinned to commit `35c0f2295ca3`** (2026-11-22 refresh) so results are reproducible.
- The raw data is downloaded by a script and **not redistributed** in this repository. The scraper is GPL-3.0, and no license is stated for the data itself.
- Details, coverage and known issues are in `DATA_SOURCE.md`, `DATA_DICTIONARY.md` and `reports/data_quality/audit.md`.

## 6. Installation (Windows, Python 3.12)

```
git clone <this repository>
cd "Proyecto Ingles"
py -3.12 -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt -r requirements-dev.txt
.venv\Scripts\python -m pip install -e .
```

`python` may not be on PATH on Windows; `py -3.12` is the Python launcher. Don't upgrade pip
inside the environment (it can hit a Windows file lock). On macOS/Linux use `python3.12 -m venv
.venv` and `.venv/bin/...`.

## 7. Build the data and train the model

Run once (about 10 minutes in total; training is ~7 minutes):

```
.venv\Scripts\python scripts\download_data.py     # pinned raw data (~12 MB) + hash check
.venv\Scripts\python scripts\audit_data.py        # optional: data-quality report
.venv\Scripts\python scripts\build_dataset.py     # clean tables, features, app snapshot
.venv\Scripts\python scripts\eda.py               # optional: exploratory analysis report
.venv\Scripts\python scripts\train_model.py       # tune, calibrate, select (no test data)
.venv\Scripts\python scripts\evaluate_model.py    # one-time evaluation on 2024–2026
```

`train_model.py` never reads the test period. `evaluate_model.py` is the only step that uses it.

## 8. Run the app

```
.venv\Scripts\streamlit run app.py
```

Open http://localhost:8501. The model loads once (about 0.1 s) and a prediction takes about
10 ms. Command-line alternative:

```
.venv\Scripts\python scripts\predict.py "Islam Makhachev" "Belal Muhammad"
```

## 9. Tests

```
.venv\Scripts\python -m pytest             # 181 tests (~90 s)
.venv\Scripts\python -m pytest -m "not slow"   # fast unit tests only
.venv\Scripts\ruff check .
```

They cover parsing, cleaning, **no-leakage proofs** (truncating or scrambling the future changes
no past feature), symmetry (swapping fighters reverses the probabilities exactly), calibration,
explanations, the prediction engine, search, the Streamlit UI, failure modes (missing or corrupted
files) and an end-to-end pipeline run. See `reports/testing/TESTING_REPORT.md`.

## 10. Reports

| Report | Path |
|--------|------|
| Data-quality audit | `reports/data_quality/audit.md` |
| Exploratory analysis | `reports/eda/EDA_REPORT.md` |
| Model evaluation (metrics, ROC, calibration, confusion matrix, limitations) | `reports/evaluation/MODEL_REPORT.md` |
| Testing | `reports/testing/TESTING_REPORT.md` |
| Presentation guide (English, with speaking script) | `PRESENTATION_GUIDE.md` |
| Animated slide kit for Remotion (prompt, real data, screenshots, speaker notes) | `presentation/remotion_kit/` |

## 11. Known limitations

- **UFC fights only.** Fights in other organizations are missing. The record shown is the UFC record in the dataset, and fighters with few UFC fights are judged mostly on averages.
- **Modest accuracy is expected (~65%).** Fights depend on things no dataset records, such as injuries, weight cuts, game plans or a single punch.
- **Some data can't be resolved.** 55 fights (0.6%) were excluded because a fighter's name is ambiguous or unknown in the source. Same-name fighters (e.g. two "Bruno Silva") can't be selected.
- **Physical attributes are sometimes missing.** Reach is missing for ~11% of training fights. A missing value is treated as equal for both fighters, and the app says so.
- **Hypothetical matchups extrapolate.** Cross-division or long-inactive matchups go beyond the fights the model learned from; the app shows a warning.
- **Explanations show associations, not causes.**
- **Snapshot staleness.** The data ends on 2026-11-21. Refresh by changing the pinned commit and rerunning the pipeline.
