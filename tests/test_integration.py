"""Integration tests: the whole chain from raw files to a prediction, plus failure modes.

The end-to-end chain runs on the hand-made mini league (TEST DATA, fictional fighters) in a
temporary folder, so it never touches the real artifacts. Real-artifact checks are marked slow.
"""

from __future__ import annotations

import json
import socket
import subprocess
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from tests.fixtures.mini_league import FIGHTERS, raw_tables
from ufc_predictor.config import DataSourceConfig, load_config
from ufc_predictor.data.clean import build_canonical_tables
from ufc_predictor.data.download import SnapshotIntegrityError, download_snapshot
from ufc_predictor.data.io import write_table
from ufc_predictor.data.raw import RAW_TABLES, load_raw_tables
from ufc_predictor.data.validate import validate_canonical
from ufc_predictor.features.build import build_fighter_snapshot, side_features
from ufc_predictor.features.feature_spec import matchup_feature_names
from ufc_predictor.features.matchup import build_matchups
from ufc_predictor.models.bundle import BundleCompatibilityError, FightOutcomeModel, save_model
from ufc_predictor.models.calibration import ProbabilityCalibrator
from ufc_predictor.models.splits import SplitData
from ufc_predictor.models.train import fit_pipeline
from ufc_predictor.paths import ARTIFACTS_DIR, PROJECT_ROOT
from ufc_predictor.predict.predictor import (
    ArtifactsMissingError,
    FightPredictor,
    SameFighterError,
    UnknownFighterError,
)

CONFIG = load_config()
SNAPSHOT_ID = "testsnapshot"


def _build_mini_artifacts(root: Path) -> Path:
    """Run every pipeline stage on the mini league and write app artifacts into ``root``."""
    raw_dir = root / "raw"
    csvs = {name: df.to_csv(index=False).encode() for name, df in raw_tables().items()}
    source = DataSourceConfig("test/mini", "b" * 40, tuple(RAW_TABLES.values()))
    by_file = {RAW_TABLES[k]: v for k, v in csvs.items()}
    download_snapshot(source, raw_dir, fetch=lambda url: by_file[url.rsplit("/", 1)[-1]])

    t = build_canonical_tables(load_raw_tables(raw_dir))
    validate_canonical(t.events, t.bouts, t.fighter_bouts, t.fighters)
    sf = side_features(t.fighter_bouts, t.bouts, t.fighters, CONFIG.features)
    m = build_matchups(t.bouts, sf, CONFIG.splits, CONFIG.random_seed)
    rows = m[m["target"].notna()]
    data = SplitData(
        rows[matchup_feature_names()],
        rows["target"].to_numpy(int),
        rows["event_date"],
        rows["bout_id"],
    )
    pipe = fit_pipeline("logistic_regression", {"C": 1.0}, data, seed=0)
    model = FightOutcomeModel(
        "logistic_regression",
        pipe,
        ProbabilityCalibrator("identity"),
        matchup_feature_names(),
        {"snapshot_id": SNAPSHOT_ID, "is_synthetic": False},
    )
    art = root / "artifacts"
    save_model(model, art / "model_bundle.joblib")
    snap = build_fighter_snapshot(t.fighter_bouts, t.bouts, t.fighters, CONFIG.features)
    write_table(
        snap,
        art / "fighter_snapshot.parquet",
        snapshot_id=SNAPSHOT_ID,
        is_synthetic=False,
        extra={"n_bouts": len(t.bouts)},
    )
    return art


@pytest.fixture(scope="module")
def mini_artifacts(tmp_path_factory) -> Path:
    return _build_mini_artifacts(tmp_path_factory.mktemp("mini"))


def _predictor(art: Path) -> FightPredictor:
    return FightPredictor(
        art / "fighter_snapshot.parquet",
        art / "model_bundle.joblib",
        art / "evaluation_summary.json",
    )


# ------------------------------------------------------------------ end-to-end chain
def test_end_to_end_pipeline_produces_valid_predictions(mini_artifacts: Path) -> None:
    fp = _predictor(mini_artifacts)
    assert fp.n_fights == 5 and len(fp.snapshot) == 4  # Echo Five never fought
    r = fp.predict("Alpha One", "Bravo Two")
    assert r.prob_a + r.prob_b == pytest.approx(1.0, abs=1e-12)
    assert r.pct_a + r.pct_b == pytest.approx(100.0)
    assert r.fighter_a.wins == 2 and r.fighter_a.losses == 2  # real record from the fixture
    swapped = fp.predict("Bravo Two", "Alpha One")
    assert swapped.prob_a == pytest.approx(r.prob_b, abs=1e-12)
    assert r.explanation_method == "linear"


