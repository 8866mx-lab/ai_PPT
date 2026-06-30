"""LangGraph nodes — thin wrappers over existing pipeline services."""

from __future__ import annotations

import logging

from src.workflow.graph.state import TaskGraphState
from src.workflow.stages import TaskStage, parse_stage

logger = logging.getLogger(__name__)


async def coordinator_node(state: TaskGraphState) -> TaskGraphState:
    """Coordinator: parse brief → decide clarification → gate.

    Absorbs ParseBriefNode + ClarifyNode so all early-stage work lives in one place.
    """
    from src.db.session import async_session_maker
    from src.workflow.orchestrator import get_task_snapshot
    from src.workflow.service import transition_task

    task_id = state.get("task_id", "")
    user_message = state.get("user_message", "")

    async with async_session_maker() as session:
        snapshot = await get_task_snapshot(session, task_id)

    if snapshot is None:
        return {**state, "coordinator_done": True, "need_clarification": False,
                "awaiting_user": False, "current_role": "coordinator"}

    stage = parse_stage(snapshot.current_stage)
    sp = snapshot.stage_progress or {}

    # Already past early-stage territory — just gate-check
    if stage not in {TaskStage.INIT, TaskStage.INTENT_PARSED, TaskStage.CLARIFYING}:
        logger.debug("coordinator_node pass-through", extra={"task_id": task_id, "stage": stage.value})
        return {**state, "coordinator_done": True, "need_clarification": False,
                "awaiting_user": False, "current_role": "coordinator"}

    # Still waiting for user to fill in the clarification form
    if stage == TaskStage.CLARIFYING and sp.get("awaiting_clarification"):
        logger.debug("coordinator_node awaiting clarification", extra={"task_id": task_id})
        return {**state, "coordinator_done": True, "need_clarification": True,
                "awaiting_user": True, "current_role": "coordinator"}

    # ------------------------------------------------------------------ #
    # INIT → parse brief → INTENT_PARSED
    # ------------------------------------------------------------------ #
    if stage == TaskStage.INIT:
        from src.services.pipeline.brief import parse_task_brief
        from src.services.pipeline.clarify_trace_stream import emit_trace_prelude
        from src.workflow.events import EVENT_STAGE_STARTED, emit_event

        await emit_trace_prelude(task_id)
        brief = await parse_task_brief(task_id, user_message)
        async with async_session_maker() as session:
            await transition_task(
                session, task_id, TaskStage.INTENT_PARSED,
                progress=0.05,
                stage_progress_patch={"message": "已解析需求"},
            )
            await emit_event(
                session, task_id,
                event_type=EVENT_STAGE_STARTED,
                stage=TaskStage.INTENT_PARSED.value,
                label=f"主题：{brief.topic}",
                idempotency_key=f"{task_id}:coordinator:intent_parsed",
            )
        stage = TaskStage.INTENT_PARSED
        logger.debug("coordinator_node parsed brief", extra={"task_id": task_id, "topic": brief.topic})

    # ------------------------------------------------------------------ #
    # INTENT_PARSED → generate clarification form → CLARIFYING or REQUIREMENT_CONFIRMED
    # ------------------------------------------------------------------ #
    if stage == TaskStage.INTENT_PARSED:
        from sqlalchemy import func, select

        from src.db.models import UploadedFile
        from src.services import agent_service
        from src.services.pipeline.clarify import acknowledge_without_questions, generate_clarification_form
        from src.workflow.artifact_store import load_artifact
        from src.workflow.events import EVENT_CONFIRMATION_REQUIRED, emit_event
        from src.workflow.schemas.artifacts import TaskBrief as TaskBriefSchema

        async with async_session_maker() as session:
            brief = await load_artifact(session, task_id, "brief", version=0, model=TaskBriefSchema)
            if brief is None or isinstance(brief, dict):
                brief = TaskBriefSchema(topic=user_message[:40])
            upload_count = 0
            try:
                r = await session.execute(
                    select(func.count()).select_from(UploadedFile).where(UploadedFile.task_id == task_id)
                )
                upload_count = int(r.scalar() or 0)
            except Exception:
                pass
            form = await generate_clarification_form(
                session, task_id, brief, user_message=user_message, has_uploads=upload_count > 0
            )

        if form.skipped or not form.questions:
            msg_text = await acknowledge_without_questions(task_id, brief, user_message)
            await agent_service._save_assistant_message(task_id, msg_text)
            async with async_session_maker() as session:
                await transition_task(
                    session, task_id, TaskStage.REQUIREMENT_CONFIRMED,
                    bump_brief_version=True,
                    progress=0.15,
                    stage_progress_patch={"message": "需求已确认", "clarification_skipped": True},
                )
            logger.debug("coordinator_node skipped clarification", extra={"task_id": task_id})
            return {**state, "coordinator_done": True, "need_clarification": False,
                    "awaiting_user": False, "current_role": "coordinator"}

        async with async_session_maker() as session:
            await transition_task(
                session, task_id, TaskStage.CLARIFYING,
                progress=0.1,
                stage_progress_patch={
                    "message": "请确认需求要点",
                    "awaiting_clarification": True,
                    "question_count": len(form.questions),
                    "requirement_summary": [s.model_dump(by_alias=True) for s in form.summary],
                    "trace_events": [e.model_dump(by_alias=True) for e in form.trace_events],
                    "brief_summary": (
                        form.brief_summary.model_dump(by_alias=True) if form.brief_summary else None
                    ),
                    "mandatory_reasons": form.mandatory_reasons,
                },
            )
            await emit_event(
                session, task_id,
                event_type=EVENT_CONFIRMATION_REQUIRED,
                stage=TaskStage.CLARIFYING.value,
                label="请回答澄清问题",
                public_payload={"reason": "clarification"},
                idempotency_key=f"{task_id}:coordinator:confirmation.clarify",
            )
        logger.debug("coordinator_node emitted clarification form",
                     extra={"task_id": task_id, "questions": len(form.questions)})
        return {**state, "coordinator_done": True, "need_clarification": True,
                "awaiting_user": True, "current_role": "coordinator"}

    # CLARIFYING but not awaiting (already submitted, edge case — let planner proceed)
    return {**state, "coordinator_done": True, "need_clarification": False,
            "awaiting_user": False, "current_role": "coordinator"}


