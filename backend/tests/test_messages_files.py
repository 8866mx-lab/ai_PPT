"""Messages and file upload API tests."""

from __future__ import annotations

import io

import pytest
from httpx import AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncEngine, async_sessionmaker
from src.db.models import EvidenceSource, UploadedFile


@pytest.mark.asyncio
async def test_send_and_list_messages(test_client: AsyncClient) -> None:
    create_resp = await test_client.post("/api/tasks", json={"title": "消息任务"})
    task_id = create_resp.json()["data"]["id"]

    send_resp = await test_client.post(
        f"/api/tasks/{task_id}/messages",
        json={"content": "帮我做一份课件"},
    )
    assert send_resp.status_code == 200
    send_body = send_resp.json()
    assert send_body["code"] == 200
    assert send_body["data"]["message"]["role"] == "user"
    assert send_body["data"]["message"]["content"] == "帮我做一份课件"
    assert send_body["data"]["task_status"] == "understanding"

    list_resp = await test_client.get(f"/api/tasks/{task_id}/messages")
    assert list_resp.status_code == 200
    items = list_resp.json()["data"]["items"]
    assert len(items) == 1
    assert items[0]["content"] == "帮我做一份课件"


@pytest.mark.asyncio
async def test_send_message_conflict_when_generating(
    test_client: AsyncClient,
    test_engine: AsyncEngine,
) -> None:
    create_resp = await test_client.post("/api/tasks", json={"title": "生成中任务"})
    task_id = create_resp.json()["data"]["id"]

    session_factory = async_sessionmaker(test_engine, expire_on_commit=False)
    async with session_factory() as session:
        from src.db.models import Task

        task = await session.get(Task, task_id)
        assert task is not None
        task.status = "generating_html"
        task.current_stage = "HTML_RENDERING"
        await session.commit()

    resp = await test_client.post(
        f"/api/tasks/{task_id}/messages",
        json={"content": "再发一条"},
    )
    assert resp.status_code == 409
    assert resp.json()["message"] == "任务正在生成中，请稍后再发送"


@pytest.mark.asyncio
async def test_upload_txt_file(
    test_client: AsyncClient,
    test_engine: AsyncEngine,
) -> None:
    create_resp = await test_client.post("/api/tasks", json={"title": "文件任务"})
    task_id = create_resp.json()["data"]["id"]

    files = {"file": ("notes.txt", io.BytesIO(b"hello reference"), "text/plain")}
    upload_resp = await test_client.post(f"/api/tasks/{task_id}/files", files=files)
    assert upload_resp.status_code == 200
    upload_body = upload_resp.json()["data"]
    assert upload_body["filename"] == "notes.txt"
    assert upload_body["mime_type"] == "text/plain"

    list_resp = await test_client.get(f"/api/tasks/{task_id}/files")
    assert list_resp.status_code == 200
    assert len(list_resp.json()["data"]["items"]) == 1

    session_factory = async_sessionmaker(test_engine, expire_on_commit=False)
    async with session_factory() as session:
        uploaded = (
            await session.scalars(select(UploadedFile).where(UploadedFile.task_id == task_id))
        ).all()
        evidence = (
            await session.scalars(
                select(EvidenceSource).where(EvidenceSource.task_id == task_id)
            )
        ).all()
        assert len(uploaded) == 1
        assert len(evidence) == 1
        assert evidence[0].type == "file_parse"
        assert "hello" in evidence[0].summary


@pytest.mark.asyncio
async def test_upload_rejects_unsupported_type(test_client: AsyncClient) -> None:
    create_resp = await test_client.post("/api/tasks", json={"title": "类型校验"})
    task_id = create_resp.json()["data"]["id"]

    files = {
        "file": (
            "data.xlsx",
            io.BytesIO(b"fake"),
            "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        )
    }
    resp = await test_client.post(f"/api/tasks/{task_id}/files", files=files)
    assert resp.status_code == 400
    assert resp.json()["message"] == "不支持的文件类型"


@pytest.mark.asyncio
async def test_messages_not_found(test_client: AsyncClient) -> None:
    resp = await test_client.get("/api/tasks/missing-id/messages")
    assert resp.status_code == 404
