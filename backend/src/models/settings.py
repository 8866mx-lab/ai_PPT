"""Settings API schemas aligned with docs/api-contracts.md."""

from __future__ import annotations

from pydantic import BaseModel, Field


class SettingsDataResponse(BaseModel):
    llm_provider: str
    llm_base_url: str
    llm_model: str
    llm_api_key_set: bool
    image_provider: str
    image_model: str
    image_api_key_set: bool
    search_api_key_set: bool


class SettingsUpdateRequest(BaseModel):
    llm_provider: str | None = None
    llm_base_url: str | None = None
    llm_model: str | None = None
    llm_api_key: str | None = None
    image_provider: str | None = None
    image_model: str | None = None
    image_api_key: str | None = None
    search_api_key: str | None = None


class SettingsSaveResponse(BaseModel):
    saved: bool


class SettingsTestRequest(BaseModel):
    targets: list[str] = Field(default_factory=list)


class SettingsTestResult(BaseModel):
    ok: bool
    message: str


class SettingsTestResponse(BaseModel):
    llm: SettingsTestResult | None = None
    image: SettingsTestResult | None = None
    search: SettingsTestResult | None = None
