from typing import Any
from src.database.connection import AsyncSessionLocal
from src.models.session import MeetingSession
from src.tools.base_tool import (
    BaseTool,
    ToolArguments,
    ToolContext
)


class GetMeetingArguments(ToolArguments):

    pass


class GetMeetingTool(BaseTool[GetMeetingArguments]):

    name = "get_meeting"

    description = (
        "Returns the current meeting information, "
        "including its title, languages, timestamps "
        "and recording preferences."
    )

    input_schema = GetMeetingArguments

    async def run(
        self,
        arguments: GetMeetingArguments,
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

            return {
                "id": meeting.id,
                "title": meeting.title,
                "source_language": meeting.source_language,
                "target_language": meeting.target_language,
                "started_at": meeting.started_at,
                "ended_at": meeting.ended_at,
                "status": meeting.status,
                "save_transcript": bool(
                    meeting.save_transcript
                ),
                "generate_report": bool(
                    meeting.generate_report
                )
            }