# CLAUDE.md — UFC AI Fight Predictor

Permanent rules for this project. They apply to every stage of development.
Requirements: `PROJECT_SPEC.md`. Detailed plan and stage acceptance criteria: `DEVELOPMENT_PLAN.md`.

## Project in one paragraph

This is an educational Streamlit app that estimates the probability of each of two UFC fighters winning a hypothetical fight. It uses scikit-learn models trained on real historical UFC data with strictly pre-fight features, chronological validation and calibrated probabilities. It also explains the main factors in plain language. Central message: *"Machine Learning learns from historical data, identifies patterns, and uses those patterns to estimate the probability of future outcomes."* It is **not** a betting tool.

## Workflow rules

- **Language**: talk with the user in Spanish in chat. Everything in the project (code, comments, docstrings, docs, UI text, reports, commit messages) is in English.
- Development proceeds in the stages defined in `DEVELOPMENT_PLAN.md` §12. **Stop at the end of each stage and wait for the user's approval** before starting the next.
- Each stage ends with a report: what was done, acceptance-criteria checklist (pass/fail with evidence), deviations from the plan, open questions.
- Correctness over speed. If a plan decision turns out to be wrong, stop and propose the change. Don't silently deviate.
- Never mark something "done" or "passing" without having run it. Report failures faithfully with their output.
- New dependencies beyond the approved list require user approval.

## Environment

- Windows 11. `python` is **not** on PATH. Use `py -3.12`.
- Virtualenv: `py -3.12 -m venv .venv`, then `.venv\Scripts\python -m pip install -r requirements.txt -r requirements-dev.txt`.
- Run things with `.venv\Scripts\python ...` and `.venv\Scripts\streamlit run app.py`.
- Package code lives in `src/ufc_predictor/` (src layout, installed editable with `pip install -e .`).

## Approved technology

- Runtime: Python 3.12, pandas, NumPy, scikit-learn, Streamlit, Plotly, joblib.
- Support (approval requested in plan): pyarrow, PyYAML, requests.
- Dev: pytest, ruff, matplotlib (offline EDA figures only; never imported by the app).
- Not approved yet: shap, any gradient-boosting library outside scikit-learn, any web-font CDN dependency at runtime.
- Pinned (Stage 0): pandas 3.1.2, NumPy 2.5.5, scikit-learn 1.9.1, SciPy 1.18.1, Streamlit 1.68.0, Plotly 7.2.0, joblib 1.6.0, pyarrow 26.0.1, PyYAML 6.0.4, requests 2.34.2, pytest 9.2.0, ruff 0.17.6.
- pandas 3: Copy-on-Write is always on (no chained assignment, so use `.loc` / `assign`), and the default string dtype is `str` (pyarrow-backed). Write code for these semantics.
- Don't run `pip install --upgrade pip` in the venv: on this machine it failed with a Windows file lock and corrupted pip.
- All versions are pinned exactly in `requirements*.txt`. Use the APIs of the pinned scikit-learn version (e.g. calibrate a pre-fitted model with `FrozenEstimator` + `CalibratedClassifierCV`, not the deprecated `cv="prefit"`).

## Architecture (fixed)

- Offline pipeline (CLI scripts in `scripts/`): download → clean/validate → features → train → calibrate → evaluate → artifacts.
- Online app (`app.py` + `src/ufc_predictor/ui/`) **only loads artifacts** from `artifacts/`. It never trains, never downloads, never calls the network.
- Package layers: `data/` → `features/` → `models/` → `predict/` + `explain/` → `ui/`. Dependencies point downward only. `ui/` never imports from `data/` cleaning code. Notebooks are never imported by `src/`.
- One feature implementation serves both training and inference (`features/history.py` + `features/matchup.py`). No duplicate feature logic in the UI.
- `features/feature_spec.py` (`FEATURE_SPEC`) is the single source of truth for feature names, groups, display labels, plain-English descriptions and "higher is better" direction. Models, explanations and UI all read from it.
- Configuration (split dates, filters, hyperparameter grids, Elo/shrinkage params, pinned data SHA) lives in `configs/default.yaml`. No magic numbers scattered in code.

