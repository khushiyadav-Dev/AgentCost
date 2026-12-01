"""Tests for AgentCost — cost math, the gateway contract, and the dashboard."""

import pytest
from fastapi.testclient import TestClient

import app as app_module
import db
import pricing


@pytest.fixture(scope="session")
def client():
    db.init_db()
    return TestClient(app_module.app)


# ------------------------------------------------------------------ cost math
def test_cost_of_a_million_prompt_tokens():
    # gpt-4o is $2.50 per 1M prompt tokens
    assert pricing.cost_usd("gpt-4o", 1_000_000, 0) == pytest.approx(2.50)


def test_cost_counts_prompt_and_completion_separately():
    # gpt-4o-mini: $0.15 in / $0.60 out per 1M
    assert pricing.cost_usd("gpt-4o-mini", 1_000_000, 1_000_000) == pytest.approx(0.75)


def test_cheap_model_is_cheaper_than_expensive_one():
    cheap = pricing.cost_usd("gpt-4o-mini", 10_000, 2_000)
    pricey = pricing.cost_usd("gpt-4o", 10_000, 2_000)
    assert pricey > cheap * 10


def test_unknown_model_falls_back_to_default():
    assert pricing.cost_usd("some-future-model", 1_000, 1_000) == 0.0


def test_estimate_tokens_is_roughly_chars_over_four():
    assert pricing.estimate_tokens("a" * 400) == 100
    assert pricing.estimate_tokens("") == 1


# ------------------------------------------------------------------- gateway
def test_chat_returns_a_response_and_logs_the_call(client):
    before = db.totals()["calls"]
    r = client.post("/v1/chat", json={
        "prompt": "Summarise this support ticket",
        "agent": "support-bot", "user_id": "u_101", "task": "ticket-triage",
    })
    assert r.status_code == 200
    body = r.json()
    assert "response" in body and body["tokens"]["prompt"] > 0
    assert db.totals()["calls"] == before + 1


def test_chat_rejects_empty_prompt(client):
    r = client.post("/v1/chat", json={"prompt": "   "})
    assert r.status_code == 400


def test_chat_tags_are_stored_and_aggregated(client):
    client.post("/v1/chat", json={
        "prompt": "hello there", "agent": "test-agent-xyz",
        "user_id": "u_999", "task": "unit-test",
    })
    agents = {a["name"] for a in db.breakdown("agent")}
    tasks = {t["name"] for t in db.breakdown("task")}
    assert "test-agent-xyz" in agents
    assert "unit-test" in tasks


def test_budget_flag_appears_when_spend_is_over_limit(client, monkeypatch):
    monkeypatch.setattr(app_module, "BUDGET_USD", -1.0)   # force "over budget"
    r = client.post("/v1/chat", json={"prompt": "hi", "agent": "a", "task": "t"})
    assert r.json()["over_budget"] is True


# ------------------------------------------------------------------- reporting
def test_stats_endpoint_shape(client):
    r = client.get("/api/stats")
    assert r.status_code == 200
    data = r.json()
    for key in ("totals", "budget_usd", "by_agent", "by_task", "by_model", "daily", "recent"):
        assert key in data


def test_dashboard_renders(client):
    r = client.get("/dashboard")
    assert r.status_code == 200
    assert "AgentCost" in r.text
    assert "Spend by agent" in r.text


def test_root_redirects_to_dashboard(client):
    r = client.get("/", follow_redirects=False)
    assert r.status_code in (302, 307)
    assert r.headers["location"] == "/dashboard"


# ------------------------------------------------------- health, users, keys
def test_healthz(client):
    r = client.get("/healthz")
    assert r.status_code == 200
    assert r.json()["status"] == "ok"


def test_users_page_lists_users(client):
    r = client.get("/users")
    assert r.status_code == 200
    assert "Users" in r.text


def test_user_detail_page(client):
    client.post("/v1/chat", json={"prompt": "hi", "agent": "a1",
                                  "user_id": "u_page_test", "task": "t1"})
    r = client.get("/users/u_page_test")
    assert r.status_code == 200
    assert "u_page_test" in r.text


def test_create_and_revoke_key(client):
    r = client.post("/keys", data={"label": "test-key"}, follow_redirects=False)
    assert r.status_code == 303
    assert "created=ac_" in r.headers["location"]
    keys = db.list_keys()
    assert any(k["label"] == "test-key" for k in keys)

    key = keys[0]["key"]
    r = client.post("/keys/revoke", data={"key": key}, follow_redirects=False)
    assert r.status_code == 303
    assert db.get_key(key) is None


# ------------------------------------------------------------------- export
def test_export_calls_csv(client):
    r = client.get("/export/calls.csv")
    assert r.status_code == 200
    assert "text/csv" in r.headers["content-type"]
    first = r.text.splitlines()[0]
    assert first.startswith("id,ts,agent,user_id,task,model")


def test_export_summary_csv(client):
    r = client.get("/export/summary.csv")
    assert r.status_code == 200
    assert r.text.splitlines()[0] == "agent,calls,tokens,spend_usd"


# --------------------------------------------------------------------- auth
def test_key_required_when_enforced(client, monkeypatch):
    monkeypatch.setattr(app_module.auth, "REQUIRE_KEY", True)
    app_module.auth.reset()

    r = client.post("/v1/chat", json={"prompt": "hi"})
    assert r.status_code == 401

    key = db.create_key("enforced-test")
    r = client.post("/v1/chat", json={"prompt": "hi"}, headers={"X-API-Key": key})
    assert r.status_code == 200


def test_invalid_key_is_rejected(client, monkeypatch):
    monkeypatch.setattr(app_module.auth, "REQUIRE_KEY", True)
    app_module.auth.reset()
    r = client.post("/v1/chat", json={"prompt": "hi"}, headers={"X-API-Key": "ac_nope"})
    assert r.status_code == 401


def test_rate_limit_returns_429(client, monkeypatch):
    monkeypatch.setattr(app_module.auth, "RATE_LIMIT", 2)
    monkeypatch.setattr(app_module.auth, "REQUIRE_KEY", False)
    app_module.auth.reset()
    codes = [client.post("/v1/chat", json={"prompt": "hi"}).status_code for _ in range(4)]
    assert 429 in codes
    app_module.auth.reset()
