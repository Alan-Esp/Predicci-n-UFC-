# Feature Documentation

Feature spec version: `1.1.0` (`src/ufc_predictor/features/feature_spec.py` is the source of truth).
Built by `scripts/build_dataset.py` from real data snapshot `35c0f2295ca3`.

## 1. The no-leakage rule

For a fight on date *t*, **every** feature of both fighters uses only fights with `event_date < t`:

- *Strictly earlier date, not earlier row.* Fights on the same card share a date and their order in the file is arbitrary. In early tournaments (1994–1999) one fighter fought up to three times in one night. Same-day fights never see each other.
- *Implementation.* Per-fight contributions are summed per (fighter, date), accumulated over dates, and joined to each query with `merge_asof(..., allow_exact_matches=False)`. That join only matches dates strictly before the query date (`features/history.py`).
- *League averages* used for shrinkage are computed the same way (strictly earlier dates).
- *Elo* processes one date at a time. All fights on a date use the ratings from before that date, and updates are applied after the whole date (`features/elo.py`).
- *Career statistics from ufcstats fighter pages are never used.* They include future fights.
- *Static attributes:* height, reach, stance and date of birth (converted to age at the fight date). The current listed weight is not used.

These rules are proven by tests:
- `tests/test_no_leakage.py`:
  - truncation invariance and future scrambling on the **real data** at 7 dates from 1995 to 2026, and at every date of a hand-made league;
  - a check that orientation is independent of listing order.
- `tests/test_history.py`:
  - hand-computed values;
  - same-day isolation;
  - flipping a fight's result does not change that fight's features.

## 2. One function for training and for the app

`compute_fighter_features(fighter_bouts, bouts, fighters, queries, config)` answers queries
`(fighter_id, ref_date)`:
- **Training rows** query each fighter on the date of the fight being predicted.
- **The app** queries every fighter on the day after the last event in the snapshot (`artifacts/fighter_snapshot.parquet`), which describes a hypothetical next fight.

Because both use the same code, the model sees the same kind of features in training and in the app.

## 3. Small-sample shrinkage

Rates from small samples are noisy. A fighter who landed 2 of 2 takedowns is not "100% accurate".
Model rates are shrunk toward the league average:

`rate = (numerator + k · D̄ · prior) / (denominator + k · D̄)`

- `prior`: the league-wide rate over all fights before the reference date.
- `D̄`: the league's average denominator per fight (e.g. average significant-strike attempts per fight).
- `k = 5` (`configs/default.yaml → features.shrinkage_k`): the prior counts as much as 5 average fights.
- Win rate shrinks toward 50%, recent form uses 1 pseudo-fight at 50%, and strength of schedule shrinks toward an Elo of 1500.
- A debut fighter therefore gets exactly the league prior, plus the flag `is_debut = 1`.

Unshrunk values (`*_raw`, NaN when there is no denominator) are kept for display in the app.

## 4. Fighter features

| Feature | Group | Definition (strictly before the fight date) | Higher is better | Missing in train (d_) |
|---|---|---|---|---|
| `n_fights` | Experience | Number of previous UFC fights (all results, including draws and no contests). | yes | 0.00% |
| `minutes_fought` | Experience | Total minutes fought in previous UFC fights. | yes | 0.00% |
| `title_fights` | Experience | Number of previous title or tournament-final bouts. | yes | 0.00% |
| `win_rate` | Record | Wins / (wins + losses) in previous fights, shrunk toward 50% for small samples. | yes | 0.00% |
| `recent_win_rate` | Recent form | Win rate over the last 3 decided fights, shrunk toward 50% with 1 pseudo-fight. | yes | 0.00% |
| `streak` | Recent form | Consecutive wins (positive) or losses (negative) entering the fight; a draw resets it, no contests are skipped. | yes | 0.00% |
| `ko_win_rate` | Finishing power | KO/TKO wins / previous fights, shrunk toward the league average. | yes | 0.00% |
| `sub_win_rate` | Finishing power | Submission wins / previous fights, shrunk toward the league average. | yes | 0.00% |
| `ko_loss_rate` | Durability | KO/TKO losses / previous fights, shrunk toward the league average. | no | 0.00% |
| `slpm` | Striking output | Significant strikes landed / minutes fought (fights with recorded stats), shrunk. | yes | 0.00% |
| `sig_acc` | Striking output | Significant strikes landed / attempted, shrunk toward the league average. | yes | 0.00% |
| `sapm` | Striking defense | Opponents' significant strikes landed / minutes fought, shrunk. | no | 0.00% |
| `sig_def` | Striking defense | 1 - opponents' significant strikes landed / attempted, shrunk. | yes | 0.00% |
| `kd_per15` | Striking output | Knockdowns scored per 15 minutes fought, shrunk. | yes | 0.00% |
| `td_per15` | Grappling | Takedowns landed per 15 minutes fought, shrunk. | yes | 0.00% |
| `td_acc` | Grappling | Takedowns landed / attempted, shrunk toward the league average. | yes | 0.00% |
| `td_def` | Takedown defense | 1 - opponents' takedowns landed / attempted, shrunk. | yes | 0.00% |
| `sub_att_per15` | Grappling | Submission attempts per 15 minutes fought, shrunk. | yes | 0.00% |
| `ctrl_share` | Grappling | Control time / fight time (fights with recorded control time), shrunk. | yes | 0.00% |
| `avg_fight_min` | Experience | Average minutes per previous fight, shrunk toward the league average. | no fixed direction | 0.00% |
| `elo` | Opponent quality | Sequential Elo rating before the fight (start 1500; updated after each event date). | yes | 0.00% |
| `opp_elo_mean` | Opponent quality | Mean pre-fight Elo of previous opponents, shrunk toward 1500. | yes | 0.00% |
| `age` | Age | Age in years on the fight date (missing if DOB unknown). | no fixed direction | 0.72% |
| `height_cm` | Physical | Height in cm (static attribute). | yes | 0.05% |
| `reach_cm` | Physical | Reach in cm (static attribute). | yes | 11.36% |
| `days_since_last_fight` | Activity | Days since the previous UFC fight (missing for debuts). | no fixed direction | 25.31% |
| `is_debut` | Experience | 1 if the fighter has no previous UFC fight. | no | 0.00% |
| `is_southpaw` | Physical | 1 if listed stance is Southpaw. | no fixed direction | 0.00% |
| `is_switch` | Physical | 1 if listed stance is Switch. | no fixed direction | 0.00% |

