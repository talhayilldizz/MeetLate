from sqlalchemy import Column, Integer, Text, CheckConstraint

from src.database.base import Base, utc_now


class MeetingSession(Base):
    __tablename__ = "sessions"
    id = Column(Integer, primary_key=True, autoincrement=True)
    title = Column(Text, nullable=False, default="Yeni Toplantı")
    source_language = Column(Text, nullable=False)
    target_language = Column(Text, nullable=False)
    started_at = Column(Text, nullable=False, default=utc_now)
    ended_at = Column(Text, nullable=True)
    status = Column(Text, nullable=False, default="active")
    save_transcript = Column(Integer, nullable=False, default=0)
    generate_report = Column(Integer, nullable=False, default=0)
    __table_args__ = (
        CheckConstraint(
            "status IN ('active', 'completed', 'failed', 'cancelled')",
            name="ck_session_status"
        ),
        CheckConstraint(
            "save_transcript IN (0, 1)",
            name="ck_session_save_transcript"
        ),
        CheckConstraint(
            "generate_report IN (0, 1)",
            name="ck_session_generate_report"
        ),
        CheckConstraint(
            "source_language != target_language",
            name="ck_session_languages"
        ),
    )