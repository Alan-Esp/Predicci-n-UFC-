# Raw Data Quality Audit

Generated: 2026-12-08T14:49:58 by `scripts/audit_data.py`. 
This report measures problems only; nothing in the raw data was modified.

- Source: `Greco1899/scrape_ufc_stats` @ `35c0f2295ca3988d81a88d09fb6a0946b1b3e5f1`
- Snapshot: `35c0f2295ca3` (downloaded 2026-12-08T20:44:36+00:00)
- Event coverage: 1994-03-11 → 2026-11-21 (798 events)
- Real data: `is_synthetic = false`

## 1. Tables

| table | rows | columns | exact_duplicate_rows |
|---|---|---|---|
| events | 798 | 4 | 0 |
| fight_details | 9040 | 3 | 0 |
| fight_results | 9040 | 11 | 0 |
| fight_stats | 42492 | 19 | 21 |
| fighter_details | 4629 | 4 | 0 |
| fighter_tott | 4630 | 7 | 0 |


## 2. Column profiles (missing markers, distinct values, parse validity)

`n_invalid` counts non-missing values that the format parser rejects.


### events

| column | n_rows | n_missing | pct_missing | missing_tokens | n_unique | parser | n_invalid | invalid_examples |
|---|---|---|---|---|---|---|---|---|
| EVENT | 798 | 0 | 0.0 |  | 798 | text | 0 |  |
| URL | 798 | 0 | 0.0 |  | 798 | url_id | 0 |  |
| DATE | 798 | 0 | 0.0 |  | 793 | parse_event_date | 0 |  |
| LOCATION | 798 | 0 | 0.0 |  | 175 | text | 0 |  |


### fight_details

| column | n_rows | n_missing | pct_missing | missing_tokens | n_unique | parser | n_invalid | invalid_examples |
|---|---|---|---|---|---|---|---|---|
| EVENT | 9040 | 0 | 0.0 |  | 801 | text | 0 |  |
| BOUT | 9040 | 0 | 0.0 |  | 8875 | split_bout | 0 |  |
| URL | 9040 | 0 | 0.0 |  | 9015 | url_id | 0 |  |


### fight_results

| column | n_rows | n_missing | pct_missing | missing_tokens | n_unique | parser | n_invalid | invalid_examples |
|---|---|---|---|---|---|---|---|---|
| EVENT | 9040 | 0 | 0.0 |  | 801 | text | 0 |  |
| BOUT | 9040 | 0 | 0.0 |  | 8875 | split_bout | 0 |  |
| OUTCOME | 9040 | 0 | 0.0 |  | 4 | text | 0 |  |
| WEIGHTCLASS | 9040 | 0 | 0.0 |  | 120 | text | 0 |  |
| METHOD | 9040 | 0 | 0.0 |  | 10 | text | 0 |  |
| ROUND | 9040 | 0 | 0.0 |  | 5 | parse_count | 0 |  |
| TIME | 9040 | 0 | 0.0 |  | 339 | parse_mmss | 0 |  |
| TIME FORMAT | 9040 | 0 | 0.0 |  | 20 | parse_time_format | 0 |  |
| REFEREE | 9040 | 26 | 0.3 | ''=26 | 252 | text | 0 |  |
| DETAILS | 9040 | 78 | 0.9 | ''=78 | 4363 | text | 0 |  |
| URL | 9040 | 0 | 0.0 |  | 9015 | url_id | 0 |  |


### fight_stats

