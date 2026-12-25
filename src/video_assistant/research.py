from __future__ import annotations

import hashlib
import html
import re
from datetime import datetime, timezone
from typing import Any

import httpx

from .models import ResearchSource


WIKIPEDIA_API = "https://en.wikipedia.org/w/api.php"


class ResearchError(RuntimeError):
    """A user-facing public-source search failure."""


def _plain_snippet(value: str) -> str:
    return html.unescape(re.sub(r"<[^>]*>", "", value))[:1200]


def parse_search_results(payload: dict[str, Any]) -> list[ResearchSource]:
    pages = payload.get("query", {}).get("search", [])
    if not isinstance(pages, list):
        raise ResearchError("The public research service returned an invalid result list.")
    retrieved_at = datetime.now(timezone.utc)
    sources: list[ResearchSource] = []
    for page in pages[:8]:
        if not isinstance(page, dict) or not isinstance(page.get("pageid"), int):
            continue
        page_id = page["pageid"]
        sources.append(
            ResearchSource(
                source_id=f"wiki-{page_id}",
                title=str(page.get("title", "Untitled source"))[:500],
                url=f"https://en.wikipedia.org/?curid={page_id}",
                excerpt=_plain_snippet(str(page.get("snippet", ""))),
                retrieved_at=retrieved_at,
                source_type="web",
                verified_by_user=False,
            )
        )
    return sources


def search_wikipedia(query: str, limit: int = 6) -> list[ResearchSource]:
    normalized = query.strip()
    if not normalized or len(normalized) > 200:
        raise ValueError("Research topics must contain 1-200 characters.")
    if not 1 <= limit <= 8:
        raise ValueError("Research result count must be between 1 and 8.")
    try:
        response = httpx.get(
            WIKIPEDIA_API,
            params={
                "action": "query",
                "list": "search",
                "srsearch": normalized,
                "srnamespace": 0,
                "srlimit": limit,
                "srprop": "snippet",
                "format": "json",
                "formatversion": 2,
            },
            headers={"User-Agent": "ReplayLocalContentStudio/1.0 (research links)"},
            timeout=15,
            follow_redirects=False,
        )
        response.raise_for_status()
        payload = response.json()
    except httpx.TimeoutException as exc:
        raise ResearchError("The public research search timed out.") from exc
    except httpx.HTTPStatusError as exc:
        raise ResearchError(
            f"The public research service returned HTTP {exc.response.status_code}."
        ) from exc
    except httpx.RequestError as exc:
        raise ResearchError("The public research service is unavailable.") from exc
    except ValueError as exc:
        raise ResearchError("The public research service returned invalid JSON.") from exc
    if not isinstance(payload, dict):
        raise ResearchError("The public research service returned an invalid response.")
    return parse_search_results(payload)


def stable_source_id(url: str, prefix: str = "source") -> str:
    return f"{prefix}-{hashlib.sha256(url.encode('utf-8')).hexdigest()[:12]}"
