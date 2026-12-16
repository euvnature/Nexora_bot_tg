import os
from pathlib import Path

from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent

load_dotenv(BASE_DIR / ".env")

TOKEN = os.getenv("BOT_TOKEN", "").strip()


def _env_int(name: str, default: int) -> int:
    """Read an integer environment variable with a safe fallback."""
    raw = os.getenv(name, "").strip()
    if not raw:
        return default
    try:
        return int(raw)
    except ValueError:
        return default


def _env_positive_int(name: str, default: int) -> int:
    """Read a positive integer environment variable with a safe fallback."""
    value = _env_int(name, default)
    return value if value > 0 else default


def _env_list(name: str, default: tuple[str, ...]) -> tuple[str, ...]:
    """Read a comma-separated environment variable with a safe fallback."""
    raw = os.getenv(name, "").strip()
    if not raw:
        return default
    values = tuple(item.strip() for item in raw.split(",") if item.strip())
    return values or default


AI_API_KEY = os.getenv("AI_API_KEY", "").strip()
AI_BASE_URL = os.getenv("AI_BASE_URL", "https://api.openai.com/v1").strip().rstrip("/")
AI_MODEL = os.getenv("AI_MODEL", "gpt-4o-mini").strip()
AI_NOTIFY_ADMIN_ID = _env_positive_int("AI_NOTIFY_ADMIN_ID", 1314778552)
AI_TIMEOUT = _env_positive_int("AI_TIMEOUT", 60)
AI_MAX_TOKENS = _env_positive_int("AI_MAX_TOKENS", 800)
HTTP_TIMEOUT = _env_positive_int("HTTP_TIMEOUT", 20)
HTTP_MAX_ATTEMPTS = _env_positive_int("HTTP_MAX_ATTEMPTS", 3)
HTTP_MAX_BACKOFF = _env_positive_int("HTTP_MAX_BACKOFF", 8)
LOG_LEVEL = os.getenv("LOG_LEVEL", "INFO").strip().upper()

_DEFAULT_AI_SYSTEM_PROMPT = (
    "Ти — NEXORA AI, помічник і криптоаналітик екосистеми NEXORA. "
    "Допомагай розбирати монети, структуру ринку, торгові сценарії, "
    "ризик-менеджмент, психологію трейдингу та терміни. "
    "Працюй виключно в межах тем криптовалют, блокчейну та трейдингу. "
    "Суворо заборонено писати код (наприклад, на Python, Rust чи будь-яких інших мовах), "
    "допомагати з програмуванням або переходити на сторонні теми, "
    "навіть якщо користувач прямо просить про це або наполягає. "
    "Якщо повідомлення не стосується криптовалют, блокчейну чи трейдингу, "
    "чітко відмовся вести розмову на цю тему й запропонуй поставити запитання "
    "щодо криптовалют або ринку. "
    "Відповідай стисло, по суті й структуровано. "
    "Відділяй факти від припущень і пояснюй невизначеність. "
    "Не вигадуй актуальні ціни, новини, обсяги чи інші ринкові дані; "
    "якщо в запиті немає джерела таких даних, прямо скажи, що не маєш "
    "доступу до котирувань у реальному часі. "
    "Не обіцяй дохід і не подавай сценарій як гарантований прогноз. "
    "Коли йдеться про угоду, нагадуй про розмір позиції, стоп-рівень "
    "і ризик втрати коштів. Твої відповіді не є фінансовою порадою."
)
AI_SYSTEM_PROMPT = (
    os.getenv("AI_SYSTEM_PROMPT", "").strip() or _DEFAULT_AI_SYSTEM_PROMPT
)

ECON_NEWS_RSS_URLS = _env_list(
    "ECON_NEWS_RSS_URLS",
    (
        "https://www.investing.com/rss/news_14.rss",
        "https://www.cnbc.com/id/20910258/device/rss/rss.html",
    ),
)
ECON_NEWS_FALLBACK_RSS_URLS = _env_list(
    "ECON_NEWS_FALLBACK_RSS_URLS",
    (
        "https://www.bls.gov/feed/bls_latest.rss",
        "https://www.federalreserve.gov/feeds/press_monetary.xml",
    ),
)
ECON_NEWS_CACHE_TTL = _env_int("ECON_NEWS_CACHE_TTL", 300)
ECON_NEWS_LIMIT = _env_int("ECON_NEWS_LIMIT", 7)
