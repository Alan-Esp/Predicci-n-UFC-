"""Plain-English explanations built only from the attribution and the fighters' actual values.

Rules (CLAUDE.md, explainability):
- Every sentence states a real difference between the two fighters, with the values the model
  used, and the direction comes from the model's own contribution for that factor.
- Wording describes associations ("the model's estimate leans toward ..."), never causes or
  certainty. ``BANNED_PHRASES`` is enforced by tests.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

from ufc_predictor.explain.attribution import Attribution, FeatureContribution, GroupContribution

BANNED_PHRASES = (
    "because",
    "caused",
    "causes",
    "guarantee",
    "will win",
    "certain",
    "definitely",
    "proves",
    "sure to",
)

DISCLAIMER = (
    "These are statistical associations learned from past UFC fights, not proof of cause. "
    "Probabilities are estimates, not guaranteed outcomes."
)

# Factors smaller than this (log-odds) are not presented as influential.
MIN_GROUP_CONTRIBUTION = 0.03
# Individual features below this are not quoted as evidence (negligible influence).
MIN_EVIDENCE_CONTRIBUTION = 0.01
MAX_FACTORS = 4

# How to describe "the favored fighter's value is higher / lower" for each feature.
COMPARATIVE = {
    "n_fights": ("More UFC fights", "Fewer UFC fights"),
    "minutes_fought": ("More time in the cage", "Less time in the cage"),
    "title_fights": ("More title-fight experience", "Less title-fight experience"),
    "win_rate": ("Higher win rate", "Lower win rate"),
    "recent_win_rate": ("Better recent form", "Weaker recent form"),
    "streak": ("Stronger current streak", "Weaker current streak"),
    "ko_win_rate": ("More knockout wins per fight", "Fewer knockout wins per fight"),
    "sub_win_rate": ("More submission wins per fight", "Fewer submission wins per fight"),
    "ko_loss_rate": ("More knockout losses per fight", "Fewer knockout losses per fight"),
    "slpm": ("Higher striking output", "Lower striking output"),
    "sig_acc": ("Higher striking accuracy", "Lower striking accuracy"),
    "sapm": ("Absorbs more strikes per minute", "Absorbs fewer strikes per minute"),
    "sig_def": ("Better striking defense", "Weaker striking defense"),
    "kd_per15": ("More knockdowns per 15 minutes", "Fewer knockdowns per 15 minutes"),
    "td_per15": ("More takedowns per 15 minutes", "Fewer takedowns per 15 minutes"),
    "td_acc": ("Higher takedown accuracy", "Lower takedown accuracy"),
    "td_def": ("Higher takedown defense", "Lower takedown defense"),
    "sub_att_per15": ("More submission attempts", "Fewer submission attempts"),
    "ctrl_share": ("More control time", "Less control time"),
    "avg_fight_min": ("Longer average fights", "Shorter average fights"),
    "elo": ("Higher Elo rating", "Lower Elo rating"),
    "opp_elo_mean": ("Faced stronger opponents", "Faced weaker opponents"),
    "age": ("Older", "Younger"),
    "height_cm": ("Taller", "Shorter"),
    "reach_cm": ("Longer reach", "Shorter reach"),
    "days_since_last_fight": ("Longer layoff", "More recently active"),
    "is_debut": ("Making UFC debut", "Has UFC experience"),
    "is_southpaw": ("Southpaw stance", "Not southpaw"),
    "is_switch": ("Switch stance", "Not switch stance"),
}

_PERCENT = {
    "win_rate",
    "recent_win_rate",
    "sig_acc",
    "sig_def",
    "td_acc",
    "td_def",
    "ctrl_share",
    "ko_win_rate",
    "sub_win_rate",
    "ko_loss_rate",
}


def format_value(feature: str, value: float | None) -> str:
    """Human-readable value of a model feature."""
    if value is None or (isinstance(value, float) and math.isnan(value)):
        return "not recorded" if feature in {"age", "height_cm", "reach_cm"} else "n/a"
    if feature in _PERCENT:
        return f"{value:.0%}"
    if feature in {"slpm", "sapm"}:
        return f"{value:.2f} per min"
    if feature in {"kd_per15", "td_per15", "sub_att_per15"}:
        return f"{value:.2f} per 15 min"
    if feature in {"minutes_fought", "avg_fight_min"}:
        return f"{value:.1f} min"
    if feature in {"elo", "opp_elo_mean"}:
        return f"{value:.0f}"
    if feature == "age":
        return f"{value:.1f} years"
    if feature in {"height_cm", "reach_cm"}:
        return f"{value:.0f} cm"
    if feature == "days_since_last_fight":
        return f"{value:.0f} days"
    if feature == "streak":
        n = int(value)
        return (
            f"{n}-fight win streak" if n > 0 else (f"{-n}-fight losing streak" if n < 0 else "none")
        )
    if feature in {"is_debut", "is_southpaw", "is_switch"}:
        return "yes" if value >= 0.5 else "no"
    return f"{value:.0f}"


def confidence_label(p_favorite: float) -> str:
    """Bands used in the model report (test-period reliability is reported per band)."""
    if p_favorite < 0.55:
        return "close to a coin flip"
    if p_favorite < 0.65:
        return "slight edge"
    if p_favorite < 0.75:
        return "clear edge"
    return "strong favorite"


@dataclass(frozen=True)
class FactorExplanation:
    group: str
    favors: str  # "A" or "B"
    favored_name: str
    contribution: float  # log-odds toward A
    weight: float  # share of |contribution| among the shown factors (0-1)
    headline: str  # e.g. "Better striking defense"
    evidence: tuple[str, ...]  # e.g. ("Striking defense: Smith 61% vs Jones 54%",)


def _evidence(fc: FeatureContribution, a_name: str, b_name: str) -> str:
    return (
        f"{fc.label}: {a_name} {format_value(fc.feature, fc.a_value)} vs "
        f"{b_name} {format_value(fc.feature, fc.b_value)}"
    )


def _supporting(group: GroupContribution) -> list[FeatureContribution]:
    """Features pushing in the same direction as their group, with a real A/B difference."""
    out = []
    for fc in group.features:
        # Approximate (neutralize) attributions have no per-feature contributions, so no
        # feature is quoted as evidence for them rather than guessing a direction.
        same_direction = (
            fc.contribution * group.contribution > 0
            and abs(fc.contribution) >= MIN_EVIDENCE_CONTRIBUTION
        )
        differ = fc.a_value is not None and fc.b_value is not None and fc.a_value != fc.b_value
        if same_direction and differ:
            out.append(fc)
    return out


def _headline(group: GroupContribution, top: FeatureContribution | None) -> str:
    if top is None:
        return f"{group.group} profile"
    higher, lower = COMPARATIVE[top.feature]
    favored_value = top.a_value if group.favors == "A" else top.b_value
    other_value = top.b_value if group.favors == "A" else top.a_value
    return higher if favored_value > other_value else lower


def build_factors(attribution: Attribution, a_name: str, b_name: str) -> list[FactorExplanation]:
    """The most influential factor groups of THIS prediction, in plain language."""
    shown = [g for g in attribution.groups if abs(g.contribution) >= MIN_GROUP_CONTRIBUTION]
    shown = shown[:MAX_FACTORS]
    total = sum(abs(g.contribution) for g in shown) or 1.0
    factors = []
    for g in shown:
        support = _supporting(g)
        top = support[0] if support else None
        factors.append(
            FactorExplanation(
                group=g.group,
                favors=g.favors,
                favored_name=a_name if g.favors == "A" else b_name,
                contribution=g.contribution,
                weight=abs(g.contribution) / total,
                headline=_headline(g, top),
                evidence=tuple(_evidence(fc, a_name, b_name) for fc in support[:2]),
            )
        )
    return factors


def _lower_first(text: str) -> str:
    """'Higher Elo rating' -> 'higher Elo rating' (keeps proper nouns like Elo and UFC)."""
    return text[:1].lower() + text[1:]


def build_summary(a_name: str, b_name: str, p_a: float, factors: list[FactorExplanation]) -> str:
    """Short explanation of why the model leans toward one fighter."""
    fav, p_fav = (a_name, p_a) if p_a >= 0.5 else (b_name, 1 - p_a)
    band = confidence_label(p_fav)
    if abs(p_a - 0.5) < 1e-9:
        lead = f"The model sees {a_name} vs {b_name} as an even matchup (50% each)."
    else:
        lead = f"The model gives {fav} an estimated {p_fav:.0%} chance of winning ({band})."
    toward_fav = [f for f in factors if f.favored_name == fav]
    against = [f for f in factors if f.favored_name != fav]
    parts = [lead]
    if toward_fav:
        names = ", ".join(_lower_first(f.headline) for f in toward_fav[:3])
        parts.append(f"The estimate leans toward {fav} mainly on: {names}.")
    if against:
        other = against[0].favored_name
        parts.append(f"Partly offsetting this, {_lower_first(against[0].headline)} favors {other}.")
    if not factors:
        parts.append("No single factor stands out; the fighters' statistics are similar.")
    return " ".join(parts)
