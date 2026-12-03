"""Reachability: which of a career's entry routes are still open from where the student is now.

A route is a sequence of course ids from Class 10 onwards (see ``courses.py``). Given the student's stage
(Class 10, an Intermediate group, a diploma branch, an ITI trade, a degree or a job), each route either
closes, or leaves a list of steps still to do. The best open route is then chosen by its constraint penalty.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Callable, Optional

from .careers import Career
from .courses import (
    AFTER_SCHOOL,
    LATERAL_SUFFIX,
    OPEN_SCHOOL_12,
    WILDCARD_DEGREE,
    WILDCARD_INTER,
    base_step,
    resolve,
)
from .profile import UserProfile
from .vocab import INTER_GROUPS, STUDY_YEAR_LIMITS

CONTINUITY_BONUS = 0.04  # a route that builds on the student's current course is preferred
YEAR_PENALTY, MAX_YEAR_PENALTY = 0.05, 0.20
BUDGET_PENALTY = {("low", "high"): 0.08, ("low", "medium"): 0.02, ("medium", "high"): 0.03}
MARKS_PENALTY = {2: {"below_60": 0.08, "60_75": 0.04}, 1: {"below_60": 0.03}}
FINISH_YEARS = {"intermediate": 1.0, "diploma": 1.5, "iti": 1.0, "degree": 1.5}  # left in the current course
COST_RANK = {"low": 0, "medium": 1, "high": 2}

GROUP_SUBJECTS = {
    "inter_mpc": ("maths", "physics", "chemistry"),
    "inter_bipc": ("biology", "chemistry", "physics"),
    "inter_mec": ("maths", "accounts"),
    "inter_cec": ("accounts", "social"),
    "inter_hec": ("social", "english"),
}
ITI_LATERAL = {"iti_electrician": ("dip_eee",), "iti_mechanic": ("dip_mech", "dip_auto")}

Steps = tuple[str, ...]
Remaining = Optional[tuple[Steps, bool]]  # (steps still to do, continues the current course) or closed


@dataclass(frozen=True)
class Path:
    """One open route from today: the steps left, how long they take, and what they cost."""

    steps: Steps
    years: float          # total years of study from today, including finishing the current course
    finish_years: float   # years left in the course the student is in now
    continues: bool       # builds directly on the student's current course
    cost: str
    competitive: int


def best_group(profile: UserProfile, candidates: Steps = ()) -> str:
    """The Intermediate group that suits the student's strongest subjects, from a career's preferred groups.

    With no preference and no signal from the subjects, return the "any group" wildcard rather than guess.
    """
    pool = candidates or tuple(INTER_GROUPS)

    def strength(group: str) -> float:
        subjects = GROUP_SUBJECTS[group]
        return sum(profile.rating(s) for s in subjects) / len(subjects)

    best = max(strength(g) for g in pool)
    leaders = [g for g in pool if strength(g) == best]
    if not candidates and len(leaders) > 1:
        return WILDCARD_INTER
    return leaders[0]


def _needs_school_first(step: str) -> bool:
    return resolve(step).level >= AFTER_SCHOOL


def _from_class10(profile: UserProfile, career: Career, route: Steps) -> Remaining:
    """Everything is open; any-group routes get a concrete group, degree routes get Intermediate first."""
    steps = list(route)
    if steps and steps[0] == WILDCARD_INTER:
        steps[0] = best_group(profile, career.preferred_groups)
    elif not steps or _needs_school_first(steps[0]):
        steps.insert(0, best_group(profile, career.preferred_groups))
    return tuple(steps), False


def _from_school_course(profile: UserProfile, _career: Career, route: Steps) -> Remaining:
    """Intermediate or diploma: continue the same course, or use it as the 12th-level qualification."""
    first = route[0] if route else WILDCARD_DEGREE
    if first == profile.course:
        return route[1:], True
    if first == WILDCARD_INTER:  # a diploma is accepted as Intermediate-equivalent for most UG courses
        return route[1:], False
    return (route, False) if _needs_school_first(first) else None


def _from_iti(profile: UserProfile, _career: Career, route: Steps) -> Remaining:
    """Continue the trade, enter a related diploma in the 2nd year, or complete Class 12 via open schooling."""
    first = route[0] if route else WILDCARD_DEGREE
    if first == profile.course:
        return route[1:], True
    if first in ITI_LATERAL.get(profile.course, ()):
        return (first + LATERAL_SUFFIX, *route[1:]), True
    if first in INTER_GROUPS or first == WILDCARD_INTER:
        return (OPEN_SCHOOL_12, *route[1:]), False
    return ((OPEN_SCHOOL_12, *route), False) if _needs_school_first(first) else None


def _from_degree(profile: UserProfile, _career: Career, route: Steps) -> Remaining:
    """Degree holders continue from their own degree on the route, or from an 'any degree' step."""
    for i, step in enumerate(route):
        if base_step(step) == profile.course:
            return route[i + 1:], True
    if WILDCARD_DEGREE in route:
        return route[route.index(WILDCARD_DEGREE) + 1:], False
    return None


_FROM_LEVEL: dict[str, Callable[[UserProfile, Career, Steps], Remaining]] = {
    "class10": _from_class10,
    "intermediate": _from_school_course,
    "diploma": _from_school_course,
    "iti": _from_iti,
    "degree": _from_degree,
    "working": _from_degree,
}


def constraint_penalty(profile: UserProfile, path: Path) -> float:
    """Penalty for a route that is longer, costlier or more competitive than the student can manage."""
    extra_years = max(0.0, path.years - STUDY_YEAR_LIMITS[profile.study_years])
    penalty = min(MAX_YEAR_PENALTY, YEAR_PENALTY * extra_years)
    penalty += BUDGET_PENALTY.get((profile.budget, path.cost), 0.0)
    penalty += MARKS_PENALTY.get(path.competitive, {}).get(profile.marks, 0.0)
    return penalty


def _path(profile: UserProfile, steps: Steps, *, continues: bool) -> Path:
    finish = FINISH_YEARS.get(profile.level, 0.0) if profile.status == "studying" else 0.0
    courses = [resolve(s) for s in steps]
    return Path(
        steps=steps,
        years=round(finish + sum(c.years for c in courses), 1),
        finish_years=finish,
        continues=continues,
        cost=max((c.cost for c in courses), key=COST_RANK.__getitem__, default="low"),
        competitive=max((c.competitive for c in courses), default=0),
    )


def paths_for(profile: UserProfile, career: Career) -> list[Path]:
    """Every open route for a career, best first.

    Order: lowest constraint penalty (continuing your course counts in your favour), then routes needing no
    further study, then the order routes are listed in the data (most common first).
    """
    found: dict[Steps, Path] = {}
    for route in career.routes:
        remaining = _FROM_LEVEL[profile.level](profile, career, route)
        if remaining is not None:
            steps, continues = remaining
            found.setdefault(steps, _path(profile, steps, continues=continues))
    order = list(found)
    return sorted(found.values(), key=lambda p: (
        constraint_penalty(profile, p) - CONTINUITY_BONUS * p.continues,
        bool(p.steps),
        order.index(p.steps),
    ))
