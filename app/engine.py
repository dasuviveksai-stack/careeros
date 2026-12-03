"""Deterministic, explainable career-planning engine.

Pipeline for every career in the knowledge base:
  1. Reachability – which of its entry routes are still open from where the student is now
     (Class 10, an Intermediate group, a diploma branch, an ITI trade, a degree, or working).
  2. Fit – weighted match of what the student WANTS (fields, enjoyed activities via Holland RIASEC codes,
     priorities, work environment) and what they KNOW (self-rated subjects and strengths).
  3. Constraints – penalties for routes longer than they can study, costlier than their budget, or
     highly competitive given their marks.
  4. Plan – a year-by-year route from today: what to finish, prepare, which course/exam comes next, first job.

Gemini never chooses careers; it only explains this output.
"""
from __future__ import annotations

import math
import re
from dataclasses import dataclass, field
from typing import Any, Optional

from .careers import CAREERS, CAREERS_BY_ID, Career
from .courses import BRIDGE_STEPS, COURSES, LATERAL_SUFFIX, WILDCARD_DEGREE, WILDCARD_INTER, resolve
from .profile import COURSE_FIELD, UserProfile
from .vocab import (
    ACTIVITIES,
    ACTIVITY_RIASEC,
    BUDGETS,
    DOMAINS,
    ENVIRONMENTS,
    INTER_GROUPS,
    LEVELS,
    MARKS,
    PRIORITIES,
    RIASEC_LABELS,
    SKILLS,
    STUDY_YEAR_LIMITS,
    STUDY_YEARS,
)

# ---- weights (fit components are re-normalised over the ones the student answered) ------------------------
WEIGHTS = {"domain": 0.30, "activity": 0.25, "skills": 0.25, "values": 0.12, "environment": 0.08}
GOAL_BONUS = 0.12
CONTINUITY_BONUS = 0.04            # the route continues the course the student is already in
MAX_RAW = 1 + GOAL_BONUS + CONTINUITY_BONUS  # displayed score = raw / MAX_RAW, so 100 needs a perfect fit
SECONDARY_DOMAIN_FIT = 0.7
PRIMARY_DOMAIN_FIT = 0.85         # + up to 0.15 for covering more of the fields the student picked
GOAL_PIN_MARGIN = 0.15            # a named career leads the plan unless it fits this much worse than the best
RIASEC_POSITION_WEIGHTS = (1.0, 0.6, 0.3)
SKILL_GAP_STEP = 0.25              # each rating point below the need costs 25% of that skill's fit
YEAR_PENALTY, MAX_YEAR_PENALTY = 0.05, 0.20
BUDGET_PENALTY = {("low", "high"): 0.08, ("low", "medium"): 0.02, ("medium", "high"): 0.03}
MARKS_PENALTY = {2: {"below_60": 0.08, "60_75": 0.04}, 1: {"below_60": 0.03}}
EARLY_EARNING_YEARS = ((3.0, 1.0), (5.0, 0.6))  # (max years, value); longer routes score 0.2
STRONG_FIT, GOOD_FIT = 0.6, 0.4
TOP_N, NEXT_OPTIONS_POOL, MAX_NEXT_OPTIONS = 3, 10, 4
FINISH_YEARS = {"intermediate": 1.0, "diploma": 1.5, "iti": 1.0, "degree": 1.5}
COST_RANK = {"low": 0, "medium": 1, "high": 2}
WHAT_IF_FIELDS = ("study_years", "budget", "marks")

GROUP_SUBJECTS = {
    "inter_mpc": ("maths", "physics", "chemistry"),
    "inter_bipc": ("biology", "chemistry", "physics"),
    "inter_mec": ("maths", "accounts"),
    "inter_cec": ("accounts", "social"),
    "inter_hec": ("social", "english"),
}
OPEN_SCHOOL_12 = "nios_12"
ITI_LATERAL = {"iti_electrician": ("dip_eee",), "iti_mechanic": ("dip_mech", "dip_auto")}
DEGREE_YEARS = resolve(WILDCARD_DEGREE).years


# ============================================================================ reachability
@dataclass(frozen=True)
class Path:
    steps: tuple[str, ...]     # concrete step ids still to complete (wildcards allowed)
    years: float               # total years of study from today, incl. finishing the current course
    finish_years: float
    continues: bool            # route builds directly on the student's current course
    cost: str
    competitive: int


