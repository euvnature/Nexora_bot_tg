from aiogram import Router

from .sections import router as sections_router
from .start import router as start_router

router = Router()
router.include_router(start_router)
router.include_router(sections_router)
