"""Artifact verifiers for LangGraph C→P→E→V pipeline (M4)."""

from __future__ import annotations

from dataclasses import dataclass

from sqlalchemy.ext.asyncio import AsyncSession

from src.workflow.artifact_store import load_artifact
from src.workflow.schemas.artifacts import DeckOutline, EvidenceItem, TaskBrief


@dataclass(frozen=True)
class VerifyOutcome:
    passed: bool
    issues: tuple[str, ...]
    repair_target: str  # "research" | "outline"


async def verify_research_artifacts(
    session: AsyncSession,
    task_id: str,
    *,
    search_skipped: bool = False,
) -> VerifyOutcome:
    """Verify evidence bundle after executor research step."""
    if search_skipped:
        return VerifyOutcome(passed=True, issues=(), repair_target="research")

    bundle = await load_artifact(session, task_id, "evidence_bundle", version=1)
    items: list[EvidenceItem] = []
    if isinstance(bundle, dict):
        items = [EvidenceItem.model_validate(x) for x in bundle.get("items", [])]

    if not items:
        return VerifyOutcome(
            passed=False,
            issues=("未收集到有效证据材料",),
            repair_target="research",
        )

    brief = await load_artifact(session, task_id, "brief", version=0, model=TaskBrief)
    if brief is None or (isinstance(brief, TaskBrief) and not brief.topic.strip()):
        return VerifyOutcome(
            passed=False,
            issues=("任务 brief 缺少主题信息",),
            repair_target="research",
        )

    return VerifyOutcome(passed=True, issues=(), repair_target="research")


async def verify_outline_artifacts(session: AsyncSession, task_id: str) -> VerifyOutcome:
    """Verify deck outline after executor outline step."""
    outline = await load_artifact(session, task_id, "outline", version=0, model=DeckOutline)
    if outline is None or isinstance(outline, dict):
        return VerifyOutcome(
            passed=False,
            issues=("大纲 artifact 缺失",),
            repair_target="outline",
        )

    slides = getattr(outline, "slides", None) or []
    if len(slides) < 1:
        return VerifyOutcome(
            passed=False,
            issues=("大纲页数为 0，无法进入确认",),
            repair_target="outline",
        )

    empty_titles = [s for s in slides if not str(getattr(s, "title", "") or "").strip()]
    if len(empty_titles) == len(slides):
        return VerifyOutcome(
            passed=False,
            issues=("大纲页面标题均为空",),
            repair_target="outline",
        )

    return VerifyOutcome(passed=True, issues=(), repair_target="outline")


async def verify_slides_artifacts(session: AsyncSession, task_id: str) -> VerifyOutcome:
    """Verify generated slides have renderable HTML."""
    from sqlalchemy import func, select

    from src.db.models import Slide

    total = await session.scalar(
        select(func.count()).select_from(Slide).where(Slide.task_id == task_id)
    )
    if not total:
        return VerifyOutcome(
            passed=False,
            issues=("未生成任何幻灯片",),
            repair_target="slides",
        )

    with_html = await session.scalar(
        select(func.count())
        .select_from(Slide)
        .where(Slide.task_id == task_id, Slide.html_code.isnot(None), Slide.html_code != "")
    )
    if not with_html:
        return VerifyOutcome(
            passed=False,
            issues=("幻灯片缺少可预览 HTML",),
            repair_target="slides",
        )

    return VerifyOutcome(passed=True, issues=(), repair_target="slides")