def best_group(profile: UserProfile, candidates: tuple[str, ...] = ()) -> str:
    """Intermediate group that suits the student's strongest subjects (from a career's preferred list)."""
    pool = candidates or tuple(INTER_GROUPS)

    def strength(group: str) -> float:
        return sum(profile.rating(s) for s in GROUP_SUBJECTS[group]) / len(GROUP_SUBJECTS[group])

    best = max(strength(g) for g in pool)
    leaders = [g for g in pool if strength(g) == best]
    if not candidates and len(leaders) > 1:
        return WILDCARD_INTER  # no preference and no signal from subjects: say "any group" honestly
    return leaders[0]


def _base(step: str) -> str:
    return step[: -len(LATERAL_SUFFIX)] if step.endswith(LATERAL_SUFFIX) else step


def _level(step: str) -> int:
    return resolve(step).level


Remaining = Optional[tuple[tuple[str, ...], bool]]  # (steps still to do, continues the current course)


def _from_class10(profile: UserProfile, career: Career, route: tuple[str, ...]) -> Remaining:
    steps = list(route)
    if steps and steps[0] == WILDCARD_INTER:
        steps[0] = best_group(profile, career.preferred_groups)
    elif not steps or _level(steps[0]) >= 2:  # noqa: PLR2004 - a degree route still needs Intermediate first
        steps.insert(0, best_group(profile, career.preferred_groups))
    return tuple(steps), False


def _from_school_course(profile: UserProfile, _career: Career, route: tuple[str, ...]) -> Remaining:
    """Intermediate or diploma: continue the same course, or use it as the 12th-level qualification."""
    first = route[0] if route else WILDCARD_DEGREE
    if first == profile.course:
        return route[1:], True
    if first == WILDCARD_INTER:  # a diploma is accepted as Intermediate-equivalent for most UG courses
        return route[1:], False
    return (route, False) if _level(first) >= 2 else None  # noqa: PLR2004


def _from_iti(profile: UserProfile, _career: Career, route: tuple[str, ...]) -> Remaining:
    """Continue the trade, enter a related diploma in 2nd year, or complete Class 12 via open schooling."""
    first = route[0] if route else WILDCARD_DEGREE
    if first == profile.course:
        return route[1:], True
    if first in ITI_LATERAL.get(profile.course, ()):
        return (first + LATERAL_SUFFIX, *route[1:]), True
    if first in INTER_GROUPS or first == WILDCARD_INTER:
        return (OPEN_SCHOOL_12, *route[1:]), False
    return ((OPEN_SCHOOL_12, *route), False) if _level(first) >= 2 else None  # noqa: PLR2004


def _from_degree(profile: UserProfile, _career: Career, route: tuple[str, ...]) -> Remaining:
    for i, step in enumerate(route):
        if _base(step) == profile.course:
            return route[i + 1:], True
    if WILDCARD_DEGREE in route:
        return route[route.index(WILDCARD_DEGREE) + 1:], False
    return None


_FROM_LEVEL = {"class10": _from_class10, "intermediate": _from_school_course, "diploma": _from_school_course,
               "iti": _from_iti, "degree": _from_degree, "working": _from_degree}


def _remaining(profile: UserProfile, career: Career, route: tuple[str, ...]) -> Remaining:
    """Steps still to do on `route` from the student's position, or None if the route is closed."""
    return _FROM_LEVEL[profile.level](profile, career, route)


def _constraint_penalty(profile: UserProfile, path: Path) -> float:
    extra = max(0.0, path.years - STUDY_YEAR_LIMITS[profile.study_years])
    penalty = min(MAX_YEAR_PENALTY, YEAR_PENALTY * extra)
    penalty += BUDGET_PENALTY.get((profile.budget, path.cost), 0.0)
    penalty += MARKS_PENALTY.get(path.competitive, {}).get(profile.marks, 0.0)
    return penalty


