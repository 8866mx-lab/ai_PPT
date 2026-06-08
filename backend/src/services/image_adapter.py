"""Image adapter layer: supports doubao / bailian via httpx.

Falls back to a placeholder data URI when the API key is missing or the call
fails so that slide generation can continue uninterrupted.

All HTTP calls use httpx.AsyncClient(trust_env=False) — never inherits env vars.
"""

from __future__ import annotations

import base64

import httpx

from pycore.core.logger import get_logger
from src.core.config import get_app_settings

logger = get_logger()

# Minimal 1×1 transparent PNG as placeholder
_PLACEHOLDER_DATA_URI = (
    "data:image/png;base64,"
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNk+M9QDwADhgGAWjR9awAAAABJRU5ErkJggg=="
)


def is_image_available() -> bool:
    """Return True when image API key is configured."""
    return bool(get_app_settings().image_api_key.strip())


async def generate_image(prompt: str) -> str:
    """Generate an image for *prompt* and return a data URI.

    Returns :data:`_PLACEHOLDER_DATA_URI` when key is absent or call fails.
    """
    if not is_image_available():
        logger.warning("Image API key not configured; using placeholder image")
        return _PLACEHOLDER_DATA_URI

    settings = get_app_settings()
    provider = settings.image_provider.lower()

    try:
        if provider == "doubao":
            return await _call_doubao(prompt, settings)
        if provider == "bailian":
            return await _call_bailian(prompt, settings)
        logger.warning("Unknown image provider; using placeholder", provider=provider)
        return _PLACEHOLDER_DATA_URI
    except Exception as exc:
        logger.error("Image generation failed; using placeholder", error_msg=str(exc))
        return _PLACEHOLDER_DATA_URI


async def _call_doubao(prompt: str, settings: object) -> str:
    """Call 豆包 Seedream via 火山方舟 Ark API (OpenAI-compatible)."""
    from src.core.config import AppSettings

    s = settings if isinstance(settings, AppSettings) else get_app_settings()

    # ark-xxx keys use Ark images API; legacy keys fall back to visual API
    if s.image_api_key.strip().startswith("ark-"):
        return await _call_ark_images(prompt, s)

    url = "https://visual.volcengineapi.com/?Action=CVProcess&Version=2022-08-31"
    headers = {
        "Authorization": f"Bearer {s.image_api_key}",
        "Content-Type": "application/json",
    }
    payload: dict[str, object] = {
        "req_key": s.image_model or "high_aes_general_v21_L",
        "prompt": prompt,
        "return_url": False,
    }
    async with httpx.AsyncClient(trust_env=False, timeout=90.0) as client:
        resp = await client.post(url, json=payload, headers=headers)

    if resp.status_code != 200:
        logger.error(
            "豆包 visual API non-200",
            status_code=resp.status_code,
            detail=resp.text[:300],
        )
        return _PLACEHOLDER_DATA_URI

    body = resp.json()
    data = body.get("data", {})
    b64_list: list[str] = data.get("binary_data_base64", [])
    if b64_list:
        return f"data:image/png;base64,{b64_list[0]}"
    urls: list[str] = data.get("image_urls", [])
    if urls:
        return await _fetch_as_data_uri(urls[0])
    return _PLACEHOLDER_DATA_URI


async def _call_ark_images(prompt: str, settings: object) -> str:
    """火山方舟 Ark /api/v3/images/generations（Seedream 等）。"""
    from src.core.config import AppSettings

    s = settings if isinstance(settings, AppSettings) else get_app_settings()
    url = "https://ark.cn-beijing.volces.com/api/v3/images/generations"
    headers = {
        "Authorization": f"Bearer {s.image_api_key}",
        "Content-Type": "application/json",
    }
    model = s.image_model or "doubao-seedream-5-0-260128"
    payload: dict[str, object] = {
        "model": model,
        "prompt": prompt,
        "size": "1280x720",
        "response_format": "b64_json",
        "watermark": False,
    }
    async with httpx.AsyncClient(trust_env=False, timeout=120.0) as client:
        resp = await client.post(url, json=payload, headers=headers)

    if resp.status_code != 200:
        logger.error(
            "Ark image API non-200",
            status_code=resp.status_code,
            detail=resp.text[:400],
        )
        return _PLACEHOLDER_DATA_URI

    body = resp.json()
    data_list: list[dict[str, str]] = body.get("data", [])
    if data_list:
        entry = data_list[0]
        raw = entry.get("b64_json") or entry.get("url") or ""
        if raw.startswith("data:"):
            return raw
        if raw.startswith("http"):
            return await _fetch_as_data_uri(raw)
        if raw:
            return f"data:image/png;base64,{raw}"
    return _PLACEHOLDER_DATA_URI


async def _call_bailian(prompt: str, settings: object) -> str:
    """Call 百炼 image generation API."""
    from src.core.config import AppSettings

    s = settings if isinstance(settings, AppSettings) else get_app_settings()

    url = f"{s.llm_base_url.rstrip('/')}/images/generations"
    headers = {
        "Authorization": f"Bearer {s.image_api_key}",
        "Content-Type": "application/json",
    }
    payload: dict[str, object] = {
        "model": s.image_model or "wanx-v1",
        "prompt": prompt,
        "n": 1,
        "size": "1024x576",
    }
    async with httpx.AsyncClient(trust_env=False, timeout=90.0) as client:
        resp = await client.post(url, json=payload, headers=headers)

    if resp.status_code != 200:
        logger.error(
            "百炼 image API non-200",
            status_code=resp.status_code,
            detail=resp.text[:300],
        )
        return _PLACEHOLDER_DATA_URI

    body = resp.json()
    data_list: list[dict[str, str]] = body.get("data", [])
    if data_list:
        entry = data_list[0]
        raw = entry.get("url") or entry.get("b64_json") or ""
        if raw.startswith("data:"):
            return raw
        if raw.startswith("http"):
            return await _fetch_as_data_uri(raw)
        if raw:
            return f"data:image/png;base64,{raw}"
    return _PLACEHOLDER_DATA_URI


async def _fetch_as_data_uri(image_url: str) -> str:
    """Download *image_url* and convert to base64 data URI."""
    try:
        async with httpx.AsyncClient(trust_env=False, timeout=30.0) as client:
            resp = await client.get(image_url)
        ct = resp.headers.get("content-type", "image/png")
        b64 = base64.b64encode(resp.content).decode()
        return f"data:{ct};base64,{b64}"
    except Exception as exc:
        logger.error("Failed to fetch image as data URI", error_msg=str(exc))
        return _PLACEHOLDER_DATA_URI
