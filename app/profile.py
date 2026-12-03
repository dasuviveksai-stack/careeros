"""Student profile: strict, allow-list validation of the questionnaire answers."""
from __future__ import annotations

import re
from dataclasses import asdict, dataclass
from typing import Any

from .vocab import (
    ACTIVITIES,
    BUDGETS,
    DEFAULT_RATING,
    DEGREES,
    DIPLOMA_BRANCHES,
    DOMAINS,
    ENVIRONMENTS,
    INTER_GROUPS,
    ITI_TRADES,
    LEVELS,
    LEVELS_WITH_STATUS,
    LIMITS,
    MARKS,
    PRIORITIES,
    SKILLS,
    STATUSES,
    STUDY_YEARS,
)

MAX_TEXT = 300
_CONTROL_CHARS = re.compile(r"[\x00-\x08\x0b-\x1f\x7f]")
_WHITESPACE = re.compile(r"\s+")

# Which answer names the student's current course, per education level.
COURSE_FIELD: dict[str, tuple[str, dict[str, str]]] = {
    "intermediate": ("group", INTER_GROUPS),
    "diploma": ("branch", DIPLOMA_BRANCHES),
    "iti": ("trade", ITI_TRADES),
    "degree": ("degree", DEGREES),
    "working": ("degree", DEGREES),
}


class ValidationError(ValueError):
    """Raised when input fails validation. Messages are safe to show users."""

    def __init__(self, errors: list[str]):
        super().__init__("; ".join(errors))
        self.errors = errors


def clean_text(value: Any, max_len: int) -> str:
    """Strip control characters, collapse whitespace and cap length."""
    if not isinstance(value, str):
        return ""
    value = _CONTROL_CHARS.sub("", value)
    return _WHITESPACE.sub(" ", value).strip()[:max_len]


@dataclass(frozen=True)
class UserProfile:
    level: str
    status: str = "completed"
    course: str = ""                         # current / last course id ("" for Class 10)
    marks: str = "unknown"
    domains: tuple[str, ...] = ()
    activities: tuple[str, ...] = ()
    priorities: tuple[str, ...] = ()
    environments: tuple[str, ...] = ()
    skills: dict[str, int] | None = None     # every skill rated 1-5 (defaults filled in)
    study_years: str = "long"
    budget: str = "medium"
    goal: str = ""

    def rating(self, skill: str) -> int:
        return (self.skills or {}).get(skill, DEFAULT_RATING)

    def to_dict(self) -> dict[str, Any]:
        data = asdict(self)
        for key in ("domains", "activities", "priorities", "environments"):
            data[key] = list(data[key])
        return data


def _int_in_range(value: Any, low: int, high: int) -> int:
    if isinstance(value, bool) or not isinstance(value, (int, float, str)):
        raise ValueError
    try:
        number = int(float(value))
    except OverflowError as exc:  # e.g. "inf"
        raise ValueError from exc
    if not low <= number <= high:
        raise ValueError
    return number


def _choice(data: dict[str, Any], key: str, options: dict[str, str], default: str, errors: list[str]) -> str:
    value = data.get(key, default)
    if value not in options:
        errors.append(f"'{key}' must be one of: {', '.join(options)}.")
        return default
    return value


def _multi(data: dict[str, Any], key: str, options: dict[str, str], errors: list[str]) -> tuple[str, ...]:
    raw = data.get(key, [])
    if not isinstance(raw, list):
        errors.append(f"'{key}' must be a list.")
        return ()
    chosen: list[str] = []
    for item in raw:
        if item not in options:
            errors.append(f"Unknown {key[:-1] if key.endswith('s') else key} '{clean_text(item, 30)}'.")
        elif item not in chosen:
            chosen.append(item)
    if len(chosen) > LIMITS[key]:
        errors.append(f"Choose at most {LIMITS[key]} {key}.")
    return tuple(chosen)


def parse_profile(data: Any) -> UserProfile:
    """Validate raw JSON answers into a UserProfile or raise ValidationError."""
    if not isinstance(data, dict):
        raise ValidationError(["Profile must be a JSON object."])
    errors: list[str] = []

    if "level" not in data:
        errors.append("'level' is required.")
    level = _choice(data, "level", LEVELS, "class10", errors)

    status = "completed"
    if level in LEVELS_WITH_STATUS:
        status = _choice(data, "status", STATUSES, "completed", errors)

    course = ""
    if level in COURSE_FIELD:
        key, options = COURSE_FIELD[level]
        if data.get(key) is None:
            errors.append(f"'{key}' is required when level is '{level}'.")
        else:
            course = _choice(data, key, options, "", errors)

    skills: dict[str, int] = dict.fromkeys(SKILLS, DEFAULT_RATING)
    raw_skills = data.get("skills", {})
    if not isinstance(raw_skills, dict):
        errors.append("'skills' must be an object of skill -> rating (1-5).")
    else:
        for key, value in raw_skills.items():
            if key not in SKILLS:
                errors.append(f"Unknown skill '{clean_text(key, 30)}'.")
                continue
            try:
                skills[key] = _int_in_range(value, 1, 5)
            except (ValueError, TypeError):
                errors.append(f"Skill '{key}' must be a number from 1 to 5.")

    profile = UserProfile(
        level=level,
        status=status,
        course=course,
        marks=_choice(data, "marks", MARKS, "unknown", errors),
        domains=_multi(data, "domains", DOMAINS, errors),
        activities=_multi(data, "activities", ACTIVITIES, errors),
        priorities=_multi(data, "priorities", PRIORITIES, errors),
        environments=_multi(data, "environments", ENVIRONMENTS, errors),
        skills=skills,
        study_years=_choice(data, "study_years", STUDY_YEARS, "long", errors),
        budget=_choice(data, "budget", BUDGETS, "medium", errors),
        goal=clean_text(data.get("goal", ""), MAX_TEXT),
    )
    if errors:
        raise ValidationError(errors)
    return profile
