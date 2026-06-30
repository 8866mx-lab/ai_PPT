"""Pydantic schemas for versioned workflow artifacts.

Note: ``deck_manifest`` is not implemented — deck completion is tracked via
``Task.deck_version`` and per-slide ``Slide`` rows, not a manifest artifact type.
"""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, Field


class SourcePolicy(BaseModel):
    allow_web: bool = True
    allow_uploads: bool = True
    require_citations: bool = False


class TaskBrief(BaseModel):
    topic: str = ""
    scope: str = Field(default="", alias="scope")
    purpose: str = ""
    audience: str = "通用受众"
    usage_context: str = Field(default="演示汇报", alias="usageContext")
    language: str = "zh-CN"
    tone: str = Field(default="专业克制", alias="tone")
    slide_count_target: int = Field(default=8, alias="slideCountTarget")
    slide_count_min: int = Field(default=6, alias="slideCountMin")
    slide_count_max: int = Field(default=12, alias="slideCountMax")
    source_policy: SourcePolicy = Field(default_factory=SourcePolicy, alias="sourcePolicy")
    research_mode: Literal["auto", "skip", "required"] = Field(default="auto", alias="researchMode")
    narrative_preference: str = Field(default="逻辑递进", alias="narrativePreference")
    visual_style: str = Field(default="简洁专业", alias="visualStyle")
    aspect_ratio: str = Field(default="16:9", alias="aspectRatio")
    brand_constraints: list[str] = Field(default_factory=list, alias="brandConstraints")
    chart_requirements: list[str] = Field(default_factory=list, alias="chartRequirements")
    speaker_notes_required: bool = Field(default=False, alias="speakerNotesRequired")
    export_targets: list[str] = Field(default_factory=lambda: ["html"], alias="exportTargets")
    deadline: str | None = Field(default=None, alias="deadline")
    defaults_accepted: list[str] = Field(default_factory=list, alias="defaultsAccepted")
    workflow_mode: Literal["normal", "guided"] = Field(default="normal", alias="workflowMode")
    version: int = 0

    model_config = {"populate_by_name": True}

    def model_dump_public(self) -> dict[str, Any]:
        return self.model_dump(by_alias=True, mode="json")


class ClarificationOption(BaseModel):
    option_id: str = Field(alias="optionId")
    label: str
    description: str = ""
    value: Any = None

    model_config = {"populate_by_name": True}


class RequirementSummaryItem(BaseModel):
    field: str
    label: str
    value: str = ""
    is_default: bool = Field(default=False, alias="isDefault")

    model_config = {"populate_by_name": True}


FieldSource = Literal["user", "inferred", "default", "missing"]
TraceEventStatus = Literal["done", "active", "pending"]


class BriefSummaryFieldValue(BaseModel):
    value: Any = ""
    source: FieldSource = "default"

    model_config = {"populate_by_name": True}


class BriefSummary(BaseModel):
    """Core brief fields for Guide Mode UI (5–7 fields)."""

    topic: BriefSummaryFieldValue = Field(default_factory=BriefSummaryFieldValue)
    purpose: BriefSummaryFieldValue = Field(default_factory=BriefSummaryFieldValue)
    audience: BriefSummaryFieldValue = Field(default_factory=BriefSummaryFieldValue)
    slide_count: BriefSummaryFieldValue = Field(
        default_factory=BriefSummaryFieldValue, alias="slideCount"
    )
    style: BriefSummaryFieldValue = Field(default_factory=BriefSummaryFieldValue)
    content_source: BriefSummaryFieldValue = Field(
        default_factory=BriefSummaryFieldValue, alias="contentSource"
    )
    language: BriefSummaryFieldValue = Field(default_factory=BriefSummaryFieldValue)

    model_config = {"populate_by_name": True}


class ClarificationTraceEvent(BaseModel):
    title: str
    detail: str
    status: TraceEventStatus = "done"

    model_config = {"populate_by_name": True}


class DefaultSettingItem(BaseModel):
    field: str
    label: str
    value: str = ""

    model_config = {"populate_by_name": True}


class ClarificationQuestion(BaseModel):
    question_id: str = Field(alias="questionId")
    field: str
    question: str
    group_title: str = Field(default="", alias="groupTitle")
    type: Literal["text", "single_choice", "multi_choice", "card_choice", "number", "boolean"] = "text"
    options: list[str] = Field(default_factory=list)
    option_cards: list[ClarificationOption] = Field(default_factory=list, alias="optionCards")
    default_value: Any = Field(default=None, alias="defaultValue")
    reason: str = ""
    required: bool = False
    skippable: bool = True
    progress_hint: float | None = Field(default=None, alias="progressHint")

    model_config = {"populate_by_name": True}


class ClarificationForm(BaseModel):
    round: int = 1
    max_rounds: int = 1
    mode: Literal["normal", "guided"] = "normal"
    questions: list[ClarificationQuestion] = Field(default_factory=list)
    summary: list[RequirementSummaryItem] = Field(default_factory=list)
    mandatory_reasons: list[str] = Field(default_factory=list, alias="mandatoryReasons")
    skipped: bool = False
    # Guide Mode display (additive; legacy clients ignore)
    trace_events: list[ClarificationTraceEvent] = Field(default_factory=list, alias="traceEvents")
    brief_summary: BriefSummary | None = Field(default=None, alias="briefSummary")
    priority_questions: list[ClarificationQuestion] = Field(
        default_factory=list, alias="priorityQuestions"
    )
    default_settings: list[DefaultSettingItem] = Field(
        default_factory=list, alias="defaultSettings"
    )
    advanced_fields: list[RequirementSummaryItem] = Field(
        default_factory=list, alias="advancedFields"
    )
    intro_message: str = Field(default="", alias="introMessage")

    model_config = {"populate_by_name": True}


