"""Startup recovery for expired leases and stuck runs."""

from __future__ import annotations

from datetime import UTC, datetime

from pycore.core.logger import get_logger
from sqlalchemy import func, or_, select, update

from src.db.models import Task, WorkflowRun
from src.db.session import async_session_maker
from src.workflow.orchestrator import schedule_advance
from src.workflow.stages import TaskStage

logger = get_logger()


def _utcnow() -> datetime:
    return datetime.now(UTC).replace(tzinfo=None)


async def recover_stale_tasks() -> int:
    """Scan tasks with expired lease or stale running workflow runs; reschedule."""
    now = _utcnow()
    recovered = 0

    async with async_session_maker() as session:
        stmt = select(Task).where(
            Task.lease_owner.isnot(None),
            or_(Task.lease_expires_at.is_(None), Task.lease_expires_at < now),
            Task.cancel_requested.is_(False),
            Task.paused.is_(False),
        )
        tasks = (await session.scalars(stmt)).all()

        for task in tasks:
            logger.info(
                "Recovering expired lease",
                task_id=task.id,
                stage=task.running_stage,
            )
            await session.execute(
                update(Task)
                .where(Task.id == task.id)
                .values(lease_owner=None, lease_expires_at=None, running_stage=None)
            )
            run_stmt = (
                select(WorkflowRun)
                .where(
                    WorkflowRun.task_id == task.id,
                    WorkflowRun.status == "running",
                )
                .order_by(WorkflowRun.started_at.desc())
                .limit(1)
            )
            wf_run = await session.scalar(run_stmt)
            if wf_run is not None:
                wf_run.status = "failed"
                wf_run.error = {"code": "LEASE_EXPIRED", "message": "租约过期，服务重启后恢复"}
            recovered += 1

        await session.commit()

    for task in tasks:
        schedule_advance(task.id)

    # Resume theme generation when outline was confirmed but workflow crashed silently.
    async with async_session_maker() as session:
        stuck_stmt = select(Task).where(
            Task.current_stage == TaskStage.OUTLINE_CONFIRMED.value,
            Task.theme_version == 0,
            Task.paused.is_(False),
            Task.cancel_requested.is_(False),
        )
        stuck_tasks = (await session.scalars(stuck_stmt)).all()

    for task in stuck_tasks:
        sp = task.stage_progress or {}
        if sp.get("awaiting_outline_confirm"):
            continue
        logger.info("Recovering stuck OUTLINE_CONFIRMED task (theme pending)", task_id=task.id)
        schedule_advance(task.id)
        recovered += 1

    # Legacy theme gate: sample slide generated but batch slides never started.
    async with async_session_maker() as session:
        from src.db.models import Slide

        theme_gate_stmt = select(Task).where(
            Task.current_stage == TaskStage.THEME_DRAFTED.value,
            Task.paused.is_(False),
            Task.cancel_requested.is_(False),
        )
        theme_stuck = (await session.scalars(theme_gate_stmt)).all()

        for task in theme_stuck:
            sp = task.stage_progress or {}
            if sp.get("awaiting_outline_confirm"):
                continue
            
            # Auto-confirm and proceed if awaiting_theme_confirm is set
            if sp.get("awaiting_theme_confirm"):
                logger.info("Recovering stuck THEME_DRAFTED with awaiting_theme_confirm", task_id=task.id)
                from src.services.confirmation_service import confirm_theme

                result = await confirm_theme(session, task.id)
                await session.commit()
                if result.ok:
                    schedule_advance(task.id)
                    recovered += 1
                else:
                    # Force reschedule even if confirm failed
                    schedule_advance(task.id)
                    recovered += 1
                continue

            # If theme is confirmed but slides haven't started
            if int(task.theme_version or 0) >= 1:
                expected = int(sp.get("page_count") or task.page_count or 0)
                done = int(
                    await session.scalar(
                        select(func.count()).select_from(Slide).where(Slide.task_id == task.id)
                    )
                    or 0
                )
                if expected > 0 and done < expected:
                    logger.info(
                        "Recovering THEME_DRAFTED with incomplete slides",
                        task_id=task.id,
                        slides_done=done,
                        expected=expected,
                    )
                    schedule_advance(task.id)
                    recovered += 1

    # Resume incomplete slide batch (e.g. only sample page 1 exists or partial batch).
    async with async_session_maker() as session:
        from src.db.models import Slide

        batch_stuck_stmt = select(Task).where(
            Task.current_stage.in_(
                [
                    TaskStage.SLIDE_PLANNING.value,
                    TaskStage.STYLE_CONFIRMED.value,
                    TaskStage.CONTENT_GENERATING.value,
                    TaskStage.ASSET_GENERATING.value,
                    TaskStage.HTML_RENDERING.value,
                    TaskStage.VERIFYING.value,
                ]
            ),
            Task.paused.is_(False),
            Task.cancel_requested.is_(False),
        )
        batch_stuck = (await session.scalars(batch_stuck_stmt)).all()

    for task in batch_stuck:
        sp = task.stage_progress or {}
        expected = int(sp.get("page_count") or task.page_count or 0)
        if expected <= 1:
            continue
        async with async_session_maker() as session:
            done = int(
                await session.scalar(
                    select(func.count()).select_from(Slide).where(Slide.task_id == task.id)
                )
                or 0
            )
        if done < expected:
            logger.info(
                "Recovering incomplete slide batch",
                task_id=task.id,
                slides_done=done,
                expected=expected,
                stage=task.current_stage,
            )
            schedule_advance(task.id)
            recovered += 1

    # Resume tasks stranded mid-flight in an early/active research·outline stage
    # (e.g. server reload killed the worker right after clarification confirm).
    # These stages have no user gate and were previously not covered by recovery,
    # so they would stall forever.
    async with async_session_maker() as session:
        early_stmt = select(Task).where(
            Task.current_stage.in_(
                [
                    TaskStage.INTENT_PARSED.value,
                    TaskStage.REQUIREMENT_CONFIRMED.value,
                    TaskStage.RESEARCH_PLANNED.value,
                    TaskStage.RESEARCHING.value,
                    TaskStage.EVIDENCE_READY.value,
                    TaskStage.OUTLINE_GENERATED.value,
                ]
            ),
            Task.lease_owner.is_(None),
            Task.paused.is_(False),
            Task.cancel_requested.is_(False),
        )
        early_stuck = (await session.scalars(early_stmt)).all()

    for task in early_stuck:
        sp = task.stage_progress or {}
        if sp.get("awaiting_clarification") or sp.get("awaiting_outline_confirm"):
            continue
        logger.info(
            "Recovering stalled active-stage task",
            task_id=task.id,
            stage=task.current_stage,
        )
        schedule_advance(task.id)
        recovered += 1

    if recovered:
        logger.info("Recovery scan complete", recovered=recovered)
    return recovered
