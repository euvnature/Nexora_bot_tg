import json

from app.paths import SETTINGS_FILE


class Settings:
    """Simple JSON-based settings manager."""

    def __init__(self) -> None:
        """Initialize settings and load data from file."""
        self.filepath = SETTINGS_FILE
        self.load()

    def load(self) -> None:
        """Load settings data from JSON file."""
        with open(self.filepath, "r", encoding="utf-8") as f:
            self.data = json.load(f)

    def save(self) -> None:
        """Save current settings data to JSON file."""
        with open(self.filepath, "w", encoding="utf-8") as f:
            json.dump(self.data, f, indent=4, ensure_ascii=False)

    def get(self, key: str):
        """Get setting value by key.

        Args:
            key: Setting key.

        Returns:
            Value associated with the key or None.
        """
        return self.data.get(key)

    def set(self, key: str, value) -> None:
        """Set setting value and persist changes.

        Args:
            key: Setting key.
            value: Value to store.
        """
        self.data[key] = value
        self.save()