from __future__ import annotations

import asyncio
import base64
import json
import os
import re
import subprocess
import textwrap
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Awaitable, Callable

from PIL import Image, ImageDraw, ImageFont

from .assets import (
    AssetError,
    AssetRecord,
    find_approved_asset,
    read_asset_manifest,
    write_asset_manifest,
)
from .mcp_adapter import (
    ApprovalDenied,
    MCPIntegrationError,
    product_config,
    render_mcp_shot,
)
from .models import Renderer, Shot, VideoPlan, validate_plan_for_render
from .ollama import OllamaClient
from .settings import Settings, ensure_nonempty_file, resolve_under
from .speech import SpeechError, generate_narration


VIDEO_WIDTH = 1080
VIDEO_HEIGHT = 1920
MAX_CLIP_BYTES = 2 * 1024 * 1024 * 1024
VALID_CLIP_SUFFIXES = {".mp4", ".webm", ".mov", ".mkv"}


class RenderError(RuntimeError):
    """A user-facing video production or encoding failure."""


class RenderCancelled(RenderError):
    """The user requested cancellation between bounded render steps."""


@dataclass(frozen=True)
class ShotRenderResult:
    shot_id: str
    requested_renderer: str
    actual_renderer: str
    status: str
    reason: str | None
    path: str


@dataclass(frozen=True)
class RenderReport:
    job_id: str
    status: str
    output_path: str
    shots: list[ShotRenderResult]
    voiceover: dict[str, str | float | None]
    review_package_path: str

    def as_dict(self) -> dict[str, object]:
        return {
            "job_id": self.job_id,
            "status": self.status,
            "output_path": self.output_path,
            "shots": [asdict(shot) for shot in self.shots],
            "voiceover": self.voiceover,
            "review_package_path": self.review_package_path,
        }


def _run(command: list[str], cwd: Path | None = None) -> None:
    try:
        result = subprocess.run(
            command,
            cwd=cwd,
            capture_output=True,
            text=True,
            check=False,
            timeout=600,
        )
    except subprocess.TimeoutExpired as exc:
        raise RenderError("The renderer exceeded its 10-minute time limit.") from exc
    except OSError as exc:
        raise RenderError("The renderer could not be started.") from exc
    if result.returncode != 0:
        detail = (result.stderr or result.stdout or "").strip()[-3000:]
        raise RenderError(
            f"Renderer exited with status {result.returncode}."
            + (f"\n{detail}" if detail else "")
        )


def validate_clip(path: Path, allowed_root: Path) -> Path:
    try:
        resolved = ensure_nonempty_file(path, allowed_root)
    except (OSError, ValueError) as exc:
        raise RenderError(f"Invalid renderer clip: {exc}") from exc
    if resolved.suffix.casefold() not in VALID_CLIP_SUFFIXES:
        raise RenderError("Renderer clip must be MP4, WebM, MOV, or MKV.")
    if resolved.stat().st_size > MAX_CLIP_BYTES:
        raise RenderError("Renderer clip exceeds the 2 GiB input size limit.")
    return resolved


def _validate_output_size(width: int, height: int) -> None:
    if (
        not 360 <= width <= 3840
        or not 360 <= height <= 3840
        or width % 2
        or height % 2
        or not (width * 9 == height * 16 or width * 16 == height * 9)
    ):
        raise ValueError(
            "Video dimensions must be even, between 360 and 3840, and use 16:9 or 9:16."
        )


def normalization_command(
    ffmpeg: str,
    source: Path,
    destination: Path,
    fps: int,
    width: int = VIDEO_WIDTH,
    height: int = VIDEO_HEIGHT,
) -> list[str]:
    if not 12 <= fps <= 60:
        raise ValueError("Frame rate must be between 12 and 60 fps.")
    _validate_output_size(width, height)
    return [
        ffmpeg,
        "-hide_banner",
        "-loglevel",
        "error",
        "-y",
        "-i",
        str(source),
        "-vf",
        (
            f"scale={width}:{height}:"
            "force_original_aspect_ratio=decrease,"
            f"pad={width}:{height}:(ow-iw)/2:(oh-ih)/2,"
            f"setsar=1,fps={fps},format=yuv420p"
        ),
        "-an",
        "-c:v",
        "libx264",
        "-pix_fmt",
        "yuv420p",
        "-color_range",
        "tv",
        "-colorspace",
        "bt709",
        "-color_primaries",
        "bt709",
        "-color_trc",
        "bt709",
        "-preset",
        "veryfast",
        "-crf",
        "20",
        "-movflags",
        "+faststart",
        str(destination),
    ]


