from __future__ import annotations

import asyncio
import base64
import binascii
import json
import logging
import os
import platform
import shutil
import subprocess
import tempfile
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, ConfigDict, Field

from video_assistant.analytics import AnalyticsError, analyze_analytics_csv
from video_assistant.assets import (
    AssetCandidate,
    AssetError,
    download_commons_asset,
    find_asset,
    read_asset_manifest,
    save_asset_manifest,
    search_commons_images,
    store_asset_bytes,
)
from video_assistant.mcp_adapter import (
    MCPIntegrationError,
    discover_product_tools,
    product_config,
)
from video_assistant.models import (
    ClarificationRequired,
    ResearchSource,
    VideoPlan,
    validate_plan_for_render,
)
from video_assistant.ollama import (
    OllamaClient,
    OllamaError,
    parameter_count,
    validate_local_model,
    validate_local_vision_model,
)
from video_assistant.research import ResearchError, search_wikipedia
from video_assistant.renderers import (
    ApprovalDenied,
    RenderCancelled,
    RenderError,
    render_plan,
)
from video_assistant.security import parse_allowed_origins, request_is_local
from video_assistant.settings import REPOSITORY_ROOT, Settings, resolve_under
from video_assistant.speech import SpeechError, installed_voices


load_dotenv(REPOSITORY_ROOT / ".env", override=False)
logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
logger = logging.getLogger("replay-content-studio")

_allowed_ui_origins = parse_allowed_origins(os.getenv("APP_ALLOWED_ORIGINS", ""))
app = FastAPI(
    title="REPLAY AI Content Studio",
    description=(
        "A loopback-only local research, script, and video production assistant. "
        "Configure trusted loopback UI origins with APP_ALLOWED_ORIGINS."
    ),
    version="1.0.0",
)
app.add_middleware(
    CORSMiddleware,
    allow_origins=list(_allowed_ui_origins),
    allow_methods=["GET", "POST"],
    allow_headers=["Content-Type"],
    allow_credentials=False,
    max_age=600,
)
app.mount(
    "/static",
    StaticFiles(directory=REPOSITORY_ROOT / "src" / "static"),
    name="static",
)


@app.middleware("http")
async def enforce_loopback_access(request, call_next):
    client_host = request.client.host if request.client else None
    if not request_is_local(
        client_host,
        request.headers.get("host"),
        request.headers.get("origin"),
        _allowed_ui_origins,
    ):
        return JSONResponse(
            status_code=403,
            content={
                "detail": (
                    "This service accepts loopback clients and explicitly "
                    "configured loopback UI origins only."
                )
            },
        )
    return await call_next(request)


class PlanRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    brief: str = Field(min_length=1, max_length=12000)
    sources: list[ResearchSource] = Field(default_factory=list, max_length=12)


class RenderRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    plan: VideoPlan
    approved: bool
    sources_approved: bool = False
    include_narration: bool = True


class ResearchRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    query: str = Field(min_length=1, max_length=200)


class AssetSearchRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    query: str = Field(min_length=1, max_length=160)
    limit: int = Field(default=6, ge=1, le=8)


class AssetImportRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    data_base64: str = Field(min_length=1, max_length=14_000_000)
    candidate: AssetCandidate
    rights_confirmed: bool = False


class AssetDownloadRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    candidate: AssetCandidate


class ImageAnalysisRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    scene_description: str = Field(default="", max_length=1000)


class AssetReviewRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    human_caption: str = Field(default="", max_length=1000)
    approve_usage: bool = False


class AnalyticsImportRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    csv_text: str = Field(min_length=1, max_length=2_097_152)


class ToolApprovalRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    request_id: str = Field(min_length=1, max_length=64)
    approved: bool


class JobState:
    def __init__(self, job_id: str) -> None:
        self.id = job_id
        self.status = "queued"
        self.message = "Render queued."
        self.pending_action: dict[str, Any] | None = None
        self.report: dict[str, Any] | None = None
        self.error: str | None = None
        self.future: asyncio.Future[bool] | None = None
        self.approval_request_id: str | None = None
        self.cancel_requested = False
        self.events: list[dict[str, str]] = []

    def snapshot(self) -> dict[str, Any]:
        return {
            "job_id": self.id,
            "status": self.status,
            "message": self.message,
            "pending_action": self.pending_action,
            "report": self.report,
            "error": self.error,
            "cancel_requested": self.cancel_requested,
            "events": self.events[-30:],
        }


