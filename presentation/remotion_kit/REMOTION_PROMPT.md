# Prompt for Claude Code: animated slide presentation with Remotion

> Copy this whole `remotion_kit` folder into an **empty folder**, open Claude Code there and say:
> "Read `remotion_kit/REMOTION_PROMPT.md` and follow it. Ask me any questions before you start."

---

Build an **animated slide presentation** with **Remotion** (React + TypeScript) titled
**"How does the UFC AI Fight Predictor work?"**

## 0. How it will be used (read this first)

- A student presents it **live** in an English class. The audience is classmates and a teacher,
  not engineers.
- It is **not a continuous video**. It has **11 scenes that work like slides**. Each scene plays
  a short entrance animation (3–6 s) and then **freezes on its last frame** (no loop, no fade
  out). It stays there while the student talks, until **the student advances manually**.
- **No voice-over, no audio, no music, no subtitles.** The student speaks live.
  `speaker_notes.md` contains what the student will say; it is **not** shown on screen.
- Each scene must make sense **without narration**: one idea per scene, short on-screen text in
  **simple, intermediate-level English**. Use no technical jargon on screen: no "logistic
  regression", "features", "log-odds", "calibration" or "dataset". Say "the computer", "the app",
  "real fights", "patterns" and "chances".

**Before writing any code**, briefly explain your planned project structure and ask any
questions you have. After building, give exact Windows commands to install, run and render.

## 1. Source material in this folder (use it, don't invent anything)

- `video_data.json`: **every number on screen must come from this file.** It was exported from
  the real project by `scripts/export_video_data.py`. Never type statistics by hand and never add
  numbers that aren't in it.
  - `dataset.fights` (9013), `dataset.fighters` (2775), `dataset.first_event`, `dataset.last_event`
  - `dataset.fights_per_year`: object year → fights (for a growing bar chart)
  - `dataset.how_fights_end_pct`: decision / KO-TKO / submission shares
  - `training.learned_from` = [start date, end date, number of fights]; same shape for
    `training.checked_on` and `training.tested_on`
  - `results.accuracy_pct` (64.8), `results.test_fights` (1513), `results.coin_flip_accuracy_pct`,
    `results.confidence_bands[]` (`label`, `fights`, `model_said_pct`, `favorite_won_pct`)
  - `matchups[0]`: **the main demo**, Islam Makhachev vs Belal Muhammad. It has `prob_a_pct`,
    `prob_b_pct`, `favorite`, `confidence_label`, `factors[]` (use `plain_headline`, `favors`,
    `side` "A"/"B", `share_pct`) and `tale_of_the_tape[]` (`label`, `a_text`, `b_text`,
    `a_value`, `b_value`)
  - `matchups[1]` and `matchups[2]`: optional extra examples (a clear edge, and an almost 50/50 fight)
  - `central_message`, `disclaimer`, `data_source`
  - `brand`: colors and fonts
- `assets/screenshots/*.png`: real screenshots of the running app (2× resolution), for the demo
  scenes, shown inside a dark browser frame:
  - `01_header.png`: app title
  - `02_search_and_select.png`: search boxes and fighter selection
  - `03_fighter_cards.png`: the two fighter cards
  - `04_stat_comparison.png`: statistics comparison bars
  - `05_prediction.png`: 80.5% vs 19.5% result
  - `06_why_summary.png`: explanation text
  - `07_why_factors.png`: factor cards
  - `08_full_prediction_page.png`: whole page (for a slow scroll shot)
  - `09_model_accuracy.png`: accuracy tiles
- `speaker_notes.md`: what the student says on each slide. Use it only to understand the intent
  of each scene. Never render it.

## 2. Technical setup

- Create a new Remotion project (latest stable Remotion 4, TypeScript), for example with
  `npx create-video@latest` and the blank template.
- Put `video_data.json` in `src/data/` and import it with TypeScript types (write an interface
  for it). Copy `assets/screenshots/` to `public/screenshots/` and load them with `staticFile()`.