def paths_for(profile: UserProfile, career: Career) -> list[Path]:
    """All open routes for a career, best first (continuing your course, fewest penalties, shortest)."""
    finish = FINISH_YEARS.get(profile.level, 0.0) if profile.status == "studying" else 0.0
    found: dict[tuple[str, ...], Path] = {}
    for route in career.routes:  # routes are listed most-common first, which breaks ties below
        remaining = _remaining(profile, career, route)
        if remaining is None:
            continue
        steps, continues = remaining
        courses = [resolve(s) for s in steps]
        found.setdefault(steps, Path(
            steps=steps,
            years=round(finish + sum(c.years for c in courses), 1),
            finish_years=finish,
            continues=continues,
            cost=max((c.cost for c in courses), key=COST_RANK.__getitem__, default="low"),
            competitive=max((c.competitive for c in courses), default=0),
        ))
    order = list(found)
    return sorted(found.values(), key=lambda p: (_constraint_penalty(profile, p) - CONTINUITY_BONUS * p.continues,
                                                 bool(p.steps), order.index(p.steps)))  # already qualified first


# ============================================================================ fit
def riasec_vector(activities: tuple[str, ...]) -> dict[str, float]:
    vector: dict[str, float] = {}
    for activity in activities:
        for letter, weight in ACTIVITY_RIASEC[activity].items():
            vector[letter] = vector.get(letter, 0.0) + weight
    return vector


def riasec_code(activities: tuple[str, ...]) -> str:
    vector = riasec_vector(activities)
    return "".join(sorted(vector, key=lambda k: (-vector[k], "RIASEC".index(k)))[:3])


def _career_vector(career: Career) -> dict[str, float]:
    return {letter: RIASEC_POSITION_WEIGHTS[i] for i, letter in enumerate(career.riasec[:3])}


def activity_fit(profile: UserProfile, career: Career) -> float:
    """Cosine similarity between the student's RIASEC profile and the career's Holland code."""
    user, job = riasec_vector(profile.activities), _career_vector(career)
    dot = sum(user.get(k, 0.0) * v for k, v in job.items())
    norm = math.sqrt(sum(v * v for v in user.values())) * math.sqrt(sum(v * v for v in job.values()))
    return dot / norm if norm else 0.0


def domain_fit(profile: UserProfile, career: Career) -> float:
    if career.domains[0] in profile.domains:
        shared = len(set(career.domains) & set(profile.domains))
        coverage = shared / min(len(career.domains), len(profile.domains))
        return PRIMARY_DOMAIN_FIT + (1 - PRIMARY_DOMAIN_FIT) * coverage
    return SECONDARY_DOMAIN_FIT if any(d in profile.domains for d in career.domains[1:]) else 0.0


def skill_fit(profile: UserProfile, career: Career) -> float:
    scores = [max(0.0, 1 - SKILL_GAP_STEP * max(0, need - profile.rating(s))) for s, need in career.needs.items()]
    return sum(scores) / len(scores)


def _early_earning(years: float) -> float:
    return next((value for limit, value in EARLY_EARNING_YEARS if years <= limit), 0.2)


def value_fit(profile: UserProfile, career: Career, path: Path) -> float:
    def value(priority: str) -> float:
        if priority == "salary":
            return career.salary / 5
        if priority == "early_earning":
            return _early_earning(path.years)
        return career.values.get(priority, 0.0)

    return sum(value(p) for p in profile.priorities) / len(profile.priorities)


def environment_fit(profile: UserProfile, career: Career) -> float:
    """Share of the student's preferred work settings this career offers."""
    return len(set(profile.environments) & set(career.environments)) / len(profile.environments)


# ============================================================================ goal understanding
def goal_mentions(goal: str) -> list[str]:
    """Career ids named in free-text goals; longest keyword wins so 'sports injury' beats 'sports'."""
    text = goal.lower()
    spans: list[tuple[int, int, str]] = []
    for career in CAREERS:
        for keyword in career.keywords:
            spans.extend((m.start(), m.end(), career.id) for m in re.finditer(rf"\b{re.escape(keyword)}\b", text))
    spans.sort(key=lambda s: (-(s[1] - s[0]), s[0]))
    taken: list[tuple[int, int]] = []
    found: list[tuple[int, str]] = []
    for start, end, cid in spans:
        if any(start < e and s < end for s, e in taken):
            continue
        taken.append((start, end))
        if cid not in (c for _, c in found):
            found.append((start, cid))
    return [cid for _, cid in sorted(found)]


