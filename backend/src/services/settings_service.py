"""System settings business logic — SQLite persistence and connectivity tests."""

from __future__ import annotations

import httpx
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from src.core.config import AppSettings, get_app_settings, get_settings_manager
from src.db.models import Settings
from src.models.settings import (
    SettingsDataResponse,
    SettingsSaveResponse,
    SettingsTestRequest,
    SettingsTestResponse,
    SettingsTestResult,
    SettingsUpdateRequest,
)

BOCHA_SEARCH_URL = "https://api.bochaai.com/v1/web-search"


async def get_settings_row(session: AsyncSession) -> Settings | None:
    result = await session.execute(select(Settings).limit(1))
    return result.scalar_one_or_none()


async def ensure_settings_row(session: AsyncSession) -> Settings:
    row = await get_settings_row(session)
    if row is not None:
        return row

    row = Settings(
        llm_provider="kimi",
        llm_base_url="https://api.moonshot.cn/v1",
        llm_model="kimi-k2.5",
        image_provider="doubao",
    )
    session.add(row)
    await session.commit()
    await session.refresh(row)
    return row


def _pick_config(db_value: str, env_value: str) -> str:
    """Prefer SQLite value; fall back to backend/.env when DB field is empty."""
    return db_value.strip() or env_value.strip()


async def hydrate_settings_from_env(session: AsyncSession, row: Settings) -> Settings:
    """Sync API keys from backend/.env into SQLite.

    When .env contains a key, it is authoritative — this prevents stale tester/UI
    keys in SQLite from overriding the user's local .env configuration.
    """
    env = get_app_settings()
    changed = False

    if env.llm_api_key.strip():
        row.llm_api_key = env.llm_api_key.strip()
        row.llm_provider = env.llm_provider
        row.llm_base_url = env.llm_base_url
        row.llm_model = env.llm_model
        changed = True

    if env.image_api_key.strip():
        row.image_api_key = env.image_api_key.strip()
        row.image_provider = env.image_provider
        if env.image_model.strip():
            row.image_model = env.image_model
        changed = True

    if env.search_api_key.strip():
        row.search_api_key = env.search_api_key.strip()
        changed = True

    if changed:
        await session.commit()
        await session.refresh(row)
    return row


def sync_runtime_settings(row: Settings) -> None:
    """Load runtime config from SQLite (hydrated from .env on startup)."""
    env = get_app_settings()
    get_settings_manager().load_from_dict(
        AppSettings,
        {
            "llm_provider": row.llm_provider,
            "llm_api_key": row.llm_api_key,
            "llm_base_url": row.llm_base_url,
            "llm_model": row.llm_model,
            "image_provider": row.image_provider,
            "image_api_key": row.image_api_key,
            "image_model": row.image_model,
            "search_api_key": row.search_api_key,
            "app_port": env.app_port,
            "database_url": env.database_url,
            "debug": env.debug,
        },
    )


def _to_response(row: Settings) -> SettingsDataResponse:
    return SettingsDataResponse(
        llm_provider=row.llm_provider,
        llm_base_url=row.llm_base_url,
        llm_model=row.llm_model,
        llm_api_key_set=bool(row.llm_api_key.strip()),
        image_provider=row.image_provider,
        image_model=row.image_model,
        image_api_key_set=bool(row.image_api_key.strip()),
        search_api_key_set=bool(row.search_api_key.strip()),
    )


async def get_settings(session: AsyncSession) -> SettingsDataResponse:
    row = await ensure_settings_row(session)
    return _to_response(row)


async def update_settings(
    session: AsyncSession,
    body: SettingsUpdateRequest,
) -> SettingsSaveResponse:
    row = await ensure_settings_row(session)

    if body.llm_provider is not None:
        row.llm_provider = body.llm_provider
    if body.llm_base_url is not None:
        row.llm_base_url = body.llm_base_url
    if body.llm_model is not None:
        row.llm_model = body.llm_model
    if body.llm_api_key is not None and body.llm_api_key.strip():
        row.llm_api_key = body.llm_api_key.strip()
    if body.image_provider is not None:
        row.image_provider = body.image_provider
    if body.image_model is not None:
        row.image_model = body.image_model
    if body.image_api_key is not None and body.image_api_key.strip():
        row.image_api_key = body.image_api_key.strip()
    if body.search_api_key is not None and body.search_api_key.strip():
        row.search_api_key = body.search_api_key.strip()

    await session.commit()
    await session.refresh(row)
    sync_runtime_settings(row)
    return SettingsSaveResponse(saved=True)


