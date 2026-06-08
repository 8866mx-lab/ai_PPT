"""Agent-related Pydantic schemas: plan steps and evidence."""

from __future__ import annotations

from pydantic import BaseModel


class PlanStepItem(BaseModel):
    id: str
    step_index: int
    name: str
    description: str
    status: str


class PlanStepsListResponse(BaseModel):
    items: list[PlanStepItem]


class EvidenceSummaryPoint(BaseModel):
    text: str
    source: str
    confidence: float


class EvidenceSourceItem(BaseModel):
    id: str
    type: str
    title: str
    summary: str
    source_url: str | None
    file_path: str | None


class EvidenceData(BaseModel):
    summary_points: list[EvidenceSummaryPoint]
    sources: list[EvidenceSourceItem]
