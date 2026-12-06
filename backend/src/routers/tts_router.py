from fastapi import APIRouter, Depends, Response
from sqlalchemy.ext.asyncio import AsyncSession
from src.database.connection import get_db
from src.schemas.tts_schema import TTSRequest
from src.controllers.tts_controller import TTSController


router = APIRouter(
    prefix="/api/tts",
    tags=["Text-to-Speech"]
)


@router.post(
    "/synthesize",
    response_class=Response,
    responses={
        200: {
            "description": "Generated WAV audio",
            "content": {
                "audio/wav": {
                    "schema": {
                        "type": "string",
                        "format": "binary"
                    }
                }
            }
        }
    }
)
async def synthesize(
    data: TTSRequest,
    db: AsyncSession = Depends(get_db)
):

    return await TTSController.synthesize(
        db,
        data
    )