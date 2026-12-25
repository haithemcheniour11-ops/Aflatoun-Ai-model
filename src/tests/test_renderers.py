import asyncio
import json

import pytest

from video_assistant.mcp_adapter import MCPIntegrationError
from video_assistant.models import CameraMove, Shot, VideoPlan
from video_assistant import renderers
from video_assistant.renderers import (
    RenderError,
    RenderCancelled,
    concat_command,
    mux_narration_command,
    normalization_command,
    render_one_shot,
    render_plan,
    stitch_clips,
    validate_clip,
    write_captions,
    write_youtube_review_package,
)
from video_assistant.settings import Settings


def shot(renderer="remotion"):
    return Shot.model_validate(
        {
            "id": "shot-one",
            "duration_seconds": 2.5,
            "renderer": renderer,
            "on_screen_text": ["Generic placeholder"],
            "design_notes": "A simple placeholder shot.",
            "asset_searches": [],
        }
    )


def settings(tmp_path, **overrides):
    defaults = {
        "ollama_base_url": "http://127.0.0.1:11434",
        "ollama_model": "granite4.2:3b",
        "vision_model": "moondream:1.8b",
        "output_root": tmp_path / "output",
        "asset_root": tmp_path / "assets",
        "remotion_root": tmp_path / "remotion",
        "remotion_browser_executable": None,
        "speech_voice": None,
        "allow_web_assets": False,
        "ffmpeg": "ffmpeg",
        "ffprobe": "ffprobe",
        "node": None,
        "anicraft_cli": None,
        "effectcraft_cli": None,
    }
    defaults.update(overrides)
    return Settings(**defaults)


def test_normalization_command_sets_dimensions_fps_and_pixel_format(tmp_path):
    command = normalization_command(
        "ffmpeg", tmp_path / "in.mp4", tmp_path / "out.mp4", 30
    )
    assert command[command.index("-i") + 1] == str(tmp_path / "in.mp4")
    video_filter = command[command.index("-vf") + 1]
    assert "scale=1080:1920" in video_filter
    assert "fps=30" in video_filter
    assert "format=yuv420p" in video_filter
    assert command[command.index("-c:v") + 1] == "libx264"
    assert command[command.index("-pix_fmt") + 1] == "yuv420p"
    assert command[command.index("-color_range") + 1] == "tv"
    assert command[command.index("-colorspace") + 1] == "bt709"


def test_normalization_rejects_invalid_frame_rate(tmp_path):
    with pytest.raises(ValueError, match="between 12 and 60"):
        normalization_command("ffmpeg", tmp_path / "in.mp4", tmp_path / "out.mp4", 90)


def test_landscape_normalization_and_remotion_dispatch_keep_16_9(tmp_path):
    command = normalization_command(
        "ffmpeg",
        tmp_path / "in.mp4",
        tmp_path / "out.mp4",
        30,
        width=1920,
        height=1080,
    )
    assert "scale=1920:1080" in command[command.index("-vf") + 1]

    landscape_command = renderers.remotion_command(
        "node",
        tmp_path / "remotion-cli.js",
        tmp_path / "index.tsx",
        tmp_path / "shot.mp4",
        tmp_path / "props.json",
        shot(),
        30,
        width=1920,
        height=1080,
    )
    assert landscape_command[landscape_command.index("render") + 2] == "GenericShotLandscape"

    with pytest.raises(ValueError, match="16:9 or 9:16"):
        normalization_command(
            "ffmpeg",
            tmp_path / "in.mp4",
            tmp_path / "out.mp4",
            30,
            width=1280,
            height=800,
        )


