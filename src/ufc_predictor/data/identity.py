"""Resolve fighter names in fight files to stable fighter IDs.

Fight files reference fighters by name only. Rules (DEVELOPMENT_PLAN.md section 12a/12b):

1. ``fighter_details`` names are canonical.
2. A ``fighter_tott`` spelling is accepted as an extra alias only if it is a plausible spelling
   variant of the canonical name (they share a name token) and does not collide with any other
   fighter's name. Some ``tott`` rows carry a different person's name, so unrelated spellings
   are never trusted.
3. A name that maps to more than one fighter ID is ambiguous and is never guessed. Bouts with an
   ambiguous or unknown side are dropped and logged. (A lookup on ufcstats.com fight pages was
   approved as the preferred fix, but the site now serves a JavaScript bot challenge, which we do
   not circumvent.)
"""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass

import pandas as pd

from ufc_predictor.data import parsing as p

_SUFFIXES = {"jr", "sr", "ii", "iii", "iv"}


def normalize_name(name: str) -> str:
    """Lowercase, strip accents and punctuation, collapse whitespace."""
    text = unicodedata.normalize("NFKD", name)
    text = "".join(ch for ch in text if not unicodedata.combining(ch))
    text = re.sub(r"[^a-z0-9 ]+", " ", text.lower())
    return " ".join(text.split())


def name_tokens(name: str) -> set[str]:
    return {t for t in normalize_name(name).split() if t not in _SUFFIXES and len(t) > 1}


def is_spelling_variant(a: str, b: str) -> bool:
    """True if two spellings plausibly refer to the same person (shared name token).

    'Kai Kamaka III' ~ 'Kai Kamaka', 'ColleyBradford' ~ 'Colley Bradford' (joined tokens),
    but 'Tyrell Fortune' !~ 'Regina Malpica'.
    """
    ta, tb = name_tokens(a), name_tokens(b)
    if ta & tb:
        return True
    joined_a, joined_b = normalize_name(a).replace(" ", ""), normalize_name(b).replace(" ", "")
    return joined_a == joined_b


@dataclass(frozen=True)
class IdentityIndex:
    """Name -> fighter_id lookup plus the audit trail of how it was built."""

    name_to_id: dict[str, str]
    ambiguous_names: frozenset[str]
    tott_trusted: frozenset[str]  # fighter_ids whose tott row may be used for attributes
    aliases: pd.DataFrame  # name, fighter_id, origin, accepted, reason

    def resolve(self, name: str) -> str | None:
        """Return the fighter_id for ``name`` or None if unknown or ambiguous."""
        return self.name_to_id.get(name.strip())


def build_identity_index(details: pd.DataFrame, tott: pd.DataFrame) -> IdentityIndex:
    """Build the name index from the two raw fighter tables (all-string DataFrames)."""
    det = pd.DataFrame(
        {
            "name": (details["FIRST"].str.strip() + " " + details["LAST"].str.strip()).str.strip(),
            "fighter_id": details["URL"].map(p.url_id),
        }
    )
    tot = pd.DataFrame(
        {"name": tott["FIGHTER"].str.strip(), "fighter_id": tott["URL"].map(p.url_id)}
    )
    canonical = det.set_index("fighter_id")["name"]
    ids_per_canonical = det.groupby("name")["fighter_id"].nunique()
    ambiguous = set(ids_per_canonical[ids_per_canonical > 1].index)

    records = [
        {"name": n, "fighter_id": f, "origin": "fighter_details", "accepted": True, "reason": ""}
        for n, f in zip(det["name"], det["fighter_id"], strict=True)
    ]
    tott_trusted: set[str] = set()
    canonical_names = set(det["name"])
    for name, fid in zip(tot["name"], tot["fighter_id"], strict=True):
        canon = canonical.get(fid)
        if canon is None:
            # ID only in tott (no canonical name): accept the name if it collides with nobody.
            ok = name not in canonical_names
            records.append(
                {
                    "name": name,
                    "fighter_id": fid,
                    "origin": "fighter_tott",
                    "accepted": ok,
                    "reason": "tott-only id" if ok else "tott-only id, name collides",
                }
            )
            if ok:
                tott_trusted.add(fid)
            continue
        if name == canon:
            tott_trusted.add(fid)
            continue
        if not is_spelling_variant(name, canon):
            reason = "unrelated spelling (likely another person's row)"
            accepted = False
        elif name in canonical_names:
            reason = "spelling collides with another fighter's canonical name"
            accepted = False
            tott_trusted.add(fid)
        else:
            reason = "spelling variant"
            accepted = True
            tott_trusted.add(fid)
        records.append(
            {
                "name": name,
                "fighter_id": fid,
                "origin": "fighter_tott",
                "accepted": accepted,
                "reason": reason,
            }
        )

    aliases = pd.DataFrame(records)
    accepted = aliases[aliases["accepted"]]
    ids_per_name = accepted.groupby("name")["fighter_id"].nunique()
    ambiguous |= set(ids_per_name[ids_per_name > 1].index)
    unique = accepted[~accepted["name"].isin(ambiguous)].drop_duplicates(["name", "fighter_id"])
    return IdentityIndex(
        name_to_id=dict(zip(unique["name"], unique["fighter_id"], strict=True)),
        ambiguous_names=frozenset(ambiguous),
        tott_trusted=frozenset(tott_trusted),
        aliases=aliases,
    )
