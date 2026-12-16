"""NEXORA application package.

Routers are assembled lazily by :func:`create_root_router` so importing a
service does not import Telegram handlers or open database engines.
"""


def create_root_router():
    from aiogram import Router

    from .admin import router as admin_router
    from .user import router as user_router

    router = Router()
    router.include_router(user_router)
    router.include_router(admin_router)
    return router
