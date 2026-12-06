from typing import Literal
from fastapi import (
    APIRouter,
    Depends,
    File,
    Form,
    Response,
    UploadFile
)
from sqlalchemy.ext.asyncio import AsyncSession
from src.database.connection import get_db
from src.schemas.pipeline_schema import PipelineRequest
from src.controllers.pipeline_controller import (
    PipelineController
)


router = APIRouter(
    prefix="/api/pipeline",
    tags=["Pipeline"]
)


@router.post(
    "/translate-audio",
    response_class=Response,
    responses={
        200: {
            "description": "Translated WAV audio",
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
async def translate_audio(
    file: UploadFile = File(...),
    session_id: int = Form(..., gt=0),
    direction: Literal[
        "incoming",
        "outgoing"
    ] = Form(...),
    speed: float = Form(
        1.0,
        ge=0.5,
        le=2.0
    ),
    start_ms: int | None = Form(
        None,
        ge=0
    ),
    db: AsyncSession = Depends(get_db)
):
    data = PipelineRequest(
        session_id=session_id,
        direction=direction,
        speed=speed,
        start_ms=start_ms
    )
    return await PipelineController.translate_audio(
        db,
        file,
        data
    )