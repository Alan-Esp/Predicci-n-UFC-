"""Single source of truth for fighter and matchup features.

Every per-fighter feature is computed from fights strictly before the reference date
(see features/history.py). Matchup features are antisymmetric differences ``d_<name> = A - B``.
Models, explanations and the UI read names, groups, labels and descriptions from here.
"""

from __future__ import annotations

from dataclasses import dataclass

FEATURE_SPEC_VERSION = "1.1.0"


@dataclass(frozen=True)
class FeatureDef:
    name: str
    group: str
    label: str  # short, plain-English label for the UI
    description: str  # exact definition (used in FEATURES.md and explanations)
    higher_is_better: bool | None  # direction for narratives; None = no fixed direction
    in_model: bool = True  # False = display or bookkeeping only


FIGHTER_FEATURES: tuple[FeatureDef, ...] = (
    # Experience
    FeatureDef(
        "n_fights",
        "Experience",
        "UFC fights",
        "Number of previous UFC fights (all results, including draws and no contests).",
        True,
    ),
    FeatureDef(
        "minutes_fought",
        "Experience",
        "Minutes in the cage",
        "Total minutes fought in previous UFC fights.",
        True,
    ),
    FeatureDef(
        "title_fights",
        "Experience",
        "Title fights",
        "Number of previous title or tournament-final bouts.",
        True,
    ),
    # Record / form
    FeatureDef(
        "win_rate",
        "Record",
        "Win rate",
        "Wins / (wins + losses) in previous fights, shrunk toward 50% for small samples.",
        True,
    ),
    FeatureDef(
        "recent_win_rate",
        "Recent form",
        "Recent form",
        "Win rate over the last 3 decided fights, shrunk toward 50% with 1 pseudo-fight.",
        True,
    ),
    FeatureDef(
        "streak",
        "Recent form",
        "Current streak",
        "Consecutive wins (positive) or losses (negative) entering the fight; a draw resets it, "
        "no contests are skipped.",
        True,
    ),
    # Finishing
    FeatureDef(
        "ko_win_rate",
        "Finishing power",
        "Knockout wins per fight",
        "KO/TKO wins / previous fights, shrunk toward the league average.",
        True,
    ),
    FeatureDef(
        "sub_win_rate",
        "Finishing power",
        "Submission wins per fight",
        "Submission wins / previous fights, shrunk toward the league average.",
        True,
    ),
    FeatureDef(
        "ko_loss_rate",
        "Durability",
        "Knockout losses per fight",
        "KO/TKO losses / previous fights, shrunk toward the league average.",
        False,
    ),
    # Striking
    FeatureDef(
        "slpm",
        "Striking output",
        "Significant strikes landed per minute",
        "Significant strikes landed / minutes fought (fights with recorded stats), shrunk.",
        True,
    ),
    FeatureDef(
        "sig_acc",
        "Striking output",
        "Striking accuracy",
        "Significant strikes landed / attempted, shrunk toward the league average.",
        True,
    ),
    FeatureDef(
        "sapm",
        "Striking defense",
        "Significant strikes absorbed per minute",
        "Opponents' significant strikes landed / minutes fought, shrunk.",
        False,
    ),
    FeatureDef(
        "sig_def",
        "Striking defense",
        "Striking defense",
        "1 - opponents' significant strikes landed / attempted, shrunk.",
        True,
    ),
    FeatureDef(
        "kd_per15",
        "Striking output",
        "Knockdowns per 15 minutes",
        "Knockdowns scored per 15 minutes fought, shrunk.",
        True,
    ),
    # Grappling
    FeatureDef(
        "td_per15",
        "Grappling",
        "Takedowns per 15 minutes",
        "Takedowns landed per 15 minutes fought, shrunk.",
        True,
    ),
    FeatureDef(
        "td_acc",
        "Grappling",
        "Takedown accuracy",
        "Takedowns landed / attempted, shrunk toward the league average.",
        True,
    ),
    FeatureDef(
        "td_def",
        "Takedown defense",
        "Takedown defense",
        "1 - opponents' takedowns landed / attempted, shrunk.",
        True,
    ),
    FeatureDef(
        "sub_att_per15",
        "Grappling",
        "Submission attempts per 15 minutes",
        "Submission attempts per 15 minutes fought, shrunk.",
        True,
    ),
    FeatureDef(
        "ctrl_share",
        "Grappling",
        "Control time share",
        "Control time / fight time (fights with recorded control time), shrunk.",
        True,
    ),
    # Pace
    FeatureDef(
        "avg_fight_min",
        "Experience",
        "Average fight duration (min)",
        "Average minutes per previous fight, shrunk toward the league average.",
        None,
    ),
    # Opponent quality
    FeatureDef(
        "elo",
        "Opponent quality",
        "Elo rating",
        "Sequential Elo rating before the fight (start 1500; updated after each event date).",
        True,
    ),
    FeatureDef(
        "opp_elo_mean",
        "Opponent quality",
        "Strength of past opponents",
        "Mean pre-fight Elo of previous opponents, shrunk toward 1500.",
        True,
    ),
    # Physical / age / activity
    FeatureDef(
        "age", "Age", "Age", "Age in years on the fight date (missing if DOB unknown).", None
    ),
    FeatureDef("height_cm", "Physical", "Height (cm)", "Height in cm (static attribute).", True),
    FeatureDef("reach_cm", "Physical", "Reach (cm)", "Reach in cm (static attribute).", True),
    FeatureDef(
        "days_since_last_fight",
        "Activity",
        "Days since last fight",
        "Days since the previous UFC fight (missing for debuts).",
        None,
    ),
    FeatureDef(
        "is_debut", "Experience", "UFC debut", "1 if the fighter has no previous UFC fight.", False
    ),
    FeatureDef(
        "is_southpaw", "Physical", "Southpaw stance", "1 if listed stance is Southpaw.", None
    ),
    FeatureDef("is_switch", "Physical", "Switch stance", "1 if listed stance is Switch.", None),
)

