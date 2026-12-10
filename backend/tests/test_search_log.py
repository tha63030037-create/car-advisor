import os
import sys

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))
os.environ.setdefault("FEEDBACK_DATABASE_URL", "sqlite:///./test_feedback.db")
os.environ.setdefault("FEEDBACK_ADMIN_KEY", "test-secret-key")

import pytest
from fastapi.testclient import TestClient

from app.feedback_db import Base, engine, resolve_database_url
from app.main import app

client = TestClient(app)
KEY = {"X-API-Key": os.environ["FEEDBACK_ADMIN_KEY"]}
CRIT = {"budget": 900000, "lifestyles": ["city"], "payment": "cash"}


@pytest.fixture(autouse=True)
def fresh_db():
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)
    yield
    Base.metadata.drop_all(bind=engine)
    engine.dispose()


def test_url_resolution():
    assert resolve_database_url({}) == "sqlite:///./feedback.db"
    assert resolve_database_url({"DATABASE_URL": "postgres://u:p@h/db"}) == "postgresql+psycopg://u:p@h/db"
    assert resolve_database_url({"POSTGRES_URL": "postgresql://u:p@h/db?sslmode=require"}) == \
        "postgresql+psycopg://u:p@h/db?sslmode=require"
    # an explicit non-tmp override wins
    assert resolve_database_url({"FEEDBACK_DATABASE_URL": "sqlite:///./x.db", "DATABASE_URL": "postgres://h/db"}) == "sqlite:///./x.db"
    # the old /tmp SQLite override gives way to a connected Postgres
    assert resolve_database_url({"FEEDBACK_DATABASE_URL": "sqlite:////tmp/feedback.db",
                                 "DATABASE_URL": "postgresql://h/db"}) == "postgresql+psycopg://h/db"
    assert resolve_database_url({"FEEDBACK_DATABASE_URL": "sqlite:////tmp/feedback.db"}) == "sqlite:////tmp/feedback.db"
    # Vercel's Supabase integration URL
    assert resolve_database_url({"POSTGRES_URL": "postgres://u:p@aws-0.pooler.supabase.com:6543/postgres?sslmode=require&supa=base-pooler.x"}) == \
        "postgresql+psycopg://u:p@aws-0.pooler.supabase.com:6543/postgres?sslmode=require"


def test_unmarked_calls_are_not_logged():
    assert client.post("/api/v2/recommend", json=CRIT).status_code == 200
    rows = client.get("/api/search-log", headers=KEY).json()
    assert rows == []


def test_marked_search_is_logged_and_summarized():
    r = client.post("/api/v2/recommend", json={**CRIT, "priorities": {"budget": 3, "lifestyle": 2, "design": 1, "powertrain": 1, "brand": 1}},
                    headers={"X-Session-Id": "sess-1", "X-Source": "form"})
    assert r.status_code == 200
    top = r.json()["results"][0]
    rows = client.get("/api/search-log", headers=KEY).json()
    assert len(rows) == 1
    row = rows[0]
    assert row["session_id"] == "sess-1" and row["source"] == "form"
    assert row["budget"] == 900000 and row["lifestyles"] == ["city"]
    assert row["top1_id"] == top["id"] and len(row["top3"]) == 3
    s = client.get("/api/search-log/summary", headers=KEY).json()
    assert s["total_searches"] == 1 and s["unique_sessions"] == 1
    assert s["top_priority_cards"] == {"budget": 1}
    csv = client.get("/api/search-log?format=csv", headers=KEY)
    assert csv.status_code == 200 and "top1_name" in csv.text


def test_unknown_source_ignored():
    client.post("/api/v2/recommend", json=CRIT, headers={"X-Source": "home-demo"})
    assert client.get("/api/search-log", headers=KEY).json() == []


def test_search_log_needs_key():
    assert client.get("/api/search-log").status_code == 401
    assert client.get("/api/search-log/summary", headers={"X-API-Key": "wrong"}).status_code == 401


def test_logging_failure_does_not_break_recommend(monkeypatch):
    import app.search_log as sl

    class Boom:
        def __call__(self):
            raise RuntimeError("db down")
    monkeypatch.setattr(sl, "SessionLocal", Boom())
    r = client.post("/api/v2/recommend", json=CRIT, headers={"X-Source": "chat"})
    assert r.status_code == 200 and r.json()["results"]


def test_health_reports_backend_without_secrets():
    h = client.get("/api/health").json()
    assert h["feedback_db"] in {"sqlite", "sqlite-tmp", "postgres"}


def test_admin_locked_on_vercel_without_key(monkeypatch):
    monkeypatch.delenv("FEEDBACK_ADMIN_KEY", raising=False)
    monkeypatch.setenv("VERCEL", "1")
    for path in ("/api/search-log", "/api/feedback/summary", "/api/feedback/list"):
        assert client.get(path, headers={"X-API-Key": "car-advisor-admin-secret"}).status_code == 401
