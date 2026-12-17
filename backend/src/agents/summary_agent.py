import json
from typing import Any
from src.agents.base_agent import BaseAgent
from src.agents.agent_config import AgentConfig
from src.tools.tool_registry import ToolRegistry
from src.orchestrator.context import (
    MeetingContext,
    TranscriptChunk
)
from src.prompts.summary_prompt import (
    SUMMARY_SYSTEM_PROMPT
)
from src.schemas.summary_schema import (
    SummaryOutput,
    SummaryResult
)

class SummaryAgent(BaseAgent):
    name = "summary_agent"
    system_prompt = SUMMARY_SYSTEM_PROMPT
    allowed_tools = ()
    MAX_SUMMARY_BYTES = 1200
    MAX_REDUCE_BYTES = 2500

    def __init__(
        self,
        registry: ToolRegistry,
        config: AgentConfig | None = None
    ):
        super().__init__(
            registry=registry,
            config=config or AgentConfig(
                temperature=0.0
            )
        )

    @staticmethod
    def _serialize(data: Any) -> str:
        return json.dumps(
            data,
            ensure_ascii=False,
            allow_nan=False,
            separators=(",", ":")
        )

    def _validate_output(
        self,
        output: SummaryOutput,
        allowed_ids: set[int]
    ) -> SummaryOutput:

        returned_ids = set(
            output.transcript_ids
        )


        invalid_ids = returned_ids - allowed_ids

        if invalid_ids:
            raise ValueError(
                f"Summary contains invalid transcript IDs: "
                f"{sorted(invalid_ids)}"
            )

        if len(returned_ids) != len(output.transcript_ids):

            raise ValueError(
                "Summary contains duplicate transcript IDs"
            )

        serialized = self._serialize(
            output.model_dump()
        )
        size_bytes = len(
            serialized.encode("utf-8")
        )
        if size_bytes > self.MAX_SUMMARY_BYTES:

            raise ValueError(
                "Summary exceeds the output size limit"
            )

        return output

    async def _summarize_chunk(
        self,
        chunk: TranscriptChunk,
        output_language: str
    ) -> SummaryOutput:
        payload = {
            "mode": "MAP",
            "output_language": output_language,
            "chunk_index": chunk.index,
            "transcripts": chunk.transcripts
        }

        result = await self.run_structured(
            user_prompt=self._serialize(payload),
            output_schema=SummaryOutput
        )

        return self._validate_output(
            output=result,
            allowed_ids=set(
                chunk.transcript_ids
            )
        )

    async def _merge_pair(
        self,
        first: SummaryOutput,
        second: SummaryOutput,
        output_language: str
    ) -> SummaryOutput:
        summaries = [
            first.model_dump(),
            second.model_dump()
        ]
        serialized = self._serialize(
            summaries
        )

        if (
            len(serialized.encode("utf-8"))
            > self.MAX_REDUCE_BYTES
        ):
            raise ValueError(
                "Partial summaries exceed reduce size limit"
            )

        payload = {
            "mode": "REDUCE",
            "output_language": output_language,
            "partial_summaries": summaries
        }

        result = await self.run_structured(
            user_prompt=self._serialize(payload),
            output_schema=SummaryOutput
        )

        allowed_ids = (
            set(first.transcript_ids)
            | set(second.transcript_ids)
        )

        return self._validate_output(
            output=result,
            allowed_ids=allowed_ids
        )

    async def summarize(
        self,
        context: MeetingContext,
        output_language: str | None = None
    ) -> SummaryResult:
        if not context.chunks:
            raise ValueError(
                "Meeting context has no transcript chunks"
            )

        if output_language is None:
            output_language = context.meeting[
                "source_language"
            ]

        if not output_language.strip():
            raise ValueError(
                "Output language is required"
            )

        partial_summaries: list[SummaryOutput] = []
        llm_calls = 0

        for chunk in context.chunks:
            summary = await self._summarize_chunk(
                chunk=chunk,
                output_language=output_language
            )
            partial_summaries.append(
                summary
            )
            llm_calls += 1

        while len(partial_summaries) > 1:
            merged_summaries: list[
                SummaryOutput
            ] = []
            for index in range(
                0,
                len(partial_summaries),
                2
            ):
                first = partial_summaries[index]

                # Tek kalan ozet bir sonraki
                # tura dogrudan aktarilir.
                if index + 1 >= len(partial_summaries):
                    merged_summaries.append(
                        first
                    )
                    continue

                second = partial_summaries[
                    index + 1
                ]

                merged = await self._merge_pair(
                    first=first,
                    second=second,
                    output_language=output_language
                )
                merged_summaries.append(
                    merged
                )
                llm_calls += 1
            partial_summaries = merged_summaries

        final_summary = partial_summaries[0]
        self._validate_output(
            output=final_summary,
            allowed_ids=set(
                context.transcript_ids
            )
        )

        return SummaryResult(
            summary=final_summary.summary,
            transcript_ids=final_summary.transcript_ids,
            session_id=context.session_id,
            workflow_id=context.workflow_id,
            output_language=output_language,
            analyzed_transcript_count=(
                context.transcript_count
            ),
            chunk_count=context.chunk_count,
            llm_calls=llm_calls
        )