class ResearchPlanStep(BaseModel):
    step_id: str = Field(alias="stepId")
    name: str
    description: str = ""
    query_hints: list[str] = Field(default_factory=list, alias="queryHints")

    model_config = {"populate_by_name": True}


class ResearchPlan(BaseModel):
    steps: list[ResearchPlanStep] = Field(default_factory=list)
    skipped: bool = False
    skip_reason: str = Field(default="", alias="skipReason")

    model_config = {"populate_by_name": True}


class EvidenceItem(BaseModel):
    evidence_id: str = Field(alias="evidenceId")
    type: str = "web_search"
    title: str = ""
    summary: str = ""
    source_url: str | None = Field(default=None, alias="sourceUrl")
    slide_id: str | None = Field(default=None, alias="slideId")
    node_id: str | None = Field(default=None, alias="nodeId")
    confidence: float = 0.85

    model_config = {"populate_by_name": True}


class DeckSlide(BaseModel):
    slide_id: str = Field(alias="slideId")
    index: int
    title: str
    purpose: str = ""
    key_points: list[str] = Field(default_factory=list, alias="keyPoints")
    evidence_ids: list[str] = Field(default_factory=list, alias="evidenceIds")
    visual_suggestion: str = Field(default="", alias="visualSuggestion")
    layout_intent: str = Field(default="content", alias="layoutIntent")

    model_config = {"populate_by_name": True}


class DeckSection(BaseModel):
    section_id: str = Field(alias="sectionId")
    title: str
    slide_ids: list[str] = Field(default_factory=list, alias="slideIds")

    model_config = {"populate_by_name": True}


class DeckOutline(BaseModel):
    deck_title: str = Field(alias="deckTitle")
    audience: str = ""
    objective: str = ""
    narrative: str = ""
    sections: list[DeckSection] = Field(default_factory=list)
    slides: list[DeckSlide] = Field(default_factory=list)
    version: int = 0

    model_config = {"populate_by_name": True}


class DeckTheme(BaseModel):
    color_tokens: dict[str, str] = Field(default_factory=dict, alias="colorTokens")
    typography_tokens: dict[str, str] = Field(default_factory=dict, alias="typographyTokens")
    spacing_tokens: dict[str, str] = Field(default_factory=dict, alias="spacingTokens")
    radius_shadow: dict[str, str] = Field(default_factory=dict, alias="radiusShadow")
    chart_palette: list[str] = Field(default_factory=list, alias="chartPalette")
    image_direction: str = Field(default="", alias="imageDirection")
    layout_rules: list[str] = Field(default_factory=list, alias="layoutRules")
    component_variants: dict[str, str] = Field(default_factory=dict, alias="componentVariants")
    sample_slide_id: str | None = Field(default=None, alias="sampleSlideId")
    sample_slide_index: int | None = Field(default=None, alias="sampleSlideIndex")
    version: int = 0

    model_config = {"populate_by_name": True}


class SlidePlanBlock(BaseModel):
    type: str
    text: str = ""
    items: list[str] = Field(default_factory=list)


class SlidePlan(BaseModel):
    slide_id: str = Field(alias="slideId")
    index: int
    purpose: str = ""
    layout_intent: str = Field(default="content", alias="layoutIntent")
    content_blocks: list[SlidePlanBlock] = Field(default_factory=list, alias="contentBlocks")
    visual_blocks: list[str] = Field(default_factory=list, alias="visualBlocks")
    evidence_ids: list[str] = Field(default_factory=list, alias="evidenceIds")
    locks: list[str] = Field(default_factory=list)
    generation_status: str = Field(default="pending", alias="generationStatus")
    outline_version: int = Field(default=0, alias="outlineVersion")
    theme_version: int = Field(default=0, alias="themeVersion")
    layout_type: str = Field(default="content", alias="layoutType")
    visual_hints: list[str] = Field(default_factory=list, alias="visualHints")

    model_config = {"populate_by_name": True}

    def to_legacy_slide_plan(self) -> dict[str, Any]:
        """Compat dict for existing slide_service HTML pipeline."""
        blocks: list[dict[str, Any]] = []
        for b in self.content_blocks:
            if b.type == "list":
                blocks.append({"type": "list", "items": b.items})
            else:
                blocks.append({"type": b.type, "text": b.text})
        return {
            "layout_type": self.layout_type or self.layout_intent,
            "content_blocks": blocks,
            "visual_hints": self.visual_hints or self.visual_blocks,
        }

    @classmethod
    def from_legacy(cls, slide_id: str, index: int, legacy: dict[str, Any], **kwargs: Any) -> SlidePlan:
        blocks: list[SlidePlanBlock] = []
        for raw in legacy.get("content_blocks") or []:
            if raw.get("type") == "list":
                blocks.append(SlidePlanBlock(type="list", items=list(raw.get("items") or [])))
            else:
                blocks.append(SlidePlanBlock(type=str(raw.get("type", "body")), text=str(raw.get("text", ""))))
        return cls(
            slideId=slide_id,
            index=index,
            layoutType=str(legacy.get("layout_type", "content")),
            layoutIntent=str(legacy.get("layout_type", "content")),
            contentBlocks=blocks,
            visualHints=list(legacy.get("visual_hints") or []),
            visualBlocks=list(legacy.get("visual_hints") or []),
            **kwargs,
        )
