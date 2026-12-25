from __future__ import annotations

import csv
import io
from datetime import date
from typing import Any


MAX_ANALYTICS_CSV_BYTES = 2 * 1024 * 1024

ALIASES = {
    "date": {"date", "day"},
    "title": {"title", "video title", "content"},
    "views": {"views", "view count"},
    "impressions": {"impressions"},
    "average_view_duration_seconds": {
        "average view duration seconds",
        "average_view_duration_seconds",
        "avg view duration seconds",
    },
    "likes": {"likes"},
    "comments": {"comments"},
}


class AnalyticsError(ValueError):
    """A malformed or unsupported user-provided metrics export."""


def _header_map(headers: list[str]) -> dict[str, str]:
    normalized = {header.strip().casefold(): header for header in headers if header}
    result: dict[str, str] = {}
    for canonical, aliases in ALIASES.items():
        for alias in aliases:
            original = normalized.get(alias)
            if original:
                result[canonical] = original
                break
    return result


def _number(value: str | None, field: str, row_number: int) -> float:
    try:
        parsed = float((value or "").replace(",", "").strip())
    except ValueError as exc:
        raise AnalyticsError(
            f"Row {row_number} has an invalid {field} value."
        ) from exc
    if not 0 <= parsed < 1_000_000_000_000:
        raise AnalyticsError(f"Row {row_number} has an out-of-range {field} value.")
    return parsed


def analyze_analytics_csv(contents: str) -> dict[str, Any]:
    if not contents.strip() or len(contents.encode("utf-8")) > MAX_ANALYTICS_CSV_BYTES:
        raise AnalyticsError("Provide a non-empty CSV file no larger than 2 MiB.")
    reader = csv.DictReader(io.StringIO(contents))
    if not reader.fieldnames:
        raise AnalyticsError("The CSV must have a header row.")
    columns = _header_map(reader.fieldnames)
    if "views" not in columns:
        raise AnalyticsError("The CSV must include a Views column.")

    rows: list[dict[str, Any]] = []
    for row_number, row in enumerate(reader, start=2):
        if not row or not any(value and value.strip() for value in row.values()):
            continue
        item: dict[str, Any] = {
            "views": _number(row.get(columns["views"]), "views", row_number)
        }
        for field in ("impressions", "likes", "comments"):
            if field in columns:
                item[field] = _number(row.get(columns[field]), field, row_number)
        if "average_view_duration_seconds" in columns:
            item["average_view_duration_seconds"] = _number(
                row.get(columns["average_view_duration_seconds"]),
                "average view duration",
                row_number,
            )
        if "title" in columns:
            item["title"] = (row.get(columns["title"]) or "").strip()[:300]
        if "date" in columns:
            raw_date = (row.get(columns["date"]) or "").strip()
            try:
                item["date"] = date.fromisoformat(raw_date).isoformat()
            except ValueError as exc:
                raise AnalyticsError(
                    f"Row {row_number} has a date that is not YYYY-MM-DD."
                ) from exc
        rows.append(item)
        if len(rows) > 5000:
            raise AnalyticsError("The CSV contains more than 5,000 data rows.")
    if not rows:
        raise AnalyticsError("The CSV contains no metric rows.")

    totals = {
        metric: sum(row.get(metric, 0) for row in rows)
        for metric in ("views", "impressions", "likes", "comments")
    }
    duration_rows = [
        row["average_view_duration_seconds"]
        for row in rows
        if "average_view_duration_seconds" in row
    ]
    dates = sorted(row["date"] for row in rows if "date" in row)
    suggestions = [
        "Compare like-for-like videos and equal observation windows before changing a format."
    ]
    if len(rows) < 3 or totals["views"] < 100:
        suggestions.append(
            "This is a small sample; treat patterns as exploratory, not evidence of causation."
        )
    else:
        suggestions.append(
            "Use retention and engagement as prompts for a reviewed next experiment; "
            "these aggregates do not establish why performance changed."
        )
    return {
        "status": "analyzed",
        "source": "user-provided CSV",
        "sample_size": len(rows),
        "period": {"start": dates[0], "end": dates[-1]} if dates else None,
        "totals": {key: int(value) for key, value in totals.items()},
        "average_view_duration_seconds": (
            round(sum(duration_rows) / len(duration_rows), 2)
            if duration_rows
            else None
        ),
        "suggestions": suggestions,
        "causality_warning": "Descriptive metrics do not prove a creative change caused an outcome.",
    }