- **One composition per scene**: `Scene01` … `Scene11`, each 1920×1080, 30 fps, with its own
  duration (see the storyboard). The **last frame of each scene is the final, complete
  layout**; nothing may disappear at the end.
- Fonts: `@remotion/google-fonts`, **Barlow Condensed** (700/800, headings and big numbers) and
  **Inter** (400/600, body text).
- Animate only with `useCurrentFrame()`, `interpolate()` (with `extrapolateRight: "clamp"`) and
  `spring()`. Use no CSS transitions and no `Math.random()`.
- Shared components: `<FighterBadge>` (circle with initials in the corner color), `<StatBars>`
  (mirrored red/blue bars), `<ProbabilityBar>` (red/blue split bar that fills from 50/50 to the
  real values), `<CountUp>` (animated number that stops exactly on the real value),
  `<ScreenshotFrame>` (screenshot in a dark browser frame with a gentle zoom that stops),
  `<SceneTitle>`.

### 2a. Presenter (main way to present)

Create a **presenter web page** using `@remotion/player`:

- It shows **one scene at a time, full screen**. When a scene appears it plays once (autoplay,
  `loop={false}`) and stays on its last frame.
- Keyboard:
  - **→**, **Space** or **PageDown**: next scene, played from its start;
  - **←** or **PageUp**: previous scene, shown already finished on its last frame;
  - **R**: replay the current scene;
  - **F**: toggle full screen;
  - **Home**: go to the first scene.
- A small, low-contrast indicator in the bottom-right corner, e.g. `3 / 11`. Nothing else
  overlays the slide: no player controls, no cursor after 2 s of inactivity.
- It works with a presentation clicker (which sends PageDown/PageUp or arrow keys).
- It must run **offline** after installation: fonts and screenshots load locally.
- Add npm scripts: `npm run present` (starts the presenter page and prints the URL) and
  `npm run studio` (Remotion Studio for editing).

### 2b. Backup videos (plan B)

- A script `npm run render:all` that renders each scene to its own file:
  `out/scene-01.mp4` … `out/scene-11.mp4` (1920×1080, 30 fps, H.264, no audio track).
- Also render the **last frame of each scene as a PNG** (`out/scene-01.png` …), so the slides
  can be used as plain images in PowerPoint if video fails.
- Explain in the README how to use them in PowerPoint: one video per slide, "Start:
  Automatically", don't loop. The video stays on its last frame.

## 3. Visual style (match the app)

- Background `#0B0B0D` with a soft red radial glow in the top-left corner. Cards `#17171C` with
  a `#2A2A31` border and 16px radius.
- **Fighter A = red corner `#E0242F`**, **Fighter B = blue corner `#3D8BEF`**. Text `#F2F2F4`,
  secondary text `#A3A3AD`, neutral bars `#8C8C96`.
- Headings: Barlow Condensed, uppercase, slight letter spacing. Big percentages: Barlow Condensed
  800, 160–220 px.
- At least 40 px for any text people must read from the back of a classroom. Keep everything in
  the 90% title-safe area.
- Motion: confident but calm. Elements slide 30–60 px and fade in with `spring` (damping ≈ 200).
  Stagger list items by about 8 frames. Every animation must be **finished at least 1 second
  before the scene's last frame**.
- **Do NOT use**: the official UFC logo, the octagon logo, UFC fonts, fighter photos or any
  copyrighted images. Show fighters as initials in colored circles. The word "UFC" may appear
  only as plain text in the app name.

## 4. Storyboard (11 scenes)

"Duration" is the animation length; after it, the scene holds its last frame until the
presenter advances. On-screen text is final copy; keep it as short as written.

