"""Audit the raw data snapshot and write a data-quality report.

Outputs (in reports/data_quality/):
    audit.md              human-readable report
    audit_summary.json    machine-readable summary numbers
    issues/*.csv          one file per issue list (rows to review in the cleaning stage)

Usage:
    .venv\\Scripts\\python scripts\\audit_data.py [--config configs/default.yaml]
"""

from __future__ import annotations

import argparse
import json
import logging
from datetime import datetime
from pathlib import Path
from typing import Any

import pandas as pd

from ufc_predictor.config import load_config
from ufc_predictor.data.audit import AuditResult, run_audit
from ufc_predictor.data.download import load_manifest, snapshot_id_for
from ufc_predictor.data.raw import load_raw_tables
from ufc_predictor.paths import DATA_QUALITY_REPORTS_DIR, raw_snapshot_dir

logger = logging.getLogger(__name__)


def md_table(df: pd.DataFrame, max_rows: int | None = None) -> str:
    """Render a DataFrame as a GitHub-flavored Markdown table (no extra dependency)."""
    if max_rows is not None:
        df = df.head(max_rows)
    if df.empty:
        return "_(none)_\n"
    cols = [str(c) for c in df.columns]

    def cell(v: Any) -> str:
        if isinstance(v, float):
            v = f"{v:.1f}" if not pd.isna(v) else ""
        return str(v).replace("|", "\\|").replace("\n", " ")

    lines = ["| " + " | ".join(cols) + " |", "|" + "---|" * len(cols)]
    lines += ["| " + " | ".join(cell(v) for v in row) + " |" for row in df.itertuples(index=False)]
    return "\n".join(lines) + "\n"


def md_counts(counts: dict[str, int], label: str) -> str:
    return md_table(pd.DataFrame({label: list(counts.keys()), "count": list(counts.values())}))


def render_report(result: AuditResult, manifest: dict) -> str:
    s, i = result.summary, result.issues
    ev, rs, st, fi = s["events"], s["results"], s["stats"], s["fighters"]
    out: list[str] = []
    w = out.append
    w("# Raw Data Quality Audit\n")
    w(f"Generated: {datetime.now().isoformat(timespec='seconds')} by `scripts/audit_data.py`. ")
    w("This report measures problems only; nothing in the raw data was modified.\n")
    w(f"- Source: `{manifest['source_repo']}` @ `{manifest['commit_sha']}`")
    w(f"- Snapshot: `{manifest['snapshot_id']}` (downloaded {manifest['downloaded_at_utc']})")
    first, last = ev["first_event_date"], ev["last_event_date"]
    w(f"- Event coverage: {first} → {last} ({ev['n_events']} events)")
    w("- Real data: `is_synthetic = false`\n")

    w("## 1. Tables\n")
    t = pd.DataFrame(s["tables"]).T.reset_index(names="table")
    w(md_table(t))

    w("\n## 2. Column profiles (missing markers, distinct values, parse validity)\n")
    w("`n_invalid` counts non-missing values that the format parser rejects.\n")
    for name in s["tables"]:
        w(f"\n### {name}\n")
        w(md_table(i[f"profile_{name}"]))

    w("\n## 3. Events\n")
    for k, v in ev.items():
        w(f"- {k}: {v}")

    w("\n## 4. Fight results\n")
    for k in [
        "n_result_rows",
        "n_invalid_outcomes",
        "n_rows_event_not_in_events_table",
        "events_not_in_events_table",
        "n_duplicate_fight_urls",
        "n_duplicate_fight_urls_explained_by_renamed_event",
        "n_duplicate_event_bout_pairs",
        "n_inconsistent_finish",
    ]:
        w(f"- {k}: {rs[k]}")
    w("\n### Outcomes (first listed / second listed)\n")
    w(md_counts(rs["outcome_counts"], "outcome"))
    w("\n### Methods\n")
    w(md_counts(rs["method_counts"], "method"))
    w("\n### Time formats\n")
    w(md_counts(rs["time_format_counts"], "time_format"))
    w("\n### Duplicate fight URLs (first 10 rows)\n")
    w(md_table(i["results_duplicate_fight_urls"], 10))
    w("\n### Duplicate event + bout pairs\n")
    w(md_table(i["results_duplicate_event_bout"]))
    w("\n### Inconsistent finish round/time\n")
    w(md_table(i["results_inconsistent_finish"], 20))

    w("\n## 5. Round-by-round fight stats\n")
    for k, v in st.items():
        w(f"- {k}: {v}")
    w("\n### Blank rows (first 10)\n")
    w(md_table(i["stats_blank_rows"], 10))
    w("\n### Bouts whose stats rows do not match the finish round (first 20)\n")
    w(md_table(i["stats_round_count_mismatch"], 20))
    w("\n### Bouts with no stats\n")
    w(md_table(i["stats_missing_for_bout"], 20))

    w("\n## 6. Fighters and identity resolution\n")
    for k, v in fi.items():
        w(f"- {k}: {v}")
    w("\n### Names shared by more than one fighter ID\n")
    w(md_table(i["fighters_ambiguous_names"]))
    w("\n### Same fighter ID spelled differently in the two fighter tables\n")
    w(md_table(i["fighters_spelled_differently"]))
    w("\n### Bout names not found in either fighter table\n")
    w(md_table(i["fighters_unknown_bout_names"]))
    w("\n### Same name in more than one bout on one date\n")
    w(md_table(i["fighters_same_name_same_date"], 30))

    w("\n## 7. Coverage by year\n")
    w("`pct_first_listed_won` is computed over decided bouts (W/L or L/W). Values far from 50% ")
    w("mean the listing order leaks the result.\n")
    w(md_table(i["coverage_by_year"]))
    w("\n## 8. Physical attributes by fighter debut period\n")
    w(md_table(i["attributes_by_debut_period"]))
    return "\n".join(out) + "\n"


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--config", default=None)
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")

    config = load_config(args.config) if args.config else load_config()
    sha = config.data_source.commit_sha
    if sha is None:
        raise SystemExit("No pinned commit_sha in config; run download first.")
    snapshot_dir = raw_snapshot_dir(snapshot_id_for(sha))
    manifest = load_manifest(snapshot_dir)
    tables = load_raw_tables(snapshot_dir)
    snapshot_date = datetime.fromisoformat(manifest["downloaded_at_utc"]).date()

    result = run_audit(tables, snapshot_date)

    out_dir: Path = DATA_QUALITY_REPORTS_DIR
    issues_dir = out_dir / "issues"
    issues_dir.mkdir(parents=True, exist_ok=True)
    for name, df in result.issues.items():
        df.to_csv(issues_dir / f"{name}.csv", index=False, encoding="utf-8")
    summary = {
        "snapshot": {k: manifest[k] for k in ("snapshot_id", "commit_sha")},
        **result.summary,
    }
    (out_dir / "audit_summary.json").write_text(
        json.dumps(summary, indent=2, default=str), encoding="utf-8"
    )
    (out_dir / "audit.md").write_text(render_report(result, manifest), encoding="utf-8")
    logger.info("Audit written to %s", out_dir)


if __name__ == "__main__":
    main()
