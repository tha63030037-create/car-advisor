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
CRIT = {"budget": 900000, "lifestyles": ["city"], "payment": "cash"}


@pytest.fixture(autouse=True)
def fresh_db():
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)
    yield
    Base.metadata.drop_all(bind=engine)
    engine.dispose()


def beacon(**kw):
    # the page sends text/plain JSON via navigator.sendBeacon
    return client.post("/api/result-click", content=json.dumps(kw), headers={"Content-Type": "text/plain"})


def test_logged_search_returns_search_id_and_clicks_link_to_it():
    r = client.post("/api/v2/recommend", json=CRIT, headers={"X-Session-Id": "s1", "X-Source": "form"}).json()
    sid = r["search_id"]
    top = r["results"]
    assert beacon(car_id=top[0]["id"], rank=1, action="detail", source="form", session_id="s1", search_id=sid,
                  car_name=top[0]["name"]).status_code == 204
    assert beacon(car_id=top[4]["id"], rank=5, action="official", source="form", session_id="s1", search_id=sid).status_code == 204
    rows = client.get("/api/result-click", headers=KEY).json()
    assert len(rows) == 2 and {x["search_id"] for x in rows} == {sid}
    s = client.get("/api/result-click/summary", headers=KEY).json()
    assert s["total_clicks"] == 2 and s["rankings_with_a_click"] == 1
    assert s["pct_clicks_rank1"] == 50.0 and s["pct_clicks_top3"] == 50.0
    assert s["pct_first_click_rank1"] == 100.0 and s["pct_first_click_top3"] == 100.0
    assert s["clicks_by_rank"] == {"1": 1, "5": 1}
    csv = client.get("/api/result-click?format=csv", headers=KEY)
    assert csv.status_code == 200 and "rank" in csv.text


def test_unlogged_search_has_no_search_id():
    assert "search_id" not in client.post("/api/v2/recommend", json=CRIT).json()


def test_bad_clicks_are_ignored_quietly():
    assert beacon(car_id=1, rank=1, action="hack", source="form").status_code == 204
    assert beacon(car_id=1, rank=0, action="detail", source="form").status_code == 204
    assert beacon(car_id="x", rank=1, action="detail", source="form").status_code == 204
    assert beacon(car_id=1, rank=1, action="detail", source="home-demo").status_code == 204
    assert client.post("/api/result-click", content=b"not json").status_code == 204
    assert client.get("/api/result-click", headers=KEY).json() == []


def test_refine_source_is_logged_for_search():
    client.post("/api/v2/recommend", json=CRIT, headers={"X-Session-Id": "s2", "X-Source": "refine"})
    rows = client.get("/api/search-log", headers=KEY).json()
    assert rows[0]["source"] == "refine"


def test_click_admin_needs_key():
    assert client.get("/api/result-click").status_code == 401
    assert client.get("/api/result-click/summary", headers={"X-API-Key": "nope"}).status_code == 401


def test_click_db_failure_still_204(monkeypatch):
    import app.result_click as rc

    def boom():
        raise RuntimeError("db down")
    monkeypatch.setattr(rc, "SessionLocal", boom)
    assert beacon(car_id=1, rank=1, action="detail", source="form").status_code == 204


def test_refine_chat_keeps_form_answers_and_does_not_reask(monkeypatch):
    import app.chat as chat
    monkeypatch.setattr(chat, "pick_provider", lambda: (None, None))  # rules engine, no network
    crit = {"budget": 800000, "payment": "cash", "budget_stretch": 0.15, "lifestyles": ["city"],
            "body_preferred": [], "brand_preferred": [], "fuel_preferred": ["any"],
            "priorities": {"budget": 3, "lifestyle": 3, "design": 1, "powertrain": 2, "brand": 1}}
    asked = [t for t in chat.TOPICS for _ in (0, 1)]
    r = client.post("/api/chat", json={"messages": [{"role": "user", "content": "ขอถูกกว่านี้ งบ 7 แสน"}],
                                       "criteria": crit, "asked": asked, "intent": "refine"}).json()
    assert r["done"] is True and r["next_topic"] is None
    assert r["criteria"]["budget"] == 700000
    assert r["criteria"]["body_preferred"] == []  # "any body" from the form is not overwritten
    assert r["quick_replies"]


def _rows():
    from app.feedback_db import SessionLocal, ResultClickModel
    db = SessionLocal()
    try:
        return db.query(ResultClickModel).order_by(ResultClickModel.id).all()
    finally:
        db.close()


def test_browse_select_is_stored_unranked_and_not_counted_as_recommendation_click():
    r = client.post("/api/v2/recommend", json=CRIT, headers={"X-Session-Id": "s1", "X-Source": "steps"}).json()
    top = r["results"][0]
    beacon(car_id=top["id"], rank=1, action="detail", source="steps", session_id="s1", search_id=r["search_id"])
    # visitor from /cars: even a stray rank/search_id must not make it a ranked click
    beacon(car_id=5, rank=1, action="select", source="browse", session_id="s2", search_id=r["search_id"], car_name="Honda City")
    rows = _rows()
    assert (rows[1].source, rows[1].rank, rows[1].search_id) == ("browse", 0, None)
    s = client.get("/api/result-click/summary", headers=KEY).json()
    assert s["total_clicks"] == 1 and s["by_action"] == {"detail": 1}
    assert s["pct_first_click_rank1"] == 100.0 and s["rankings_with_a_click"] == 1
    assert s["by_source"] == {"steps": 1, "browse": 1}
    assert s["browse"] == {"selects": 1, "clicks": 1, "unique_sessions": 1, "most_selected_cars": {"Honda City": 1}}


def test_car_page_select_after_answering_counts_as_ranked():
    beacon(car_id=7, rank=3, action="select", source="car_page", session_id="s3", car_name="X")
    s = client.get("/api/result-click/summary", headers=KEY).json()
    assert s["total_clicks"] == 1 and s["clicks_by_rank"] == {"3": 1} and s["browse"]["clicks"] == 0


def test_old_untagged_car_page_select_is_left_out_of_rank_numbers():
    beacon(car_id=7, rank=1, action="select", source="form", session_id="old")
    s = client.get("/api/result-click/summary", headers=KEY).json()
    assert s["total_clicks"] == 0 and s["untagged_car_page_selects"] == 1 and s["all_rows"] == 1
    assert s["pct_clicks_rank1"] is None
