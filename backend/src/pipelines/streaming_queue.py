import asyncio
import logging
from time import perf_counter
from collections.abc import Awaitable, Callable
from src.audio.speech_buffer import SpeechSegment
from src.pipelines.streaming_pipeline import StreamingPipeline


logger = logging.getLogger(__name__)


class StreamingQueue:
    def __init__(
        self,
        pipeline: StreamingPipeline,
        max_size: int = 3
    ):
        if max_size < 1:
            raise ValueError("Queue size must be positive")
        self._pipeline = pipeline
        self._queue = asyncio.Queue(
            maxsize=max_size
        )

    @property
    def pending_count(self) -> int:
        return self._queue.qsize()

    @property
    def is_full(self) -> bool:
        return self._queue.full()

    def submit(
        self,
        segment: SpeechSegment
    ) -> None:
        self._queue.put_nowait(
            (segment, perf_counter())
        )

    async def run(
        self,
        on_result: Callable[[dict], Awaitable[None]]
    ) -> None:
        while True:
            segment, queued_at = await self._queue.get()
            try:
                queue_wait_ms = (
                    perf_counter() - queued_at
                ) * 1000
                try:
                    result = await (
                        self._pipeline.translate_segment(
                            segment
                        )
                    )

                    result["metrics"]["queue_wait_ms"] = round(
                        queue_wait_ms, 2
                    )

                    result["metrics"]["processing_total_ms"] = round(
                        (perf_counter() - queued_at) * 1000,
                        2
                    )
                except Exception:
                    logger.exception(
                        "Streaming translation failed"
                    )
                    result = {
                        "type": "translation_failed",
                        "direction": self._pipeline.direction,
                        "start_ms": segment.start_ms,
                        "end_ms": segment.end_ms,
                        "error": "Translation failed"
                    }
                await on_result(result)
            finally:
                self._queue.task_done()

    async def join(self) -> None:
        await self._queue.join()