## Data integrity rules (non-negotiable)

1. **Real data source**: the `Greco1899/scrape_ufc_stats` GitHub repository (scraped from ufcstats.com), downloaded from a **pinned commit SHA**. Every download writes `manifest.json` (URL, commit SHA, UTC timestamp, SHA-256 per file, row counts, `is_synthetic: false`).
2. `data/raw/` is **immutable**. Transformations always write new files. Raw data is git-ignored and not redistributed. The source is credited in the README and the app.
3. **Never fabricate, impute-as-real, or "fill in" UFC records.** Missing stays missing (NaN), never 0. Unknown values are labeled as unknown in the UI.
4. **Synthetic data** exists only as an explicit fallback and for tests:
   - generated only by `data/synthetic.py` / `scripts/make_synthetic_demo.py`, into `data/synthetic/`;
   - obviously fictional names ("Demo Fighter 07"), never real fighter names;
   - every derived artifact has `is_synthetic: true`. The app then shows a permanent, non-dismissible "DEMONSTRATION DATA — not real UFC records" banner;
   - never mixed with real data (enforced by assertion);
   - test fixtures in `tests/fixtures/` are hand-made, tiny and labeled as test data.
5. Fighters are keyed by `fighter_id` (ufcstats URL hash), **never by name**. Ambiguous name matches are dropped and logged to `reports/data_quality/`. Never guess.
6. Every artifact carries provenance metadata: snapshot ID, `is_synthetic`, feature-spec version, creation time, library versions. The app refuses to load mismatched artifacts.
7. Validation (`data/validate.py`) runs on every build and fails loudly. It is never bypassed to "make it work".

## Leakage rules (non-negotiable)

- A feature for a bout on date *t* may use only bouts with `event_date < t` (strictly earlier **date**). Aggregate per (fighter, date), take cumulative sums, then shift by one date-group. Never a plain row `shift(1)`.
- Career stats scraped from ufcstats fighter pages are **forbidden** as training features. Recompute everything from per-fight data.
- `WEIGHT` from `ufc_fighter_tott.csv` (current weight) is not a historical feature. Height, reach and DOB (→ age at fight date) are allowed.
- Betting odds are never used.
- Whether a profile attribute (height, reach, stance, DOB from `fighter_tott`) is missing must never be a model input. The profile is current, and missing values mark short future careers (found in the Stage 3 audit: the fighter with missing reach lost 94.8%). A missing value becomes a neutral 0 difference.
- Fighter listing order in the source leaks the winner. A/B orientation comes from a stable hash of the fight ID (`features/matchup.py`). `a_listed_side` exists only for leakage tests and is never a model input.
- ufcstats.com serves a JavaScript bot challenge. Never try to bypass it.
- Splits are by event date only: Train < Validation < Test. Never `shuffle=True`, never random K-fold. Hyperparameter search uses expanding-window CV inside Train.
- All fitted preprocessing (imputation stats, scaling, winsorizing, Elo K, shrinkage k, calibrators) is fit only on its permitted window, inside scikit-learn pipelines where possible.
- The calibrator is fit on Validation. **Test is used exactly once**, after model and calibrator are frozen. No decisions are made from Test results.
- Fighter listing order is biased. The model never sees raw order: training uses both orientations (same split), features are antisymmetric A−B differences, and outputs go through `SymmetricPredictor` (`p = ½[f(A,B) + 1 − f(B,A)]`).
- Suspiciously good results (test accuracy > ~72% or AUC > ~0.80) mean leakage until proven otherwise.
- Leakage tests (`tests/test_no_leakage.py`: truncation invariance, future perturbation, same-day isolation, hand-computed fixture, orientation antisymmetry) must always pass.

## Modeling decisions