async def test_settings(
    session: AsyncSession,
    body: SettingsTestRequest,
) -> SettingsTestResponse:
    row = await ensure_settings_row(session)
    result = SettingsTestResponse()

    for target in body.targets:
        if target == "llm":
            result.llm = await _test_llm(row)
        elif target == "image":
            result.image = await _test_image(row)
        elif target == "search":
            result.search = await _test_search(row)

    return result


async def _test_llm(row: Settings) -> SettingsTestResult:
    if not row.llm_api_key.strip():
        return SettingsTestResult(ok=False, message="API Key 未配置")
    if not row.llm_base_url.strip():
        return SettingsTestResult(ok=False, message="Base URL 未配置")
    if not row.llm_model.strip():
        return SettingsTestResult(ok=False, message="Model 未配置")

    url = f"{row.llm_base_url.rstrip('/')}/chat/completions"
    headers = {"Authorization": f"Bearer {row.llm_api_key}"}
    payload = {
        "model": row.llm_model,
        "messages": [{"role": "user", "content": "ping"}],
        "max_tokens": 1,
    }

    try:
        async with httpx.AsyncClient(trust_env=False, timeout=30.0) as client:
            response = await client.post(url, json=payload, headers=headers)
        if response.status_code == 200:
            return SettingsTestResult(ok=True, message="连接成功")
        detail = response.text[:200] if response.text else f"HTTP {response.status_code}"
        return SettingsTestResult(ok=False, message=detail)
    except httpx.HTTPError as exc:
        return SettingsTestResult(ok=False, message=str(exc))


async def _test_image(row: Settings) -> SettingsTestResult:
    if not row.image_api_key.strip():
        return SettingsTestResult(ok=False, message="API Key 未配置")

    if row.image_provider == "bailian":
        url = "https://dashscope.aliyuncs.com/api/v1/services/aigc/text2image/image-synthesis"
        headers = {"Authorization": f"Bearer {row.image_api_key}"}
        try:
            async with httpx.AsyncClient(trust_env=False, timeout=30.0) as client:
                response = await client.get(url, headers=headers)
            if response.status_code in (200, 400, 405):
                return SettingsTestResult(ok=True, message="连接成功")
            return SettingsTestResult(
                ok=False,
                message=response.text[:200] or f"HTTP {response.status_code}",
            )
        except httpx.HTTPError as exc:
            return SettingsTestResult(ok=False, message=str(exc))

    url = "https://ark.cn-beijing.volces.com/api/v3/models"
    headers = {"Authorization": f"Bearer {row.image_api_key}"}
    try:
        async with httpx.AsyncClient(trust_env=False, timeout=30.0) as client:
            response = await client.get(url, headers=headers)
        if response.status_code in (200, 401, 403):
            if response.status_code == 200:
                return SettingsTestResult(ok=True, message="连接成功")
            return SettingsTestResult(ok=False, message="API Key 无效")
        return SettingsTestResult(
            ok=False,
            message=response.text[:200] or f"HTTP {response.status_code}",
        )
    except httpx.HTTPError as exc:
        return SettingsTestResult(ok=False, message=str(exc))


async def _test_search(row: Settings) -> SettingsTestResult:
    if not row.search_api_key.strip():
        return SettingsTestResult(ok=False, message="API Key 未配置")

    headers = {
        "Authorization": f"Bearer {row.search_api_key}",
        "Content-Type": "application/json",
    }
    payload = {"query": "test", "freshness": "noLimit", "count": 1}

    try:
        async with httpx.AsyncClient(trust_env=False, timeout=30.0) as client:
            response = await client.post(BOCHA_SEARCH_URL, json=payload, headers=headers)
        if response.status_code == 200:
            return SettingsTestResult(ok=True, message="连接成功")
        detail = response.text[:200] if response.text else f"HTTP {response.status_code}"
        return SettingsTestResult(ok=False, message=detail)
    except httpx.HTTPError as exc:
        return SettingsTestResult(ok=False, message=str(exc))