# ============================================================================ scoring
@dataclass
class Match:
    career: Career
    path: Path
    score: float
    factors: dict[str, float]
    goal: bool
    reasons: list[str] = field(default_factory=list)
    caveats: list[str] = field(default_factory=list)


def score_career(profile: UserProfile, career: Career, mentioned: frozenset[str] = frozenset()) -> Match | None:
    """Score one career, or None if no route is open from the student's current position."""
    paths = paths_for(profile, career)
    if not paths:
        return None
    path = paths[0]
    factors = {"skills": skill_fit(profile, career)}
    if profile.domains:
        factors["domain"] = domain_fit(profile, career)
    if profile.activities:
        factors["activity"] = activity_fit(profile, career)
    if profile.priorities:
        factors["values"] = value_fit(profile, career, path)
    if profile.environments:
        factors["environment"] = environment_fit(profile, career)
    weight = sum(WEIGHTS[k] for k in factors)
    fit = sum(WEIGHTS[k] * v for k, v in factors.items()) / weight
    goal = career.id in mentioned
    raw = fit + GOAL_BONUS * goal + CONTINUITY_BONUS * path.continues - _constraint_penalty(profile, path)
    match = Match(career, path, max(0.0, raw / MAX_RAW), {k: round(v, 2) for k, v in factors.items()}, goal)
    match.reasons = _reasons(profile, match)
    match.caveats = _caveats(profile, match)
    return match


def rank(profile: UserProfile) -> list[Match]:
    mentioned = frozenset(goal_mentions(profile.goal))
    matches = [m for c in CAREERS if (m := score_career(profile, c, mentioned)) is not None]
    return sorted(matches, key=lambda m: (-m.score, m.career.title))


def top_matches(ranked: list[Match]) -> list[Match]:
    """Top N. Careers named in the goal are always included, and lead as 'Plan A' when they fit reasonably well."""
    if not ranked:
        return []
    named = [m for m in ranked if m.goal][:TOP_N]
    rest = [m for m in ranked if m not in named][: TOP_N - len(named)]
    best = ranked[0].score
    lead = [m for m in named if m.score >= best - GOAL_PIN_MARGIN]
    others = sorted([m for m in named if m not in lead] + rest, key=lambda m: (-m.score, m.career.title))
    return lead + others


# ============================================================================ explanations
def _label_list(items: list[str]) -> str:
    return items[0] if len(items) == 1 else ", ".join(items[:-1]) + " and " + items[-1]


def _route_text(profile: UserProfile, path: Path) -> str:
    names = [resolve(s).name for s in path.steps]
    if not names:
        return "you already have the qualification it needs"
    return " → ".join(names) + f" (about {_years(path.years)} from now)"


def _years(years: float) -> str:
    return f"{years:g} year" + ("" if years == 1 else "s")


def _reasons(profile: UserProfile, m: Match) -> list[str]:
    career, f = m.career, m.factors
    reasons: list[str] = []
    if m.goal:
        reasons.append("You named this in your goal, so it is always part of your plan.")
    if f.get("domain", 0) >= SECONDARY_DOMAIN_FIT:
        reasons.append(f"It is in {DOMAINS[career.domains[0]]}, a field you said you want.")
    if f.get("activity", 0) >= STRONG_FIT:
        enjoyed = [ACTIVITIES[a].lower() for a in profile.activities
                   if set(ACTIVITY_RIASEC[a]) & set(career.riasec[:2])][:2]
        letters = _label_list([RIASEC_LABELS[x] for x in career.riasec[:2]])
        reasons.append(f"The day-to-day work is {letters}" + (f", and you enjoy {_label_list(enjoyed)}." if enjoyed
                                                               else "."))
    strong = [f"{SKILLS[s]} ({profile.rating(s)}/5)" for s, need in career.needs.items() if profile.rating(s) >= need]
    if strong:
        verb = "meets" if len(strong) == 1 else "meet"
        reasons.append(f"Your {_label_list(strong[:3])} already {verb} what this work needs.")
    delivered = [PRIORITIES[p].split(" (")[0].lower() for p in profile.priorities
                 if (p == "salary" and career.salary >= 4) or career.values.get(p, 0) >= STRONG_FIT + 0.1
                 or (p == "early_earning" and m.path.years <= EARLY_EARNING_YEARS[0][0])]
    if delivered:
        reasons.append(f"It delivers on what matters to you: {_label_list(delivered)}.")
    if f.get("environment", 0) > 0:
        places = [ENVIRONMENTS[e].lower() for e in career.environments if e in profile.environments]
        reasons.append(f"You would work in your preferred setting ({places[0]}).")
    if m.path.continues:
        reasons.append(f"It builds directly on your {_current_course_name(profile)}.")
    if len(reasons) < 2:  # noqa: PLR2004 - always explain with at least two concrete reasons
        reasons.append(f"Route from here: {_route_text(profile, m.path)}; growth outlook is {career.growth}.")
    return reasons[:4]


