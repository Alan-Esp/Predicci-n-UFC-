# UFC AI Fight Predictor — Development Plan

Status: **PLANNING — awaiting approval.** No application code has been written.
Source of requirements: `PROJECT_SPEC.md`. Permanent rules live in `CLAUDE.md`.

---

## 1. Requirements analysis

### 1.1 Functional requirements (from the spec)

| ID | Requirement | Spec § |
|----|-------------|--------|
| F1 | Select Fighter A and Fighter B (must be different fighters) | 3 |
| F2 | Show each fighter's statistics: name, wins/losses, KO wins, submission wins, significant strikes landed per minute, takedown accuracy, takedown defense, striking accuracy, average fight duration | 3 |
| F3 | Side-by-side comparison of the two fighters | 3 |
| F4 | Generate a prediction on demand | 3 |
| F5 | Show P(A wins) and P(B wins); they must sum to exactly 100% | 3, 5 |
| F6 | Visual probability comparison | 5 |
| F7 | Most influential factors behind the prediction | 5 |
| F8 | Short plain-language explanation of why the model favors one fighter | 5 |
| F9 | Section titled **"Why does the AI predict this?"** | 6 |
| F10 | Clear statement that outputs are probabilities, not guaranteed outcomes; educational, not for betting | 1, 5 |
| F11 | UI must distinguish real historical data from demonstration (synthetic) data | 4 |
| F12 | Central message shown in the app: *"Machine Learning learns from historical data, identifies patterns, and uses those patterns to estimate the probability of future outcomes."* | 9 |

### 1.2 Machine-learning requirements

| ID | Requirement |
|----|-------------|
| M1 | Real ML model built with scikit-learn, trained on historical UFC fight data |
| M2 | Data cleaning and preprocessing |
| M3 | Meaningful features derived from fighter statistics |
| M4 | **No data leakage**: only information available before each fight |
| M5 | Chronological train/test split |
| M6 | Compare ≥ 2 models (Logistic Regression and Random Forest, at minimum) |
| M7 | Select the best model using evaluation metrics |
| M8 | Calibrated win probabilities |
| M9 | Explanations must not claim causation unless the model analysis supports the attribution |

### 1.3 Technical / non-functional requirements

| ID | Requirement |
|----|-------------|
| T1 | Python, pandas, NumPy, scikit-learn, Streamlit, Plotly, joblib |
| T2 | Clean, modular code |
| T3 | Deliverables: source code, `requirements.txt`, dataset or download instructions, training script, app entry point, README |
| T4 | Runs locally (this machine: Windows 11, Python 3.12 via `py -3.12`) |
| T5 | Dark black/charcoal theme, red and white accents, modern typography, responsive, UFC-inspired **without** official branding |
| T6 | Live presentation: instant visual impact, simple interactions, fast execution, minimal jargon |
| T7 | Never present fabricated statistics as real UFC records |

### 1.4 Ambiguities and the decisions proposed for them

| Ambiguity | Proposed decision |
|-----------|-------------------|
| "Wins and losses": professional record or UFC record? | The chosen dataset only contains fights from UFC events listed on ufcstats.com (which include some early/partner events). The full professional record is **not** in it. The app shows the **UFC record computed from the dataset** and labels it "UFC record". |
| "Next fight": against whom, and when? | A hypothetical matchup between the two selected fighters, using each fighter's statistics as of the latest event in the data snapshot. The "data as of" date is shown in the UI. |
| Fighters from different weight classes or genders | Allowed (educational), but the UI shows a warning that the model was trained on real matchups, which almost always happen within one division. Cross-gender matchups are blocked. |
| Retired or long-inactive fighters | Allowed, but marked with "Last UFC fight: <date>". |
| Draws and no contests | Excluded as prediction targets because the model predicts two outcomes. They are still counted in each fighter's history (fight time, stats, number of fights). |
| Synthetic data | Real data is available (see §3), so synthetic data is only a **fallback and test fixture**. It is never mixed with real data, and the UI always flags it (see §3.5). |

---

## 2. Software architecture

### 2.1 Layered design

```
┌──────────────────────────────────────────────────────────────────┐
│ Presentation  (Streamlit + Plotly)        app.py, ui/            │
│   reads only: artifacts/ (model bundle, fighter snapshot, meta)  │
├──────────────────────────────────────────────────────────────────┤
│ Inference / Explainability                predict/, explain/     │
│   symmetric predictor, factor attribution, narrative generator   │
├──────────────────────────────────────────────────────────────────┤
│ Modeling (offline)                         models/               │
│   pipelines, chronological CV, selection, calibration, metrics   │
├──────────────────────────────────────────────────────────────────┤
│ Feature engineering (offline)              features/             │
│   strictly pre-fight fighter history, Elo, matchup differences   │
├──────────────────────────────────────────────────────────────────┤
│ Data (offline)                             data/                 │
│   download + manifest, parsing, cleaning, validation, identity   │
└──────────────────────────────────────────────────────────────────┘
```

Principles:
- **Offline/online split.** Downloading, cleaning, feature building, training and evaluation run as CLI scripts and write versioned artifacts. The Streamlit app only **loads** those artifacts. It never trains, never downloads, and needs no network, which keeps it fast and reliable during a live demo.
- **One source of truth for features.** The function that builds a training row from "fighter history before date *t*" also builds the inference row from "fighter history up to the latest event". This prevents training/serving skew.
- **Pure functions.** Each pipeline stage takes DataFrames and config in and returns DataFrames out. File I/O stays at the edges, in `scripts/` and `io` helpers.
- **Typed, validated boundaries.** Every table has a documented schema that is validated when it is written and when it is read.
- **Provenance everywhere.** Every artifact carries metadata: source, snapshot commit/date, SHA-256 hashes, and an `is_synthetic` flag.

### 2.2 Data flow

```
scripts/download_data.py   → data/raw/<snapshot_id>/*.csv + manifest.json   (immutable)
scripts/build_dataset.py   → data/interim/{events,bouts,bout_rounds,fighters}.parquet
                           → data/processed/fighter_fight_history.parquet  (one row per fighter per bout)
                           → data/processed/prefight_features.parquet      (one row per bout, A/B orientation)
                           → artifacts/fighter_snapshot.parquet            (current stats per fighter)
scripts/train_model.py     → artifacts/model_bundle.joblib + artifacts/model_metadata.json
scripts/evaluate_model.py  → reports/evaluation/*.json, *.html (Plotly), model_card.md
streamlit run app.py       → loads artifacts/ only
```

---

## 3. Data

### 3.1 Candidate datasets

