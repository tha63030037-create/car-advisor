# -*- coding: utf-8 -*-
import os
import sys

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))
os.environ.setdefault("FEEDBACK_DATABASE_URL", "sqlite:///./test_feedback.db")

from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def test_consult_chat_never_hijacks_into_advisor_questionnaire(monkeypatch):
    import app.chat as chat
    monkeypatch.setattr(chat, "pick_provider", lambda: (None, None))  # deterministic rules fallback

    for text in ("มีงบ 8 แสน มีลูกเล็ก", "ช่วยหารถให้หน่อย", "มั่วละ"):
        r = client.post(
            "/api/chat",
            json={
                "messages": [{"role": "user", "content": text}],
                "criteria": {"budget": 5000000},
                "asked": [],
                "intent": "consult",
            },
        )
        assert r.status_code == 200
        data = r.json()
        assert data["done"] is False
        assert data["next_topic"] is None
        assert data["criteria"] == {}
        assert data["asked"] == []
        assert "ข้อ 1/5" not in data["reply"]
        assert "ข้อ 2/5" not in data["reply"]


def test_consult_chat_links_to_advisor_when_explicitly_requested(monkeypatch):
    import app.chat as chat
    monkeypatch.setattr(chat, "pick_provider", lambda: (None, None))

    r = client.post(
        "/api/chat",
        json={
            "messages": [{"role": "user", "content": "ช่วยหารถที่ใช่ให้หน่อย"}],
            "criteria": {},
            "asked": [],
            "intent": "consult",
        },
    )
    assert r.status_code == 200
    data = r.json()
    assert data["done"] is False
    assert any(l.get("url") == "/advisor" for l in data.get("links", []))