def concat_command(ffmpeg: str, concat_file: Path, output: Path) -> list[str]:
    return [
        ffmpeg,
        "-hide_banner",
        "-loglevel",
        "error",
        "-y",
        "-f",
        "concat",
        "-safe",
        "1",
        "-i",
        str(concat_file),
        "-c",
        "copy",
        "-movflags",
        "+faststart",
        str(output),
    ]


def normalize_clip(
    ffmpeg: str,
    source: Path,
    destination: Path,
    fps: int,
    allowed_root: Path,
    width: int = VIDEO_WIDTH,
    height: int = VIDEO_HEIGHT,
) -> Path:
    valid_source = validate_clip(source, allowed_root)
    target = resolve_under(allowed_root, destination.relative_to(allowed_root).as_posix())
    _run(normalization_command(ffmpeg, valid_source, target, fps, width, height))
    return validate_clip(target, allowed_root)


def stitch_clips(
    ffmpeg: str, clips: list[Path], output: Path, job_root: Path
) -> Path:
    if not clips:
        raise RenderError("No rendered clips are available to stitch.")
    job_root = job_root.resolve()
    normalized: list[Path] = []
    for clip in clips:
        valid = validate_clip(clip, job_root)
        if valid.parent != job_root:
            raise RenderError("Normalized clips must be direct children of the job root.")
        if not re.fullmatch(r"normalized_[0-9]{2}\.mp4", valid.name):
            raise RenderError("Normalized clip names must use the safe generated format.")
        normalized.append(valid)
    if output.resolve().parent != job_root:
        raise RenderError("Final video output must be inside the job root.")

    concat_file = resolve_under(job_root, "concat.txt")
    concat_file.write_text(
        "".join(f"file '{clip.name}'\n" for clip in normalized),
        encoding="utf-8",
    )
    _run(concat_command(ffmpeg, concat_file, output), cwd=job_root)
    return validate_clip(output, job_root)


def _font(size: int) -> ImageFont.ImageFont:
    candidates = [
        Path(r"C:\Windows\Fonts\segoeui.ttf"),
        Path(r"C:\Windows\Fonts\arial.ttf"),
        Path("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"),
        Path("/usr/share/fonts/truetype/liberation2/LiberationSans-Regular.ttf"),
    ]
    for candidate in candidates:
        if candidate.is_file():
            try:
                return ImageFont.truetype(str(candidate), size=size)
            except OSError:
                continue
    return ImageFont.load_default()


