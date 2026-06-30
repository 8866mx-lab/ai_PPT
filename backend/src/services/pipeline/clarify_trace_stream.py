"""SSE streaming for clarification trace (Guide Mode)."""

from __future__ import annotations

import asyncio
from typing import Any

from src.workflow.events import EVENT_CLARIFY_ERROR, EVENT_CLARIFY_TRACE, emit_event_by_task_id
from src.workflow.schemas.artifacts import ClarificationTraceEvent

# 每条 trace 之间的间隔（秒）— 控制「思考过程」逐条出现的节奏
TRACE_STREAM_INTERVAL_SEC = 0.45


def _serialize_accumulated(events: list[ClarificationTraceEvent], active_index: int) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    for i, ev in enumerate(events):
        if ev.status == "done":
            status = "done"
        elif i < active_index:
            status = "done"
        elif i == active_index:
            status = ev.status if ev.status in ("active", "done") else "active"
        else:
            status = "pending"
        out.append(
            {
                "title": ev.title,
                "detail": ev.detail,
                "status": status,
            }
        )
    return out


async def emit_clarify_trace_snapshot(
    task_id: str,
    events: list[ClarificationTraceEvent],
    *,
    active_index: int,
    elapsed_ms: int | None = None,
) -> None:
    """Push current accumulated trace state over SSE."""
    if not events:
        return
    idx = min(max(active_index, 0), len(events) - 1)
    current = events[idx]
    accumulated = _serialize_accumulated(events, idx)
    payload: dict[str, Any] = {
        "traceEvent": {
            "title": current.title,
            "detail": current.detail,
            "status": accumulated[idx]["status"],
        },
        "traceIndex": idx,
        "traceTotal": len(events),
        "accumulated": accumulated,
    }
    if elapsed_ms is not None:
        payload["elapsedMs"] = elapsed_ms

    await emit_event_by_task_id(
        task_id,
        event_type=EVENT_CLARIFY_TRACE,
        stage="CLARIFYING",
        label=current.title,
        public_payload=payload,
    )


def normalize_trace_for_display(
    events: list[ClarificationTraceEvent],
    *,
    awaiting_user: bool,
) -> list[ClarificationTraceEvent]:
    """Ensure last item is active when waiting for user, else all done."""
    if not events:
        return []
    normalized: list[ClarificationTraceEvent] = []
    for i, ev in enumerate(events):
        if awaiting_user and i == len(events) - 1:
            normalized.append(
                ClarificationTraceEvent(title=ev.title, detail=ev.detail, status="active")
            )
        else:
            normalized.append(
                ClarificationTraceEvent(title=ev.title, detail=ev.detail, status="done")
            )
    return normalized


async def stream_clarify_trace_events(
    task_id: str,
    events: list[ClarificationTraceEvent],
    *,
    interval_sec: float = TRACE_STREAM_INTERVAL_SEC,
    prelude_ms: int = 0,
    awaiting_user: bool = True,
) -> list[ClarificationTraceEvent]:
    """
    Emit trace events one-by-one for progressive UI reveal.
    Returns final events for persistence on clarification form.
    """
    if not events:
        return []

    elapsed = prelude_ms
    for i in range(len(events)):
        await emit_clarify_trace_snapshot(task_id, events, active_index=i, elapsed_ms=elapsed)
        if i < len(events) - 1:
            await asyncio.sleep(interval_sec)
            elapsed += int(interval_sec * 1000)

    final = normalize_trace_for_display(events, awaiting_user=awaiting_user)
    active_idx = len(final) - 1 if awaiting_user else max(0, len(final) - 1)
    await emit_clarify_trace_snapshot(task_id, final, active_index=active_idx, elapsed_ms=elapsed)
    return final


class ClarifyGenerationError(RuntimeError):
    """Clarification LLM or trace generation failed — no silent fallback."""


async def emit_clarify_error(task_id: str, message: str = "系统异常，请重试") -> None:
    await emit_event_by_task_id(
        task_id,
        event_type=EVENT_CLARIFY_ERROR,
        stage="CLARIFYING",
        label=message,
        public_payload={"message": message},
    )


async def emit_trace_prelude(task_id: str) -> None:
    """Immediate first line while LLM / scoring runs."""
    from src.services.pipeline.prompts.clarification import (
        TRACE_PRELUDE_DETAIL,
        TRACE_PRELUDE_TITLE,
    )

    prelude = ClarificationTraceEvent(
        title=TRACE_PRELUDE_TITLE,
        detail=TRACE_PRELUDE_DETAIL,
        status="active",
    )
    await emit_clarify_trace_snapshot(task_id, [prelude], active_index=0, elapsed_ms=0)
