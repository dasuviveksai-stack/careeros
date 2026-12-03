"""CareerOS: an AI-powered assistant that turns career confusion into career clarity."""
from __future__ import annotations

import logging
from pathlib import Path

from flask import Flask, Response, jsonify, request
from flask.json.provider import DefaultJSONProvider
from flask.typing import ResponseReturnValue
from werkzeug.exceptions import HTTPException
from werkzeug.middleware.proxy_fix import ProxyFix

from .cache import TTLCache
from .config import Config
from .gemini import GeminiClient
from .profile import ValidationError
from .ratelimit import RateLimiter
from .routes import bp
from .services import Services, services

__version__ = "2.0.0"
STATIC_DIR = Path(__file__).resolve().parent.parent / "static"
STATIC_MAX_AGE_SECONDS = 300
CACHE_SIZE, CACHE_TTL_SECONDS = 256, 3600

SECURITY_HEADERS = {
    "Content-Security-Policy": (
        "default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self' data:; "
        "connect-src 'self'; object-src 'none'; base-uri 'none'; form-action 'self'; frame-ancestors 'none'"
    ),
    "X-Content-Type-Options": "nosniff",
    "X-Frame-Options": "DENY",
    "Referrer-Policy": "no-referrer",
    "Permissions-Policy": "camera=(), microphone=(), geolocation=()",
    "Cross-Origin-Opener-Policy": "same-origin",
}
HSTS = "max-age=31536000; includeSubDomains"


def create_app(config: Config | None = None, gemini: GeminiClient | None = None) -> Flask:
    """Application factory: wires configuration, services, security and routes."""
    config = config or Config.from_env()
    app = Flask(__name__, static_folder=str(STATIC_DIR), static_url_path="/static")
    app.config.update(MAX_CONTENT_LENGTH=config.max_body_bytes, SEND_FILE_MAX_AGE_DEFAULT=STATIC_MAX_AGE_SECONDS)
    if isinstance(app.json, DefaultJSONProvider):
        app.json.sort_keys = False  # keep the engine's field order in API responses
    logging.basicConfig(level=logging.INFO)

    if config.trust_proxy:  # behind Vercel / Cloud Run: use the real client IP for rate limiting
        app.wsgi_app = ProxyFix(app.wsgi_app, x_for=1, x_proto=1)  # type: ignore[method-assign]

    Services(
        gemini=gemini or GeminiClient(config.gemini_api_key, config.gemini_model),
        cache=TTLCache(maxsize=CACHE_SIZE, ttl=CACHE_TTL_SECONDS),
        limiter=RateLimiter(config.rate_limit_capacity, config.rate_limit_refill),
        version=__version__,
    ).install(app)

    app.before_request(rate_limit)
    app.after_request(security_headers)
    app.register_error_handler(ValidationError, handle_validation)
    app.register_error_handler(HTTPException, handle_http)
    app.register_error_handler(Exception, handle_unexpected)
    app.register_blueprint(bp)
    return app


def rate_limit() -> ResponseReturnValue | None:
    """Throttle API writes per client address; reads and static files are never limited."""
    is_api_write = request.path.startswith("/api/") and request.method == "POST"
    if is_api_write and not services().limiter.allow(request.remote_addr or "unknown"):
        return jsonify(error="Too many requests. Please wait a moment and try again."), 429
    return None


def security_headers(response: Response) -> Response:
    """Strict CSP and hardening headers on every response; API responses are never cached."""
    for header, value in SECURITY_HEADERS.items():
        response.headers.setdefault(header, value)
    if request.is_secure:
        response.headers.setdefault("Strict-Transport-Security", HSTS)
    if request.path.startswith("/api/"):
        response.headers["Cache-Control"] = "no-store"
    return response


def handle_validation(exc: ValidationError) -> ResponseReturnValue:
    """400 with field-level messages that are safe to show the user."""
    return jsonify(error="Invalid input.", details=exc.errors), 400


def handle_http(exc: HTTPException) -> ResponseReturnValue:
    """JSON instead of HTML for 404, 405, 413 and other HTTP errors."""
    return jsonify(error=exc.name), exc.code or 500


def handle_unexpected(_exc: Exception) -> ResponseReturnValue:
    """Log the details server-side; never leak internals to the client."""
    logging.getLogger(__name__).exception("Unhandled error")
    return jsonify(error="Something went wrong. Please try again."), 500
