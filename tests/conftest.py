import pytest

from app import create_app
from app.config import Config
from app.gemini import GeminiClient


@pytest.fixture
def config():
    return Config(gemini_api_key="", gemini_model="test-model", rate_limit_capacity=100, rate_limit_refill=10)


@pytest.fixture
def client(config):
    app = create_app(config, gemini=GeminiClient("", "test-model"))
    app.config["TESTING"] = True
    return app.test_client()


@pytest.fixture
def tech_profile():
    """An Intermediate MPC student who enjoys computers (raw JSON, as the UI sends it)."""
    return {
        "level": "intermediate",
        "status": "studying",
        "group": "inter_mpc",
        "marks": "75_90",
        "domains": ["tech", "engineering"],
        "activities": ["computers", "puzzles"],
        "priorities": ["salary"],
        "environments": ["office", "remote"],
        "skills": {"computers": 5, "maths": 4, "problem_solving": 4, "biology": 2},
        "study_years": "medium",
        "budget": "medium",
        "goal": "",
    }


@pytest.fixture
def bipc_profile():
    return {
        "level": "intermediate",
        "status": "completed",
        "group": "inter_bipc",
        "domains": ["health"],
        "activities": ["helping", "experiments"],
        "skills": {"biology": 5, "chemistry": 4, "empathy": 5},
        "goal": "I want to become a doctor",
    }
