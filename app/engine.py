"""Career-planning engine: the single entry point the HTTP layer and the evaluations call.

Pipeline for every career in the knowledge base:
  1. Reachability (pathways.py) – which entry routes are still open from where the student is now.
  2. Fit (scoring.py)           – what they WANT (fields, enjoyed activities via Holland RIASEC codes,
                                  priorities, work setting) and what they KNOW (subject and strength ratings),
                                  minus penalties for routes that are too long, costly or competitive.
  3. Explanation (explain.py)   – reasons, caveats and skill gaps built from the rules that fired.
  4. Plan (planner.py)          – a year-by-year route to the first job and the options after this stage.

The engine is deterministic. Gemini never chooses careers; it only explains this output.
"""
from __future__ import annotations

from typing import Any, TypedDict

from .explain import label_list
from .planner import MatchView, by_field, goal_check, match_view, next_options, percent
from .profile import UserProfile
from .scoring import Match, goal_mentions, rank, riasec_code, top_matches
from .vocab import BUDGETS, DOMAINS, MARKS, RIASEC_LABELS, SKILLS, STUDY_YEARS

WHAT_IF_FIELDS = ("study_years", "budget", "marks")
CONFIDENT_SIGNALS, SOME_SIGNALS = 3, 2
CONFIDENT_SCORE = 0.6
TOP_STRENGTHS = 3


class ProfileSummary(TypedDict):
    """'What you told us', shown back to the student and given to the counsellor."""

    stage: str
    personality_code: str
    personality: str
    strengths: list[str]
    fields: list[str]
    limits: str


def profile_summary(profile: UserProfile) -> ProfileSummary:
    """'What you told us', in words: stage, working style, strengths, fields and limits."""
    code = riasec_code(profile.activities)
    top_skills = sorted(SKILLS, key=lambda s: -profile.rating(s))[:TOP_STRENGTHS]
    budget = BUDGETS[profile.budget].split(" –")[0].lower()
    return ProfileSummary(
        stage=profile.course_label + (" (studying)" if profile.status == "studying" else ""),
        personality_code=code,
        personality=label_list([RIASEC_LABELS[c] for c in code[:2]]) if code else "",
        strengths=[f"{SKILLS[s]} ({profile.rating(s)}/5)" for s in top_skills],
        fields=[DOMAINS[d] for d in profile.domains],
        limits=f"{STUDY_YEARS[profile.study_years]}; {budget} budget; marks: {MARKS[profile.marks].lower()}",
    )


def follow_up_questions(profile: UserProfile, matches: list[MatchView]) -> list[str]:
    """Questions whose answers would sharpen the plan."""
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


def suggested_questions(matches: list[MatchView]) -> list[str]:
    """One-click questions for the counsellor chat."""
    if not matches:
        return []
    top = matches[0]["title"]
    questions = [f"What should I do this year to become a {top}?", "Which entrance exams do I need, and when?"]
    if len(matches) > 1:
        questions.append(f"Compare {top} and {matches[1]['title']}")
    questions.append(f"What does a {top} earn and how does it grow?")
    return questions


def confidence(profile: UserProfile, ranked: list[Match]) -> str:
    """High when the student gave several signals and a career fits clearly; low when they said little."""
    signals = sum((bool(profile.domains), bool(profile.activities), bool(profile.priorities),
                   bool(goal_mentions(profile.goal))))
    if signals >= CONFIDENT_SIGNALS and ranked and ranked[0].score >= CONFIDENT_SCORE:
        return "high"
    return "medium" if signals >= SOME_SIGNALS else "low"


def has_enough_information(profile: UserProfile) -> bool:
    """A field, an activity or a recognisable goal is the minimum needed to recommend anything."""
    return bool(profile.domains or profile.activities or goal_mentions(profile.goal))


def assess(profile: UserProfile) -> dict[str, Any]:
    """Rank careers and build the full plan for a student (JSON-ready)."""
    summary = profile_summary(profile)
    if not has_enough_information(profile):
        return {"status": "needs_more_info", "confidence": "low", "profile_summary": summary, "matches": [],
                "next_options": [], "by_field": [], "goal_check": [], "suggested_questions": [],
                "follow_up_questions": follow_up_questions(profile, [])}
    ranked = rank(profile)
    matches = [match_view(profile, m) for m in top_matches(ranked)]
    return {
        "status": "ok",
        "confidence": confidence(profile, ranked),
        "profile_summary": summary,
        "matches": matches,
        "next_options": next_options(ranked),
        "by_field": by_field(profile, ranked),
        "goal_check": goal_check(profile, ranked),
        "follow_up_questions": follow_up_questions(profile, matches),
        "suggested_questions": suggested_questions(matches),
    }


def what_if(profile: UserProfile, scenario: UserProfile) -> dict[str, Any]:
    """Compare the student's top careers before and after changing study years, budget or marks."""
    ranked_after = rank(scenario)
    before, after = top_matches(rank(profile)), top_matches(ranked_after)
    after_by_id = {m.career.id: m for m in ranked_after}
    rows = []
    for match in before:
        new = after_by_id.get(match.career.id)
        rows.append({"id": match.career.id, "title": match.career.title, "score_before": percent(match.score),
                     "score_after": percent(new.score) if new else 0,
                     "years_before": match.path.years, "years_after": new.path.years if new else None})
    before_ids = {m.career.id for m in before}
    new_entries = [{"id": m.career.id, "title": m.career.title, "score": percent(m.score)}
                   for m in after if m.career.id not in before_ids]
    changes = [{"field": f, "before": getattr(profile, f), "after": getattr(scenario, f)}
               for f in WHAT_IF_FIELDS if getattr(profile, f) != getattr(scenario, f)]
    old_top, new_top = before[0].career, after[0].career
    insight = (f"With these changes, {new_top.title} overtakes {old_top.title} as your best fit."
               if new_top.id != old_top.id else f"{old_top.title} stays your best fit.")
    return {"changes": changes, "rows": rows, "new_entries": new_entries, "insight": insight}
