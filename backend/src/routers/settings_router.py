from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession
from src.database.connection import get_db
from src.schemas.settings_schema import (
    SettingsResponse,
    SettingsUpdate
)
from src.controllers.settings_controller import SettingsController

router = APIRouter(
    prefix="/api/settings",
    tags=["Settings"]
)


@router.get("", response_model=SettingsResponse)
async def get_settings(
    db: AsyncSession = Depends(get_db)
):
    return await SettingsController.get_settings(db)


@router.patch("", response_model=SettingsResponse)
async def update_settings(
    data: SettingsUpdate,
    db: AsyncSession = Depends(get_db)
):
    return await SettingsController.update_settings(db, data)


@router.post("/reset", response_model=SettingsResponse)
async def reset_settings(
    db: AsyncSession = Depends(get_db)
):
    return await SettingsController.reset_settings(db)