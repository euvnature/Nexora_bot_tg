from typing import List, Optional

from sqlalchemy import delete, select
from sqlalchemy.exc import IntegrityError

from .configurator import SessionAdmins
from .models import Admin


class AdminsControl:
    """Controller for managing bot administrators using async SQLAlchemy ORM."""

    async def is_admin(self, admin_id: int) -> bool:
        """Check if a user ID belongs to an admin."""
        async with SessionAdmins() as session:
            stmt = select(Admin.id).where(Admin.user_id == admin_id).limit(1)
            result = await session.execute(stmt)
            return result.scalar_one_or_none() is not None

    async def get_admins(self, status: Optional[str] = None) -> List[int]:
        """Get a list of admin user IDs, optionally filtered by status."""
        async with SessionAdmins() as session:
            stmt = select(Admin.user_id)
            if status is not None:
                stmt = stmt.where(Admin.status == status)
            result = await session.execute(stmt)
            return [row[0] for row in result.all()]

    async def add_admin(self, admin_id: int, status: str = "external") -> bool:
        """Add a new admin safely without race conditions."""
        async with SessionAdmins() as session:
            existing = await session.execute(
                select(Admin.id).where(Admin.user_id == admin_id).limit(1)
            )
            if existing.scalar_one_or_none() is not None:
                return False

            new_admin = Admin(user_id=admin_id, status=status)
            session.add(new_admin)
            try:
                await session.commit()
                return True
            except IntegrityError:
                await session.rollback()
                return False

    async def del_admin(self, admin_id: int) -> bool:
        """Delete an admin by user ID."""
        async with SessionAdmins() as session:
            stmt = delete(Admin).where(Admin.user_id == admin_id)
            result = await session.execute(stmt)
            await session.commit()
            return bool(result.rowcount and result.rowcount > 0)