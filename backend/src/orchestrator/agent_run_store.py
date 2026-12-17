import json
from typing import Any
from src.database.base import utc_now
from src.database.connection import AsyncSessionLocal
from src.models.agent_run import AgentRun


class AgentRunStore:
    @staticmethod
    async def start(
        session_id: int,
        workflow_id: str,
        agent_name: str
    ) -> int:

        async with AsyncSessionLocal() as db:
            agent_run = AgentRun(
                session_id=session_id,
                workflow_id=workflow_id,
                agent_name=agent_name,
                status="running",
                started_at=utc_now()
            )
            db.add(agent_run)
            await db.flush()
            run_id = agent_run.id
            await db.commit()
            return run_id

    @staticmethod
    async def _finish(
        run_id: int,
        status: str,
        result: dict[str, Any] | None = None,
        error_message: str | None = None
    ) -> None:

        async with AsyncSessionLocal() as db:
            agent_run = await db.get(
                AgentRun,
                run_id
            )

            if agent_run is None:
                raise ValueError(
                    f"Agent run not found: {run_id}"
                )

            if agent_run.status != "running":
                raise ValueError(
                    "Agent run is not running"
                )

            agent_run.status = status
            agent_run.ended_at = utc_now()
            agent_run.error_message = error_message
            agent_run.result_json = (
                json.dumps(
                    result,
                    ensure_ascii=False,
                    allow_nan=False
                )
                if result is not None
                else None
            )
            await db.commit()

    @classmethod
    async def complete(
        cls,
        run_id: int,
        result: dict[str, Any]
    ) -> None:
        await cls._finish(
            run_id=run_id,
            status="completed",
            result=result
        )

    @classmethod
    async def fail(
        cls,
        run_id: int,
        error_message: str
    ) -> None:
        await cls._finish(
            run_id=run_id,
            status="failed",
            error_message=error_message
        )

    @classmethod
    async def cancel(
        cls,
        run_id: int
    ) -> None:

        await cls._finish(
            run_id=run_id,
            status="cancelled",
            error_message="Agent execution cancelled"
        )