| Dataset | Content | Pros | Cons / limitations | Verdict |
|---------|---------|------|--------------------|---------|
| **Greco1899/scrape_ufc_stats** (GitHub, scraped from ufcstats.com, refreshed daily per its README) | `ufc_event_details.csv` (EVENT, URL, DATE, LOCATION); `ufc_fight_results.csv` (EVENT, BOUT, OUTCOME, WEIGHTCLASS, METHOD, ROUND, TIME, TIME FORMAT, REFEREE, DETAILS, URL); `ufc_fight_stats.csv` (per fighter **per round**: KD, SIG.STR., SIG.STR. %, TOTAL STR., TD, TD %, SUB.ATT, REV., CTRL, HEAD, BODY, LEG, DISTANCE, CLINCH, GROUND); `ufc_fight_details.csv`; `ufc_fighter_details.csv` (FIRST, LAST, NICKNAME, URL); `ufc_fighter_tott.csv` (FIGHTER, HEIGHT, WEIGHT, REACH, STANCE, DOB, URL) | Raw **per-fight** stats, so we can compute pre-fight aggregates ourselves. Current (latest event 2026-11-21 at check time). Covers 1994 onward. | Fight rows identify fighters by **name**, not ID. Text formats ("X of Y", "---", "--", trailing spaces, mixed `0`/`0.0`). Early events lack detailed stats. Repo is GPL-3.0; the license of the scraped ufcstats data is not stated. | **Primary source** |
| Kaggle "UFC-Fight historical data from 1993 to 2021" (Rajeev Warrier) | raw fight totals plus a preprocessed `data.csv` | Widely used | Stops in 2021. Preprocessed averages have undocumented time semantics. | Not used |
| Kaggle "Ultimate UFC Dataset" (mdabbert) | Pre-fight stats and **betting odds** | Odds make a strong benchmark | Pre-fight computation is not reproducible by us. Betting focus conflicts with the spec's "not a betting system". Update cadence is uncertain. | Not used. Odds are explicitly excluded from features. |
| ufcstats.com **career** stats (fighter pages: SLpM, Str. Acc., TD Def., etc.) | Current career aggregates | Easy | **Leakage**: these include every fight up to today, so using them for historical training rows leaks the future. | **Forbidden as training features**. We recompute equivalents per date. |

Verified on 2026-12-08: the five CSV headers above were read from the repository's raw files. Still to verify in Stage 1: the columns of `ufc_fight_details.csv`, the full-file row counts, and the latest commit SHA.

### 3.2 Known limitations of the data (to be documented in README and model card)

1. **UFC-only history.** Pre-UFC fights (regional, Bellator, PFL, etc.) are missing. Debut fighters have no in-dataset history, so predictions for them depend mostly on physical attributes and age.
2. **Static fighter attributes.** Height, reach and date of birth are fine to use, since they don't change or the change is derivable. `WEIGHT` in `ufc_fighter_tott.csv` is the *current* listed weight and is **not** used as a historical feature. Reach is missing for many older fighters.
3. **Identity resolution.** Fight results and stats reference fighters by name. Some fighters share a name. Stage 1 must measure this and pick a resolution strategy (see §3.4).
4. **Early-era sparsity.** Before roughly 2001 (pre-unified-rules era), round-level stats are often missing and formats differ, e.g. "No Time Limit". Those fights still feed fighter history where usable, but are excluded as training rows (see §6.1).
5. **Corner/order bias.** The order of the two fighters in the BOUT string is not random (historically the listing order correlates with the result or with the "A-side"). The model must never see raw order. See §5.4.
6. **Survivorship and selection.** Matchups are made by matchmakers, not at random, and odds are not used. The model learns "who wins among fights that were booked", which is the correct population for our use case.
7. **Judging subjectivity.** Decision outcomes add irreducible noise. A realistic ceiling for pre-fight accuracy in public literature is roughly 60–70%.
8. **Snapshot staleness.** Predictions reflect data as of the snapshot date, which is shown in the UI.

### 3.3 Acquisition and provenance

- `scripts/download_data.py` downloads the CSVs from a **pinned commit SHA** (raw.githubusercontent.com/…/<sha>/…). Pinning by SHA is the only way to make the dataset reproducible.
- It writes `data/raw/<snapshot_id>/` plus a `manifest.json` containing source URL, commit SHA, download timestamp (UTC), per-file SHA-256, row counts and the `is_synthetic: false` flag.
- Raw files are **immutable**. Every transformation writes to new locations.
- `data/raw/` is git-ignored. The README explains how to download it. This respects the data's unclear licensing (we cite the source and don't redistribute it).
- A `--sha` CLI option allows a deliberate refresh. Changing the snapshot invalidates all downstream artifacts; their metadata records the snapshot ID and the app shows it.

### 3.4 Cleaning and canonical tables (Stage 2)

Parsing rules (all in `data/parsing.py`, each unit-tested):
- Trim all string fields. Normalize Unicode (NFKC) and whitespace.
- `"X of Y"` → two integer columns `*_landed`, `*_attempted`.
- `"44%"` → 0.44. `"---"`, `"--"` and empty → NaN. **Never 0**, because missing and zero are different things.
- `"M:SS"` → seconds (control time, finish time).
- `TIME FORMAT` → a list of round lengths, e.g. "5 Rnd (5-5-5-5-5)" → [300]*5, "1 Rnd + OT (12-3)" → [720, 180], "No Time Limit" → open-ended. **Fight duration** = sum of the completed rounds + finish time in the last round.
- `OUTCOME` "W/L" / "L/W" / "D/D" / "NC/NC" → winner side or draw/NC.
- `METHOD` → normalized categories: `KO/TKO`, `SUB`, `U-DEC`, `S-DEC`, `M-DEC`, `DQ`, `OVERTURNED`, `CNC`, `OTHER`. `KO/TKO` includes doctor stoppage, following the ufcstats convention ("TKO - Doctor's Stoppage").
- Heights `5' 11"` → cm, reach `72"` → cm, DOB → date.
- `KD`, `SUB.ATT`, `REV.` → nullable integers, whether written as `0` or `0.0`.

Identity resolution (decided in Stage 1 from evidence, implemented in Stage 2):
1. Build the name → fighter-URL map from `ufc_fighter_details.csv`, using `FIRST + " " + LAST` with single-name fighters handled.
2. If `ufc_fight_details.csv` or the fight URL leads to per-fighter URLs, use them as the identity key. This is preferred.
3. Otherwise, for **duplicate names**, disambiguate with weight class, fight date range and DOB plausibility. Any bout that can't be resolved unambiguously is **dropped and logged** (`reports/data_quality/unresolved_bouts.csv`). A wrong merge would silently corrupt fighter histories, so dropping is safer.
4. Every fighter in canonical tables is keyed by `fighter_id` (the ufcstats URL hash), never by name.

