# Step A (guided flow + AI compare): /api/compare/explain and final car selection click tracking
import json
import os
import sys

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))
os.environ.setdefault("FEEDBACK_DATABASE_URL", "sqlite:///./test_feedback.db")
os.environ.setdefault("FEEDBACK_ADMIN_KEY", "test-secret-key")

import pytest
from fastapi.testclient import TestClient

from app import explain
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


def test_compare_explain_personalized_includes_overbudget_and_graphrag(monkeypatch):
    # Guarantee deterministic template execution regardless of env keys
    monkeypatch.setattr(explain, "pick_provider", lambda: (None, None))
    payload = {
        "car_ids": [82, 83, 6],  # BYD Dolphin, BYD Atto 3, Toyota Corolla Cross (over 800k ceiling)
        "criteria": {
            "budget": 800000,
            "budget_stretch": 0.10,
            "lifestyles": ["city", "kids"],
            "fuel_preferred": ["ev", "hybrid"],
        },
    }
    res = client.post("/api/compare/explain", json=payload)
    assert res.status_code == 200
    body = res.json()
    assert body["personalized"] is True
    assert body["engine"] == "template"
    assert set(body["ids"]) == {82, 83, 6}
    top = max(c["score"] for c in body["cars"])
    close = [c["id"] for c in body["cars"] if top - c["score"] <= 2]
    if len(close) > 1:  # too close to call: no winner, the reason says how to choose
        assert body["winner_id"] is None and body["tie_ids"] == close
    else:
        assert body["winner_id"] == body["ids"][0] and body["tie_ids"] == []
    assert body["winner_reason"]
    assert len(body["cars"]) == 3
    # Every car gets price_score & fit_score, even Corolla Cross which exceeds 800k + 10%
    assert all(c["score"] is not None and c["price_score"] is not None and c["fit_score"] is not None for c in body["cars"])
    corolla = next(c for c in body["cars"] if c["id"] == 6)
    assert corolla["over_budget"] is not None
    # Every compared car name appears in the narrative
    for c in body["cars"]:
        assert c["name"] in body["text"]
    assert body["sources"] and body["graph_paths"]


def test_compare_explain_neutral_without_criteria(monkeypatch):
    monkeypatch.setattr(explain, "pick_provider", lambda: (None, None))
    res = client.post("/api/compare/explain", json={"car_ids": [1, 2]})  # Toyota Yaris Ativ, Honda City
    assert res.status_code == 200
    body = res.json()
    assert body["personalized"] is False
    assert body["winner_id"] is None
    assert body["winner_reason"] is None
    assert len(body["cars"]) == 2
    assert all(c["score"] is None for c in body["cars"])
    for c in body["cars"]:
        assert c["name"] in body["text"]
    assert body["sources"]


def test_compare_explain_validation_and_invalid_ids():
    # Fewer than 2 cars rejected by Pydantic validation
    assert client.post("/api/compare/explain", json={"car_ids": [1]}).status_code == 422
    # Discontinued / unknown IDs leaving < 2 active cars rejected with 400
    assert client.post("/api/compare/explain", json={"car_ids": [999991, 999992]}).status_code == 400


def test_compare_explain_grounding_falls_back_on_hallucination(monkeypatch):
    monkeypatch.setattr(explain, "pick_provider", lambda: ("groq", "fake-key"))
    monkeypatch.setattr(
        explain,
        "_call_llm",
        lambda *args, **kwargs: "แนะนำ BYD Dolphin และ Toyota Yaris Ativ ส่วน Porsche 911 Carrera ก็น่าสนใจ",
    )
    res = client.post("/api/compare/explain", json={"car_ids": [82, 1]})
    assert res.status_code == 200
    body = res.json()
    assert body["engine"] == "template"
    assert "Porsche 911 Carrera" not in body["text"]


def test_result_click_accepts_select_action_from_compare():
    res = client.post(
        "/api/result-click",
        headers={"Content-Type": "text/plain"},
        content=json.dumps({
            "car_id": 82,
            "rank": 1,
            "action": "select",
            "source": "compare",
            "car_name": "BYD Dolphin",
            "session_id": "step-a-sess",
        }),
    )
    assert res.status_code == 204
    summary = client.get("/api/result-click/summary", headers=KEY).json()
    assert summary["by_action"].get("select") == 1
    assert summary["by_source"].get("compare") == 1
