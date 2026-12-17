from typing import Any

from src.agents.action_agent import ActionAgent
from src.agents.decision_agent import DecisionAgent
from src.agents.summary_agent import SummaryAgent
from src.agents.topic_agent import TopicAgent
from src.database.base import utc_now
from src.tools.base_tool import ToolContext
from src.tools.tool_registry import ToolRegistry
from src.tools.tool_executor import ToolExecutor
from src.tools.registry_factory import create_tool_registry
from src.schemas.workflow_schema import AgentExecutionResult, WorkflowResult
from src.schemas.summary_schema import (
    SummaryOutput,
    SummaryResult
)
from src.schemas.action_schema import ActionResult
from src.schemas.decision_schema import DecisionResult
from src.schemas.topic_schema import TopicResult
from src.schemas.meeting_report_schema import (
    MeetingReport,
    ReportMeetingInfo,
    ReportStatistics
)


class ReportAgent:
    name = "report_agent"
    allowed_tools = (
        "get_meeting",
    )
    def __init__(
        self,
        registry: ToolRegistry | None = None
    ):
        self.registry = (
            registry
            if registry is not None
            else create_tool_registry()
        )

        self.executor = ToolExecutor(
            registry=self.registry,
            allowed_tools=self.allowed_tools
        )

    @staticmethod
    def _completed_agents(
        workflow: WorkflowResult
    ) -> dict[str, AgentExecutionResult]:
        if workflow.status != "completed":
            raise ValueError(
                "Report requires a completed workflow"
            )

        agents = {agent.agent_name: agent for agent in workflow.agents}
        if (
            len(agents) != len(workflow.agents)
            or len(agents) != workflow.total_agents
            or workflow.completed_agents != workflow.total_agents
            or workflow.failed_agents != 0
        ):
            raise ValueError(
                "Not all required agents completed"
            )

        return agents

    @staticmethod
    def _take_agent_result(
        workflow: WorkflowResult,
        agents: dict[str, AgentExecutionResult],
        agent_name: str
    ) -> dict[str, Any]:
        agent = agents.pop(agent_name, None)
        if agent is None:
            raise ValueError(f"Required agent not found: {agent_name}")
        if agent.status != "completed":
            raise ValueError(f"Agent did not complete: {agent_name}")
        if agent.result is None:
            raise ValueError(f"Agent result is missing: {agent_name}")

        expected_values = {
            "session_id": workflow.session_id,
            "workflow_id": workflow.workflow_id,
            "output_language": workflow.output_language,
            "analyzed_transcript_count": workflow.transcript_count,
            "chunk_count": workflow.chunk_count
        }
        for key, expected in expected_values.items():
            if agent.result.get(key) != expected:
                raise ValueError(f"{agent_name}: {key} mismatch")

        return agent.result

    async def _get_meeting(
        self,
        workflow: WorkflowResult
    ) -> ReportMeetingInfo:
        context = ToolContext(
            session_id=workflow.session_id,
            workflow_id=workflow.workflow_id
        )
        result = await self.executor.execute(
            name="get_meeting",
            arguments={},
            context=context
        )

        if not result["success"]:
            raise RuntimeError(
                "Could not retrieve meeting information"
            )

        meeting = result["data"]
        if meeting["id"] != workflow.session_id:
            raise ValueError(
                "Meeting session mismatch"
            )

        if meeting["status"] != "completed":
            raise ValueError(
                "Meeting must be completed"
            )

        return ReportMeetingInfo(
            session_id=meeting["id"],
            title=meeting["title"],
            source_language=meeting["source_language"],
            target_language=meeting["target_language"],
            started_at=meeting["started_at"],
            ended_at=meeting["ended_at"]
        )

    async def generate(
        self,
        workflow: WorkflowResult
    ) -> MeetingReport:
        agents = self._completed_agents(workflow)

        summary = SummaryResult.model_validate(
            self._take_agent_result(workflow, agents, SummaryAgent.name)
        )
        actions = ActionResult.model_validate(
            self._take_agent_result(workflow, agents, ActionAgent.name)
        )
        decisions = DecisionResult.model_validate(
            self._take_agent_result(workflow, agents, DecisionAgent.name)
        )
        topics = TopicResult.model_validate(
            self._take_agent_result(workflow, agents, TopicAgent.name)
        )
        if agents:
            raise ValueError("Invalid workflow agent list")

        meeting = await self._get_meeting(
            workflow
        )

        total_llm_calls = sum([
            summary.llm_calls,
            actions.llm_calls,
            decisions.llm_calls,
            topics.llm_calls
        ])

        statistics = ReportStatistics(
            transcript_count=workflow.transcript_count,
            chunk_count=workflow.chunk_count,
            completed_agents=workflow.completed_agents,
            llm_calls=total_llm_calls,
            analysis_duration_ms=workflow.total_duration_ms
        )

        return MeetingReport(
            workflow_id=workflow.workflow_id,
            output_language=workflow.output_language,
            generated_at=utc_now(),
            meeting=meeting,
            summary=SummaryOutput(
                summary=summary.summary,
                transcript_ids=summary.transcript_ids
            ),
            action_items=actions.action_items,
            decisions=decisions.decisions,
            topics=topics.topics,
            statistics=statistics
        )
