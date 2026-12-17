import json
from src.agents.base_agent import BaseAgent
from src.agents.agent_config import AgentConfig
from src.tools.tool_registry import ToolRegistry
from src.orchestrator.context import (
    MeetingContext,
    TranscriptChunk
)
from src.prompts.decision_prompt import (
    DECISION_SYSTEM_PROMPT
)
from src.schemas.decision_schema import (
    DecisionItem,
    DecisionOutput,
    DecisionResult
)

class DecisionAgent(BaseAgent):
    name = "decision_agent"
    system_prompt = DECISION_SYSTEM_PROMPT
    allowed_tools = ()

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
    def _normalize(value: str | None) -> str:
        if value is None:
            return ""

        return " ".join(
            value.casefold().split()
        )

    def _validate_output(
        self,
        output: DecisionOutput,
        allowed_ids: set[int]
    ) -> DecisionOutput:

        for item in output.decisions:
            returned_ids = set(
                item.transcript_ids
            )

            invalid_ids = returned_ids - allowed_ids

            if invalid_ids:
                raise ValueError(
                    "Decision contains invalid transcript IDs: "
                    f"{sorted(invalid_ids)}"
                )

            if len(returned_ids) != len(item.transcript_ids):
                raise ValueError(
                    "Decision contains duplicate transcript IDs"
                )

        return output

    async def _extract_chunk(
        self,
        chunk: TranscriptChunk,
        output_language: str
    ) -> DecisionOutput:

        payload = {
            "output_language": output_language,
            "chunk_index": chunk.index,
            "transcripts": chunk.transcripts
        }

        user_prompt = json.dumps(
            payload,
            ensure_ascii=False,
            allow_nan=False,
            separators=(",", ":")
        )

        result = await self.run_structured(
            user_prompt=user_prompt,
            output_schema=DecisionOutput
        )

        return self._validate_output(
            output=result,
            allowed_ids=set(
                chunk.transcript_ids
            )
        )

    def _deduplicate(
        self,
        items: list[DecisionItem]
    ) -> list[DecisionItem]:

        unique_items: dict[
            tuple[str, str],
            DecisionItem
        ] = {}

        for item in items:
            key = (
                self._normalize(item.decision),
                self._normalize(item.rationale)
            )

            if key not in unique_items:

                unique_items[key] = item

                continue

            existing = unique_items[key]

            merged_ids = list(
                dict.fromkeys([
                    *existing.transcript_ids,
                    *item.transcript_ids
                ])
            )

            unique_items[key] = DecisionItem(
                decision=existing.decision,
                rationale=existing.rationale,
                transcript_ids=merged_ids
            )

        return list(
            unique_items.values()
        )

    async def extract_decisions(
        self,
        context: MeetingContext,
        output_language: str | None = None
    ) -> DecisionResult:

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

        all_decisions: list[DecisionItem] = []

        llm_calls = 0

        for chunk in context.chunks:
            result = await self._extract_chunk(
                chunk=chunk,
                output_language=output_language
            )

            all_decisions.extend(
                result.decisions
            )

            llm_calls += 1

        unique_decisions = self._deduplicate(
            all_decisions
        )

        allowed_ids = set(
            context.transcript_ids
        )

        for item in unique_decisions:
            if not set(item.transcript_ids).issubset(
                allowed_ids
            ):

                raise ValueError(
                    "Decision contains invalid source IDs"
                )

        return DecisionResult(
            decisions=unique_decisions,
            session_id=context.session_id,
            workflow_id=context.workflow_id,
            output_language=output_language,
            analyzed_transcript_count=(
                context.transcript_count
            ),
            chunk_count=context.chunk_count,
            llm_calls=llm_calls
        )