def _caveats(profile: UserProfile, m: Match) -> list[str]:
    path, caveats = m.path, []
    limit = STUDY_YEAR_LIMITS[profile.study_years]
    if path.years > limit:
        caveats.append(f"Needs about {_years(path.years)} of study, more than your "
                       f"'{STUDY_YEARS[profile.study_years].lower()}' preference.")
    if (profile.budget, path.cost) in BUDGET_PENALTY and BUDGET_PENALTY[(profile.budget, path.cost)] > 0.02:  # noqa: PLR2004
        caveats.append("Private colleges for this route are expensive: target government seats, "
                       "scholarships or education loans.")
    exams = [resolve(s).entrance for s in path.steps if resolve(s).competitive == 2]  # noqa: PLR2004
    if exams:
        note = (" With your current marks, plan for serious preparation and keep a backup option."
                if profile.marks in ("60_75", "below_60") else "")
        caveats.append(f"Admission through {exams[0]} is highly competitive.{note}")
    big = [g for g in skill_gaps(profile, m.career) if g["need"] - g["have"] >= 2]  # noqa: PLR2004
    if big:
        caveats.append(f"{big[0]['label']} needs to grow from {big[0]['have']}/5 to {big[0]['need']}/5.")
    if profile.domains and m.factors.get("domain") == 0.0:
        caveats.append("Outside the fields you picked, but it matches how you like to work and your strengths.")
    return caveats


def skill_gaps(profile: UserProfile, career: Career) -> list[dict[str, Any]]:
    gaps = [{"skill": s, "label": SKILLS[s], "have": profile.rating(s), "need": need}
            for s, need in career.needs.items() if profile.rating(s) < need]
    return sorted(gaps, key=lambda g: (g["have"] - g["need"], g["label"]))


# ============================================================================ future plan
def _current_course_name(profile: UserProfile) -> str:
    if not profile.course:
        return LEVELS[profile.level]
    key, options = COURSE_FIELD[profile.level]
    return options[profile.course] + {"group": " (Intermediate)", "branch": " diploma", "trade": " ITI trade",
                                      "degree": ""}[key]


def _when(start: float, end: float) -> str:
    first, last = math.floor(start) + 1, max(math.floor(start) + 1, math.ceil(end))
    return f"Year {first}" if first == last else f"Years {first}–{last}"


def _is_bridge(step: str) -> bool:
    return step in INTER_GROUPS or step in BRIDGE_STEPS


def build_plan(profile: UserProfile, m: Match) -> dict[str, Any]:
    """Year-by-year plan from today to the first job."""
    career, path = m.career, m.path
    steps: list[dict[str, str]] = []
    if path.finish_years:
        steps.append({"when": "Now", "kind": "finish", "title": f"Finish your {_current_course_name(profile)}",
                      "detail": "Good final marks keep every option below open."})
    # Prepare for the course that defines the career, not for a bridge step such as Intermediate or open schooling.
    defining = [s for s in path.steps if not _is_bridge(s)]
    first_prep = next((resolve(s).prep for s in defining if resolve(s).prep), "")
    steps.append({"when": "This year", "kind": "prepare", "title": "Start preparing now",
                  "detail": first_prep or career.starter})
    t = path.finish_years
    exams: list[str] = []
    for step in path.steps:
        course = resolve(step)
        detail = f"About {_years(course.years)}."
        if course.entrance:
            detail = f"{'Entrance' if course.is_exam else 'Admission'}: {course.entrance}. " + detail
            if course.is_exam and course.entrance not in exams:
                exams.append(course.entrance)
        if step in INTER_GROUPS and any(r and r[0] == WILDCARD_INTER for r in career.routes):
            detail += " Any group works for this career; this one suits your strongest subjects."
        steps.append({"when": _when(t, t + course.years), "kind": "course", "title": course.name, "detail": detail})
        t += course.years
    steps.append({"when": f"Around year {max(1, math.ceil(t))}" if t else "Now", "kind": "job",
                  "title": f"Start work as {career.entry_role}",
                  "detail": f"Indicative starting pay in India: {career.salary_band}."})
    return {"total_years": path.years, "route": [resolve(s).name for s in path.steps], "route_ids": list(path.steps),
            "exams": exams,
            "try_it": career.starter, "steps": steps}