| column | n_rows | n_missing | pct_missing | missing_tokens | n_unique | parser | n_invalid | invalid_examples |
|---|---|---|---|---|---|---|---|---|
| EVENT | 42492 | 0 | 0.0 |  | 801 | text | 0 |  |
| BOUT | 42492 | 0 | 0.0 |  | 8875 | split_bout | 0 |  |
| ROUND | 42492 | 42 | 0.1 | ''=42 | 6 | parse_round_label | 0 |  |
| FIGHTER | 42492 | 42 | 0.1 | ''=42 | 2770 | text | 0 |  |
| KD | 42492 | 42 | 0.1 | ''=42 | 9 | parse_count | 0 |  |
| SIG.STR. | 42492 | 42 | 0.1 | ''=42 | 3547 | parse_x_of_y | 0 |  |
| SIG.STR. % | 42492 | 254 | 0.6 | '---'=212, ''=42 | 100 | parse_percent | 0 |  |
| TOTAL STR. | 42492 | 42 | 0.1 | ''=42 | 4703 | parse_x_of_y | 0 |  |
| TD | 42492 | 42 | 0.1 | ''=42 | 81 | parse_x_of_y | 0 |  |
| TD % | 42492 | 19833 | 46.7 | '---'=19791, ''=42 | 46 | parse_percent | 0 |  |
| SUB.ATT | 42492 | 42 | 0.1 | ''=42 | 12 | parse_count | 0 |  |
| REV. | 42492 | 42 | 0.1 | ''=42 | 8 | parse_count | 0 |  |
| CTRL | 42492 | 474 | 1.1 | '--'=432, ''=42 | 302 | parse_mmss | 0 |  |
| HEAD | 42492 | 42 | 0.1 | ''=42 | 2854 | parse_x_of_y | 0 |  |
| BODY | 42492 | 42 | 0.1 | ''=42 | 383 | parse_x_of_y | 0 |  |
| LEG | 42492 | 42 | 0.1 | ''=42 | 262 | parse_x_of_y | 0 |  |
| DISTANCE | 42492 | 42 | 0.1 | ''=42 | 2994 | parse_x_of_y | 0 |  |
| CLINCH | 42492 | 42 | 0.1 | ''=42 | 412 | parse_x_of_y | 0 |  |
| GROUND | 42492 | 42 | 0.1 | ''=42 | 699 | parse_x_of_y | 0 |  |


### fighter_details

| column | n_rows | n_missing | pct_missing | missing_tokens | n_unique | parser | n_invalid | invalid_examples |
|---|---|---|---|---|---|---|---|---|
| FIRST | 4629 | 17 | 0.4 | ''=17 | 2151 | text | 0 |  |
| LAST | 4629 | 0 | 0.0 |  | 3452 | text | 0 |  |
| NICKNAME | 4629 | 2033 | 43.9 | ''=2033 | 2028 | text | 0 |  |
| URL | 4629 | 0 | 0.0 |  | 4629 | url_id | 0 |  |


### fighter_tott

| column | n_rows | n_missing | pct_missing | missing_tokens | n_unique | parser | n_invalid | invalid_examples |
|---|---|---|---|---|---|---|---|---|
| FIGHTER | 4630 | 0 | 0.0 |  | 4621 | text | 0 |  |
| HEIGHT | 4630 | 518 | 11.2 | '--'=518 | 28 | parse_height_cm | 0 |  |
| WEIGHT | 4630 | 90 | 1.9 | '--'=90 | 114 | parse_weight_lbs | 0 |  |
| REACH | 4630 | 2140 | 46.2 | '--'=2140 | 28 | parse_reach_cm | 0 |  |
| STANCE | 4630 | 1023 | 22.1 | ''=1023 | 6 | text | 0 |  |
| DOB | 4630 | 779 | 16.8 | '--'=779 | 3231 | parse_dob | 0 |  |
| URL | 4630 | 0 | 0.0 |  | 4630 | url_id | 0 |  |


## 3. Events

- n_events: 798
- first_event_date: 1994-03-11
- last_event_date: 2026-11-21
- n_future_events: 0
- n_duplicate_event_names: 0
- n_duplicate_event_urls: 0

## 4. Fight results

- n_result_rows: 9040
- n_invalid_outcomes: 0
- n_rows_event_not_in_events_table: 27
- events_not_in_events_table: ['UFC - Road to UFC 4.6', 'UFC Fight Night: Grasso vs. Shevchenko 2', 'UFC Fight Night: Lopes vs. Silva']
- n_duplicate_fight_urls: 25
- n_duplicate_fight_urls_explained_by_renamed_event: 25
- n_duplicate_event_bout_pairs: 1
- n_inconsistent_finish: 0

### Outcomes (first listed / second listed)