async def planner_node(state: TaskGraphState) -> TaskGraphState:
    """Planner role — emits agent.plan and narration."""
    from src.db.session import async_session_maker
    from src.services import agent_service
    from src.workflow.agent_timeline import (
        default_plan_id,
        emit_agent_narration,
        emit_agent_plan,
        step_id_for_index,
    )
    from src.workflow.artifact_store import load_artifact
    from src.workflow.schemas.artifacts import TaskBrief
    from src.workflow.stages import TaskStage

    task_id = state.get("task_id", "")
    user_message = state.get("user_message", "")
    plan_id = default_plan_id(task_id, "research")

    await emit_agent_narration(
        task_id,
        role="planner",
        text="需求已对齐，正在规划资料收集步骤…",
        stage=TaskStage.RESEARCH_PLANNED.value,
    )

    async with async_session_maker() as session:
        brief = await load_artifact(session, task_id, "brief", version=0, model=TaskBrief)
        if brief is None or isinstance(brief, dict):
            brief = TaskBrief(topic=user_message[:40])

        steps_raw = await agent_service._stage_planning(
            user_message,
            {
                "scene_type": "general",
                "audience": brief.audience,
                "page_count": brief.slide_count_target,
            },
        )
        await agent_service._save_plan_steps(task_id, steps_raw)

    plan_steps_payload = [
        {
            "stepId": step_id_for_index(i),
            "stepIndex": i,
            "name": s.get("name", ""),
            "description": s.get("description", ""),
            "status": "pending",
        }
        for i, s in enumerate(steps_raw, start=1)
    ]
    title = f"深入思考 · 总计：{len(plan_steps_payload)} 项任务"
    await emit_agent_plan(
        task_id,
        plan_id=plan_id,
        title=title,
        steps=plan_steps_payload,
        stage=TaskStage.RESEARCH_PLANNED.value,
    )

    await agent_service._emit_status(task_id, TaskStage.RESEARCH_PLANNED, "正在规划检索任务")

    logger.debug("LangGraph planner_node", extra={"task_id": task_id, "plan_id": plan_id, "steps": len(steps_raw)})

    metadata = state.get("metadata", {})
    metadata["steps_raw"] = steps_raw

    return {
        **state,
        "current_role": "planner",
        "planner_done": True,
        "plan_id": plan_id,
        "awaiting_user": False,
        "metadata": metadata,
    }


