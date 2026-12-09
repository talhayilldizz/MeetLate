import asyncio

from datetime import datetime, timezone

from fastapi import WebSocket

from src.pipelines.streaming_pipeline import StreamingPipeline
from src.pipelines.streaming_queue import StreamingQueue
from src.streaming.stream_protocol import StreamProtocol


class AudioReceiver:

    FRAME_BYTES = 1024
    FRAME_MS = 32
    DRAIN_TIMEOUT = 120

    def __init__(
        self,
        websocket: WebSocket,
        protocol: StreamProtocol,
        pipeline: StreamingPipeline,
        queue: StreamingQueue,
        session_started_at: datetime
    ):
        self._websocket = websocket
        self._protocol = protocol
        self._pipeline = pipeline
        self._queue = queue
        self._session_started_at = session_started_at

        self._stream_offset_ms: int | None = None

    @property
    def stream_offset_ms(self) -> int | None:

        return self._stream_offset_ms

    def _initialize_stream_offset(self) -> None:

        if self._stream_offset_ms is not None:
            return

        elapsed_ms = (
            datetime.now(timezone.utc)
            - self._session_started_at
        ).total_seconds() * 1000

        self._stream_offset_ms = max(
            0,
            int(elapsed_ms - self.FRAME_MS)
        )

    async def _handle_event(
        self,
        event: dict | None
    ) -> None:

        if event is None:
            return

        if event["type"] != "speech_end":

            await self._protocol.send_event(event)
            return

        segment = event["segment"]

        await self._protocol.send_event({
            "type": "speech_end",
            "reason": event["reason"],
            "start_ms": segment.start_ms,
            "end_ms": segment.end_ms,
            "duration_ms": segment.duration_ms
        })

        try:

            self._queue.submit(segment)

        except asyncio.QueueFull:

            await self._protocol.send_event({
                "type": "queue_full",
                "start_ms": segment.start_ms,
                "end_ms": segment.end_ms
            })

    async def _process_audio(
        self,
        pcm: bytes
    ) -> None:

        if len(pcm) != self.FRAME_BYTES:

            await self._protocol.send_event({
                "type": "error",
                "error": f"Expected {self.FRAME_BYTES} bytes"
            })

            return

        self._initialize_stream_offset()

        event = self._pipeline.process_frame(pcm)

        await self._handle_event(event)

    async def _finish_stream(self) -> None:

        await self._handle_event(
            self._pipeline.flush()
        )

        await asyncio.wait_for(
            self._queue.join(),
            timeout=self.DRAIN_TIMEOUT
        )

    async def run(self) -> bool:

        while True:

            message = await self._websocket.receive()

            if message["type"] == "websocket.disconnect":
                return False

            pcm = message.get("bytes")

            if pcm is not None:

                await self._process_audio(pcm)

            elif message.get("text") == "stop":

                await self._finish_stream()

                return True

            else:

                await self._protocol.send_event({
                    "type": "error",
                    "error": "Unsupported message"
                })