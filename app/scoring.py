"""Fit scoring: how well each reachable career matches what the student wants and what they know.

fit   = weighted mean of the components the student answered
(domain 0.30, activity 0.25, skills 0.25, values 0.12, environment 0.08)
raw   = fit + goal bonus + continuity bonus - constraint penalty
score = raw / MAX_RAW  (so 1.0 needs a perfect fit, a named goal and a continuing route)
"""
from __future__ import annotations

import math
import re
from collections.abc import Mapping
from dataclasses import dataclass

from .careers import CAREERS, Career
from .pathways import CONTINUITY_BONUS, Path, constraint_penalty, paths_for
from .profile import UserProfile
from .vocab import ACTIVITY_RIASEC

WEIGHTS = {"domain": 0.30, "activity": 0.25, "skills": 0.25, "values": 0.12, "environment": 0.08}
GOAL_BONUS = 0.12
MAX_RAW = 1 + GOAL_BONUS + CONTINUITY_BONUS
PRIMARY_DOMAIN_FIT = 0.85    # plus up to 0.15 for covering more of the fields the student picked
SECONDARY_DOMAIN_FIT = 0.7
RIASEC_ORDER = "RIASEC"
RIASEC_POSITION_WEIGHTS = (1.0, 0.6, 0.3)
SKILL_GAP_STEP = 0.25        # each rating point below the need costs 25% of that skill's fit
MAX_SALARY = 5
EARLY_EARNING_YEARS = ((3.0, 1.0), (5.0, 0.6))  # (max years of study, value)
LONG_ROUTE_EARLY_EARNING = 0.2
GOAL_PIN_MARGIN = 0.15       # a named career leads unless it fits this much worse than the best
TOP_N = 3


# ---------------------------------------------------------------------------------- Holland RIASEC personality
def riasec_vector(activities: tuple[str, ...]) -> dict[str, float]:
    """Sum of the Holland letters behind each enjoyed activity."""
    vector: dict[str, float] = {}
    for activity in activities:
        for letter, weight in ACTIVITY_RIASEC[activity].items():
            vector[letter] = vector.get(letter, 0.0) + weight
    return vector


def riasec_code(activities: tuple[str, ...]) -> str:
    """The student's three strongest Holland letters, e.g. 'SIR'."""
    vector = riasec_vector(activities)
    return "".join(sorted(vector, key=lambda k: (-vector[k], RIASEC_ORDER.index(k)))[:3])


def _career_vector(career: Career) -> dict[str, float]:
    return {letter: RIASEC_POSITION_WEIGHTS[i] for i, letter in enumerate(career.riasec[:3])}


# ---------------------------------------------------------------------------------- fit components (0-1)
def activity_fit(profile: UserProfile, career: Career) -> float:
    """Cosine similarity between the student's RIASEC profile and the career's Holland code."""
    user, job = riasec_vector(profile.activities), _career_vector(career)
    dot = sum(user.get(k, 0.0) * v for k, v in job.items())
    norm = math.sqrt(sum(v * v for v in user.values())) * math.sqrt(sum(v * v for v in job.values()))
    return dot / norm if norm else 0.0


def domain_fit(profile: UserProfile, career: Career) -> float:
    """Primary field chosen (more for covering more chosen fields), secondary field chosen, or neither."""
    if career.domains[0] in profile.domains:
        shared = len(set(career.domains) & set(profile.domains))
        coverage = shared / min(len(career.domains), len(profile.domains))
        return PRIMARY_DOMAIN_FIT + (1 - PRIMARY_DOMAIN_FIT) * coverage
    return SECONDARY_DOMAIN_FIT if any(d in profile.domains for d in career.domains[1:]) else 0.0


def skill_fit(profile: UserProfile, career: Career) -> float:
    """Average over the career's needs; each rating point short of a need costs SKILL_GAP_STEP."""
    scores = [max(0.0, 1 - SKILL_GAP_STEP * max(0, need - profile.rating(skill)))
              for skill, need in career.needs.items()]
    return sum(scores) / len(scores)


def early_earning_value(years: float) -> float:
    """How well a route of this length satisfies 'start earning early'."""
    return next((value for limit, value in EARLY_EARNING_YEARS if years <= limit), LONG_ROUTE_EARLY_EARNING)


