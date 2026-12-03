"""CareerOS: an AI-powered assistant that turns career confusion into career clarity."""
from __future__ import annotations

import logging
from pathlib import Path

from flask import Flask, Response, jsonify, request
from werkzeug.exceptions import HTTPException
from werkzeug.middleware.proxy_fix import ProxyFix

from .cache import TTLCache
from .config import Config
from .gemini import GeminiClient
from .profile import ValidationError
from .ratelimit import RateLimiter
from .routes import bp

__version__ = "2.0.0"
STATIC_DIR = Path(__file__).resolve().parent.parent / "static"
STATIC_MAX_AGE_SECONDS = 300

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
    app.json.sort_keys = False
    logging.basicConfig(level=logging.INFO)

    if config.trust_proxy:  # e.g. Cloud Run: use the real client IP for rate limiting
        app.wsgi_app = ProxyFix(app.wsgi_app, x_for=1, x_proto=1)

    limiter = RateLimiter(config.rate_limit_capacity, config.rate_limit_refill)
    app.extensions["careeros"] = {
        "gemini": gemini or GeminiClient(config.gemini_api_key, config.gemini_model),
        "cache": TTLCache(maxsize=256, ttl=3600),
        "limiter": limiter,
        "version": __version__,
    }

    @app.before_request
    def rate_limit():
        is_api_write = request.path.startswith("/api/") and request.method == "POST"
        if is_api_write and not limiter.allow(request.remote_addr or "unknown"):
            return jsonify(error="Too many requests. Please wait a moment and try again."), 429
        return None

    @app.after_request
    def security_headers(response: Response) -> Response:
        for header, value in SECURITY_HEADERS.items():
            response.headers.setdefault(header, value)
        if request.is_secure:
            response.headers.setdefault("Strict-Transport-Security", HSTS)
        if request.path.startswith("/api/"):
            response.headers["Cache-Control"] = "no-store"
        return response

    @app.errorhandler(ValidationError)
    def handle_validation(exc: ValidationError):
        return jsonify(error="Invalid input.", details=exc.errors), 400

    @app.errorhandler(HTTPException)
    def handle_http(exc: HTTPException):
        return jsonify(error=exc.name), exc.code

    @app.errorhandler(Exception)
    def handle_unexpected(exc: Exception):
        app.logger.exception("Unhandled error")
        return jsonify(error="Something went wrong. Please try again."), 500

    app.register_blueprint(bp)
    return app