def test_captions_follow_shot_timing_and_mux_keeps_video(tmp_path):
    plan = VideoPlan.model_validate(
        {
            "title": "Generic captions",
            "fps": 30,
            "shots": [
                {
                    "id": "shot-one",
                    "duration_seconds": 2,
                    "renderer": "remotion",
                    "on_screen_text": ["One topic"],
                    "design_notes": "Neutral layout.",
                    "asset_searches": [],
                    "narration": "A concise local caption.",
                },
                {
                    "id": "shot-two",
                    "duration_seconds": 3,
                    "renderer": "remotion",
                    "on_screen_text": ["Review"],
                    "design_notes": "Neutral layout.",
                    "asset_searches": [],
                },
            ],
            "clarifications": [],
        }
    )
    captions = write_captions(plan, tmp_path / "captions.srt")
    contents = captions.read_text(encoding="utf-8")
    assert "00:00:00,000 --> 00:00:02,000" in contents
    assert "A concise local caption." in contents
    assert "00:00:02,000 --> 00:00:05,000" in contents
    command = mux_narration_command(
        "ffmpeg",
        tmp_path / "video.mp4",
        tmp_path / "voice.wav",
        tmp_path / "final.mp4",
        5,
    )
    assert command[command.index("-map") + 1] == "0:v:0"
    assert command[command.index("-map") + 3] == "1:a:0"


def test_youtube_review_package_preserves_landscape_dimensions(tmp_path):
    plan = VideoPlan.model_validate(
        {
            "title": "Tilcayo documentary",
            "script": "A locally rendered science documentary.",
            "fps": 30,
            "width": 1920,
            "height": 1080,
            "shots": [shot().model_dump()],
            "clarifications": [],
        }
    )

    package_path = write_youtube_review_package(
        tmp_path, plan, [], tmp_path / "final.mp4"
    )
    package = json.loads(package_path.read_text(encoding="utf-8"))

    assert package["aspect_ratio"] == "16:9"
    assert (package["width"], package["height"]) == (1920, 1080)
    assert package["youtube"]["public_upload_enabled"] is False


def test_ffmpeg_rejects_missing_empty_and_out_of_root_clips(tmp_path):
    with pytest.raises(RenderError, match="Invalid renderer clip"):
        validate_clip(tmp_path / "missing.mp4", tmp_path)
    empty = tmp_path / "empty.mp4"
    empty.touch()
    with pytest.raises(RenderError, match="missing or empty"):
        validate_clip(empty, tmp_path)
    outside = tmp_path.parent / "outside.mp4"
    outside.write_bytes(b"video")
    with pytest.raises(RenderError, match="outside"):
        validate_clip(outside, tmp_path)


def test_concat_command_uses_concat_demuxer(tmp_path):
    command = concat_command(
        "ffmpeg", tmp_path / "concat.txt", tmp_path / "final.mp4"
    )
    assert command[command.index("-f") + 1] == "concat"
    assert command[command.index("-safe") + 1] == "1"
    assert command[command.index("-i") + 1] == str(tmp_path / "concat.txt")
    assert command[command.index("-c") + 1] == "copy"


def test_remotion_command_uses_configured_browser(tmp_path):
    command = renderers.remotion_command(
        "node",
        tmp_path / "remotion-cli.js",
        tmp_path / "index.tsx",
        tmp_path / "shot.mp4",
        tmp_path / "props.json",
        shot(),
        30,
        r"C:\Browser\chrome.exe",
    )
    assert command[-2:] == ["--browser-executable", r"C:\Browser\chrome.exe"]


def test_remotion_props_keep_camera_move_and_scene_copy(tmp_path, monkeypatch):
    remotion_root = tmp_path / "remotion"
    cli = remotion_root / "node_modules" / "@remotion" / "cli" / "remotion-cli.js"
    entry = remotion_root / "src" / "index.tsx"
    cli.parent.mkdir(parents=True)
    entry.parent.mkdir(parents=True)
    cli.touch()
    entry.touch()
    job_root = tmp_path / "job"
    job_root.mkdir()
    destination = job_root / "shot-one-renderer.mp4"
    scene = Shot.model_validate(
        {
            "id": "shot-one",
            "duration_seconds": 3.5,
            "renderer": "remotion",
            "camera_move": "quick-slide",
            "on_screen_text": ["A CLUE IS NOT PROOF", "Looks were not enough."],
            "design_notes": "Original flat scene.",
            "asset_searches": [],
        }
    )

    def fake_run(_command, cwd=None):
        destination.write_bytes(b"clip")

    monkeypatch.setattr(renderers, "_run", fake_run)
    renderers.render_remotion(
        settings(tmp_path, node="node", remotion_root=remotion_root),
        scene,
        30,
        job_root,
        destination,
        width=1920,
        height=1080,
    )
    props = json.loads(
        (job_root / "shot-one-props.json").read_text(encoding="utf-8")
    )

    assert props["cameraMove"] == CameraMove.QUICK_SLIDE.value
    assert props["onScreenText"] == [
        "A CLUE IS NOT PROOF",
        "Looks were not enough.",
    ]


