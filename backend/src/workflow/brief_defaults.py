"""TaskBrief defaults and merge helpers."""

from __future__ import annotations

from typing import Any

from src.workflow.schemas.artifacts import SourcePolicy, TaskBrief

_DEFAULTS = TaskBrief(
    topic="",
    scope="",
    purpose="信息传达与展示",
    audience="通用受众",
    usageContext="演示汇报",
    language="zh-CN",
    tone="专业克制",
    slideCountTarget=8,
    slideCountMin=6,
    slideCountMax=12,
    sourcePolicy=SourcePolicy(),
    researchMode="auto",
    narrativePreference="逻辑递进",
    visualStyle="简洁专业",
    aspectRatio="16:9",
    exportTargets=["html"],
    defaultsAccepted=[],
)


def apply_brief_defaults(raw: dict[str, Any], *, user_message: str = "") -> TaskBrief:
    """Merge LLM/partial dict with defaults; track which fields were defaulted."""
    accepted: list[str] = []
    data: dict[str, Any] = {}

    def pick(key: str, alias: str, default: Any) -> Any:
        val = raw.get(alias) if alias in raw else raw.get(key)
        if val is None or val == "":
            accepted.append(alias)
            return default
        return val

    topic = pick("topic", "topic", raw.get("title") or _extract_topic(user_message))
    if not topic:
        accepted.append("topic")
        topic = user_message[:40] or "未命名主题"

    data["topic"] = str(topic)
    data["scope"] = str(pick("scope", "scope", topic))
    data["purpose"] = str(pick("purpose", "purpose", _DEFAULTS.purpose))
    data["audience"] = str(pick("audience", "audience", raw.get("audience") or _DEFAULTS.audience))
    data["usageContext"] = str(pick("usage_context", "usageContext", _scene_to_usage(raw.get("scene_type"))))
    data["language"] = str(pick("language", "language", _DEFAULTS.language))
    data["tone"] = str(pick("tone", "tone", _DEFAULTS.tone))
    page_count = int(raw.get("page_count") or raw.get("slideCountTarget") or _DEFAULTS.slide_count_target)
    data["slideCountTarget"] = max(4, min(20, page_count))
    data["slideCountMin"] = max(4, data["slideCountTarget"] - 2)
    data["slideCountMax"] = min(20, data["slideCountTarget"] + 2)
    data["visualStyle"] = str(pick("visual_style", "visualStyle", raw.get("style") or _DEFAULTS.visual_style))
    data["narrativePreference"] = str(
        pick("narrative_preference", "narrativePreference", _DEFAULTS.narrative_preference)
    )
    data["aspectRatio"] = str(pick("aspect_ratio", "aspectRatio", _DEFAULTS.aspect_ratio))
    data["researchMode"] = str(pick("research_mode", "researchMode", _DEFAULTS.research_mode))
    data["exportTargets"] = list(raw.get("exportTargets") or raw.get("export_targets") or _DEFAULTS.export_targets)
    data["deadline"] = raw.get("deadline")
    if not data["deadline"]:
        accepted.append("deadline")
    data["brandConstraints"] = list(raw.get("brandConstraints") or raw.get("brand_constraints") or [])
    if not data["brandConstraints"]:
        accepted.append("brandConstraints")
    data["chartRequirements"] = list(raw.get("chartRequirements") or raw.get("chart_requirements") or [])
    if not data["chartRequirements"]:
        accepted.append("chartRequirements")
    data["speakerNotesRequired"] = bool(
        raw.get("speakerNotesRequired") or raw.get("speaker_notes_required") or False
    )
    if not data["speakerNotesRequired"]:
        accepted.append("speakerNotesRequired")
    sp = raw.get("sourcePolicy") or raw.get("source_policy") or {}
    data["sourcePolicy"] = SourcePolicy(
        allow_web=sp.get("allowWeb", sp.get("allow_web", True)),
        allow_uploads=sp.get("allowUploads", sp.get("allow_uploads", True)),
        require_citations=sp.get("requireCitations", sp.get("require_citations", False)),
    )
    if "sourcePolicy" not in raw and "source_policy" not in raw:
        accepted.append("sourcePolicy")
    if not sp.get("requireCitations") and not sp.get("require_citations"):
        accepted.append("requireCitations")
    data["defaultsAccepted"] = accepted
    data["workflowMode"] = raw.get("workflowMode") or raw.get("workflow_mode") or "normal"

    return TaskBrief.model_validate(data)


def merge_brief_answers(brief: TaskBrief, answers: dict[str, Any]) -> TaskBrief:
    data = brief.model_dump(by_alias=True)
    scalar_fields = {
        "topic": "topic",
        "scope": "scope",
        "purpose": "purpose",
        "audience": "audience",
        "usageContext": "usageContext",
        "language": "language",
        "tone": "tone",
        "slideCountTarget": "slideCountTarget",
        "visualStyle": "visualStyle",
        "narrativePreference": "narrativePreference",
        "researchMode": "researchMode",
        "aspectRatio": "aspectRatio",
        "deadline": "deadline",
    }
    for k, v in answers.items():
        if k in scalar_fields and v is not None and v != "":
            if k == "slideCountTarget" and v == "custom":
                continue
            data[scalar_fields[k]] = v
        if k == "brandConstraints" and v:
            data["brandConstraints"] = v if isinstance(v, list) else [str(v)]
        if k == "chartRequirements" and v:
            data["chartRequirements"] = v if isinstance(v, list) else [str(v)]
        if k == "exportTargets" and v:
            data["exportTargets"] = v if isinstance(v, list) else [str(v)]
        if k == "speakerNotesRequired":
            data["speakerNotesRequired"] = bool(v)
        if k == "sourcePolicy" and isinstance(v, dict):
            sp = data.get("sourcePolicy") or {}
            sp.update(v)
            data["sourcePolicy"] = sp
            if v.get("requireCitations"):
                data.setdefault("sourcePolicy", {})["requireCitations"] = True

    if "slideCountTarget" in answers and answers["slideCountTarget"] not in (None, "", "custom"):
        tc = int(answers["slideCountTarget"])
        data["slideCountMin"] = max(4, tc - 2)
        data["slideCountMax"] = min(20, tc + 2)

    touched = set(answers.keys())
    accepted = [f for f in data.get("defaultsAccepted") or [] if f not in touched]
    data["defaultsAccepted"] = accepted
    return TaskBrief.model_validate(data)


def _extract_topic(user_message: str) -> str:
    text = user_message.strip()
    if len(text) <= 40:
        return text
    return text[:37] + "..."


def _scene_to_usage(scene: Any) -> str:
    mapping = {
        "work_report": "工作汇报",
        "course_lecture": "课程讲授",
        "general": "演示汇报",
    }
    return mapping.get(str(scene or ""), "演示汇报")
