"""Visual identity: dark sports-analytics theme with red/white accents.

Original design. No official UFC logos, wordmarks, fonts or imagery are used. Fighter A is the
red corner, fighter B the blue corner (a convention shared by all combat sports). The pair was
validated with the dataviz palette checker on the dark chart surface (CVD dE 28, contrast >= 3:1).
"""

from __future__ import annotations

import streamlit as st

BG = "#0B0B0D"
SURFACE = "#141418"
CARD = "#17171C"
BORDER = "#2A2A31"
TEXT = "#F2F2F4"
TEXT_MUTED = "#A3A3AD"
TEXT_FAINT = "#6E6E78"
RED = "#E0242F"  # fighter A / brand accent
BLUE = "#3D8BEF"  # fighter B
NEUTRAL = "#8C8C96"  # single-series and neutral marks
GRID = "#24242A"
WARN = "#F2A93B"

# Web fonts are a progressive enhancement; the system stack keeps the app correct offline.
FONT_BODY = "'Inter', 'Segoe UI', system-ui, -apple-system, sans-serif"
FONT_DISPLAY = "'Barlow Condensed', 'Arial Narrow', 'Segoe UI', sans-serif"

CSS = f"""
<style>
@import url('https://fonts.googleapis.com/css2?family=Barlow+Condensed:wght@500;600;700;800&family=Inter:wght@400;500;600;700&display=swap');

:root {{
  --bg: {BG}; --surface: {SURFACE}; --card: {CARD}; --border: {BORDER};
  --text: {TEXT}; --muted: {TEXT_MUTED}; --faint: {TEXT_FAINT};
  --red: {RED}; --blue: {BLUE}; --warn: {WARN};
}}
html, body, [class*="st-"], .stMarkdown, button, input {{ font-family: {FONT_BODY}; }}
.stApp {{
  background:
    radial-gradient(1200px 500px at 15% -10%, rgba(224,36,47,0.16), transparent 60%),
    radial-gradient(900px 420px at 100% 0%, rgba(61,139,239,0.08), transparent 60%),
    var(--bg);
}}
#MainMenu, footer, [data-testid="stDecoration"] {{ visibility: hidden; height: 0; }}
.block-container {{ padding-top: 1.6rem; padding-bottom: 3rem; max-width: 1240px; }}

/* Hero */
.hero {{ display: flex; flex-wrap: wrap; align-items: flex-end; justify-content: space-between;
  gap: 1rem; padding: 0.4rem 0 1.2rem; border-bottom: 1px solid var(--border); margin-bottom: 1.2rem; }}
.hero-kicker {{ color: var(--red); font-family: {FONT_DISPLAY}; font-weight: 700; letter-spacing: .22em;
  font-size: .85rem; text-transform: uppercase; }}
.hero-title {{ font-family: {FONT_DISPLAY}; font-weight: 800; font-size: clamp(2.2rem, 5vw, 3.6rem);
  line-height: .95; letter-spacing: .01em; color: var(--text); text-transform: uppercase; margin: .2rem 0 .5rem; }}
.hero-title span {{ color: var(--red); }}
.hero-sub {{ color: var(--muted); max-width: 640px; font-size: 1rem; line-height: 1.5; }}
.badges {{ display: flex; flex-wrap: wrap; gap: .5rem; }}
.badge {{ border: 1px solid var(--border); background: rgba(255,255,255,0.03); color: var(--muted);
  border-radius: 999px; padding: .32rem .8rem; font-size: .78rem; white-space: nowrap; }}
.badge b {{ color: var(--text); font-weight: 600; }}
.badge-live {{ border-color: rgba(46,204,113,.45); color: #BDF0CF; }}
.badge-live::before {{ content: "●"; color: #2ECC71; margin-right: .4rem; }}
.demo-banner {{ background: #3A1D00; border: 1px solid {WARN}; color: #FFE2B8; padding: .8rem 1rem;
  border-radius: 10px; font-weight: 600; margin-bottom: 1rem; }}

/* Section headings */
.section-title {{ font-family: {FONT_DISPLAY}; font-weight: 700; letter-spacing: .14em; font-size: 1.05rem;
  text-transform: uppercase; color: var(--text); margin: 1.6rem 0 .7rem; display: flex; align-items: center; gap: .6rem; }}
.section-title::before {{ content: ""; width: 4px; height: 1.05rem; background: var(--red); border-radius: 2px; }}
.section-note {{ color: var(--faint); font-size: .85rem; margin: -.4rem 0 .8rem; }}

/* Fighter cards */
.fcard {{ background: linear-gradient(180deg, rgba(255,255,255,0.035), rgba(255,255,255,0.01));
  border: 1px solid var(--border); border-radius: 16px; padding: 1.1rem 1.2rem; height: 100%;
  position: relative; overflow: hidden; }}
.fcard::before {{ content: ""; position: absolute; inset: 0 auto 0 0; width: 4px; }}
.fcard.a::before {{ background: var(--red); }}
.fcard.b::before {{ background: var(--blue); }}
.corner {{ font-size: .72rem; letter-spacing: .2em; text-transform: uppercase; font-weight: 700; }}
.fcard.a .corner {{ color: var(--red); }}
.fcard.b .corner {{ color: var(--blue); }}
.fname {{ font-family: {FONT_DISPLAY}; font-weight: 800; font-size: 2rem; line-height: 1.02;
  text-transform: uppercase; color: var(--text); margin: .25rem 0 .1rem; word-break: break-word; }}
.fnick {{ color: var(--muted); font-style: italic; font-size: .9rem; min-height: 1.2rem; }}
.frecord {{ font-family: {FONT_DISPLAY}; font-weight: 700; font-size: 1.6rem; color: var(--text); margin-top: .6rem; }}
.frecord small {{ font-family: {FONT_BODY}; font-size: .72rem; color: var(--faint); font-weight: 500;
  letter-spacing: .08em; text-transform: uppercase; margin-left: .35rem; }}
.fmeta {{ display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: .55rem; margin-top: .9rem; }}
.fmeta div {{ background: rgba(255,255,255,0.03); border: 1px solid var(--border); border-radius: 10px; padding: .45rem .55rem; }}
.fmeta span {{ display: block; color: var(--faint); font-size: .66rem; letter-spacing: .1em; text-transform: uppercase; }}
.fmeta b {{ color: var(--text); font-size: .92rem; font-weight: 600; }}
.vs {{ display: flex; align-items: center; justify-content: center; height: 100%; min-height: 80px;
  font-family: {FONT_DISPLAY}; font-weight: 800; font-size: 2rem; color: var(--faint); }}

/* Prediction */
.result {{ background: var(--card); border: 1px solid var(--border); border-radius: 18px; padding: 1.4rem 1.5rem 1rem; }}
.probs {{ display: grid; grid-template-columns: 1fr auto 1fr; align-items: end; gap: 1rem; }}
.prob {{ font-family: {FONT_DISPLAY}; font-weight: 800; font-size: clamp(2.8rem, 8vw, 4.6rem); line-height: .9; }}
.prob.a {{ color: var(--red); }}
.prob.b {{ color: var(--blue); text-align: right; }}
.prob-name {{ color: var(--muted); font-size: .9rem; margin-top: .35rem; font-weight: 600; }}
.prob-name.b {{ text-align: right; }}
.fav {{ text-align: center; padding-bottom: .4rem; }}
.fav-label {{ font-size: .68rem; color: var(--faint); letter-spacing: .16em; text-transform: uppercase; }}
.fav-name {{ font-family: {FONT_DISPLAY}; font-weight: 700; font-size: 1.25rem; color: var(--text); text-transform: uppercase; }}
.pill {{ display: inline-block; margin-top: .3rem; padding: .2rem .7rem; border-radius: 999px; font-size: .78rem;
  font-weight: 600; background: rgba(255,255,255,0.06); color: var(--text); border: 1px solid var(--border); }}
.evidence {{ color: var(--muted); font-size: .86rem; margin-top: .4rem; }}

/* Explainability */
.why {{ background: var(--card); border: 1px solid var(--border); border-radius: 18px; padding: 1.3rem 1.4rem; }}
.why-summary {{ font-size: 1.08rem; line-height: 1.6; color: var(--text); }}
.factor {{ background: rgba(255,255,255,0.025); border: 1px solid var(--border); border-radius: 12px;
  padding: .8rem .9rem; margin-bottom: .6rem; }}
.factor-head {{ display: flex; justify-content: space-between; gap: .6rem; align-items: baseline; flex-wrap: wrap; }}
.factor-title {{ font-weight: 700; color: var(--text); }}
.factor-tag {{ font-size: .75rem; font-weight: 700; letter-spacing: .06em; padding: .12rem .55rem; border-radius: 999px; }}
.factor-tag.a {{ background: rgba(224,36,47,0.15); color: #FF8A91; border: 1px solid rgba(224,36,47,.45); }}
.factor-tag.b {{ background: rgba(61,139,239,0.15); color: #A9CBFA; border: 1px solid rgba(61,139,239,.45); }}
.factor-ev {{ color: var(--muted); font-size: .86rem; margin-top: .3rem; }}
.factor-bar {{ height: 6px; border-radius: 3px; background: rgba(255,255,255,0.06); margin-top: .55rem; overflow: hidden; }}
.factor-bar > div {{ height: 100%; border-radius: 3px; }}
.disclaimer {{ color: var(--faint); font-size: .82rem; margin-top: .8rem; border-top: 1px solid var(--border); padding-top: .7rem; }}
.note {{ background: rgba(242,169,59,0.08); border: 1px solid rgba(242,169,59,0.35); color: #F6D7A6;
  border-radius: 10px; padding: .55rem .8rem; font-size: .86rem; margin-top: .5rem; }}

/* Stat tiles and steps */
.tiles {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(170px, 1fr)); gap: .8rem; }}
.tile {{ background: var(--card); border: 1px solid var(--border); border-radius: 14px; padding: .9rem 1rem; }}
.tile span {{ color: var(--faint); font-size: .72rem; letter-spacing: .12em; text-transform: uppercase; }}
.tile b {{ display: block; font-family: {FONT_DISPLAY}; font-weight: 800; font-size: 2rem; color: var(--text); }}
.tile small {{ color: var(--muted); }}
.steps {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(200px, 1fr)); gap: .8rem; }}
.step {{ background: var(--card); border: 1px solid var(--border); border-radius: 14px; padding: 1rem; }}
.step i {{ font-style: normal; font-family: {FONT_DISPLAY}; color: var(--red); font-weight: 800; font-size: 1.6rem; }}
.step b {{ display: block; color: var(--text); margin: .2rem 0 .3rem; }}
.step p {{ color: var(--muted); font-size: .88rem; margin: 0; line-height: 1.45; }}
.message {{ font-family: {FONT_DISPLAY}; font-weight: 600; font-size: clamp(1.3rem, 3vw, 1.8rem); line-height: 1.25;
  color: var(--text); border-left: 4px solid var(--red); padding: .3rem 0 .3rem 1rem; margin: .4rem 0 1.2rem; }}
.foot {{ color: var(--faint); font-size: .8rem; text-align: center; margin-top: 2.5rem; padding-top: 1rem;
  border-top: 1px solid var(--border); }}

/* Widgets */
div.stButton > button[kind="primary"] {{ background: var(--red); border: 0; font-family: {FONT_DISPLAY};
  font-weight: 700; letter-spacing: .14em; text-transform: uppercase; font-size: 1.1rem; padding: .7rem 1rem;
  box-shadow: 0 10px 30px rgba(224,36,47,0.25); }}
div.stButton > button[kind="primary"]:hover {{ background: #F0303B; }}
[data-testid="stSelectbox"] label p {{ color: var(--muted); font-size: .8rem; letter-spacing: .08em; text-transform: uppercase; }}
.stTabs [data-baseweb="tab-list"] {{ gap: .4rem; }}
.stTabs [data-baseweb="tab"] {{ font-family: {FONT_DISPLAY}; font-weight: 700; letter-spacing: .1em;
  text-transform: uppercase; font-size: 1rem; }}

/* Tale of the tape */
.tape {{ background: var(--card); border: 1px solid var(--border); border-radius: 16px; padding: .9rem 1.1rem; margin-bottom: 1.2rem; }}
.tape-head {{ display: flex; justify-content: space-between; font-family: {FONT_DISPLAY}; font-weight: 700;
  text-transform: uppercase; letter-spacing: .06em; font-size: 1.05rem; margin-bottom: .4rem; }}
.tape-head .a {{ color: var(--red); }}
.tape-head .b {{ color: var(--blue); text-align: right; }}
.tape-row {{ display: grid; grid-template-columns: 58px 1fr 190px 1fr 58px; align-items: center;
  gap: .6rem; padding: .38rem 0; border-top: 1px solid rgba(255,255,255,0.04); }}
.tape-va, .tape-vb {{ color: var(--text); font-weight: 600; white-space: nowrap; font-variant-numeric: tabular-nums; font-size: .95rem; }}
.tape-va {{ text-align: right; }}
.tape-label {{ text-align: center; color: var(--muted); font-size: .82rem; letter-spacing: .03em; }}
.tape-bar {{ height: 12px; display: flex; }}
.tape-bar.a {{ justify-content: flex-end; }}
.tape-bar > div {{ height: 100%; border-radius: 4px; }}
.tape-bar.a > div {{ background: var(--red); }}
.tape-bar.b > div {{ background: var(--blue); }}

@media (max-width: 640px) {{
  .tape-row {{ grid-template-columns: 52px 1fr 1fr 52px; grid-template-areas: "label label label label" "va ba bb vb";
    row-gap: .25rem; }}
  .tape-label {{ grid-area: label; }}
  .tape-va {{ grid-area: va; }} .tape-vb {{ grid-area: vb; }}
  .tape-bar.a {{ grid-area: ba; }} .tape-bar.b {{ grid-area: bb; }}
  .probs {{ grid-template-columns: 1fr 1fr; }}
  .fav {{ grid-column: 1 / -1; order: 3; }}
  .fmeta {{ grid-template-columns: repeat(2, minmax(0, 1fr)); }}
  .fname {{ font-size: 1.6rem; }}
}}
</style>
"""


def inject_css() -> None:
    st.markdown(CSS, unsafe_allow_html=True)