Rates per minute use only fights with recorded round stats (99.7% of fighter-fights).
Control share uses only fights with recorded control time (not available before 2000).

## 5. Display statistics (app only, not model inputs)

These are unshrunk career values in the UFC data, computed with the same strictly-before rule:
`wins`, `losses`, `draws`, `no_contests`, `ko_wins`, `sub_wins`, `dec_wins`, `slpm_raw`,
`sig_acc_raw`, `sapm_raw`, `sig_def_raw`, `td_acc_raw`, `td_def_raw`, `td_per15_raw`,
`avg_fight_min_raw` and `last_fight_date`. They cover the statistics listed in PROJECT_SPEC §3.
Records are **UFC records in the dataset**, not full professional records.

## 6. Matchup features (model inputs)

Each fight becomes one row with fighter A and fighter B.

- **Orientation.** A/B is assigned by a stable hash of the fight ID and the seed, *not* by the listing order. The listing order reveals the result: the first-listed fighter won 100% of decided fights before 2010.
- **Model inputs** (`matchup_feature_names()`, 30 columns):
  - `d_<feature> = A − B` for each of the 29 fighter features;
  - `d_days_since_last_fight_missing = isna(A) − isna(B)`. This value is missing exactly when a fighter is debuting, which is known from past fights only.
- **Antisymmetry.** Swapping A and B negates every input and turns the target `y` into `1 − y` (`swap_orientation`; tested in `tests/test_matchup_symmetry.py`). With a no-intercept model on these inputs, `P(A beats B) + P(B beats A) = 1`. In Stage 4 every model is also wrapped so this holds exactly.
- **No symmetric context features** (weight class, scheduled rounds) in the model inputs. They can't favor either fighter and are kept only as descriptive columns.
- **Missing values** remain NaN in the dataset: `d_age` 0.72%, `d_height_cm` 0.05%, `d_reach_cm` 11.4% and `d_days_since_last_fight` 25.3% (when either fighter is debuting) in the training split. Inside the model pipeline a missing difference becomes 0, meaning no information for either side, so imputation never uses data from outside the training window.

### Removed in spec 1.1.0: missingness of profile attributes (data leak)

Height, reach, stance and date of birth come from each fighter's **current** ufcstats profile. Their values don't change, but *whether they were ever recorded* depends on the rest of the career. Fighters with a single UFC fight have no recorded reach 80% of the time; fighters with 9 or more fights, 1% of the time.

Spec 1.0.0 had missing-value indicators for reach, height and age. In the training split, the fighter with missing reach **lost 94.8%** of the fights where only one side was missing, and the indicator became the largest coefficient of the model. That is information from the future.

The Stage 3 audit found this before the test window was used. Since spec 1.1.0:
- these indicators are gone, and a missing value is a neutral 0 difference;
- `PROFILE_ATTRIBUTES` in `feature_spec.py` documents the rule;
- two tests enforce it (`tests/test_no_leakage.py`):
  - no profile-attribute indicator may be a model input;
  - no single input may predict the winner more than 75% (or less than 25%) of the time in the training split.

## 7. Dataset (`data/processed/matchups.parquet`)

| Split | Event dates | All resolved fights | Model rows (decided) |
|-------|-------------|------------------:|-----------:|
| history | 1994-03-11 → 2004-12-31 | 440 | 0 (features only) |
| train | 2005-01-01 → 2021-12-31 | 5,964 | 5,856 |
| validation | 2022-01-01 → 2023-12-31 | 1,024 | 1,003 |
| test | 2024-01-01 → 2026-11-21 | 1,530 | 1,513 |

Key columns:
- **Identifiers:** `bout_id`, `event_date`, `fighter_a_id`, `fighter_b_id`, `fighter_a_name`, `fighter_b_name`.
- **Context:** `weight_class`, `gender`, `is_title_bout`, `scheduled_rounds`, `result_type`, `method`.
- **Target and selection:** `target` (1 = A won, 0 = B won, NaN for draw or NC), `split`, `is_model_row`.
- **Features:** `a_*` and `b_*` per-fighter features and display stats, plus the `d_*` model inputs.
- **Analysis only:** `a_listed_side` (where A appeared in the source listing), kept to test for leakage and never used as a model input.

The target is balanced: P(A won) is 0.49 in train, 0.48 in validation and 0.48 in test.