_jobs: dict[str, JobState] = {}
_tasks: dict[str, asyncio.Task[None]] = {}


def _settings() -> Settings:
    try:
        return Settings.from_env()
    except ValueError as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc


def _skill_text() -> str:
    path = (
        REPOSITORY_ROOT
        / ".agents"
        / "skills"
        / "replay-content-studio"
        / "SKILL.md"
    )
    try:
        return path.read_text(encoding="utf-8")
    except OSError as exc:
        raise RuntimeError(f"Cannot load the local content studio skill at {path}.") from exc


def _anicraft_skill_text() -> str:
    path = REPOSITORY_ROOT / ".agents" / "skills" / "anicraft-whiteboard" / "SKILL.md"
    try:
        return path.read_text(encoding="utf-8")
    except OSError as exc:
        raise RuntimeError(f"Cannot load the preserved Anicraft skill at {path}.") from exc


def _renderer_skill_text() -> str:
    return _skill_text() + "\n\n" + _anicraft_skill_text()


def _log_event(settings: Settings, job_id: str, event: str) -> None:
    log_path = resolve_under(settings.output_root, "logs", "jobs.jsonl")
    log_path.parent.mkdir(parents=True, exist_ok=True)
    record = {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "job_id": job_id,
        "event": event,
    }
    with log_path.open("a", encoding="utf-8") as stream:
        stream.write(json.dumps(record, ensure_ascii=False) + "\n")


def _binary_check(path: str | None, args: list[str]) -> dict[str, Any]:
    if not path:
        return {"available": False, "version": None}
    try:
        result = subprocess.run(
            [path, *args],
            capture_output=True,
            text=True,
            timeout=10,
            check=False,
        )
    except (OSError, subprocess.TimeoutExpired):
        return {"available": False, "version": None}
    if result.returncode != 0:
        return {"available": False, "version": None}
    first_line = (result.stdout or result.stderr).splitlines()
    return {
        "available": True,
        "version": first_line[0] if first_line else "version command succeeded",
    }


def _model_report(
    client: OllamaClient,
    models: list[Any],
    model_name: str,
    required_capability: str | None = None,
) -> dict[str, Any]:
    installed = any(
        isinstance(item, dict)
        and item.get("name") in {model_name, f"{model_name}:latest"}
        for item in models
    )
    if not installed:
        return {
            "status": "not_installed",
            "model": model_name,
            "parameter_count": None,
            "within_limit": False,
            "capabilities": [],
        }
    try:
        show = client.show_model(model_name)
    except OllamaError as exc:
        return {
            "status": "unavailable",
            "model": model_name,
            "parameter_count": None,
            "within_limit": False,
            "capabilities": [],
            "message": str(exc),
        }
    count = parameter_count(show)
    try:
        vision_counts = (
            validate_local_vision_model(show, model_name)
            if required_capability == "vision"
            else None
        )
        if required_capability != "vision":
            validate_local_model(show, required_capability)
    except OllamaError as exc:
        return {
            "status": "ineligible",
            "model": model_name,
            "parameter_count": count,
            "within_limit": count is not None and count <= 4_000_000_000,
            "capabilities": show.get("capabilities", []),
            "message": str(exc),
        }
    model_info = show.get("model_info", {})
    details = show.get("details", {})
    return {
        "status": "available",
        "model": model_name,
        "parameter_count": count,
        "within_limit": True,
        "capabilities": show.get("capabilities", []),
        **(
            {
                "base_parameter_count": vision_counts["base_parameters"],
                "projector_parameter_count_reported": vision_counts[
                    "projector_parameters_reported"
                ],
                "approx_total_parameter_count": vision_counts[
                    "total_parameters_approx"
                ],
            }
            if vision_counts is not None
            else {}
        ),
        "license": (
            model_info.get("general.license")
            if isinstance(model_info, dict)
            else None
        ),
        "quantization": (
            details.get("quantization_level")
            if isinstance(details, dict)
            else None
        ),
    }


