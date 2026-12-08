# Project Completion Report: UFC AI Fight Predictor

Date: 2026-12-08 · Data snapshot `35c0f2295ca3` · Deployed model: Logistic Regression
(bundle SHA-256 prefix `82fa11a14c224c60`).

Everything listed as complete below has been implemented **and** tested. Evidence for each item
is linked.

## 1. Requirements from `PROJECT_SPEC.md`

| Requirement | Status | Evidence |
|-------------|--------|----------|
| Select Fighter A and B; view and compare statistics | ✅ | Search boxes, division filter, featured matchups, fighter cards, tale of the tape (`tests/test_app_smoke.py`, `tests/test_search.py`) |
| Wins/losses, KO wins, submission wins, sig. strikes per minute, striking accuracy, TD accuracy, TD defense, average fight duration | ✅ | Fighter cards and comparison; values from the pipeline (`test_fighter_stats_match_snapshot_display_values`) |
| Win probability per fighter, summing to 100% | ✅ | Exact to 1e-12; display sums to 100.0 (`test_predictor.py`, `test_integration.py`) |
| Visual probability comparison and favorite | ✅ | Split bar, big percentages, favorite badge, confidence level |
| "Why does the AI predict this?" in simple language, no causal claims | ✅ | Exact per-prediction attribution and a banned-wording test (`test_explain.py`, `test_predictor.py`) |
| Real scikit-learn model on historical UFC data | ✅ | 9,013 real fights; `reports/evaluation/MODEL_REPORT.md` |
| Cleaning and preprocessing; meaningful features | ✅ | `DATA_SOURCE.md`, `FEATURES.md`, cleaning log |
| No data leakage; chronological split | ✅ | Truncation and scrambling invariance on real data; profile-missingness guard; test window integrity (`test_no_leakage.py`, `test_integration.py`) |
| Compare ≥ 2 models; select by metrics | ✅ | Logistic Regression vs Random Forest, plus 3 baselines |
| Calibrated probabilities | ✅ | Calibration chosen on validation only. Test ECE 0.037. Favorites above 75% won 84% |
| Distinguish real vs demonstration data | ✅ | "Real historical data" badge. Provenance checks refuse to mix real and synthetic data. A demo banner is wired to `is_synthetic` (no synthetic data was needed) |
| Dark professional UI, red/white accents, responsive, no official branding | ✅ | Checked in Chrome at 1440 px and 390 px. Palette validated for contrast and color blindness |
| Python, pandas, NumPy, scikit-learn, Streamlit, Plotly, joblib | ✅ | `requirements.txt` |
| Deliverables: code, requirements, dataset instructions, training script, entry point, README | ✅ | `README.md` §6–8, `scripts/`, `app.py` |
| Fast, simple, understandable for a live English presentation | ✅ | Startup 0.1 s model load, ~10 ms per prediction, `PRESENTATION_GUIDE.md` |

## 2. Final review checklist

| Check | Result |
|-------|--------|
| All required files exist | ✅ README, guides, data docs, scripts, app, artifacts, all reports, video kit |
| No critical bugs remain | ✅ 181/181 tests pass with FutureWarnings treated as errors. `ruff` is clean. No page errors in the browser |
| No fabricated real-world statistics | ✅ Every number shown comes from the pipeline or the saved evaluation. Video numbers are checked against the exported JSON by a test. The only hand-typed numbers are in the documentation, and they match the reports |
| No data leakage | ✅ Leakage proofs on real data. The Stage 3 profile-missingness leak was found and fixed **before** the test period was used |
| Test set not used for selection or calibration | ✅ Selection was committed (`a875f18`) before the single test evaluation. Checked by tests on windows, timestamps and the model hash |
| Model and application work together | ✅ App tests on the real model, an end-to-end pipeline test and a live browser run |
| Probabilities are valid | ✅ In [0, 1], complementary, reversed exactly on swap, calibrated |
| The dashboard is presentable | ✅ Screenshots in `presentation/remotion_kit/assets/screenshots/` |

## 3. Installation and execution verified from scratch

A fresh `git clone` into a new folder, with a new Python 3.12 virtual environment and the
documented README commands:

| Step | Result |
|------|--------|
| `pip install -r requirements.txt -r requirements-dev.txt` + `pip install -e .` | OK, 136 s |
| download → audit → build → EDA → train → evaluate | OK, 678 s in total (training 482 s) |
| `pytest` | 177 passed. The clone was taken before the 4 video-kit tests were added; the full project now has 181 |
| Reproducibility | **Identical** test metrics for all 5 models and baselines compared with the original run |
| App | `streamlit run app.py` serves the app; a server start test passes |

`requirements.txt` lists the direct runtime dependencies (pandas, NumPy, scikit-learn,
Streamlit, Plotly, joblib, PyArrow for Parquet, PyYAML, requests). It also pins SciPy, a
scikit-learn dependency, for reproducibility. Development-only tools are in
`requirements-dev.txt` (pytest, ruff, matplotlib for offline report figures). No unused
packages are listed.

## 4. Final results (test period 2024-01-13 → 2026-11-21, 1,513 fights, evaluated once)

| Model | Accuracy | AUC | Log loss | Brier |
|-------|---------:|----:|---------:|------:|
| **Logistic Regression (deployed)** | **64.8%** (95% CI 62.2–67.2%) | 0.693 | 0.636 | 0.223 |
| Random Forest | 63.1% | 0.673 | 0.647 | 0.228 |
| Elo-only baseline | 54.9% | 0.574 | 0.685 | 0.246 |
| Coin flip | ≈ 50% | 0.500 | 0.693 | 0.250 |

## 5. Presentation materials

- `PRESENTATION_GUIDE.md`: 12 sections, each with key points and an intermediate-English speaking script. It also has a live demo plan with a backup, likely questions and vocabulary.
- `presentation/remotion_kit/`: a ready-to-use Claude Code prompt for an 11-scene animated slide presentation in Remotion (manually advanced, no voice), with:
  - an 11-scene storyboard with animation lengths;
  - real data in `video_data.json`, produced by `scripts/export_video_data.py`;
  - 9 real app screenshots at 2× resolution;
  - speaker notes for each slide;
- a presenter page with keyboard control, and backup MP4/PNG files per scene.

## 6. Known limitations (documented, not defects)

- UFC fights only; fighters with little UFC history are judged mostly on averages.
- Accuracy of about 65% is typical for this problem. The app gives chances, not guarantees.
- 55 fights (0.6%) are excluded because of ambiguous or unknown names. ufcstats.com now blocks automated lookups, so those names couldn't be resolved.
- Explanations describe associations learned from past fights, not causes.
- The model artifacts and data are not committed. Run the README pipeline (about 11 minutes) after cloning.
- The data is current up to 2026-11-21.
