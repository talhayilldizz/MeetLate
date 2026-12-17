import logging
import time
from src.agents.agent_config import AgentConfig
from src.agents.report_agent import ReportAgent
from src.orchestrator.agent_orchestrator import (
    AgentOrchestrator
)
from src.reports.report_persistence import (
    ReportPersistence
)
from src.tools.tool_registry import ToolRegistry
from src.tools.registry_factory import (
    create_tool_registry
)
from src.schemas.report_workflow_schema import (
    SavedReportFile,
    ReportWorkflowResult
)


logger = logging.getLogger(__name__)


class ReportWorkflow:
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
        self.orchestrator = AgentOrchestrator(
            registry=self.registry,
            config=config
        )
        self.report_agent = ReportAgent(
            registry=self.registry
        )
        self.persistence = ReportPersistence(
            registry=self.registry
        )

    @staticmethod
    def _elapsed_ms(started: float) -> float:
        return round(
            (time.perf_counter() - started) * 1000,
            2
        )

    async def run(
        self,
        session_id: int,
        output_language: str | None = None
    ) -> ReportWorkflowResult:
        if session_id <= 0:
            raise ValueError(
                "Invalid session ID"
            )

        workflow_started = time.perf_counter()
        logger.info(
            "Report workflow started | Session: %s",
            session_id
        )

        workflow = await self.orchestrator.run(
            session_id=session_id,
            output_language=output_language
        )

        if workflow.status != "completed":
            raise RuntimeError(
                f"Analysis workflow did not complete: "
                f"{workflow.workflow_id} "
                f"({workflow.status})"
            )

        logger.info(
            "Analysis completed | Workflow: %s",
            workflow.workflow_id
        )

        generation_started = time.perf_counter()
        report = await self.report_agent.generate(
            workflow=workflow
        )
        report_generation_ms = self._elapsed_ms(
            generation_started
        )
        logger.info(
            "Report generated | Duration: %.2f ms",
            report_generation_ms
        )

        persistence_started = time.perf_counter()
        saved_reports = await self.persistence.save(
            report=report
        )

        persistence_duration_ms = self._elapsed_ms(
            persistence_started
        )

        files = [
            SavedReportFile.model_validate(item)
            for item in saved_reports
        ]

        if (
            len(files) != 2
            or {file.format for file in files} != {"json", "md"}
        ):
            raise RuntimeError(
                "Expected JSON and Markdown report files"
            )

        for file in files:
            if file.session_id != session_id:
                raise RuntimeError(
                    "Saved report session mismatch"
                )

            if file.workflow_id != workflow.workflow_id:
                raise RuntimeError(
                    "Saved report workflow mismatch"
                )

        total_duration_ms = self._elapsed_ms(
            workflow_started
        )

        logger.info(
            "Report workflow completed | "
            "Workflow: %s | Duration: %.2f ms",
            workflow.workflow_id,
            total_duration_ms
        )

        return ReportWorkflowResult(
            session_id=session_id,
            workflow_id=workflow.workflow_id,
            status="completed",
            output_language=workflow.output_language,
            report=report,
            files=files,
            analysis_duration_ms=(
                workflow.total_duration_ms
            ),
            report_generation_ms=report_generation_ms,
            persistence_duration_ms=persistence_duration_ms,
            total_duration_ms=total_duration_ms
        )