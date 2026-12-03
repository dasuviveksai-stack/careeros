"""Knowledge-base integrity, benchmark gates (every case >= 98), fuzz invariants, deployment and security."""
import json
import random
import re

import pytest

from app import create_app, engine, scoring, vocab
from app.careers import CAREERS
from app.config import Config
from app.courses import COURSES, resolve
from app.gemini import GeminiClient
from app.profile import COURSE_FIELD, parse_profile
from evals import run_evals

MIN_CASE_SCORE = 98


# --- knowledge base ------------------------------------------------------------------------------------
def test_knowledge_base_covers_every_field_with_valid_data():
    assert len(CAREERS) >= 50
    assert len({c.id for c in CAREERS}) == len(CAREERS)
    for domain in vocab.DOMAINS:
        assert any(c.domains[0] == domain or domain in c.domains for c in CAREERS), domain
    for career in CAREERS:
        assert set(career.domains) <= set(vocab.DOMAINS), career.id
        assert re.fullmatch(r"[RIASEC]{2,3}", career.riasec), career.id
        assert set(career.needs) <= set(vocab.SKILLS) and all(1 <= v <= 5 for v in career.needs.values())
        assert set(career.environments) <= set(vocab.ENVIRONMENTS)
        assert set(career.values) <= set(vocab.PRIORITIES)
        assert set(career.preferred_groups) <= set(vocab.INTER_GROUPS)
        assert career.routes and career.keywords and career.starter and career.salary_band
        for route in career.routes:
            for step in route:
                resolve(step)  # raises KeyError for an unknown course


def test_every_vocab_course_exists_in_catalogue():
    for options in (vocab.INTER_GROUPS, vocab.DIPLOMA_BRANCHES, vocab.ITI_TRADES):
        assert set(options) <= set(COURSES)


def test_every_starting_point_has_open_routes():
    for level in vocab.LEVELS:
        if level not in COURSE_FIELD:
            assert len(scoring.rank(parse_profile({"level": level}))) == len(CAREERS)
            continue
        key, options = COURSE_FIELD[level]
        for course in options:
            assert len(scoring.rank(parse_profile({"level": level, key: course}))) >= 8, (level, course)


# --- benchmark gates -------------------------------------------------------------------------------------
@pytest.mark.parametrize("path", [run_evals.PERSONAS, run_evals.HOLDOUT], ids=["benchmark", "holdout"])
def test_every_persona_scores_at_least_98(path):
    personas = json.loads(path.read_text(encoding="utf-8"))
    rows = [run_evals.evaluate_engine(p) for p in personas]
    failing = [(r["id"], r["score"], r["note"]) for r in rows if r["score"] < MIN_CASE_SCORE]
    assert not failing


def test_benchmark_spans_at_least_20_domains_and_every_stage():
    personas = json.loads(run_evals.PERSONAS.read_text()) + json.loads(run_evals.HOLDOUT.read_text())
    assert len({p["domain"] for p in personas}) >= 20
    assert {p["profile"]["level"] for p in personas} == set(vocab.LEVELS)
    covered = {c for p in personas for c in p["expect_top1"]}
    assert len(covered) >= 45


def test_route_validity_check_catches_backward_routes():
    graduate = parse_profile({"level": "degree", "degree": "bcom"})
    assert not run_evals._route_valid(graduate, {"plan": {"route_ids": ["inter_bipc", "mbbs"]}})
    assert run_evals._route_valid(graduate, {"plan": {"route_ids": ["mba"]}})


def test_eval_flags_wrong_expectation():
    persona = {"id": "x", "domain": "d", "stream": "s", "expect_top1": ["nurse"],
               "profile": {"level": "intermediate", "group": "inter_mpc", "domains": ["tech"],
                           "activities": ["computers"]}}
    row = run_evals.evaluate_engine(persona)
    assert row["score"] < MIN_CASE_SCORE and "top1" in row["note"]


# --- fuzz: invariants for random students ------------------------------------------------------------------
def _random_profile(rng):
    level = rng.choice(list(vocab.LEVELS))
    raw = {
        "level": level, "status": rng.choice(list(vocab.STATUSES)), "marks": rng.choice(list(vocab.MARKS)),
        "domains": rng.sample(list(vocab.DOMAINS), rng.randint(0, 4)),
        "activities": rng.sample(list(vocab.ACTIVITIES), rng.randint(0, 5)),
        "priorities": rng.sample(list(vocab.PRIORITIES), rng.randint(0, 3)),
        "environments": rng.sample(list(vocab.ENVIRONMENTS), rng.randint(0, 2)),
        "skills": {k: rng.randint(1, 5) for k in vocab.SKILLS},
        "study_years": rng.choice(list(vocab.STUDY_YEARS)), "budget": rng.choice(list(vocab.BUDGETS)),
    }
    if level in COURSE_FIELD:
        key, options = COURSE_FIELD[level]
        raw[key] = rng.choice(list(options))
    return parse_profile(raw)


def test_fuzz_random_students_get_valid_explained_plans():
    rng = random.Random(42)  # noqa: S311 - deterministic test data, not security
    winners = set()
    for _ in range(400):
        profile = _random_profile(rng)
        result = engine.assess(profile)
        if result["status"] != "ok":
            continue
        assert result["matches"]
        for match in result["matches"]:
            assert run_evals._route_valid(profile, match)
            assert len(match["reasons"]) >= 2 and 0 <= match["score"] <= 100
            assert match["plan"]["steps"][-1]["kind"] == "job"
        winners.add(result["matches"][0]["id"])
    assert len(winners) >= 35  # recommendations spread across the catalogue, not a few favourites


# --- deployment / security ----------------------------------------------------------------------------
def test_proxy_fix_uses_forwarded_client_ip(tech_profile):
    config = Config("", "m", rate_limit_capacity=1, rate_limit_refill=0.001, trust_proxy=True)
    client = create_app(config, gemini=GeminiClient("", "m")).test_client()
    body = {"profile": tech_profile, "message": "hi"}
    first = client.post("/api/chat", json=body, headers={"X-Forwarded-For": "1.1.1.1"})
    other = client.post("/api/chat", json=body, headers={"X-Forwarded-For": "2.2.2.2"})
    again = client.post("/api/chat", json=body, headers={"X-Forwarded-For": "1.1.1.1"})
    assert (first.status_code, other.status_code, again.status_code) == (200, 200, 429)


def test_hsts_only_over_https(client):
    assert "Strict-Transport-Security" not in client.get("/api/health").headers
    secure = client.get("/api/health", base_url="https://localhost")
    assert "max-age" in secure.headers["Strict-Transport-Security"]


def test_static_assets_are_cacheable(client):
    response = client.get("/static/styles.css")
    assert response.status_code == 200
    assert "max-age=300" in response.headers["Cache-Control"]
    response.close()


def test_what_if_route(client, bipc_profile):
    response = client.post("/api/what-if", json={"profile": bipc_profile, "changes": {"study_years": "short"}})
    assert response.status_code == 200
    assert response.get_json()["changes"][0]["field"] == "study_years"


def test_what_if_route_rejects_bad_input(client, bipc_profile):
    bad_field = {"profile": bipc_profile, "changes": {"level": "degree"}}
    assert client.post("/api/what-if", json=bad_field).status_code == 400
    assert client.post("/api/what-if", json={"profile": bipc_profile, "changes": {}}).status_code == 400
    assert client.post("/api/what-if", json={"profile": bipc_profile,
                                             "changes": {"budget": "huge"}}).status_code == 400