| outcome | count |
|---|---|
| W/L | 5667 |
| L/W | 3213 |
| NC/NC | 92 |
| D/D | 68 |


### Methods

| method | count |
|---|---|
| Decision - Unanimous | 3241 |
| KO/TKO | 2888 |
| Submission | 1744 |
| Decision - Split | 842 |
| Decision - Majority | 106 |
| TKO - Doctor's Stoppage | 100 |
| Overturned | 59 |
| Could Not Continue | 34 |
| DQ | 24 |
| Other | 2 |


### Time formats

| time_format | count |
|---|---|
| 3 Rnd (5-5-5) | 7972 |
| 5 Rnd (5-5-5-5-5) | 806 |
| 1 Rnd + OT (12-3) | 88 |
| 3 Rnd + OT (5-5-5-5) | 46 |
| No Time Limit | 31 |
| 1 Rnd (20) | 25 |
| 1 Rnd + 2OT (15-3-3) | 20 |
| 2 Rnd (5-5) | 14 |
| 1 Rnd (15) | 12 |
| 1 Rnd (10) | 7 |
| 1 Rnd (12) | 6 |
| 1 Rnd + OT (30-5) | 3 |
| 1 Rnd + OT (15-3) | 2 |
| 1 Rnd (18) | 2 |
| 3 Rnd (10-5-5) | 1 |
| 1 Rnd + 2OT (24-3-3) | 1 |
| 1 Rnd + OT (27-3) | 1 |
| 1 Rnd + OT (30-3) | 1 |
| 1 Rnd (30) | 1 |
| 1 Rnd + OT (31-5) | 1 |


### Duplicate fight URLs (first 10 rows)

| event | bout | OUTCOME | METHOD | URL |
|---|---|---|---|---|
| Noche UFC: Lopes vs. Silva | Jose Daniel Medina vs. Dusko Todorovic | L/W | Submission  | http://ufcstats.com/fight-details/07a378b257aad5a9 |
| UFC Fight Night: Lopes vs. Silva | Jose Daniel Medina vs. Dusko Todorovic | L/W | Submission  | http://ufcstats.com/fight-details/07a378b257aad5a9 |
| Noche UFC: Grasso vs. Shevchenko 2 | Josefine Knutsson vs. Marnic Mann | W/L | Decision - Unanimous  | http://ufcstats.com/fight-details/11318a7807cee8ca |
| UFC Fight Night: Grasso vs. Shevchenko 2 | Josefine Knutsson vs. Marnic Mann | W/L | Decision - Unanimous  | http://ufcstats.com/fight-details/11318a7807cee8ca |
| Noche UFC: Lopes vs. Silva | Kelvin Gastelum vs. Dustin Stoltzfus | W/L | Decision - Unanimous  | http://ufcstats.com/fight-details/114d2f6fcd3f6f00 |
| UFC Fight Night: Lopes vs. Silva | Kelvin Gastelum vs. Dustin Stoltzfus | W/L | Decision - Unanimous  | http://ufcstats.com/fight-details/114d2f6fcd3f6f00 |
| Noche UFC: Lopes vs. Silva | Alexander Hernandez vs. Diego Ferreira | W/L | KO/TKO  | http://ufcstats.com/fight-details/202c47db69768356 |
| UFC Fight Night: Lopes vs. Silva | Alexander Hernandez vs. Diego Ferreira | W/L | KO/TKO  | http://ufcstats.com/fight-details/202c47db69768356 |
| Noche UFC: Grasso vs. Shevchenko 2 | Daniel Zellhuber vs. Christos Giagos | W/L | Submission  | http://ufcstats.com/fight-details/2e1435c160bfe8b2 |
| UFC Fight Night: Grasso vs. Shevchenko 2 | Daniel Zellhuber vs. Christos Giagos | W/L | Submission  | http://ufcstats.com/fight-details/2e1435c160bfe8b2 |


### Duplicate event + bout pairs

