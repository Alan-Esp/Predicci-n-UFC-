# Integration and Testing Report (Stage 6)

Date: 2026-12-08 · Environment: Windows 11, Python 3.12, scikit-learn 1.9.1, Streamlit 1.68.0 ·
Data snapshot `35c0f2295ca3` (real data) · Model bundle SHA-256 `82fa11a14c224c60…`

## 1. Result

**177 automated tests, 177 passed, 0 failed** (`.venv\Scripts\python -m pytest`, 87 s; run with
`-W error::FutureWarning`, so pandas deprecations also fail the run). `ruff check` and
`ruff format --check` report no issues. The real-browser check in Chrome drove the running app
(search, suggestion, prediction) with no page errors.

| Test file | Tests | Covers |
|-----------|------:|--------|
| test_parsing.py | 33 | Every raw text format; missing markers stay missing, never 0 |
| test_download.py | 8 | Pinned-commit download, manifest, read-only raw files, tamper detection |
| test_audit.py | 7 | Data-quality audit; every real raw value matches its documented format |
| test_identity_and_clean.py | 10 | Name to ID resolution, rejected aliases, cleaning rules |
| test_history.py | 6 | Hand-computed pre-fight stats, same-day isolation, result-independence |
| test_no_leakage.py | 6 | Truncation and future-scrambling invariance (real data, 7 dates), orientation, profile-missingness guard, no implausibly strong input |
| test_elo.py | 4 | Zero-sum, date-batched, strictly pre-fight Elo |
| test_matchup_symmetry.py | 6 | A−B antisymmetry, swap, splits |
| test_models.py | 17 | Chronological folds, symmetry of every model and calibrator, metrics, bundle checks |
| test_explain.py | 9 | Exact attribution, neutralize fallback, wording rules |
| test_predictor.py | 22 | Prediction engine on the real model |
| test_search.py | 12 | Name search, accents, nicknames, typo suggestions, search UI |
| test_app_smoke.py | 7 | Streamlit interactions |
| test_integration.py | 15 | End-to-end pipeline, failure modes, test-window integrity, startup |
| test_config.py, test_paths.py, test_docs.py | 15 | Configuration validation, paths, docs in sync with the feature spec |

## 2. Integration checklist

| Step | Verified by | Status |
|------|-------------|--------|
| Dataset loading | `test_download.py`, `test_audit.py::test_real_snapshot_loads_with_expected_schema`, end-to-end test (fake download → `load_raw_tables`) | ✅ |
| Data preprocessing | `test_identity_and_clean.py`, `validate_canonical` in the end-to-end test | ✅ |
| Historical feature generation | `test_history.py`, `test_no_leakage.py` | ✅ |
| Model loading | `test_models.py::test_bundle_round_trip…`, integration failure tests | ✅ |
| Fighter selection | `test_app_smoke.py`, `test_search.py` (UI search, suggestions, division filter) | ✅ |
| Fighter statistics retrieval | `test_predictor.py::test_fighter_stats_match_snapshot_display_values`, end-to-end record check | ✅ |
| Matchup feature generation | Predictor uses `add_difference_features` (training code); `test_matchup_symmetry.py` | ✅ |
| Prediction generation | `test_predictor.py`, `test_integration.py::test_end_to_end…` | ✅ |
| Probability calibration | `test_models.py::test_final_probabilities_are_complementary` (all calibrators), saved calibrator check | ✅ |
| Explainable AI | `test_explain.py`, `test_predictor.py::test_explanation_is_exact…` | ✅ |
| Plotly visualizations | Rendered in the AppTest runs and in the real browser (screenshots at 1440 px and 390 px) | ✅ |
| Streamlit interactions | 7 smoke tests, 2 search UI tests, 3 app failure-mode tests | ✅ |

## 3. Required test scenarios

