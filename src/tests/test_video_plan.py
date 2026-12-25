import json
from pathlib import Path

import pytest

from app import _skill_text
from video_assistant.models import CameraMove, FactClaim, ResearchSource
from video_assistant.models import (
    ClarificationRequired,
    VideoPlan,
    validate_plan_for_render,
)
from video_assistant.ollama import OllamaClient, OllamaError
from video_assistant.ollama import (
    parameter_count,
    validate_local_model,
    validate_local_vision_model,
)
from video_assistant.settings import Settings, resolve_under


def plan_data(**overrides):
    data = {
        "title": "Generic test storyboard",
        "fps": 30,
        "shots": [
            {
                "id": "shot-one",
                "duration_seconds": 3,
                "renderer": "remotion",
                "on_screen_text": ["Generic placeholder"],
                "design_notes": "A neutral centered title card.",
                "asset_searches": [],
            }
        ],
        "clarifications": [],
    }
    data.update(overrides)
    return data


def test_plan_requires_unique_safe_shot_identifiers():
    invalid = plan_data(
        shots=[
            {
                "id": "../outside",
                "duration_seconds": 3,
                "renderer": "remotion",
                "on_screen_text": [],
                "design_notes": "Neutral layout.",
                "asset_searches": [],
            }
        ]
    )
    with pytest.raises(ValueError):
        VideoPlan.model_validate(invalid)

    duplicate = plan_data(
        shots=[
            plan_data()["shots"][0],
            {**plan_data()["shots"][0], "on_screen_text": ["Second"]},
        ]
    )
    with pytest.raises(ValueError, match="unique"):
        VideoPlan.model_validate(duplicate)


def test_plan_rejects_unknown_fields_and_invalid_frame_rate():
    with pytest.raises(ValueError):
        VideoPlan.model_validate(plan_data(fps=120))
    with pytest.raises(ValueError):
        VideoPlan.model_validate(plan_data(extra_setting=True))


def test_plan_defaults_to_portrait_and_accepts_landscape_dimensions():
    portrait = VideoPlan.model_validate(plan_data())
    assert (portrait.width, portrait.height) == (1080, 1920)

    landscape = VideoPlan.model_validate(
        plan_data(width=1920, height=1080)
    )
    assert (landscape.width, landscape.height) == (1920, 1080)

    with pytest.raises(ValueError, match="16:9 or 9:16"):
        VideoPlan.model_validate(plan_data(width=1280, height=800))
    with pytest.raises(ValueError):
        VideoPlan.model_validate(plan_data(width=1921, height=1080))


def test_u_angle_requires_explicit_vertex_and_rays_before_render():
    plan = VideoPlan.model_validate(
        plan_data(
            shots=[
                {
                    **plan_data()["shots"][0],
                    "design_notes": "Explain the U-angle.",
                }
            ]
        )
    )
    with pytest.raises(ClarificationRequired, match="vertex and both rays"):
        validate_plan_for_render(plan)

    plan.shots[0].design_notes = "U-angle has vertex P and rays PA and PB."
    validate_plan_for_render(plan)


def test_open_clarifications_block_render():
    plan = VideoPlan.model_validate(
        plan_data(clarifications=["Which style should be used?"])
    )
    with pytest.raises(ClarificationRequired, match="clarification"):
        validate_plan_for_render(plan)


def test_fact_claims_require_existing_sources_and_human_review():
    source = ResearchSource(
        source_id="wiki-42",
        title="Example source",
        url="https://example.org/article",
        retrieved_at="2026-12-24T00:00:00Z",
        source_type="web",
        verified_by_user=True,
    )
    claim = FactClaim(
        claim_id="claim-one",
        statement="A testable factual claim.",
        source_ids=["wiki-42"],
    )
    plan = VideoPlan.model_validate(
        plan_data(research_sources=[source], fact_claims=[claim])
    )
    with pytest.raises(ClarificationRequired, match="explicitly approve"):
        validate_plan_for_render(plan)
    validate_plan_for_render(plan, sources_approved=True)
    with pytest.raises(ValueError, match="unknown source"):
        VideoPlan.model_validate(
            plan_data(
                fact_claims=[
                    {"claim_id": "claim-one", "statement": "Uncited.", "source_ids": ["missing"]}
                ]
            )
        )


