"""Settings API tests."""

from __future__ import annotations

from unittest.mock import AsyncMock, patch

import pytest
from httpx import AsyncClient, Response
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncEngine, async_sessionmaker
from src.db.models import Settings


@pytest.mark.asyncio
async def test_get_settings_masks_api_keys(test_client: AsyncClient) -> None:
    put_resp = await test_client.put(
        "/api/settings",
        json={
            "llm_api_key": "secret-llm-key",
            "image_api_key": "secret-image-key",
            "search_api_key": "secret-search-key",
        },
    )
    assert put_resp.status_code == 200

    get_resp = await test_client.get("/api/settings")
    assert get_resp.status_code == 200
    body = get_resp.json()
    assert body["code"] == 200
    data = body["data"]
    assert data["llm_api_key_set"] is True
    assert data["image_api_key_set"] is True
    assert data["search_api_key_set"] is True
    assert "secret" not in str(data)


@pytest.mark.asyncio
async def test_put_settings_persists_to_sqlite(
    test_client: AsyncClient,
    test_engine: AsyncEngine,
) -> None:
    resp = await test_client.put(
        "/api/settings",
        json={
            "llm_provider": "deepseek",
            "llm_base_url": "https://api.deepseek.com/v1",
            "llm_model": "deepseek-chat",
        },
    )
    assert resp.status_code == 200
    assert resp.json()["data"]["saved"] is True

    session_factory = async_sessionmaker(test_engine, expire_on_commit=False)
    async with session_factory() as session:
        row = await session.scalar(select(Settings).limit(1))
        assert row is not None
        assert row.llm_provider == "deepseek"
        assert row.llm_model == "deepseek-chat"


@pytest.mark.asyncio
async def test_settings_test_missing_keys(test_client: AsyncClient) -> None:
    await test_client.put(
        "/api/settings",
        json={
            "llm_api_key": "",
            "image_api_key": "",
            "search_api_key": "",
        },
    )

    resp = await test_client.post(
        "/api/settings/test",
        json={"targets": ["llm", "image", "search"]},
    )
    assert resp.status_code == 200
    data = resp.json()["data"]
    assert data["llm"]["ok"] is False
    assert data["llm"]["message"] == "API Key 未配置"
    assert data["image"]["ok"] is False
    assert data["search"]["ok"] is False


@pytest.mark.asyncio
async def test_settings_test_llm_uses_trust_env_false(test_client: AsyncClient) -> None:
    await test_client.put(
        "/api/settings",
        json={
            "llm_api_key": "test-key",
            "llm_base_url": "https://example.com/v1",
            "llm_model": "test-model",
        },
    )

    mock_response = Response(200, json={"choices": []})
    with patch("src.services.settings_service.httpx.AsyncClient") as mock_client_cls:
        mock_client = AsyncMock()
        mock_client.__aenter__.return_value = mock_client
        mock_client.__aexit__.return_value = None
        mock_client.post.return_value = mock_response
        mock_client_cls.return_value = mock_client

        resp = await test_client.post("/api/settings/test", json={"targets": ["llm"]})

    assert resp.status_code == 200
    assert resp.json()["data"]["llm"]["ok"] is True
    mock_client_cls.assert_called_once()
    assert mock_client_cls.call_args.kwargs.get("trust_env") is False
