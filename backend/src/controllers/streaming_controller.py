import asyncio
import logging
from contextlib import suppress
from fastapi import WebSocket, WebSocketDisconnect
from src.database.connection import AsyncSessionLocal
from src.models.session import MeetingSession
from src.models.settings import Settings
from src.runtime.model_manager import model_manager
from src.runtime.connection_manager import connection_manager
from src.pipelines.streaming_pipeline import StreamingPipeline
from src.pipelines.streaming_queue import StreamingQueue
from datetime import datetime, timezone
from src.controllers.transcript_controller import (
    TranscriptController
)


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

        # Bağlantıyı Connection Manager'a kaydet
        stop_event = connection_manager.register(
            session_id,
            direction
        )

        # Aynı yönde ikinci bağlantıyı engelle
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

            # Bağlantı kaydını her durumda temizle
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

        # Toplantı ve model ayarlarını al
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

        # Her bağlantı için bağımsız pipeline
        pipeline = StreamingPipeline(
            session_id=session_id,
            direction=direction,
            save_transcript=save_transcript,
            **configuration
        )

        queue = StreamingQueue(
            pipeline=pipeline,
            max_size=3
        )

        send_lock = asyncio.Lock()
        stream_offset_ms: int | None =None

        async def send_event(event: dict):
            async with send_lock:
                await websocket.send_json(event)

        async def on_result(result: dict):
            metadata = dict(result)
            audio = metadata.pop(
                "translated_audio",
                None
            )

            if result["type"] == "translation_completed":
                offset = stream_offset_ms or 0  
                session_start_ms = (
                    offset + result["start_ms"]
                )

                session_end_ms = (
                    offset + result["end_ms"]
                )

                metadata["session_start_ms"] = session_start_ms
                metadata["session_end_ms"] = session_end_ms
                metadata["transcript_id"] = None
                metadata["transcript_saved"] = False

                if save_transcript:
                    try:
                        async with AsyncSessionLocal() as db:
                            transcript_id = await (
                                TranscriptController.save_streaming_transcript(
                                    db=db,
                                    session_id=session_id,
                                    direction=direction,
                                    original_text=result["original_text"],
                                    translated_text=result["translated_text"],
                                    start_ms=session_start_ms,
                                    end_ms=session_end_ms
                                )
                            )

                        metadata["transcript_id"] = transcript_id
                        metadata["transcript_saved"] = (
                            transcript_id is not None
                        )

                    except Exception:
                        logger.exception(
                            "Streaming transcript could not be saved"
                        )

                        metadata["transcript_error"] = (
                            "Transcript could not be saved"
                        )

            async with send_lock:
                if audio is not None:
                    metadata["audio_size"] = len(audio)
                    metadata["audio_format"] = "wav"

                await websocket.send_json(metadata)

                if audio is not None:
                    await websocket.send_bytes(audio)

        async def handle_event(event: dict | None):
            if event is None:
                return

            if event["type"] == "speech_end":
                segment = event["segment"]
                await send_event({
                    "type": "speech_end",
                    "reason": event["reason"],
                    "start_ms": segment.start_ms,
                    "end_ms": segment.end_ms,
                    "duration_ms": segment.duration_ms
                })

                try:
                    queue.submit(segment)

                except asyncio.QueueFull:
                    await send_event({
                        "type": "queue_full",
                        "start_ms": segment.start_ms,
                        "end_ms": segment.end_ms
                    })

            else:
                await send_event(event)

        async def receive_audio():
            nonlocal stream_offset_ms
            while True:
                message = await websocket.receive()

                if message["type"] == "websocket.disconnect":
                    return False
                pcm = message.get("bytes")

                if pcm is not None:
                    if len(pcm) != 1024:
                        await send_event({
                            "type" : "error",
                            "error":"Expected 1024 bytes"
                        })

                        continue

                    if stream_offset_ms is None:
                        elapsed_ms = (
                            datetime.now(timezone.utc)
                            - session_started_at
                        ).total_seconds() * 1000

                        stream_offset_ms = max(
                            0,
                            int(elapsed_ms - 32)
                        )

                    event = pipeline.process_frame(pcm)
                    await handle_event(event)

                elif message.get("text") == "stop":
                    await handle_event(
                        pipeline.flush()
                    )
                    await asyncio.wait_for(
                        queue.join(),
                        timeout=120
                    )
                    return True
                else:
                    await send_event({
                        "type": "error",
                        "error": "Unsupported message"
                    })

        if stop_event.is_set():
            await websocket.close(
                code=1008,
                reason="Meeting ended"
            )
            return
        await send_event({
            "type": "stream_ready",
            "session_id": session_id,
            "direction": direction,
            "sample_rate": 16000,
            "channels": 1,
            "frame_bytes": 1024
        })

        worker = asyncio.create_task(
            queue.run(on_result)
        )

        receiver = asyncio.create_task(
            receive_audio()
        )
        stop_task = asyncio.create_task(
            stop_event.wait()
        )

        try:
            done, _ = await asyncio.wait(
                {worker, receiver, stop_task},
                return_when=asyncio.FIRST_COMPLETED
            )

            if receiver in done and not receiver.result():
                logger.info(
                    "Streaming client disconnected"
                )
                return
            if stop_task in done:

                async with send_lock:
                    worker.cancel()
                    receiver.cancel()
                    await websocket.send_json({
                        "type": "stream_end",
                        "reason": "meeting_ended"
                    })
                    await websocket.close(code=1000)

            elif worker in done:
                worker.result()
                raise RuntimeError(
                    "Translation worker stopped unexpectedly"
                )

            elif receiver in done and receiver.result():
                await send_event({
                    "type": "stream_end",
                    "reason": "client_stopped"
                })
                await websocket.close(code=1000)

        finally:
            worker.cancel()
            receiver.cancel()
            stop_task.cancel()

            await asyncio.gather(
                worker,
                receiver,
                stop_task,
                return_exceptions=True
            )

            pipeline.reset()