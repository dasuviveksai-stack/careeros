import pytest

from app.profile import ValidationError, clean_text, parse_profile
from app.vocab import SKILLS


def test_valid_profile_parses(tech_profile):
    profile = parse_profile(tech_profile)
    assert (profile.level, profile.status, profile.course) == ("intermediate", "studying", "inter_mpc")
    assert profile.domains == ("tech", "engineering")
    assert profile.rating("computers") == 5
    assert profile.rating("drawing") == 3  # unrated skills default to average
    assert set(profile.skills) == set(SKILLS)


def test_class10_needs_no_course_and_ignores_status():
    profile = parse_profile({"level": "class10", "status": "studying"})
    assert profile.course == "" and profile.status == "completed"


def test_working_uses_degree_field():
    profile = parse_profile({"level": "working", "degree": "bcom"})
    assert profile.course == "bcom"


def test_to_dict_round_trips(tech_profile):
    data = parse_profile(tech_profile).to_dict()
    assert data["domains"] == ["tech", "engineering"] and data["course"] == "inter_mpc"


@pytest.mark.parametrize("payload, fragment", [
    ({}, "'level' is required"),
    ({"level": "astronaut"}, "'level' must be one of"),
    ({"level": "intermediate"}, "'group' is required"),
    ({"level": "intermediate", "group": "inter_xyz"}, "'group' must be one of"),
    ({"level": "diploma", "branch": "dip_cse", "status": "maybe"}, "'status' must be one of"),
    ({"level": "class10", "skills": {"hacking": 3}}, "Unknown skill"),
    ({"level": "class10", "skills": {"maths": 9}}, "1 to 5"),
    ({"level": "class10", "skills": {"maths": True}}, "1 to 5"),
    ({"level": "class10", "skills": {"maths": "inf"}}, "1 to 5"),
    ({"level": "class10", "skills": {"maths": [1]}}, "1 to 5"),
    ({"level": "class10", "skills": []}, "'skills' must be an object"),
    ({"level": "class10", "domains": ["aliens"]}, "Unknown domain"),
    ({"level": "class10", "activities": ["flying"]}, "Unknown activity 'flying'"),
    ({"level": "class10", "domains": "tech"}, "must be a list"),
    ({"level": "class10", "domains": [["tech"]]}, "Unknown domain"),        # nested list must not crash
    ({"level": ["class10"]}, "'level' must be one of"),
    ({"level": "class10", "activities": ["fixing", "outdoors", "puzzles", "drawing", "writing", "helping"]},
     "at most 5"),
    ({"level": "class10", "budget": "infinite"}, "'budget'"),
    ({"level": "class10", "study_years": "forever"}, "'study_years'"),
    ({"level": "class10", "marks": "100"}, "'marks'"),
])
def test_invalid_input_rejected(payload, fragment):
    with pytest.raises(ValidationError) as info:
        parse_profile(payload)
    assert any(fragment in e for e in info.value.errors), info.value.errors


def test_non_object_rejected():
    with pytest.raises(ValidationError):
        parse_profile(["not", "a", "dict"])


def test_duplicates_removed_and_goal_cleaned():
    profile = parse_profile({"level": "class10", "domains": ["tech", "tech"], "goal": "  be\x00 a   pilot\n"})
    assert profile.domains == ("tech",)
    assert profile.goal == "be a pilot"


def test_clean_text_strips_control_chars_and_caps_length():
    assert clean_text("  hi\x00\x07   there\n ", 50) == "hi there"
    assert clean_text("x" * 500, 10) == "x" * 10
    assert clean_text(123, 10) == ""
