"""Executor logic for LangGraph research step (M3-001)."""

from __future__ import annotations

import uuid
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from src.services import agent_service, search_adapter
from src.workflow.agent_timeline import (
    emit_agent_narration,
    emit_agent_plan_step,
    emit_agent_read,
    emit_agent_search,
    emit_agent_summary,
    step_id_for_index,
)
from src.workflow.artifact_store import save_artifact
from src.workflow.schemas.artifacts import EvidenceItem, ResearchPlan, ResearchPlanStep, TaskBrief
from src.workflow.stages import TaskStage
from src.workflow.transitions import TransitionContext


async def execute_research_step(
    session: AsyncSession,
    task_id: str,
    user_message: str,
    brief: TaskBrief,
    plan_id: str,
    steps_raw: list[dict[str, Any]],
) -> tuple[ResearchPlan, list[EvidenceItem], bool]:
    """Execute research step (executor role) — emits executor events only.

    Args:
        session: Database session
        task_id: Task ID
        user_message: User message
        brief: Task brief
        plan_id: Plan ID from planner
        steps_raw: Raw plan steps from planner

    Returns:
        (plan, evidence items, search_skipped)

    This function emits:
    - agent.narration (role=executor)
    - agent.search / agent.read / agent.summary
    - agent.plan.step (status updates)

    It does NOT emit:
    - agent.plan (planner's responsibility)
    - agent.narration (role=planner)
    """
    plan = ResearchPlan(
        steps=[
            ResearchPlanStep(
                stepId=str(uuid.uuid4()),
                name=s.get("name", ""),
                description=s.get("description", ""),
            )
            for s in steps_raw
        ]
    )

    search_skipped = brief.research_mode == "skip" or not search_adapter.is_search_available()

    if steps_raw:
        await emit_agent_plan_step(
            task_id,
            plan_id=plan_id,
            step_id=step_id_for_index(1),
            step_index=1,
            status="running",
            stage=TaskStage.RESEARCHING.value,
        )
        await agent_service._update_step_status(task_id, 1, "running")

    if search_skipped:
        plan = plan.model_copy(update={"skipped": True, "skipReason": "检索已跳过或未配置"})
        search_results: list[dict[str, str]] = []
        await emit_agent_narration(
            task_id,
            role="executor",
            text="联网检索未启用,将基于你的描述与已上传文件继续整理内容。",
            stage=TaskStage.EVIDENCE_READY.value,
        )
        await agent_service._emit_status(
            task_id,
            TaskStage.EVIDENCE_READY,
            "联网检索已跳过，进入证据整理",
            set_research_skipped=True,
            context=TransitionContext(research_skipped=True),
            progress=0.35,
        )
    else:
        await emit_agent_narration(
            task_id,
            role="executor",
            text="正在为你搜集相关资料，请稍候…",
            stage=TaskStage.RESEARCHING.value,
        )
        await agent_service._emit_status(task_id, TaskStage.RESEARCHING, "正在联网检索素材")
        query = f"{brief.topic} {user_message}".strip()
        await emit_agent_search(
            task_id,
            query=query,
            stage=TaskStage.RESEARCHING.value,
        )
        search_results = await search_adapter.web_search(query, count=8)
        for r in search_results[:8]:
            url = r.get("url", "")
            if url:
                await emit_agent_read(
                    task_id,
                    url=url,
                    title=r.get("title", url),
                    stage=TaskStage.RESEARCHING.value,
                )
        await emit_agent_summary(
            task_id,
            text="已得到初步检索结果，正在归纳要点与来源。",
            stage=TaskStage.EVIDENCE_READY.value,
        )
        await agent_service._emit_status(task_id, TaskStage.EVIDENCE_READY, "证据材料已就绪", progress=0.45)

    if steps_raw:
        await emit_agent_plan_step(
            task_id,
            plan_id=plan_id,
            step_id=step_id_for_index(1),
            step_index=1,
            status="completed",
            stage=TaskStage.EVIDENCE_READY.value,
        )
        await agent_service._update_step_status(task_id, 1, "done")
    if len(steps_raw) >= 2:
        await emit_agent_plan_step(
            task_id,
            plan_id=plan_id,
            step_id=step_id_for_index(2),
            step_index=2,
            status="running",
            stage=TaskStage.EVIDENCE_READY.value,
        )
        await agent_service._update_step_status(task_id, 2, "running")

    summary_points = await agent_service._stage_summarize(user_message, search_results)
    await agent_service._save_evidence(
        task_id, summary_points, search_results, search_skipped=search_skipped
    )

    items: list[EvidenceItem] = []
    for r in search_results:
        items.append(
            EvidenceItem(
                evidenceId=str(uuid.uuid4()),
                type="web_search",
                title=r.get("title", ""),
                summary=r.get("snippet", ""),
                sourceUrl=r.get("url"),
            )
        )
    for p in summary_points:
        items.append(
            EvidenceItem(
                evidenceId=str(uuid.uuid4()),
                type="summary",
                title="归纳要点",
                summary=str(p.get("text", "")),
                confidence=float(p.get("confidence", 0.85)),
            )
        )

    await save_artifact(session, task_id, "research_plan", plan, version=1, confirmed=True)
    await save_artifact(
        session,
        task_id,
        "evidence_bundle",
        {"items": [i.model_dump(by_alias=True) for i in items]},
        version=1,
        confirmed=True,
    )

    if len(steps_raw) >= 2:
        await emit_agent_plan_step(
            task_id,
            plan_id=plan_id,
            step_id=step_id_for_index(2),
            step_index=2,
            status="completed",
            stage=TaskStage.EVIDENCE_READY.value,
        )
        await agent_service._update_step_status(task_id, 2, "done")

    return plan, items, search_skipped
