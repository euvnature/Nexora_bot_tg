# NEXORA

**Intelligent Telegram assistant for cryptocurrency traders.**

NEXORA — Telegram-бот, призначений для роботи з криптовалютною інформацією, торговими сигналами, AI-асистентом та економічним календарем.

Проєкт розробляється як дипломна програмна система.

## Current functionality

- Telegram user registration.
- SQLite database integration.
- Administrator management.
- Administrator control panel.
- User statistics.
- Broadcast messages with optional images and URL buttons.
- Configurable welcome message and cached start banner.
- NEXORA AI chat assistant (OpenAI-compatible API).
- Economic News section with RSS feeds, refresh and caching.

## Planned functionality

- Trading signals management.
- Economic calendar with macro events.
- Free and Premium access levels.
- Extended user profile.
- Advanced administration tools.

## Technologies

- Python 3.12+
- Aiogram 3
- SQLAlchemy 2.0
- SQLite
- Python-dotenv

## Project structure

```text
Nexora_bot_tg/
├── app/
│   ├── admin/
│   ├── database/
│   ├── services/
│   ├── settings/
│   ├── user/
│   ├── keyboards.py
│   ├── paths.py
│   └── utils.py
├── add_admin.py
├── config.py
├── main.py
├── requirements.txt
├── .env.example
├── .gitignore
└── README.md
```

## Installation

### 1. Clone repository

```bash
git clone https://github.com/euvnature/Nexora_bot_tg
cd Nexora_bot_tg
```

Replace `https://github.com/euvnature/Nexora_bot_tg` with the actual GitHub repository URL.

### 2. Create virtual environment

```bash
python3 -m venv venv
source venv/bin/activate
```

### 3. Install dependencies

```bash
pip install -r requirements.txt
```

### 4. Configure environment variables

```bash
cp .env.example .env
```

Open `.env` and specify your Telegram bot token:

```env
BOT_TOKEN=your_telegram_bot_token
```

Never publish your `.env` file or share your bot token.

Optional integrations:

- `AI_API_KEY`, `AI_BASE_URL`, `AI_MODEL` — OpenAI-compatible AI provider for the NEXORA AI section. Without a key the section shows a setup notice.
- `ECON_NEWS_RSS_URLS` — comma-separated RSS feeds for the Economic News section. Defaults to Investing.com and CNBC Economy.
- `CRYPTO_NEWS_RSS_URLS` — comma-separated RSS feeds for the crypto news category. Defaults to CoinDesk RSS.

Economic News has separate macro and crypto feeds. The AI market-impact summary
uses the same provider credentials as the NEXORA AI section.

### 5. Run the bot

```bash
python main.py
```

## NEXORA AI setup

The AI section uses the asynchronous `aiohttp` client already listed in
`requirements.txt`; no additional SDK is required. Set credentials for one
OpenAI-compatible provider in `.env`.

OpenAI example:

```env
AI_API_KEY=your_openai_api_key
AI_BASE_URL=https://api.openai.com/v1
AI_MODEL=gpt-4o-mini
AI_TIMEOUT=60
AI_MAX_TOKENS=800
```

OpenRouter example:

```env
AI_API_KEY=your_openrouter_api_key
AI_BASE_URL=https://openrouter.ai/api/v1
AI_MODEL=openrouter/free
AI_TIMEOUT=60
AI_MAX_TOKENS=800
```

Restart the bot after changing `.env`, send `/start`, open **🤖 NEXORA AI**,
and send a text question. The conversation keeps the latest six exchanges;
**🧹 Очистити діалог** resets the context and **🔙 Назад в меню** exits AI mode.
OpenRouter's free router is rate-limited and selects an available free model,
so availability and response quality may vary.

## Database

The project currently uses SQLite and SQLAlchemy ORM.

The database files are generated locally and are excluded from Git.

## Administration

The project includes an administrator management system, user statistics, broadcast functionality and configurable bot settings.

To add an administrator, run:

```bash
python add_admin.py
```

Enter the Telegram numeric user ID when prompted.

The start banner `file_id` is cached automatically in `app/settings/settings.json` after the first successful `/start`. It can also be pinned manually through `PHOTO_FILE_ID` in `app/user/start.py`.

## Development

The project follows a modular architecture.

New functionality is implemented in separate modules to maintain code readability, scalability and maintainability.

## Project status

**Version:** 0.1.0  
**Status:** Initial development

NEXORA is under active development. Planned features are not yet implemented.