Canonical tables:
- `events(event_id, event_name, event_date, location)`
- `bouts(bout_id, event_id, event_date, fighter_1_id, fighter_2_id, winner_id|NULL, result_type{win,draw,nc}, method, finish_round, finish_time_s, duration_s, scheduled_rounds, weight_class, is_title_bout, gender)`
- `bout_rounds(bout_id, round, fighter_id, kd, sig_landed, sig_att, total_landed, total_att, td_landed, td_att, sub_att, rev, ctrl_s, head_*, body_*, leg_*, distance_*, clinch_*, ground_*)`
- `fighters(fighter_id, name, nickname, height_cm, reach_cm, stance, dob)`

Validation (`data/validate.py`, run after every build, which fails loudly):
- Primary keys are unique. Every foreign key resolves.
- Each bout has exactly 2 distinct fighters. A fighter appears at most once per event (exceptions in early tournament events are explicitly allow-listed).
- `landed ≤ attempted`. Percentages lie in [0, 1]. Durations lie in (0, scheduled max]. Round count ≤ scheduled rounds.
- The sum of round stats matches fight totals where both exist (tolerance logged).
- Event dates are not in the future relative to the snapshot.
- A data-quality report is written to `reports/data_quality/`, covering row counts, missingness by year, dropped rows and reasons.

### 3.5 Synthetic (demonstration) data policy

- Lives only in `src/ufc_predictor/data/synthetic.py` and `data/synthetic/`.
- Used **only** when the real snapshot is missing (explicit `--synthetic` flag, never automatic in training) and in automated tests.
- Fighter names are obviously fictional (e.g. "Demo Fighter 07"), never real names.
- Every artifact built from it has `is_synthetic: true` in its metadata. The app shows a persistent, non-dismissible banner: **"DEMONSTRATION DATA — not real UFC records"**, and the "Real historical data" badge is hidden.
- Real and synthetic data are never combined in one table or artifact (an assertion enforces this).

---

## 4. Pre-fight fighter statistics (no-leakage computation)

### 4.1 Core rule

For a bout on date *t*, **every** feature for a fighter is computed using only bouts with `event_date < t` (strictly earlier **date**, not earlier row). Using the date rather than row order matters because:
- fights on the same card happen on the same date and their in-file order is arbitrary, and
- early tournament events had fighters fight more than once in one night. Same-day results are excluded from each other's features.

### 4.2 Implementation

