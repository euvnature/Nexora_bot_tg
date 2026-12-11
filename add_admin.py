import asyncio

from app.database import AdminsControl
from app.database.configurator import engine_admins


async def main() -> None:
    raw_id = input("Enter new admin id: ").strip()
    if not raw_id.isdigit():
        print("Invalid admin id: must be an integer.")
        return

    new_admin = int(raw_id)
    admins = AdminsControl()

    try:
        added = await admins.add_admin(new_admin, "include")
        if added:
            print(f"Admin {new_admin} added.")
        else:
            print(f"Admin {new_admin} already exists or could not be added.")
    finally:
        await engine_admins.dispose()


if __name__ == "__main__":
    asyncio.run(main())