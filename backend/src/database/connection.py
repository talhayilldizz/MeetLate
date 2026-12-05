from sqlalchemy import event
from sqlalchemy.ext.asyncio import (
    AsyncSession,
    async_sessionmaker,
    create_async_engine
)
from src.core.config import (
    DATABASE_URL,
    create_directories
)

create_directories()

engine = create_async_engine(
    DATABASE_URL,
    echo=False
)

@event.listens_for(engine.sync_engine, "connect")
def configure_sqlite(
    dbapi_connection, 
    connection_record
):
    cursor = dbapi_connection.cursor()
    cursor.execute("PRAGMA foreign_keys=ON")
    cursor.execute("PRAGMA busy_timeout=5000")
    cursor.close()


AsyncSessionLocal = async_sessionmaker(
    bind=engine,
    class_=AsyncSession,
    expire_on_commit=False
)

async def get_db():
    async with AsyncSessionLocal() as session:
        yield session
