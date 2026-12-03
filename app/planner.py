"""Future planning: turn ranked matches into a year-by-year plan and the choices open after this stage."""
from __future__ import annotations

import math
from typing import TypedDict

from .careers import CAREERS_BY_ID
from .courses import WILDCARD_INTER, is_bridge, resolve
from .explain import SkillGap, caveats, reasons, skill_gaps, years_text
from .profile import UserProfile
from .scoring import TOP_N, Match, goal_mentions
from .vocab import DOMAINS, INTER_GROUPS

NEXT_OPTIONS_POOL = 10   # look at this many top careers when listing next-step options
MAX_NEXT_OPTIONS = 4
BEST_PER_FIELD = 2
GOAL_ALTERNATIVES = 2


class PlanStep(TypedDict):
    """One row of the timeline."""

    when: str
    kind: str     # finish | prepare | course | job
    title: str
    detail: str


class Plan(TypedDict):
    """The route from today to the first job."""

    total_years: float
    route: list[str]
    route_ids: list[str]
    exams: list[str]
    try_it: str
    steps: list[PlanStep]


class MatchView(TypedDict):
    """One recommended career, as the API returns it."""

    id: str
    title: str
    domain: str
    domain_label: str
    score: int
    named_in_goal: bool
    factors: dict[str, float]
    reasons: list[str]
    caveats: list[str]
    skill_gaps: list[SkillGap]
    salary_band: str
    growth: str
    entry_role: str
    plan: Plan


def percent(score: float) -> int:
    """A 0-1 score as a whole percentage."""
    return round(score * 100)


def _when(start: float, end: float) -> str:
    first, last = math.floor(start) + 1, max(math.floor(start) + 1, math.ceil(end))
    return f"Year {first}" if first == last else f"Years {first}–{last}"


def _course_step(step: str, start: float, *, any_group_allowed: bool) -> tuple[PlanStep, str]:
    """A timeline entry for one course, plus its entrance exam ('' when admission needs no exam)."""
    course = resolve(step)
    detail = f"About {years_text(course.years)}."
    if course.entrance:
        detail = f"{'Entrance' if course.is_exam else 'Admission'}: {course.entrance}. " + detail
    if step in INTER_GROUPS and any_group_allowed:
        detail += " Any group works for this career; this one suits your strongest subjects."
    entry = PlanStep(when=_when(start, start + course.years), kind="course", title=course.name, detail=detail)
    return entry, course.entrance if course.is_exam else ""


def build_plan(profile: UserProfile, match: Match) -> Plan:
    """Year-by-year plan from today to the first job."""
    career, path = match.career, match.path
    steps: list[PlanStep] = []
    if path.finish_years:
        steps.append(PlanStep(when="Now", kind="finish", title=f"Finish your {profile.course_label}",
                              detail="Good final marks keep every option below open."))
    # Prepare for the course that defines the career, not a bridge step such as Intermediate or open schooling.
    prep = next((resolve(s).prep for s in path.steps if not is_bridge(s) and resolve(s).prep), "")
    steps.append(PlanStep(when="This year", kind="prepare", title="Start preparing now",
                          detail=prep or career.starter))

    any_group_allowed = any(route and route[0] == WILDCARD_INTER for route in career.routes)
    elapsed, exams = path.finish_years, []
    for step in path.steps:
        entry, exam = _course_step(step, elapsed, any_group_allowed=any_group_allowed)
        steps.append(entry)
        if exam and exam not in exams:
            exams.append(exam)
        elapsed += resolve(step).years
    steps.append(PlanStep(when=f"Around year {max(1, math.ceil(elapsed))}" if elapsed else "Now", kind="job",
                          title=f"Start work as {career.entry_role}",
                          detail=f"Indicative starting pay in India: {career.salary_band}."))
    return Plan(total_years=path.years, route=[resolve(s).name for s in path.steps], route_ids=list(path.steps),
                exams=exams, try_it=career.starter, steps=steps)


def match_view(profile: UserProfile, match: Match) -> MatchView:
    """Everything the UI and the counsellor need about one recommended career."""
    career = match.career
    return MatchView(
        id=career.id,
        title=career.title,
        domain=career.domains[0],
        domain_label=DOMAINS[career.domains[0]],
        score=percent(match.score),
        named_in_goal=match.named_in_goal,
        factors=dict(match.factors),
        reasons=reasons(profile, match),
        caveats=caveats(profile, match),
        skill_gaps=skill_gaps(profile, career),
        salary_band=career.salary_band,
        growth=career.growth,
        entry_role=career.entry_role,
        plan=build_plan(profile, match),
    )


class NextOption(TypedDict):
    """A choice open right after the current stage."""

    id: str
    name: str
    years: float
    entrance: str
    leads_to: list[str]
    best_score: int


def next_options(ranked: list[Match]) -> list[NextOption]:
    """The immediate choices after the current stage, each with the careers it leads to."""
    options: dict[str, NextOption] = {}
    for match in ranked[:NEXT_OPTIONS_POOL]:
        step = match.path.steps[0] if match.path.steps else ""
        if step not in options:
            course = resolve(step) if step else None
            options[step] = NextOption(
                id=step or "job",
                name=course.name if course else "Look for a job now",
                years=course.years if course else 0,
                entrance=course.entrance if course else "",
                leads_to=[],
                best_score=percent(match.score),
            )
        options[step]["leads_to"].append(match.career.title)
    return list(options.values())[:MAX_NEXT_OPTIONS]


class FieldCareer(TypedDict):
    """A career inside a field group."""

    id: str
    title: str
    score: int


class FieldGroup(TypedDict):
    """The best careers in one field."""

    domain: str
    label: str
    careers: list[FieldCareer]


def by_field(profile: UserProfile, ranked: list[Match]) -> list[FieldGroup]:
    """The best careers in each field the student chose (or their strongest fields when none were chosen)."""
    fields = list(profile.domains)
    if not fields:
        for match in ranked:
            if match.career.domains[0] not in fields:
                fields.append(match.career.domains[0])
            if len(fields) == TOP_N:
                break
    return [
        FieldGroup(domain=domain, label=DOMAINS[domain], careers=[
            FieldCareer(id=m.career.id, title=m.career.title, score=percent(m.score))
            for m in [m for m in ranked if domain in m.career.domains][:BEST_PER_FIELD]
        ])
        for domain in fields
    ]


class GoalNote(TypedDict):
    """Why a career named in the goal is not reachable, with alternatives."""

    id: str
    title: str
    message: str
    alternatives: list[str]


def goal_check(profile: UserProfile, ranked: list[Match]) -> list[GoalNote]:
    """Honest notes for careers named in the goal that can't be reached from the current path."""
    reachable = {m.career.id for m in ranked}
    notes = []
    for career_id in goal_mentions(profile.goal):
        if career_id in reachable:
            continue
        career = CAREERS_BY_ID[career_id]
        route = " → ".join(resolve(s).name for s in career.routes[0])
        similar = [m.career.title for m in ranked if set(m.career.domains) & set(career.domains)]
        notes.append(GoalNote(id=career_id, title=career.title,
                              message=f"{career.title} needs this route: {route}. That isn't open from your "
                                      f"{profile.course_label} without starting again.",
                              alternatives=similar[:GOAL_ALTERNATIVES]))
    return notes
