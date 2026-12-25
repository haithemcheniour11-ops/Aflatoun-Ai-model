from __future__ import annotations

import re
from datetime import datetime
from enum import Enum
from typing import Self
from urllib.parse import urlsplit

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator


SHOT_ID_PATTERN = re.compile(r"^[a-z0-9][a-z0-9_-]{0,47}$")
U_ANGLE_PATTERN = re.compile(r"\bu[\s-]?angle\b", re.IGNORECASE)
SOURCE_ID_PATTERN = re.compile(r"^[a-z0-9][a-z0-9_-]{0,63}$")
ASSET_ID_PATTERN = re.compile(r"^asset-[a-f0-9]{16}$")


class Renderer(str, Enum):
    ANICRAFT = "anicraft"
    EFFECTCRAFT = "effectcraft"
    REMOTION = "remotion"


class CameraMove(str, Enum):
    NONE = "none"
    FAST_ZOOM = "fast-zoom"
    SLOW_ZOOM_IN = "slow-zoom-in"
    QUICK_SLIDE = "quick-slide"
    MOVE_UP = "move-up"
    MOVE_RIGHT = "move-right"
    ZOOM_OUT = "zoom-out"
    MOVE_LEFT = "move-left"


class VisualStage(str, Enum):
    TOPIC = "topic"
    RESEARCH = "research"
    STORYBOARD = "storyboard"
    VISUALS = "visuals"
    VOICE = "voice"
    RENDER = "render"
    REVIEW = "review"
    INSIGHTS = "insights"
    ENDCARD = "endcard"
    GENERIC = "generic"


class ResearchSource(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    source_id: str = Field(min_length=1, max_length=64, pattern=SOURCE_ID_PATTERN.pattern)
    title: str = Field(min_length=1, max_length=500)
    url: str = Field(min_length=1, max_length=2048)
    excerpt: str = Field(default="", max_length=4000)
    retrieved_at: datetime
    source_type: str = Field(pattern=r"^(web|local)$")
    verified_by_user: bool = False

    @model_validator(mode="after")
    def safe_source_url(self) -> Self:
        parsed = urlsplit(self.url)
        if self.source_type == "web":
            if (
                parsed.scheme != "https"
                or not parsed.hostname
                or parsed.username
                or parsed.password
            ):
                raise ValueError("Web research sources must use credential-free HTTPS URLs.")
        elif not self.url.startswith("local://"):
            raise ValueError("Local evidence URLs must use the local:// scheme.")
        return self


class FactClaim(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    claim_id: str = Field(min_length=1, max_length=64, pattern=SOURCE_ID_PATTERN.pattern)
    statement: str = Field(min_length=1, max_length=1000)
    source_ids: list[str] = Field(min_length=1, max_length=8)


class Shot(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    id: str = Field(min_length=1, max_length=48, pattern=SHOT_ID_PATTERN.pattern)
    duration_seconds: float = Field(gt=0, le=120)
    renderer: Renderer
    camera_move: CameraMove = CameraMove.NONE
    stage: VisualStage = VisualStage.GENERIC
    on_screen_text: list[str] = Field(max_length=12)
    design_notes: str = Field(min_length=1, max_length=4000)
    asset_searches: list[str] = Field(max_length=12)
    narration: str = Field(default="", max_length=2000)
    asset_id: str | None = Field(default=None, pattern=ASSET_ID_PATTERN.pattern)

    @field_validator("on_screen_text", "asset_searches")
    @classmethod
    def clean_entries(cls, values: list[str]) -> list[str]:
        cleaned = [value.strip() for value in values]
        if any(not value for value in cleaned):
            raise ValueError("List entries must not be empty.")
        return cleaned


class VideoPlan(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    title: str = Field(min_length=1, max_length=160)
    script: str = Field(default="", max_length=12000)
    fps: int = Field(ge=12, le=60)
    width: int = Field(default=1080, ge=360, le=3840, multiple_of=2)
    height: int = Field(default=1920, ge=360, le=3840, multiple_of=2)
    shots: list[Shot] = Field(max_length=40)
    clarifications: list[str] = Field(max_length=12)
    research_sources: list[ResearchSource] = Field(default_factory=list, max_length=12)
    fact_claims: list[FactClaim] = Field(default_factory=list, max_length=40)

    @field_validator("clarifications")
    @classmethod
    def clean_clarifications(cls, values: list[str]) -> list[str]:
        cleaned = [value.strip() for value in values]
        if any(not value for value in cleaned):
            raise ValueError("Clarification questions must not be empty.")
        return cleaned

    @model_validator(mode="after")
    def unique_shot_ids(self) -> Self:
        if not (
            self.width * 9 == self.height * 16
            or self.width * 16 == self.height * 9
        ):
            raise ValueError("Video dimensions must use a 16:9 or 9:16 aspect ratio.")
        ids = [shot.id for shot in self.shots]
        if len(ids) != len(set(ids)):
            raise ValueError("Shot IDs must be unique.")
        source_ids = [source.source_id for source in self.research_sources]
        if len(source_ids) != len(set(source_ids)):
            raise ValueError("Research source IDs must be unique.")
        claims = [claim.claim_id for claim in self.fact_claims]
        if len(claims) != len(set(claims)):
            raise ValueError("Fact claim IDs must be unique.")
        valid_sources = set(source_ids)
        for claim in self.fact_claims:
            if not set(claim.source_ids).issubset(valid_sources):
                raise ValueError(
                    f"Fact claim {claim.claim_id!r} refers to an unknown source."
                )
        return self


class ClarificationRequired(ValueError):
    """Raised when the plan lacks information required for safe rendering."""


def validate_plan_for_render(
    plan: VideoPlan, sources_approved: bool = False
) -> None:
    if plan.clarifications:
        raise ClarificationRequired(
            "Answer the storyboard clarification questions before rendering."
        )
    if not plan.shots:
        raise ClarificationRequired(
            "The plan has no shots. Add at least one shot before rendering."
        )
    if plan.fact_claims and not sources_approved:
        raise ClarificationRequired(
            "Review the source links and fact claims, then explicitly approve them."
        )
    if plan.research_sources and not all(
        source.verified_by_user for source in plan.research_sources
    ):
        raise ClarificationRequired(
            "Mark every research source as checked before rendering."
        )

    for shot in plan.shots:
        combined = " ".join([shot.design_notes, *shot.on_screen_text])
        if U_ANGLE_PATTERN.search(combined):
            notes = shot.design_notes.casefold()
            if "vertex" not in notes or "ray" not in notes:
                raise ClarificationRequired(
                    f"Shot {shot.id!r} mentions a U-angle without naming its vertex "
                    "and both rays. Clarify the board convention and geometry first."
                )