- Target: 1 = fighter A wins. Draws and no contests are excluded as targets but still count in fighter history.
- Models: Logistic Regression (`fit_intercept=False`, scaled with `with_mean=False`) and Random Forest at minimum. HistGradientBoosting is optional.
- Baselines: constant 0.5, "more experience wins", Elo-only.
- Primary metric: log loss. Also Brier, ROC AUC, accuracy, ECE, reliability diagram, and 95% bootstrap CIs on test.
- Selection: lowest calibrated validation log loss. Within the CI, prefer the simpler, more explainable model.
- Calibration: sigmoid vs isotonic chosen on validation. Prefer sigmoid when similar. Symmetrize after calibration.
- P(A) + P(B) = 1 exactly, for every model, always (tested).
- Deployed bundle = the evaluated configuration. Inference uses the latest fighter snapshot.
- Fixed random seeds. Training is reproducible.

## Explainability rules

- LR: exact log-odds contributions (`coef × scaled value`). Tree models: "set-to-even" group attribution (neutralize a factor group's differences, measure the probability change). Global view: permutation importance on Validation.
- Explain by **factor group** (striking, grappling, experience, form, opponent quality, physical, age, activity, …), showing at most 4 in the UI.
- Language: "associated with", "the model's estimate is influenced by". **Never** causal or certain wording ("because", "causes", "guarantees", "will win"). A test enforces a banned-word list on generated narratives.
- Always show: "These are statistical associations learned from past fights, not proof of cause." and "Probabilities are estimates, not guaranteed outcomes."

## UI rules

- Dark black/charcoal background, red and white accents, modern sans typography, Plotly charts on a shared template.
- **No official UFC logos, wordmarks, octagon marks, fonts or trademarked imagery.** "UFC" appears only as a descriptive term for the data.
- Minimal jargon in the main view. Technical detail goes in "How it works" / "Model reliability".
- Always visible: data source + "data as of <date>" badge, educational / not-betting disclaimer, the central message.
- Displayed stats are labeled "UFC record / UFC stats in dataset". We don't have full professional records and never imply we do.
- Warnings for cross-division matchups, long inactivity and limited UFC history. Cross-gender matchups are blocked.
- Must work offline. Use `st.cache_resource` (model) and `st.cache_data` (snapshot). Prediction target is < 200 ms.

## Coding conventions

- Python 3.12, type hints on all public functions, `from __future__ import annotations` where useful.
- Formatting and linting: `ruff format` + `ruff check` (line length 100). Imports sorted by ruff.
- Naming: `snake_case` functions/variables, `PascalCase` classes, `UPPER_SNAKE` constants. Columns are `snake_case`. Fighter-side suffixes are `_a` / `_b`, and difference features are prefixed `d_`.
- Docstrings (Google style) on public functions, stating input/output DataFrame columns and time semantics ("uses only bouts strictly before `event_date`").
- Pure functions for transformations. I/O only in `data/io.py`, `models/bundle.py` and `scripts/`.
- Use `logging` (module-level loggers), not `print`, in library code. Scripts use `argparse`.
- No silent exception swallowing. Validation failures raise with a clear message.
- Keep `app.py` thin: layout lives in `ui/views/`, logic in `predict/` and `explain/`.
- Tests with pytest. Every parser, feature and leakage rule has a test. Run `pytest` and `ruff check .` before reporting a stage complete.
- Comments explain *why* (especially time-semantics and leakage decisions), not *what*.

## Commands (once Stage 0 exists)

```
py -3.12 -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt -r requirements-dev.txt
.venv\Scripts\python -m pip install -e .
.venv\Scripts\python scripts\download_data.py
.venv\Scripts\python scripts\audit_data.py
.venv\Scripts\python scripts\build_dataset.py
.venv\Scripts\python scripts\eda.py
.venv\Scripts\python scripts\train_model.py
.venv\Scripts\python scripts\evaluate_model.py
.venv\Scripts\python scripts\predict.py "Alex Pereira" "Jon Jones"
.venv\Scripts\python scripts\export_video_data.py
.venv\Scripts\streamlit run app.py
.venv\Scripts\python -m pytest
.venv\Scripts\ruff check .
```
