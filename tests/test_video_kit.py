"""The video kit may only quote numbers that exist in the exported real data."""

from __future__ import annotations

import json

import pytest

from ufc_predictor.paths import PROJECT_ROOT

KIT = PROJECT_ROOT / "presentation" / "remotion_kit"


@pytest.fixture(scope="module")
def data() -> dict:
    path = KIT / "video_data.json"
    if not path.exists():
        pytest.skip("video data not exported")
    return json.loads(path.read_text(encoding="utf-8"))


def _texts() -> str:
    return "\n".join(
        (KIT / name).read_text(encoding="utf-8")
        for name in ("speaker_notes.md", "REMOTION_PROMPT.md")
    )


def test_quoted_numbers_match_the_exported_data(data: dict) -> None:
    text = _texts().replace(" percent", "%")  # speaker notes spell out "percent"
    main = data["matchups"][0]
    strong = next(b for b in data["results"]["confidence_bands"] if b["label"] == "strong favorite")
    expected = {
        f"{data['dataset']['fights']:,}": "fights",
        f"{data['dataset']['fighters']:,}": "fighters",
        f"{data['training']['learned_from'][2]:,}": "training fights",
        f"{data['results']['test_fights']:,}": "test fights",
        f"{main['prob_a_pct']:.1f}": "fighter A probability",
        f"{main['prob_b_pct']:.1f}": "fighter B probability",
        f"{round(strong['favorite_won_pct'])}%": "strong-favorite win rate",
        f"about {round(data['results']['accuracy_pct'])}": "rounded accuracy",
        data["dataset"]["first_event"][:4]: "first year",
        data["dataset"]["last_event"][:4]: "last year",
    }
    for value, what in expected.items():
        assert value in text, f"{what} ({value}) not quoted as exported"


def test_main_matchup_and_factors_are_the_ones_narrated(data: dict) -> None:
    text = _texts()
    main = data["matchups"][0]
    assert main["fighter_a"]["name"] in text and main["fighter_b"]["name"] in text
    narration = (KIT / "speaker_notes.md").read_text(encoding="utf-8").lower()
    for factor in main["factors"]:
        assert factor["plain_headline"].lower() in narration, factor["plain_headline"]


def test_slide_mode_has_no_audio_or_subtitles() -> None:
    prompt = (KIT / "REMOTION_PROMPT.md").read_text(encoding="utf-8")
    assert "No voice-over, no audio, no music, no subtitles" in prompt
    assert not (KIT / "captions.srt").exists()
    assert not (KIT / "narration_script.md").exists()


def test_screenshots_exist() -> None:
    shots = sorted(p.name for p in (KIT / "assets" / "screenshots").glob("*.png"))
    assert len(shots) == 9