1. Build `fighter_fight_history`: one row per (fighter, bout) holding that fighter's own and opponent's per-fight totals (from summed rounds), result, method, duration and opponent ID.
2. Sort by `(fighter_id, event_date, bout_id)`.
3. For each fighter, compute cumulative sums of the counting stats (fights, wins, KO wins, sub wins, sig strikes landed/attempted, absorbed, TD landed/attempted, opponents' TD attempts and landings, seconds fought, control seconds, …).
4. **Shift so each row sees only strictly earlier dates.** Aggregate per (fighter, date) first, take cumulative sums over dates, then shift by one date-group and join back to bouts. This handles same-date multiple fights correctly. Do **not** use a plain `shift(1)` on bout rows.
5. Derive rates from the pre-fight cumulative sums:

| Display / feature | Pre-fight definition |
|-------------------|----------------------|
| UFC wins, losses, draws | counts over prior bouts |
| KO/TKO wins, submission wins | counts over prior wins by that method |
| Sig. strikes landed per minute (SLpM) | Σ sig landed / (Σ seconds fought / 60) |
| Sig. strikes absorbed per minute (SApM) | Σ opponent sig landed / minutes |
| Striking accuracy | Σ sig landed / Σ sig attempted |
| Striking defense | 1 − Σ opp sig landed / Σ opp sig attempted |
| Takedown accuracy | Σ TD landed / Σ TD attempted |
| Takedown defense | 1 − Σ opp TD landed / Σ opp TD attempted |
| Takedowns per 15 min, submission attempts per 15 min, knockdowns per 15 min | Σ / (minutes / 15) |
| Control time share | Σ ctrl s / Σ seconds fought |
| Average fight duration | Σ seconds fought / number of fights |
| Experience | number of prior UFC fights, total minutes |
| Form | win rate over the last 3 fights, current win/loss streak |
| Durability | number of prior KO/TKO losses |
| Activity | days since previous fight |
| Age | (t − DOB) in years |
| Physical | height, reach (static) |

6. **Small-sample shrinkage.** Rates with small denominators (for example, TD accuracy from 2 attempts) are shrunk toward a prior using pseudo-counts: `(x + k·μ) / (n + k)`. The prior mean μ is the **expanding league average up to the previous date**, which is also computed without future data. *k* is set in config and tuned only on training folds.
7. **Elo rating** (sequential over events in date order): each fighter's pre-fight rating is recorded *before* the update for that event. The K-factor and initial rating are config values, and the K-factor is tuned on training folds only. Draws are half-points and NC are ignored. **Strength of schedule** = mean pre-fight Elo of past opponents, and of past opponents beaten. This implements "historical performance against comparable opponents" from spec §6 with a leak-free definition.
8. Debut fighters: count features are 0 and rate features are NaN, plus `is_debut = 1`.

### 4.3 Current snapshot (used by the app)

The same functions, evaluated "as of the day after the last event in the snapshot", produce `artifacts/fighter_snapshot.parquet`: one row per fighter with both the **display stats** (unshrunk, matching what fans expect) and the **model features**. The UI labels these stats "UFC career stats in dataset as of <date>".

### 4.4 Leakage tests (mandatory, `tests/test_no_leakage.py`)

- **Truncation invariance**: features for bouts on date *t* are identical whether the input data is the full dataset or the dataset truncated to `event_date ≤ t`. This runs on a sample of dates.
- **Future perturbation**: randomly altering all bouts after *t* doesn't change any feature at *t*.
- **Same-day isolation**: fabricated fixture with two same-day fights for one fighter → neither sees the other.
- **Hand-computed fixture**: a 3-fighter, ~6-bout fixture (clearly labeled test data) with expected features computed by hand.
- **Orientation invariance**: swapping A/B negates all difference features and maps P → 1 − P.

---

## 5. Preprocessing and feature engineering

### 5.1 Matchup representation

Each bout becomes one matchup row with features for fighter A and fighter B. The model consumes:
- **Difference features** `d_x = x_A − x_B` for every fighter feature (striking, grappling, experience, form, durability, Elo, strength of schedule, age, height, reach, activity).
- **Antisymmetric indicators**: `is_debut_A − is_debut_B`, and stance matchup encoded antisymmetrically (e.g. `southpaw_A − southpaw_B`).
- **Symmetric context features** such as weight-class group, scheduled rounds and title bout are **excluded from the main model**. Symmetric features can't favor either side, and in a linear model without an intercept they contribute nothing. Including them only in interactions adds complexity with little benefit for this project. They may be revisited in Stage 4 if validation shows a gain; this would be documented.

### 5.2 Target

`y = 1` if fighter A won, `0` if fighter B won. Draws and NC are excluded from training and evaluation rows (and counted, as described in §4).

### 5.3 Training-row filters (decided from the Stage 1 audit, defaults below)

- `event_date ≥ 2005-01-01` (stats completeness; final cutoff chosen from the missingness-by-year audit and justified in writing).
- Both fighters resolved to IDs. Result is a win/loss (DQ included as a win). `OVERTURNED` results use the official final result, or are excluded if it's NC.
- Fights where both fighters debut are kept: the model must learn to handle them because the app will see them.

### 5.4 Orientation handling (corner/order bias)

- During training, each bout appears **twice**, in both orientations (A,B,y) and (B,A,1−y). Both copies are always in the **same split**, because splitting is by date (see §7).
- With antisymmetric features and **no intercept** (Logistic Regression), P(A beats B) = 1 − P(B beats A) exactly.
- For models without that property (Random Forest, gradient boosting), and after calibration, the final predictor is wrapped in a `SymmetricPredictor`: `p = ½ [f(A,B) + 1 − f(B,A)]`. This guarantees the spec's "sum to 100%" rule and order invariance for every model.
- Evaluation metrics are computed on **one row per bout**, using a seeded random orientation so the bout isn't double-counted.

### 5.5 Preprocessing pipeline (scikit-learn, fit on training data only)

`Pipeline([ColumnTransformer(imputation + missing-indicators), scaler (LR only), estimator])`
- Imputation: NaN difference features → 0 ("no information favoring either side"), plus antisymmetric missing indicators where informative (e.g. reach missing). Rule fixed in code; no statistics learned from test data.
- Scaling: `StandardScaler(with_mean=False)` for LR. Centering would break antisymmetry; with antisymmetric doubled data the mean is 0 anyway.
- Outlier handling: winsorize rate features at percentiles **computed on the training window only** (implemented as a fitted transformer inside the pipeline).
- All preprocessing lives **inside** the pipeline, so CV folds and calibration never see statistics from outside their fit window.

### 5.6 Feature-set hygiene

- A single declarative `FEATURE_SPEC` (name, group, display label, plain-English description, direction of "better") drives the model, the explanations and the UI labels.
- Highly collinear features (|ρ| > 0.9 on training data) are reviewed and pruned. This also keeps explanations honest.

---

## 6. Training and evaluation strategy

### 6.1 Chronological split (proposed; final dates confirmed after the Stage 1 audit)

| Split | Event dates | Purpose |
|-------|-------------|---------|
| Train | 2005-01-01 → 2021-12-31 | Fit models; expanding-window CV for hyperparameters |
| Validation | 2022-01-01 → 2023-12-31 | Model selection **and** calibration fitting |
| Test | 2024-01-01 → snapshot end (~3 years, roughly 1,400+ bouts) | Touched **once**, after the model and calibrator are frozen |

Features for every split use full prior history, including pre-2005 bouts, because history is "available before the fight". Only *training rows* are filtered.

### 6.2 Hyperparameter tuning

Expanding-window CV inside the training window, with folds by calendar year: e.g. train ≤ 2015 → validate 2016, …, train ≤ 2020 → validate 2021. Small, deliberate grids:
- Logistic Regression (`fit_intercept=False`): C ∈ log-grid, L2 penalty.
- Random Forest: n_estimators, max_depth, min_samples_leaf, max_features. Shallow-to-moderate trees, because the data is small and noisy.
- Optional third model: `HistGradientBoostingClassifier`, if time allows (the spec's minimum is two).
- Feature-engineering hyperparameters (Elo K, shrinkage k) are tuned the same way, within training folds only.

### 6.3 Baselines (all models must be compared against them)

1. Constant 0.5 (log loss = ln 2 ≈ 0.693).
2. "More UFC experience wins".
3. Elo-only logistic model.

### 6.4 Metrics

- **Primary**: log loss, because the product is a probability.
- Secondary: Brier score, ROC AUC, accuracy, expected calibration error (ECE, 10 equal-frequency bins), reliability diagram.
- Uncertainty: 95% bootstrap confidence intervals (resampling bouts, 1,000 replicates) on test metrics.
- **Selection rule**: lowest validation log loss after calibration. Ties within the CI go to the simpler, more explainable model (Logistic Regression).
- **Leakage sanity check**: test accuracy above ~72% or AUC above ~0.80 triggers a mandatory leakage investigation before results are accepted. These numbers exceed published pre-fight benchmarks for this problem.

### 6.5 Final artifact

The deployed bundle is exactly the evaluated configuration: base model fit on Train, calibrator fit on Validation, metrics from Test. Inference still uses the **latest** fighter stats, so the model doesn't need refitting to know about recent fights. A refit on all data is an optional, documented step. Its metrics would be unverified, so it isn't the default.

`model_bundle.joblib` contains: the pipeline, calibrator, `SymmetricPredictor` wrapper, `FEATURE_SPEC` version, sklearn version, snapshot ID and training date. `model_metadata.json` contains: the model comparison table, test metrics with CIs, split dates, `is_synthetic`, and data hashes. The app refuses to load a bundle whose feature-spec version or snapshot ID doesn't match the fighter snapshot.

---

## 7. How chronological validation prevents leakage

Leakage can enter at four levels. Each has its own guard:

| Level | Risk | Guard |
|-------|------|-------|
| Feature values | A fighter's stats include the fight being predicted or later fights | Strict `< t` date-based cumulative computation (§4), plus truncation/perturbation tests |
| Population | Career snapshot stats (ufcstats fighter pages) used for old fights | Forbidden. Only our own time-indexed recomputation is used |
| Split | Random K-fold lets the model learn from 2023 fights to predict 2019 fights, and both orientations of one bout could straddle folds | Splits by event date only; both orientation copies share a date and therefore a split. No `shuffle=True` anywhere |
| Fitted preprocessing | Scaler, imputer, winsorizer, calibrator or Elo K/shrinkage fit on data that includes evaluation periods | Everything is fitted inside a pipeline on the fit window. The calibrator is fit on Validation, which comes after Train. Test is never used for fitting or selection |

Additional guard: `tests/test_splits.py` asserts `max(train.date) < min(val.date) ≤ max(val.date) < min(test.date)`, and that no bout ID appears in two splits.

---

## 8. Probability calibration

- **Why**: Random Forest probabilities are typically under-confident near the extremes, and regularized LR can be miscalibrated. The app's main output is a percentage, so it must mean what it says: among fights where the app says 70%, the favored fighter should win about 70% of the time.
- **Method**: fit the base model on Train. Wrap it with scikit-learn's calibration API in "pre-fitted/frozen estimator" mode, using the form supported by the pinned scikit-learn version (`FrozenEstimator` + `CalibratedClassifierCV` in sklearn ≥ 1.6; `cv="prefit"` is deprecated). Fit the calibrator on Validation.
- **Candidates**: sigmoid (Platt) and isotonic. Isotonic needs more data (~1,000+ calibration rows) and may overfit. The choice is made by log loss on a held-out part of Validation (later half by date), or by expanding-window CV inside Validation. If both perform similarly, sigmoid is preferred.
- **Symmetry**: calibration has an intercept, which could break P(A) + P(B) = 1. The `SymmetricPredictor` wrapper is applied **after** calibration, so the final output is exactly complementary.
- **Reporting**: reliability diagrams for each model, before and after calibration, on Validation and Test; ECE and Brier score. These are shown in an expandable "How reliable is the model?" panel in the app, in simple language.

---

## 9. Explainable AI ("Why does the AI predict this?")

### 9.1 Method

The method depends on the selected model, but both versions share one output format: `[(factor_group, signed_contribution, favored_fighter, human_sentence)]`.

- **If Logistic Regression is selected** (exact): contribution of feature *j* = `coef_j × scaled(d_x_j)` in log-odds. This is an exact additive decomposition of the model's score. Calibration with sigmoid is a monotonic transform, so the ranking and direction of contributions are preserved. Magnitudes are reported in log-odds or as relative shares, not as percentage points.
- **If a tree model is selected** (model-agnostic, approximate): **"set-to-even" attribution**. For each factor group *g*, recompute the calibrated, symmetrized probability with the group's difference features set to 0 ("as if both fighters were equal on this factor"). Contribution = P(full) − P(group neutralized). It is cheap (≤ ~8 groups × 2 orientations) and has an intuitive meaning. Caveat, stated in the docs: contributions don't sum exactly to the total, and correlated groups share credit.
- *Optional*: SHAP (`shap` library), only if approved as an added dependency, since it's not in the spec's technology list.

### 9.2 Factor groups (to reduce credit-splitting among correlated features)

Striking output, Striking defense, Grappling / takedowns, Takedown defense, Finishing power (KO/sub), Experience, Recent form, Opponent quality (Elo/SoS), Physical (height/reach), Age, Activity.

### 9.3 Language rules

- Template sentences come from `FEATURE_SPEC` and actual values, e.g. "**Better takedown defense**: Fighter A stops 82% of takedown attempts vs. 64% for Fighter B. The model links this to a higher chance of winning."
- Always use "the model's estimate is influenced by / associated with", never "because X will win" or "X causes".
- Show only factors whose contribution is above a small threshold, at most 4 for presentation clarity.
- The summary sentence states the favored fighter and confidence band (e.g. 50–55% "close to a coin flip", 55–65% "slight edge", 65–75% "clear edge", >75% "strong favorite").
- A global view ("What the model looks at in general") uses permutation importance on Validation (log-loss scoring) for any model. Standardized coefficients may be added for LR.
- Standing disclaimer: "These are statistical associations learned from past fights, not proof of cause."

---

## 10. Streamlit dashboard architecture

### 10.1 Structure

Single-page app for the live demo (no navigation to get lost in), with top-level tabs:
1. **Matchup** (default): fighter selectors → tale-of-the-tape comparison → **Predict** button → probability display → "Why does the AI predict this?"
2. **How it works**: the central message, a 4-step visual (Historical data → Patterns → Model → Probability), data source and snapshot date, and the model comparison table in plain language.
3. **Model reliability** (expander or tab): calibration chart and test accuracy with CI, plus a one-line explanation of each.

### 10.2 Components

| Component | Implementation |
|-----------|----------------|
| Header | App title, tagline (central message), "Real historical data · as of <date>" badge or synthetic banner |
| Fighter selectors | `st.selectbox` with search. Optional weight-class filter. Same-fighter selection prevented. "Featured matchups" quick buttons for a smooth demo |
| Fighter cards | Name, UFC record W-L-D, KO wins, Sub wins, SLpM, striking accuracy, TD accuracy, TD defense, avg fight duration (mm:ss), last fight date. Red accent for A, white/silver for B |
| Comparison chart | Plotly horizontal mirrored bars (tale of the tape) with normalized scales and raw values in labels |
| Probability display | Large percentages and a single split bar (A red / B white) summing to 100%. Plain-language confidence band |
| Why panel | Diverging horizontal bar of top factor contributions (toward A or B) + 2–4 generated sentences + disclaimer |
| Warnings | Cross-division, long inactivity, debut / low sample ("limited UFC history, less reliable estimate") |
| Footer | "Educational demonstration — not betting advice. Probabilities are estimates, not guarantees." Data source citation |

### 10.3 Theme and UX

- `.streamlit/config.toml`: `base="dark"`, background `#0B0B0D`, secondary background `#1A1A1F` (charcoal), primary `#D20A0A`-family red, text `#F5F5F5`.
- Injected CSS (in `ui/theme.py`) for cards, typography, spacing and hiding Streamlit chrome. Font stack: Inter/"Segoe UI"/system sans with a condensed display face for numbers. The app must look right **offline**, so no runtime dependency on web fonts; they're a progressive enhancement only.
- Shared Plotly template (`ui/charts.py`): transparent backgrounds, consistent palette and fonts, no gridline clutter.
- No official UFC logos, octagon trademarks, fonts or wordmarks. "UFC" appears only as a descriptive term for the data.
- Responsive: `st.columns` collapse on narrow widths, and charts use `use_container_width`. Tested at 1920×1080 (projector) and ~390px width.

### 10.4 Performance

- `@st.cache_resource` for the model bundle, `@st.cache_data` for the fighter snapshot.
- Inference is one feature-row build from the precomputed snapshot plus two model calls (symmetrization) plus attribution, with a target of **< 200 ms** per prediction on this machine. App cold start target is < 5 s.
- No network calls at runtime.

---

## 11. Directory and file structure

```
Proyecto Ingles/
├── PROJECT_SPEC.md
├── DEVELOPMENT_PLAN.md
├── CLAUDE.md
├── README.md
├── requirements.txt              # pinned runtime deps
├── requirements-dev.txt          # pytest, ruff, (mypy)
├── pyproject.toml                # package metadata, ruff/pytest config
├── .gitignore
├── .streamlit/
│   └── config.toml               # dark theme
├── app.py                        # Streamlit entry point (thin)
├── configs/
│   └── default.yaml              # split dates, filters, hyperparameter grids, Elo/shrinkage params, snapshot SHA
├── scripts/
│   ├── download_data.py
│   ├── build_dataset.py
│   ├── train_model.py
│   ├── evaluate_model.py
│   └── make_synthetic_demo.py    # explicit, flagged fallback only
├── src/ufc_predictor/
│   ├── __init__.py
│   ├── config.py                 # typed config loading
│   ├── paths.py
│   ├── data/
│   │   ├── download.py           # pinned-SHA download + manifest
│   │   ├── parsing.py            # "X of Y", times, heights, outcomes, methods
│   │   ├── identity.py           # name → fighter_id resolution
│   │   ├── clean.py              # raw → canonical tables
│   │   ├── validate.py           # schema + integrity checks
│   │   ├── synthetic.py          # flagged demo data generator
│   │   └── io.py                 # parquet/json read/write with metadata
│   ├── features/
│   │   ├── feature_spec.py       # FEATURE_SPEC: names, groups, labels, descriptions
│   │   ├── history.py            # per-fighter strictly-prior aggregates
│   │   ├── elo.py                # sequential pre-fight Elo + strength of schedule
│   │   ├── matchup.py            # A/B difference rows, orientation augmentation
│   │   └── snapshot.py           # current fighter stats for the app
│   ├── models/
│   │   ├── pipelines.py          # LR / RF (/HGB) pipelines
│   │   ├── splits.py             # chronological splits + expanding-window CV
│   │   ├── symmetric.py          # SymmetricPredictor wrapper
│   │   ├── calibration.py
│   │   ├── metrics.py            # log loss, Brier, AUC, ECE, bootstrap CIs
│   │   ├── baselines.py
│   │   ├── train.py              # orchestration: tune, select, calibrate
│   │   └── bundle.py             # save/load artifact + compatibility checks
│   ├── predict/
│   │   └── predictor.py          # public API: predict_matchup(a_id, b_id) → result
│   ├── explain/
│   │   ├── attribution.py        # LR exact / set-to-even attribution
│   │   ├── global_importance.py  # permutation importance
│   │   └── narrative.py          # plain-English sentences, confidence bands
│   └── ui/
│       ├── theme.py              # CSS injection, colors
│       ├── charts.py             # Plotly figures + template
│       ├── components.py         # fighter card, probability bar, warnings, banners
│       └── views/
│           ├── matchup.py
│           ├── how_it_works.py
│           └── reliability.py
├── data/                         # git-ignored except .gitkeep
│   ├── raw/<snapshot_id>/        # immutable downloads + manifest.json
│   ├── interim/
│   ├── processed/
│   └── synthetic/
├── artifacts/                    # model_bundle.joblib, model_metadata.json, fighter_snapshot.parquet
├── reports/
│   ├── data_quality/
│   └── evaluation/               # metrics json, reliability/importance figures, model_card.md
├── notebooks/                    # exploration only; never imported by src
└── tests/
    ├── fixtures/                 # tiny, clearly labeled hand-made test data
    ├── test_parsing.py
    ├── test_identity.py
    ├── test_validate.py
    ├── test_history.py
    ├── test_no_leakage.py
    ├── test_elo.py
    ├── test_matchup_symmetry.py
    ├── test_splits.py
    ├── test_calibration.py
    ├── test_predictor.py
    ├── test_narrative.py
    └── test_app_smoke.py         # streamlit.testing AppTest
```

Dependencies beyond the spec's list, which need your approval: `pyarrow` (Parquet I/O), `PyYAML` (config), `requests` (download), `pytest` and `ruff` (dev only). Optional: `shap`.

---

## 12. Development stages and acceptance criteria

Each stage ends with a short report and **a stop for your approval**.

### Stage 0 — Project scaffolding
Work: Python 3.12 venv (`py -3.12 -m venv .venv`), directory skeleton, `pyproject.toml`, pinned `requirements*.txt` (exact versions frozen after install), ruff + pytest config, `.gitignore`, `git init`, config loader, paths module.
**Acceptance**
- `pip install -r requirements.txt -r requirements-dev.txt` succeeds in a clean venv.
- `pytest` runs (0 tests or placeholders pass) and `ruff check .` is clean.
- `python -c "import ufc_predictor"` works. The config loads and validates.

### Stage 1 — Data acquisition and audit
Work: `download_data.py` with a pinned SHA and manifest. Audit notebook/report: row counts, date range, missingness by year and column, duplicate names, format anomalies, outcome/method distributions, listing-order vs. winner rate, columns of `ufc_fight_details.csv`.
**Acceptance**
- Raw files and `manifest.json` (SHA-256, commit SHA, timestamp) exist. A re-run with the same SHA produces identical hashes.
- `reports/data_quality/audit.md` documents every limitation in §3.2 with numbers.
- Written decisions with justification: identity-resolution strategy, training start date, final split dates.
- No data invented. Any gap is reported, not filled.

### Stage 2 — Cleaning, canonical tables, synthetic fallback
Work: `parsing.py`, `identity.py`, `clean.py`, `validate.py`, `io.py`, `synthetic.py`.
**Acceptance**
- Every parsing rule in §3.4 has unit tests, including edge cases (`---`, `--`, `0.0`, OT formats, single names, trailing spaces).
- `build_dataset.py` (stage 1 part) produces the 4 canonical tables, and all validation checks pass.
- Unresolved or dropped bouts are logged with reasons. The drop rate is reported and is < 2% of post-2005 bouts, or else it's escalated to you.
- Spot check: 10 randomly chosen bouts manually compared against their ufcstats.com pages (by you or documented by me via the URLs), all matching.
- Synthetic generator output carries `is_synthetic=true`, and an assertion prevents mixing it with real data.

### Stage 3 — Pre-fight features
Work: `history.py`, `elo.py`, `feature_spec.py`, `matchup.py`, `snapshot.py`.
**Acceptance**
- All leakage tests in §4.4 pass (truncation invariance, future perturbation, same-day isolation, hand-computed fixture, orientation antisymmetry).
- Snapshot stats for 5 well-known fighters roughly agree with their ufcstats career pages. Differences are explained (e.g. ufcstats counts some non-UFC events, or rounding).
- Elo: the sum of rating changes per bout is 0. The pre-fight rating doesn't depend on the bout's own result (test).
- Feature table documented: every feature has a label, group, description and direction.

### Stage 4 — Model training and selection
Work: `splits.py`, `pipelines.py`, `baselines.py`, `metrics.py`, `train.py`, `train_model.py`.
**Acceptance**
- Split test passes (disjoint, ordered, no bout in two splits).
- Both LR and RF are tuned with expanding-window CV on Train only. Baselines are reported.
- The comparison table (validation log loss, Brier, AUC, accuracy, ECE) is saved. The best model beats the 0.5 baseline and the experience baseline on validation log loss.
- Leakage sanity bounds (§6.4) are respected, or a documented investigation is done.
- Training is reproducible: fixed seeds, and identical metrics on re-run.

### Stage 5 — Calibration and final test evaluation
Work: `calibration.py`, `symmetric.py`, `bundle.py`, `evaluate_model.py`, `model_card.md`.
**Acceptance**
- The calibration method is chosen on validation data only. Reliability diagrams before and after are produced.
- Test evaluated **once**. Metrics with 95% bootstrap CIs are recorded in `model_metadata.json` and the model card.
- `p(A,B) + p(B,A) == 1` within 1e-12 for every test bout, verified by a test.
- The bundle loads in a fresh process and rejects mismatched snapshot or feature-spec versions.

### Stage 6 — Explainability
Work: `attribution.py`, `global_importance.py`, `narrative.py`, `predictor.py`.
**Acceptance**
- LR path: contributions sum exactly to the logit (test). Tree path: each group's neutralized probability is computed and the documented caveats are shown.
- Swapping A/B flips the sign of every contribution (test).
- Narrative uses no causal language (a test scans the generated text for a banned word list: "because", "causes", "guarantees", "will win") and always includes the disclaimer.
- Explanations shown are consistent with the direction of the favored fighter.
- `predict_matchup()` returns in < 200 ms (measured).

### Stage 7 — Streamlit dashboard
Work: `app.py`, `ui/*`, `.streamlit/config.toml`.
**Acceptance**
- All functional requirements F1–F12 are visibly satisfied. A checklist is included in the stage report with screenshots.
- `streamlit.testing` smoke test: the app loads, a prediction runs, and probabilities render and sum to 100%.
- Synthetic mode shows a permanent banner and hides the real-data badge (tested).
- Works offline. Cold start < 5 s, prediction < 1 s perceived.
- Visual check at 1920×1080 and mobile width, with no official UFC branding.

### Stage 8 — Documentation, polish, presentation readiness
Work: README (install, data download, build, train, run, limitations, data source citation, disclaimer), model card, featured matchups, final QA.
**Acceptance**
- Fresh-clone walkthrough on this machine following only the README works end to end.
- `pytest` all green, `ruff` clean.
- A 3-minute demo script (in the README or `docs/DEMO.md`) walks through the central message, one matchup and the "Why" section.
- Every number shown in the app is traceable to the real data snapshot (or is explicitly labeled demonstration data).

---

## 12a. Stage 1 outcomes (data audit, 2026-12-08)

Evidence: `reports/data_quality/audit.md`, `DATA_SOURCE.md`, `DATA_DICTIONARY.md`.

**Confirmed split dates.** Counts are fights per window; "decided" means a win or loss.

| Window | Dates | Fights | Decided |
|--------|-------|-------:|--------:|
| History only (features, no training rows) | 1994-03-11 → 2004-12-31 | 440 | 430 |
| Train | 2005-01-01 → 2021-12-31 | 5,986 | 5,877 |
| Validation | 2022-01-01 → 2023-12-31 | 1,031 | 1,010 |
| Test | 2024-01-01 → 2026-11-21 | 1,556 | 1,539 |

Why the training rows start in 2005: round stats and control time are complete from 2000 on, which leaves a five-year warm-up for fighter histories and Elo. Validation (~1,000 rows) is large enough to compare sigmoid and isotonic calibration.

**Findings that change the plan:**
1. *Listing-order leak is total before 2010* (the first-listed fighter won 100% of decided fights). This confirms §5.4 is mandatory. An extra test will check that no feature correlates with listing order.
2. *Identity is name-based.* 56 of 9,015 fights (0.6%) have a side that can't be resolved by name. Resolution options are in §12b and need approval.
3. *`fighter_tott` misalignment.* Some `tott` rows carry another fighter's name. Rule for Stage 2: `fighter_details` names are canonical. A `tott` name is accepted as an alias only if it doesn't collide with another fighter's name. `tott` attributes (height, reach, DOB, stance) are used only when the two tables' names agree or are a clear spelling variant; otherwise those attributes are set to missing and the case is logged.
4. *Renamed events.* Fights are de-duplicated by fight URL, keeping the listing whose event is in the events table. The 2 "Road to UFC 4.6" fights have no date and are dropped and logged.
5. *Stats defects.* Blank rows and exact duplicates are dropped and logged. Stats for the two Sakuraba–Silveira bouts are discarded because they can't be separated (both results are kept for history).
6. Early implementation: `data/parsing.py` (a Stage 2 item) was built now because the audit needs it. It is unit-tested.

## 12b. Open decision: unresolvable fighter names (needs approval)

| Option | Description | Pros | Cons |
|--------|-------------|------|------|
| **A. Targeted lookup (recommended)** | For the ~56 affected fights only, fetch the ufcstats.com fight page (URL already in our data), read the two fighter URLs, and store them as a supplementary raw file with its own manifest | Uses the original source. Exact. ~56 requests, done once | Adds a small HTML-parsing step and a second raw file |
| B. Heuristic disambiguation | Use weight class, career date range and DOB to pick the right same-name fighter. Drop anything still ambiguous | No extra download | Could misassign without warning. Still drops some fights |
| C. Drop and log | Exclude the 56 fights | Simplest. Only 0.6% of fights | Those fighters' histories are missing those fights |

**Decision (2026-12-08): option A approved, but it could not be carried out.** ufcstats.com now serves a JavaScript bot-challenge page ("Checking your browser…") instead of fight pages. We do not circumvent anti-bot protections. **Option C was applied instead, with a refinement:** a fight with one unresolvable name is excluded from modeling (55 of 9,013 fights, 0.6%), but it still counts in the *identified* fighter's history, including results, minutes and stats. The two same-name fighters (e.g. both *Bruno Silva*s) have no history and are absent from the app's fighter list. Option B can be revisited later if wanted.

## 12c. Stage 2 outcomes (EDA + features, 2026-12-08)

The user's Stage 2 prompt combined the planned Stage 2 (cleaning) and Stage 3 (features). Both are done. The synthetic-data fallback is deferred to Stage 7, where its UI banner is built; real data is available, so it is only a fallback.

- **Canonical tables:** `data/interim/` (events, bouts, fighter_bouts, fighters). `validate_canonical` passes. Every dropped or altered row is in `reports/data_quality/cleaning_log.csv`.
- **Bug found and fixed:** the 25 fights from renamed events had their round stats listed twice and were counted twice. Clean now keeps one copy and fails loudly on repeated (fight, fighter, round) rows.
- **Features:** 29 per-fighter features and 33 antisymmetric model inputs, documented in `FEATURES.md`. Matchup dataset: `data/processed/matchups.parquet` (train 5,856 / validation 1,003 / test 1,513 model rows). App snapshot: `artifacts/fighter_snapshot.parquet` (2,775 fighters).
- **Leakage proof:** truncation and future-scrambling invariance on real data at 7 dates (1995–2026) plus the hand-made league; same-day isolation; a fight's result doesn't affect its own features; orientation is independent of the listing order.
- **EDA:** `reports/eda/EDA_REPORT.md`. Single-feature signals on the training split are modest, 51–57% (win rate 57.4%, Elo 56.5%, younger fighter 56.5%), which is consistent with no leakage.
- Added dev dependency: matplotlib 3.11.2 (offline EDA figures only).

## 12d. Stage 3 audit (model development, 2026-12-08)

- **Leak found before the test window was used.** Missing-value indicators for reach, height and age came from the *current* fighter profile. Missing reach marks fighters whose careers later turned out short: in training, the fighter with missing reach lost 94.8%. It was the largest LR coefficient (−0.79).
- **Fix (feature spec 1.1.0):** indicators removed (30 model inputs) and `PROFILE_ATTRIBUTES` rule added. New tests check that profile missingness is never an input and that no single input wins more than 75% of the time on train (the strongest is now win rate, 57.4%).
- **Effect:** LR CV log loss went from 0.6499 to 0.6598, which confirms the leak had inflated CV. On the 2023 holdout: LR 0.6523, RF 0.6481. RF − LR = −0.0042 (95% CI −0.017 to +0.008), not significant, so LR is selected.
- Per-fold CV results are now saved. The RF grid was widened (best: depth 12, max_features 0.7; the top configurations are within 0.0004, so the surface is flat). Isotonic calibration was dropped.
- The selection was frozen in commit `a875f18` (bundle sha256 `82fa11a14c224c60…`) and only then evaluated on the test window, once:
  - Logistic Regression: accuracy 64.8% (95% CI 62.2–67.2%), AUC 0.693, log loss 0.636, Brier 0.223, ECE 0.037. That is below the leakage-alert bounds.
  - Random Forest is worse on test (log loss +0.0106, CI +0.003 to +0.018), which is consistent with the choice.
  - The model is slightly under-confident: favorites won a little more often than predicted in every confidence band. This is documented and not corrected, because the test window must not drive changes.

## 12e. Stage 4 outcomes (prediction engine + explainable AI, 2026-12-08)

- `predict/predictor.py`: `FightPredictor.predict(a, b)` returns a `PredictionResult` with names, UFC stats, exact probabilities, display percentages that sum to 100.0, a confidence band, test-period evidence for that band, factors, a summary, warnings and a disclaimer.
- Features come from the fighter snapshot, built by the same `compute_fighter_features` used in training. The model is loaded with snapshot, feature-spec, sklearn and is-synthetic checks.
- **Rejected requests:** unknown or ambiguous names, the same fighter twice, and men vs women matchups.
- **Warnings:** different divisions, fewer than 3 UFC fights, more than 2 years of inactivity, and age/height/reach not recorded (treated as equal).
- **Local explanation** (`explain/attribution.py`): for the selected LR it is exact, as coefficient × transformed input in log-odds, and it sums to the model's logit (tested). Any other model falls back to an approximate "neutralize the group" method. Global importance is a separate function that is never presented as the reason for one fight.
- **Narrative** (`explain/narrative.py`): each factor's direction comes from its contribution, and the evidence quotes the actual values the model used. A banned-phrase list blocks causal or certain wording (tested).
- `scripts/predict.py`: command-line demo.
- Tests: 31 new ones (swap symmetry, same fighter, unknown fighter, cross-gender, missing statistics, limited history, exactness, wording, speed). 143 in total. A prediction takes about 8 ms.

## 12f. Stage 5 outcomes (Streamlit dashboard, 2026-12-08)

- `app.py` (thin), `ui/theme.py`, `ui/components.py`, `ui/charts.py`, `ui/views/{matchup,about}.py` and `.streamlit/config.toml`.
- **Tabs:**
  - *Fight predictor:* featured matchups, division filter, searchable A/B selectors, fighter cards, comparison, predict button, prediction, "Why does the AI predict this?".
  - *How the AI works:* central message, 4 steps, global importance clearly labeled as general.
  - *Model & data:* test accuracy with CI, reliability by confidence band, data source, limitations.
- **Colors:** red corner `#E0242F` and blue corner `#3D8BEF`, validated with the dataviz palette checker on the dark surface (CVD ΔE 28, contrast ≥ 3:1). No official UFC branding.
- The comparison is responsive HTML/CSS, because the Plotly version overlapped labels on phones. Probability, factor, global-importance and reliability charts use Plotly.
- **Real data only:** the app reads the artifacts and calls `FightPredictor`. If artifacts are missing, it shows the pipeline commands instead of any data. The synthetic-data banner is wired to `is_synthetic`. The synthetic generator itself was not built, because real data is available and the spec only requires it as a fallback.
- **Verification:** 7 AppTest interaction tests (150 in total), and real-browser screenshots via Playwright driving the installed Chrome at 1440 px and 390 px. No page errors.

## 12g. Stage 6 outcomes (integration and testing, 2026-12-08)

- 177 tests pass. See `reports/testing/TESTING_REPORT.md`.
- The end-to-end pipeline test runs on the mini league. Failure modes are tested: missing dataset, missing or corrupted model, model from another snapshot, and the app without artifacts. Test-window integrity is checked. Startup checks: no training code is imported, and the real server serves the app.
- Fixes: explicit `ArtifactsMissingError`, pandas future-compatibility, a linear-time accent-insensitive name index.
- User request: a name search box per corner, accent- and case-insensitive, also matching nicknames, with Enter to select and "Did you mean…?" for typos.

## 12h. Stage 7 outcomes (documentation and presentation, 2026-12-08)

- `README.md` rewritten, plus `PRESENTATION_GUIDE.md` (12 sections with speaking scripts) and `PROJECT_COMPLETION_REPORT.md`.
- Remotion kit in `presentation/remotion_kit/`: an 11-scene animated slide presentation, manually advanced with no voice, with real-data JSON (`scripts/export_video_data.py`), screenshots and speaker notes. A test keeps the quoted numbers in sync with the JSON.
- Fresh-clone verification: install, then the full pipeline, then tests. The test metrics were identical to the original run (fully reproducible).
- 181 tests pass.

## 13. Risks and mitigations

| Risk | Mitigation |
|------|-----------|
| Source repo changes format or disappears | Pinned SHA. The local raw snapshot is kept, and schema validation fails loudly |
| Name collisions corrupt histories | ID-based keys, explicit disambiguation, drop-and-log over guessing |
| Model accuracy looks "low" (~60–65%) to the audience | Frame it in the UI and README: fights are inherently uncertain. Show calibration, because honest probabilities beat inflated accuracy |
| Live-demo failure | No network at runtime, cached artifacts, featured matchups, smoke test before the presentation |
| Overstated explanations | Banned causal wording, a standing disclaimer, faithful attribution methods |
| Data licensing ambiguity | Raw data not committed. Source credited. Educational, non-commercial use stated |
