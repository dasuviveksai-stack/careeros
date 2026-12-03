"""Minimal Google Gemini REST client (standard library only, no SDK).

The API key is read from the environment and is only ever sent to Google's API host, in a header.
Transient failures (timeouts, resets, 429/5xx) are retried with exponential backoff and Retry-After.
"""
from __future__ import annotations

import json
import time
import urllib.error
import urllib.parse
import urllib.request
from typing import Any, Callable

from .prompts import SYSTEM_PROMPT

API_URL = "https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
RETRYABLE_STATUS = (429, 500, 502, 503, 504)
BACKOFF_BASE_SECONDS = 1.0
MAX_RETRY_AFTER_SECONDS = 5.0
TEMPERATURE = 0.4

Opener = Callable[..., Any]


class GeminiError(RuntimeError):
    """Raised when the Gemini API cannot produce a usable answer."""


class GeminiClient:
    """Calls Gemini's generateContent endpoint; `opener` is injectable so tests never touch the network."""

    def __init__(self, api_key: str, model: str, timeout: float = 15.0,
                 retries: int = 2, opener: Opener | None = None) -> None:
        self.api_key = api_key
        self.model = model
        self.timeout = timeout
        self.retries = retries
        self._open = opener or urllib.request.urlopen

    @property
    def enabled(self) -> bool:
        """False without an API key: the app then answers with the offline counsellor."""
        return bool(self.api_key)

    def generate(self, contents: list[dict[str, Any]], max_tokens: int = 1024) -> str:
        """The model's text reply, or GeminiError once retries are exhausted."""
        if not self.enabled:
            raise GeminiError("Gemini API key not configured")
        body = json.dumps({
            "system_instruction": {"parts": [{"text": SYSTEM_PROMPT}]},
            "contents": contents,
            "generationConfig": {"temperature": TEMPERATURE, "maxOutputTokens": max_tokens},
        }).encode("utf-8")
        # The URL is a fixed https:// Google endpoint; only the model name is configurable.
        request = urllib.request.Request(  # noqa: S310
            API_URL.format(model=urllib.parse.quote(self.model, safe="")), data=body, method="POST",
            headers={"Content-Type": "application/json", "x-goog-api-key": self.api_key},
        )
        failure = "unknown error"
        for attempt in range(self.retries + 1):
            delay = BACKOFF_BASE_SECONDS * (2 ** attempt)
            try:
                with self._open(request, timeout=self.timeout) as response:
                    return _extract_text(json.loads(response.read().decode("utf-8")))
            except urllib.error.HTTPError as exc:
                failure = f"HTTP {exc.code}"
                if exc.code not in RETRYABLE_STATUS:
                    break
                delay = _retry_after(exc, delay)
            except (OSError, ValueError, GeminiError) as exc:  # OSError covers URLError, socket.timeout, resets
                failure = type(exc).__name__
            if attempt < self.retries:
                time.sleep(delay)
        raise GeminiError(f"Gemini request failed: {failure}")


def _retry_after(exc: urllib.error.HTTPError, default: float) -> float:
    """Honour the server's Retry-After header (seconds), capped to keep requests responsive."""
    value = exc.headers.get("Retry-After") if exc.headers else None
    try:
        return min(MAX_RETRY_AFTER_SECONDS, max(0.0, float(value))) if value else default
    except ValueError:
        return default


def _extract_text(payload: dict[str, Any]) -> str:
    try:
        parts = payload["candidates"][0]["content"]["parts"]
        text = "".join(p.get("text", "") for p in parts).strip()
    except (KeyError, IndexError, TypeError) as exc:
        raise GeminiError("Unexpected Gemini response shape") from exc
    if not text:
        raise GeminiError("Empty Gemini response")
    return text
