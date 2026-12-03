"""The per-application services the routes depend on, stored once on the Flask app."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from flask import Flask, current_app

from .cache import TTLCache
from .gemini import GeminiClient
from .ratelimit import RateLimiter

EXTENSION_KEY = "careeros"


@dataclass(frozen=True)
class Services:
    """The Gemini client, response cache and rate limiter shared by every request."""

    gemini: GeminiClient
    cache: TTLCache[dict[str, Any]]
    limiter: RateLimiter
    version: str

    def install(self, app: Flask) -> None:
        """Attach these services to `app`."""
        app.extensions[EXTENSION_KEY] = self


def services() -> Services:
    """The services of the app handling the current request."""
    found = current_app.extensions[EXTENSION_KEY]
    if not isinstance(found, Services):  # pragma: no cover - only reachable through misconfiguration
        raise TypeError("CareerOS services are not installed on this app")
    return found
