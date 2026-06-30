"""Emit user-visible Agent Timeline events (C→P→E→V presentation layer)."""

from __future__ import annotations

import uuid
from typing import Any, Literal

from src.workflow.events import (
    EVENT_AGENT_NARRATION,
    EVENT_AGENT_PLAN,
    EVENT_AGENT_PLAN_STEP,
    EVENT_AGENT_PRESENTATION,
    EVENT_AGENT_READ,
    EVENT_AGENT_SEARCH,
    EVENT_AGENT_SUMMARY,
    EVENT_AGENT_VERIFY_ISSUE,
    emit_event_by_task_id,
)

AgentRole = Literal["coordinator", "planner", "executor", "verifier"]
PlanStepStatus = Literal["pending", "running", "completed", "failed"]


def _map_step_status(status: str) -> PlanStepStatus:
    if status in ("done", "completed"):
        return "completed"
    if status == "running":
        return "running"
    if status == "failed":
        return "failed"
    return "pending"


async def emit_agent_narration(
    task_id: str,
    *,
    role: AgentRole,
    text: str,
    stage: str,
    run_id: str | None = None,
) -> None:
    if not text.strip():
        return
    preview = text.strip()[:80]
    await emit_event_by_task_id(
        task_id,
        event_type=EVENT_AGENT_NARRATION,
        stage=stage,
        label=preview,
        run_id=run_id,
        public_payload={"role": role, "text": text.strip()},
        idempotency_key=None,
    )


async def emit_agent_plan(
    task_id: str,
    *,
    plan_id: str,
    title: str,
    steps: list[dict[str, Any]],
    stage: str,
    run_id: str | None = None,
) -> None:
    normalized = []
    for i, s in enumerate(steps, start=1):
        normalized.append(
            {
                "stepId": s.get("stepId") or s.get("step_id") or f"step-{i}",
                "stepIndex": s.get("stepIndex") or s.get("step_index") or i,
                "name": s.get("name", f"步骤 {i}"),
                "description": s.get("description", ""),
                "status": _map_step_status(str(s.get("status", "pending"))),
            }
        )
    await emit_event_by_task_id(
        task_id,
        event_type=EVENT_AGENT_PLAN,
        stage=stage,
        label=title,
        run_id=run_id,
        public_payload={
            "planId": plan_id,
            "title": title,
            "steps": normalized,
            "total": len(normalized),
        },
        idempotency_key=f"{task_id}:{plan_id}:plan",
    )


async def emit_agent_plan_step(
    task_id: str,
    *,
    plan_id: str,
    step_id: str,
    step_index: int,
    status: PlanStepStatus,
    stage: str,
    run_id: str | None = None,
) -> None:
    await emit_event_by_task_id(
        task_id,
        event_type=EVENT_AGENT_PLAN_STEP,
        stage=stage,
        label=f"步骤 {step_index}",
        run_id=run_id,
        public_payload={
            "planId": plan_id,
            "stepId": step_id,
            "stepIndex": step_index,
            "status": status,
        },
        idempotency_key=f"{task_id}:{plan_id}:{step_id}:{status}",
    )


async def emit_agent_search(
    task_id: str,
    *,
    query: str,
    stage: str,
    url: str | None = None,
    run_id: str | None = None,
) -> None:
    await emit_event_by_task_id(
        task_id,
        event_type=EVENT_AGENT_SEARCH,
        stage=stage,
        label=query[:120],
        run_id=run_id,
        public_payload={"query": query, "url": url},
    )


async def emit_agent_read(
    task_id: str,
    *,
    url: str,
    title: str,
    stage: str,
    run_id: str | None = None,
) -> None:
    await emit_event_by_task_id(
        task_id,
        event_type=EVENT_AGENT_READ,
        stage=stage,
        label=title[:120] or url[:120],
        run_id=run_id,
        public_payload={"url": url, "title": title},
    )


async def emit_agent_summary(
    task_id: str,
    *,
    text: str,
    stage: str,
    view_ref: str | None = None,
    run_id: str | None = None,
) -> None:
    if not text.strip():
        return
    await emit_event_by_task_id(
        task_id,
        event_type=EVENT_AGENT_SUMMARY,
        stage=stage,
        label=text.strip()[:80],
        run_id=run_id,
        public_payload={"text": text.strip(), "viewRef": view_ref},
    )


async def emit_agent_presentation(
    task_id: str,
    *,
    action: str,
    detail: str,
    stage: str,
    run_id: str | None = None,
) -> None:
    await emit_event_by_task_id(
        task_id,
        event_type=EVENT_AGENT_PRESENTATION,
        stage=stage,
        label=detail[:120],
        run_id=run_id,
        public_payload={"action": action, "detail": detail},
    )


async def emit_agent_verify_issue(
    task_id: str,
    *,
    text: str,
    stage: str,
    slide_index: int | None = None,
    run_id: str | None = None,
) -> None:
    await emit_event_by_task_id(
        task_id,
        event_type=EVENT_AGENT_VERIFY_ISSUE,
        stage=stage,
        label=text[:120],
        run_id=run_id,
        public_payload={"text": text, "slideIndex": slide_index},
    )


def default_plan_id(task_id: str, suffix: str = "main") -> str:
    return f"plan-{task_id}-{suffix}"


def step_id_for_index(index: int) -> str:
    return f"step-{index}"
