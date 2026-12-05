from sqlalchemy import (
    Column,
    Integer,
    Text,
    ForeignKey,
    CheckConstraint,
    Index
)

from src.database.base import Base, utc_now


class Transcript(Base):
    __tablename__ = "transcripts"
    id = Column(Integer, primary_key=True, autoincrement=True)
    session_id = Column(
        Integer,
        ForeignKey("sessions.id", ondelete="CASCADE"),
        nullable=False
    )
    direction = Column(Text, nullable=False)
    speaker_label = Column(Text, nullable=True)
    original_text = Column(Text, nullable=False)
    translated_text = Column(Text, nullable=True)
    start_ms = Column(Integer, nullable=False)
    end_ms = Column(Integer, nullable=False)
    created_at = Column(Text, nullable=False, default=utc_now)
    __table_args__ = (
        CheckConstraint(
            "direction IN ('incoming', 'outgoing')",
            name="ck_transcript_direction"
        ),
        CheckConstraint(
            "start_ms >= 0 AND end_ms >= start_ms",
            name="ck_transcript_time"
        ),
        Index(
            "ix_transcripts_session_time",
            "session_id",
            "start_ms"
        ),
    )