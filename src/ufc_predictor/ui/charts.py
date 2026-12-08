"""Plotly figures on one shared dark template. Every number comes from the prediction engine."""

from __future__ import annotations

import plotly.graph_objects as go

from ufc_predictor.explain.narrative import FactorExplanation
from ufc_predictor.predict.predictor import FighterStats
from ufc_predictor.ui import theme as t

PLOTLY_CONFIG = {"displayModeBar": False, "responsive": True}


def _base_layout(height: int, **kw) -> dict:
    return dict(
        height=height,
        margin=dict(l=8, r=8, t=8, b=8),
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        font=dict(family="Inter, Segoe UI, sans-serif", color=t.TEXT_MUTED, size=13),
        hoverlabel=dict(bgcolor=t.CARD, bordercolor=t.BORDER, font=dict(color=t.TEXT, size=13)),
        showlegend=False,
        **kw,
    )


def probability_bar(a: FighterStats, b: FighterStats, pct_a: float, pct_b: float) -> go.Figure:
    """One 100% bar split between the two fighters (2px surface gap between segments)."""
    fig = go.Figure()
    for name, pct, color, base in ((a.name, pct_a, t.RED, 0.0), (b.name, pct_b, t.BLUE, pct_a)):
        fig.add_bar(
            y=[""],
            x=[pct],
            base=[base],
            orientation="h",
            marker=dict(color=color, line=dict(color=t.CARD, width=2), cornerradius=6),
            hovertemplate=f"{name}: {pct:.1f}%<extra></extra>",
        )
    fig.add_vline(x=50, line=dict(color=t.TEXT_FAINT, width=1, dash="dot"))
    fig.update_layout(**_base_layout(70), barmode="overlay", bargap=0.15)
    fig.update_xaxes(range=[0, 100], visible=False, fixedrange=True)
    fig.update_yaxes(visible=False, fixedrange=True)
    return fig


# (label, attribute, formatter). Bars are scaled to the larger of the two values per row.
TAPE_ROWS = [
    ("UFC wins", "wins", lambda v: f"{v:.0f}"),
    ("UFC losses", "losses", lambda v: f"{v:.0f}"),
    ("Knockout wins", "ko_wins", lambda v: f"{v:.0f}"),
    ("Submission wins", "sub_wins", lambda v: f"{v:.0f}"),
    ("Sig. strikes landed / min", "sig_strikes_landed_per_min", lambda v: f"{v:.2f}"),
    ("Striking accuracy", "sig_strike_accuracy", lambda v: f"{v:.0%}"),
    ("Takedown accuracy", "takedown_accuracy", lambda v: f"{v:.0%}"),
    ("Takedown defense", "takedown_defense", lambda v: f"{v:.0%}"),
    ("Avg. fight duration", "avg_fight_minutes", lambda v: f"{int(v)}:{round(v % 1 * 60):02d}"),
]


def factor_chart(factors: list[FactorExplanation], a_name: str, b_name: str) -> go.Figure:
    """Diverging bars of THIS prediction's factors: toward A to the left, toward B to the right."""
    rows = factors[::-1]
    x = [-f.weight * 100 if f.favors == "A" else f.weight * 100 for f in rows]
    colors = [t.RED if f.favors == "A" else t.BLUE for f in rows]
    fig = go.Figure()
    fig.add_bar(
        y=[f.headline for f in rows],
        x=x,
        orientation="h",
        marker=dict(color=colors, cornerradius=4),
        customdata=[[f.favored_name, f.weight * 100] for f in rows],
        hovertemplate="%{y}<br>Favors %{customdata[0]} · %{customdata[1]:.0f}% of shown influence"
        "<extra></extra>",
    )
    lim = max([abs(v) for v in x] + [10]) * 1.15
    fig.add_vline(x=0, line=dict(color=t.TEXT_FAINT, width=1))
    fig.update_layout(**_base_layout(max(150, 58 * len(rows) + 40)), bargap=0.45)
    fig.update_xaxes(
        range=[-lim, lim],
        fixedrange=True,
        showgrid=False,
        zeroline=False,
        tickvals=[-lim * 0.6, lim * 0.6],
        ticktext=[f"◀ {a_name.split()[-1]}", f"{b_name.split()[-1]} ▶"],
        tickfont=dict(color=t.TEXT_MUTED, size=12),
    )
    fig.update_yaxes(fixedrange=True, tickfont=dict(color=t.TEXT, size=13), automargin=True)
    return fig


def global_importance_chart(groups: list[str], shares: list[float]) -> go.Figure:
    """Single series (no legend): share of the model's total weight per factor group."""
    fig = go.Figure()
    fig.add_bar(
        y=groups[::-1],
        x=[s * 100 for s in shares[::-1]],
        orientation="h",
        marker=dict(color=t.NEUTRAL, cornerradius=4),
        text=[f"{s:.0%}" if s >= 0.01 else f"{s:.1%}" for s in shares[::-1]],
        textposition="outside",
        textfont=dict(color=t.TEXT_MUTED),
        hovertemplate="%{y}: %{x:.0f}% of the model's total weight<extra></extra>",
        cliponaxis=False,
    )
    fig.update_layout(**_base_layout(36 * len(groups) + 30), bargap=0.4)
    fig.update_xaxes(visible=False, fixedrange=True, range=[0, max(shares) * 118])
    fig.update_yaxes(fixedrange=True, tickfont=dict(color=t.TEXT, size=13), automargin=True)
    return fig


def reliability_chart(bands: list[dict]) -> go.Figure:
    """Per confidence band: what the model said vs how often its favorite actually won."""
    names = [
        f"{b['label']}<br><span style='font-size:11px'>{b['fights']} fights</span>" for b in bands
    ]
    fig = go.Figure()
    fig.add_bar(
        x=names,
        y=[b["mean_predicted"] * 100 for b in bands],
        name="Model said",
        marker=dict(color=t.NEUTRAL, cornerradius=4),
        hovertemplate="%{x}<br>Model said: %{y:.0f}%<extra></extra>",
    )
    fig.add_bar(
        x=names,
        y=[b["favorite_won"] * 100 for b in bands],
        name="Favorite actually won",
        marker=dict(color=t.RED, cornerradius=4),
        hovertemplate="%{x}<br>Favorite actually won: %{y:.0f}%<extra></extra>",
    )
    layout = _base_layout(300)
    layout.update(
        showlegend=True,
        barmode="group",
        bargap=0.35,
        bargroupgap=0.08,
        legend=dict(orientation="h", y=1.12, x=0, font=dict(color=t.TEXT)),
    )
    fig.update_layout(**layout)
    fig.update_yaxes(range=[0, 100], ticksuffix="%", gridcolor=t.GRID, fixedrange=True)
    fig.update_xaxes(fixedrange=True, tickfont=dict(color=t.TEXT))
    return fig