async def executor_research_node(state: TaskGraphState) -> TaskGraphState:
    """Executor role — executes research step and emits executor events."""
    from src.db.session import async_session_maker
    from src.workflow.artifact_store import load_artifact
    from src.workflow.graph.executor import execute_research_step
    from src.workflow.schemas.artifacts import TaskBrief

    if state.get("executor_research_done"):
        logger.debug("Executor research already done, skip", extra={"task_id": state.get("task_id")})
        return state

    task_id = state.get("task_id", "")
    user_message = state.get("user_message", "")
    plan_id = state.get("plan_id") or ""
    metadata = state.get("metadata", {})
    steps_raw = metadata.get("steps_raw", [])

    async with async_session_maker() as session:
        brief = await load_artifact(session, task_id, "brief", version=0, model=TaskBrief)
        if brief is None or isinstance(brief, dict):
            brief = TaskBrief(topic=user_message[:40])

        plan, items, skipped = await execute_research_step(
            session, task_id, user_message, brief, plan_id, steps_raw
        )

    logger.debug(
        "LangGraph executor_research_node",
        extra={
            "task_id": task_id,
            "evidence_count": len(items),
            "search_skipped": skipped,
        },
    )

    metadata["search_skipped"] = skipped
    return {
        **state,
        "current_role": "executor",
        "executor_research_done": True,
        "active_step_index": 1,
        "metadata": metadata,
    }


async def executor_outline_node(state: TaskGraphState) -> TaskGraphState:
    """Executor role — generates outline and emits agent.presentation."""
    from src.db.session import async_session_maker
    from src.services import agent_service
    from src.services.pipeline.outline import execute_outline_step
    from src.workflow.agent_timeline import default_plan_id
    from src.workflow.artifact_store import load_artifact
    from src.workflow.schemas.artifacts import EvidenceItem, TaskBrief

    if state.get("executor_outline_done"):
        logger.debug("Executor outline already done, skip", extra={"task_id": state.get("task_id")})
        return state

    task_id = state.get("task_id", "")
    user_message = state.get("user_message", "")
    plan_id = state.get("plan_id") or default_plan_id(task_id, "research")

    async with async_session_maker() as session:
        brief = await load_artifact(session, task_id, "brief", version=0, model=TaskBrief)
        if brief is None or isinstance(brief, dict):
            brief = TaskBrief(topic=user_message[:40])

        bundle = await load_artifact(session, task_id, "evidence_bundle", version=1)
        items: list[EvidenceItem] = []
        if isinstance(bundle, dict):
            items = [EvidenceItem.model_validate(x) for x in bundle.get("items", [])]

        outline = await execute_outline_step(
            session,
            task_id,
            user_message,
            brief,
            items,
            plan_id=plan_id,
            emit_events=True,
        )

    # NOTE: No _save_assistant_message here; LangGraph uses Timeline for flow narration.
    logger.debug(
        "LangGraph executor_outline_node",
        extra={"task_id": task_id, "slide_count": len(outline.slides)},
    )

    return {
        **state,
        "current_role": "executor",
        "executor_outline_done": True,
        "active_step_index": 3,
        "plan_id": plan_id,
        "outline_page_count": len(outline.slides),
    }


