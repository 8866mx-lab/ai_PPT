"""System settings routes."""

from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from pycore.api.responses import APIResponse, success_response
from src.api.deps import get_db
from src.models.settings import (
    SettingsDataResponse,
    SettingsSaveResponse,
    SettingsTestRequest,
    SettingsTestResponse,
    SettingsUpdateRequest,
)
from src.services import settings_service

router = APIRouter(prefix="/settings", tags=["settings"])


@router.get("", response_model=APIResponse[SettingsDataResponse])
async def get_settings(
    session: AsyncSession = Depends(get_db),
) -> APIResponse[SettingsDataResponse]:
    data = await settings_service.get_settings(session)
    return success_response(data)


@router.put("", response_model=APIResponse[SettingsSaveResponse])
async def update_settings(
    body: SettingsUpdateRequest,
    session: AsyncSession = Depends(get_db),
) -> APIResponse[SettingsSaveResponse]:
    data = await settings_service.update_settings(session, body)
    return success_response(data)


@router.post("/test", response_model=APIResponse[SettingsTestResponse])
async def test_settings(
    body: SettingsTestRequest,
    session: AsyncSession = Depends(get_db),
) -> APIResponse[SettingsTestResponse]:
    data = await settings_service.test_settings(session, body)
    return success_response(data)
