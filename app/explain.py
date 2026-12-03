"""Plain-language explanations: why a career fits, what to watch out for, and which skills to build.

Every sentence is built from a rule that actually fired in the scoring, so the explanation can't drift from
the decision.
"""
from __future__ import annotations

from typing import Callable, TypedDict

from .careers import Career
from .courses import HIGHLY_COMPETITIVE, resolve
from .profile import UserProfile
from .scoring import EARLY_EARNING_YEARS, SECONDARY_DOMAIN_FIT, Match
from .vocab import (
    ACTIVITIES,
    ACTIVITY_RIASEC,
    DOMAINS,
    ENVIRONMENTS,
    PRIORITIES,
    RIASEC_LABELS,
    SKILLS,
    STUDY_YEAR_LIMITS,
    STUDY_YEARS,
)

MIN_REASONS, MAX_REASONS = 2, 4
MAX_LISTED_STRENGTHS = 3
STRONG_ACTIVITY_FIT = 0.6
DELIVERS_VALUE = 0.7        # a career "delivers" a priority when it scores at least this on it
HIGH_SALARY = 4             # on the 1-5 salary scale
EARLY_EARNING_MAX_YEARS = EARLY_EARNING_YEARS[0][0]
BIG_SKILL_GAP = 2           # rating points
LOW_MARKS = ("60_75", "below_60")


class SkillGap(TypedDict):
    """A subject or strength the student rates below what the career needs."""

    skill: str
    label: str
    have: int
    need: int


# ---------------------------------------------------------------------------------- text helpers
def label_list(items: list[str]) -> str:
    """'a', 'a and b', 'a, b and c'."""
    return items[0] if len(items) == 1 else ", ".join(items[:-1]) + " and " + items[-1]


def years_text(years: float) -> str:
    """'1 year', '2.5 years'."""
    return f"{years:g} year" + ("" if years == 1 else "s")


def route_text(match: Match) -> str:
    """'B.Sc Nursing (about 5 years from now)', or a note that no further study is needed."""
    names = [resolve(s).name for s in match.path.steps]
    if not names:
        return "you already have the qualification it needs"
    return " → ".join(names) + f" (about {years_text(match.path.years)} from now)"


# ---------------------------------------------------------------------------------- skill gaps
def skill_gaps(profile: UserProfile, career: Career) -> list[SkillGap]:
    """Needs the student doesn't meet yet, biggest gap first."""
    gaps = [SkillGap(skill=s, label=SKILLS[s], have=profile.rating(s), need=need)
            for s, need in career.needs.items() if profile.rating(s) < need]
    return sorted(gaps, key=lambda g: (g["have"] - g["need"], g["label"]))


# ---------------------------------------------------------------------------------- reasons
# Each rule returns one sentence, or "" when it doesn't apply. Rules run in order of how strongly they argue.
def _goal_reason(_profile: UserProfile, match: Match) -> str:
    return "You named this in your goal, so it is always part of your plan." if match.named_in_goal else ""


def _field_reason(_profile: UserProfile, match: Match) -> str:
    if match.factors.get("domain", 0) < SECONDARY_DOMAIN_FIT:
        return ""
    return f"It is in {DOMAINS[match.career.domains[0]]}, a field you said you want."


def _activity_reason(profile: UserProfile, match: Match) -> str:
    if match.factors.get("activity", 0) < STRONG_ACTIVITY_FIT:
        return ""
    top_letters = set(match.career.riasec[:2])
    enjoyed = [ACTIVITIES[a].lower() for a in profile.activities if set(ACTIVITY_RIASEC[a]) & top_letters][:2]
    work = label_list([RIASEC_LABELS[letter] for letter in match.career.riasec[:2]])
    return f"The day-to-day work is {work}" + (f", and you enjoy {label_list(enjoyed)}." if enjoyed else ".")


def _strengths_reason(profile: UserProfile, match: Match) -> str:
    strong = [f"{SKILLS[s]} ({profile.rating(s)}/5)"
              for s, need in match.career.needs.items() if profile.rating(s) >= need]
    if not strong:
        return ""
    verb = "meets" if len(strong) == 1 else "meet"
    return f"Your {label_list(strong[:MAX_LISTED_STRENGTHS])} already {verb} what this work needs."


def _delivers(priority: str, match: Match) -> bool:
    if priority == "salary":
        return match.career.salary >= HIGH_SALARY
    if priority == "early_earning" and match.path.years <= EARLY_EARNING_MAX_YEARS:
        return True
    return match.career.values.get(priority, 0) >= DELIVERS_VALUE


def _priorities_reason(profile: UserProfile, match: Match) -> str:
    delivered = [PRIORITIES[p].split(" (")[0].lower() for p in profile.priorities if _delivers(p, match)]
    return f"It delivers on what matters to you: {label_list(delivered)}." if delivered else ""


def _setting_reason(profile: UserProfile, match: Match) -> str:
    places = [ENVIRONMENTS[e].lower() for e in match.career.environments if e in profile.environments]
    return f"You would work in your preferred setting ({places[0]})." if places else ""


def _continuity_reason(profile: UserProfile, match: Match) -> str:
    return f"It builds directly on your {profile.course_label}." if match.path.continues else ""


REASON_RULES: tuple[Callable[[UserProfile, Match], str], ...] = (
    _goal_reason, _field_reason, _activity_reason, _strengths_reason, _priorities_reason, _setting_reason,
    _continuity_reason,
)


def reasons(profile: UserProfile, match: Match) -> list[str]:
    """Two to four concrete reasons this career fits, strongest signals first."""
    found = [text for rule in REASON_RULES if (text := rule(profile, match))]
    if len(found) < MIN_REASONS:
        found.append(f"Route from here: {route_text(match)}; growth outlook is {match.career.growth}.")
    return found[:MAX_REASONS]


# ---------------------------------------------------------------------------------- caveats
def caveats(profile: UserProfile, match: Match) -> list[str]:
    """Honest warnings: long study, cost, competitive exams, big skill gaps, or outside the chosen fields."""
    path, found = match.path, []
    if path.years > STUDY_YEAR_LIMITS[profile.study_years]:
        found.append(f"Needs about {years_text(path.years)} of study, more than your "
                     f"'{STUDY_YEARS[profile.study_years].lower()}' preference.")
    if path.cost == "high" and profile.budget != "high":
        found.append("Private colleges for this route are expensive: target government seats, "
                     "scholarships or education loans.")
    exams = [resolve(s).entrance for s in path.steps if resolve(s).competitive == HIGHLY_COMPETITIVE]
    if exams:
        note = (" With your current marks, plan for serious preparation and keep a backup option."
                if profile.marks in LOW_MARKS else "")
        found.append(f"Admission through {exams[0]} is highly competitive.{note}")
    big = [g for g in skill_gaps(profile, match.career) if g["need"] - g["have"] >= BIG_SKILL_GAP]
    if big:
        found.append(f"{big[0]['label']} needs to grow from {big[0]['have']}/5 to {big[0]['need']}/5.")
    if profile.domains and match.factors.get("domain") == 0.0:
        found.append("Outside the fields you picked, but it matches how you like to work and your strengths.")
    return found
