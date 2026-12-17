import asyncio
import logging
import time
import uuid

from typing import Awaitable, Callable

from pydantic import BaseModel
from sqlalchemy import select

from src.database.connection import AsyncSessionLocal
from src.models.session import MeetingSession

from src.agents.agent_config import AgentConfig
from src.agents.summary_agent import SummaryAgent
from src.agents.action_agent import ActionAgent
from src.agents.decision_agent import DecisionAgent
from src.agents.topic_agent import TopicAgent

from src.tools.registry_factory import create_tool_registry
from src.tools.tool_registry import ToolRegistry

from src.orchestrator.context import (
    MeetingContext,
    TranscriptContextBuilder
)

from src.orchestrator.agent_run_store import AgentRunStore

from src.schemas.workflow_schema import (
    AgentExecutionResult,
    WorkflowResult
)


logger = logging.getLogger(__name__)
_workflow_lock = asyncio.Lock()


AgentRunner = Callable[
    [],
    Awaitable[BaseModel]
]


class AgentOrchestrator:
    def __init__(
        self,
        registry: ToolRegistry | None = None,
        config: AgentConfig | None = None
    ):
        self.registry = (
            registry
            if registry is not None
            else create_tool_registry()
        )

        self.config = config or AgentConfig(
            temperature=0.0
        )

        self.context_builder = TranscriptContextBuilder(
            registry=self.registry
        )

        self.store = AgentRunStore()

        self.summary_agent = SummaryAgent(
            registry=self.registry,
            config=self.config
        )

        self.action_agent = ActionAgent(
            registry=self.registry,
            config=self.config
        )

        self.decision_agent = DecisionAgent(
            registry=self.registry,
            config=self.config
        )

        self.topic_agent = TopicAgent(
            registry=self.registry,
            config=self.config
        )

    @staticmethod
    async def _ensure_no_active_meeting() -> None:
        async with AsyncSessionLocal() as db:
            active_session = await db.scalar(
                select(MeetingSession.id)
                .where(
                    MeetingSession.status == "active"
                )
                .limit(1)
            )

        if active_session is not None:
            raise RuntimeError(
                "Cannot run analysis during an active meeting"
            )

    async def _execute_agent(
        self,
        agent_name: str,
        runner: AgentRunner,
        context: MeetingContext
    ) -> AgentExecutionResult:
        run_id = await self.store.start(
            session_id=context.session_id,
            workflow_id=context.workflow_id,
            agent_name=agent_name
        )

        started = time.perf_counter()

        logger.info(
            "Agent started: %s | Workflow: %s",
            agent_name,
            context.workflow_id
        )

        try:
            result = await runner()

            result_data = result.model_dump(
                mode="json"
            )

        except asyncio.CancelledError:
            await self.store.cancel(run_id)

            raise

        except Exception as error:
            error_message = (
                f"{type(error).__name__}: "
                "Agent execution failed"
            )
            await self.store.fail(
                run_id=run_id,
                error_message=error_message
            )
            duration_ms = round(
                (time.perf_counter() - started) * 1000,
                2
            )
            logger.error(
                "Agent failed: %s | Error: %s",
                agent_name,
                error_message
            )

            return AgentExecutionResult(
                run_id=run_id,
                agent_name=agent_name,
                status="failed",
                error_message=error_message,
                duration_ms=duration_ms
            )

        await self.store.complete(
            run_id=run_id,
            result=result_data
        )

        duration_ms = round(
            (time.perf_counter() - started) * 1000,
            2
        )

        logger.info(
            "Agent completed: %s | Duration: %.2f ms",
            agent_name,
            duration_ms
        )

        return AgentExecutionResult(
            run_id=run_id,
            agent_name=agent_name,
            status="completed",
            result=result_data,
            duration_ms=duration_ms
        )

    async def run(
        self,
        session_id: int,
        output_language: str | None = None
    ) -> WorkflowResult:

        if session_id <= 0:
            raise ValueError("Invalid session ID")

        async with _workflow_lock:
            await self._ensure_no_active_meeting()
            return await self._run_workflow(
                session_id=session_id,
                output_language=output_language
            )

    async def _run_workflow(
        self,
        session_id: int,
        output_language: str | None
    ) -> WorkflowResult:
        workflow_started = time.perf_counter()
        workflow_id = str(uuid.uuid4())

        context = await self.context_builder.build(
            session_id=session_id,
            workflow_id=workflow_id
        )

        if output_language is None:
            output_language = context.meeting[
                "source_language"
            ]

        if not output_language.strip():
            raise ValueError(
                "Output language is required"
            )

        agents: list[tuple[str, AgentRunner]] = [
            (
                self.summary_agent.name,

                lambda: self.summary_agent.summarize(
                    context=context,
                    output_language=output_language
                )
            ),
            (
                self.action_agent.name,

                lambda: self.action_agent.extract_actions(
                    context=context,
                    output_language=output_language
                )
            ),
            (
                self.decision_agent.name,

                lambda: self.decision_agent.extract_decisions(
                    context=context,
                    output_language=output_language
                )
            ),
            (
                self.topic_agent.name,

                lambda: self.topic_agent.extract_topics(
                    context=context,
                    output_language=output_language
                )
            )
        ]

        results: list[AgentExecutionResult] = []

        for agent_name, runner in agents:
            await self._ensure_no_active_meeting()

            execution = await self._execute_agent(
                agent_name=agent_name,
                runner=runner,
                context=context
            )
            results.append(execution)

        completed_agents = sum(
            result.status == "completed"
            for result in results
        )

        failed_agents = sum(
            result.status == "failed"
            for result in results
        )

        if completed_agents == len(agents):
            workflow_status = "completed"

        elif completed_agents == 0:
            workflow_status = "failed"

        else:
            workflow_status = "partial"

        total_duration_ms = round(
            (
                time.perf_counter()
                - workflow_started
            ) * 1000,
            2
        )

        return WorkflowResult(
            workflow_id=workflow_id,
            session_id=session_id,
            status=workflow_status,
            output_language=output_language,
            transcript_count=context.transcript_count,
            chunk_count=context.chunk_count,
            total_agents=len(agents),
            completed_agents=completed_agents,
            failed_agents=failed_agents,
            total_duration_ms=total_duration_ms,
            agents=results
        )