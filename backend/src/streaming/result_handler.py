import logging

from src.database.connection import AsyncSessionLocal
from src.controllers.transcript_controller import (
    TranscriptController
)
from src.streaming.stream_protocol import StreamProtocol


logger = logging.getLogger(__name__)


class ResultHandler:

    def __init__(
        self,
        protocol: StreamProtocol,
        session_id: int,
        direction: str,
        save_transcript: bool
    ):
        self._protocol = protocol
        self._session_id = session_id
        self._direction = direction
        self._save_transcript = save_transcript

    async def handle(
        self,
        result: dict,
        stream_offset_ms: int | None
    ) -> None:

        metadata = dict(result)

        audio = metadata.pop(
            "translated_audio",
            None
        )

        if result["type"] == "translation_completed":

            self._add_session_timestamps(
                metadata,
                stream_offset_ms
            )

            await self._save_transcript_if_enabled(
                metadata
            )

        await self._protocol.send_result(
            metadata,
            audio
        )

    @staticmethod
    def _add_session_timestamps(
        metadata: dict,
        stream_offset_ms: int | None
    ) -> None:

        offset = stream_offset_ms or 0

        metadata["session_start_ms"] = (
            offset + metadata["start_ms"]
        )

        metadata["session_end_ms"] = (
            offset + metadata["end_ms"]
        )

    async def _save_transcript_if_enabled(
        self,
        metadata: dict
    ) -> None:

        metadata["transcript_id"] = None
        metadata["transcript_saved"] = False

        if not self._save_transcript:
            return

        try:

            async with AsyncSessionLocal() as db:

                transcript_id = await (
                    TranscriptController.save_translated_transcript(
                        db=db,
                        session_id=self._session_id,
                        direction=self._direction,
                        original_text=metadata["original_text"],
                        translated_text=metadata["translated_text"],
                        start_ms=metadata["session_start_ms"],
                        end_ms=metadata["session_end_ms"]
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