async def _mcp_diagnostics(
    settings: Settings, product_key: str
) -> dict[str, Any]:
    product = product_config(settings, product_key)
    if not product.command:
        return {
            "status": "unavailable",
            "command_found": False,
            "tools": [],
            "message": f"{product.label} CLI is not installed or configured.",
        }
    try:
        with tempfile.TemporaryDirectory(prefix=f"granite-{product_key}-diagnostics-") as temp:
            root = Path(temp)
            read_root = root / "read"
            write_root = root / "write"
            read_root.mkdir()
            write_root.mkdir()
            tools = await asyncio.wait_for(
                discover_product_tools(product, read_root, write_root),
                timeout=30,
            )
        return {
            "status": "available" if tools else "no_tools",
            "command_found": True,
            "tools": tools,
            "message": (
                f"Discovered {len(tools)} live MCP tool(s). "
                "Diagnostics did not call any tools."
            ),
        }
    except (MCPIntegrationError, asyncio.TimeoutError, OSError) as exc:
        return {
            "status": "unverified",
            "command_found": True,
            "tools": [],
            "message": str(exc),
        }


@app.get("/")
def root() -> FileResponse:
    return FileResponse(REPOSITORY_ROOT / "src" / "static" / "index.html")


@app.get("/api/diagnostics")
async def diagnostics() -> dict[str, Any]:
    settings = _settings()
    python_check = {
        "available": True,
        "version": platform.python_version(),
    }
    result: dict[str, Any] = {
        "mode": "local",
        "model_limit_parameters": 4_000_000_000,
        "python": python_check,
        "ollama": {"status": "unavailable"},
        "ffmpeg": _binary_check(settings.ffmpeg, ["-version"]),
        "ffprobe": _binary_check(settings.ffprobe, ["-version"]),
        "node": _binary_check(settings.node, ["--version"]),
        "remotion": {
            "installed": (
                settings.remotion_root
                / "node_modules"
                / "@remotion"
                / "cli"
                / "remotion-cli.js"
            ).is_file()
        },
        "anicraft": {"status": "unverified", "tools": []},
        "effectcraft": {"status": "unavailable", "tools": []},
        "asset_mode": "licensed-web" if settings.allow_web_assets else "local-only",
        "youtube": {
            "status": "manual-only",
            "public_upload_enabled": False,
        },
    }
    disk_path = settings.output_root
    while not disk_path.exists() and disk_path != disk_path.parent:
        disk_path = disk_path.parent
    usage = shutil.disk_usage(disk_path)
    result["disk"] = {
        "path": str(disk_path),
        "free_bytes": usage.free,
        "free_gib": round(usage.free / (1024**3), 2),
    }
    try:
        voices = await asyncio.to_thread(installed_voices)
        result["speech"] = {
            "status": "available" if voices else "unavailable",
            "engine": "Windows SAPI; local operating-system voice, not a hosted model",
            "voices": voices,
        }
    except SpeechError as exc:
        result["speech"] = {
            "status": "unavailable",
            "message": str(exc),
            "voices": [],
        }
    client = OllamaClient(settings)
    try:
        tags, version = await asyncio.gather(
            asyncio.to_thread(client.tags),
            asyncio.to_thread(client._request, "GET", "/api/version"),
        )
        models = tags.get("models", [])
        text_model, vision_model = await asyncio.gather(
            asyncio.to_thread(
                _model_report, client, models, settings.ollama_model, None
            ),
            asyncio.to_thread(
                _model_report, client, models, settings.vision_model, "vision"
            ),
        )
        ollama_info = {
            "status": text_model["status"],
            "base_url": settings.ollama_base_url,
            "model": settings.ollama_model,
            "ollama_version": version.get("version"),
            "parameter_count": text_model["parameter_count"],
            "within_limit": text_model["within_limit"],
            "capabilities": text_model["capabilities"],
            "license": text_model.get("license"),
            "quantization": text_model.get("quantization"),
            "model_digest": next(
                (
                    model.get("digest")
                    for model in models
                    if isinstance(model, dict)
                    and model.get("name") == settings.ollama_model
                ),
                None,
            ),
        }
        if text_model["status"] == "available":
            try:
                ollama_info["probes"] = await asyncio.to_thread(
                    client.probe_capabilities
                )
            except OllamaError as exc:
                ollama_info["probe_error"] = str(exc)
        result["ollama"] = ollama_info
        result["vision"] = vision_model
    except OllamaError as exc:
        result["ollama"] = {
            "status": "unavailable",
            "base_url": settings.ollama_base_url,
            "model": settings.ollama_model,
            "message": str(exc),
        }
        result["vision"] = {
            "status": "unavailable",
            "model": settings.vision_model,
            "parameter_count": None,
            "within_limit": False,
            "capabilities": [],
        }

    result["anicraft"], result["effectcraft"] = await asyncio.gather(
        _mcp_diagnostics(settings, "anicraft"),
        _mcp_diagnostics(settings, "effectcraft"),
    )
    return result


