import json
from typing import Any
from pydantic import Field
from sqlalchemy import select
from src.database.connection import AsyncSessionLocal
from src.models.session import MeetingSession
from src.models.transcript import Transcript
from src.tools.base_tool import (
    BaseTool,
    ToolArguments,
    ToolContext
)


class GetTranscriptsArguments(ToolArguments):

    offset: int = Field(
        default=0,
        ge=0,
        description="Number of speech segments to skip."
    )

    limit: int = Field(
        default=5,
        ge=1,
        le=20,
        description="Maximum number of speech segments."
    )


class GetTranscriptsTool(BaseTool[GetTranscriptsArguments]):
    name = "get_transcripts"
    description = (
        "Returns chronological speech segments from "
        "the current meeting, including original text, "
        "translated text, speaker information and timestamps. "
        "Use next_offset to retrieve additional segments."
    )

    input_schema = GetTranscriptsArguments
    MAX_RESULT_CHARS = 5000

    async def run(
        self,
        arguments: GetTranscriptsArguments,
        context: ToolContext
    ) -> dict[str, Any]:
        session_id = context.session_id
        if session_id is None or session_id <= 0:
            raise ValueError("Meeting context is required")
        async with AsyncSessionLocal() as db:
            meeting = await db.get(
                MeetingSession,
                session_id
            )
            if meeting is None:
                raise ValueError("Meeting not found")
            statement = (
                select(Transcript)
                .where(
                    Transcript.session_id == session_id
                )
                .order_by(
                    Transcript.start_ms.asc(),
                    Transcript.id.asc()
                )
                .offset(arguments.offset)
                .limit(arguments.limit + 1)
            )
            result = await db.execute(statement)
            rows = result.scalars().all()
            items = [
                {
                    "id": row.id,
                    "direction": row.direction,
                    "speaker_label": row.speaker_label,
                    "original_text": row.original_text,
                    "translated_text": row.translated_text,
                    "start_ms": row.start_ms,
                    "end_ms": row.end_ms
                }
                for row in rows[:arguments.limit]
            ]

        def build_response(count: int) -> dict[str, Any]:
            has_more = len(rows) > count
            return {
                "session_id": session_id,
                "offset": arguments.offset,
                "returned_count": count,
                "has_more": has_more,
                "next_offset": (
                    arguments.offset + count
                    if has_more
                    else None
                ),
                "transcripts": items[:count]
            }

        if not items:
            return build_response(0)

        for count in range(len(items), 0, -1):
            response = build_response(count)
            serialized = json.dumps(
                response,
                ensure_ascii=False,
                allow_nan=False
            )

            if len(serialized) <= self.MAX_RESULT_CHARS:
                return response

        raise ValueError(
            "A single transcript exceeds the tool result limit"
        )