import asyncio
import logging
from time import perf_counter
from uuid import uuid4
from collections.abc import Awaitable, Callable
from src.runtime.task_cleanup import finish_before_cancel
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
            raise ValueError(
                "Queue size must be positive"
            )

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
        on_result: Callable[
            [dict],
            Awaitable[None]
        ],
        *,
        early_tts: bool = False
    ) -> None:
        while True:
            segment, queued_at = await self._queue.get()

            try:
                await self._process_segment(
                    segment=segment,
                    queued_at=queued_at,
                    on_result=on_result,
                    early_tts=early_tts
                )

            finally:
                self._queue.task_done()

    async def _process_segment(
        self,
        segment: SpeechSegment,
        queued_at: float,
        on_result: Callable[
            [dict],
            Awaitable[None]
        ],
        early_tts: bool
    ) -> None:
        segment_id = str(uuid4())
        queue_wait_ms = (
            perf_counter() - queued_at
        ) * 1000

        audio_count = 0
        delivery_error = None
        worker = asyncio.current_task()

        async def on_audio(
            index: int,
            sentence: str,
            audio: bytes
        ) -> None:
            nonlocal audio_count
            nonlocal delivery_error

            # Finish in-flight inference without delivering late Early TTS audio.
            if worker.cancelling():
                return

            try:
                await on_result({
                    "type": "translation_audio_chunk",
                    "segment_id": segment_id,
                    "chunk_index": index,
                    "session_id": self._pipeline.session_id,
                    "direction": self._pipeline.direction,
                    "start_ms": segment.start_ms,
                    "end_ms": segment.end_ms,
                    "sentence": sentence,
                    "translated_audio": audio
                })

                audio_count += 1

            except Exception as exc:
                delivery_error = exc
                raise

        try:
            if early_tts:
                result = await finish_before_cancel(
                    self._pipeline.translate_segment_stream(
                        segment=segment,
                        on_audio=on_audio
                    )
                )
                result["segment_id"] = segment_id
                result["audio_count"] = audio_count
                result["metrics"]["first_audio_with_queue_ms"] = round(
                    queue_wait_ms
                    + result["metrics"]["first_audio_ms"],
                    2
                )

            else:
                result = await finish_before_cancel(
                    self._pipeline.translate_segment(
                        segment
                    )
                )
            result["metrics"]["queue_wait_ms"] = round(
                queue_wait_ms,
                2
            )
            result["metrics"]["processing_total_ms"] = round(
                (perf_counter() - queued_at) * 1000,
                2
            )

        except Exception:
            if delivery_error is not None:
                raise delivery_error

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

            if early_tts:
                result["segment_id"] = segment_id
                result["audio_count"] = audio_count
                result["partial_audio"] = audio_count > 0

        await on_result(result)

    async def join(self) -> None:
        await self._queue.join()
