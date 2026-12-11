from datetime import datetime, timedelta, timezone
from typing import List, Optional, Tuple

from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError

from .configurator import SessionUsers
from .models import User


class UsersControl:
    """Controller for managing bot users using async SQLAlchemy ORM."""

    async def is_exists(self, user_id: int) -> bool:
        """Check if a user exists in the database."""
        async with SessionUsers() as session:
            stmt = select(User.id).where(User.user_id == user_id).limit(1)
            result = await session.execute(stmt)
            return result.scalar_one_or_none() is not None

    async def add_user(
        self,
        user_id: int,
        username: Optional[str],
        f_name: Optional[str],
        l_name: Optional[str],
        lang_code: Optional[str],
    ) -> bool:
        """Add a new user safely without race conditions.

        Returns:
            bool: True if added, False if already exists.
        """
        now_utc = datetime.now(timezone.utc)

        async with SessionUsers() as session:
            existing = await session.execute(
                select(User.id).where(User.user_id == user_id).limit(1)
            )
            if existing.scalar_one_or_none() is not None:
                return False

            new_user = User(
                user_id=user_id,
                username=username,
                first_name=f_name,
                last_name=l_name,
                reg_date=now_utc,
                lang_code=lang_code,
            )
            session.add(new_user)
            try:
                await session.commit()
                return True
            except IntegrityError:
                await session.rollback()
                return False

    async def get_user_for_stat(self, user_id: int) -> Optional[Tuple]:
        """Get full information about a specific user."""
        async with SessionUsers() as session:
            stmt = select(User).where(User.user_id == user_id).limit(1)
            result = await session.execute(stmt)
            user = result.scalar_one_or_none()
            if not user:
                return None

            reg_date_str = (
                user.reg_date.strftime("%d-%m-%Y %H:%M") if user.reg_date else ""
            )
            return (
                user.user_id,
                user.username,
                user.first_name,
                user.last_name,
                reg_date_str,
                user.lang_code,
            )

    async def get_users_for_stat(self) -> Tuple[int, List[Tuple], int, int]:
        """Get aggregated statistics about users."""
        now_utc = datetime.now(timezone.utc)
        week_ago = now_utc - timedelta(days=7)
        month_ago = now_utc - timedelta(days=30)

        async with SessionUsers() as session:
            total_count = (
                await session.execute(select(func.count(User.id)))
            ).scalar_one()

            last_week_count = (
                await session.execute(
                    select(func.count(User.id)).where(User.reg_date >= week_ago)
                )
            ).scalar_one()

            last_month_count = (
                await session.execute(
                    select(func.count(User.id)).where(User.reg_date >= month_ago)
                )
            ).scalar_one()

            rows = (
                await session.execute(
                    select(User.user_id, User.first_name, User.reg_date)
                )
            ).all()

            all_users = [
                (
                    u.user_id,
                    u.first_name,
                    u.reg_date.strftime("%d-%m-%Y %H:%M") if u.reg_date else "",
                )
                for u in rows
            ]

            return total_count, all_users, last_week_count, last_month_count