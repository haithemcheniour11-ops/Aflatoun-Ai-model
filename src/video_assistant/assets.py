from __future__ import annotations

import hashlib
import json
import re
from datetime import datetime, timezone
from html import unescape
from pathlib import Path
from urllib.parse import quote, urlsplit

import httpx
from PIL import Image
from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator


LICENSE_ALLOWLIST = {
    "CC0 1.0": {
        "url": "https://creativecommons.org/publicdomain/zero/1.0/",
        "attribution_required": False,
    },
    "CC BY 4.0": {
        "url": "https://creativecommons.org/licenses/by/4.0/",
        "attribution_required": True,
    },
    "CC BY-SA 4.0": {
        "url": "https://creativecommons.org/licenses/by-sa/4.0/",
        "attribution_required": True,
    },
    "Public Domain Mark 1.0": {
        "url": "https://creativecommons.org/publicdomain/mark/1.0/",
        "attribution_required": False,
    },
    "Adobe Stock Standard License": {
        "url": "https://stock.adobe.com/license-terms",
        "attribution_required": False,
    },
}
COMMONS_LICENSE_NAMES = frozenset(LICENSE_ALLOWLIST) - {
    "Adobe Stock Standard License",
}


def _check_license_source(license_name: str, source_page: str) -> None:
    if (
        license_name == "Adobe Stock Standard License"
        and urlsplit(source_page).hostname != "stock.adobe.com"
    ):
        raise ValueError("Adobe Stock license records must use an Adobe Stock source page.")


