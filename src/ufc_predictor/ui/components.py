"""HTML building blocks. All dynamic text is escaped before it is placed in markup."""

from __future__ import annotations

from html import escape

import streamlit as st

from ufc_predictor.explain.narrative import FactorExplanation
from ufc_predictor.predict.predictor import FighterStats, PredictionResult
from ufc_predictor.ui import theme as t
from ufc_predictor.ui.charts import TAPE_ROWS

CENTRAL_MESSAGE = (
    "Machine Learning learns from historical data, identifies patterns, and uses those patterns "
    "to estimate the probability of future outcomes."
)


def html(markup: str) -> None:
    st.markdown(markup, unsafe_allow_html=True)


def section(title: str, note: str | None = None) -> None:
    html(f'<div class="section-title">{escape(title)}</div>')
    if note:
        html(f'<div class="section-note">{escape(note)}</div>')


def header(data_as_of: str, n_fights: int, n_fighters: int, synthetic: bool) -> None:
    if synthetic:
        html(
            '<div class="demo-banner">DEMONSTRATION DATA — not real UFC records. '
            "All names and statistics on this page are synthetic.</div>"
        )
        source_badge = '<span class="badge">Synthetic demo data</span>'
    else:
        source_badge = '<span class="badge badge-live">Real historical data</span>'
    html(
        f"""
<div class="hero">
  <div>
    <div class="hero-kicker">Machine learning · sports analytics</div>
    <div class="hero-title">UFC AI <span>Fight</span> Predictor</div>
    <div class="hero-sub">{escape(CENTRAL_MESSAGE)}</div>
  </div>
  <div class="badges">
    {source_badge}
    <span class="badge">Data as of <b>{escape(data_as_of)}</b></span>
    <span class="badge"><b>{n_fights:,}</b> fights · <b>{n_fighters:,}</b> fighters</span>
  </div>
</div>"""
    )


def _fmt_cm(v: float | None) -> str:
    return "—" if v is None else f"{v:.0f} cm"


def fighter_card(f: FighterStats, corner: str) -> None:
    side = "a" if corner == "A" else "b"
    label = "Red corner · Fighter A" if corner == "A" else "Blue corner · Fighter B"
    nick = f"“{escape(f.nickname)}”" if f.nickname else "&nbsp;"
    age = "—" if f.age is None else f"{f.age:.0f}"
    meta = [
        ("Division", f.weight_class.replace("Women's ", "W. ")),
        ("Age", age),
        ("Stance", f.stance or "—"),
        ("Height", _fmt_cm(f.height_cm)),
        ("Reach", _fmt_cm(f.reach_cm)),
        ("Last fight", f.last_fight_date or "—"),
    ]
    cells = "".join(f"<div><span>{escape(k)}</span><b>{escape(v)}</b></div>" for k, v in meta)
    nc = f" · {f.no_contests} NC" if f.no_contests else ""
    html(
        f"""
<div class="fcard {side}">
  <div class="corner">{label}</div>
  <div class="fname">{escape(f.name)}</div>
  <div class="fnick">{nick}</div>
  <div class="frecord">{f.wins}-{f.losses}-{f.draws}<small>UFC record{escape(nc)}</small></div>
  <div class="fmeta">{cells}</div>
</div>"""
    )


def vs_marker() -> None:
    html('<div class="vs">VS</div>')


def result_header(r: PredictionResult) -> None:
    a, b = r.fighter_a, r.fighter_b
    if r.favorite == "even":
        fav = "Even matchup"
    else:
        fav = escape(a.name if r.favorite == "A" else b.name)
    html(
        f"""
<div class="probs">
  <div><div class="prob a">{r.pct_a:.1f}%</div><div class="prob-name">{escape(a.name)}</div></div>
  <div class="fav"><div class="fav-label">Model favorite</div><div class="fav-name">{fav}</div>
    <div class="pill">{escape(r.confidence.capitalize())}</div></div>
  <div><div class="prob b">{r.pct_b:.1f}%</div><div class="prob-name b">{escape(b.name)}</div></div>
</div>"""
    )


def result_footer(r: PredictionResult) -> None:
    if r.confidence_evidence:
        html(
            f'<div class="evidence">How reliable is this level of confidence? '
            f"{escape(r.confidence_evidence)}</div>"
        )
    for w in r.warnings:
        html(f'<div class="note">⚠ {escape(w)}</div>')


def factor_cards(factors: list[FactorExplanation]) -> None:
    for f in factors:
        side = "a" if f.favors == "A" else "b"
        color = t.RED if side == "a" else t.BLUE
        ev = "".join(f'<div class="factor-ev">{escape(e)}</div>' for e in f.evidence)
        html(
            f"""
<div class="factor">
  <div class="factor-head"><span class="factor-title">{escape(f.headline)}</span>
    <span class="factor-tag {side}">Favors {escape(f.favored_name)}</span></div>
  {ev}
  <div class="factor-bar"><div style="width:{f.weight * 100:.0f}%;background:{color}"></div></div>
</div>"""
        )


def tiles(items: list[tuple[str, str, str]]) -> None:
    cells = "".join(
        f'<div class="tile"><span>{escape(k)}</span><b>{escape(v)}</b>'
        f"<small>{escape(s)}</small></div>"
        for k, v, s in items
    )
    html(f'<div class="tiles">{cells}</div>')


def footer() -> None:
    html(
        '<div class="foot">Educational demonstration — not a betting system. Probabilities are '
        "estimates, not guaranteed outcomes.<br>Fight statistics: ufcstats.com via the open "
        "Greco1899/scrape_ufc_stats dataset. Not affiliated with or endorsed by the UFC.</div>"
    )


def tale_of_the_tape(a: FighterStats, b: FighterStats) -> None:
    """Responsive mirrored bars (HTML/CSS): real values as text, bars scaled per row."""
    rows = []
    for label, attr, fmt in TAPE_ROWS:
        va, vb = getattr(a, attr), getattr(b, attr)
        top = max(v for v in (va, vb, 1e-9) if v is not None)
        wa, wb = (0 if va is None else 100 * va / top), (0 if vb is None else 100 * vb / top)
        ta, tb = ("n/a" if va is None else fmt(va)), ("n/a" if vb is None else fmt(vb))
        rows.append(
            f'<div class="tape-row"><div class="tape-va">{escape(ta)}</div>'
            f'<div class="tape-bar a"><div style="width:{wa:.1f}%"></div></div>'
            f'<div class="tape-label">{escape(label)}</div>'
            f'<div class="tape-bar b"><div style="width:{wb:.1f}%"></div></div>'
            f'<div class="tape-vb">{escape(tb)}</div></div>'
        )
    html(
        f'<div class="tape"><div class="tape-head"><span class="a">{escape(a.name)}</span>'
        f'<span class="b">{escape(b.name)}</span></div>{"".join(rows)}</div>'
    )
