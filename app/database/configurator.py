from pathlib import Path

from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.paths import adminsDB, usersDB

PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent


def _resolve_sqlite_url(db_path: str) -> str:
    path = Path(db_path)
    if not path.is_absolute():
        path = PROJECT_ROOT / path
    return f"sqlite+aiosqlite:///{path}"


engine_users = create_async_engine(
    _resolve_sqlite_url(usersDB),
    echo=False,
)
engine_admins = create_async_engine(
    _resolve_sqlite_url(adminsDB),
    echo=False,
)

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