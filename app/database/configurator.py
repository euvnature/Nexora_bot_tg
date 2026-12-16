from pathlib import Path

from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.paths import adminsDB, usersDB

PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
SQLITE_BUSY_TIMEOUT_SECONDS = 30


def _resolve_sqlite_url(db_path: str) -> str:
    path = Path(db_path)
    if not path.is_absolute():
        path = PROJECT_ROOT / path
    path.parent.mkdir(parents=True, exist_ok=True)
    return f"sqlite+aiosqlite:///{path}"


def _create_sqlite_engine(db_path: str):
    return create_async_engine(
        _resolve_sqlite_url(db_path),
        echo=False,
        pool_pre_ping=True,
        connect_args={"timeout": SQLITE_BUSY_TIMEOUT_SECONDS},
    )


async def enable_sqlite_wal(engine) -> None:
    """Enable WAL once per database; SQLite stores the journal mode in the file."""
    async with engine.connect() as connection:
        result = await connection.exec_driver_sql("PRAGMA journal_mode=WAL")
        result.scalar_one()
        await connection.commit()


engine_users = _create_sqlite_engine(usersDB)
engine_admins = _create_sqlite_engine(adminsDB)

SessionUsers = async_sessionmaker(
    bind=engine_users,
    class_=AsyncSession,
    expire_on_commit=False,
)
SessionAdmins = async_sessionmaker(
    bind=engine_admins,
    class_=AsyncSession,
    expire_on_commit=False,
)