@app.post("/api/plan")
async def create_plan(request: PlanRequest) -> dict[str, Any]:
    settings = _settings()
    try:
        plan = await asyncio.to_thread(
            OllamaClient(settings).create_plan,
            request.brief,
            _renderer_skill_text(),
            request.sources,
        )
    except (OllamaError, ValueError, RuntimeError) as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc
    return {"plan": plan.model_dump(mode="json")}


@app.post("/api/research")
async def research_topic(request: ResearchRequest) -> dict[str, Any]:
    try:
        sources = await asyncio.to_thread(search_wikipedia, request.query)
    except (ResearchError, ValueError) as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc
    return {
        "provider": "Wikipedia public search API",
        "sources": [source.model_dump(mode="json") for source in sources],
        "review_required": True,
    }


@app.post("/api/assets/search")
async def search_assets(request: AssetSearchRequest) -> dict[str, Any]:
    settings = _settings()
    if not settings.allow_web_assets:
        raise HTTPException(
            status_code=403,
            detail="Web asset search is disabled in local-only-assets mode.",
        )
    try:
        candidates = await asyncio.to_thread(
            search_commons_images, request.query, request.limit
        )
    except (AssetError, ValueError) as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc
    return {
        "provider": "Wikimedia Commons",
        "candidates": [candidate.model_dump(mode="json") for candidate in candidates],
        "license_allowlist": ["CC0 1.0", "CC BY 4.0", "CC BY-SA 4.0"],
        "download_requires_click": True,
    }


@app.post("/api/assets/download")
async def download_asset(request: AssetDownloadRequest) -> dict[str, Any]:
    settings = _settings()
    if not settings.allow_web_assets:
        raise HTTPException(
            status_code=403,
            detail="Web asset downloads are disabled in local-only-assets mode.",
        )
    try:
        record = await asyncio.to_thread(
            download_commons_asset, request.candidate, settings.asset_root
        )
        save_asset_manifest(settings.asset_root, record)
    except (AssetError, ValueError) as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    return {"asset": record.model_dump(mode="json")}


@app.post("/api/assets/import")
async def import_local_asset(request: AssetImportRequest) -> dict[str, Any]:
    if not request.rights_confirmed:
        raise HTTPException(
            status_code=400,
            detail="Confirm that you are authorized to use this image and verified its license.",
        )
    settings = _settings()
    try:
        content = base64.b64decode(request.data_base64, validate=True)
    except (binascii.Error, ValueError) as exc:
        raise HTTPException(status_code=422, detail="Image data is not valid base64.") from exc
    try:
        record = store_asset_bytes(content, request.candidate, settings.asset_root)
        save_asset_manifest(settings.asset_root, record)
    except (AssetError, ValueError) as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    return {"asset": record.model_dump(mode="json")}


@app.get("/api/assets")
def list_assets() -> dict[str, Any]:
    settings = _settings()
    try:
        records = read_asset_manifest(settings.asset_root / "asset_manifest.json")
    except AssetError as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc
    return {"assets": [record.model_dump(mode="json") for record in records]}


@app.get("/api/assets/{asset_id}/file")
def get_asset_file(asset_id: str) -> FileResponse:
    settings = _settings()
    try:
        _, path = find_asset(settings.asset_root, asset_id)
    except AssetError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    content_type = {
        ".jpg": "image/jpeg",
        ".jpeg": "image/jpeg",
        ".png": "image/png",
        ".webp": "image/webp",
    }[path.suffix.casefold()]
    return FileResponse(path, media_type=content_type)


@app.post("/api/assets/{asset_id}/analyze")
async def analyze_asset(
    asset_id: str, request: ImageAnalysisRequest
) -> dict[str, Any]:
    settings = _settings()
    try:
        record, path = find_asset(settings.asset_root, asset_id)
        assessment = await asyncio.to_thread(
            OllamaClient(settings).analyze_image, path, request.scene_description
        )
        updated = record.model_copy(
            update={
                "suggested_caption": assessment.caption,
                "suggested_tags": assessment.tags,
                "suggested_scene_fit": assessment.scene_fit,
            }
        )
        save_asset_manifest(settings.asset_root, updated)
    except (AssetError, OllamaError, ValueError) as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    return {
        "asset": updated.model_dump(mode="json"),
        "caption_status": "local model suggestion; human editing required",
        "vision_model": settings.vision_model,
    }


