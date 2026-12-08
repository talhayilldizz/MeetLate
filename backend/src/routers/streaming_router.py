from fastapi import APIRouter, WebSocket

from src.controllers.streaming_controller import (
    StreamingController
)


router = APIRouter(
    prefix="/api/streaming",
    tags=["Streaming"]
)


@router.websocket("/{session_id}/{direction}")
async def stream_audio(
    websocket: WebSocket,
    session_id: int,
    direction: str
):

    await StreamingController.connect(
        websocket=websocket,
        session_id=session_id,
        direction=direction
    )