async def executor_theme_node(state: TaskGraphState) -> TaskGraphState:
    """Executor role — generates theme and sample slide after outline confirmed."""
    from src.db.models import Task
    from src.db.session import async_session_maker
    from src.services.pipeline.theme import generate_deck_theme, generate_sample_slide
    from src.workflow.artifact_store import load_artifact, load_pinned
    from src.workflow.schemas.artifacts import DeckOutline, TaskBrief
    from src.workflow.service import transition_task
    from src.workflow.stages import TaskStage

    if state.get("executor_theme_done"):
        logger.debug("Executor theme already done, skip", extra={"task_id": state.get("task_id")})
        return state

    task_id = state.get("task_id", "")

    async with async_session_maker() as session:
        brief = await load_pinned(session, task_id, "brief", TaskBrief)
        if brief is None:
            brief = await load_artifact(session, task_id, "brief", version=0, model=TaskBrief)
        task = await session.get(Task, task_id)
        outline_ver = int(task.outline_version or 0) if task else 0
        outline = await load_artifact(
            session, task_id, "outline", version=outline_ver, model=DeckOutline
        )
        if outline is None:
            outline = await load_artifact(session, task_id, "outline", version=0, model=DeckOutline)
        if brief is None or outline is None:
            raise RuntimeError("缺少简报或大纲产物")

        theme = await generate_deck_theme(session, task_id, brief, outline)

    sample = await generate_sample_slide(task_id, brief, outline, theme)

    async with async_session_maker() as session:
        from src.workflow.artifact_store import save_artifact
        from src.workflow.checkpoints import create_checkpoint
        from src.workflow.schemas.artifacts import DeckTheme

        task = await session.get(Task, task_id)
        new_ver = int(task.theme_version or 0) + 1 if task else 1
        theme_artifact = await load_artifact(session, task_id, "theme", version=0, model=DeckTheme)
        if theme_artifact:
            await save_artifact(
                session,
                task_id,
                "theme",
                theme_artifact.model_copy(update={"version": new_ver}),
                version=new_ver,
                confirmed=True,
            )

        await transition_task(
            session,
            task_id,
            TaskStage.THEME_DRAFTED,
            progress=0.65,
            stage_progress_patch={
                "message": "主题样页已生成，自动继续逐页生成",
                "awaiting_theme_confirm": False,
                "theme_confirmed": True,
                "sample_slide_index": sample.get("index"),
                "page_count": len(outline.slides),
            },
            record_artifact=(
                "theme",
                None,
                {"sample_index": sample.get("index"), "color_primary": theme.color_tokens.get("primary")},
            ),
        )
        await transition_task(
            session,
            task_id,
            TaskStage.STYLE_CONFIRMED,
            bump_theme_version=True,
            stage_progress_patch={
                "theme_confirmed": True,
                "awaiting_theme_confirm": False,
                "pinned_theme_version": new_ver,
            },
            record_artifact=("theme", None, {"version": new_ver}),
        )
        slide_result = await transition_task(session, task_id, TaskStage.SLIDE_PLANNING)
        if not slide_result.ok:
            raise RuntimeError(
                slide_result.error.message if slide_result.error else "无法进入幻灯片规划"
            )
        await create_checkpoint(session, task_id, stage=TaskStage.STYLE_CONFIRMED)

    from src.workflow.orchestrator import schedule_advance

    # Ensure workflow continues to slide batch generation
    schedule_advance(task_id)
    logger.info(
        "LangGraph executor_theme_node complete, scheduled slide batch",
        extra={"task_id": task_id, "sample_index": sample.get("index"), "page_count": len(outline.slides)},
    )

    logger.debug(
        "LangGraph executor_theme_node",
        extra={"task_id": task_id, "sample_index": sample.get("index")},
    )

    return {
        **state,
        "current_role": "executor",
        "executor_theme_done": True,
        "theme_sample_index": sample.get("index"),
        "outline_page_count": len(outline.slides),
    }