| Scenario | Test | Result |
|----------|------|--------|
| Valid fighter combinations | `test_a_vs_b_probabilities_sum_to_100`, 5 random pairs, end-to-end | Pass |
| Invalid fighter names | `test_unknown_or_ambiguous_fighters_are_rejected` (incl. ambiguous "Bruno Silva"), `test_no_match_and_typo_suggestions`, end-to-end | Pass. A friendly error or "Did you mean…?"; never a guessed fighter |
| Missing values | `test_missing_statistics_are_handled_and_reported` (no reach), end-to-end (DOB unknown) | Pass. Treated as equal and the user is told |
| Insufficient fighter history | `test_insufficient_history_is_flagged`, end-to-end (1-fight fighter) | Pass. "Limited UFC history" warning |
| Reversed fighter selection | Engine (exact to 1e-12), factors flip sign, UI swap test | Pass |
| Probability sum | Exact `prob_a + prob_b = 1` and display `pct_a + pct_b = 100.0` | Pass |
| Model loading failures | Corrupted file, model from another snapshot, synthetic/real mismatch, feature-spec mismatch; app shows "could not be loaded safely" | Pass. Loud failure, no prediction |
| Missing dataset | `load_raw_tables` on an empty folder raises `SnapshotIntegrityError` | Pass |
| Missing model file | `ArtifactsMissingError`; app shows the pipeline commands instead of any data | Pass |
| Application startup | AppTest startup, real `streamlit run` server healthy and serving HTTP 200 | Pass |

## 4. Data integrity

- **No future information in any historical fight.** Features of every fight on 7 real dates (1995–2026) are identical when all later data is deleted, and when every later result and statistic is scrambled. Same-day fights don't see each other, and a fight's own result never changes its features. The profile-missingness leak found in Stage 3 is guarded by two tests.
- **The test window (2024–2026) was not used for selection or calibration.**
  - `test_test_window_was_not_used_for_selection_or_calibration` checks that the training window ends before validation, and validation (the calibration window) before the test start. All CV folds are ≤ 2021, and the test evaluation timestamp is after training.
  - The evaluated model's SHA-256 equals the deployed bundle.
  - `test_training_code_cannot_see_test_rows` checks that no training or selection function accepts test data and that the training script never reads test features or targets.
  - The selection was also committed (`a875f18`) before the single test evaluation.

## 5. Performance

| Measure | Result |
|---------|--------|
| Model and fighter data load (`FightPredictor()`) | 0.11 s (was 0.35 s; name index rebuilt in linear time) |
| Single prediction with explanation | ~8 ms |
| Streamlit server healthy after launch | 1.3 s |
| First page render in Chrome (cold) | 3.1 s |
| Click "Generate prediction" → explanation visible (browser) | 0.55 s |
| Retraining at startup | None. The app only loads artifacts. A test checks that the app modules don't import the training code |
| Caching | `st.cache_resource` keyed by artifacts folder: one load per server process, shared by all sessions |

## 6. Bugs found and fixed in this stage

1. **Missing artifacts gave a generic error.** A missing snapshot raised a metadata error, not "file missing". There is now an explicit `ArtifactsMissingError`, and the app shows the pipeline commands.
2. **Future pandas incompatibility.** Filling an all-empty nickname column with text raises in future pandas versions. Fixed (`astype("string")`), and the suite now runs with FutureWarnings as errors.
3. **Slow, accent-sensitive name lookup.** It was O(n²) at startup and "José Aldo" didn't resolve to "Jose Aldo". It is now linear and accent-, case- and punctuation-insensitive.

**New feature (user request): name search.** Each corner has a search box that matches any part of the name or nickname, ignores accents and capitals, and ranks the best match first. Pressing Enter selects the top match. Typos get "Did you mean…?" suggestions. The division filter still applies.

## 7. Known limitations (not defects)

- 55 fights (0.6%) with ambiguous or unknown names are excluded. The two same-name fighters ("Bruno Silva", etc.) can't be selected.
- The browser checks were done with Playwright installed in a temporary environment outside the project. They are not part of `pytest`, because they need a running server and Chrome.
- The first browser render (3.1 s) includes downloading the web fonts. Offline, the app falls back to system fonts.