| event | bout | OUTCOME | METHOD | ROUND | TIME | URL |
|---|---|---|---|---|---|---|
| UFC - Ultimate Japan | Kazushi Sakuraba vs. Marcus Silveira | W/L | Submission  | 1 | 3:44 | http://ufcstats.com/fight-details/ec1bda9a4c2aab42 |
| UFC - Ultimate Japan | Kazushi Sakuraba vs. Marcus Silveira | NC/NC | Overturned  | 1 | 1:51 | http://ufcstats.com/fight-details/2750ac5854e8b28b |


### Inconsistent finish round/time

_(none)_


## 5. Round-by-round fight stats

- n_stat_rows: 42492
- n_blank_fighter_or_round_rows: 42
- n_exact_duplicate_rows: 21
- n_landed_gt_attempted: 0
- n_fighter_not_in_bout_string: 0
- n_bouts_without_stats: 21
- n_bouts_round_count_mismatch: 2
- n_stats_bouts_not_in_results: 0
- n_ctrl_missing: 432

### Blank rows (first 10)

| event | bout | round_label | fighter |
|---|---|---|---|
| UFC - Ultimate Brazil | Cesar Marscucci vs. Paulo Santos |  |  |
| UFC - Ultimate Brazil | Cesar Marscucci vs. Paulo Santos |  |  |
| UFC 17: Redemption | Andre Roberts vs. Harry Moskowitz |  |  |
| UFC 17: Redemption | Andre Roberts vs. Harry Moskowitz |  |  |
| UFC 16: Battle in the Bayou | Chris Brennan vs. Courtney Turner |  |  |
| UFC 16: Battle in the Bayou | Chris Brennan vs. Courtney Turner |  |  |
| UFC 16: Battle in the Bayou | Laverne Clark vs. Josh Stuart |  |  |
| UFC 16: Battle in the Bayou | Laverne Clark vs. Josh Stuart |  |  |
| UFC 12: Judgement Day | Justin Martin vs. Eric Martin |  |  |
| UFC 12: Judgement Day | Justin Martin vs. Eric Martin |  |  |


### Bouts whose stats rows do not match the finish round (first 20)

| event | bout | ROUND | n_rows | max_round | n_fighters |
|---|---|---|---|---|---|
| UFC - Ultimate Japan | Kazushi Sakuraba vs. Marcus Silveira | 1 | 4.0 | 1.0 | 2.0 |
| UFC - Ultimate Japan | Kazushi Sakuraba vs. Marcus Silveira | 1 | 4.0 | 1.0 | 2.0 |


### Bouts with no stats

| event | bout | OUTCOME | METHOD |
|---|---|---|---|
| UFC - Ultimate Brazil | Cesar Marscucci vs. Paulo Santos | W/L | KO/TKO  |
| UFC 17: Redemption | Andre Roberts vs. Harry Moskowitz | W/L | Decision - Unanimous  |
| UFC 16: Battle in the Bayou | Chris Brennan vs. Courtney Turner | W/L | Submission  |
| UFC 16: Battle in the Bayou | Laverne Clark vs. Josh Stuart | W/L | KO/TKO  |
| UFC 12: Judgement Day | Justin Martin vs. Eric Martin | W/L | Submission  |
| UFC 12: Judgement Day | Nick Sanzo vs. Jackie Lee | W/L | KO/TKO  |
| UFC - Ultimate Ultimate '96 | Tai Bowden vs. Jack Nilson | W/L | KO/TKO  |
| UFC - Ultimate Ultimate '96 | Steve Nelmark vs. Marcus Bossett | W/L | Submission  |
| UFC - Ultimate Ultimate '96 | Mark Hall vs. Felix Lee Mitchell | W/L | KO/TKO  |
| UFC 11: The Proving Ground | Roberto Traven vs. Dave Berry | W/L | KO/TKO  |
| UFC 11: The Proving Ground | Scott Ferrozzo vs. Sam Fulton | W/L | Submission  |
| UFC 10: The Tournament | Sam Adkins vs. Felix Lee Mitchell | W/L | Decision - Unanimous  |
| UFC 8: David vs Goliath | Sam Adkins vs. Keith Mielke | W/L | KO/TKO  |
| UFC - Ultimate Ultimate '95 | Mark Hall vs. Trent Jenkins | W/L | Submission  |
| UFC - Ultimate Ultimate '95 | Joe Charles vs. Scott Bessac | W/L | Submission  |
| UFC 7: The Brawl in Buffalo | Onassis Parungao vs. Francesco Maturi | W/L | KO/TKO  |
| UFC 7: The Brawl in Buffalo | Joel Sutton vs. Geza Kalman | W/L | TKO - Doctor's Stoppage  |
| UFC 6: Clash of the Titans | Anthony Macias vs. He-Man Gipson | W/L | KO/TKO  |
| UFC 6: Clash of the Titans | Joel Sutton vs. Jack McGlaughlin | W/L | KO/TKO  |
| UFC 4: Revenge of the Warriors | Marcus Bossett vs. Eldo Xavier Dias | W/L | KO/TKO  |


