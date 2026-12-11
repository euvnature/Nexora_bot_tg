from aiogram import Router

from .admin import router as admin_router
from .user import router as user_router

routers = Router()
routers.include_router(user_router)
routers.include_router(admin_router)