@app.post("/api/assets/{asset_id}/review")
def review_asset(asset_id: str, request: AssetReviewRequest) -> dict[str, Any]:
    settings = _settings()
    try:
        record, _ = find_asset(settings.asset_root, asset_id)
        reviewed = record.model_copy(
            update={
                "human_caption": request.human_caption.strip(),
                "usage_approved": request.approve_usage,
            }
        )
        save_asset_manifest(settings.asset_root, reviewed)
    except (AssetError, ValueError) as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    return {"asset": reviewed.model_dump(mode="json")}


@app.post("/api/analytics/import")
def import_analytics(request: AnalyticsImportRequest) -> dict[str, Any]:
    try:
        report = analyze_analytics_csv(request.csv_text)
    except AnalyticsError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    settings = _settings()
    report_id = uuid.uuid4().hex
    report_path = resolve_under(
        settings.output_root, "analytics", f"{report_id}.json"
    )
    report_path.parent.mkdir(parents=True, exist_ok=True)
    saved = {
        "report_id": report_id,
        "created_at": datetime.now(timezone.utc).isoformat(),
        **report,
    }
    report_path.write_text(
        json.dumps(saved, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    return saved


async def _request_tool_approval(
    job: JobState,
    tool_name: str,
    arguments: dict[str, Any],
    annotations: dict[str, Any],
    settings: Settings,
) -> bool:
    request_id = uuid.uuid4().hex
    loop = asyncio.get_running_loop()
    future: asyncio.Future[bool] = loop.create_future()
    job.status = "awaiting_tool_approval"
    job.message = "Review the exact MCP operation before approving it."
    job.pending_action = {
        "request_id": request_id,
        "tool": tool_name,
        "arguments": arguments,
        "annotations": annotations,
    }
    job.approval_request_id = request_id
    job.future = future
    _log_event(settings, job.id, "awaiting_tool_approval")
    try:
        return await asyncio.wait_for(future, timeout=300)
    except asyncio.TimeoutError as exc:
        raise RenderError("MCP operation approval timed out after five minutes.") from exc
    finally:
        job.pending_action = None
        job.approval_request_id = None
        job.future = None


async def _run_job(
    job: JobState,
    plan: VideoPlan,
    settings: Settings,
    include_narration: bool,
    sources_approved: bool,
) -> None:
    job.status = "rendering"
    job.message = "Rendering approved storyboard shots."
    _log_event(settings, job.id, "render_started")
    try:
        if plan.fact_claims and not sources_approved:
            raise ApprovalDenied(
                "Research facts require explicit human source approval before rendering."
            )
        report = await asyncio.wait_for(
            render_plan(
                plan,
                job.id,
                settings,
                OllamaClient(settings),
                _skill_text(),
                lambda name, args, annotations: _request_tool_approval(
                    job, name, args, annotations, settings
                ),
                include_narration=include_narration,
                sources_approved=sources_approved,
                is_cancelled=lambda: job.cancel_requested,
                progress=lambda message: setattr(job, "message", message),
            ),
            timeout=1800,
        )
        job.report = report.as_dict()
        job.status = report.status
        job.message = (
            "Render completed."
            if report.status == "completed"
            else "Render completed with one or more documented fallbacks."
        )
        _log_event(settings, job.id, report.status)
    except ApprovalDenied as exc:
        job.status = "cancelled" if job.cancel_requested else "denied"
        job.error = str(exc)
        job.message = (
            "Render cancelled by the user."
            if job.cancel_requested
            else "An MCP operation was denied; the render stopped."
        )
        _log_event(
            settings,
            job.id,
            "render_cancelled" if job.cancel_requested else "mcp_operation_denied",
        )
    except RenderCancelled as exc:
        job.status = "cancelled"
        job.error = str(exc)
        job.message = "Render cancelled; completed intermediates remain in its job folder."
        _log_event(settings, job.id, "render_cancelled")
    except asyncio.TimeoutError:
        job.status = "failed"
        job.error = "Render exceeded the 30-minute job limit."
        job.message = job.error
        _log_event(settings, job.id, "render_timed_out")
    except Exception as exc:
        job.status = "failed"
        job.error = str(exc)
        job.message = "Render failed."
        _log_event(settings, job.id, "render_failed")
    finally:
        _tasks.pop(job.id, None)


@app.post("/api/render", status_code=202)
async def start_render(request: RenderRequest) -> dict[str, Any]:
    if not request.approved:
        raise HTTPException(
            status_code=400,
            detail="Review the storyboard and explicitly approve rendering first.",
        )
    try:
        if request.plan.fact_claims and not request.sources_approved:
            raise HTTPException(
                status_code=409,
                detail="Review and approve the cited facts and sources before rendering.",
            )
        validate_plan_for_render(
            request.plan, sources_approved=request.sources_approved
        )
    except (ValueError, ClarificationRequired) as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc

    settings = _settings()
    if request.plan.fact_claims and not request.sources_approved:
        raise HTTPException(
            status_code=409,
            detail="Review and approve the cited facts and sources before rendering.",
        )
    job_id = uuid.uuid4().hex
    job = JobState(job_id)
    _jobs[job_id] = job
    _log_event(settings, job_id, "render_approved_and_queued")
    _tasks[job_id] = asyncio.create_task(
        _run_job(
            job,
            request.plan,
            settings,
            request.include_narration,
            request.sources_approved,
        )
    )
    return job.snapshot()


@app.get("/api/jobs/{job_id}")
def get_job(job_id: str) -> dict[str, Any]:
    job = _jobs.get(job_id)
    if job is None:
        raise HTTPException(status_code=404, detail="Render job not found.")
    return job.snapshot()


@app.get("/api/jobs/{job_id}/files/{filename}")
def get_job_file(job_id: str, filename: str) -> FileResponse:
    allowed = {
        "final.mp4",
        "captions.srt",
        "storyboard.json",
        "asset_manifest.json",
        "youtube_review_package.json",
        "human_review_checklist.md",
    }
    if filename not in allowed:
        raise HTTPException(status_code=404, detail="Output file not found.")
    try:
        normalized_job_id = uuid.UUID(job_id).hex
        path = resolve_under(
            _settings().output_root, "jobs", normalized_job_id, filename
        )
    except ValueError as exc:
        raise HTTPException(status_code=404, detail="Output file not found.") from exc
    if not path.is_file():
        raise HTTPException(status_code=404, detail="Output file not found.")
    media_type = {
        ".mp4": "video/mp4",
        ".json": "application/json",
        ".md": "text/markdown; charset=utf-8",
        ".srt": "application/x-subrip; charset=utf-8",
    }.get(path.suffix, "application/octet-stream")
    return FileResponse(path, media_type=media_type)


@app.post("/api/jobs/{job_id}/cancel")
def cancel_job(job_id: str) -> dict[str, Any]:
    job = _jobs.get(job_id)
    if job is None:
        raise HTTPException(status_code=404, detail="Render job not found.")
    if job.status in {
        "completed",
        "completed_with_fallbacks",
        "failed",
        "denied",
        "cancelled",
    }:
        raise HTTPException(status_code=409, detail="This render job is already finished.")
    job.cancel_requested = True
    job.message = "Cancellation requested; the current bounded render step will finish first."
    if job.future is not None and not job.future.done():
        job.future.set_result(False)
    return job.snapshot()


@app.post("/api/jobs/{job_id}/approval")
def decide_tool_approval(job_id: str, request: ToolApprovalRequest) -> dict[str, Any]:
    job = _jobs.get(job_id)
    if job is None:
        raise HTTPException(status_code=404, detail="Render job not found.")
    if (
        job.status != "awaiting_tool_approval"
        or job.future is None
        or job.future.done()
        or request.request_id != job.approval_request_id
    ):
        raise HTTPException(status_code=409, detail="This approval request is no longer active.")
    job.future.set_result(request.approved)
    job.status = "rendering" if request.approved else "denied"
    job.message = (
        "MCP operation approved; waiting for the product result."
        if request.approved
        else "MCP operation denied; stopping the render."
    )
    return job.snapshot()


@app.get("/api/outputs")
def list_outputs() -> dict[str, Any]:
    settings = _settings()
    jobs_root = resolve_under(settings.output_root, "jobs")
    if not jobs_root.is_dir():
        return {"jobs": []}
    jobs: list[dict[str, str]] = []
    for output in sorted(jobs_root.glob("*/final.mp4"), key=lambda item: item.stat().st_mtime, reverse=True):
        try:
            resolved = output.resolve(strict=True)
            resolved.relative_to(jobs_root.resolve())
            if resolved.is_file() and resolved.stat().st_size > 0:
                jobs.append(
                    {
                        "path": str(resolved),
                        "job_id": output.parent.name,
                        "size_bytes": str(resolved.stat().st_size),
                    }
                )
        except (OSError, ValueError):
            continue
    return {"jobs": jobs[:50]}