## 6. Fighters and identity resolution

- n_fighter_details: 4629
- n_fighter_tott: 4630
- n_ids_only_in_tott: 1
- n_ids_only_in_details: 0
- n_ids_spelled_differently: 48
- n_ambiguous_names: 11
- ambiguous_names: ['Anthony Figueroa', 'Anthony Romero', 'Bruno Silva', 'Henrique Da Silva Lopes', 'Jean Silva', 'Joey Gomez', 'Jose Montanha', 'Michael McDonald', 'Mike Davis', 'Tony Johnson', 'Victor Valenzuela']
- n_bout_sides: 18080
- n_bout_sides_unknown_name: 3
- unknown_bout_names: ['Rafael Cerquiera']
- n_bout_sides_ambiguous_name: 54
- n_bouts_with_unresolvable_side: 56
- n_stat_rows_unknown_name: 5
- n_same_name_same_date_multi_bout: 67
- tott_missing_counts: {'HEIGHT': 518, 'WEIGHT': 90, 'REACH': 2140, 'STANCE': 1023, 'DOB': 779}
- stance_counts: {'Orthodox': 2769, '(missing)': 1023, 'Southpaw': 609, 'Switch': 219, 'Open Stance': 7, 'Sideways': 3}
- dob_min: 1943-01-25
- dob_max: 2005-12-20

### Names shared by more than one fighter ID

| name | fighter_id | origin |
|---|---|---|
| Anthony Figueroa | 35e3a24591f4e2cd | fighter_details |
| Anthony Figueroa | 35e3a24591f4e2cd | fighter_tott |
| Anthony Figueroa | daff32bc96d1eabf | fighter_details |
| Anthony Figueroa | daff32bc96d1eabf | fighter_tott |
| Anthony Romero | 4419acb81e6f0ea4 | fighter_details |
| Anthony Romero | 4419acb81e6f0ea4 | fighter_tott |
| Anthony Romero | 6f81399074fcdbba | fighter_details |
| Anthony Romero | 6f81399074fcdbba | fighter_tott |
| Bruno Silva | 12ebd7d157e91701 | fighter_details |
| Bruno Silva | 12ebd7d157e91701 | fighter_tott |
| Bruno Silva | 294aa73dbf37d281 | fighter_details |
| Bruno Silva | 294aa73dbf37d281 | fighter_tott |
| Henrique Da Silva Lopes | 1f8cd7634e8286ff | fighter_tott |
| Henrique Da Silva Lopes | 4e30f2761b6bd3b5 | fighter_details |
| Jean Silva | 52ef95b5860fb28c | fighter_details |
| Jean Silva | 52ef95b5860fb28c | fighter_tott |
| Jean Silva | 9211aae062b799d6 | fighter_details |
| Jean Silva | 9211aae062b799d6 | fighter_tott |
| Joey Gomez | 0778f94eb5d588a5 | fighter_details |
| Joey Gomez | 0778f94eb5d588a5 | fighter_tott |
| Joey Gomez | 3a28e1e641366308 | fighter_details |
| Joey Gomez | 3a28e1e641366308 | fighter_tott |
| Jose Montanha | 1f8cd7634e8286ff | fighter_details |
| Jose Montanha | 4e30f2761b6bd3b5 | fighter_tott |
| Michael McDonald | d0314416a7f26527 | fighter_details |
| Michael McDonald | d0314416a7f26527 | fighter_tott |
| Michael McDonald | d52ef694108f8235 | fighter_details |
| Michael McDonald | d52ef694108f8235 | fighter_tott |
| Mike Davis | c8661e204c66f325 | fighter_details |
| Mike Davis | c8661e204c66f325 | fighter_tott |
| Mike Davis | fb3e61720be4690c | fighter_details |
| Mike Davis | fb3e61720be4690c | fighter_tott |
| Tony Johnson | 3641a0d117e9bc6c | fighter_details |
| Tony Johnson | 3641a0d117e9bc6c | fighter_tott |
| Tony Johnson | a45bab49951a45cd | fighter_details |
| Tony Johnson | a45bab49951a45cd | fighter_tott |
| Victor Valenzuela | 078695e385ec2f57 | fighter_details |
| Victor Valenzuela | 078695e385ec2f57 | fighter_tott |
| Victor Valenzuela | de277a4abcfeea46 | fighter_details |
| Victor Valenzuela | de277a4abcfeea46 | fighter_tott |


