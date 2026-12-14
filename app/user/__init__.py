from aiogram import Router

from .ai import router as ai_router
from .news import router as news_router
from .sections import router as sections_router
from .start import router as start_router

router = Router()
router.include_router(start_router)
router.include_router(sections_router)
router.include_router(ai_router)
router.include_router(news_router)