def test_stitch_validates_clips_and_constructs_manifest(tmp_path, monkeypatch):
    first = tmp_path / "normalized_01.mp4"
    second = tmp_path / "normalized_02.mp4"
    first.write_bytes(b"clip-one")
    second.write_bytes(b"clip-two")
    commands = []

    def fake_run(command, cwd=None):
        commands.append(command)
        (tmp_path / "final.mp4").write_bytes(b"stitched")

    monkeypatch.setattr(renderers, "_run", fake_run)
    output = stitch_clips(
        "ffmpeg", [first, second], tmp_path / "final.mp4", tmp_path
    )
    assert output.read_bytes() == b"stitched"
    assert (tmp_path / "concat.txt").read_text(encoding="utf-8") == (
        "file 'normalized_01.mp4'\nfile 'normalized_02.mp4'\n"
    )
    assert commands[0][commands[0].index("-f") + 1] == "concat"


def test_stitch_rejects_clip_names_that_can_break_concat_manifest(tmp_path):
    unsafe = tmp_path / "bad'.mp4"
    unsafe.write_bytes(b"clip")
    with pytest.raises(RenderError, match="safe generated format"):
        stitch_clips("ffmpeg", [unsafe], tmp_path / "final.mp4", tmp_path)


def test_render_plan_honors_cancellation_before_writing(tmp_path):
    plan = VideoPlan.model_validate(
        {
            "title": "Generic cancelled plan",
            "fps": 30,
            "shots": [shot().model_dump()],
            "clarifications": [],
        }
    )
    with pytest.raises(RenderCancelled, match="cancelled"):
        asyncio.run(
            render_plan(
                plan,
                "12345678",
                settings(tmp_path),
                ollama=None,
                skill_text="",
                approve=None,
                is_cancelled=lambda: True,
            )
        )
    assert not (tmp_path / "output" / "jobs" / "12345678").exists()


def test_unavailable_anicraft_falls_back_truthfully_to_static_card(tmp_path, monkeypatch):
    job_root = tmp_path / "job"
    job_root.mkdir()

    async def unavailable(*_args, **_kwargs):
        raise MCPIntegrationError("AniCraft CLI is not configured or installed.")

    def remotion_failure(*_args, **_kwargs):
        raise RenderError("Remotion is not installed.")

    def static_card(_ffmpeg, _shot, _fps, allowed_root, destination, *_size):
        destination.write_bytes(b"static card video")
        return destination

    monkeypatch.setattr(renderers, "render_mcp_shot", unavailable)
    monkeypatch.setattr(renderers, "render_remotion", remotion_failure)
    monkeypatch.setattr(renderers, "render_static_card", static_card)
    result = asyncio.run(
        render_one_shot(
            shot("anicraft"),
            30,
            job_root,
            settings(tmp_path),
            ollama=None,
            skill_text="",
            approve=None,
        )
    )
    assert result.requested_renderer == "anicraft"
    assert result.actual_renderer == "ffmpeg-static-card"
    assert result.status == "fallback"
    assert "AniCraft CLI is not configured" in result.reason
    assert "static text card" in result.reason


def test_remotion_render_is_reported_as_remotion(tmp_path, monkeypatch):
    job_root = tmp_path / "job"
    job_root.mkdir()
    renderer_path = job_root / "shot-one-renderer.mp4"

    def successful_remotion(_settings, _shot, _fps, _job_root, destination, *_size):
        destination.write_bytes(b"remotion video")
        return destination

    monkeypatch.setattr(renderers, "render_remotion", successful_remotion)
    result = asyncio.run(
        render_one_shot(
            shot("remotion"),
            30,
            job_root,
            settings(tmp_path),
            ollama=None,
            skill_text="",
            approve=None,
        )
    )
    assert result.status == "rendered"
    assert result.actual_renderer == "remotion"
    assert result.reason is None
