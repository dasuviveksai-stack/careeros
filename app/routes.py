"""HTTP routes: static UI, metadata, assessment, what-if scenarios and grounded chat."""
from __future__ import annotations

import logging
from pathlib import Path
from typing import Any

from flask import Blueprint, jsonify, request, send_from_directory
from flask.typing import ResponseReturnValue

from . import engine, vocab
from .cache import make_key
from .counsellor import fallback_chat, fallback_summary
from .gemini import GeminiError
from .profile import ValidationError, clean_text, parse_profile
from .prompts import MAX_MESSAGE_CHARS, chat_contents, summary_contents
from .services import services

bp = Blueprint("careeros", __name__)
log = logging.getLogger(__name__)
MAX_HISTORY_ITEMS = 20
STATIC_DIR = Path(__file__).resolve().parent.parent / "static"


def _json_body() -> dict[str, Any]:
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        raise ValidationError(["Request body must be a JSON object."])
    return data


def _ai_text(contents: list[dict[str, Any]], fallback: str) -> tuple[str, bool]:
    """Ask Gemini, falling back to deterministic text on any failure."""
    client = services().gemini
    if not client.enabled:
        return fallback, False
    try:
        return client.generate(contents), True
    except GeminiError as exc:
        log.warning("Gemini unavailable, using fallback: %s", exc)
        return fallback, False


@bp.get("/")
def index() -> ResponseReturnValue:
    """The single-page UI."""
    return send_from_directory(STATIC_DIR, "index.html")


@bp.get("/api/health")
def health() -> ResponseReturnValue:
    """Liveness probe and whether AI is enabled."""
    app_services = services()
    return jsonify(status="ok", ai_enabled=app_services.gemini.enabled, version=app_services.version)


@bp.get("/api/meta")
def meta() -> ResponseReturnValue:
    """Every questionnaire option, so the UI and the validator share one vocabulary."""
    return jsonify(
        levels=vocab.LEVELS, statuses=vocab.STATUSES, levels_with_status=list(vocab.LEVELS_WITH_STATUS),
        inter_groups=vocab.INTER_GROUPS, diploma_branches=vocab.DIPLOMA_BRANCHES, iti_trades=vocab.ITI_TRADES,
        degrees=vocab.DEGREES, marks=vocab.MARKS, domains=vocab.DOMAINS, activities=vocab.ACTIVITIES,
        priorities=vocab.PRIORITIES, subjects=vocab.SUBJECTS, strengths=vocab.STRENGTHS,
        rating_labels=vocab.RATING_LABELS, study_years=vocab.STUDY_YEARS, budgets=vocab.BUDGETS,
        environments=vocab.ENVIRONMENTS, limits=vocab.LIMITS,
    )


@bp.post("/api/assess")
def assess() -> ResponseReturnValue:
    """Validate answers, run the engine and add a summary (Gemini, or offline)."""
    profile = parse_profile(_json_body())
    cache = services().cache
    key = make_key("assess", profile.to_dict())
    cached = cache.get(key)
    if cached is not None:
        return jsonify(cached)

    result = engine.assess(profile)
    summary, ai = _ai_text(summary_contents(profile.to_dict(), result), fallback_summary(result))
    response = {**result, "summary": summary, "ai_powered": ai}
    if ai or not services().gemini.enabled:  # don't cache temporary AI failures
        cache.set(key, response)
    return jsonify(response)


@bp.post("/api/chat")
def chat() -> ResponseReturnValue:
    """Answer a follow-up question, grounded in a fresh server-side assessment."""
    data = _json_body()
    profile = parse_profile(data.get("profile"))
    message = clean_text(data.get("message", ""), MAX_MESSAGE_CHARS)
    if not message:
        raise ValidationError(["'message' must be a non-empty string."])
    history = data.get("history", [])
    if not isinstance(history, list) or len(history) > MAX_HISTORY_ITEMS:
        raise ValidationError([f"'history' must be a list of at most {MAX_HISTORY_ITEMS} items."])
    history = [h for h in history if isinstance(h, dict)]

    # Re-run the engine server-side so answers are grounded in trusted results.
    result = engine.assess(profile)
    reply, ai = _ai_text(chat_contents(profile.to_dict(), result, history, message),
                         fallback_chat(result, message))
    return jsonify(reply=reply, ai_powered=ai)


@bp.post("/api/what-if")
def what_if() -> ResponseReturnValue:
    """Re-rank careers with changed constraints (study years, budget, marks) and compare."""
    data = _json_body()
    raw_profile, changes = data.get("profile"), data.get("changes")
    if not isinstance(raw_profile, dict) or not isinstance(changes, dict) or not changes:
        raise ValidationError(["Provide 'profile' and a non-empty 'changes' object."])
    unknown = set(changes) - set(engine.WHAT_IF_FIELDS)
    if unknown:
        raise ValidationError([f"'changes' may only include: {', '.join(engine.WHAT_IF_FIELDS)}."])
    profile = parse_profile(raw_profile)
    scenario = parse_profile({**raw_profile, **changes})
    return jsonify(engine.what_if(profile, scenario))