def value_fit(profile: UserProfile, career: Career, path: Path) -> float:
    """Average of how well the career delivers each priority the student picked."""
    def value(priority: str) -> float:
        if priority == "salary":
            return career.salary / MAX_SALARY
        if priority == "early_earning":
            return early_earning_value(path.years)
        return career.values.get(priority, 0.0)

    return sum(value(p) for p in profile.priorities) / len(profile.priorities)


def environment_fit(profile: UserProfile, career: Career) -> float:
    """Share of the student's preferred work settings this career offers."""
    return len(set(profile.environments) & set(career.environments)) / len(profile.environments)


def fit_factors(profile: UserProfile, career: Career, path: Path) -> dict[str, float]:
    """Only the components the student answered; skills are always scored (unrated skills count as 3)."""
    factors = {"skills": skill_fit(profile, career)}
    if profile.domains:
        factors["domain"] = domain_fit(profile, career)
    if profile.activities:
        factors["activity"] = activity_fit(profile, career)
    if profile.priorities:
        factors["values"] = value_fit(profile, career, path)
    if profile.environments:
        factors["environment"] = environment_fit(profile, career)
    return factors


# ---------------------------------------------------------------------------------- goal understanding
_KEYWORDS: tuple[tuple[re.Pattern[str], str], ...] = tuple(
    (re.compile(rf"\b{re.escape(keyword)}\b"), career.id) for career in CAREERS for keyword in career.keywords
)


def goal_mentions(goal: str) -> list[str]:
    """Career ids named in a free-text goal, in the order mentioned.

    Keywords match whole words only, and the longest match wins, so "sports injury" means physiotherapy
    rather than coaching and "hotel management" means hotels rather than an MBA.
    """
    text = goal.lower()
    spans = sorted(((m.start(), m.end(), cid) for pattern, cid in _KEYWORDS for m in pattern.finditer(text)),
                   key=lambda s: (s[0] - s[1], s[0]))
    taken: list[tuple[int, int]] = []
    found: dict[str, int] = {}
    for start, end, cid in spans:
        if any(start < e and s < end for s, e in taken):
            continue
        taken.append((start, end))
        found.setdefault(cid, start)
    return sorted(found, key=found.__getitem__)


# ---------------------------------------------------------------------------------- ranking
@dataclass(frozen=True)
class Match:
    """A reachable career with its best route, score (0-1) and the factors behind it."""

    career: Career
    path: Path
    score: float
    factors: Mapping[str, float]
    named_in_goal: bool


def score_career(profile: UserProfile, career: Career, mentioned: frozenset[str] = frozenset()) -> Match | None:
    """Score one career, or None when no route is open from the student's current position."""
    paths = paths_for(profile, career)
    if not paths:
        return None
    path = paths[0]
    factors = fit_factors(profile, career, path)
    fit = sum(WEIGHTS[k] * v for k, v in factors.items()) / sum(WEIGHTS[k] for k in factors)
    named = career.id in mentioned
    raw = fit + GOAL_BONUS * named + CONTINUITY_BONUS * path.continues - constraint_penalty(profile, path)
    return Match(career, path, max(0.0, raw / MAX_RAW), {k: round(v, 2) for k, v in factors.items()}, named)


def rank(profile: UserProfile) -> list[Match]:
    """Every reachable career, best first (ties broken alphabetically for stable output)."""
    mentioned = frozenset(goal_mentions(profile.goal))
    matches = [m for career in CAREERS if (m := score_career(profile, career, mentioned)) is not None]
    return sorted(matches, key=lambda m: (-m.score, m.career.title))


def top_matches(ranked: list[Match]) -> list[Match]:
    """The top N. Careers named in the goal are always included and lead as 'Plan A' when they fit well."""
    if not ranked:
        return []
    named = [m for m in ranked if m.named_in_goal][:TOP_N]
    rest = [m for m in ranked if m not in named][: TOP_N - len(named)]
    lead = [m for m in named if m.score >= ranked[0].score - GOAL_PIN_MARGIN]
    others = sorted([m for m in named if m not in lead] + rest, key=lambda m: (-m.score, m.career.title))
    return lead + others
