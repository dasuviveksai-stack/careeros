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
MAX_ECHO = 30  # characters of rejected input echoed back in an error message
MIN_RATING, MAX_RATING = 1, 5
SINGULAR = {"domains": "domain", "activities": "activity", "priorities": "priority", "environments": "environment"}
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


COURSE_SUFFIX = {"group": " (Intermediate)", "branch": " diploma", "trade": " ITI trade", "degree": ""}


class ValidationError(ValueError):
    """Raised when input fails validation. Messages are safe to show users."""

    def __init__(self, errors: list[str]) -> None:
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
    """A validated student: where they are, what they want, what they know and their limits."""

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
        """Self-rating for a subject or strength (1-5), defaulting to average."""
        return (self.skills or {}).get(skill, DEFAULT_RATING)

    @property
    def course_label(self) -> str:
        """Human-readable name of the student's current or last course, e.g. 'BiPC – ... (Intermediate)'."""
        if not self.course:
            return LEVELS[self.level]
        key, options = COURSE_FIELD[self.level]
        return options[self.course] + COURSE_SUFFIX[key]

    def to_dict(self) -> dict[str, Any]:
        """Plain-JSON form (tuples become lists), used for prompts and cache keys."""
        data = asdict(self)
        for key in ("domains", "activities", "priorities", "environments"):
            data[key] = list(data[key])
        return data


def _rating(value: Any) -> int | None:
    """A 1-5 rating from a number or numeric string, or None when it isn't one."""
    if isinstance(value, bool) or not isinstance(value, (int, float, str)):
        return None
    try:
        number = int(float(value))
    except (ValueError, OverflowError):  # "abc", "nan", "inf"
        return None
    return number if MIN_RATING <= number <= MAX_RATING else None


def _choice(data: dict[str, Any], key: str, options: dict[str, str], default: str, errors: list[str]) -> str:
    """One allowed option for `key`, recording an error (and using the default) when it isn't."""
    value = data.get(key, default)
    if isinstance(value, str) and value in options:
        return value
    errors.append(f"'{key}' must be one of: {', '.join(options)}.")
    return default


def _multi(data: dict[str, Any], key: str, options: dict[str, str], errors: list[str]) -> tuple[str, ...]:
    """Distinct allowed options for `key`, in the order chosen, up to that question's limit."""
    raw = data.get(key, [])
    if not isinstance(raw, list):
        errors.append(f"'{key}' must be a list.")
        return ()
    chosen: list[str] = []
    for item in raw:
        if not isinstance(item, str) or item not in options:
            errors.append(f"Unknown {SINGULAR[key]} '{clean_text(item, MAX_ECHO)}'.")
        elif item not in chosen:
            chosen.append(item)
    if len(chosen) > LIMITS[key]:
        errors.append(f"Choose at most {LIMITS[key]} {key}.")
    return tuple(chosen)


def _course(data: dict[str, Any], level: str, errors: list[str]) -> str:
    """The group, branch, trade or degree that the level requires ('' for Class 10)."""
    if level not in COURSE_FIELD:
        return ""
    key, options = COURSE_FIELD[level]
    if data.get(key) is None:
        errors.append(f"'{key}' is required when level is '{level}'.")
        return ""
    return _choice(data, key, options, "", errors)


def _skills(data: dict[str, Any], errors: list[str]) -> dict[str, int]:
    """Every subject and strength rated 1-5; anything not rated counts as average."""
    skills = dict.fromkeys(SKILLS, DEFAULT_RATING)
    raw = data.get("skills", {})
    if not isinstance(raw, dict):
        errors.append("'skills' must be an object of skill -> rating (1-5).")
        return skills
    for key, value in raw.items():
        rating = _rating(value)
        if key not in SKILLS:
            errors.append(f"Unknown skill '{clean_text(key, MAX_ECHO)}'.")
        elif rating is None:
            errors.append(f"Skill '{key}' must be a number from {MIN_RATING} to {MAX_RATING}.")
        else:
            skills[key] = rating
    return skills


def parse_profile(data: Any) -> UserProfile:
    """Validate raw JSON answers into a UserProfile or raise ValidationError."""
    if not isinstance(data, dict):
        raise ValidationError(["Profile must be a JSON object."])
    errors: list[str] = []

    if "level" not in data:
        errors.append("'level' is required.")
    level = _choice(data, "level", LEVELS, "class10", errors)

    profile = UserProfile(
        level=level,
        status=_choice(data, "status", STATUSES, "completed", errors) if level in LEVELS_WITH_STATUS else "completed",
        course=_course(data, level, errors),
        marks=_choice(data, "marks", MARKS, "unknown", errors),
        domains=_multi(data, "domains", DOMAINS, errors),
        activities=_multi(data, "activities", ACTIVITIES, errors),
        priorities=_multi(data, "priorities", PRIORITIES, errors),
        environments=_multi(data, "environments", ENVIRONMENTS, errors),
        skills=_skills(data, errors),
        study_years=_choice(data, "study_years", STUDY_YEARS, "long", errors),
        budget=_choice(data, "budget", BUDGETS, "medium", errors),
        goal=clean_text(data.get("goal", ""), MAX_TEXT),
    )
    if errors:
        raise ValidationError(errors)
    return profile
