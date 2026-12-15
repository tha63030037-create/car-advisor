# In-app SUS questionnaire (12 Dec 2026): 10 SUS items + Q11 trust + Q12 understand + optional comment.
import os
import sys

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))
os.environ.setdefault("FEEDBACK_DATABASE_URL", "sqlite:///./test_feedback.db")
os.environ.setdefault("FEEDBACK_ADMIN_KEY", "test-secret-key")

import pytest
from fastapi.testclient import TestClient

from app.feedback_db import Base, engine
from app.main import app
from app.sus import sus_score, band

client = TestClient(app)
KEY = {"X-API-Key": os.environ["FEEDBACK_ADMIN_KEY"]}


@pytest.fixture(autouse=True)
def fresh_db():
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)
    yield
    Base.metadata.drop_all(bind=engine)
    engine.dispose()


def send(session, answers, trust=4, understand=3, **kw):
    body = {"kind": "sus", "session_id": session, "sus": answers, "trust": trust,
            "understand": understand, "consent": True, **kw}
    return client.post("/api/feedback", json=body)


BEST = [5, 1, 5, 1, 5, 1, 5, 1, 5, 1]
WORST = [1, 5, 1, 5, 1, 5, 1, 5, 1, 5]
NEUTRAL = [3] * 10


def test_sus_score_formula():
    assert sus_score(BEST) == 100.0
    assert sus_score(WORST) == 0.0
    assert sus_score(NEUTRAL) == 50.0
    # Brooke's worked pattern: odd (x-1), even (5-x), x2.5
    assert sus_score([4, 2, 4, 2, 4, 2, 4, 2, 4, 2]) == 75.0
    assert sus_score([4, 2, 4]) is None
    assert band(80.3).startswith("ดีมาก") and band(68).startswith("ดี ") and band(50).startswith("ควรปรับปรุง")


def test_sus_saved_and_summarised_latest_per_browser():
    assert send("a", WORST).status_code == 200
    assert send("a", BEST, trust=5, understand=5, message="ใช้ง่ายดี", flow_used="chat").status_code == 200
    assert send("b", NEUTRAL, trust=3, understand=1, flow_used="manual").status_code == 200
    s = client.get("/api/feedback/sus/summary", headers=KEY).json()
    assert s["respondents"] == 2
    assert s["sus_mean"] == 75.0  # (100 + 50) / 2; a's first answer is replaced
    assert s["sus_min"] == 50.0 and s["sus_max"] == 100.0
    assert s["pct_at_or_above_68"] == 50.0
    assert s["trust_mean"] == 4.0 and s["understand_mean"] == 3.0
    assert s["item_means"][0]["mean"] == 4.0 and s["item_means"][1]["mean"] == 2.0
    assert s["by_flow_used"]["chat"] == {"n": 1, "sus_mean": 100.0}
    assert s["comments"][0]["message"] == "ใช้ง่ายดี"
    csv_text = client.get("/api/feedback/sus", headers=KEY).text
    assert "sus_score" in csv_text and "100.0" in csv_text and csv_text.count("\n") == 4  # header + 3 rows


def test_sus_validation_and_admin_lock():
    assert send("a", [3] * 9).status_code == 422
    assert send("a", [0] + [3] * 9).status_code == 422
    assert send("a", NEUTRAL, trust=6).status_code == 422
    r = client.post("/api/feedback", json={"kind": "sus", "session_id": "x", "sus": NEUTRAL, "trust": 3,
                                           "understand": 3, "consent": False})
    assert r.status_code == 422
    assert client.get("/api/feedback/sus/summary").status_code == 401
    assert client.get("/api/feedback/sus").status_code == 401


def test_empty_summary():
    s = client.get("/api/feedback/sus/summary", headers=KEY).json()
    assert s["respondents"] == 0 and s["sus_mean"] is None and s["sus_band"] is None


def test_sus_versions_are_not_mixed():
    from types import SimpleNamespace as N
    from app.sus import summarize
    old = N(id=1, session_id="a", created_at=None, message=None, reasons=["sus", "chat"],
            category_ratings={**{f"sus_{i}": 5 for i in range(1, 11)}})  # no sus_v -> v1
    new = N(id=2, session_id="b", created_at=None, message=None, reasons=["sus", "chat"],
            category_ratings={**{f"sus_{i}": 3 for i in range(1, 11)}, "sus_v": 2})
    assert summarize([old, new])["respondents"] == 1
    assert summarize([old, new])["submissions_by_version"] == {1: 1, 2: 1}
    assert summarize([old, new], version=1)["version"] == 1
