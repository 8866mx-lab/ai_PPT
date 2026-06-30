"""Tests for outline management (T-011) and slide routes (T-012/T-013).

All tests use the in-memory SQLite test client from conftest.py.
Slide generation background tasks are patched to avoid real LLM/image calls.
"""

from __future__ import annotations

import uuid

import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, async_sessionmaker


@pytest.fixture
async def task_with_outline(test_client: AsyncClient) -> str:
    """Create a task and seed it with outline pages; return task_id."""
    # Create task
    r = await test_client.post("/api/tasks", json={"title": "大纲测试任务"})
    assert r.status_code == 200
    task_id: str = r.json()["data"]["id"]

    # Seed outline pages directly via PUT
    pages = [
        {"id": "", "index": 1, "title": "封面", "bullet_points": ["副标题"], "sort_order": 1},
        {"id": "", "index": 2, "title": "目录", "bullet_points": ["第一章", "第二章"], "sort_order": 2},
        {
            "id": "",
            "index": 3,
            "title": "核心内容",
            "bullet_points": ["要点A", "要点B"],
            "sort_order": 3,
        },
    ]
    r2 = await test_client.put(f"/api/tasks/{task_id}/outline", json={"pages": pages})
    assert r2.status_code == 200
    return task_id


# ---------------------------------------------------------------------------
# GET /outline
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_get_outline_empty(test_client: AsyncClient) -> None:
    """GET outline on a brand-new task returns empty pages list."""
    r = await test_client.post("/api/tasks", json={"title": "空大纲"})
    task_id = r.json()["data"]["id"]

    r2 = await test_client.get(f"/api/tasks/{task_id}/outline")
    assert r2.status_code == 200
    data = r2.json()["data"]
    assert data["pages"] == []


@pytest.mark.asyncio
async def test_get_outline_returns_pages(task_with_outline: str, test_client: AsyncClient) -> None:
    """GET outline returns seeded pages."""
    r = await test_client.get(f"/api/tasks/{task_with_outline}/outline")
    assert r.status_code == 200
    pages = r.json()["data"]["pages"]
    assert len(pages) == 3
    assert pages[0]["title"] == "封面"
    assert pages[1]["title"] == "目录"


@pytest.mark.asyncio
async def test_get_outline_404(test_client: AsyncClient) -> None:
    r = await test_client.get("/api/tasks/nonexistent-id/outline")
    assert r.status_code == 404


# ---------------------------------------------------------------------------
# PUT /outline
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_put_outline_updates(task_with_outline: str, test_client: AsyncClient) -> None:
    """PUT outline with new pages replaces existing."""
    new_pages = [
        {"id": "", "index": 1, "title": "新封面", "bullet_points": [], "sort_order": 1},
        {"id": "", "index": 2, "title": "新目录", "bullet_points": ["章节一"], "sort_order": 2},
    ]
    r = await test_client.put(
        f"/api/tasks/{task_with_outline}/outline", json={"pages": new_pages}
    )
    assert r.status_code == 200
    assert r.json()["data"]["updated"] is True

    # Verify update persisted
    r2 = await test_client.get(f"/api/tasks/{task_with_outline}/outline")
    pages = r2.json()["data"]["pages"]
    assert len(pages) == 2
    assert pages[0]["title"] == "新封面"


@pytest.mark.asyncio
async def test_put_outline_404(test_client: AsyncClient) -> None:
    r = await test_client.put(
        "/api/tasks/bad-id/outline", json={"pages": []}
    )
    assert r.status_code == 404


# ---------------------------------------------------------------------------
# POST /outline/confirm
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_confirm_outline_empty_returns_422(test_client: AsyncClient) -> None:
    """Confirming an empty outline returns 422."""
    r = await test_client.post("/api/tasks", json={"title": "空大纲任务"})
    task_id = r.json()["data"]["id"]

    r2 = await test_client.post(f"/api/tasks/{task_id}/outline/confirm")
    assert r2.status_code == 422
    assert "大纲为空" in r2.json()["message"]


