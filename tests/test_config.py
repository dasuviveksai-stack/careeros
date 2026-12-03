import os

from app.config import Config, load_dotenv


def test_load_dotenv_does_not_override_real_env(tmp_path, monkeypatch):
    env = tmp_path / ".env"
    env.write_text("# comment\nCAREEROS_A='from-file'\nCAREEROS_B=file\nnot-a-pair\n", encoding="utf-8")
    monkeypatch.delenv("CAREEROS_A", raising=False)
    monkeypatch.setenv("CAREEROS_B", "real")
    load_dotenv(env)
    assert os.environ["CAREEROS_A"] == "from-file"
    assert os.environ["CAREEROS_B"] == "real"
    monkeypatch.delenv("CAREEROS_A")


def test_config_from_env(monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "abc")
    monkeypatch.setenv("GEMINI_MODEL", "gemini-x")
    config = Config.from_env()
    assert config.gemini_api_key == "abc" and config.gemini_model == "gemini-x"


def test_trusts_proxy_on_vercel(monkeypatch):
    monkeypatch.delenv("TRUST_PROXY", raising=False)
    monkeypatch.setenv("VERCEL", "1")
    assert Config.from_env().trust_proxy
    monkeypatch.delenv("VERCEL")
    assert not Config.from_env().trust_proxy
