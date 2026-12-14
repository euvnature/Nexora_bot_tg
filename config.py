import os
from pathlib import Path

from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent

load_dotenv(BASE_DIR / ".env")

TOKEN = os.getenv("BOT_TOKEN", "").strip()

if not TOKEN:
    raise RuntimeError(
        "BOT_TOKEN is not set. Check your .env file."
    )


def _env_int(name: str, default: int) -> int:
    """Read an integer environment variable with a safe fallback."""
    raw = os.getenv(name, "").strip()
    if not raw:
        return default
    try:
        return int(raw)
    except ValueError:
        return default


def _env_list(name: str, default: tuple[str, ...]) -> tuple[str, ...]:
    """Read a comma-separated environment variable with a safe fallback."""
    raw = os.getenv(name, "").strip()
    if not raw:
        return default
    values = tuple(item.strip() for item in raw.split(",") if item.strip())
    return values or default


# NEXORA AI (OpenAI-compatible API).
AI_API_KEY = os.getenv("AI_API_KEY", "").strip()
AI_BASE_URL = os.getenv("AI_BASE_URL", "https://api.openai.com/v1").strip().rstrip("/")
AI_MODEL = os.getenv("AI_MODEL", "gpt-4o-mini").strip()
AI_TIMEOUT = _env_int("AI_TIMEOUT", 60)
AI_MAX_TOKENS = _env_int("AI_MAX_TOKENS", 800)

_DEFAULT_AI_SYSTEM_PROMPT = (
    "Ти — NEXORA AI, україномовний помічник з криптовалютного ринку. "
    "Відповідай стисло, структуровано та практично. "
    "Пояснюй терміни простою мовою, якщо це доречно. "
    "Не вигадуй актуальні ціни, новини чи статистику: якщо даних немає, "
    "чесно скажи про це та запропонуй, як їх перевірити. "
    "Не гарантуй прибуток і завжди нагадуй про ризики. "
    "Твої відповіді не є фінансовою порадою."
)
AI_SYSTEM_PROMPT = (
    os.getenv("AI_SYSTEM_PROMPT", "").strip() or _DEFAULT_AI_SYSTEM_PROMPT
)

# Economic News (RSS feeds).
ECON_NEWS_RSS_URLS = _env_list(
    "ECON_NEWS_RSS_URLS",
    (
        "https://www.investing.com/rss/news_14.rss",
        "https://www.cnbc.com/id/20910258/device/rss/rss.html",
    ),
)
ECON_NEWS_CACHE_TTL = _env_int("ECON_NEWS_CACHE_TTL", 300)
ECON_NEWS_LIMIT = _env_int("ECON_NEWS_LIMIT", 7)