async def executor_slides_node(state: TaskGraphState) -> TaskGraphState:
    """Executor role — batch slide generation after theme confirmed."""
    from src.db.models import Task
    from src.db.session import async_session_maker
    from src.services.slide_service import generate_slides_for_orchestrator
    from src.workflow.service import task_stage
    from src.workflow.snapshot import theme_confirmed_from_task
    from src.workflow.stages import TaskStage

    if state.get("executor_slides_done"):
        logger.debug("Executor slides already done, skip", extra={"task_id": state.get("task_id")})
        return state

    task_id = state.get("task_id", "")
    async with async_session_maker() as session:
        task = await session.get(Task, task_id)
        if task is not None:
            stage = task_stage(task)
            sp = task.stage_progress or {}
            if sp.get("awaiting_theme_confirm") or (
                not theme_confirmed_from_task(task)
                and int(task.theme_version or 0) < 1
                and stage not in {TaskStage.STYLE_CONFIRMED, TaskStage.SLIDE_PLANNING, TaskStage.CONTENT_GENERATING}
            ):
                logger.info(
                    "executor_slides skipped — theme not confirmed yet",
                    extra={"task_id": task_id, "stage": stage.value},
                )
                return {**state, "current_role": "executor"}

    result = await generate_slides_for_orchestrator(task_id)
    total = int(result.get("total", 0) or 0)

    logger.debug(
        "LangGraph executor_slides_node",
        extra={"task_id": task_id, "total_slides": total},
    )

    return {
        **state,
        "current_role": "executor",
        "executor_slides_done": True,
        "total_slides": total,
    }


async def verifier_slides_node(state: TaskGraphState) -> TaskGraphState:
    """Verifier — checks generated slide artifacts."""
    from src.db.session import async_session_maker
    from src.workflow.graph.verifier import verify_slides_artifacts

    task_id = state.get("task_id", "")

    async with async_session_maker() as session:
        outcome = await verify_slides_artifacts(session, task_id)

    metadata = dict(state.get("metadata") or {})
    metadata["verify_issues"] = list(outcome.issues)
    metadata["repair_target"] = outcome.repair_target
    logger.debug(
        "LangGraph verifier_slides_node",
        extra={"task_id": task_id, "passed": outcome.passed, "issues": outcome.issues},
    )
    return {
        **state,
        "current_role": "verifier",
        "verify_slides_passed": outcome.passed,
        "metadata": metadata,
    }


async def verifier_research_node(state: TaskGraphState) -> TaskGraphState:
    """Verifier — checks research/evidence artifacts."""
    from src.db.session import async_session_maker
    from src.workflow.graph.verifier import verify_research_artifacts

    task_id = state.get("task_id", "")
    metadata = dict(state.get("metadata") or {})
    search_skipped = bool(metadata.get("search_skipped"))

    async with async_session_maker() as session:
        outcome = await verify_research_artifacts(session, task_id, search_skipped=search_skipped)

    metadata["verify_issues"] = list(outcome.issues)
    metadata["repair_target"] = outcome.repair_target
    logger.debug(
        "LangGraph verifier_research_node",
        extra={"task_id": task_id, "passed": outcome.passed, "issues": outcome.issues},
    )
    return {
        **state,
        "current_role": "verifier",
        "verify_research_passed": outcome.passed,
        "metadata": metadata,
    }


async def verifier_outline_node(state: TaskGraphState) -> TaskGraphState:
    """Verifier — checks outline artifact."""
    from src.db.session import async_session_maker
    from src.workflow.graph.verifier import verify_outline_artifacts

    task_id = state.get("task_id", "")

    async with async_session_maker() as session:
        outcome = await verify_outline_artifacts(session, task_id)

    metadata = dict(state.get("metadata") or {})
    metadata["verify_issues"] = list(outcome.issues)
    metadata["repair_target"] = outcome.repair_target
    logger.debug(
        "LangGraph verifier_outline_node",
        extra={"task_id": task_id, "passed": outcome.passed, "issues": outcome.issues},
    )
    return {
        **state,
        "current_role": "verifier",
        "verify_outline_passed": outcome.passed,
        "metadata": metadata,
    }


