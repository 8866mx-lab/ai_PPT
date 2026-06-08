"""Bocha web search adapter.

Uses httpx.AsyncClient(trust_env=False) — never inherits env vars.
When SEARCH_API_KEY is absent or the call fails, returns an empty list so the
agent degrades gracefully (skips search rather than crashing).
"""

from __future__ import annotations

import httpx

from pycore.core.logger import get_logger
from src.core.config import get_app_settings

logger = get_logger()

BOCHA_SEARCH_URL = "https://api.bochaai.com/v1/web-search"


async def web_search(query: str, *, count: int = 5) -> list[dict[str, str]]:
    """Search Bocha for *query* and return up to *count* results.

    Each result dict contains: title, url, snippet.
    Returns [] when the API key is missing or the request fails.
    """
    settings = get_app_settings()

    if not settings.search_api_key.strip():
        logger.warning("Search API key not configured; skipping web search")
        return []

    headers = {
        "Authorization": f"Bearer {settings.search_api_key}",
        "Content-Type": "application/json",
    }
    payload: dict[str, object] = {
        "query": query,
        "freshness": "noLimit",
        "count": count,
    }

    try:
        async with httpx.AsyncClient(trust_env=False, timeout=30.0) as client:
            resp = await client.post(BOCHA_SEARCH_URL, json=payload, headers=headers)

        if resp.status_code != 200:
            logger.warning(
                "Bocha search non-200 response",
                status_code=resp.status_code,
                detail=resp.text[:200],
            )
            return []

        body = resp.json()
        # Bocha response: {"code":200,"data":{"webPages":{"value":[{"name":...,"url":...,"snippet":...}]}}}
        web_pages: list[dict[str, object]] = (
            body.get("data", {}).get("webPages", {}).get("value", [])
        )
        results: list[dict[str, str]] = []
        for page in web_pages[:count]:
            results.append(
                {
                    "title": str(page.get("name", "")),
                    "url": str(page.get("url", "")),
                    "snippet": str(page.get("snippet", "")),
                }
            )
        return results

    except (httpx.HTTPError, ValueError, AttributeError) as exc:
        logger.error("Bocha search exception", error_msg=str(exc))
        return []


def is_search_available() -> bool:
    """Return True when the search API key is configured."""
    return bool(get_app_settings().search_api_key.strip())