@pytest.mark.asyncio
async def test_confirm_outline_success(
    task_with_outline: str,
    test_client: AsyncClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Confirm outline sets status and returns confirmed_at (theme step follows separately)."""
    monkeypatch.setattr(
        "src.workflow.orchestrator.schedule_advance",
        lambda *a, **k: None,
    )

    r = await test_client.post(f"/api/tasks/{task_with_outline}/outline/confirm")
    assert r.status_code == 200
    data = r.json()["data"]
    assert data["status"] == "awaiting_outline_confirm"
    assert data["ui_step"] == 4
    assert "confirmed_at" in data


@pytest.mark.asyncio
async def test_confirm_outline_idempotent_on_second_call(
    task_with_outline: str,
    test_client: AsyncClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Second confirm returns 200 idempotent (outline already locked)."""
    monkeypatch.setattr(
        "src.workflow.orchestrator.schedule_advance",
        lambda *a, **k: None,
    )

    r1 = await test_client.post(f"/api/tasks/{task_with_outline}/outline/confirm")
    assert r1.status_code == 200

    r2 = await test_client.post(f"/api/tasks/{task_with_outline}/outline/confirm")
    assert r2.status_code == 200


@pytest.mark.asyncio
async def test_put_outline_409_after_confirm(
    task_with_outline: str,
    test_client: AsyncClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """PUT outline after confirmation returns 409."""
    monkeypatch.setattr(
        "src.workflow.orchestrator.schedule_advance",
        lambda *a, **k: None,
    )

    await test_client.post(f"/api/tasks/{task_with_outline}/outline/confirm")

    r = await test_client.put(
        f"/api/tasks/{task_with_outline}/outline",
        json={"pages": [{"id": "", "index": 1, "title": "x", "bullet_points": [], "sort_order": 1}]},
    )
    assert r.status_code == 409
    assert "大纲已确认" in r.json()["message"]


# ---------------------------------------------------------------------------
# Slide routes (T-012)
# ---------------------------------------------------------------------------


@pytest.fixture
async def task_with_slides(test_client: AsyncClient, test_engine: AsyncEngine) -> str:
    """Create a task and seed it with a slide row using the test DB."""
    from src.db.models import Slide, Task
    from src.workflow.stages import TaskStage

    r = await test_client.post("/api/tasks", json={"title": "幻灯片测试"})
    task_id: str = r.json()["data"]["id"]

    session_factory = async_sessionmaker(test_engine, class_=AsyncSession, expire_on_commit=False)
    async with session_factory() as session:
        slide = Slide(
            id=str(uuid.uuid4()),
            task_id=task_id,
            index=1,
            title="封面",
            html_code='<section class="slide"><h1>测试</h1></section>',
            slide_plan={"layout_type": "cover", "content_blocks": [], "visual_hints": []},
            assets={"images": [], "chart_config": None, "matched_files": []},
            verify_status="pass",
        )
        session.add(slide)
        task = await session.get(Task, task_id)
        assert task is not None
        task.current_stage = TaskStage.PREVIEW_READY.value
        task.status = "completed"
        task.outline_version = 1
        task.theme_version = 1
        task.stage_progress = {"outline_confirmed": True, "theme_confirmed": True}
        await session.commit()

    return task_id


@pytest.mark.asyncio
async def test_list_slides_empty(test_client: AsyncClient) -> None:
    r = await test_client.post("/api/tasks", json={"title": "无幻灯片"})
    task_id = r.json()["data"]["id"]
    r2 = await test_client.get(f"/api/tasks/{task_id}/slides")
    assert r2.status_code == 200
    assert r2.json()["data"]["items"] == []
    assert r2.json()["data"]["total"] == 0


@pytest.mark.asyncio
async def test_list_slides_returns_items(
    task_with_slides: str, test_client: AsyncClient
) -> None:
    r = await test_client.get(f"/api/tasks/{task_with_slides}/slides")
    assert r.status_code == 200
    data = r.json()["data"]
    assert data["total"] == 1
    assert data["items"][0]["index"] == 1
    assert data["items"][0]["verify_status"] == "pass"


@pytest.mark.asyncio
async def test_get_slide_detail(task_with_slides: str, test_client: AsyncClient) -> None:
    r = await test_client.get(f"/api/tasks/{task_with_slides}/slides/1")
    assert r.status_code == 200
    data = r.json()["data"]
    assert data["index"] == 1
    assert data["task_id"] == task_with_slides
    assert "html_code" in data
    assert data["verify_status"] == "pass"


@pytest.mark.asyncio
async def test_get_slide_404(test_client: AsyncClient) -> None:
    r = await test_client.post("/api/tasks", json={"title": "无页"})
    task_id = r.json()["data"]["id"]
    r2 = await test_client.get(f"/api/tasks/{task_id}/slides/99")
    assert r2.status_code == 404


@pytest.mark.asyncio
async def test_list_slides_404_task(test_client: AsyncClient) -> None:
    r = await test_client.get("/api/tasks/nonexistent/slides")
    assert r.status_code == 404


# ---------------------------------------------------------------------------
# POST /slides/{index}/regenerate (T-013)
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_regenerate_slide_starts(
    task_with_slides: str,
    test_client: AsyncClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """POST regenerate returns regenerating status and fires background task."""
    called: list[tuple[str, int, str]] = []

    def fake_start_regen(task_id: str, index: int, instruction: str) -> None:
        called.append((task_id, index, instruction))

    monkeypatch.setattr(
        "src.services.slide_service.start_slide_regeneration",
        fake_start_regen,
    )

    r = await test_client.post(
        f"/api/tasks/{task_with_slides}/slides/1/regenerate",
        json={"instruction": "让标题更通俗"},
    )
    assert r.status_code == 200
    data = r.json()["data"]
    assert data["index"] == 1
    assert data["status"] == "regenerating"
    assert data["ui_step"] == 5
    assert len(called) == 1
    assert called[0][2] == "让标题更通俗"


@pytest.mark.asyncio
async def test_regenerate_slide_404_task(test_client: AsyncClient) -> None:
    r = await test_client.post(
        "/api/tasks/nonexistent/slides/1/regenerate",
        json={"instruction": "test"},
    )
    assert r.status_code == 404
