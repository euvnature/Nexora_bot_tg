"""Service modules are imported lazily to keep transports independent."""

from importlib import import_module
from typing import Any

__all__ = ["AIClient", "AIClientError", "NewsItem", "fetch_economic_news"]


def __getattr__(name: str) -> Any:
    if name in {"AIClient", "AIClientError"}:
        module = import_module(".ai", __name__)
        return getattr(module, name)
    if name in {"NewsItem", "fetch_economic_news"}:
        module = import_module(".news", __name__)
        return getattr(module, name)
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
