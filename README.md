# NEXORA

NEXORA is an aiogram 3 Telegram bot for crypto market discussions. It includes an AI chat, an economic news feed, user registration, SQLite storage, administrator tools, and broadcasts.

## Requirements

- Python 3.13 or newer
- A Telegram bot token from [@BotFather](https://t.me/BotFather)
- An OpenAI-compatible API key for the AI chat (optional)

## Run locally

```bash
git clone https://github.com/euvnature/Nexora_bot_tg.git
cd Nexora_bot_tg
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
```

Set `BOT_TOKEN` in `.env`, then start the bot:

```bash
python main.py
```

The bot uses long polling. Keep the process running while the bot should be available. The SQLite databases and settings file are stored in the project directory; keep them when updating or moving the bot if you need to retain users, administrators, and settings.

## Configuration

Required:

```env
BOT_TOKEN=your_telegram_bot_token
```

AI is optional. Without an AI key, the bot reports that the service is not configured. Example using OpenRouter:

```env
AI_API_KEY=your_openrouter_api_key
AI_BASE_URL=https://openrouter.ai/api/v1
AI_MODEL=google/gemini-3.8-flash
AI_NOTIFY_ADMIN_ID=1314778552
```

Choose a model that supports image input if you want image analysis. The configured notification administrator must be registered in the bot's administrator database.

Optional settings:

| Variable | Purpose |
| --- | --- |
| `AI_TIMEOUT` | AI request timeout in seconds (default `60`) |
| `AI_MAX_TOKENS` | Maximum response size (default `800`) |
| `AI_SYSTEM_PROMPT` | Override the default NEXORA AI instructions |
| `ECON_NEWS_RSS_URLS` | Comma-separated primary RSS feed URLs |
| `ECON_NEWS_FALLBACK_RSS_URLS` | Comma-separated fallback RSS feed URLs |
| `ECON_NEWS_CACHE_TTL` | News cache duration in seconds (default `300`) |
| `ECON_NEWS_LIMIT` | Maximum number of displayed news items (default `7`) |
| `HTTP_TIMEOUT` | Shared HTTP timeout in seconds (default `20`) |
| `HTTP_MAX_ATTEMPTS` | Maximum attempts for transient HTTP failures (default `3`) |
| `HTTP_MAX_BACKOFF` | Maximum retry delay in seconds (default `8`) |
| `LOG_LEVEL` | Logging level (default `INFO`) |

The HTTP clients honor standard `HTTP_PROXY`/`HTTPS_PROXY` and `NO_PROXY` environment variables. Transient network errors are retried a limited number of times; HTTP 403 responses are not retried.

## Deploy on PythonAnywhere

Use a PythonAnywhere account that supports **Always-on tasks** for a continuously running polling bot. The free plan does not provide an always-on task and restricts outbound internet access to an allowlist, which can prevent access to Telegram, the AI provider, or some RSS sources.

In a PythonAnywhere Bash console:

```bash
git clone https://github.com/euvnature/Nexora_bot_tg.git
cd Nexora_bot_tg
mkvirtualenv nexora --python=python3.13
pip install -r requirements.txt
cp .env.example .env
nano .env
```

Set `BOT_TOKEN` and any optional AI settings in `.env`. Then open **Tasks → Always-on tasks** and set this command, replacing `yourusername` with your PythonAnywhere username:

```bash
source /home/yourusername/.virtualenvs/nexora/bin/activate && cd /home/yourusername/Nexora_bot_tg && python main.py
```

Check the task log after starting. The bot creates missing SQLite tables on startup. Add an administrator from a Bash console with the project's `add_admin.py` script if needed:

```bash
cd /home/yourusername/Nexora_bot_tg
source /home/yourusername/.virtualenvs/nexora/bin/activate
python add_admin.py
```

Store `.env`, the SQLite database files, and `app/settings/settings.json` safely. Do not overwrite or delete them during an update if you need their current values and data.

## Project layout

```text
.
├── app/
│   ├── admin/          # Administrator handlers
│   ├── database/       # SQLAlchemy models and SQLite access
│   ├── img/            # Section images
│   ├── services/       # AI, news, and shared HTTP clients
│   ├── settings/       # Persistent bot settings
│   ├── user/           # User-facing handlers
│   ├── keyboards.py
│   └── telegram_session.py
├── add_admin.py
├── config.py
├── main.py
├── requirements.txt
└── .env.example
```

## Data and secrets

`.env` and local database files are excluded from Git. Never commit the Telegram token or AI API key. Keep a backup of the SQLite database files and settings JSON before replacing or moving the deployment.
