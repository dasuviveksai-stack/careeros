"""Career knowledge base: 50 careers across 13 fields, each with real Indian entry routes.

The data lives in ``data/careers.json`` and is validated against the vocabularies and the course catalogue
when the module loads, so a bad edit fails fast instead of producing silent wrong advice.

Each career declares:
  * domains      – fields it belongs to (primary first), matched against "which fields interest you?"
  * riasec       – Holland code (most dominant letter first), matched against the activities a student enjoys
  * needs        – subject / strength levels (1-5) that make study and work comfortable
  * environments – where the work happens
  * values       – how well it delivers on security, creativity, helping, abroad and own business (0-1)
  * routes       – ordered course ids from Class 10 onwards (see courses.py), most common route first
Salary bands are indicative entry-level ranges in India.
"""
from __future__ import annotations

import json
import re
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from .courses import is_known_step
from .vocab import DOMAINS, ENVIRONMENTS, INTER_GROUPS, PRIORITIES, SKILLS

DATA_FILE = Path(__file__).parent / "data" / "careers.json"
RIASEC_CODE = re.compile(r"[RIASEC]{2,3}")
RATING_RANGE = range(1, 6)
SALARY_RANGE = range(1, 6)


@dataclass(frozen=True)
class Career:
    """One career and everything the engine needs to match, explain and plan it."""

    id: str
    title: str
    domains: tuple[str, ...]
    riasec: str
    needs: Mapping[str, int]
    environments: tuple[str, ...]
    routes: tuple[tuple[str, ...], ...]
    salary: int
    salary_band: str
    growth: str
    entry_role: str
    starter: str
    values: Mapping[str, float]
    preferred_groups: tuple[str, ...]
    keywords: tuple[str, ...]


def _problems(career: Career) -> list[str]:
    """Every way a career definition disagrees with the vocabularies or the course catalogue."""
    checks = {
        "domains": career.domains and set(career.domains) <= set(DOMAINS),
        "riasec": RIASEC_CODE.fullmatch(career.riasec),
        "needs": career.needs and all(s in SKILLS and v in RATING_RANGE for s, v in career.needs.items()),
        "environments": set(career.environments) <= set(ENVIRONMENTS),
        "values": all(p in PRIORITIES and 0 <= v <= 1 for p, v in career.values.items()),
        "preferred_groups": set(career.preferred_groups) <= set(INTER_GROUPS),
        "salary": career.salary in SALARY_RANGE,
        "routes": bool(career.routes),
        "keywords": bool(career.keywords),
    }
    problems = [name for name, ok in checks.items() if not ok]
    problems += [f"unknown course '{step}'" for route in career.routes for step in route if not is_known_step(step)]
    return problems


def _build(raw: dict[str, Any]) -> Career:
    career = Career(
        id=raw["id"],
        title=raw["title"],
        domains=tuple(raw["domains"]),
        riasec=raw["riasec"],
        needs=dict(raw["needs"]),
        environments=tuple(raw["environments"]),
        routes=tuple(tuple(route) for route in raw["routes"]),
        salary=raw["salary"],
        salary_band=raw["salary_band"],
        growth=raw["growth"],
        entry_role=raw["entry_role"],
        starter=raw["starter"],
        values=dict(raw.get("values", {})),
        preferred_groups=tuple(raw.get("preferred_groups", ())),
        keywords=tuple(raw["keywords"]),
    )
    problems = _problems(career)
    if problems:
        raise ValueError(f"Invalid career '{career.id}': {', '.join(problems)}")
    return career


def _load() -> tuple[Career, ...]:
    careers = tuple(_build(raw) for raw in json.loads(DATA_FILE.read_text(encoding="utf-8")))
    if len({c.id for c in careers}) != len(careers):
        raise ValueError("Duplicate career ids in careers.json")
    return careers


CAREERS: tuple[Career, ...] = _load()
CAREERS_BY_ID: dict[str, Career] = {career.id: career for career in CAREERS}
