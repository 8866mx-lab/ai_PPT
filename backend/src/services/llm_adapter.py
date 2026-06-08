"""LLM adapter layer: supports kimi / bailian / openai / deepseek via httpx.

All HTTP calls use httpx.AsyncClient(trust_env=False) — never inherits env vars.
When LLM API key is missing, returns a pre-defined fallback mock response so
development can continue without real keys. When a key *is* configured, failures
are retried and then raised as LLMCallError — never silently degraded.
"""

from __future__ import annotations

import asyncio
import json
from typing import Any

import httpx

from pycore.core.logger import get_logger
from src.core.config import get_app_settings

logger = get_logger()

_MAX_RETRIES = 2
_RETRY_DELAY_SEC = 1.0


class LLMCallError(RuntimeError):
    """Raised when a configured LLM call fails after retries."""


# Fallback mock content per agent stage (used only when key is absent)
_FALLBACKS: dict[str, str] = {
    "understanding": json.dumps(
        {
            "scene_type": "general",
            "audience": "通用受众",
            "page_count": 8,
            "style": "简洁专业",
            "title": "课件主题",
            "gaps": [],
        },
        ensure_ascii=False,
    ),
    "clarifying": "您好！我已充分了解您的需求，将直接进入规划阶段，为您生成专业课件。",
    "planning": json.dumps(
        {
            "steps": [
                {"name": "收集相关素材", "description": "联网搜索主题相关权威内容"},
                {"name": "整理核心证据", "description": "归纳关键信息与数据"},
                {"name": "生成大纲结构", "description": "按主题输出页面结构"},
                {"name": "逐页生成内容", "description": "逐页输出 HTML 幻灯片"},
                {"name": "质量验证", "description": "Verifier 自动校验每页"},
            ]
        },
        ensure_ascii=False,
    ),
    "summarizing": json.dumps(
        {
            "summary_points": [
                {
                    "text": "已基于您的需求梳理核心要点",
                    "source": "用户输入",
                    "confidence": 0.9,
                }
            ]
        },
        ensure_ascii=False,
    ),
    "outlining": json.dumps(
        {
            "pages": [
                {"title": "封面", "bullet_points": ["主题标题", "副标题"]},
                {"title": "目录", "bullet_points": ["第一章", "第二章", "第三章"]},
                {"title": "背景介绍", "bullet_points": ["定义与背景", "发展历程"]},
                {"title": "核心内容一", "bullet_points": ["要点 A", "要点 B", "要点 C"]},
                {"title": "核心内容二", "bullet_points": ["案例分析", "数据支撑"]},
                {"title": "实践应用", "bullet_points": ["应用场景", "操作步骤"]},
                {"title": "总结与展望", "bullet_points": ["关键结论", "未来趋势"]},
                {"title": "参考资料", "bullet_points": ["主要来源"]},
            ]
        },
        ensure_ascii=False,
    ),
}


def _is_fallback() -> bool:
    """Return True when LLM key is not configured."""
    return not get_app_settings().llm_api_key.strip()


def _is_kimi_model(settings: Any) -> bool:
    provider = str(settings.llm_provider).lower()
    base_url = str(settings.llm_base_url).lower()
    model = str(settings.llm_model).lower()
    return (
        provider == "kimi"
        or "moonshot" in base_url
        or "kimi" in model
    )


def _extract_message_content(body: dict[str, Any]) -> str:
    """Extract assistant text from an OpenAI-compatible chat completion body."""
    message = body["choices"][0]["message"]
    content = str(message.get("content") or "").strip()
    if content:
        return content
    # Kimi K2.5 thinking mode may place partial output in reasoning_content
    reasoning = str(message.get("reasoning_content") or "").strip()
    if reasoning:
        return reasoning
    return ""


def _resolve_temperature(settings: Any, temperature: float) -> float:
    """Kimi K2.5 only accepts temperature=0.6."""
    if _is_kimi_model(settings):
        return 0.6
    return temperature


def _build_payload(
    settings: Any,
    full_messages: list[dict[str, str]],
    *,
    max_tokens: int,
    temperature: float,
) -> dict[str, object]:
    payload: dict[str, object] = {
        "model": settings.llm_model,
        "messages": full_messages,
        "temperature": _resolve_temperature(settings, temperature),
        "max_tokens": max_tokens,
    }
    if _is_kimi_model(settings):
        # Instant mode: faster structured/HTML output, avoids empty content field
        payload["thinking"] = {"type": "disabled"}
    return payload


async def _post_chat_completion(
    settings: Any,
    full_messages: list[dict[str, str]],
    *,
    max_tokens: int,
    temperature: float,
) -> str:
    url = f"{settings.llm_base_url.rstrip('/')}/chat/completions"
    headers = {"Authorization": f"Bearer {settings.llm_api_key}"}
    payload = _build_payload(
        settings,
        full_messages,
        max_tokens=max_tokens,
        temperature=temperature,
    )

    async with httpx.AsyncClient(trust_env=False, timeout=120.0) as client:
        resp = await client.post(url, json=payload, headers=headers)

    if resp.status_code != 200:
        detail = resp.text[:500] if resp.text else f"HTTP {resp.status_code}"
        raise LLMCallError(f"LLM API 返回 {resp.status_code}: {detail}")

    body = resp.json()
    content = _extract_message_content(body)
    if not content:
        raise LLMCallError("LLM 返回空内容")
    return content


async def chat_completion(
    messages: list[dict[str, str]],
    *,
    system_prompt: str | None = None,
    fallback_key: str | None = None,
    max_tokens: int = 4096,
    temperature: float = 0.65,
) -> str:
    """Call the configured LLM and return the assistant text.

    Without API key: returns mock fallback (degraded dev mode).
    With API key: retries on failure, then raises LLMCallError.
    """
    settings = get_app_settings()

    if not settings.llm_api_key.strip():
        logger.warning(
            "LLM API key not configured; using fallback mock response",
            fallback_key=fallback_key or "generic",
        )
        return _FALLBACKS.get(fallback_key or "", "【降级响应】LLM Key 未配置。")

    full_messages: list[dict[str, str]] = []
    if system_prompt:
        full_messages.append({"role": "system", "content": system_prompt})
    full_messages.extend(messages)

    last_error: Exception | None = None
    for attempt in range(_MAX_RETRIES + 1):
        try:
            return await _post_chat_completion(
                settings,
                full_messages,
                max_tokens=max_tokens,
                temperature=temperature,
            )
        except (httpx.HTTPError, KeyError, IndexError, ValueError, LLMCallError) as exc:
            last_error = exc
            logger.warning(
                "LLM call failed",
                attempt=attempt + 1,
                max_attempts=_MAX_RETRIES + 1,
                error_msg=str(exc),
            )
            if attempt < _MAX_RETRIES:
                await asyncio.sleep(_RETRY_DELAY_SEC)

    raise LLMCallError(f"LLM 调用失败（已重试 {_MAX_RETRIES} 次）: {last_error}")


def is_using_fallback() -> bool:
    """Expose whether the adapter is operating in fallback (no-key) mode."""
    return _is_fallback()
