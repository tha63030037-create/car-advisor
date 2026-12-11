# Chat-first /advisor (11 Dec 2026): flow preference question, like/pass/ask clicks, quick/steps sources.
import json
import os
import sys

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))
os.environ.setdefault("FEEDBACK_DATABASE_URL", "sqlite:///./test_feedback.db")
os.environ.setdefault("FEEDBACK_ADMIN_KEY", "test-secret-key")

import pytest
from fastapi.testclient import TestClient

from app.feedback_db import Base, engine
from app.main import app

client = TestClient(app)
KEY = {"X-API-Key": os.environ["FEEDBACK_ADMIN_KEY"]}


@pytest.fixture(autouse=True)
def fresh_db():
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)
    yield
    Base.metadata.drop_all(bind=engine)
    engine.dispose()


def pref(session, choice, flow, **kw):
    return client.post("/api/feedback", json={"kind": "flow_pref", "session_id": session, "choice": choice,
                                              "flow_used": flow, **kw})


def test_flow_pref_saved_and_summarised_latest_per_browser():
    assert pref("a", "one_by_one", "steps", answered=6, skipped=1).status_code == 200
    assert pref("a", "three_main", "steps").status_code == 200  # changed mind: only the latest counts
    assert pref("b", "three_main", "quick", answered=3).status_code == 200
    assert pref("c", "chat_only", "quick").status_code == 200
    s = client.get("/api/feedback/flow-pref/summary", headers=KEY).json()
    assert s["respondents"] == 3
    assert s["counts"] == {"one_by_one": 0, "three_main": 2, "chat_only": 1}
    assert s["pct"]["three_main"] == 66.7
    assert s["by_flow_used"]["quick"] == {"one_by_one": 0, "three_main": 1, "chat_only": 1}


def test_flow_pref_rejects_unknown_choice_and_needs_admin_for_summary():
    assert pref("a", "whatever", "quick").status_code == 422
    assert client.get("/api/feedback/flow-pref/summary").status_code == 401


def test_quick_source_is_logged_and_match_card_buttons_are_clicks():
    r = client.post("/api/v2/recommend", json={"budget": 1200000, "fuel_preferred": ["hybrid"]},
                    headers={"X-Session-Id": "s1", "X-Source": "quick"}).json()
    assert r["search_id"]
    top = r["results"][0]
    for action in ("like", "pass", "ask"):
        res = client.post("/api/result-click", headers={"Content-Type": "text/plain"}, content=json.dumps(
            {"car_id": top["id"], "rank": 1, "action": action, "source": "quick", "search_id": r["search_id"]}))
        assert res.status_code == 204
    s = client.get("/api/result-click/summary", headers=KEY).json()
    assert s["by_action"] == {"like": 1, "pass": 1, "ask": 1}
    logs = client.get("/api/search-log", headers=KEY).json()
    assert logs[0]["source"] == "quick"


def test_no_payment_question_still_ranks():
    # "ซื้อสดหรือผ่อน" was removed from the UI: payment/income are sent as null
    r = client.post("/api/v2/recommend", json={"budget": 800000, "payment": None, "monthly_income": None,
                                               "lifestyles": ["city"]}).json()
    assert r["results"] and r["affordability"] is None
