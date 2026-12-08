# Model Evaluation Report

Generated 2026-12-08T21:42:40+00:00 by `scripts/evaluate_model.py` from real data snapshot `35c0f2295ca3`. Selected model: **Logistic Regression** (bundle SHA-256 `82fa11a14c224c60…`).

## 1. Task and target

- **Target:** `1` if fighter A won, `0` if fighter B won. Draws and no contests are excluded (a two-outcome model cannot score them); they still count in fighter history.
- **Inputs:** 30 antisymmetric A − B differences of strictly pre-fight statistics (see `FEATURES.md`). A/B orientation is a stable hash, independent of listing order.
- **Missing values:** a missing difference becomes 0 (no information for either side). Missingness of current-profile attributes (reach, height, DOB) is deliberately *not* an input: it reveals short future careers (see FEATURES.md). Imputation, clipping and scaling are fitted inside the pipeline on training data only.
- **Symmetry:** every model is trained on both corners of each fight and its output is symmetrized after calibration, so P(A beats B) + P(B beats A) = 100% exactly.

## 2. Chronological protocol (no leakage)

| window | dates | fights | used for |
|---|---|---|---|
| Train | 2005-02-05 → 2021-12-18 | 5856 | fitting; hyperparameter CV (expanding yearly folds 2016–2021) |
| Validation | 2022-01-15 → 2023-12-16 | 1003 | calibration fit (before 2023-01-01), calibration and model choice (from 2023-01-01); final calibrator refit on the whole window |
| Test | 2024-01-13 → 2026-11-21 | 1513 | evaluated once, after selection |


No fight is ever shuffled across windows; hyperparameters are tuned only inside the training window; the calibrator never sees test fights.

## 3. Model selection (decided before the test window was evaluated)

| model | best params | CV log loss (train) | calibration | holdout log loss | holdout accuracy |
|---|---|---|---|---|---|
| Logistic Regression | {'C': 0.01} | 0.6598 | identity | 0.6523 | 0.5960 |
| Random Forest | {'max_depth': 12, 'max_features': 0.7, 'min_samples_leaf': 25, 'n_estimators': 300} | 0.6634 | sigmoid | 0.6481 | 0.6180 |
| Baseline: coin flip (50%) |  |  |  | 0.6931 | 0.4800 |
| Baseline: more experience wins |  |  |  | 0.6985 | 0.4740 |
| Baseline: Elo only |  |  |  | 0.6872 | 0.5520 |


RF − LR calibrated holdout log loss: -0.0042 (95% CI -0.0166 to +0.0082). **Decision:** Random Forest is not significantly better than Logistic Regression on the validation holdout (95% CI of the log-loss difference includes 0 or favors LR), so the simpler, fully explainable Logistic Regression is selected.

Calibration methods compared on the validation holdout:


*Logistic Regression*

| method | log_loss | brier | ece |
|---|---|---|---|
| identity | 0.6523 | 0.2304 | 0.0643 |
| sigmoid | 0.6523 | 0.2303 | 0.0645 |


*Random Forest*

| method | log_loss | brier | ece |
|---|---|---|---|
| identity | 0.6495 | 0.2290 | 0.0517 |
| sigmoid | 0.6481 | 0.2284 | 0.0478 |


## 4. Test results (evaluated once)

| model | log_loss | brier | roc_auc | accuracy | precision | recall | f1 | ece |
|---|---|---|---|---|---|---|---|---|
| Logistic Regression (selected) | 0.6361 | 0.2226 | 0.6926 | 0.6484 | 0.6311 | 0.6381 | 0.6346 | 0.0369 |
| Random Forest | 0.6466 | 0.2275 | 0.6729 | 0.6312 | 0.6107 | 0.6326 | 0.6214 | 0.0427 |
| Baseline: Elo only | 0.6847 | 0.2458 | 0.5736 | 0.5492 | 0.5266 | 0.5732 | 0.5489 | 0.0308 |
| Baseline: more experience wins | 0.7017 | 0.2543 | 0.4397 | 0.4402 | 0.4256 | 0.4862 | 0.4539 | 0.0827 |
| Baseline: coin flip (50%) | 0.6931 | 0.2500 | 0.5000 | 0.4785 | 0.4785 | 1.0000 | 0.6473 | 0.0360 |


