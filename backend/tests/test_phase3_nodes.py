"""Phase 3 workflow node and confirmation gate tests."""

from __future__ import annotations

import uuid
from unittest.mock import AsyncMock, patch

import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncEngine, async_sessionmaker

from src.db.models import Task, TaskArtifact
from src.workflow.artifact_store import load_artifact, save_artifact
from src.workflow.brief_defaults import apply_brief_defaults
from src.workflow.groups import is_outline_locked, is_theme_locked
from src.workflow.schemas.artifacts import DeckOutline, DeckSlide, DeckTheme, TaskBrief
from src.workflow.service import task_stage, transition_task
from src.workflow.stages import TaskStage
from src.workflow.transitions import is_transition_allowed, TransitionContext


@pytest.mark.asyncio
async def test_brief_defaults_fast_path() -> None:
    brief = apply_brief_defaults({"title": "AI 课件", "page_count": 8}, user_message="做一份 AI 课件")
    assert brief.topic
    assert brief.slide_count_target == 8
    assert brief.defaults_accepted  # some fields defaulted


@pytest.mark.asyncio
async def test_no_clarification_skips_to_requirement_confirmed(
    test_engine: AsyncEngine,
    test_client: AsyncClient,
) -> None:
    import src.db.session as db_session
    from src.workflow.nodes.pipeline_nodes import ClarifyNode
    from src.workflow.nodes.base import NodeContext
    from src.workflow.snapshot import build_task_snapshot

    session_factory = async_sessionmaker(test_engine, expire_on_commit=False)
    db_session.async_session_maker = session_factory

    async with session_factory() as session:
        task = Task(title="t", current_stage=TaskStage.INTENT_PARSED.value)
        session.add(task)
        await session.commit()
        await session.refresh(task)
        brief = TaskBrief(topic="明确主题", purpose="教学", audience="学生", slideCountTarget=8)
        await save_artifact(session, task.id, "brief", brief, version=0)

    snap = build_task_snapshot(task)
    node = ClarifyNode()
    assert node.can_run(snap)

    with patch(
        "src.services.pipeline.clarify.generate_clarification_form",
        new_callable=AsyncMock,
        return_value=__import__(
            "src.workflow.schemas.artifacts", fromlist=["ClarificationForm"]
        ).ClarificationForm(skipped=True, questions=[]),
    ), patch(
        "src.services.pipeline.clarify.acknowledge_without_questions",
        new_callable=AsyncMock,
        return_value="已理解",
    ), patch("src.services.agent_service._save_assistant_message", new_callable=AsyncMock):
        ctx = NodeContext(task_id=task.id, run_id="r1", snapshot=snap, user_message="hello")
        out = await node.run(ctx)
    assert out.target_stage == TaskStage.REQUIREMENT_CONFIRMED
    assert out.auto_continue is True


@pytest.mark.asyncio
async def test_outline_unconfirmed_blocks_theme_transition() -> None:
    err = is_transition_allowed(
        TaskStage.OUTLINE_GENERATED,
        TaskStage.THEME_DRAFTED,
        TransitionContext(outline_confirmed=False, outline_version=0),
    )
    assert err is not None
    assert err.code == "OUTLINE_NOT_CONFIRMED"


@pytest.mark.asyncio
async def test_theme_unconfirmed_blocks_slide_planning() -> None:
    err = is_transition_allowed(
        TaskStage.OUTLINE_CONFIRMED,
        TaskStage.SLIDE_PLANNING,
        TransitionContext(outline_confirmed=True, outline_version=1, theme_confirmed=False, theme_version=0),
    )
    assert err is not None
    assert err.code == "THEME_NOT_CONFIRMED"


@pytest.mark.asyncio
async def test_confirm_outline_idempotent(test_engine: AsyncEngine, test_client: AsyncClient) -> None:
    session_factory = async_sessionmaker(test_engine, expire_on_commit=False)
    r = await test_client.post("/api/tasks", json={"title": "幂等大纲"})
    task_id = r.json()["data"]["id"]

    async with session_factory() as session:
        from src.db.models import OutlinePage

        session.add(
            OutlinePage(task_id=task_id, index=1, title="封面", bullet_points=[], sort_order=1)
        )
        await transition_task(session, task_id, TaskStage.OUTLINE_GENERATED)
        await session.commit()

    with patch("src.workflow.orchestrator.schedule_advance", lambda *a, **k: None):
        r1 = await test_client.post(f"/api/tasks/{task_id}/outline/confirm")
        r2 = await test_client.post(f"/api/tasks/{task_id}/outline/confirm")
    assert r1.status_code == 200
    assert r2.status_code == 200

    async with session_factory() as session:
        task = await session.get(Task, task_id)
        assert task is not None
        assert int(task.outline_version or 0) == 1


