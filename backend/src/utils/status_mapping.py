"""Map task status to UI step per docs/api-contracts.md."""

from __future__ import annotations

from datetime import UTC, datetime


def status_to_ui_step(status: str) -> int:
    """Return ui_step (1-6) for a task status."""
    if status in ("understanding", "clarifying", "created", "failed"):
        return 1
    if status == "planning":
        return 2
    if status in ("collecting", "summarizing"):
        return 3
    if status in ("outlining", "awaiting_outline_confirm"):
        return 4
    if status in (
        "slide_planning",
        "asset_matching",
        "generating_html",
        "verifying",
        "regenerating",
    ):
        return 5
    if status == "completed":
        return 6
    return 1


def format_datetime(dt: datetime) -> str:
    """Serialize datetime as ISO 8601 with timezone."""
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=UTC)
    return dt.isoformat()