def create_static_card(
    shot: Shot,
    output: Path,
    width: int = VIDEO_WIDTH,
    height: int = VIDEO_HEIGHT,
) -> Path:
    _validate_output_size(width, height)
    image = Image.new("RGB", (width, height), "#101827")
    draw = ImageDraw.Draw(image)
    margin = max(32, min(width, height) // 18)
    draw.rounded_rectangle(
        (margin, margin, width - margin, height - margin),
        radius=margin,
        fill="#1b2a41",
    )
    inset = max(18, margin // 2)
    draw.rounded_rectangle(
        (margin + inset, margin + inset, width - margin - inset, height - margin - inset),
        radius=inset,
        outline="#53d6c2",
        width=max(3, min(width, height) // 270),
    )

    title = shot.on_screen_text[0] if shot.on_screen_text else shot.id.replace("-", " ").title()
    scale = min(width, height) / 1080
    title_font = _font(round(70 * scale))
    body_font = _font(round(32 * scale))
    title_lines = textwrap.wrap(title, width=22)[:4]
    line_height = round(90 * scale)
    y = (height - (len(title_lines) * line_height + round(110 * scale))) // 2
    for line in title_lines:
        bounds = draw.textbbox((0, 0), line, font=title_font)
        draw.text(
            ((width - (bounds[2] - bounds[0])) / 2, y),
            line,
            font=title_font,
            fill="#f7fafc",
        )
        y += line_height
    label = "STATIC FALLBACK CARD"
    bounds = draw.textbbox((0, 0), label, font=body_font)
    draw.text(
        ((width - (bounds[2] - bounds[0])) / 2, y + round(18 * scale)),
        label,
        font=body_font,
        fill="#53d6c2",
    )
    output.parent.mkdir(parents=True, exist_ok=True)
    image.save(output, format="PNG")
    return output


def render_static_card(
    ffmpeg: str,
    shot: Shot,
    fps: int,
    job_root: Path,
    destination: Path,
    width: int = VIDEO_WIDTH,
    height: int = VIDEO_HEIGHT,
) -> Path:
    frame = create_static_card(
        shot, resolve_under(job_root, f"{shot.id}-card.png"), width, height
    )
    duration = shot.duration_seconds
    command = [
        ffmpeg,
        "-hide_banner",
        "-loglevel",
        "error",
        "-y",
        "-loop",
        "1",
        "-framerate",
        str(fps),
        "-i",
        str(frame),
        "-t",
        f"{duration:.3f}",
        "-vf",
        f"fps={fps},format=yuv420p",
        "-an",
        "-c:v",
        "libx264",
        "-preset",
        "veryfast",
        "-crf",
        "20",
        "-movflags",
        "+faststart",
        str(destination),
    ]
    _run(command)
    return validate_clip(destination, job_root)


def remotion_command(
    node: str,
    cli: Path,
    entry: Path,
    output: Path,
    props: Path,
    shot: Shot,
    fps: int,
    browser_executable: str | None = None,
    width: int = VIDEO_WIDTH,
    height: int = VIDEO_HEIGHT,
) -> list[str]:
    _validate_output_size(width, height)
    command = [
        node,
        str(cli),
        "render",
        str(entry),
        "GenericShotLandscape" if width > height else "GenericShot",
        str(output),
        "--props",
        str(props),
        "--fps",
        str(fps),
        "--duration",
        str(max(1, round(shot.duration_seconds * fps))),
        "--codec",
        "h264",
        "--overwrite=false",
    ]
    if browser_executable:
        command.extend(["--browser-executable", browser_executable])
    return command


def mux_narration_command(
    ffmpeg: str,
    video: Path,
    audio: Path,
    destination: Path,
    duration_seconds: float,
) -> list[str]:
    if duration_seconds <= 0:
        raise ValueError("Video duration must be positive.")
    return [
        ffmpeg,
        "-hide_banner",
        "-loglevel",
        "error",
        "-y",
        "-i",
        str(video),
        "-i",
        str(audio),
        "-map",
        "0:v:0",
        "-map",
        "1:a:0",
        "-c:v",
        "copy",
        "-c:a",
        "aac",
        "-b:a",
        "128k",
        "-af",
        "apad",
        "-t",
        f"{duration_seconds:.3f}",
        "-movflags",
        "+faststart",
        str(destination),
    ]


def _srt_timestamp(seconds: float) -> str:
    milliseconds = round(seconds * 1000)
    hours, remainder = divmod(milliseconds, 3_600_000)
    minutes, remainder = divmod(remainder, 60_000)
    whole_seconds, milliseconds = divmod(remainder, 1000)
    return (
        f"{hours:02}:{minutes:02}:{whole_seconds:02},"
        f"{milliseconds:03}"
    )


def write_captions(plan: VideoPlan, destination: Path) -> Path:
    timestamp = 0.0
    lines: list[str] = []
    index = 1
    for shot in plan.shots:
        text = shot.narration.strip() or " ".join(shot.on_screen_text).strip()
        end = timestamp + shot.duration_seconds
        if text:
            lines.extend(
                [
                    str(index),
                    f"{_srt_timestamp(timestamp)} --> {_srt_timestamp(end)}",
                    text.replace("\r", " ").replace("\n", " "),
                    "",
                ]
            )
            index += 1
        timestamp = end
    destination.write_text("\n".join(lines), encoding="utf-8")
    return destination


def write_youtube_review_package(
    job_root: Path,
    plan: VideoPlan,
    assets: list[AssetRecord],
    video_path: Path,
) -> Path:
    sources = [
        {
            "source_id": source.source_id,
            "title": source.title,
            "url": source.url,
            "retrieved_at": source.retrieved_at.isoformat(),
            "verified_by_user": source.verified_by_user,
        }
        for source in plan.research_sources
    ]
    claims = [
        claim.model_dump(mode="json") for claim in plan.fact_claims
    ]
    package = {
        "status": "needs-human-review",
        "video": str(video_path),
        "title": plan.title,
        "description": plan.script,
        "aspect_ratio": "16:9" if plan.width > plan.height else "9:16",
        "width": plan.width,
        "height": plan.height,
        "fps": plan.fps,
        "sources": sources,
        "fact_claims": claims,
        "assets": [asset.model_dump(mode="json") for asset in assets],
        "youtube": {
            "upload_integration": "not implemented; manual upload only",
            "privacy_recommendation": "private until a team member approves",
            "public_upload_enabled": False,
            "ai_disclosure": (
                "Review current YouTube disclosure rules and disclose synthetic "
                "content when required."
            ),
        },
    }
    path = resolve_under(job_root, "youtube_review_package.json")
    path.write_text(json.dumps(package, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    checklist = [
        "# Human review required before upload",
        "",
        "- [ ] Watch the full render and confirm captions, sound, and framing.",
        "- [ ] Check every factual claim against the cited source pages.",
        "- [ ] Confirm every asset license, credit, and usage approval.",
        "- [ ] Confirm no real person's face or voice is used without permission.",
        "- [ ] Review YouTube's current AI disclosure and Terms requirements.",
        "- [ ] If uploading manually, start with Private; do not publish automatically.",
        "- [ ] Record the reviewer, decision, and any edits before public release.",
        "",
        "No YouTube upload or publishing action was performed by this application.",
    ]
    resolve_under(job_root, "human_review_checklist.md").write_text(
        "\n".join(checklist) + "\n", encoding="utf-8"
    )
    return path


def _remotion_browser_executable(settings: Settings) -> str | None:
    configured = settings.remotion_browser_executable
    browser: Path | None = Path(configured).expanduser() if configured else None
    if browser is None and os.name == "nt":
        browser_root = (
            settings.remotion_root
            / "node_modules"
            / ".remotion"
            / "chrome-headless-shell"
        )
        matches = [
            version / "win64" / "chrome-headless-shell-win64"
            / "chrome-headless-shell.exe"
            for version in browser_root.glob("*")
            if (
                version
                / "win64"
                / "chrome-headless-shell-win64"
                / "chrome-headless-shell.exe"
            ).is_file()
        ]
        browser = max(matches, key=lambda path: path.stat().st_mtime) if matches else None
    if browser is None:
        return None
    if not browser.is_file():
        raise RenderError(
            "REMOTION_BROWSER_EXECUTABLE does not point to an existing file."
        )

    executable = str(browser.resolve())
    if os.name == "nt" and len(executable) >= 260:
        import ctypes

        buffer = ctypes.create_unicode_buffer(32768)
        length = ctypes.windll.kernel32.GetShortPathNameW(
            executable, buffer, len(buffer)
        )
        if not length or length >= len(buffer) or len(buffer.value) >= 260:
            raise RenderError(
                "The Remotion browser path exceeds Windows MAX_PATH and has no "
                "usable short path. Set REMOTION_BROWSER_EXECUTABLE to a shorter "
                "browser path or move the project to a shorter folder."
            )
        executable = buffer.value
    return executable


def render_remotion(
    settings: Settings,
    shot: Shot,
    fps: int,
    job_root: Path,
    destination: Path,
    width: int = VIDEO_WIDTH,
    height: int = VIDEO_HEIGHT,
) -> Path:
    cli = settings.remotion_root / "node_modules" / "@remotion" / "cli" / "remotion-cli.js"
    entry = settings.remotion_root / "src" / "index.tsx"
    if not settings.node or not cli.is_file() or not entry.is_file():
        raise RenderError(
            "Remotion is not installed. Run `npm ci` in the remotion directory."
        )
    props_path = resolve_under(job_root, f"{shot.id}-props.json")
    props: dict[str, object] = {
        "shotId": shot.id,
        "stage": shot.stage.value,
        "cameraMove": shot.camera_move.value,
        "title": shot.on_screen_text[0]
        if shot.on_screen_text
        else shot.id.replace("-", " ").title(),
        "caption": shot.narration or "",
        "onScreenText": shot.on_screen_text,
        "designNotes": shot.design_notes,
        "assetDataUrl": "",
    }
    if shot.asset_id:
        try:
            asset, asset_path = find_approved_asset(
                settings.asset_root, shot.asset_id
            )
        except AssetError as exc:
            raise RenderError(str(exc)) from exc
        mime = {
            ".jpg": "image/jpeg",
            ".jpeg": "image/jpeg",
            ".png": "image/png",
            ".webp": "image/webp",
        }[asset_path.suffix.casefold()]
        encoded = base64.b64encode(asset_path.read_bytes()).decode("ascii")
        props["assetDataUrl"] = f"data:{mime};base64,{encoded}"
    props_path.write_text(
        json.dumps(props, ensure_ascii=False),
        encoding="utf-8",
    )
    _run(
        remotion_command(
            settings.node,
            cli,
            entry,
            destination,
            props_path,
            shot,
            fps,
            _remotion_browser_executable(settings),
            width,
            height,
        ),
        cwd=settings.remotion_root,
    )
    return validate_clip(destination, job_root)


async def render_one_shot(
    shot: Shot,
    fps: int,
    job_root: Path,
    settings: Settings,
    ollama: OllamaClient,
    skill_text: str,
    approve: Callable[[str, dict[str, object], dict[str, object]], Awaitable[bool]],
    width: int = VIDEO_WIDTH,
    height: int = VIDEO_HEIGHT,
) -> ShotRenderResult:
    requested = shot.renderer.value
    source: Path | None = None
    actual = ""
    reason: str | None = None
    outcome = "rendered"

    if shot.renderer in {Renderer.ANICRAFT, Renderer.EFFECTCRAFT}:
        product = product_config(settings, shot.renderer.value)
        read_root = resolve_under(job_root, shot.id, "input")
        write_root = resolve_under(job_root, shot.id, "mcp-output")
        read_root.mkdir(parents=True, exist_ok=False)
        write_root.mkdir(parents=True, exist_ok=False)
        try:
            source = await render_mcp_shot(
                product,
                settings,
                ollama,
                shot,
                read_root,
                write_root,
                skill_text,
                approve,
                fps,
                width,
                height,
            )
            actual = shot.renderer.value
        except ApprovalDenied:
            raise
        except (MCPIntegrationError, RenderError, OSError, ValueError) as exc:
            reason = str(exc)
            outcome = "fallback"

    if source is None and shot.renderer == Renderer.REMOTION:
        try:
            source = await asyncio.to_thread(
                render_remotion,
                settings,
                shot,
                fps,
                job_root,
                resolve_under(job_root, f"{shot.id}-renderer.mp4"),
                width,
                height,
            )
            actual = "remotion"
        except (RenderError, OSError, ValueError) as exc:
            reason = str(exc)
            outcome = "fallback"

    if source is None and shot.renderer != Renderer.REMOTION:
        try:
            source = await asyncio.to_thread(
                render_remotion,
                settings,
                shot,
                fps,
                job_root,
                resolve_under(job_root, f"{shot.id}-renderer.mp4"),
                width,
                height,
            )
            actual = "remotion-fallback"
        except (RenderError, OSError, ValueError) as exc:
            reason = "; ".join(part for part in (reason, str(exc)) if part)
            outcome = "fallback"

    if source is None:
        if not settings.ffmpeg:
            raise RenderError(
                "FFmpeg is unavailable; no renderer could produce a fallback clip."
            )
        source = await asyncio.to_thread(
            render_static_card,
            settings.ffmpeg,
            shot,
            fps,
            job_root,
            resolve_under(job_root, f"{shot.id}-static-card.mp4"),
            width,
            height,
        )
        actual = "ffmpeg-static-card"
        reason = "; ".join(
            part for part in (reason, "Produced a basic static text card.") if part
        )
        outcome = "fallback"

    return ShotRenderResult(
        shot_id=shot.id,
        requested_renderer=requested,
        actual_renderer=actual,
        status=outcome,
        reason=reason,
        path=str(source),
    )


async def render_plan(
    plan: VideoPlan,
    job_id: str,
    settings: Settings,
    ollama: OllamaClient,
    skill_text: str,
    approve: Callable[[str, dict[str, object], dict[str, object]], Awaitable[bool]],
    include_narration: bool = True,
    sources_approved: bool = False,
    is_cancelled: Callable[[], bool] | None = None,
    progress: Callable[[str], None] | None = None,
) -> RenderReport:
    def check_cancelled() -> None:
        if is_cancelled and is_cancelled():
            raise RenderCancelled(
                "Render cancelled between processing steps; completed intermediates remain in the job folder."
            )

    check_cancelled()
    validate_plan_for_render(plan, sources_approved=sources_approved)
    if not settings.ffmpeg:
        raise RenderError("FFmpeg is required to normalize and stitch video clips.")

    job_root = resolve_under(settings.output_root, "jobs", job_id)
    job_root.mkdir(parents=True, exist_ok=False)
    effective_plan = plan
    narration_text = " ".join(
        shot.narration.strip() for shot in plan.shots if shot.narration.strip()
    ).strip() or plan.script.strip()
    voiceover: dict[str, str | float | None] = {
        "status": "not_requested",
        "voice": None,
        "duration_seconds": None,
        "reason": None,
    }
    narration_path: Path | None = None
    if include_narration and narration_text:
        try:
            narration_path, voice_name, narration_duration = await asyncio.to_thread(
                generate_narration,
                narration_text,
                resolve_under(job_root, "narration.wav"),
                settings.speech_voice,
            )
            planned_duration = sum(shot.duration_seconds for shot in plan.shots)
            required_duration = narration_duration + 0.35
            if required_duration > planned_duration:
                extension = required_duration - planned_duration
                last_shot = plan.shots[-1]
                new_duration = last_shot.duration_seconds + extension
                if new_duration > 120:
                    raise SpeechError(
                        "Narration is too long for the final scene's maximum duration."
                    )
                effective_plan = plan.model_copy(
                    update={
                        "shots": [
                            *plan.shots[:-1],
                            last_shot.model_copy(
                                update={"duration_seconds": new_duration}
                            ),
                        ]
                    }
                )
            voiceover = {
                "status": "generated",
                "voice": voice_name,
                "duration_seconds": round(narration_duration, 2),
                "reason": None,
            }
        except SpeechError as exc:
            voiceover = {
                "status": "failed",
                "voice": None,
                "duration_seconds": None,
                "reason": str(exc),
            }
    elif include_narration:
        voiceover = {
            "status": "skipped",
            "voice": None,
            "duration_seconds": None,
            "reason": "The storyboard contains no narration text.",
        }

    check_cancelled()
    (job_root / "storyboard.json").write_text(
        effective_plan.model_dump_json(indent=2), encoding="utf-8"
    )
    write_captions(effective_plan, resolve_under(job_root, "captions.srt"))

    assets_by_id: dict[str, AssetRecord] = {}
    for shot in effective_plan.shots:
        if shot.asset_id:
            try:
                asset, _ = find_approved_asset(settings.asset_root, shot.asset_id)
            except AssetError as exc:
                raise RenderError(str(exc)) from exc
            assets_by_id[asset.asset_id] = asset
    write_asset_manifest(
        resolve_under(job_root, "asset_manifest.json"),
        list(assets_by_id.values()),
    )

    results: list[ShotRenderResult] = []
    normalized_clips: list[Path] = []
    for index, shot in enumerate(effective_plan.shots):
        check_cancelled()
        if progress:
            progress(
                f"Rendering shot {index + 1}/{len(effective_plan.shots)} "
                f"({shot.id}) with {shot.renderer.value}."
            )
        result = await render_one_shot(
            shot,
            effective_plan.fps,
            job_root,
            settings,
            ollama,
            skill_text,
            approve,
            effective_plan.width,
            effective_plan.height,
        )
        results.append(result)
        check_cancelled()
        normalized = resolve_under(job_root, f"normalized_{index:02d}.mp4")
        normalized_clips.append(
            await asyncio.to_thread(
                normalize_clip,
                settings.ffmpeg,
                Path(result.path),
                normalized,
                effective_plan.fps,
                job_root,
                effective_plan.width,
                effective_plan.height,
            )
        )

    check_cancelled()
    final = resolve_under(job_root, "final.mp4")
    if progress:
        progress("Stitching normalized clips with FFmpeg.")
    await asyncio.to_thread(
        stitch_clips, settings.ffmpeg, normalized_clips, final, job_root
    )
    check_cancelled()
    if narration_path is not None:
        muxed = resolve_under(job_root, "final-with-narration.mp4")
        try:
            await asyncio.to_thread(
                _run,
                mux_narration_command(
                    settings.ffmpeg,
                    final,
                    narration_path,
                    muxed,
                    sum(shot.duration_seconds for shot in effective_plan.shots),
                )
            )
            await asyncio.to_thread(validate_clip, muxed, job_root)
            os.replace(muxed, final)
            voiceover["status"] = "included"
        except (RenderError, OSError, ValueError) as exc:
            voiceover["status"] = "failed"
            voiceover["reason"] = f"Narration was generated but not muxed: {exc}"

    check_cancelled()
    review_package = write_youtube_review_package(
        job_root,
        effective_plan,
        list(assets_by_id.values()),
        final,
    )
    report_status = (
        "completed"
        if all(result.status == "rendered" for result in results)
        and voiceover["status"] not in {"failed", "skipped"}
        else "completed_with_fallbacks"
    )
    return RenderReport(
        job_id,
        report_status,
        str(final),
        results,
        voiceover,
        str(review_package),
    )