@pytest.mark.asyncio
async def test_outline_edit_bumps_draft_not_confirmed_version(test_engine: AsyncEngine) -> None:
    from src.services.confirmation_service import update_outline_deck

    session_factory = async_sessionmaker(test_engine, expire_on_commit=False)
    async with session_factory() as session:
        task = Task(title="v", current_stage=TaskStage.OUTLINE_GENERATED.value)
        session.add(task)
        await session.commit()
        await session.refresh(task)

        outline = DeckOutline(
            deckTitle="original",
            slides=[DeckSlide(slideId=str(uuid.uuid4()), index=1, title="p1", keyPoints=["a"])],
        )
        await save_artifact(session, task.id, "outline", outline, version=0)

        new_outline = outline.model_copy(update={"deck_title": "updated"})
        result = await update_outline_deck(session, task.id, new_outline)
        assert result.ok
        assert int(task.outline_version or 0) == 0

        loaded = await load_artifact(session, task.id, "outline", version=0, model=DeckOutline)
        assert loaded is not None
        assert loaded.deck_title == "updated"


@pytest.mark.asyncio
async def test_confirm_theme_starts_slides_not_outline_confirm(
    test_engine: AsyncEngine,
    test_client: AsyncClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    called: list[str] = []
    monkeypatch.setattr(
        "src.services.slide_service.start_slide_generation",
        lambda tid: called.append(tid),
    )
    monkeypatch.setattr("src.workflow.orchestrator.schedule_advance", lambda *a, **k: None)

    session_factory = async_sessionmaker(test_engine, expire_on_commit=False)
    r = await test_client.post("/api/tasks", json={"title": "主题确认"})
    task_id = r.json()["data"]["id"]

    async with session_factory() as session:
        from src.db.models import OutlinePage
        from src.workflow.service import ensure_outline_ready_for_confirm

        session.add(
            OutlinePage(task_id=task_id, index=1, title="cover", bullet_points=[], sort_order=1)
        )
        await session.commit()
        await ensure_outline_ready_for_confirm(session, task_id)
        await transition_task(
            session,
            task_id,
            TaskStage.OUTLINE_CONFIRMED,
            bump_outline_version=True,
            stage_progress_patch={"outline_confirmed": True},
        )
        await transition_task(
            session,
            task_id,
            TaskStage.THEME_DRAFTED,
            stage_progress_patch={"awaiting_theme_confirm": True},
        )
        theme = DeckTheme(colorTokens={"primary": "#000"}, version=0)
        await save_artifact(session, task_id, "theme", theme, version=0)
        await session.commit()

    r2 = await test_client.post(f"/api/tasks/{task_id}/theme/confirm")
    assert r2.status_code == 200
    assert called == [task_id]


@pytest.mark.asyncio
async def test_single_slide_failure_does_not_fail_all(test_engine: AsyncEngine) -> None:
    from src.services import slide_service

    session_factory = async_sessionmaker(test_engine, expire_on_commit=False)
    async with session_factory() as session:
        from src.db.models import OutlinePage

        task = Task(title="partial", current_stage=TaskStage.SLIDE_PLANNING.value, outline_version=1, theme_version=1)
        session.add(task)
        await session.flush()
        session.add(OutlinePage(task_id=task.id, index=1, title="p1", bullet_points=[], sort_order=1))
        session.add(OutlinePage(task_id=task.id, index=2, title="p2", bullet_points=[], sort_order=2))
        await session.commit()
        task_id = task.id

    calls = {"n": 0}

    async def fake_gen(*args, **kwargs):
        calls["n"] += 1
        if calls["n"] == 1:
            raise RuntimeError("page 1 fail")
        return ("<html/>", "pass", "sid")

    slide_service.async_session_maker = session_factory
    with patch.object(slide_service, "_generate_one_slide", side_effect=fake_gen), patch.object(
        slide_service, "_emit_status", new_callable=AsyncMock
    ), patch.object(slide_service, "_update_task_status", new_callable=AsyncMock), patch.object(
        slide_service, "create_checkpoint_by_task_id", new_callable=AsyncMock, create=True
    ):
        with patch("src.workflow.checkpoints.create_checkpoint_by_task_id", new_callable=AsyncMock):
            result = await slide_service._generate_slides_inner(task_id)

    assert result.get("failed") or calls["n"] == 2


@pytest.mark.asyncio
async def test_pinned_outline_version_used_in_context(test_engine: AsyncEngine) -> None:
    from src.services import slide_service

    session_factory = async_sessionmaker(test_engine, expire_on_commit=False)
    async with session_factory() as session:
        task = Task(
            title="old",
            current_stage=TaskStage.SLIDE_PLANNING.value,
            outline_version=2,
            theme_version=1,
        )
        session.add(task)
        await session.commit()
        await session.refresh(task)
        outline_v2 = DeckOutline(deckTitle="confirmed", slides=[], version=2)
        outline_v0 = DeckOutline(deckTitle="draft", slides=[], version=0)
        await save_artifact(session, task.id, "outline", outline_v0, version=0)
        await save_artifact(session, task.id, "outline", outline_v2, version=2, confirmed=True)
        task_id = task.id

    slide_service.async_session_maker = session_factory
    ctx = await slide_service._get_task_context(task_id)
    assert ctx["pinned_outline_version"] == 2
    assert ctx["deck_outline"]["deckTitle"] == "confirmed"
