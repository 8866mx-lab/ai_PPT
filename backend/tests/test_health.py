"""Health endpoint tests."""

from __future__ import annotations

import pytest
from httpx import AsyncClient


@pytest.mark.asyncio
async def test_health_returns_ok(test_client: AsyncClient) -> None:
    response = await test_client.get("/api/health")

    assert response.status_code == 200
    payload = response.json()
    assert payload["code"] == 200
    assert payload["message"] == "success"
    assert payload["data"] == {"status": "ok", "version": "0.1.0"}
