"""Shared pytest fixtures with isolated in-memory database."""

from __future__ import annotations

import asyncio
from collections.abc import AsyncGenerator, Generator

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)
from src.api.deps import get_db
from src.db.models import Base
from src.main import app

TEST_DATABASE_URL = "sqlite+aiosqlite:///:memory:"


@pytest.fixture
async def test_engine() -> AsyncGenerator[AsyncEngine, None]:
    engine = create_async_engine(TEST_DATABASE_URL)
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    yield engine
    await engine.dispose()


@pytest.fixture
async def test_client(test_engine: AsyncEngine) -> AsyncGenerator[AsyncClient, None]:
    session_factory = async_sessionmaker(
        test_engine,
        class_=AsyncSession,
        expire_on_commit=False,
    )

    async def override_get_db() -> AsyncGenerator[AsyncSession, None]:
        async with session_factory() as session:
            yield session

    app.dependency_overrides[get_db] = override_get_db

    import src.db.session as db_session
    import src.services.agent_service as agent_svc
    import src.services.slide_service as slide_svc
    import src.workflow.events as wf_events
    import src.workflow.orchestrator as wf_orchestrator
    import src.workflow.recovery as wf_recovery
    import src.workflow.workflow_service as wf_service

    db_session.async_session_maker = session_factory
    agent_svc.async_session_maker = session_factory
    slide_svc.async_session_maker = session_factory
    wf_orchestrator.async_session_maker = session_factory
    wf_events.async_session_maker = session_factory
    wf_recovery.async_session_maker = session_factory

    _bg_tasks: list[asyncio.Task[None]] = []
    _orig_schedule = wf_orchestrator.schedule_advance

    def _tracking_schedule(*args: object, **kwargs: object) -> None:
        task = asyncio.create_task(
            wf_service._workflow_wrapper(*args, **kwargs)  # type: ignore[arg-type]
        )
        _bg_tasks.append(task)

    wf_orchestrator.schedule_advance = _tracking_schedule  # type: ignore[assignment]

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        yield client

    for task in _bg_tasks:
        task.cancel()
    if _bg_tasks:
        await asyncio.gather(*_bg_tasks, return_exceptions=True)
    _bg_tasks.clear()
    wf_orchestrator.schedule_advance = _orig_schedule

    app.dependency_overrides.clear()


@pytest.fixture(autouse=True)
def reset_config_after_test() -> Generator[None, None, None]:
    """Reset global ConfigManager settings after each test.

    Prevents cross-test contamination: tests that call PUT /api/settings
    and trigger sync_runtime_settings() mutate the global singleton.
    Subsequent tests that trigger the agent would then use real API keys
    (e.g. a fake key set by the settings test) causing slow HTTP timeouts.
    """
    from src.core.config import AppSettings, get_app_settings, get_settings_manager

    original = get_app_settings()
    snapshot: dict[str, object] = {
        "llm_provider": original.llm_provider,
        "llm_api_key": original.llm_api_key,
        "llm_base_url": original.llm_base_url,
        "llm_model": original.llm_model,
        "image_provider": original.image_provider,
        "image_api_key": original.image_api_key,
        "image_model": original.image_model,
        "search_api_key": original.search_api_key,
        "app_port": original.app_port,
        "database_url": original.database_url,
        "debug": original.debug,
    }
    yield
    get_settings_manager().load_from_dict(AppSettings, snapshot)
