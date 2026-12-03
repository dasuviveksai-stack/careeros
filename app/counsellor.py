"""Offline counsellor: keeps the assistant useful without an API key, network or quota.

Answers are assembled only from the engine result, so they stay grounded in the same facts Gemini sees.
"""
from __future__ import annotations

from typing import Any, Callable

Result = dict[str, Any]
Handler = Callable[[Result, Result], str]


def fallback_summary(result: dict[str, Any]) -> str:
    """A templated summary of the engine result, used when Gemini is unavailable."""
    if result["status"] != "ok":
        return ("I need a little more information to plan well. "
                "Answer the questions below and build your plan again.")
    top, others = result["matches"][0], result["matches"][1:]
    plan = top["plan"]
    prepare = next(s for s in plan["steps"] if s["kind"] == "prepare")
    text = [f"Your strongest match is {top['title']} in {top['domain_label']} ({top['score']}/100).",
            top["reasons"][0]]
    if plan["route"]:
        text.append(f"Your route: {' then '.join(plan['route'])}, about {plan['total_years']:g} years of study.")
    if others:
        text.append("Also worth exploring: " + ", ".join(f"{m['title']} ({m['domain_label']}, {m['score']})"
                                                       for m in others) + ".")
    text.extend(note["message"] for note in result.get("goal_check", []))
    if top["skill_gaps"]:
        gap = top["skill_gaps"][0]
        text.append(f"Biggest gap to close: {gap['label']} ({gap['have']}/5, aim for {gap['need']}/5).")
    text.append(f"This year: {prepare['detail']}")
    return " ".join(text)


def _focus_match(result: dict[str, Any], lower: str) -> dict[str, Any]:
    """The match the user is asking about (by title), defaulting to the top match."""
    matches: list[Result] = result["matches"]
    return next((m for m in matches if m["title"].lower() in lower or m["id"].replace("_", " ") in lower),
                matches[0])


def _compare(result: dict[str, Any], focus: dict[str, Any]) -> str:
    if len(result["matches"]) < 2:  # noqa: PLR2004
        return _why(result, focus)
    a, b = result["matches"][0], result["matches"][1]
    return (f"{a['title']} ({a['domain_label']}) scores {a['score']} vs {b['score']} for {b['title']} "
            f"({b['domain_label']}). Study time from now: ~{a['plan']['total_years']:g} vs "
            f"~{b['plan']['total_years']:g} years; starting pay {a['salary_band']} vs {b['salary_band']} "
            f"(indicative). {a['title']} leads because: {a['reasons'][0]}")


def _salary(result: dict[str, Any], _focus: dict[str, Any]) -> str:
    return " ".join(f"{m['title']}: {m['salary_band']} (indicative entry level, India)." for m in result["matches"])


def _first_step(_result: dict[str, Any], focus: dict[str, Any]) -> str:
    step = next(s for s in focus["plan"]["steps"] if s["kind"] == "prepare")
    return f"For {focus['title']}, this year: {step['detail']}"


def _exams(_result: dict[str, Any], focus: dict[str, Any]) -> str:
    exams = focus["plan"]["exams"]
    if not exams:
        return f"{focus['title']} has no major entrance exam on your route: admission is mostly on merit."
    return f"Entrance exams on your route to {focus['title']}: " + "; ".join(exams) + "."


def _route(_result: dict[str, Any], focus: dict[str, Any]) -> str:
    steps = " ".join(f"{s['when']}: {s['title']}." for s in focus["plan"]["steps"])
    return f"Your plan for {focus['title']} (about {focus['plan']['total_years']:g} years of study): {steps}"


def _options(result: dict[str, Any], _focus: dict[str, Any]) -> str:
    return "Your options after your current stage: " + " ".join(
        f"{o['name']} leads to {', '.join(o['leads_to'][:3])}." for o in result["next_options"])


def _gaps(_result: dict[str, Any], focus: dict[str, Any]) -> str:
    gaps = ", ".join(f"{g['label']} ({g['have']}/5 to {g['need']}/5)" for g in focus["skill_gaps"])
    return f"Skills to build for {focus['title']}: {gaps or 'none, you already meet the core levels'}."


def _why(_result: dict[str, Any], focus: dict[str, Any]) -> str:
    return f"{focus['title']} fits because: " + " ".join(focus["reasons"])


# Ordered intent table: the first intent whose keywords appear in the message answers it.
INTENTS: tuple[tuple[tuple[str, ...], Handler], ...] = (
    (("compare", " vs", "versus", "differ", "better"), _compare),
    (("salary", "pay", "earn", "money", "lpa"), _salary),
    (("exam", "entrance", "neet", "jee", "clat", "eapcet", "cuet"), _exams),
    (("option", "after", "choose", "which course", "group", "branch"), _options),
    (("this year", "first", "start", "begin", "now", "today"), _first_step),
    (("route", "plan", "path", "years", "long", "time", "step"), _route),
    (("skill", "learn", "gap", "improve", "weak"), _gaps),
    (("why", "fit", "reason", "suit"), _why),
)


def fallback_chat(result: dict[str, Any], message: str) -> str:
    """Intent-matched answers built only from the engine result (no API key needed)."""
    if result["status"] != "ok":
        return fallback_summary(result)
    lower = message.lower()
    focus = _focus_match(result, lower)
    for keywords, handler in INTENTS:
        if any(k in lower for k in keywords):
            return handler(result, focus)
    return (f"Your top match is {result['matches'][0]['title']}. Ask me about entrance exams, your year-by-year "
            "plan, options after your current stage, salaries, skills to build, comparisons or why a career fits.")