### Same fighter ID spelled differently in the two fighter tables

| fighter_id | details_name | tott_name |
|---|---|---|
| 01c9e4013afce141 | Michael Aswell Jr. | Michael Aswell |
| 0e75cd3ba8274cea | Tom Pagliarulo | Thomas Pagliarulo |
| 130b65b53f30f33c | Ilimbek Akylbek | Ilimbek Akylbek Uulu |
| 1433786ac76cf777 | Colley Bradford | ColleyBradford |
| 14a48a86b2b57f0e | Alex Apodaca | Alexis Apodaca |
| 19388069e19ec6b9 | Douglas Henrique Rodrigues | Douglas Rodrigues |
| 1f8cd7634e8286ff | Jose Montanha | Henrique Da Silva Lopes |
| 20a0e4cc5227c117 | Jose Souza | Jose Henrique |
| 23dec7c47cb418f8 | Zach Reese | Zachary Reese |
| 2bbdbc925f4323ac | Mahammadali Osmanli | Mehemmedeli Osmanli |
| 2d85fcb4468c30d7 | Meng Bo | Bo Meng |
| 2e1f3640443272ad | Carlos Petruzzella | Carlos Petruzella |
| 3261aa79bf6caa64 | Ben Johnston | Benjamin Donovan Johnston |
| 34d4cae19105eb68 | Cam Nelson | Cameron Nelson |
| 41523699f37d400c | Sean King III | Sean King |
| 44f95ae20a6238e5 | Roman Gabriel Puga | Roman Puga |
| 4e30f2761b6bd3b5 | Henrique Da Silva Lopes | Jose Montanha |
| 504d3a11e4408253 | BoHyun Park | Bo Hyun Park |
| 52b6bf4528130e86 | Shem Rock | Shaqueme Rock |
| 751aa58b7fb03c74 | Kwon WonIl | Kwon Won Il |
| 770108c77e4bcfd8 | Norbert Novenyi Jr. | Norbert Novenyi |
| 87f19d19f4cb73f8 | Magomed Bibulatov | Bibulatov Magomed |
| 8988705468d04ef7 | Nick Galanti | Nicholas Galanti |
| 8a81a0707350c4a8 | Joe Kropschot | Joseph Kropschot |
| 8e4902b4a8045070 | Hector Santiago | Hector de Sousa Santiago |
| 93666034ca7c65be | Preston LaGrange | Preston La Grange |
| 98a58c26c5b1ed17 | Patricio Pitbull | Patricio Freire |
| 9ac4e43ed56429ed | Levi Rodrigues Jr. | Levi Rodrigues |
| 9c58d5a8c8d9fa73 | Greg Foster | Gregory Foster |
| 9f5609dba6584ab2 | Regina Tarin | Regina Malpica Rivera |
| a1a91dbf41a029c4 | Tina Black | Valesca Machado |
| a47e9ec288c91067 | Jeremy Freitag | JeremyFreitag |
| a53657e43b00614e | GwanWoo Lim | Kwan Woo Lim |
| a6e76a8bf3c59ef6 | Davi Cabral | Davi Cabral de Souza |
| aeeba48b683a05f1 | Aline Pereira | Aline Silva Pereira |
| b01a5e0dcd9f231d | Muhammad Saidov | Muhammad Said |
| b3db81defb03d7af | Apollo Gomes | Severino Apollo Gomes |
| bc7f4b2d4c2724a2 | Tyrell Fortune | Regina Malpica |
| be5fd2ae27d20842 | Regezhen | Gezhen Re |
| bfb58d214212127b | Will Rentz | William Rentz |
| ccf25f81fcdaecb4 | John Mitchell | Alexander Trujillo |
| d399b2bfa2c27d9e | Douglas da Lapa | Douglas Da Lapa |
| e3b30b573e7f0d19 | Adrian Luna Martinetti | Juan Adrian Luna |
| e6666480a830f764 | YiSak Lee | Yi Sak Lee |
| e82b2adcaeff71ec | Rafael Del Real | RafaelDel Real |
| eee0ef3e2b14816b | Kai Kamaka III | Kai Kamaka |
| f64e4ecd214c6378 | Jonathan Mix | JonathanMix |
| fc08099550072fe4 | Waldo Cortes Acosta | Waldo Cortes-Acosta |


