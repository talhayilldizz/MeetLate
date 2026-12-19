import asyncio
import logging

from contextlib import suppress
from datetime import datetime, timezone

from fastapi import WebSocket, WebSocketDisconnect

from src.database.connection import AsyncSessionLocal
from src.models.session import MeetingSession
from src.models.settings import Settings

from src.runtime.model_manager import model_manager
from src.runtime.model_lifecycle import model_lifecycle_lock
from src.runtime.connection_manager import connection_manager

from src.streaming.stream_session import StreamSession


logger = logging.getLogger(__name__)


class StreamingController:

    @staticmethod
    async def connect(
        websocket: WebSocket,
        session_id: int,
        direction: str
    ):
        await websocket.accept()

        if direction not in ("incoming", "outgoing"):

            await websocket.close(
                code=1008,
                reason="Invalid direction"
            )

            return

        # Register before reading the session. A concurrent REST stop
        # either sees our event or commits before we check the session.
        async with model_lifecycle_lock:
            stop_event = connection_manager.register(session_id, direction)

        if stop_event is None:

            await websocket.close(
                code=1008,
                reason="Stream already connected"
            )

            return

        try:

            await StreamingController._stream(
                websocket=websocket,
                session_id=session_id,
                direction=direction,
                stop_event=stop_event
            )

        except WebSocketDisconnect:

            logger.info(
                "Streaming client disconnected"
            )

        except Exception:

            logger.exception(
                "Streaming connection failed"
            )

            with suppress(
                RuntimeError,
                WebSocketDisconnect,
                OSError
            ):

                await websocket.close(code=1011)

        finally:

            connection_manager.unregister(
                session_id,
                direction,
                stop_event
            )

    @staticmethod
    async def _stream(
        websocket: WebSocket,
        session_id: int,
        direction: str,
        stop_event: asyncio.Event
    ):

        async with AsyncSessionLocal() as db:

            session = await db.get(
                MeetingSession,
                session_id
            )

            settings = await db.get(Settings, 1)

            if (
                session is None
                or session.status != "active"
                or settings is None
            ):

                await websocket.close(
                    code=1008,
                    reason="Invalid or inactive session"
                )

                return

            configuration = {
                "stt_model": settings.stt_model,
                "llm_model": settings.llm_model,
                "source_language": session.source_language,
                "target_language": session.target_language
            }

            if not model_manager.is_ready_for(
                **configuration
            ):

                await websocket.close(
                    code=1013,
                    reason="AI models are not ready"
                )

                return

            save_transcript = bool(
                session.save_transcript
            )

            session_started_at = datetime.fromisoformat(
                session.started_at
            )

            if session_started_at.tzinfo is None:

                session_started_at = session_started_at.replace(
                    tzinfo=timezone.utc
                )

        stream_session = StreamSession(
            websocket=websocket,
            session_id=session_id,
            direction=direction,
            save_transcript=save_transcript,
            session_started_at=session_started_at,
            stop_event=stop_event,
            **configuration
        )

        await stream_session.run()
