from sqlalchemy import (
    Column,
    Integer,
    Text,
    ForeignKey,
    CheckConstraint,
    Index
)

from src.database.base import Base, utc_now


class AgentRun(Base):
    __tablename__ = "agent_runs"
    id = Column(Integer, primary_key=True, autoincrement=True)
    session_id = Column(
        Integer,
        ForeignKey("sessions.id", ondelete="CASCADE"),
        nullable=False
    )
    workflow_id = Column(Text, nullable=False)
    agent_name = Column(Text, nullable=False)
    status = Column(Text, nullable=False, default="pending")
    result_json = Column(Text, nullable=True)
    error_message = Column(Text, nullable=True)
    started_at = Column(Text, nullable=False, default=utc_now)
    ended_at = Column(Text, nullable=True)
    __table_args__ = (
        CheckConstraint(
            "status IN ('pending', 'running', 'completed', 'failed', 'cancelled')",
            name="ck_agent_run_status"
        ),
        Index(
            "ix_agent_runs_session_workflow",
            "session_id",
            "workflow_id"
        ),
    )