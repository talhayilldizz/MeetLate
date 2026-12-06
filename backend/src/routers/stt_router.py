from typing import Literal
from fastapi import (
    APIRouter,
    Depends,
    UploadFile,
    File,
    Form
)
from sqlalchemy.ext.asyncio import AsyncSession
from src.database.connection import get_db
from src.controllers.stt_controller import STTController
from src.schemas.stt_schema import STTResponse

router = APIRouter(
    prefix="/api/stt",
    tags=["Speech-to-Text"]
)


@router.post(
    "/transcribe",
    response_model=STTResponse
)
async def transcribe(
    file: UploadFile = File(...),
    direction: Literal[
        "incoming",
        "outgoing"
    ] = Form(...),
    db: AsyncSession = Depends(get_db)
):

    return await STTController.transcribe(
        db,
        file,
        direction
    )