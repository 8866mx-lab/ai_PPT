"""Application configuration loaded from backend/.env via ConfigManager."""

from __future__ import annotations

from pathlib import Path
from typing import Any, cast

from pycore.core.config import BaseSettings, ConfigLoader, ConfigManager

BACKEND_DIR = Path(__file__).resolve().parent.parent.parent
ENV_FILE = BACKEND_DIR / ".env"

CORS_ORIGINS: list[str] = [
    "http://localhost:5175",
    "http://127.0.0.1:5175",
    "http://localhost:5199",
    "http://127.0.0.1:5199",
]


class EnvConfigLoader(ConfigLoader):
    """Load key=value pairs from a .env file without using process environment."""

    def supports(self, path: Path) -> bool:
        return path.name == ".env" or path.suffix.lower() == ".env"

    def load(self, path: Path) -> dict[str, Any]:
        if not path.exists():
            return {}

        config: dict[str, Any] = {}
        with path.open(encoding="utf-8") as handle:
            for raw_line in handle:
                line = raw_line.strip()
                if not line or line.startswith("#"):
                    continue
                if "=" not in line:
                    continue
                key, _, value = line.partition("=")
                normalized_key = key.strip().lower()
                normalized_value = value.strip().strip('"').strip("'")
                config[normalized_key] = normalized_value
        return config


class AppSettings(BaseSettings):
    """Runtime settings for ai_PPT backend."""

    llm_provider: str = "kimi"
    llm_api_key: str = ""
    llm_base_url: str = "https://api.moonshot.cn/v1"
    llm_model: str = "kimi-k2.5"
    image_provider: str = "doubao"
    image_api_key: str = ""
    image_model: str = ""
    search_api_key: str = ""
    app_port: int = 8099
    database_url: str = "sqlite+aiosqlite:///./data/app.db"
    debug: bool = False
    use_langgraph: bool = True


_config_manager: ConfigManager[AppSettings] | None = None


def init_config() -> ConfigManager[AppSettings]:
    """Load configuration from backend/.env into the global ConfigManager."""
    global _config_manager

    manager = ConfigManager[AppSettings]()
    manager.register_loader(EnvConfigLoader())

    if ENV_FILE.exists():
        manager.load(AppSettings, ENV_FILE)
    else:
        manager.load_from_dict(AppSettings, {})

    _config_manager = manager
    return manager


def get_settings_manager() -> ConfigManager[AppSettings]:
    """Return the initialized settings manager, loading config on first use."""
    if _config_manager is None:
        return init_config()
    return _config_manager


def get_app_settings() -> AppSettings:
    """Return typed application settings."""
    return cast(AppSettings, get_settings_manager().settings)