def test_model_size_and_vision_projector_are_checked():
    granite = {
        "model_info": {"general.parameter_count": 3_659_737_600},
        "capabilities": ["completion", "tools"],
    }
    assert parameter_count(granite) == 3_659_737_600
    assert validate_local_model(granite) == 3_659_737_600
    with pytest.raises(OllamaError, match="4B"):
        validate_local_model(
            {"model_info": {"general.parameter_count": 4_500_000_000}}
        )
    moondream = {
        "model_info": {"general.parameter_count": 1_418_270_720},
        "capabilities": ["completion", "vision"],
    }
    assert validate_local_vision_model(moondream, "moondream:1.8b")[
        "total_parameters_approx"
    ] < 4_000_000_000
    with pytest.raises(OllamaError, match="projector parameter count"):
        validate_local_vision_model(moondream, "unverified-vision-model")


def test_malformed_granite_plan_json_is_reported():
    settings = Settings(
        ollama_base_url="http://127.0.0.1:11434",
        ollama_model="granite4.2:3b",
        vision_model="moondream:1.8b",
        output_root=__import__("pathlib").Path("output"),
        asset_root=__import__("pathlib").Path("assets"),
        remotion_root=__import__("pathlib").Path("remotion"),
        remotion_browser_executable=None,
        speech_voice=None,
        allow_web_assets=False,
        ffmpeg=None,
        ffprobe=None,
        node=None,
        anicraft_cli=None,
        effectcraft_cli=None,
    )
    client = OllamaClient(settings)
    client.show_model = lambda _model: {
        "model_info": {"general.parameter_count": 3_659_737_600},
        "capabilities": ["completion"],
    }
    client._request = lambda *_args, **_kwargs: {
        "message": {"content": "{not a video plan"}
    }
    with pytest.raises(OllamaError, match="malformed or schema-invalid"):
        client.create_plan("generic test input", "skill text")


def test_project_skill_is_injected_into_granite_system_prompt():
    client = OllamaClient(
        Settings(
            ollama_base_url="http://127.0.0.1:11434",
            ollama_model="granite4.2:3b",
            vision_model="moondream:1.8b",
            output_root=__import__("pathlib").Path("output"),
            asset_root=__import__("pathlib").Path("assets"),
            remotion_root=__import__("pathlib").Path("remotion"),
            remotion_browser_executable=None,
            speech_voice=None,
            allow_web_assets=False,
            ffmpeg=None,
            ffprobe=None,
            node=None,
            anicraft_cli=None,
            effectcraft_cli=None,
        )
    )
    client.show_model = lambda _model: {
        "model_info": {"general.parameter_count": 3_659_737_600},
        "capabilities": ["completion"],
    }
    captured = {}
    client._request = lambda _method, _endpoint, payload: (
        captured.update(payload)
        or {
            "message": {
                "content": json.dumps(
                    {
                        "title": "Generic plan",
                        "fps": 30,
                        "shots": [],
                        "clarifications": ["Need a shot before rendering."],
                    }
                )
            }
        }
    )
    skill = _skill_text()
    client.create_plan("A generic topic", skill)
    system_prompt = captured["messages"][0]["content"]
    assert "<local-project-skill>" in system_prompt
    assert skill in system_prompt


def test_output_path_cannot_escape_root(tmp_path):
    with pytest.raises(ValueError, match="escapes"):
        resolve_under(tmp_path, "..", "outside.mp4")


def test_tilcayo_sample_plan_matches_requested_duration_and_moves():
    plan_path = (
        Path(__file__).resolve().parents[2]
        / "production"
        / "tilcayo"
        / "render-plan.json"
    )
    plan = VideoPlan.model_validate_json(plan_path.read_text(encoding="utf-8"))
    validate_plan_for_render(plan, sources_approved=True)

    assert [shot.duration_seconds for shot in plan.shots] == [
        3.5,
        4,
        4.5,
        4,
        5,
        4.5,
        4.5,
        4.5,
        5,
    ]
    assert sum(shot.duration_seconds for shot in plan.shots) == 39.5
    assert [shot.camera_move for shot in plan.shots] == [
        CameraMove.FAST_ZOOM,
        CameraMove.SLOW_ZOOM_IN,
        CameraMove.QUICK_SLIDE,
        CameraMove.MOVE_UP,
        CameraMove.MOVE_RIGHT,
        CameraMove.ZOOM_OUT,
        CameraMove.QUICK_SLIDE,
        CameraMove.MOVE_LEFT,
        CameraMove.SLOW_ZOOM_IN,
    ]