### Bout names not found in either fighter table

| event | bout | URL | name | side |
|---|---|---|---|---|
| UFC Fight Night: Dolidze vs. Hernandez | Julius Walker vs. Rafael Cerquiera | http://ufcstats.com/fight-details/3d6571790c21527c | Rafael Cerquiera | second |
| UFC Fight Night: Cejudo vs. Song | Modestas Bukauskas vs. Rafael Cerquiera | http://ufcstats.com/fight-details/b6475543ab6d20c9 | Rafael Cerquiera | second |
| UFC 308: Topuria vs. Holloway | Ibo Aslan vs. Rafael Cerquiera | http://ufcstats.com/fight-details/781a2ea50f5ae68f | Rafael Cerquiera | second |


### Same name in more than one bout on one date

| name | event_date | n_bouts |
|---|---|---|
| Anthony Macias | 1995-07-14 00:00:00 | 2 |
| Brian Johnston | 1996-07-12 00:00:00 | 2 |
| Brian Johnston | 1996-09-20 00:00:00 | 2 |
| Carlos Newton | 1998-05-15 00:00:00 | 2 |
| Chris Brennan | 1998-03-13 00:00:00 | 2 |
| Dan Bobish | 1997-07-27 00:00:00 | 2 |
| Dan Henderson | 1998-05-15 00:00:00 | 2 |
| Dan Severn | 1994-12-16 00:00:00 | 3 |
| Dan Severn | 1995-04-07 00:00:00 | 3 |
| Dan Severn | 1995-12-16 00:00:00 | 3 |
| Dave Beneteau | 1995-04-07 00:00:00 | 3 |
| David Abbott | 1995-07-14 00:00:00 | 3 |
| David Abbott | 1995-12-16 00:00:00 | 2 |
| David Abbott | 1996-09-20 00:00:00 | 2 |
| David Abbott | 1996-12-07 00:00:00 | 3 |
| Don Frye | 1996-02-16 00:00:00 | 3 |
| Don Frye | 1996-07-12 00:00:00 | 3 |
| Don Frye | 1996-12-07 00:00:00 | 3 |
| Dwayne Cason | 1997-10-17 00:00:00 | 2 |
| Gary Goodridge | 1996-02-16 00:00:00 | 3 |
| Gary Goodridge | 1996-07-12 00:00:00 | 2 |
| Guy Mezger | 1997-05-30 00:00:00 | 2 |
| Harold Howard | 1994-09-09 00:00:00 | 2 |
| Jason DeLucia | 1994-03-11 00:00:00 | 2 |
| Jerry Bohlander | 1996-02-16 00:00:00 | 2 |
| Jerry Bohlander | 1997-02-07 00:00:00 | 2 |
| Johnny Rhodes | 1994-03-11 00:00:00 | 3 |
| Katsuhisa Fujii | 1999-11-19 00:00:00 | 2 |
| Kazushi Sakuraba | 1997-12-21 00:00:00 | 2 |
| Keith Hackney | 1994-12-16 00:00:00 | 2 |


