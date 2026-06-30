"""Rule-based HTML slide verifier — extracted from slide_service for reuse."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True)
class SlideVerifyResult:
    """Structured verifier output (behavior matches legacy _verify_slide)."""

    passed: bool
    failed_artifact: str
    reason: str
    retryable: bool
    repair_action: str
    issues: tuple[str, ...] = ()

    def to_dict(self) -> dict[str, Any]:
        return {
            "passed": self.passed,
            "failed_artifact": self.failed_artifact,
            "reason": self.reason,
            "retryable": self.retryable,
            "repair_action": self.repair_action,
            "issues": list(self.issues),
        }


def _count_cjk(text: str) -> int:
    return sum(1 for ch in text if "\u4e00" <= ch <= "\u9fff")


def verify_slide(
    html_code: str,
    slide_plan: dict[str, Any],
    page: dict[str, Any],
    *,
    slide_index: int | None = None,
) -> SlideVerifyResult:
    """Rule-based HTML verifier. Returns structured result with legacy-compatible issues."""
    index = slide_index if slide_index is not None else int(page.get("index", 0) or 0)
    failed_artifact = f"slide_page_{index}" if index > 0 else "slide_page_unknown"

    issues: list[str] = []
    if not html_code.strip():
        issues.append("HTML 为空")
    else:
        if "<section" not in html_code.lower():
            issues.append("缺少 <section> 根元素")
        has_title = any(tag in html_code.lower() for tag in ["<h1", "<h2", "<h3", "<title"])
        if not has_title:
            issues.append("未找到标题元素 (h1/h2/h3)")

        layout = str(slide_plan.get("layout_type", "content"))
        min_chars = 30 if layout in {"cover", "toc"} else 80
        if _count_cjk(html_code) < min_chars:
            issues.append(f"页面汉字过少（<{min_chars}），内容不充实")

        for bullet in page.get("bullet_points", []):
            snippet = str(bullet)[:12]
            if snippet and snippet not in html_code:
                issues.append(f"大纲要点未呈现: {snippet}…")

    if issues:
        return SlideVerifyResult(
            passed=False,
            failed_artifact=failed_artifact,
            reason="; ".join(issues),
            retryable=True,
            repair_action="regenerate_slide",
            issues=tuple(issues),
        )

    return SlideVerifyResult(
        passed=True,
        failed_artifact=failed_artifact,
        reason="",
        retryable=False,
        repair_action="regenerate_slide",
        issues=(),
    )
