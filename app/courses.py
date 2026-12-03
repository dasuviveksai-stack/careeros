"""Education pathway catalogue: every qualification a career route can pass through.

The data lives in ``data/courses.json``. Course levels:
  1 = after Class 10 (Intermediate, Diploma, ITI, open schooling)
  2 = after Intermediate or Diploma (degrees and professional courses)
  3 = after a degree (postgraduate courses, competitive exams, certifications)

Route steps are course ids, plus two wildcards (``inter:any``, ``degree:any``) and a lateral-entry suffix
(``btech_cse@lateral`` = join the 2nd year of B.Tech after a diploma).
"""
from __future__ import annotations

import json
from dataclasses import dataclass
from functools import cache
from pathlib import Path
from typing import Any

from .vocab import INTER_GROUPS

DATA_FILE = Path(__file__).parent / "data" / "courses.json"

WILDCARD_INTER = "inter:any"
WILDCARD_DEGREE = "degree:any"
LATERAL_SUFFIX = "@lateral"
OPEN_SCHOOL_12 = "nios_12"
BRIDGE_STEPS = frozenset({OPEN_SCHOOL_12, WILDCARD_INTER, WILDCARD_DEGREE})  # steps that only unlock the next course

AFTER_CLASS_10, AFTER_SCHOOL, AFTER_DEGREE = 1, 2, 3
COSTS = ("low", "medium", "high")
OPEN_ADMISSION, ENTRANCE_EXAM, HIGHLY_COMPETITIVE = 0, 1, 2
EXAM_WORDS = ("exam", "entrance", "cet", "neet", "jee", "clat", "nata", "ucee", "ibps", "upsc")


@dataclass(frozen=True)
class Course:
    """One qualification: how long it takes, how you get in, what it costs and how to prepare."""

    id: str
    name: str
    level: int
    years: float
    entrance: str = ""
    cost: str = "low"
    competitive: int = OPEN_ADMISSION
    prep: str = ""

    @property
    def is_exam(self) -> bool:
        """True when entry needs a written exam (not just merit, a portfolio, an interview or open admission)."""
        return self.competitive > OPEN_ADMISSION or any(word in self.entrance.lower() for word in EXAM_WORDS)


def _validate(raw: dict[str, Any]) -> Course:
    course = Course(**raw)
    valid = (course.level in (AFTER_CLASS_10, AFTER_SCHOOL, AFTER_DEGREE) and course.cost in COSTS
             and course.years > 0 and course.competitive in (OPEN_ADMISSION, ENTRANCE_EXAM, HIGHLY_COMPETITIVE))
    if not valid:
        raise ValueError(f"Invalid course definition: {course.id}")
    return course


def _load() -> dict[str, Course]:
    courses = [_validate(raw) for raw in json.loads(DATA_FILE.read_text(encoding="utf-8"))]
    return {course.id: course for course in courses}


COURSES: dict[str, Course] = _load()

WILDCARDS: dict[str, Course] = {
    WILDCARD_INTER: Course(WILDCARD_INTER, "Intermediate (any group)", AFTER_CLASS_10, 2,
                           prep="Pick the Intermediate group whose subjects you enjoy most: every group works here."),
    WILDCARD_DEGREE: Course(WILDCARD_DEGREE, "Any bachelor's degree", AFTER_SCHOOL, 3,
                            prep="Choose a degree you enjoy; your marks and consistency matter more than the name."),
}


def base_step(step: str) -> str:
    """The course id behind a route step, without the lateral-entry suffix."""
    return step.removesuffix(LATERAL_SUFFIX)


def is_known_step(step: str) -> bool:
    """True for a course id, a wildcard, or a lateral-entry variant of a course."""
    return step in WILDCARDS or base_step(step) in COURSES


def is_bridge(step: str) -> bool:
    """Steps that only unlock the next course (an Intermediate group, open schooling or a wildcard)."""
    return step in INTER_GROUPS or step in BRIDGE_STEPS


@cache
def resolve(step: str) -> Course:
    """The Course for a route step, including wildcards and lateral-entry variants."""
    if step in WILDCARDS:
        return WILDCARDS[step]
    if not step.endswith(LATERAL_SUFFIX):
        return COURSES[step]
    base = COURSES[base_step(step)]
    name, years = f"{base.name} (lateral entry, 2nd year)", base.years - 1
    if base.level == AFTER_CLASS_10:  # ITI -> diploma, 2nd year
        return Course(step, name, base.level, years, "ITI lateral entry (state polytechnic)", base.cost,
                      prep="Revise your ITI trade theory and apply for lateral entry at a government polytechnic.")
    return Course(step, name, base.level, years, "ECET / lateral entry exam", base.cost,
                  prep="Solve ECET (lateral entry) papers: maths, physics, chemistry and your diploma branch subjects.")
