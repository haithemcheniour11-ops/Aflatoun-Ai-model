from __future__ import annotations

import os
import shutil
import ipaddress
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import urlsplit

from .security import DEFAULT_ALLOWED_UI_ORIGINS, parse_allowed_origins


REPOSITORY_ROOT = Path(__file__).resolve().parents[2]


def _base_url(value: str) -> str:
    parsed = urlsplit(value)
    if (
        parsed.scheme not in {"http", "https"}
        or not parsed.hostname
        or parsed.username
        or parsed.password
        or parsed.query
        or parsed.fragment
    ):
        raise ValueError(
            "OLLAMA_BASE_URL must be an HTTP(S) base URL without credentials, "
            "query parameters, or a fragment."
        )
    if not _is_loopback_hostname(parsed.hostname):
        raise ValueError(
            "OLLAMA_BASE_URL must point to this computer's loopback interface; "
            "cloud and remote model endpoints are not allowed."
        )
    return value.rstrip("/")


def _is_loopback_hostname(hostname: str) -> bool:
    try:
        return ipaddress.ip_address(hostname).is_loopback
    except ValueError:
        return hostname.casefold() == "localhost"


def _configured_path(value: str, default: Path) -> Path:
    configured = Path(value).expanduser() if value else default
    if not configured.is_absolute():
        configured = REPOSITORY_ROOT / configured
    return configured.resolve()


def find_effectcraft_cli() -> str | None:
    configured = os.getenv("EFFECTCRAFT_CLI", "").strip()
    if configured:
        return configured
    on_path = shutil.which("effectcraft-cli")
    if on_path:
        return on_path
    candidates: list[Path] = []
    local_app_data = os.getenv("LOCALAPPDATA", "").strip()
    if local_app_data:
        candidates.append(
            Path(local_app_data)
            / "Programs"
            / "ArtCraft"
            / "EffectCraft"
            / "effectcraft-cli.exe"
        )
    program_files = os.getenv("ProgramFiles", r"C:\Program Files")
    candidates.append(
        Path(program_files) / "ArtCraft" / "EffectCraft" / "effectcraft-cli.exe"
    )
    return next((str(path) for path in candidates if path.is_file()), None)


@dataclass(frozen=True)
class Settings:
    ollama_base_url: str
    ollama_model: str
    vision_model: str
    output_root: Path
    asset_root: Path
    remotion_root: Path
    remotion_browser_executable: str | None
    speech_voice: str | None
    allow_web_assets: bool
    ffmpeg: str | None
    ffprobe: str | None
    node: str | None
    anicraft_cli: str | None
    effectcraft_cli: str | None
    allowed_ui_origins: tuple[str, ...] = DEFAULT_ALLOWED_UI_ORIGINS

    @classmethod
    def from_env(cls) -> "Settings":
        model = os.getenv("OLLAMA_MODEL", "granite4.2:3b").strip()
        if not model:
            raise ValueError("OLLAMA_MODEL must not be empty.")
        vision_model = os.getenv("OLLAMA_VISION_MODEL", "moondream:1.8b").strip()
        if not vision_model:
            raise ValueError("OLLAMA_VISION_MODEL must not be empty.")
        web_assets_value = os.getenv("ALLOW_WEB_ASSETS", "false").strip().casefold()
        if web_assets_value not in {"true", "false"}:
            raise ValueError("ALLOW_WEB_ASSETS must be true or false.")
        anicraft = os.getenv("ANICRAFT_CLI", "").strip() or shutil.which(
            "anicraft-cli"
        )
        if not anicraft and os.name == "nt":
            installed = Path(r"C:\Program Files\ArtCraft\AniCraft\anicraft-cli.exe")
            if installed.is_file():
                anicraft = str(installed)

        return cls(
            ollama_base_url=_base_url(
                os.getenv("OLLAMA_BASE_URL", "http://127.0.0.1:11434")
            ),
            ollama_model=model,
            vision_model=vision_model,
            output_root=_configured_path(
                os.getenv("VIDEO_OUTPUT_DIR", ""),
                REPOSITORY_ROOT / "output",
            ),
            asset_root=_configured_path(
                os.getenv("VIDEO_ASSET_DIR", ""),
                REPOSITORY_ROOT / "output" / "assets",
            ),
            remotion_root=_configured_path(
                os.getenv("REMOTION_PROJECT_DIR", ""),
                REPOSITORY_ROOT / "remotion",
            ),
            remotion_browser_executable=os.getenv(
                "REMOTION_BROWSER_EXECUTABLE", ""
            ).strip()
            or None,
            speech_voice=os.getenv("WINDOWS_SPEECH_VOICE", "").strip() or None,
            allow_web_assets=web_assets_value == "true",
            ffmpeg=os.getenv("FFMPEG_PATH", "").strip() or shutil.which("ffmpeg"),
            ffprobe=os.getenv("FFPROBE_PATH", "").strip() or shutil.which("ffprobe"),
            node=os.getenv("NODE_PATH", "").strip() or shutil.which("node"),
            anicraft_cli=anicraft,
            effectcraft_cli=find_effectcraft_cli(),
            allowed_ui_origins=parse_allowed_origins(
                os.getenv("APP_ALLOWED_ORIGINS", "")
            ),
        )


def resolve_under(root: Path, *parts: str) -> Path:
    resolved_root = root.expanduser().resolve()
    target = resolved_root.joinpath(*parts).resolve()
    try:
        target.relative_to(resolved_root)
    except ValueError as exc:
        raise ValueError("The requested path escapes its allowed root.") from exc
    return target


def ensure_nonempty_file(path: Path, allowed_root: Path) -> Path:
    resolved_root = allowed_root.resolve()
    resolved = path.resolve(strict=True)
    try:
        resolved.relative_to(resolved_root)
    except ValueError as exc:
        raise ValueError("The media file is outside its allowed output root.") from exc
    if not resolved.is_file() or resolved.stat().st_size <= 0:
        raise ValueError("The media file is missing or empty.")
    return resolved
