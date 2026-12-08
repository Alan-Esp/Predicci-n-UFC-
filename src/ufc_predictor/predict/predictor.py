"""Public prediction API used by the app.

``FightPredictor.predict(fighter_a, fighter_b)`` returns a ``PredictionResult`` with both win
probabilities (summing to exactly 100%), the fighters' statistics, data-quality warnings, the
most influential factors of THIS prediction and a plain-English explanation.

Fighter features come from ``artifacts/fighter_snapshot.parquet``, produced by the same
``compute_fighter_features`` used for training, evaluated the day after the last event in the
data snapshot (a hypothetical next fight).
"""

from __future__ import annotations

import difflib
import json
import math
import re
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any

import pandas as pd

from ufc_predictor.data.identity import normalize_name
from ufc_predictor.data.io import read_meta, read_table
from ufc_predictor.explain.attribution import explain_prediction, global_importance
from ufc_predictor.explain.narrative import (
    DISCLAIMER,
    FactorExplanation,
    build_factors,
    build_summary,
    confidence_label,
)
from ufc_predictor.features.feature_spec import FIGHTER_FEATURES
from ufc_predictor.features.matchup import add_difference_features
from ufc_predictor.models.bundle import FightOutcomeModel, load_model
from ufc_predictor.paths import ARTIFACTS_DIR

LIMITED_HISTORY_FIGHTS = 3  # fewer previous UFC fights than this -> limited-history warning
LONG_LAYOFF_DAYS = 730  # more than ~2 years since the last UFC fight


class ArtifactsMissingError(FileNotFoundError):
    """The offline pipeline has not produced the files the app needs (never faked)."""


class PredictionError(ValueError):
    """Invalid prediction request (shown to the user as a friendly message)."""


class UnknownFighterError(PredictionError):
    pass


class SameFighterError(PredictionError):
    pass


class IncompatibleMatchupError(PredictionError):
    pass


@dataclass(frozen=True)
class FighterStats:
    """UFC statistics in the data snapshot (unsmoothed career values)."""

    fighter_id: str
    name: str
    nickname: str | None
    weight_class: str
    gender: str
    ufc_fights: int
    wins: int
    losses: int
    draws: int
    no_contests: int
    ko_wins: int
    sub_wins: int
    dec_wins: int
    sig_strikes_landed_per_min: float | None
    sig_strike_accuracy: float | None
    sig_strikes_absorbed_per_min: float | None
    sig_strike_defense: float | None
    takedown_accuracy: float | None
    takedown_defense: float | None
    takedowns_per_15_min: float | None
    avg_fight_minutes: float | None
    age: float | None
    height_cm: float | None
    reach_cm: float | None
    stance: str | None
    elo: float
    last_fight_date: str | None

    @property
    def record(self) -> str:
        extra = f", {self.no_contests} NC" if self.no_contests else ""
        return f"{self.wins}-{self.losses}-{self.draws}{extra}"


@dataclass(frozen=True)
class PredictionResult:
    fighter_a: FighterStats
    fighter_b: FighterStats
    prob_a: float  # exact model probability
    prob_b: float  # 1 - prob_a
    pct_a: float  # display percentage, one decimal; pct_a + pct_b == 100.0
    pct_b: float
    favorite: str  # "A", "B" or "even"
    confidence: str  # band label, e.g. "clear edge"
    confidence_evidence: str | None  # how often favorites in this band won in the test period
    factors: tuple[FactorExplanation, ...]
    summary: str
    warnings: tuple[str, ...]
    disclaimer: str
    explanation_method: str  # "linear" (exact) or "neutralize" (approximate)
    data_as_of: str
    is_synthetic: bool
    model_name: str
    extra: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def _num(value: Any) -> float | None:
    return (
        None if value is None or (isinstance(value, float) and math.isnan(value)) else float(value)
    )


