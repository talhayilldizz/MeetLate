from sqlalchemy import (
    Column,
    String,
    Text,
    BigInteger,
    DateTime,
    CheckConstraint
)
from src.database.base import Base


class ModelDownload(Base):
    __tablename__ = "model_downloads"
    id = Column(
        String(36),
        primary_key=True
    )
    model_id = Column(
        String(100),
        nullable=False,
        index=True
    )
    model_name = Column(
        String(100),
        nullable=False
    )
    provider = Column(
        String(30),
        nullable=False
    )
    status = Column(
        String(20),
        nullable=False,
        default="pending"
    )
    downloaded_bytes = Column(
        BigInteger,
        nullable=False,
        default=0
    )
    total_bytes = Column(
        BigInteger,
        nullable=True
    )
    started_at = Column(
        DateTime,
        nullable=False,
        index=True
    )
    completed_at = Column(
        DateTime,
        nullable=True
    )
    error = Column(
        Text,
        nullable=True
    )
    __table_args__ = (
        CheckConstraint(
            "status IN ("
            "'pending', "
            "'downloading', "
            "'cancelling', "
            "'cancelled', "
            "'completed', "
            "'failed', "
            "'interrupted'"
            ")",
            name="ck_model_downloads_status"
        ),
        CheckConstraint(
            "provider IN ('ollama', 'faster-whisper', 'piper')",
            name="ck_model_downloads_provider"
        ),
        CheckConstraint(
            "downloaded_bytes >= 0",
            name="ck_model_downloads_downloaded_bytes"
        ),
        CheckConstraint(
            "total_bytes IS NULL OR total_bytes >= 0",
            name="ck_model_downloads_total_bytes"
        ),
    )