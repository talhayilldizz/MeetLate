from fastapi import APIRouter, Depends

from sqlalchemy.ext.asyncio import AsyncSession

from src.database.connection import get_db
from src.controllers.model_controller import ModelController


router = APIRouter(
    prefix="/api/models",
    tags=["Models"]
)


@router.get("/status")
async def get_model_status():

    return ModelController.get_status()


@router.post("/preload")
async def preload_models(
    force: bool = False,
    db: AsyncSession = Depends(get_db)
):

    return await ModelController.preload(
        db,
        force
    )