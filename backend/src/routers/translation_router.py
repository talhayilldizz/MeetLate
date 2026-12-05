from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession
from src.database.connection import get_db
from src.schemas.translation_schema import (
    TranslationRequest,
    TranslationResponse
)
from src.controllers.translation_controller import (
    TranslationController
)


router = APIRouter(
    prefix="/api/translation",
    tags=["Translation"]
)


@router.post(
    "",
    response_model=TranslationResponse
)
async def translate(
    data: TranslationRequest,
    db: AsyncSession = Depends(get_db)
):

    return await TranslationController.translate(
        db,
        data
    )


@router.get("/models")
async def get_models():

    return await TranslationController.get_models()