# ============================================================================ assembly
def _match_dict(profile: UserProfile, m: Match) -> dict[str, Any]:
    return {
        "id": m.career.id,
        "title": m.career.title,
        "domain": m.career.domains[0],
        "domain_label": DOMAINS[m.career.domains[0]],
        "score": round(m.score * 100),
        "named_in_goal": m.goal,
        "factors": m.factors,
        "reasons": m.reasons,
        "caveats": m.caveats,
        "skill_gaps": skill_gaps(profile, m.career),
        "salary_band": m.career.salary_band,
        "growth": m.career.growth,
        "entry_role": m.career.entry_role,
        "plan": build_plan(profile, m),
    }


def next_options(profile: UserProfile, ranked: list[Match]) -> list[dict[str, Any]]:
    """The immediate choices after the current stage, with the careers each one leads to."""
    options: dict[str, dict[str, Any]] = {}
    for m in ranked[:NEXT_OPTIONS_POOL]:
        step = m.path.steps[0] if m.path.steps else ""
        course = resolve(step) if step else None
        option = options.setdefault(step, {
            "id": step or "job",
            "name": course.name if course else "Look for a job now",
            "years": course.years if course else 0,
            "entrance": course.entrance if course else "",
            "leads_to": [],
            "best_score": round(m.score * 100),
        })
        option["leads_to"].append(m.career.title)
    return list(options.values())[:MAX_NEXT_OPTIONS]


def by_field(profile: UserProfile, ranked: list[Match]) -> list[dict[str, Any]]:
    """Best careers in each field the student chose (or the strongest fields if none chosen)."""
    fields = list(profile.domains)
    if not fields:
        for m in ranked:
            if m.career.domains[0] not in fields:
                fields.append(m.career.domains[0])
            if len(fields) == TOP_N:
                break
    groups = []
    for domain in fields:
        best = [m for m in ranked if domain in m.career.domains][:2]
        groups.append({"domain": domain, "label": DOMAINS[domain],
                       "careers": [{"id": m.career.id, "title": m.career.title, "score": round(m.score * 100)}
                                   for m in best]})
    return groups


def goal_check(profile: UserProfile, ranked: list[Match]) -> list[dict[str, Any]]:
    """Honest feedback when a career named in the goal can't be reached from the current path."""
    reachable = {m.career.id for m in ranked}
    notes = []
    for cid in goal_mentions(profile.goal):
        if cid in reachable:
            continue
        career = CAREERS_BY_ID[cid]
        route = " → ".join(resolve(s).name for s in career.routes[0])
        similar = [m.career.title for m in ranked if set(m.career.domains) & set(career.domains)][:2]
        notes.append({"id": cid, "title": career.title,
                      "message": f"{career.title} needs this route: {route}. That isn't open from your "
                                 f"{_current_course_name(profile)} without starting again.",
                      "alternatives": similar})
    return notes


def _profile_summary(profile: UserProfile) -> dict[str, Any]:
    code = riasec_code(profile.activities)
    top_skills = sorted(SKILLS, key=lambda s: -profile.rating(s))[:3]
    return {
        "stage": _current_course_name(profile) + (" (studying)" if profile.status == "studying" else ""),
        "personality_code": code,
        "personality": _label_list([RIASEC_LABELS[c] for c in code[:2]]) if code else "",
        "strengths": [f"{SKILLS[s]} ({profile.rating(s)}/5)" for s in top_skills],
        "fields": [DOMAINS[d] for d in profile.domains],
        "limits": f"{STUDY_YEARS[profile.study_years]}; {BUDGETS[profile.budget].split(' –')[0].lower()} budget; "
                  f"marks: {MARKS[profile.marks].lower()}",
    }