# Attributes read from the fighter's CURRENT ufcstats profile (fighter_tott), not from fight
# history. Their values are static, but whether they are missing is not: fighters with short
# careers often never had reach or DOB recorded, so missingness reveals the future (in training,
# the fighter with missing reach lost 94.8% of fights). Missingness of these attributes must
# never be a model input; a missing value is imputed as a neutral 0 difference instead.
PROFILE_ATTRIBUTES = ("age", "height_cm", "reach_cm", "is_southpaw", "is_switch")

# Features whose missingness is derived from past fights only, so an indicator is legitimate.
# days_since_last_fight is missing exactly when the fighter is debuting.
MISSING_INDICATOR_FEATURES = ("days_since_last_fight",)

# Unshrunk, human-readable career stats shown in the app (NaN when there is no denominator).
DISPLAY_STATS: tuple[str, ...] = (
    "n_fights",
    "wins",
    "losses",
    "draws",
    "no_contests",
    "ko_wins",
    "sub_wins",
    "dec_wins",
    "slpm_raw",
    "sig_acc_raw",
    "sapm_raw",
    "sig_def_raw",
    "td_acc_raw",
    "td_def_raw",
    "td_per15_raw",
    "avg_fight_min_raw",
    "last_fight_date",
)


def model_fighter_features() -> list[str]:
    return [f.name for f in FIGHTER_FEATURES if f.in_model]


def matchup_feature_names() -> list[str]:
    """Antisymmetric model inputs: A-B differences plus A-B missing-indicator differences."""
    diffs = [f"d_{name}" for name in model_fighter_features()]
    missing = [f"d_{name}_missing" for name in MISSING_INDICATOR_FEATURES]
    return diffs + missing


def feature_by_name(name: str) -> FeatureDef:
    for f in FIGHTER_FEATURES:
        if f.name == name:
            return f
    raise KeyError(name)