class AssetRecord(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    asset_id: str = Field(pattern=r"^asset-[a-f0-9]{16}$")
    title: str = Field(min_length=1, max_length=300)
    creator: str = Field(min_length=1, max_length=300)
    source_page: str = Field(min_length=1, max_length=2048)
    direct_source: str = Field(min_length=1, max_length=2048)
    license_name: str = Field(min_length=1, max_length=100)
    license_url: str = Field(min_length=1, max_length=2048)
    retrieved_at: datetime
    local_filename: str = Field(min_length=1, max_length=255)
    sha256: str
    suggested_caption: str = Field(default="", max_length=1000)
    suggested_tags: list[str] = Field(default_factory=list, max_length=20)
    suggested_scene_fit: str = Field(default="", max_length=1000)
    human_caption: str = Field(default="", max_length=1000)
    usage_approved: bool = False
    attribution_required: bool = False

    @field_validator("source_page", "direct_source", "license_url")
    @classmethod
    def require_http_url(cls, value: str) -> str:
        parsed = urlsplit(value)
        if parsed.scheme not in {"http", "https"} or not parsed.hostname:
            raise ValueError("Asset source and license links must be HTTP(S) URLs.")
        return value

    @field_validator("sha256")
    @classmethod
    def valid_hash(cls, value: str) -> str:
        if len(value) != 64 or any(
            char not in "0123456789abcdefABCDEF" for char in value
        ):
            raise ValueError("SHA-256 must contain exactly 64 hexadecimal characters.")
        return value.lower()

    @field_validator("local_filename")
    @classmethod
    def safe_filename(cls, value: str) -> str:
        if (
            Path(value).name != value
            or value in {".", ".."}
            or Path(value).suffix.casefold() not in {".png", ".jpg", ".jpeg", ".webp"}
        ):
            raise ValueError("Asset local_filename must be a single safe filename.")
        return value

    @field_validator("suggested_tags")
    @classmethod
    def clean_tags(cls, values: list[str]) -> list[str]:
        cleaned = [value.strip() for value in values]
        if any(not value for value in cleaned):
            raise ValueError("Suggested asset tags must not be empty.")
        return cleaned

    @model_validator(mode="after")
    def exact_license_allowlist(self) -> "AssetRecord":
        allowed = LICENSE_ALLOWLIST.get(self.license_name)
        if not allowed or self.license_url != allowed["url"]:
            raise ValueError(
                "Asset license must exactly match an entry in the license allowlist."
            )
        _check_license_source(self.license_name, self.source_page)
        self.attribution_required = bool(allowed["attribution_required"])
        return self

    @classmethod
    def from_candidate(cls, values: dict[str, object]) -> "AssetRecord":
        name = values.get("license_name")
        url = values.get("license_url")
        allowed = LICENSE_ALLOWLIST.get(name) if isinstance(name, str) else None
        if not allowed or url != allowed["url"]:
            raise ValueError(
                "Asset license must exactly match an entry in the license allowlist."
            )
        payload = dict(values)
        payload["attribution_required"] = bool(allowed["attribution_required"])
        return cls.model_validate(payload)


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def write_asset_manifest(path: Path, assets: list[AssetRecord]) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(
            [asset.model_dump(mode="json") for asset in assets],
            ensure_ascii=False,
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )
    return path


def read_asset_manifest(path: Path) -> list[AssetRecord]:
    if not path.is_file():
        return []
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
        if not isinstance(payload, list):
            raise ValueError("Asset manifest root must be a list.")
        return [AssetRecord.model_validate(item) for item in payload]
    except (OSError, json.JSONDecodeError, ValueError) as exc:
        raise AssetError("The asset manifest is unreadable or invalid.") from exc


def find_asset(
    root: Path, asset_id: str, require_approved: bool = False
) -> tuple[AssetRecord, Path]:
    records = read_asset_manifest(root / "asset_manifest.json")
    asset = next((item for item in records if item.asset_id == asset_id), None)
    if asset is None:
        raise AssetError(f"Asset {asset_id!r} is not in the local manifest.")
    if require_approved and not asset.usage_approved:
        raise AssetError(f"Asset {asset_id!r} has not been approved for use.")
    path = (root / asset.local_filename).resolve()
    try:
        path.relative_to(root.resolve())
    except ValueError as exc:
        raise AssetError("The asset path escaped the configured asset directory.") from exc
    if not path.is_file() or sha256_file(path) != asset.sha256:
        raise AssetError(f"Asset {asset_id!r} is missing or its SHA-256 changed.")
    return asset, path


def find_approved_asset(root: Path, asset_id: str) -> tuple[AssetRecord, Path]:
    return find_asset(root, asset_id, require_approved=True)


def save_asset_manifest(root: Path, asset: AssetRecord) -> Path:
    manifest = root / "asset_manifest.json"
    current = read_asset_manifest(manifest)
    by_id = {item.asset_id: item for item in current}
    by_id[asset.asset_id] = asset
    return write_asset_manifest(
        manifest, sorted(by_id.values(), key=lambda item: item.asset_id)
    )


class AssetCandidate(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    title: str = Field(min_length=1, max_length=300)
    creator: str = Field(min_length=1, max_length=300)
    source_page: str = Field(min_length=1, max_length=2048)
    direct_source: str = Field(min_length=1, max_length=2048)
    license_name: str = Field(min_length=1, max_length=100)
    license_url: str = Field(min_length=1, max_length=2048)

    @field_validator("source_page", "direct_source", "license_url")
    @classmethod
    def require_https_url(cls, value: str) -> str:
        parsed = urlsplit(value)
        if (
            parsed.scheme != "https"
            or not parsed.hostname
            or parsed.username
            or parsed.password
        ):
            raise ValueError("Asset source and license links must be credential-free HTTPS.")
        return value

    @model_validator(mode="after")
    def exact_license_allowlist(self) -> "AssetCandidate":
        allowed = LICENSE_ALLOWLIST.get(self.license_name)
        if not allowed or self.license_url != allowed["url"]:
            raise ValueError(
                "Asset license must exactly match an entry in the license allowlist."
            )
        _check_license_source(self.license_name, self.source_page)
        return self


class AssetError(RuntimeError):
    """A user-facing asset search, download, or validation failure."""


MAX_ASSET_BYTES = 10 * 1024 * 1024
ASSET_TYPES = {
    "image/jpeg": (".jpg", "JPEG"),
    "image/png": (".png", "PNG"),
    "image/webp": (".webp", "WEBP"),
}
WIKIMEDIA_API = "https://commons.wikimedia.org/w/api.php"


def _plain_text(value: str) -> str:
    return " ".join(re.sub(r"<[^>]*>", "", unescape(value)).split())[:300]


def _candidate_from_page(page: dict[str, object]) -> AssetCandidate | None:
    images = page.get("imageinfo")
    if not isinstance(images, list) or not images or not isinstance(images[0], dict):
        return None
    info = images[0]
    metadata = info.get("extmetadata", {})
    if not isinstance(metadata, dict):
        return None
    license_data = metadata.get("LicenseShortName", {})
    license_url_data = metadata.get("LicenseUrl", {})
    creator_data = metadata.get("Artist", {})
    if not all(isinstance(item, dict) for item in (license_data, license_url_data, creator_data)):
        return None
    license_name = _plain_text(str(license_data.get("value", "")))
    allowed = LICENSE_ALLOWLIST.get(license_name)
    license_url = _plain_text(str(license_url_data.get("value", "")))
    if (
        not allowed
        or license_name not in COMMONS_LICENSE_NAMES
        or license_url != allowed["url"]
    ):
        return None
    raw_title = str(page.get("title", ""))[:300]
    title = raw_title.removeprefix("File:") or raw_title
    creator = _plain_text(str(creator_data.get("value", "")))
    direct_source = str(info.get("url", ""))
    page_title = quote(raw_title.replace(" ", "_"), safe=":_")
    try:
        return AssetCandidate(
            title=title,
            creator=creator,
            source_page=f"https://commons.wikimedia.org/wiki/{page_title}",
            direct_source=direct_source,
            license_name=license_name,
            license_url=license_url,
        )
    except ValueError:
        return None


def search_commons_images(query: str, limit: int = 8) -> list[AssetCandidate]:
    search = query.strip()
    if not search or len(search) > 160:
        raise ValueError("Image searches must contain 1-160 characters.")
    if not 1 <= limit <= 8:
        raise ValueError("Image result count must be between 1 and 8.")
    try:
        response = httpx.get(
            WIKIMEDIA_API,
            params={
                "action": "query",
                "generator": "search",
                "gsrsearch": f"filetype:bitmap {search}",
                "gsrnamespace": 6,
                "gsrlimit": limit,
                "prop": "imageinfo",
                "iiprop": "url|extmetadata",
                "iiurlwidth": 1200,
                "format": "json",
                "formatversion": 2,
            },
            headers={"User-Agent": "ReplayLocalContentStudio/1.0 (licensed image search)"},
            timeout=20,
            follow_redirects=False,
        )
        response.raise_for_status()
        payload = response.json()
    except httpx.TimeoutException as exc:
        raise AssetError("Wikimedia Commons image search timed out.") from exc
    except httpx.HTTPStatusError as exc:
        raise AssetError(
            f"Wikimedia Commons returned HTTP {exc.response.status_code}."
        ) from exc
    except httpx.RequestError as exc:
        raise AssetError("Wikimedia Commons image search is unavailable.") from exc
    except ValueError as exc:
        raise AssetError("Wikimedia Commons returned invalid JSON.") from exc
    if not isinstance(payload, dict):
        raise AssetError("Wikimedia Commons returned an invalid response.")

    pages = payload.get("query", {}).get("pages", [])
    candidates: list[AssetCandidate] = []
    for page in pages if isinstance(pages, list) else []:
        if isinstance(page, dict):
            candidate = _candidate_from_page(page)
            if candidate:
                candidates.append(candidate)
    return candidates


def store_asset_bytes(
    content: bytes, candidate: AssetCandidate, root: Path
) -> AssetRecord:
    if not content or len(content) > MAX_ASSET_BYTES:
        raise AssetError("Images must be non-empty and no larger than 10 MiB.")
    try:
        from io import BytesIO

        image = Image.open(BytesIO(content))
        image.verify()
    except (OSError, ValueError) as exc:
        raise AssetError("The downloaded content is not a supported image.") from exc
    mime = Image.MIME.get(image.format or "")
    image_type = ASSET_TYPES.get(mime or "")
    if not image_type:
        raise AssetError("Only JPEG, PNG, and WebP images are allowed.")
    extension, _ = image_type
    digest = hashlib.sha256(content).hexdigest()
    asset_id = f"asset-{digest[:16]}"
    filename = f"{asset_id}{extension}"
    root = root.resolve()
    root.mkdir(parents=True, exist_ok=True)
    path = root / filename
    path.write_bytes(content)
    allowed = LICENSE_ALLOWLIST[candidate.license_name]
    return AssetRecord(
        asset_id=asset_id,
        title=candidate.title,
        creator=candidate.creator,
        source_page=candidate.source_page,
        direct_source=candidate.direct_source,
        license_name=candidate.license_name,
        license_url=candidate.license_url,
        retrieved_at=datetime.now(timezone.utc),
        local_filename=filename,
        sha256=digest,
        attribution_required=bool(allowed["attribution_required"]),
    )


def _verify_commons_candidate(candidate: AssetCandidate) -> AssetCandidate:
    if urlsplit(candidate.source_page).hostname != "commons.wikimedia.org":
        raise AssetError("Asset source page must be the matching Wikimedia Commons file page.")
    try:
        response = httpx.get(
            WIKIMEDIA_API,
            params={
                "action": "query",
                "titles": f"File:{candidate.title}",
                "prop": "imageinfo",
                "iiprop": "url|extmetadata",
                "format": "json",
                "formatversion": 2,
            },
            headers={"User-Agent": "ReplayLocalContentStudio/1.0 (license verification)"},
            timeout=20,
            follow_redirects=False,
        )
        response.raise_for_status()
        payload = response.json()
    except (httpx.RequestError, ValueError) as exc:
        raise AssetError("Could not verify license metadata with Wikimedia Commons.") from exc
    pages = payload.get("query", {}).get("pages", []) if isinstance(payload, dict) else []
    verified = (
        _candidate_from_page(pages[0])
        if isinstance(pages, list) and pages and isinstance(pages[0], dict)
        else None
    )
    if verified is None or verified.model_dump() != candidate.model_dump():
        raise AssetError(
            "The image's current Wikimedia title, creator, source, or license "
            "does not match the reviewed candidate."
        )
    if urlsplit(verified.direct_source).hostname != "upload.wikimedia.org":
        raise AssetError("Wikimedia did not provide an approved image host.")
    return verified


def download_commons_asset(candidate: AssetCandidate, root: Path) -> AssetRecord:
    verified = _verify_commons_candidate(candidate)
    try:
        chunks: list[bytes] = []
        total = 0
        with httpx.stream(
            "GET",
            verified.direct_source,
            headers={"User-Agent": "ReplayLocalContentStudio/1.0 (licensed image download)"},
            timeout=20,
            follow_redirects=False,
        ) as response:
            response.raise_for_status()
            content_type = response.headers.get("content-type", "").split(";", 1)[0].lower()
            if content_type not in ASSET_TYPES:
                raise AssetError("The source did not return a JPEG, PNG, or WebP image.")
            content_length = response.headers.get("content-length")
            if content_length:
                try:
                    declared_length = int(content_length)
                except ValueError as exc:
                    raise AssetError(
                        "The source returned an invalid content-length header."
                    ) from exc
                if declared_length < 0 or declared_length > MAX_ASSET_BYTES:
                    raise AssetError("The image exceeds the 10 MiB download limit.")
            for chunk in response.iter_bytes():
                total += len(chunk)
                if total > MAX_ASSET_BYTES:
                    raise AssetError("The image exceeds the 10 MiB download limit.")
                chunks.append(chunk)
    except httpx.TimeoutException as exc:
        raise AssetError("Wikimedia Commons image download timed out.") from exc
    except httpx.HTTPStatusError as exc:
        raise AssetError(
            f"Wikimedia Commons image server returned HTTP {exc.response.status_code}."
        ) from exc
    except httpx.RequestError as exc:
        raise AssetError("Wikimedia Commons image download failed.") from exc
    return store_asset_bytes(b"".join(chunks), verified, root)
