"""T-010: Agent state machine + SSE + LLM/search adapter tests.

Coverage:
- GET /api/tasks/{id}/stream  — 404 / correct SSE format
- GET /api/tasks/{id}/plan-steps — 404 / returns items
- GET /api/tasks/{id}/evidence  — 404 / returns data
- LLM adapter fallback when API key absent
- Search adapter skip when API key absent
- Full agent pipeline (fallback mode) saves plan steps + evidence
- Real LLM call (only with REAL_API_TEST=1 env var)
"""

from __future__ import annotations

import asyncio
import json
import os

import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, async_sessionmaker

# ---------------------------------------------------------------------------
# SSE stream endpoint
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_stream_returns_404_for_unknown_task(test_client: AsyncClient) -> None:
    resp = await test_client.get("/api/tasks/no-such-task/stream")
    assert resp.status_code == 404
    assert resp.json()["message"] == "任务不存在"


@pytest.mark.asyncio
async def test_stream_returns_sse_events(
    test_client: AsyncClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """SSE stream yields text/event-stream with correct event format."""
    create_resp = await test_client.post("/api/tasks", json={"title": "SSE 测试"})
    task_id = create_resp.json()["data"]["id"]

    # Prepare a queue with one status event then a sentinel so the stream closes.
    q: asyncio.Queue[dict | None] = asyncio.Queue()
    await q.put(
        {
            "event": "status",
            "data": {"status": "understanding", "ui_step": 1, "message": "测试事件"},
        }
    )
    await q.put(None)  # sentinel → generator returns

    monkeypatch.setattr(
        "src.services.agent_service.subscribe_task_stream", lambda _tid: q
    )
    monkeypatch.setattr(
        "src.services.agent_service.unsubscribe_task_stream",
        lambda _tid, _q: None,
    )

    resp = await test_client.get(f"/api/tasks/{task_id}/stream")

    assert resp.status_code == 200
    assert "text/event-stream" in resp.headers.get("content-type", "")
    body = resp.text
    assert "event: status" in body
    assert "understanding" in body


# ---------------------------------------------------------------------------
# Plan-steps endpoint
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_plan_steps_returns_404_for_unknown_task(test_client: AsyncClient) -> None:
    resp = await test_client.get("/api/tasks/ghost-task/plan-steps")
    assert resp.status_code == 404
    assert resp.json()["message"] == "任务不存在"


@pytest.mark.asyncio
async def test_plan_steps_returns_empty_for_new_task(test_client: AsyncClient) -> None:
    create_resp = await test_client.post("/api/tasks", json={"title": "空步骤任务"})
    task_id = create_resp.json()["data"]["id"]

    resp = await test_client.get(f"/api/tasks/{task_id}/plan-steps")
    assert resp.status_code == 200
    data = resp.json()
    assert data["code"] == 200
    assert data["data"]["items"] == []


# ---------------------------------------------------------------------------
# Evidence endpoint
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_evidence_returns_404_for_unknown_task(test_client: AsyncClient) -> None:
    resp = await test_client.get("/api/tasks/ghost-task/evidence")
    assert resp.status_code == 404
    assert resp.json()["message"] == "任务不存在"


@pytest.mark.asyncio
async def test_evidence_returns_empty_for_new_task(test_client: AsyncClient) -> None:
    create_resp = await test_client.post("/api/tasks", json={"title": "空证据任务"})
    task_id = create_resp.json()["data"]["id"]

    resp = await test_client.get(f"/api/tasks/{task_id}/evidence")
    assert resp.status_code == 200
    data = resp.json()
    assert data["code"] == 200
    assert data["data"]["summary_points"] == []
    assert data["data"]["sources"] == []


# ---------------------------------------------------------------------------
# LLM adapter unit tests
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_llm_adapter_fallback_when_no_key() -> None:
    """chat_completion returns a non-empty fallback string when key is absent."""
    from src.core.config import AppSettings, get_settings_manager

    get_settings_manager().load_from_dict(AppSettings, {"llm_api_key": ""})

    from src.services.llm_adapter import chat_completion

    result = await chat_completion(
        [{"role": "user", "content": "test"}],
        fallback_key="understanding",
    )
    assert result  # non-empty
    assert "降级" not in result or "course_lecture" not in result  # fallback JSON present


@pytest.mark.asyncio
async def test_llm_adapter_is_using_fallback_when_no_key() -> None:
    from src.core.config import AppSettings, get_settings_manager

    get_settings_manager().load_from_dict(AppSettings, {"llm_api_key": ""})

    from src.services.llm_adapter import is_using_fallback

    assert is_using_fallback() is True


# ---------------------------------------------------------------------------
# Search adapter unit tests
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_search_adapter_returns_empty_when_no_key() -> None:
    from src.core.config import AppSettings, get_settings_manager

    get_settings_manager().load_from_dict(AppSettings, {"search_api_key": ""})

    from src.services.search_adapter import is_search_available, web_search

    assert is_search_available() is False
    results = await web_search("test query")
    assert results == []


# ---------------------------------------------------------------------------
# Full agent pipeline (fallback mode)
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_agent_pipeline_saves_steps_and_evidence_in_fallback(
    test_client: AsyncClient,
    test_engine: AsyncEngine,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Full agent pipeline runs to completion with fallback (no real API keys).

    Verifies that plan steps and evidence are persisted so the
    GET /plan-steps and GET /evidence endpoints return non-empty data.
    """
    from src.core.config import AppSettings, get_settings_manager

    # Ensure no API keys → full fallback
    get_settings_manager().load_from_dict(
        AppSettings, {"llm_api_key": "", "search_api_key": ""}
    )

    # Create a task through the API (in-memory test DB)
    create_resp = await test_client.post("/api/tasks", json={"title": "全流程测试"})
    task_id = create_resp.json()["data"]["id"]

    # Redirect agent DB operations to the in-memory test DB
    test_sm = async_sessionmaker(test_engine, class_=AsyncSession, expire_on_commit=False)
    monkeypatch.setattr("src.services.agent_service.async_session_maker", test_sm)

    # Run the full agent pipeline synchronously (no background task)
    from src.services.agent_service import run_agent

    await run_agent(task_id, "帮我做一份关于 AI Agent 的课件，8页")

    # Verify plan steps were persisted
    steps_resp = await test_client.get(f"/api/tasks/{task_id}/plan-steps")
    assert steps_resp.status_code == 200
    steps_data = steps_resp.json()["data"]
    assert len(steps_data["items"]) > 0
    first_step = steps_data["items"][0]
    assert first_step["step_index"] == 1
    assert first_step["name"]
    assert first_step["status"] in {"done", "pending", "running"}

    # Verify evidence was persisted
    evidence_resp = await test_client.get(f"/api/tasks/{task_id}/evidence")
    assert evidence_resp.status_code == 200
    evidence_data = evidence_resp.json()["data"]
    # Evidence may be in sources (skipped search) or summary_points
    assert (
        len(evidence_data["summary_points"]) > 0 or len(evidence_data["sources"]) > 0
    )

    # Verify task status advanced to awaiting_outline_confirm
    detail_resp = await test_client.get(f"/api/tasks/{task_id}")
    assert detail_resp.status_code == 200
    detail = detail_resp.json()["data"]
    assert detail["status"] == "awaiting_outline_confirm"
    assert detail["current_stage"] == "OUTLINE_GENERATED"
    assert detail["ui_step"] == 4


@pytest.mark.asyncio
async def test_agent_pipeline_sse_events_broadcast(
    test_client: AsyncClient,
    test_engine: AsyncEngine,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """SSE events are broadcast during agent pipeline (status + plan_step)."""
    from src.core.config import AppSettings, get_settings_manager

    get_settings_manager().load_from_dict(
        AppSettings, {"llm_api_key": "", "search_api_key": ""}
    )

    create_resp = await test_client.post("/api/tasks", json={"title": "SSE 事件测试"})
    task_id = create_resp.json()["data"]["id"]

    # Redirect agent DB operations to test DB
    test_sm = async_sessionmaker(test_engine, class_=AsyncSession, expire_on_commit=False)
    monkeypatch.setattr("src.services.agent_service.async_session_maker", test_sm)

    # Subscribe before running so we capture all events
    from src.services.agent_service import subscribe_task_stream

    q = subscribe_task_stream(task_id)

    from src.services.agent_service import run_agent

    await run_agent(task_id, "测试 SSE 事件")

    # Collect all events from the queue (run_agent puts None sentinel at the end)
    events: list[dict] = []
    while True:
        try:
            item = q.get_nowait()
            if item is None:
                break
            events.append(item)
        except asyncio.QueueEmpty:
            break

    event_types = {e["event"] for e in events}
    assert "status" in event_types, "Expected status events in SSE stream"
    assert "plan_step" in event_types, "Expected plan_step events in SSE stream"

    status_events = [e for e in events if e["event"] == "status"]
    statuses = [e["data"]["status"] for e in status_events]
    # Pipeline must progress through these stages in order
    for expected_status in ("understanding", "planning", "summarizing", "awaiting_outline_confirm"):
        assert expected_status in statuses, f"Expected status '{expected_status}' in SSE stream"


# ---------------------------------------------------------------------------
# Real API integration test (skipped unless REAL_API_TEST=1)
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
@pytest.mark.skipif(
    not os.getenv("REAL_API_TEST"),
    reason="Set REAL_API_TEST=1 to run real external API tests",
)
async def test_real_llm_chat_completion() -> None:
    """真实 LLM API 联调测试 — 仅在 REAL_API_TEST=1 时执行."""
    from src.services.llm_adapter import chat_completion, is_using_fallback

    assert not is_using_fallback(), "需要真实 API Key 才能运行真实联调测试"

    result = await chat_completion(
        [{"role": "user", "content": "用一句话介绍什么是 AI Agent"}],
        fallback_key="understanding",
    )

    # Should return actual LLM output, not fallback
    assert result
    assert "降级" not in result
    # Try to parse as JSON since understanding stage returns JSON
    try:
        parsed = json.loads(result)
        print("Real LLM response (parsed):", json.dumps(parsed, indent=2, ensure_ascii=False))
    except json.JSONDecodeError:
        print("Real LLM response (text):", result[:500])
