# Data Dictionary

This dictionary covers the raw files in `data/raw/<snapshot_id>/` (source: see `DATA_SOURCE.md`).
All raw columns are text. The **Parsed as** column names the parser in
`src/ufc_predictor/data/parsing.py` that converts the text into a typed value. Missing markers
(`""`, `--`, `---`) always become missing (None/NaN), **never 0**.

Validity: every non-missing value of every parsed column in snapshot `35c0f2295ca3` matches its
documented format (0 invalid values; checked by `tests/test_audit.py::test_real_snapshot_values_are_valid`).

Join keys:
- `fight_results` ↔ `fight_details`: `URL` (fight URL, 1:1).
- `fight_results` ↔ `fight_stats`: (`EVENT`, `BOUT`) after trimming whitespace.
- `fight_results` ↔ `events`: `EVENT` after trimming. This fails for renamed events; see DATA_SOURCE §6.4.
- `fighter_details` ↔ `fighter_tott`: `URL` (fighter URL).
- Fights ↔ fighters: **by name only**. Resolution rules are defined in Stage 2.

---

## 1. `ufc_event_details.csv` → `events` (798 rows, one per event)

| Column | Meaning | Raw format / example | Missing | Parsed as |
|--------|---------|----------------------|---------|-----------|
| EVENT | Event name | `UFC 334: Gane vs. Hokit` | never | trimmed text |
| URL | ufcstats event page; the 16-hex suffix is a stable event ID | `http://ufcstats.com/event-details/402ea3b5ee233852` | never | `url_id` → `402ea3b5ee233852` |
| DATE | Event date (local date of the card) | `November 14, 2026` | never | `parse_event_date` → `date` |
| LOCATION | City, region, country | `New York City, New York, USA` | never | text (not used for modeling) |

## 2. `ufc_fight_details.csv` → `fight_details` (9,040 rows)

| Column | Meaning | Raw format | Missing | Parsed as |
|--------|---------|-----------|---------|-----------|
| EVENT | Event name as listed with the fight | text | never | trimmed text |
| BOUT | `"<Fighter 1> vs. <Fighter 2>"` | `Jiri Prochazka vs. Navajo Stirling` | never | `split_bout` → (name1, name2) |
| URL | ufcstats fight page (stable fight ID) | `http://ufcstats.com/fight-details/7de3df8199eafe71` | never | `url_id` |

Its URL set and row count are identical to `fight_results`, so it adds no information beyond that file. It does **not** contain fighter URLs.

## 3. `ufc_fight_results.csv` → `fight_results` (9,040 rows, one per fight listing)

| Column | Meaning | Raw format / values | Missing | Parsed as |
|--------|---------|---------------------|---------|-----------|
| EVENT | Event name (may have a trailing space; 25 rows use a renamed event name) | text | never | trimmed text |
| BOUT | `"<Fighter 1> vs. <Fighter 2>"`. **The listing order is biased toward the winner** (DATA_SOURCE §6.7) | text | never | `split_bout` |
| OUTCOME | Result for fighter 1 / fighter 2 | `W/L` 5,667 · `L/W` 3,213 · `NC/NC` 92 · `D/D` 68 | never | categorical → winner side / draw / NC |
| WEIGHTCLASS | Division and bout type; includes "Title Bout", "Interim", "Tournament", "Women's", "Catch Weight", "Open Weight" | `Light Heavyweight Bout` | never | text → derived `weight_class`, `is_title_bout`, `gender` in Stage 2 |
| METHOD | How the fight ended | `Decision - Unanimous` 3,241 · `KO/TKO` 2,888 · `Submission` 1,744 · `Decision - Split` 842 · `Decision - Majority` 106 · `TKO - Doctor's Stoppage` 100 · `Overturned` 59 · `Could Not Continue` 34 · `DQ` 24 · `Other` 2 | never | categorical (trimmed) |
| ROUND | Round in which the fight ended (1-based) | `2` | never | `parse_count` |
| TIME | Elapsed time within the final round | `4:58` | never | `parse_mmss` → seconds |
| TIME FORMAT | Scheduled structure; overtime periods count as rounds | `3 Rnd (5-5-5)` 7,972 · `5 Rnd (5-5-5-5-5)` 806 · `1 Rnd + OT (12-3)` · `No Time Limit` 31 · … | never | `parse_time_format` → scheduled rounds + seconds per round |
| REFEREE | Referee name | text | 26 empty | text (not used for modeling) |
| DETAILS | Finish description (e.g. `Punch to Head At Distance`) or judges' scorecards for decisions (`Judge 27 - 30.Judge 28 - 29.`) | text | 78 empty | text (not used for modeling) |
| URL | ufcstats fight page (fight ID). 25 URLs appear twice because of renamed events | URL | never | `url_id` |

**Fight duration** (needed for "average fight duration" and per-minute rates) is derived as the sum of
the completed scheduled rounds plus `TIME` in the final round. All 31 "No Time Limit" bouts ended in
round 1, so their duration is `TIME`. The audit found no finish time exceeding its round length.

## 4. `ufc_fight_stats.csv` → `fight_stats` (42,492 rows, one per fighter per round)

Statistics are counted **per round** for the fighter in `FIGHTER`. "X of Y" means *X landed of Y attempted*.
Opponent-side stats (strikes absorbed, takedowns defended) come from the other fighter's row of the same round.

