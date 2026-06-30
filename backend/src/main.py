"""FastAPI application entrypoint."""

from fastapi.responses import RedirectResponse

from pycore.api import APIConfig, APIServer
from pycore.core.logger import Logger, LoggerConfig, LogLevel
from src.api.routers import health, tasks
from src.api.routers import settings as settings_router
from src.core.config import CORS_ORIGINS, get_app_settings, init_config
from src.db.session import close_db, init_db

init_config()
app_settings = get_app_settings()

Logger.configure(
    LoggerConfig(
        level=LogLevel.DEBUG if app_settings.debug else LogLevel.INFO,
        app_name="ai_ppt",
    )
)

server = APIServer(
    APIConfig(
        title="ai_PPT API",
        description="Agent-driven PPT generation backend",
        version="0.1.0",
        host="127.0.0.1",
        port=app_settings.app_port,
        debug=app_settings.debug,
        cors_origins=CORS_ORIGINS,
    )
)

async def startup() -> None:
    await init_db()
    from src.db.session import async_session_maker
    from src.services.settings_service import (
        ensure_settings_row,
        hydrate_settings_from_env,
        sync_runtime_settings,
    )
    from src.workflow.recovery import recover_stale_tasks

    async with async_session_maker() as session:
        row = await ensure_settings_row(session)
        row = await hydrate_settings_from_env(session, row)
        sync_runtime_settings(row)

    await recover_stale_tasks()


server.on_startup(startup)
server.on_shutdown(close_db)
server.include_router(health.router, prefix="/api")
server.include_router(settings_router.router, prefix="/api")
server.include_router(tasks.router, prefix="/api")

app = server.app


@app.get("/", include_in_schema=False)
async def root_redirect() -> RedirectResponse:
    """API 根路径无页面；引导到 Vite 前端开发服务。"""
    return RedirectResponse(url="http://127.0.0.1:5175/", status_code=307)
