"""Tests for SSE stream, plan-steps, and evidence endpoints (T-010)."""

from __future__ import annotations

import os

import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncEngine, async_sessionmaker
from src.db.models import EvidenceSource, TaskPlanStep

# ---------------------------------------------------------------------------
# plan-steps endpoint
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_plan_steps_empty(test_client: AsyncClient) -> None:
    create_resp = await test_client.post("/api/tasks", json={"title": "步骤测试"})
    task_id = create_resp.json()["data"]["id"]

    resp = await test_client.get(f"/api/tasks/{task_id}/plan-steps")
    assert resp.status_code == 200
    body = resp.json()
    assert body["code"] == 200
    assert body["data"]["items"] == []


@pytest.mark.asyncio
async def test_plan_steps_with_data(
    test_client: AsyncClient,
    test_engine: AsyncEngine,
) -> None:
    create_resp = await test_client.post("/api/tasks", json={"title": "步骤数据任务"})
    task_id = create_resp.json()["data"]["id"]

    session_factory = async_sessionmaker(test_engine, expire_on_commit=False)
    async with session_factory() as session:
        session.add(
            TaskPlanStep(
                task_id=task_id,
                step_index=1,
                name="联网检索",
                description="搜索相关素材",
                status="done",
            )
        )
        session.add(
            TaskPlanStep(
                task_id=task_id,
                step_index=2,
                name="归纳证据",
                description="提炼要点",
                status="running",
            )
        )
        await session.commit()

    resp = await test_client.get(f"/api/tasks/{task_id}/plan-steps")
    assert resp.status_code == 200
    items = resp.json()["data"]["items"]
    assert len(items) == 2
    assert items[0]["step_index"] == 1
    assert items[0]["name"] == "联网检索"
    assert items[0]["status"] == "done"
    assert items[1]["step_index"] == 2
    assert items[1]["status"] == "running"


@pytest.mark.asyncio
async def test_plan_steps_task_not_found(test_client: AsyncClient) -> None:
    resp = await test_client.get("/api/tasks/nonexistent/plan-steps")
    assert resp.status_code == 404
    assert resp.json()["code"] == 404


# ---------------------------------------------------------------------------
# evidence endpoint
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_evidence_empty(test_client: AsyncClient) -> None:
    create_resp = await test_client.post("/api/tasks", json={"title": "证据空任务"})
    task_id = create_resp.json()["data"]["id"]

    resp = await test_client.get(f"/api/tasks/{task_id}/evidence")
    assert resp.status_code == 200
    body = resp.json()
    assert body["code"] == 200
    assert body["data"]["summary_points"] == []
    assert body["data"]["sources"] == []


@pytest.mark.asyncio
async def test_evidence_with_data(
    test_client: AsyncClient,
    test_engine: AsyncEngine,
) -> None:
    create_resp = await test_client.post("/api/tasks", json={"title": "证据数据任务"})
    task_id = create_resp.json()["data"]["id"]

    session_factory = async_sessionmaker(test_engine, expire_on_commit=False)
    async with session_factory() as session:
        # Skipped-search sentinel record
        session.add(
            EvidenceSource(
                task_id=task_id,
                type="web_search",
                title="联网检索已跳过",
                summary="检索已跳过（SEARCH_API_KEY 未配置）",
                source_url=None,
                file_path=None,
            )
        )
        # Summary row
        session.add(
            EvidenceSource(
                task_id=task_id,
                type="web_search",
                title="归纳摘要",
                summary="AI Agent 发展迅速; 多模型协作成为主流",
                source_url=None,
                file_path=None,
            )
        )
        await session.commit()

    resp = await test_client.get(f"/api/tasks/{task_id}/evidence")
    assert resp.status_code == 200
    data = resp.json()["data"]
    # summary_points parsed from "归纳摘要" row
    assert len(data["summary_points"]) >= 1
    assert any("AI Agent" in p["text"] for p in data["summary_points"])
    # sources excludes the "归纳摘要" row
    source_titles = [s["title"] for s in data["sources"]]
    assert "联网检索已跳过" in source_titles
    assert "归纳摘要" not in source_titles


@pytest.mark.asyncio
async def test_evidence_task_not_found(test_client: AsyncClient) -> None:
    resp = await test_client.get("/api/tasks/nonexistent/evidence")
    assert resp.status_code == 404
    assert resp.json()["code"] == 404


# ---------------------------------------------------------------------------
# SSE stream endpoint (basic connectivity test)
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_stream_task_not_found(test_client: AsyncClient) -> None:
    """GET /stream returns 404 for a non-existent task."""
    resp = await test_client.get("/api/tasks/no-such-task/stream")
    assert resp.status_code == 404
    assert resp.json()["code"] == 404


# NOTE: Full SSE streaming tests (content-type, event order) require a live
# server and cannot be done easily via httpx ASGITransport because the
# generator blocks until timeout.  Use manual or integration-level tests.


# ---------------------------------------------------------------------------
# Real LLM / Search connectivity (skipped unless REAL_API_TEST=1)
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
@pytest.mark.skipif(
    not os.getenv("REAL_API_TEST"),
    reason="Set REAL_API_TEST=1 to run real external service tests",
)
async def test_llm_adapter_real_call() -> None:
    """Smoke-test: call LLM with a simple prompt and check non-empty response."""
    from src.services import llm_adapter

    result = await llm_adapter.chat_completion(
        [{"role": "user", "content": "回复'OK'两个字"}],
        fallback_key=None,
    )
    assert result.strip()
    assert "【降级响应】" not in result


@pytest.mark.asyncio
@pytest.mark.skipif(
    not os.getenv("REAL_API_TEST"),
    reason="Set REAL_API_TEST=1 to run real external service tests",
)
async def test_search_adapter_real_call() -> None:
    """Smoke-test: call Bocha search and verify result structure."""
    from src.services import search_adapter

    results = await search_adapter.web_search("AI Agent 发展史", count=3)
    assert isinstance(results, list)
    if results:
        assert "title" in results[0]
        assert "url" in results[0]
        assert "snippet" in results[0]
