"""Task CRUD API tests."""

from __future__ import annotations

import pytest
from httpx import AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncEngine, async_sessionmaker
from src.db.models import Message, Task


@pytest.mark.asyncio
async def test_create_and_list_tasks(test_client: AsyncClient) -> None:
    create_resp = await test_client.post("/api/tasks", json={"title": "测试任务 Alpha"})
    assert create_resp.status_code == 200
    create_body = create_resp.json()
    assert create_body["code"] == 200
    assert create_body["data"]["title"] == "测试任务 Alpha"
    assert create_body["data"]["status"] == "created"
    assert create_body["data"]["ui_step"] == 1
    task_id = create_body["data"]["id"]

    list_resp = await test_client.get("/api/tasks")
    assert list_resp.status_code == 200
    list_body = list_resp.json()
    assert list_body["code"] == 200
    assert list_body["data"]["total"] >= 1
    assert any(item["id"] == task_id for item in list_body["data"]["items"])


@pytest.mark.asyncio
async def test_list_tasks_keyword_filter(test_client: AsyncClient) -> None:
    await test_client.post("/api/tasks", json={"title": "关键字匹配任务"})
    await test_client.post("/api/tasks", json={"title": "其他标题"})

    filtered = await test_client.get("/api/tasks", params={"keyword": "关键字"})
    assert filtered.status_code == 200
    items = filtered.json()["data"]["items"]
    assert len(items) >= 1
    assert all("关键字" in item["title"] for item in items)


@pytest.mark.asyncio
async def test_get_task_detail_not_found(test_client: AsyncClient) -> None:
    resp = await test_client.get("/api/tasks/non-existent-id")
    assert resp.status_code == 404
    body = resp.json()
    assert body["code"] == 404
    assert body["message"] == "任务不存在"


@pytest.mark.asyncio
async def test_get_task_detail_success(test_client: AsyncClient) -> None:
    create_resp = await test_client.post("/api/tasks", json={"title": "详情任务"})
    task_id = create_resp.json()["data"]["id"]

    detail_resp = await test_client.get(f"/api/tasks/{task_id}")
    assert detail_resp.status_code == 200
    detail = detail_resp.json()["data"]
    assert detail["id"] == task_id
    assert detail["title"] == "详情任务"
    assert detail["current_slide_index"] is None


@pytest.mark.asyncio
async def test_delete_task_cascades_messages(
    test_client: AsyncClient,
    test_engine: AsyncEngine,
) -> None:
    create_resp = await test_client.post("/api/tasks", json={"title": "待删除任务"})
    task_id = create_resp.json()["data"]["id"]

    session_factory = async_sessionmaker(test_engine, expire_on_commit=False)
    async with session_factory() as session:
        session.add(
            Message(
                task_id=task_id,
                role="user",
                content="hello",
            )
        )
        await session.commit()

    delete_resp = await test_client.delete(f"/api/tasks/{task_id}")
    assert delete_resp.status_code == 200
    assert delete_resp.json()["data"]["deleted"] is True

    async with session_factory() as session:
        task = await session.scalar(select(Task).where(Task.id == task_id))
        messages = (
            await session.scalars(select(Message).where(Message.task_id == task_id))
        ).all()
        assert task is None
        assert messages == []


@pytest.mark.asyncio
async def test_delete_task_not_found(test_client: AsyncClient) -> None:
    resp = await test_client.delete("/api/tasks/missing-task-id")
    assert resp.status_code == 200
    assert resp.json()["data"]["deleted"] is False