async def planner_repair_research_node(state: TaskGraphState) -> TaskGraphState:
    """Planner repair — re-plan after research verification failure."""
    from src.workflow.agent_timeline import (
        default_plan_id,
        emit_agent_narration,
        emit_agent_plan,
        emit_agent_verify_issue,
        step_id_for_index,
    )
    from src.workflow.stages import TaskStage

    task_id = state.get("task_id", "")
    metadata = dict(state.get("metadata") or {})
    issues = metadata.get("verify_issues") or ["证据校验未通过"]
    repair_count = int(metadata.get("research_repair_count", 0)) + 1
    metadata["research_repair_count"] = repair_count
    plan_id = f"{default_plan_id(task_id, 'research')}-repair-{repair_count}"

    issue_text = f"资料收集校验未通过：{'; '.join(issues[:3])}"
    await emit_agent_verify_issue(
        task_id,
        text=issue_text,
        stage=TaskStage.EVIDENCE_READY.value,
    )
    await emit_agent_narration(
        task_id,
        role="planner",
        text="校验发现问题，正在重新规划资料收集步骤…",
        stage=TaskStage.RESEARCH_PLANNED.value,
    )
    await emit_agent_plan(
        task_id,
        plan_id=plan_id,
        title="修复计划 · 重新收集资料",
        steps=[
            {
                "stepId": step_id_for_index(1),
                "stepIndex": 1,
                "name": "重新检索与归纳",
                "description": issue_text,
                "status": "pending",
            }
        ],
        stage=TaskStage.RESEARCH_PLANNED.value,
    )

    return {
        **state,
        "current_role": "planner",
        "executor_research_done": False,
        "verify_research_passed": False,
        "plan_id": plan_id,
        "metadata": metadata,
    }


async def planner_repair_outline_node(state: TaskGraphState) -> TaskGraphState:
    """Planner repair — re-plan after outline verification failure."""
    from src.workflow.agent_timeline import (
        default_plan_id,
        emit_agent_narration,
        emit_agent_plan,
        emit_agent_verify_issue,
        step_id_for_index,
    )
    from src.workflow.stages import TaskStage

    task_id = state.get("task_id", "")
    metadata = dict(state.get("metadata") or {})
    issues = metadata.get("verify_issues") or ["大纲校验未通过"]
    repair_count = int(metadata.get("outline_repair_count", 0)) + 1
    metadata["outline_repair_count"] = repair_count
    plan_id = f"{default_plan_id(task_id, 'research')}-outline-repair-{repair_count}"

    issue_text = f"大纲校验未通过：{'; '.join(issues[:3])}"
    await emit_agent_verify_issue(
        task_id,
        text=issue_text,
        stage=TaskStage.OUTLINE_GENERATED.value,
    )
    await emit_agent_narration(
        task_id,
        role="planner",
        text="大纲结构需要调整，正在重新生成…",
        stage=TaskStage.EVIDENCE_READY.value,
    )
    await emit_agent_plan(
        task_id,
        plan_id=plan_id,
        title="修复计划 · 重新生成大纲",
        steps=[
            {
                "stepId": step_id_for_index(3),
                "stepIndex": 3,
                "name": "重新构建演示大纲",
                "description": issue_text,
                "status": "pending",
            }
        ],
        stage=TaskStage.EVIDENCE_READY.value,
    )

    return {
        **state,
        "current_role": "planner",
        "executor_outline_done": False,
        "verify_outline_passed": False,
        "plan_id": plan_id,
        "metadata": metadata,
    }
