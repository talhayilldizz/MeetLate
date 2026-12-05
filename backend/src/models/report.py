from sqlalchemy import (
    Column,
    Integer,
    Text,
    ForeignKey,
    CheckConstraint
)

from src.database.base import Base, utc_now


class Report(Base):
    __tablename__ = "reports"
    id = Column(Integer, primary_key=True, autoincrement=True)
    session_id = Column(
        Integer,
        ForeignKey("sessions.id", ondelete="CASCADE"),
        nullable=False,
        index=True
    )
    title = Column(Text, nullable=False)
    format = Column(Text, nullable=False)
    file_path = Column(Text, nullable=True)
    status = Column(Text, nullable=False, default="pending")
    created_at = Column(Text, nullable=False, default=utc_now)
    __table_args__ = (
        CheckConstraint(
            "format IN ('pdf', 'docx', 'txt', 'json', 'md')",
            name="ck_report_format"
        ),
        CheckConstraint(
            "status IN ('pending', 'processing', 'completed', 'failed')",
            name="ck_report_status"
        ),
        CheckConstraint(
            "status != 'completed' OR file_path IS NOT NULL",
            name="ck_report_completed_path"
        ),
    )