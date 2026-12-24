from datetime import datetime, timezone
from sqlalchemy import select, update
from src.database.connection import AsyncSessionLocal
from src.models.model_download import ModelDownload


class DownloadHistory:
    @staticmethod
    def now():
        return datetime.now(timezone.utc).replace(
            tzinfo=None
        )

    @staticmethod
    def parse_datetime(value):
        if value is None:
            return None
        date = datetime.fromisoformat(value)
        if date.tzinfo is not None:
            date = date.astimezone(timezone.utc)
        return date.replace(tzinfo=None)

    @staticmethod
    def serialize_datetime(value):
        if value is None:
            return None
        return value.replace(
            tzinfo=timezone.utc
        ).isoformat()

    @classmethod
    def serialize(cls, record):
        return {
            "id": record.id,
            "model_id": record.model_id,
            "model_name": record.model_name,
            "provider": record.provider,
            "status": record.status,
            "message": record.status.replace("_", " ").capitalize(),
            "progress": (
                100.0
                if record.status == "completed"
                else None
            ),
            "downloaded_bytes": record.downloaded_bytes,
            "total_bytes": record.total_bytes,
            "started_at": cls.serialize_datetime(
                record.started_at
            ),
            "completed_at": cls.serialize_datetime(
                record.completed_at
            ),
            "error": record.error
        }

    @classmethod
    async def create(cls, download: dict):
        async with AsyncSessionLocal() as db:
            record = ModelDownload(
                id=download["id"],
                model_id=download["model_id"],
                model_name=download["model_name"],
                provider=download["provider"],
                status=download["status"],
                downloaded_bytes=(
                    download["downloaded_bytes"] or 0
                ),
                total_bytes=download["total_bytes"],
                started_at=cls.parse_datetime(
                    download["started_at"]
                ),
                completed_at=None,
                error=None
            )

            db.add(record)
            await db.commit()

    @classmethod
    async def update(cls, download: dict):
        async with AsyncSessionLocal() as db:
            statement = (
                update(ModelDownload)
                .where(ModelDownload.id == download["id"])
                .values(
                    status=download["status"],
                    downloaded_bytes=(
                        download["downloaded_bytes"] or 0
                    ),
                    total_bytes=download["total_bytes"],
                    completed_at=cls.parse_datetime(
                        download["completed_at"]
                    ),
                    error=download["error"]
                )
            )

            result = await db.execute(statement)
            if result.rowcount != 1:
                raise RuntimeError(
                    "Download history record not found"
                )

            await db.commit()

    @classmethod
    async def get_all(
        cls,
        limit: int = 100
    ) -> list[dict]:
        async with AsyncSessionLocal() as db:
            statement = (
                select(ModelDownload)
                .order_by(ModelDownload.started_at.desc())
                .limit(limit)
            )

            result = await db.execute(statement)
            return [
                cls.serialize(record)
                for record in result.scalars().all()
            ]

    @classmethod
    async def get_by_id(
        cls,
        download_id: str
    ) -> dict | None:
        async with AsyncSessionLocal() as db:
            record = await db.get(
                ModelDownload,
                download_id
            )
            if record is None:
                return None

            return cls.serialize(record)

    @classmethod
    async def recover_interrupted(cls):
        async with AsyncSessionLocal() as db:
            statement = (
                update(ModelDownload)
                .where(
                    ModelDownload.status.in_([
                        "pending",
                        "downloading",
                        "cancelling"
                    ])
                )
                .values(
                    status="interrupted",
                    completed_at=cls.now(),
                    error="Application stopped during download"
                )
            )

            result = await db.execute(statement)
            await db.commit()
            return result.rowcount