from datetime import datetime, timezone
from sqlalchemy import Column, DateTime, Integer, String
from sqlalchemy.orm import declarative_base

BaseUsers = declarative_base()
BaseAdmins = declarative_base()


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


class User(BaseUsers):
    """ORM model for bot users table."""
    __tablename__ = "users"

    id = Column(Integer, primary_key=True, autoincrement=True)
    user_id = Column(Integer, unique=True, nullable=False)
    username = Column(String(255))
    first_name = Column(String(255))
    last_name = Column(String(255))
    reg_date = Column(DateTime(timezone=True), default=_utc_now)
    lang_code = Column(String(16))


class Admin(BaseAdmins):
    """ORM model for bot admins table."""
    __tablename__ = "admins"

    id = Column(Integer, primary_key=True, autoincrement=True)
    user_id = Column(Integer, unique=True, nullable=False)
    status = Column(String(50))