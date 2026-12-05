from sqlalchemy.dialects.sqlite import insert

from src.database.connection import AsyncSessionLocal
from src.models.settings import Settings


async def init_db():
    await initialize_settings()


async def initialize_settings():

    async with AsyncSessionLocal() as session:

        statement = (
            insert(Settings)
            .values(id=1)
            .on_conflict_do_nothing(
                index_elements=["id"]
            )
        )

        await session.execute(statement)
        await session.commit()