def test_end_to_end_handles_invalid_and_thin_inputs(mini_artifacts: Path) -> None:
    fp = _predictor(mini_artifacts)
    with pytest.raises(SameFighterError):
        fp.predict("Alpha One", "alpha one")
    with pytest.raises(UnknownFighterError):
        fp.predict("Echo Five", "Alpha One")  # in the fighter tables but no UFC fight
    with pytest.raises(UnknownFighterError):
        fp.predict("Nobody", "Alpha One")
    r = fp.predict("Delta Four", "Charlie Three")  # Delta: 1 fight, DOB unknown
    assert any("Limited UFC history" in w for w in r.warnings)
    assert any("Not recorded for Delta Four" in w for w in r.warnings)
    assert r.fighter_a.age is None and np.isfinite(r.prob_a)


# ------------------------------------------------------------------ failure modes
def test_missing_model_file_is_reported_not_faked(mini_artifacts: Path, tmp_path: Path) -> None:
    (tmp_path / "fighter_snapshot.parquet").write_bytes(
        (mini_artifacts / "fighter_snapshot.parquet").read_bytes()
    )
    with pytest.raises(ArtifactsMissingError, match="model_bundle"):
        _predictor(tmp_path)


def test_missing_snapshot_is_reported(tmp_path: Path) -> None:
    with pytest.raises(ArtifactsMissingError, match="fighter_snapshot"):
        _predictor(tmp_path)


def test_corrupted_model_file_fails_loudly(mini_artifacts: Path, tmp_path: Path) -> None:
    for name in ("fighter_snapshot.parquet", "fighter_snapshot.meta.json"):
        (tmp_path / name).write_bytes((mini_artifacts / name).read_bytes())
    (tmp_path / "model_bundle.joblib").write_bytes(b"not a model")
    with pytest.raises(Exception):  # noqa: B017 - any load error is acceptable, a prediction is not
        _predictor(tmp_path)


def test_model_from_another_snapshot_is_refused(mini_artifacts: Path, tmp_path: Path) -> None:
    for name in ("fighter_snapshot.parquet", "fighter_snapshot.meta.json", "model_bundle.joblib"):
        (tmp_path / name).write_bytes((mini_artifacts / name).read_bytes())
    meta = json.loads((tmp_path / "fighter_snapshot.meta.json").read_text(encoding="utf-8"))
    meta["snapshot_id"] = "another"
    (tmp_path / "fighter_snapshot.meta.json").write_text(json.dumps(meta), encoding="utf-8")
    with pytest.raises(BundleCompatibilityError, match="snapshot"):
        _predictor(tmp_path)


def test_missing_dataset_is_reported(tmp_path: Path) -> None:
    with pytest.raises(SnapshotIntegrityError):
        load_raw_tables(tmp_path)


def _app(artifacts_dir: Path, monkeypatch):
    from streamlit.testing.v1 import AppTest

    monkeypatch.setenv("UFC_PREDICTOR_ARTIFACTS_DIR", str(artifacts_dir))
    at = AppTest.from_file(str(PROJECT_ROOT / "app.py"), default_timeout=60)
    at.run()
    return at


def test_app_without_artifacts_shows_instructions(tmp_path: Path, monkeypatch) -> None:
    at = _app(tmp_path, monkeypatch)
    assert not at.exception
    assert any("have not been built yet" in e.value for e in at.error)
    assert not at.selectbox  # no fighter selection, nothing fabricated


def test_app_with_corrupted_model_shows_error(mini_artifacts, tmp_path: Path, monkeypatch) -> None:
    for name in ("fighter_snapshot.parquet", "fighter_snapshot.meta.json"):
        (tmp_path / name).write_bytes((mini_artifacts / name).read_bytes())
    (tmp_path / "model_bundle.joblib").write_bytes(b"garbage")
    at = _app(tmp_path, monkeypatch)
    assert not at.exception
    assert any("could not be loaded safely" in e.value for e in at.error)
    assert not at.selectbox


def test_app_runs_on_pipeline_artifacts(mini_artifacts: Path, monkeypatch) -> None:
    at = _app(mini_artifacts, monkeypatch)
    assert not at.exception and not at.error
    at.selectbox(key="fighter_a").set_value(FIGHTERS["Alpha One"]).run()
    at.selectbox(key="fighter_b").set_value(FIGHTERS["Bravo Two"]).run()
    at.button(key="predict").click().run()
    fp = _predictor(mini_artifacts)
    expected = fp.predict("Alpha One", "Bravo Two")
    text = "\n".join(m.value for m in at.markdown)
    assert f"{expected.pct_a:.1f}%" in text and "Why does the AI predict this?" in text


