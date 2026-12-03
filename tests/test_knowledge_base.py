"""Knowledge-base loading: bad data fails fast at start-up with a message that names the problem."""
import json

import pytest

from app import careers, courses
from app.profile import parse_profile

VALID_COURSE = {"id": "x", "name": "X", "level": 2, "years": 3}


def _career(**overrides):
    raw = {"id": "test_career", "title": "Test", "domains": ["tech"], "riasec": "IRC", "needs": {"maths": 3},
           "environments": ["office"], "routes": [["inter_mpc", "btech_cse"]], "salary": 3, "salary_band": "₹3 LPA",
           "growth": "high", "entry_role": "Trainee", "starter": "Start.", "keywords": ["test"]}
    return {**raw, **overrides}


def test_valid_course_loads():
    assert courses._validate(VALID_COURSE).years == 3


@pytest.mark.parametrize("bad", [{"level": 4}, {"cost": "free"}, {"years": 0}, {"competitive": 5}])
def test_invalid_course_is_rejected(bad):
    with pytest.raises(ValueError, match="Invalid course definition: x"):
        courses._validate({**VALID_COURSE, **bad})


def test_step_lookup_understands_wildcards_and_lateral_entry():
    assert courses.is_known_step("degree:any") and courses.is_known_step("btech_cse@lateral")
    assert not courses.is_known_step("btech_space") and not courses.is_known_step("btech_space@lateral")
    assert courses.base_step("btech_cse@lateral") == "btech_cse"
    assert courses.is_bridge("inter_bipc") and courses.is_bridge("nios_12") and not courses.is_bridge("mbbs")


def test_valid_career_builds():
    career = careers._build(_career())
    assert career.routes == (("inter_mpc", "btech_cse"),) and career.values == {}


@pytest.mark.parametrize("bad, problem", [
    ({"domains": ["space"]}, "domains"),
    ({"domains": []}, "domains"),
    ({"riasec": "XYZ"}, "riasec"),
    ({"needs": {"maths": 9}}, "needs"),
    ({"needs": {"juggling": 3}}, "needs"),
    ({"environments": ["moon"]}, "environments"),
    ({"values": {"creativity": 2}}, "values"),
    ({"preferred_groups": ["inter_xyz"]}, "preferred_groups"),
    ({"salary": 9}, "salary"),
    ({"routes": []}, "routes"),
    ({"keywords": []}, "keywords"),
    ({"routes": [["inter_mpc", "btech_space"]]}, "unknown course 'btech_space'"),
])
def test_invalid_career_is_rejected_with_reason(bad, problem):
    with pytest.raises(ValueError, match=f"Invalid career 'test_career': .*{problem}"):
        careers._build(_career(**bad))


def test_duplicate_career_ids_are_rejected(tmp_path, monkeypatch):
    data = tmp_path / "careers.json"
    data.write_text(json.dumps([_career(), _career()]), encoding="utf-8")
    monkeypatch.setattr(careers, "DATA_FILE", data)
    with pytest.raises(ValueError, match="Duplicate career ids"):
        careers._load()


def test_shipped_data_is_consistent():
    assert len(careers.CAREERS) == len(careers.CAREERS_BY_ID) >= 50
    assert all(courses.is_known_step(step) for c in careers.CAREERS for route in c.routes for step in route)


@pytest.mark.parametrize("raw, label", [
    ({"level": "class10"}, "Class 10"),
    ({"level": "intermediate", "group": "inter_bipc"}, "(Intermediate)"),
    ({"level": "diploma", "branch": "dip_cse"}, " diploma"),
    ({"level": "iti", "trade": "iti_electrician"}, " ITI trade"),
])
def test_course_label_names_the_current_stage(raw, label):
    assert label in parse_profile(raw).course_label
