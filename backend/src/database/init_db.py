from sqlalchemy.dialects.sqlite import insert

from src.core.config import DEFAULT_TRANSLATION_MODEL
from src.database.connection import AsyncSessionLocal
from src.models.settings import Settings


async def init_db():
    await initialize_settings()


async def initialize_settings():

    async with AsyncSessionLocal() as session:

        statement = (
            insert(Settings)
            .values(id=1)
            # Upgrade only the old translation default, preserving user settings.
            .on_conflict_do_update(
                index_elements=["id"],
                set_={"llm_model": DEFAULT_TRANSLATION_MODEL},
                where=Settings.llm_model == "qwen3:8b"
            )
        )

        await session.execute(statement)
        await session.commit()