# ------------------------------------------------------------------ real artifacts (slow)
@pytest.mark.slow
def test_test_window_was_not_used_for_selection_or_calibration() -> None:
    summary_path = ARTIFACTS_DIR / "training_summary.json"
    if not summary_path.exists():
        pytest.skip("model not trained")
    s = json.loads(summary_path.read_text(encoding="utf-8"))
    sp = CONFIG.splits
    train_end = pd.Timestamp(s["windows"]["train"][1])
    val_start, val_end = (pd.Timestamp(d) for d in s["windows"]["validation"][:2])
    assert train_end <= pd.Timestamp(sp.train_end) < val_start
    assert val_end <= pd.Timestamp(sp.validation_end) < pd.Timestamp(sp.test_start)
    # Every number used for choices came from train CV or the validation holdout.
    for cand in s["candidates"].values():
        assert all(int(k.split("_")[-1]) <= sp.train_end.year for k in cand["best_cv_per_fold"])
    # The saved model's own windows end before the test period.
    from ufc_predictor.models.bundle import load_model

    meta = load_model(ARTIFACTS_DIR / "model_bundle.joblib").metadata
    assert pd.Timestamp(meta["calibration_window"][1]) < pd.Timestamp(sp.test_start)
    # The test evaluation happened after training, on the very model that was selected.
    ev_path = PROJECT_ROOT / "reports" / "evaluation" / "test_metrics.json"
    ev = json.loads(ev_path.read_text(encoding="utf-8"))
    assert ev["evaluated_at_utc"] > s["trained_at_utc"]
    import hashlib

    sha = hashlib.sha256((ARTIFACTS_DIR / "model_bundle.joblib").read_bytes()).hexdigest()
    assert ev["model_bundle_sha256"] == sha


def test_training_code_cannot_see_test_rows() -> None:
    """Structural guard: candidate training and selection only receive train/validation."""
    import inspect

    from ufc_predictor.models import train

    for fn in (train.train_candidate, train.tune, train.choose_calibration, train.select_model):
        assert "test" not in inspect.signature(fn).parameters
    src = (PROJECT_ROOT / "scripts" / "train_model.py").read_text(encoding="utf-8")
    assert "test.X" not in src and "test.y" not in src


# ------------------------------------------------------------------ startup and performance
def test_app_import_does_not_pull_in_training_code() -> None:
    code = (
        "import sys, ufc_predictor.predict.predictor, ufc_predictor.ui.views.matchup, "
        "ufc_predictor.ui.views.about; "
        "print('ufc_predictor.models.train' in sys.modules)"
    )
    out = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, check=True)
    assert out.stdout.strip() == "False"


@pytest.mark.slow
def test_predictor_loads_quickly() -> None:
    if not (ARTIFACTS_DIR / "model_bundle.joblib").exists():
        pytest.skip("model not trained")
    start = time.perf_counter()
    FightPredictor()
    assert time.perf_counter() - start < 2.0


@pytest.mark.slow
def test_streamlit_server_starts_and_serves_the_app() -> None:
    if not (ARTIFACTS_DIR / "model_bundle.joblib").exists():
        pytest.skip("model not trained")
    import urllib.request

    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]
    streamlit = Path(sys.executable).with_name("streamlit.exe")
    if not streamlit.exists():
        streamlit = Path(sys.executable).with_name("streamlit")
    proc = subprocess.Popen(
        [
            str(streamlit),
            "run",
            str(PROJECT_ROOT / "app.py"),
            "--server.port",
            str(port),
            "--server.headless",
            "true",
        ],
        cwd=PROJECT_ROOT,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    try:
        start, healthy = time.perf_counter(), False
        while time.perf_counter() - start < 30:
            try:
                with urllib.request.urlopen(
                    f"http://127.0.0.1:{port}/_stcore/health", timeout=2
                ) as r:
                    healthy = r.read().decode() == "ok"
                if healthy:
                    break
            except OSError:
                time.sleep(0.3)
        assert healthy, "server did not become healthy within 30 s"
        with urllib.request.urlopen(f"http://127.0.0.1:{port}/", timeout=5) as r:
            assert r.status == 200
    finally:
        proc.terminate()
        proc.wait(timeout=10)
