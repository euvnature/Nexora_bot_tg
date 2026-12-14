from pathlib import Path

APP_DIR = Path(__file__).resolve().parent
IMG_DIR = APP_DIR / "img"
START_PHOTO = IMG_DIR / "start.png"
SETTINGS_FILE = APP_DIR / "settings" / "settings.json"

usersDB = 'app/database/users.db'
adminsDB = 'app/database/admins.db'
