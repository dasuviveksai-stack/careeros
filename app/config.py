"""Configuration loaded from environment variables (and an optional local .env file)."""
from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

TRUTHY = {"1", "true", "yes", "on"}


def load_dotenv(path: Path) -> None:
    """Tiny .env loader: KEY=VALUE lines; never overrides real environment variables."""
    if not path.is_file():
        return
    for raw_line in path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        os.environ.setdefault(key.strip(), value.strip().strip('"').strip("'"))


@dataclass(frozen=True)
class Config:
    """Runtime settings. Secrets come only from the environment, never from code."""

    gemini_api_key: str
    gemini_model: str
    rate_limit_capacity: int
    rate_limit_refill: float
    trust_proxy: bool = False
    max_body_bytes: int = 16 * 1024

    @classmethod
    def from_env(cls) -> Config:
        """Settings from environment variables, after loading a local .env file if present."""
        load_dotenv(Path(__file__).resolve().parent.parent / ".env")
        return cls(
            gemini_api_key=os.environ.get("GEMINI_API_KEY", ""),
            gemini_model=os.environ.get("GEMINI_MODEL", "gemini-3.5-flash-lite"),
            rate_limit_capacity=int(os.environ.get("RATE_LIMIT_CAPACITY", "20")),
            rate_limit_refill=float(os.environ.get("RATE_LIMIT_REFILL_PER_SEC", "0.5")),
            # Behind a reverse proxy (Cloud Run, Vercel) the real client IP is in X-Forwarded-For.
            trust_proxy=os.environ.get("TRUST_PROXY", "").lower() in TRUTHY or os.environ.get("VERCEL") == "1",
        )