## 7. Coverage by year

`pct_first_listed_won` is computed over decided bouts (W/L or L/W). Values far from 50% 
mean the listing order leaks the result.

| year | bouts | draw_or_nc | pct_with_round_stats | pct_with_control_time | pct_first_listed_won |
|---|---|---|---|---|---|
| 1994 | 31 | 0 | 93.5 | 0.0 | 100.0 |
| 1995 | 40 | 2 | 85.0 | 0.0 | 100.0 |
| 1996 | 43 | 0 | 83.7 | 0.0 | 100.0 |
| 1997 | 41 | 1 | 95.1 | 0.0 | 100.0 |
| 1998 | 25 | 0 | 84.0 | 0.0 | 100.0 |
| 1999 | 44 | 2 | 100.0 | 50.0 | 100.0 |
| 2000 | 43 | 1 | 100.0 | 100.0 | 100.0 |
| 2001 | 40 | 1 | 100.0 | 100.0 | 100.0 |
| 2002 | 53 | 1 | 100.0 | 100.0 | 100.0 |
| 2003 | 41 | 2 | 100.0 | 100.0 | 100.0 |
| 2004 | 39 | 0 | 100.0 | 100.0 | 100.0 |
| 2005 | 80 | 1 | 100.0 | 100.0 | 100.0 |
| 2006 | 158 | 0 | 100.0 | 100.0 | 100.0 |
| 2007 | 171 | 2 | 100.0 | 100.0 | 100.0 |
| 2008 | 201 | 0 | 100.0 | 100.0 | 100.0 |
| 2009 | 215 | 2 | 100.0 | 100.0 | 100.0 |
| 2010 | 253 | 3 | 100.0 | 100.0 | 61.2 |
| 2011 | 300 | 5 | 100.0 | 100.0 | 59.7 |
| 2012 | 341 | 8 | 100.0 | 100.0 | 62.5 |
| 2013 | 386 | 10 | 100.0 | 100.0 | 59.3 |
| 2014 | 503 | 9 | 100.0 | 100.0 | 63.2 |
| 2015 | 473 | 9 | 100.0 | 100.0 | 57.1 |
| 2016 | 493 | 10 | 100.0 | 100.0 | 59.2 |
| 2017 | 457 | 11 | 100.0 | 100.0 | 55.6 |
| 2018 | 474 | 5 | 100.0 | 100.0 | 54.2 |
| 2019 | 516 | 10 | 100.0 | 100.0 | 57.1 |
| 2020 | 456 | 12 | 100.0 | 100.0 | 61.5 |
| 2021 | 509 | 12 | 100.0 | 100.0 | 56.9 |
| 2022 | 511 | 5 | 100.0 | 100.0 | 59.5 |
| 2023 | 520 | 16 | 100.0 | 100.0 | 57.3 |
| 2024 | 517 | 4 | 100.0 | 100.0 | 54.0 |
| 2025 | 520 | 7 | 100.0 | 100.0 | 55.8 |
| 2026 | 519 | 6 | 100.0 | 100.0 | 54.4 |


## 8. Physical attributes by fighter debut period

| debut_period | fighters | pct_height | pct_reach | pct_dob | pct_stance |
|---|---|---|---|---|---|
| 1990 | 37 | 91.9 | 2.7 | 35.1 | 73.0 |
| 1995 | 160 | 90.0 | 6.9 | 43.1 | 80.0 |
| 2000 | 128 | 100.0 | 34.4 | 89.1 | 97.7 |
| 2005 | 386 | 100.0 | 60.1 | 94.0 | 100.0 |
| 2010 | 693 | 99.7 | 75.2 | 99.4 | 97.0 |
| 2015 | 608 | 99.8 | 89.8 | 99.8 | 98.0 |
| 2020 | 539 | 100.0 | 99.8 | 100.0 | 100.0 |
| 2025 | 217 | 65.0 | 64.1 | 96.8 | 70.0 |