def _follow_ups(profile: UserProfile, matches: list[dict[str, Any]]) -> list[str]:
    questions = []
    if not profile.domains:
        questions.append("Which fields excite you most? Pick up to four so I can compare them.")
    if not profile.activities:
        questions.append("What do you actually enjoy doing in your free time? Pick the activities that fit.")
    if not profile.priorities:
        questions.append("What matters most to you in a job: salary, security, creativity or helping people?")
    if profile.marks == "unknown" and any(m["plan"]["exams"] for m in matches):
        questions.append("Roughly what marks do you score? It changes how hard the entrance exams will feel.")
    return questions


def suggested_questions(matches: list[dict[str, Any]]) -> list[str]:
    if not matches:
        return []
    top = matches[0]["title"]
    questions = [f"What should I do this year to become a {top}?", "Which entrance exams do I need, and when?"]
    if len(matches) > 1:
        questions.append(f"Compare {top} and {matches[1]['title']}")
    questions.append(f"What does a {top} earn and how does it grow?")
    return questions


def _confidence(profile: UserProfile, ranked: list[Match]) -> str:
    signals = sum((bool(profile.domains), bool(profile.activities), bool(profile.priorities),
                   bool(goal_mentions(profile.goal))))
    if signals >= 3 and ranked and ranked[0].score >= 0.6:  # noqa: PLR2004
        return "high"
    return "medium" if signals >= 2 else "low"  # noqa: PLR2004


def assess(profile: UserProfile) -> dict[str, Any]:
    """Rank careers and build the full plan for a profile (JSON-ready)."""
    summary = _profile_summary(profile)
    if not profile.domains and not profile.activities and not goal_mentions(profile.goal):
        return {"status": "needs_more_info", "confidence": "low", "profile_summary": summary, "matches": [],
                "next_options": [], "by_field": [], "goal_check": [], "suggested_questions": [],
                "follow_up_questions": _follow_ups(profile, [])}
    ranked = rank(profile)
    matches = [_match_dict(profile, m) for m in top_matches(ranked)]
    return {
        "status": "ok",
        "confidence": _confidence(profile, ranked),
        "profile_summary": summary,
        "matches": matches,
        "next_options": next_options(profile, ranked),
        "by_field": by_field(profile, ranked),
        "goal_check": goal_check(profile, ranked),
        "follow_up_questions": _follow_ups(profile, matches),
        "suggested_questions": suggested_questions(matches),
    }


def what_if(profile: UserProfile, scenario: UserProfile) -> dict[str, Any]:
    """Compare the top careers before and after changing study years, budget or marks."""
    before, after = top_matches(rank(profile)), top_matches(rank(scenario))
    after_all = {m.career.id: m for m in rank(scenario)}
    rows = []
    for m in before:
        new = after_all.get(m.career.id)
        rows.append({"id": m.career.id, "title": m.career.title, "score_before": round(m.score * 100),
                     "score_after": round(new.score * 100) if new else 0,
                     "years_before": m.path.years, "years_after": new.path.years if new else None})
    new_entries = [{"id": m.career.id, "title": m.career.title, "score": round(m.score * 100)}
                   for m in after if m.career.id not in {b.career.id for b in before}]
    changes = [{"field": f, "before": getattr(profile, f), "after": getattr(scenario, f)}
               for f in WHAT_IF_FIELDS if getattr(profile, f) != getattr(scenario, f)]
    if after[0].career.id != before[0].career.id:
        insight = f"With these changes, {after[0].career.title} overtakes {before[0].career.title} as your best fit."
    else:
        insight = f"{before[0].career.title} stays your best fit."
    return {"changes": changes, "rows": rows, "new_entries": new_entries, "insight": insight}


__all__ = ["COURSES", "WHAT_IF_FIELDS", "assess", "best_group", "goal_mentions", "paths_for", "rank",
           "riasec_code", "score_career", "skill_gaps", "what_if"]
