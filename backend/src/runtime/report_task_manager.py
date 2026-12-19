import asyncio
import logging
from src.database.connection import AsyncSessionLocal
from src.models.settings import Settings
from src.orchestrator.report_workflow import ReportWorkflow
from src.reports.report_store import ReportStore
from src.runtime.model_lifecycle import (
    has_active_meeting,
    report_model_slot,
    translation_configuration
)
from src.runtime.model_manager import model_manager
from src.runtime.task_cleanup import finish_before_cancel

logger = logging.getLogger(__name__)


class ReportTaskManager:
    def __init__(self):
        self._tasks: dict[int, asyncio.Task] = {}
        self._execution_lock = asyncio.Lock()
        self._closing = False

    @property
    def is_busy(self) -> bool:
        return any(
            not task.done()
            for task in self._tasks.values()
        )

    def startup(self) -> None:
        self._closing = False

    @staticmethod
    async def _has_active_meeting() -> bool:
        async with AsyncSessionLocal() as db:
            return await has_active_meeting(db)

    async def _run_report(
        self,
        session_id: int,
        manual: bool = False
    ) -> None:
        mode = "Manual" if manual else "Automatic"

        try:
            async with (
                self._execution_lock,
                report_model_slot(self._has_active_meeting)
            ):
                async with AsyncSessionLocal() as db:
                    blocker = await ReportStore.get_generation_blocker(
                        db, session_id, manual=manual
                    )
                    if blocker is None:
                        settings = await db.get(Settings, 1)
                        if settings is None:
                            raise RuntimeError("Settings not found")
                        configuration = translation_configuration(settings)

                if blocker is not None:
                    logger.info(
                        "%s report skipped | Session: %s | Reason: %s",
                        mode,
                        session_id,
                        blocker.value
                    )

                    return

                logger.info(
                    "%s report started | Session: %s",
                    mode,
                    session_id
                )

                workflow = ReportWorkflow()
                await model_manager.begin_report(
                    workflow.orchestrator.config.model
                )
                try:
                    result = await workflow.run(session_id=session_id)
                finally:
                    await finish_before_cancel(model_manager.end_report())
                    if not self._closing:
                        await model_manager.prepare(**configuration, force=True)

                logger.info(
                    "%s report completed | "
                    "Session: %s | Workflow: %s | "
                    "Duration: %.2f ms",
                    mode,
                    session_id,
                    result.workflow_id,
                    result.total_duration_ms
                )

        except asyncio.CancelledError:
            logger.info(
                "%s report cancelled | Session: %s",
                mode,
                session_id
            )

            raise

        except Exception as error:
            logger.error(
                "%s report failed | "
                "Session: %s | Error: %s",
                mode,
                session_id,
                type(error).__name__
            )



    def _on_task_done(
        self,
        session_id: int,
        task: asyncio.Task
    ) -> None:
        if self._tasks.get(session_id) is task:
            self._tasks.pop(
                session_id,
                None
            )

        if not task.cancelled():
            error = task.exception()
            if error is not None:
                logger.error(
                    "Unexpected report task error | Session: %s",
                    session_id
                )

    def schedule(
        self,
        session_id: int,
        manual: bool = False
    ) -> bool:

        if session_id <= 0:

            raise ValueError(
                "Invalid session ID"
            )

        if self._closing:
            return False

        existing_task = self._tasks.get(
            session_id
        )

        if (
            existing_task is not None
            and not existing_task.done()
        ):

            return False

        task = asyncio.create_task(
            self._run_report(
                session_id=session_id,
                manual=manual
            ),
            name=f"report-session-{session_id}"
        )

        self._tasks[session_id] = task

        task.add_done_callback(
            lambda finished_task: self._on_task_done(
                session_id,
                finished_task
            )
        )

        logger.info(
            "Report task scheduled | "
            "Session: %s | Manual: %s",
            session_id,
            manual
        )

        return True



    async def shutdown(self) -> None:
        self._closing = True
        tasks = list(
            self._tasks.values()
        )
        if not tasks:
            return

        for task in tasks:

            if not task.done():
                task.cancel()

        await asyncio.gather(
            *tasks,
            return_exceptions=True
        )

        self._tasks.clear()

    def get_pending_session_ids(self) -> list[int]:
        return sorted(
            session_id
            for session_id, task in self._tasks.items()
            if not task.done()
        )


report_task_manager = ReportTaskManager()
