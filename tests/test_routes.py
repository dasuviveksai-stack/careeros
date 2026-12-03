from app import create_app
from app.cache import TTLCache, make_key
from app.config import Config
from app.gemini import GeminiClient, GeminiError
from app.ratelimit import RateLimiter


class StubGemini(GeminiClient):
    def __init__(self, reply="AI says hi", fail=False):
        super().__init__("key", "model")
        self.reply, self.fail, self.calls = reply, fail, 0

    def generate(self, contents, max_tokens=500):
        self.calls += 1
        if self.fail:
            raise GeminiError("down")
        return self.reply


def make_client(gemini, capacity=100):
    config = Config(gemini_api_key="key", gemini_model="m", rate_limit_capacity=capacity, rate_limit_refill=0.001)
    return create_app(config, gemini=gemini).test_client()


def test_index_served_with_security_headers(client):
    response = client.get("/")
    assert response.status_code == 200
    assert b"CareerOS" in response.data
    assert "default-src 'self'" in response.headers["Content-Security-Policy"]
    assert response.headers["X-Frame-Options"] == "DENY"


def test_health_and_meta(client):
    health = client.get("/api/health").get_json()
    assert health["status"] == "ok" and health["ai_enabled"] is False and health["version"]
    meta = client.get("/api/meta").get_json()
    assert "inter_bipc" in meta["inter_groups"] and "agri" in meta["domains"] and "maths" in meta["subjects"]
    assert meta["limits"]["domains"] == 4


def test_assess_offline_mode(client, tech_profile):
    response = client.post("/api/assess", json=tech_profile)
    data = response.get_json()
    assert response.status_code == 200
    assert data["status"] == "ok" and data["ai_powered"] is False
    assert data["summary"] and len(data["matches"]) == 3
    assert data["next_options"] and data["by_field"] and data["profile_summary"]["stage"]
    assert response.headers["Cache-Control"] == "no-store"


def test_assess_uses_gemini_and_caches(tech_profile):
    stub = StubGemini()
    client = make_client(stub)
    first = client.post("/api/assess", json=tech_profile).get_json()
    second = client.post("/api/assess", json=tech_profile).get_json()
    assert first["summary"] == "AI says hi" and first["ai_powered"] is True
    assert second == first
    assert stub.calls == 1


def test_assess_falls_back_when_gemini_fails(tech_profile):
    stub = StubGemini(fail=True)
    client = make_client(stub)
    data = client.post("/api/assess", json=tech_profile).get_json()
    assert data["ai_powered"] is False and data["summary"]
    client.post("/api/assess", json=tech_profile)
    assert stub.calls == 2  # failures are not cached


def test_assess_validation_errors(client):
    response = client.post("/api/assess", json={"level": "nope"})
    assert response.status_code == 400
    assert response.get_json()["details"]
    assert client.post("/api/assess", data="not json", content_type="application/json").status_code == 400


def test_body_size_limit(client):
    response = client.post("/api/assess", data="x" * 20000, content_type="application/json")
    assert response.status_code == 413


def test_chat_offline(client, tech_profile):
    response = client.post("/api/chat", json={"profile": tech_profile, "message": "what salary?", "history": []})
    assert response.status_code == 200
    assert "LPA" in response.get_json()["reply"]


def test_chat_with_gemini(tech_profile):
    client = make_client(StubGemini("Learn Python first."))
    data = client.post("/api/chat", json={"profile": tech_profile, "message": "next?"}).get_json()
    assert data == {"reply": "Learn Python first.", "ai_powered": True}


def test_chat_validation(client, tech_profile):
    assert client.post("/api/chat", json={"profile": tech_profile, "message": "  "}).status_code == 400
    too_long = [{"role": "user", "text": "hi"}] * 21
    assert client.post("/api/chat", json={"profile": tech_profile, "message": "hi",
                                          "history": too_long}).status_code == 400
    assert client.post("/api/chat", json={"message": "hi"}).status_code == 400


def test_rate_limit_returns_429(tech_profile):
    client = make_client(StubGemini(), capacity=2)
    codes = [client.post("/api/chat", json={"profile": tech_profile, "message": "hi"}).status_code
             for _ in range(3)]
    assert codes == [200, 200, 429]


def test_unknown_route_returns_json_404(client):
    response = client.get("/api/does-not-exist")
    assert response.status_code == 404
    assert response.get_json()["error"]


def test_ttl_cache_expiry_and_lru():
    now = [0.0]
    cache = TTLCache(maxsize=2, ttl=10, clock=lambda: now[0])
    cache.set("a", 1)
    cache.set("b", 2)
    cache.get("a")
    cache.set("c", 3)  # evicts least recently used "b"
    assert cache.get("b") is None and cache.get("a") == 1
    now[0] = 11
    assert cache.get("a") is None
    assert make_key({"x": 1, "y": 2}) == make_key({"y": 2, "x": 1})


def test_rate_limiter_refills():
    now = [0.0]
    limiter = RateLimiter(capacity=1, refill_per_second=1, clock=lambda: now[0])
    assert limiter.allow("ip") and not limiter.allow("ip")
    now[0] = 1.0
    assert limiter.allow("ip")
    assert limiter.allow("other-ip")
