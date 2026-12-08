# Remotion slide-animation kit

Everything needed to build an **animated, manually advanced slide presentation** (11 scenes, no
voice) explaining how the app predicts a fight, using real numbers from this project.

| File | What it is |
|------|------------|
| `REMOTION_PROMPT.md` | The instructions for Claude Code: slide mode, presenter with keyboard control, backup MP4/PNG per scene, style, 11-scene storyboard, rules |
| `video_data.json` | Every number the slides may show, exported from the real model and data |
| `speaker_notes.md` | What you say on each slide (not shown on screen) |
| `assets/screenshots/` | Real screenshots of the app at 2× resolution (Makhachev vs Belal) |

## How to use it

1. Create an empty folder for the presentation project, for example `ufc-slides/`.
2. Copy this whole `remotion_kit` folder into it.
3. Open Claude Code in `ufc-slides/` and say: *"Read `remotion_kit/REMOTION_PROMPT.md` and follow
   it. Ask me any questions before you start."*
4. To present, run `npm run present`, open the URL, press **F** for full screen, and use **→ /
   Space** to advance and **←** to go back.
5. Plan B: run `npm run render:all` and put `out/scene-XX.mp4` (or the PNGs) into PowerPoint, one
   per slide.

## Refresh the numbers

If the model is retrained or the data snapshot changes, run this in the project, then copy the
new `video_data.json` into the presentation project:

```
.venv\Scripts\python scripts\export_video_data.py
```

`speaker_notes.md` quotes the current numbers (9,013 fights, 80.5%, 64.8%, 84%…). Update it if
the JSON changes.
