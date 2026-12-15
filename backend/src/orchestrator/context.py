import json

from dataclasses import dataclass
from typing import Any

from src.tools.base_tool import ToolContext
from src.tools.tool_executor import ToolExecutor
from src.tools.tool_registry import ToolRegistry


def serialize_transcripts(
    transcripts: list[dict[str, Any]] | tuple[dict[str, Any], ...]
) -> str:

    return json.dumps(
        transcripts,
        ensure_ascii=False,
        allow_nan=False,
        separators=(",", ":")
    )


@dataclass(frozen=True)
class TranscriptChunk:

    index: int

    transcripts: tuple[dict[str, Any], ...]

    @property
    def transcript_ids(self) -> list[int]:

        return [
            item["id"]
            for item in self.transcripts
        ]

    @property
    def start_ms(self) -> int:

        return min(
            item["start_ms"]
            for item in self.transcripts
        )

    @property
    def end_ms(self) -> int:

        return max(
            item["end_ms"]
            for item in self.transcripts
        )

    @property
    def text(self) -> str:

        return serialize_transcripts(
            self.transcripts
        )

    @property
    def size_bytes(self) -> int:

        return len(
            self.text.encode("utf-8")
        )


@dataclass(frozen=True)
class MeetingContext:

    session_id: int

    workflow_id: str

    meeting: dict[str, Any]

    chunks: tuple[TranscriptChunk, ...]

    @property
    def transcript_count(self) -> int:

        return sum(
            len(chunk.transcripts)
            for chunk in self.chunks
        )

    @property
    def chunk_count(self) -> int:

        return len(self.chunks)

    @property
    def transcript_ids(self) -> list[int]:

        return [
            transcript_id
            for chunk in self.chunks
            for transcript_id in chunk.transcript_ids
        ]


class TranscriptContextBuilder:

    def __init__(
        self,
        registry: ToolRegistry,
        max_chunk_bytes: int = 2400,
        page_size: int = 10
    ):

        if max_chunk_bytes < 512:
            raise ValueError("Chunk size is too small")

        if not 1 <= page_size <= 20:
            raise ValueError("Invalid page size")

        self.max_chunk_bytes = max_chunk_bytes
        self.page_size = page_size

        self.executor = ToolExecutor(
            registry=registry,
            allowed_tools=[
                "get_meeting",
                "get_transcripts"
            ]
        )

    async def _execute(
        self,
        name: str,
        arguments: dict[str, Any],
        context: ToolContext
    ) -> dict[str, Any]:

        result = await self.executor.execute(
            name=name,
            arguments=arguments,
            context=context
        )

        if not result["success"]:

            raise RuntimeError(
                f"{name} failed: "
                f"{result.get('error_code')} - "
                f"{result.get('error')}"
            )

        return result["data"]

    async def _get_meeting(
        self,
        context: ToolContext
    ) -> dict[str, Any]:

        meeting = await self._execute(
            name="get_meeting",
            arguments={},
            context=context
        )

        if meeting["id"] != context.session_id:
            raise RuntimeError("Meeting context mismatch")

        if meeting["status"] != "completed":
            raise ValueError("Meeting must be completed")

        if not meeting["save_transcript"]:
            raise ValueError("Transcript recording was disabled")

        return meeting

    async def _get_all_transcripts(
        self,
        context: ToolContext
    ) -> list[dict[str, Any]]:

        transcripts = []

        seen_ids: set[int] = set()

        offset = 0

        while True:

            page = await self._execute(
                name="get_transcripts",
                arguments={
                    "offset": offset,
                    "limit": self.page_size
                },
                context=context
            )

            if page["session_id"] != context.session_id:
                raise RuntimeError("Transcript context mismatch")

            if page["offset"] != offset:
                raise RuntimeError("Invalid page offset")

            items = page["transcripts"]

            if page["returned_count"] != len(items):
                raise RuntimeError("Invalid transcript count")

            for item in items:

                transcript_id = item["id"]

                if transcript_id in seen_ids:

                    raise RuntimeError(
                        f"Duplicate transcript: {transcript_id}"
                    )

                seen_ids.add(transcript_id)

                transcripts.append(item)

            if not page["has_more"]:
                break

            next_offset = page["next_offset"]

            if (
                not isinstance(next_offset, int)
                or not items
                or next_offset != offset + len(items)
            ):

                raise RuntimeError(
                    "Invalid transcript pagination"
                )

            offset = next_offset

        transcripts.sort(
            key=lambda item: (
                item["start_ms"],
                item["id"]
            )
        )

        return transcripts

    @staticmethod
    def _format_transcript(
        transcript: dict[str, Any],
        meeting: dict[str, Any]
    ) -> dict[str, Any]:

        direction = transcript["direction"]

        if direction == "outgoing":

            speaker = "self"
            language = meeting["source_language"]

        elif direction == "incoming":

            speaker = "participant"
            language = meeting["target_language"]

        else:

            raise ValueError(
                f"Invalid transcript direction: {direction}"
            )

        return {
            "id": transcript["id"],
            "speaker": speaker,
            "speaker_label": transcript["speaker_label"],
            "language": language,
            "start_ms": transcript["start_ms"],
            "end_ms": transcript["end_ms"],
            "text": transcript["original_text"]
        }

    def _get_size(
        self,
        transcripts: list[dict[str, Any]]
    ) -> int:

        serialized = serialize_transcripts(
            transcripts
        )

        return len(
            serialized.encode("utf-8")
        )

    def _create_chunks(
        self,
        transcripts: list[dict[str, Any]]
    ) -> tuple[TranscriptChunk, ...]:

        chunks: list[TranscriptChunk] = []

        current_chunk: list[dict[str, Any]] = []

        for transcript in transcripts:

            if self._get_size([transcript]) > self.max_chunk_bytes:

                raise ValueError(
                    f"Transcript {transcript['id']} "
                    "exceeds the chunk size limit"
                )

            candidate = [
                *current_chunk,
                transcript
            ]

            if self._get_size(candidate) > self.max_chunk_bytes:

                chunks.append(
                    TranscriptChunk(
                        index=len(chunks) + 1,
                        transcripts=tuple(current_chunk)
                    )
                )

                current_chunk = [transcript]

            else:

                current_chunk = candidate

        if current_chunk:

            chunks.append(
                TranscriptChunk(
                    index=len(chunks) + 1,
                    transcripts=tuple(current_chunk)
                )
            )

        return tuple(chunks)

    async def build(
        self,
        session_id: int,
        workflow_id: str
    ) -> MeetingContext:

        if session_id <= 0:
            raise ValueError("Invalid session ID")

        if not workflow_id.strip():
            raise ValueError("Workflow ID is required")

        context = ToolContext(
            session_id=session_id,
            workflow_id=workflow_id
        )

        meeting = await self._get_meeting(
            context
        )

        transcripts = await self._get_all_transcripts(
            context
        )

        if not transcripts:
            raise ValueError("Meeting has no transcripts")

        formatted_transcripts = [
            self._format_transcript(
                transcript,
                meeting
            )
            for transcript in transcripts
        ]

        chunks = self._create_chunks(
            formatted_transcripts
        )

        return MeetingContext(
            session_id=session_id,
            workflow_id=workflow_id,
            meeting=meeting,
            chunks=chunks
        )