| # | Scene | Duration | On screen (final layout) |
|---|-------|----------|--------------------------|
| 1 | Title | 5 s (150 f) | "UFC AI **FIGHT** PREDICTOR" ("FIGHT" in red) assembles letter by letter. Subtitle: "How can a computer estimate who wins a fight?" |
| 2 | The question | 4 s (120 f) | Red `FighterBadge` slides in from the left and blue from the right, each with "?", and "VS" pops in between. Text: "Who will win?" |
| 3 | Real data | 6 s (180 f) | `CountUp` to `dataset.fights` with the label "real UFC fights" and to `dataset.fighters` with "fighters". Below, the `fights_per_year` bars grow left to right, labeled `first_event` year → `last_event` year |
| 4 | Only the past | 6 s (180 f) | A horizontal timeline of dots. A glowing vertical line marks "This fight". Dots to the left light up ("Used ✓"); dots to the right turn grey with a lock ("The future ✗"). Text: "The app only learns from fights that happened BEFORE" |
| 5 | Learning patterns | 6 s (180 f) | Three cards appear in order: "Learned from" with `learned_from[2]` fights and its years; "Checked on" with `checked_on[2]` and years; "Tested on" with `tested_on[2]` new fights and years. Then the text: "2 methods compared → we kept the one that is accurate AND can explain itself" |
| 6 | Try it | 5 s (150 f) | `ScreenshotFrame` with `02_search_and_select.png`, which cross-fades to `03_fighter_cards.png` and stays on the cards. Text: "Islam Makhachev vs Belal Muhammad" |
| 7 | Compare | 5 s (150 f) | Animated `StatBars` from `matchups[0].tale_of_the_tape` with 5 rows: UFC wins, Knockout wins, Submission wins, Striking accuracy, Takedown defense, showing `a_text` / `b_text`. Fighter names in their corner colors at the top |
| 8 | The prediction | 6 s (180 f) | `ProbabilityBar` starts at 50/50 and moves to `prob_a_pct` / `prob_b_pct`. Big red and blue percentages count up to the real values (one decimal). A pill shows `confidence_label` capitalized ("Strong favorite"). Small text: "Always adds up to 100%" |
| 9 | Why? | 6 s (180 f) | Title "WHY DOES THE AI PREDICT THIS?". The 4 `matchups[0].factors` appear one by one as cards: `plain_headline` + "favors {name}", with a bar of width `share_pct`, in the color of `side`. The blue factor favoring Belal comes last, with the small note "The other side counts too" |
| 10 | Is it any good? | 6 s (180 f) | Big `CountUp` to `results.accuracy_pct`% with the label "correct winners in `results.test_fights` fights it had never seen". Next to it, a grey bar "Coin flip ≈ 50%". Then one line from `confidence_bands` where `label` = "strong favorite": "When it says 'strong favorite', the favorite wins `favorite_won_pct`% of the time" (rounded to a whole number) |
| 11 | Limits + message | 6 s (180 f) | Three icons with short labels: "No injury news", "No bad days", "Chances, not guarantees". Then `central_message` large and centered, and `disclaimer` small at the bottom |

## 5. Number formatting rules

- Show probabilities with one decimal (80.5%, 19.5%) and accuracy as in the JSON (64.8%).
- Format thousands with commas (9,013). Show years only (2005–2021) where full dates would be
  noise.
- If a value in the JSON is `null`, show "n/a". Never fill it in.

## 6. Quality checklist before you finish

1. Every number on screen can be found in `video_data.json`.
2. No audio, no subtitles, no official UFC logos, fighter photos or copyrighted images.
3. Every scene's last frame shows the complete layout and stays still. Nothing loops or fades
   out.
4. In the presenter, →/Space/PageDown and ←/PageUp work, `3 / 11` updates, and full screen works.
5. `npm run render:all` produces `scene-01.mp4` … `scene-11.mp4` and matching PNGs.
6. All text is readable at 1920×1080 from a distance (≥ 40 px) and stays inside the safe area.
7. The last scene shows the disclaimer: educational project, not for betting, not affiliated
   with the UFC.
