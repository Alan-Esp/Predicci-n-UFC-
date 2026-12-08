"""Predict a hypothetical fight from the command line (prints the structured result).

Usage:
    .venv\\Scripts\\python scripts\\predict.py "Alex Pereira" "Jon Jones" [--json]
"""

from __future__ import annotations

import argparse
import json
import textwrap

from ufc_predictor.predict.predictor import FightPredictor, PredictionError


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("fighter_a")
    parser.add_argument("fighter_b")
    parser.add_argument("--json", action="store_true", help="print the full result as JSON")
    args = parser.parse_args()

    predictor = FightPredictor()
    try:
        r = predictor.predict(args.fighter_a, args.fighter_b)
    except PredictionError as exc:
        raise SystemExit(f"Cannot predict: {exc}") from exc
    if args.json:
        print(json.dumps(r.to_dict(), indent=2, default=str))
        return

    a, b = r.fighter_a, r.fighter_b
    print(f"\n{a.name} ({a.record}, {a.weight_class})  vs  {b.name} ({b.record}, {b.weight_class})")
    print(f"Win probability: {a.name} {r.pct_a:.1f}%  |  {b.name} {r.pct_b:.1f}%  [{r.confidence}]")
    if r.confidence_evidence:
        print(textwrap.fill(r.confidence_evidence, 100))
    print("\nWhy does the AI predict this?")
    print(textwrap.fill(r.summary, 100))
    for f in r.factors:
        print(f"  - {f.headline} -> {f.favored_name} ({f.weight:.0%} of the shown influence)")
        for e in f.evidence:
            print(f"      {e}")
    for w in r.warnings:
        print(textwrap.fill(f"Note: {w}", 100))
    print(f"\n{r.disclaimer}\nData as of {r.data_as_of}. Model: {r.model_name}.")


if __name__ == "__main__":
    main()