class FightPredictor:
    """Loads the snapshot and model once; answers many predictions quickly."""

    def __init__(
        self,
        snapshot_path: Path = ARTIFACTS_DIR / "fighter_snapshot.parquet",
        model_path: Path = ARTIFACTS_DIR / "model_bundle.joblib",
        evaluation_path: Path = ARTIFACTS_DIR / "evaluation_summary.json",
        *,
        synthetic: bool = False,
    ) -> None:
        missing = [str(p) for p in (snapshot_path, model_path) if not Path(p).is_file()]
        if missing:
            raise ArtifactsMissingError(
                "Required model artifacts are missing: " + ", ".join(missing)
            )
        meta = read_meta(snapshot_path)
        self.snapshot_id: str = meta["snapshot_id"]
        self.n_fights: int = int(meta.get("n_bouts", 0))  # all dated fights in the data
        self.is_synthetic = synthetic
        self.snapshot = read_table(
            snapshot_path, expect_synthetic=synthetic, snapshot_id=self.snapshot_id
        ).set_index("fighter_id", drop=False)
        self.model: FightOutcomeModel = load_model(
            model_path, snapshot_id=self.snapshot_id, expect_synthetic=synthetic
        )
        self.evaluation: dict[str, Any] = (
            json.loads(evaluation_path.read_text(encoding="utf-8"))
            if evaluation_path.is_file()
            else {}
        )
        self.as_of = pd.Timestamp(self.snapshot["as_of_date"].iloc[0])
        # Accent-, case- and punctuation-insensitive name keys for lookup and search.
        self._norm_name = self.snapshot["name"].map(normalize_name)
        nick = self.snapshot["nickname"].astype("string").fillna("").map(normalize_name)
        self._search_text = self._norm_name + " " + nick
        counts = self._norm_name.value_counts()
        unique = self._norm_name[self._norm_name.map(counts) == 1]
        self._by_name = dict(zip(unique.to_numpy(), unique.index, strict=True))

    @property
    def data_as_of(self) -> str:
        """Date of the last event in the data snapshot."""
        return str((self.as_of - pd.Timedelta(days=1)).date())

    # ------------------------------------------------------------------ lookup
    def fighters(self) -> pd.DataFrame:
        """Selectable fighters: id, name, division, gender, UFC record, last fight."""
        s = self.snapshot
        return pd.DataFrame(
            {
                "fighter_id": s["fighter_id"],
                "name": s["name"],
                "weight_class": s["last_weight_class"],
                "gender": s["gender"],
                "ufc_fights": s["n_fights"].astype(int),
                "last_fight_date": s["last_fight_date"],
            }
        ).sort_values("name", ignore_index=True)

    def search(self, query: str, limit: int = 50) -> pd.DataFrame:
        """Fighters whose name or nickname contains every word of ``query``, best match first.

        Matching ignores case, accents and punctuation ("jose aldo" finds "José Aldo").
        Ranking: exact name, name starting with the query, a word starting with the query,
        any other match; ties go to fighters with more UFC fights.
        """
        q = normalize_name(query)
        roster = self.fighters().set_index("fighter_id", drop=False)
        if not q:
            return roster.head(0).reset_index(drop=True)
        words = q.split()
        text = self._search_text
        hit = pd.Series(True, index=text.index)
        for w in words:
            hit &= text.str.contains(w, regex=False)
        names = self._norm_name[hit]
        rank = pd.Series(3, index=names.index)
        rank[names.str.contains(r"(?:^| )" + re.escape(q), regex=True)] = 2
        rank[names.str.startswith(q)] = 1
        rank[names == q] = 0
        out = roster.loc[names.index].assign(_rank=rank)
        out = out.sort_values(["_rank", "ufc_fights", "name"], ascending=[True, False, True])
        return out.drop(columns="_rank").head(limit).reset_index(drop=True)

    def suggest(self, query: str, n: int = 3) -> list[str]:
        """Closest fighter names for a query with no match (typos), e.g. 'conor mcgreggor'."""
        q = normalize_name(query)
        if not q:
            return []
        lookup = dict(
            zip(self._norm_name.to_numpy(), self.snapshot["name"].to_numpy(), strict=True)
        )
        close = difflib.get_close_matches(q, list(lookup), n=n, cutoff=0.6)
        return [lookup[c] for c in close]

    def resolve(self, fighter: str) -> str:
        """Fighter id or exact name (ignoring case and accents) -> fighter id."""
        key = str(fighter).strip()
        if key in self.snapshot.index:
            return key
        fid = self._by_name.get(normalize_name(key))
        if fid is None:
            raise UnknownFighterError(
                f"'{key}' is not a fighter with UFC fights in the data snapshot."
            )
        return fid

    def fighter_stats(self, fighter: str) -> FighterStats:
        r = self.snapshot.loc[self.resolve(fighter)]
        stance = None if pd.isna(r["stance"]) else str(r["stance"])
        last = r["last_fight_date"]
        return FighterStats(
            fighter_id=str(r["fighter_id"]),
            name=str(r["name"]),
            nickname=None if pd.isna(r["nickname"]) else str(r["nickname"]),
            weight_class=str(r["last_weight_class"]),
            gender=str(r["gender"]),
            ufc_fights=int(r["n_fights"]),
            wins=int(r["wins"]),
            losses=int(r["losses"]),
            draws=int(r["draws"]),
            no_contests=int(r["no_contests"]),
            ko_wins=int(r["ko_wins"]),
            sub_wins=int(r["sub_wins"]),
            dec_wins=int(r["dec_wins"]),
            sig_strikes_landed_per_min=_num(r["slpm_raw"]),
            sig_strike_accuracy=_num(r["sig_acc_raw"]),
            sig_strikes_absorbed_per_min=_num(r["sapm_raw"]),
            sig_strike_defense=_num(r["sig_def_raw"]),
            takedown_accuracy=_num(r["td_acc_raw"]),
            takedown_defense=_num(r["td_def_raw"]),
            takedowns_per_15_min=_num(r["td_per15_raw"]),
            avg_fight_minutes=_num(r["avg_fight_min_raw"]),
            age=_num(r["age"]),
            height_cm=_num(r["height_cm"]),
            reach_cm=_num(r["reach_cm"]),
            stance=stance,
            elo=float(r["elo"]),
            last_fight_date=None if pd.isna(last) else str(pd.Timestamp(last).date()),
        )

    # ------------------------------------------------------------------ prediction
    def matchup_row(self, a_id: str, b_id: str) -> pd.DataFrame:
        """One matchup row built exactly like the training rows (a_*, b_*, d_* columns)."""
        cols = [f.name for f in FIGHTER_FEATURES]
        a = self.snapshot.loc[a_id, cols].astype(float)
        b = self.snapshot.loc[b_id, cols].astype(float)
        row = pd.DataFrame([{**{f"a_{c}": a[c] for c in cols}, **{f"b_{c}": b[c] for c in cols}}])
        return add_difference_features(row)

    def _warnings(self, a: FighterStats, b: FighterStats) -> list[str]:
        out = []
        if a.weight_class != b.weight_class:
            out.append(
                f"Different divisions: {a.name} last fought at {a.weight_class}, {b.name} at "
                f"{b.weight_class}. The model learned from real matchups, which are almost always "
                "within one division, so this estimate is less reliable."
            )
        for f in (a, b):
            if f.ufc_fights < LIMITED_HISTORY_FIGHTS:
                out.append(
                    f"Limited UFC history: {f.name} has {f.ufc_fights} UFC "
                    f"fight{'s' if f.ufc_fights != 1 else ''} in the data, so their statistics are "
                    "smoothed toward league averages and the estimate is less reliable."
                )
            if f.last_fight_date is not None:
                days = (self.as_of - pd.Timestamp(f.last_fight_date)).days
                if days > LONG_LAYOFF_DAYS:
                    out.append(
                        f"Long inactivity: {f.name}'s last UFC fight was on {f.last_fight_date} "
                        f"({days / 365.25:.1f} years before the data cut-off)."
                    )
            missing = [
                lbl
                for lbl, v in (("age", f.age), ("height", f.height_cm), ("reach", f.reach_cm))
                if v is None
            ]
            if missing:
                out.append(
                    f"Not recorded for {f.name}: {', '.join(missing)}. The model treats these as "
                    "equal between the fighters (no advantage to either side)."
                )
        return out

    def _confidence_evidence(self, label: str) -> str | None:
        for band in self.evaluation.get("confidence_bands", []):
            if band.get("label") == label:
                window = self.evaluation.get("test_window", ["?", "?"])
                return (
                    f"In {band['fights']} test fights ({window[0][:4]}–{window[1][:4]}) rated "
                    f"'{label}', the model's favorite won {band['favorite_won']:.0%} of the time."
                )
        return None

    def predict(self, fighter_a: str, fighter_b: str) -> PredictionResult:
        a_id, b_id = self.resolve(fighter_a), self.resolve(fighter_b)
        if a_id == b_id:
            raise SameFighterError("Please choose two different fighters.")
        a, b = self.fighter_stats(a_id), self.fighter_stats(b_id)
        if a.gender != b.gender:
            raise IncompatibleMatchupError(
                "Men's and women's divisions are separate; the model never saw such a matchup."
            )
        row = self.matchup_row(a_id, b_id)
        p_a = float(self.model.predict_proba_a(row)[0])
        p_b = 1.0 - p_a
        pct_a = round(100 * p_a, 1)
        pct_b = round(100.0 - pct_a, 1)
        favorite = "even" if pct_a == pct_b else ("A" if p_a > 0.5 else "B")
        label = confidence_label(max(p_a, p_b))
        attribution = explain_prediction(self.model, row)
        factors = build_factors(attribution, a.name, b.name)
        return PredictionResult(
            fighter_a=a,
            fighter_b=b,
            prob_a=p_a,
            prob_b=p_b,
            pct_a=pct_a,
            pct_b=pct_b,
            favorite=favorite,
            confidence=label,
            confidence_evidence=self._confidence_evidence(label),
            factors=tuple(factors),
            summary=build_summary(a.name, b.name, p_a, factors),
            warnings=tuple(self._warnings(a, b)),
            disclaimer=DISCLAIMER,
            explanation_method=attribution.method,
            data_as_of=self.data_as_of,
            is_synthetic=self.is_synthetic,
            model_name=self.model.name,
            extra={"model_inputs": row[self.model.feature_names].iloc[0].to_dict()},
        )

    def global_importance(self) -> pd.DataFrame:
        """What the model relies on in general (NOT the reason for a specific prediction)."""
        return global_importance(self.model)
