import asyncio
import logging

from datetime import datetime

from fastapi import WebSocket

from src.pipelines.streaming_pipeline import StreamingPipeline
from src.pipelines.streaming_queue import StreamingQueue

from src.runtime.task_cleanup import finish_before_cancel
from src.streaming.stream_protocol import StreamProtocol
from src.streaming.result_handler import ResultHandler
from src.streaming.audio_receiver import AudioReceiver


logger = logging.getLogger(__name__)


class StreamSession:

    QUEUE_SIZE = 3

    def __init__(
        self,
        websocket: WebSocket,
        session_id: int,
        direction: str,
        source_language: str,
        target_language: str,
        stt_model: str,
        llm_model: str,
        save_transcript: bool,
        session_started_at: datetime,
        stop_event: asyncio.Event
    ):
        self._websocket = websocket
        self._session_id = session_id
        self._direction = direction
        self._stop_event = stop_event
        self._early_tts = (
            websocket.query_params.get("early_tts") == "1"
        )
        self._send_lock = asyncio.Lock()
        self._pipeline = StreamingPipeline(
            session_id=session_id,
            direction=direction,
            source_language=source_language,
            target_language=target_language,
            stt_model=stt_model,
            llm_model=llm_model,
            save_transcript=save_transcript
        )
        self._queue = StreamingQueue(
            pipeline=self._pipeline,
            max_size=self.QUEUE_SIZE
        )
        self._protocol = StreamProtocol(
            websocket=websocket,
            send_lock=self._send_lock
        )
        self._result_handler = ResultHandler(
            protocol=self._protocol,
            session_id=session_id,
            direction=direction,
            save_transcript=save_transcript
        )
        self._audio_receiver = AudioReceiver(
            websocket=websocket,
            protocol=self._protocol,
            pipeline=self._pipeline,
            queue=self._queue,
            session_started_at=session_started_at
        )

    async def _on_result(self, result: dict) -> None:

        await self._result_handler.handle(
            result=result,
            stream_offset_ms=(
                self._audio_receiver.stream_offset_ms
            )
        )

    async def _send_ready(self) -> None:
        await self._protocol.send_event({
            "type": "stream_ready",
            "session_id": self._session_id,
            "direction": self._direction,
            "sample_rate": 16000,
            "channels": 1,
            "frame_bytes": AudioReceiver.FRAME_BYTES,
            "early_tts": self._early_tts
        })

    async def _handle_meeting_end(
        self,
        worker: asyncio.Task,
        receiver: asyncio.Task
    ) -> None:
        async with self._send_lock:
            worker.cancel()
            receiver.cancel()
            await self._websocket.send_json({
                "type": "stream_end",
                "reason": "meeting_ended"
            })

            await self._websocket.close(code=1000)

    async def _handle_client_stop(self) -> None:
        await self._protocol.send_event({
            "type": "stream_end",
            "reason": "client_stopped"
        })

        await self._websocket.close(code=1000)

    async def _cleanup(
        self,
        *tasks: asyncio.Task
    ) -> None:

        for task in tasks:
            task.cancel()

        await asyncio.gather(
            *tasks,
            return_exceptions=True
        )

    async def _run_tasks(self) -> None:
        worker = asyncio.create_task(
            self._queue.run(
                self._on_result,
                early_tts=self._early_tts
            )
        )

        receiver = asyncio.create_task(
            self._audio_receiver.run()
        )

        stop_task = asyncio.create_task(
            self._stop_event.wait()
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

                await self._handle_meeting_end(
                    worker,
                    receiver
                )

            elif worker in done:

                worker.result()

                raise RuntimeError(
                    "Translation worker stopped unexpectedly"
                )

            elif receiver in done and receiver.result():

                await self._handle_client_stop()

        finally:

            await finish_before_cancel(
                self._cleanup(worker, receiver, stop_task)
            )

    async def run(self) -> None:

        try:

            if self._stop_event.is_set():

                await self._websocket.close(
                    code=1008,
                    reason="Meeting ended"
                )

                return

            await self._send_ready()

            await self._run_tasks()

        finally:

            self._pipeline.reset()