| Column | Meaning | Raw format | Missing | Parsed as |
|--------|---------|-----------|---------|-----------|
| EVENT, BOUT | Fight key (join to results) | text | 42 blank rows | trimmed text |
| ROUND | Round label | `Round 1` | 42 blank rows | `parse_round_label` → int |
| FIGHTER | Fighter name (one of the two names in BOUT; verified for all rows) | text | 42 blank rows | trimmed text |
| KD | Knockdowns scored | `0` or `1.0` (mixed spellings) | blank rows only | `parse_count` |
| SIG.STR. | Significant strikes landed of attempted | `11 of 25` | blank rows only | `parse_x_of_y` |
| SIG.STR. % | Significant strike accuracy, rounded. **Redundant** with SIG.STR.; recompute from counts | `44%`, `---` when 0 attempted | 212 `---` | `parse_percent` (not used) |
| TOTAL STR. | All strikes (significant + non-significant) landed of attempted | `11 of 25` | blank rows only | `parse_x_of_y` |
| TD | Takedowns landed of attempted | `0 of 2` | blank rows only | `parse_x_of_y` |
| TD % | Takedown accuracy, rounded. **Redundant** with TD | `50%`, `---` when 0 attempted | 19,791 `---` | `parse_percent` (not used) |
| SUB.ATT | Submission attempts | `0` / `1.0` | blank rows only | `parse_count` |
| REV. | Reversals (sweeps from bottom to top position) | `0` / `0.0` | blank rows only | `parse_count` |
| CTRL | Control time (time spent in a dominant position) | `0:18` | 432 `--` (not recorded before 2000) | `parse_mmss` → seconds |
| HEAD / BODY / LEG | Significant strikes by **target**, landed of attempted | `4 of 16` | blank rows only | `parse_x_of_y` |
| DISTANCE / CLINCH / GROUND | Significant strikes by **position**, landed of attempted | `11 of 25` | blank rows only | `parse_x_of_y` |

Integrity: landed ≤ attempted holds in every row and column. 21 rows are exact duplicates.
1 fight key (Sakuraba vs. Silveira) covers two separate bouts.

## 5. `ufc_fighter_details.csv` → `fighter_details` (4,629 rows, one per fighter)

| Column | Meaning | Raw format | Missing | Parsed as |
|--------|---------|-----------|---------|-----------|
| FIRST | First name (empty for single-name fighters) | text | 17 empty | trimmed text |
| LAST | Last name | text | never | trimmed text |
| NICKNAME | Nickname | text | 2,033 empty | text (display only) |
| URL | ufcstats fighter page; the 16-hex suffix is the **canonical `fighter_id`** | URL | never | `url_id` |

Display name = `FIRST + " " + LAST` (trimmed). Unique per URL, but 9 names are shared by more than one fighter.

## 6. `ufc_fighter_tott.csv` → `fighter_tott` (4,630 rows, "tale of the tape")

| Column | Meaning | Raw format | Missing (of 4,630) | Parsed as | Modeling use |
|--------|---------|-----------|---------|-----------|--------------|
| FIGHTER | Fighter name (may differ from `fighter_details`; 48 IDs differ, some are wrong people) | text | never | trimmed text | alias only, with checks |
| HEIGHT | Height | `5' 11"` | 518 `--` | `parse_height_cm` → cm | static attribute |
| WEIGHT | **Current** listed weight | `155 lbs.` | 90 `--` | `parse_weight_lbs` | **not used** (not historical) |
| REACH | Arm span | `72"` | 2,140 `--` | `parse_reach_cm` → cm | static attribute |
| STANCE | Orthodox 2,769 · Southpaw 609 · Switch 219 · Open Stance 7 | text | 1,023 empty | categorical | static attribute |
| DOB | Date of birth (range 1943-01-25 → 2005-12-20) | `Jul 13, 1978` | 779 `--` | `parse_dob` → `date` | age at each fight date |
| URL | Fighter page → `fighter_id` | URL | never | `url_id` | join key |

---

## 7. Statistic availability: direct vs. calculated

**Available directly per fight** (from `fight_results` + `fight_stats`, so usable for strictly pre-fight aggregation):
result, method, finish round and time, scheduled format, weight class / title bout, and per-round KD,
significant / total strikes (landed, attempted, by target and position), takedowns (landed, attempted),
submission attempts, reversals and control time.

**Must be calculated by us** (Stage 3, using only fights before each fight date). The ufcstats career
numbers on fighter pages include future fights and are forbidden:

| App statistic (spec §3) | Calculation from per-fight data |
|-------------------------|---------------------------------|
| Wins / losses (UFC record) | count of prior W / L (draws and NC listed separately) |
| Knockout wins | prior wins with METHOD in {KO/TKO, TKO - Doctor's Stoppage} |
| Submission wins | prior wins with METHOD = Submission |
| Significant strikes per minute | Σ SIG.STR. landed / Σ minutes fought |
| Striking accuracy | Σ SIG.STR. landed / Σ SIG.STR. attempted |
| Takedown accuracy | Σ TD landed / Σ TD attempted |
| Takedown defense | 1 − Σ opponent TD landed / Σ opponent TD attempted |
| Average fight duration | Σ fight seconds / number of fights |
| Additional model features | strikes absorbed per minute, striking defense, TD / sub attempts / KD per 15 min, control share, streaks, recent form, KO losses, days since last fight, age, height, reach, Elo, opponent strength |

**Not available**: professional record outside the UFC, weigh-in weights, fighter camp or other context,
and betting odds (deliberately excluded). Judges' scorecards exist inside `DETAILS` but aren't used.