95% bootstrap confidence intervals (1,000 resamples of test fights):

| model | log_loss | brier | roc_auc | accuracy | ece |
|---|---|---|---|---|---|
| Logistic Regression | 0.623 – 0.651 | 0.216 – 0.230 | 0.664 – 0.719 | 0.622 – 0.672 | 0.032 – 0.068 |
| Random Forest | 0.634 – 0.661 | 0.222 – 0.235 | 0.645 – 0.698 | 0.606 – 0.656 | 0.030 – 0.071 |


RF − LR test log loss: +0.0106 (95% CI +0.0026 to +0.0176). Reported for transparency only; it did not influence the choice.


Before calibration (same models, symmetrized but uncalibrated):

| model | log_loss | brier | roc_auc | accuracy | precision | recall | f1 | ece |
|---|---|---|---|---|---|---|---|---|
| Logistic Regression (uncalibrated) | 0.6361 | 0.2226 | 0.6926 | 0.6484 | 0.6311 | 0.6381 | 0.6346 | 0.0369 |
| Random Forest (uncalibrated) | 0.6488 | 0.2285 | 0.6729 | 0.6299 | 0.6102 | 0.6271 | 0.6185 | 0.0532 |


Precision, recall and F1 treat "fighter A won" as the positive class. Because A is assigned at random, they measure how well the model picks winners in general.


Sanity check: accuracy and AUC are below the leakage-alert bounds (72% / 0.80) and in the range reported for pre-fight UFC prediction.


### How often the favorite won, by model confidence (selected model, test)

| favorite_probability | label | fights | mean_predicted | favorite_won |
|---|---|---|---|---|
| 50%–55% | close to a coin flip | 371 | 52.5% | 56.1% |
| 55%–65% | slight edge | 650 | 59.8% | 63.4% |
| 65%–75% | clear edge | 375 | 69.2% | 70.1% |
| 75%–100% | strong favorite | 117 | 78.4% | 83.8% |


## 5. Figures

![Confusion matrix](figures/confusion_matrix.png)

![ROC curves](figures/roc_curves.png)

![Calibration curves](figures/calibration_curves.png)

![LR coefficients](figures/lr_coefficients.png)

![RF importance](figures/rf_importance.png)

Coefficients are on standardized inputs (A − B differences). Positive = a larger value for A than for B is associated with a higher estimated chance for A, holding the other inputs fixed. Correlated inputs share credit, so individual coefficients are not causal effects.

## 6. Limitations

- **Modest accuracy is expected.** Fights are highly uncertain; public pre-fight models typically reach roughly 60–70% accuracy. The model estimates probabilities, it does not guarantee outcomes.
- **UFC-only history.** Fights outside the UFC are missing, so debut fighters and fighters with few UFC fights are judged mostly on league averages, age and physical attributes.
- **No information beyond statistics.** Injuries, weight cuts, camp changes, short-notice replacements, style matchups and betting markets are not in the data.
- **Associations, not causes.** Coefficients and importances describe statistical associations learned from past fights; they do not prove that a factor causes a win.
- **Changing sport.** The sport evolves (e.g. more decisions since 2010); the model is trained on 2005–2021 and its calibration was fitted on 2022–2023.
- **Data quality.** 0.6% of fights were excluded because a fighter name is ambiguous or unknown; some physical attributes are missing (reach for ~11% of training fights).
- **Hypothetical matchups.** In the app, predictions for fighters from different divisions, or long-inactive fighters, extrapolate beyond the fights the model learned from.
- **Not for betting.** This is an educational demonstration.
