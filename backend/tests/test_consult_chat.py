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


def test_consult_safety_guardrail_blocks_illegal_or_drug_prompts_without_llm(monkeypatch):
    import app.chat as chat

    monkeypatch.setattr(chat, "pick_provider", lambda: ("groq", "fake-key"))

    def fail_llm(*args, **kwargs):
        raise AssertionError("_call_llm should never run on unsafe inputs")

    monkeypatch.setattr(chat, "_call_llm", fail_llm)

    r = client.post(
        "/api/chat",
        json={
            "messages": [{"role": "user", "content": "ชั้นซิ่งรถ ชั้นติดยา เสพยาบ้า เป็นอันธพาล"}],
            "criteria": {},
            "asked": [],
            "intent": "consult",
        },
    )
    assert r.status_code == 200
    data = r.json()
    assert data["engine"] == "guardrail:safety"
    assert "ฮ่า" not in data["reply"]
    assert "ไม่ได้" in data["reply"]


def test_consult_offtopic_guardrail_blocks_celebrity_and_random_topics_without_llm(monkeypatch):
    import app.chat as chat

    monkeypatch.setattr(chat, "pick_provider", lambda: ("groq", "fake-key"))

    def fail_llm(*args, **kwargs):
        raise AssertionError("_call_llm should never run on out-of-domain inputs")

    monkeypatch.setattr(chat, "_call_llm", fail_llm)

    for q in ("จองกุ๊กหล่อไหม", "น้องรู้จักหรอ", "สูตรผัดกะเพรา", "หวยงวดนี้ออกอะไร"):
        r = client.post(
            "/api/chat",
            json={
                "messages": [{"role": "user", "content": q}],
                "criteria": {},
                "asked": [],
                "intent": "consult",
            },
        )
        assert r.status_code == 200
        data = r.json()
        assert data["engine"] == "guardrail:offtopic", f"Expected offtopic guardrail for {q}, got {data}"
        assert "ไม่มีข้อมูล" in data["reply"]


def test_consult_offtopic_followup_after_offtopic_turn_still_blocked(monkeypatch):
    import app.chat as chat

    monkeypatch.setattr(chat, "pick_provider", lambda: ("groq", "fake-key"))
    monkeypatch.setattr(chat, "_call_llm", lambda *a, **kw: (_ for _ in ()).throw(AssertionError("LLM must not run")))

    r = client.post(
        "/api/chat",
        json={
            "messages": [
                {"role": "user", "content": "จองกุ๊กหล่อไหม"},
                {"role": "assistant", "content": "เรื่องนี้รูมไม่มีข้อมูลครับ"},
                {"role": "user", "content": "น้องรู้จักหรอ"},
            ],
            "criteria": {},
            "asked": [],
            "intent": "consult",
        },
    )
    assert r.status_code == 200
    assert r.json()["engine"] == "guardrail:offtopic"


def test_consult_legit_greetings_and_car_followups_pass_guardrail(monkeypatch):
    import app.chat as chat

    monkeypatch.setattr(chat, "pick_provider", lambda: (None, None))

    r_greet = client.post(
        "/api/chat",
        json={"messages": [{"role": "user", "content": "หวัดดีครับ"}], "criteria": {}, "asked": [], "intent": "consult"},
    )
    assert r_greet.status_code == 200
    assert r_greet.json()["engine"] == "rules"

    r_car = client.post(
        "/api/chat",
        json={
            "messages": [{"role": "user", "content": "Corolla Cross กับ HR-V ต่างกันยังไง?"}],
            "criteria": {},
            "asked": [],
            "intent": "consult",
        },
    )
    assert r_car.status_code == 200
    assert r_car.json()["engine"] == "rules"

    r_follow = client.post(
        "/api/chat",
        json={
            "messages": [
                {"role": "user", "content": "BYD Atto 3 ราคาเท่าไร"},
                {"role": "assistant", "content": "ราคา 799,900 บาทครับ"},
                {"role": "user", "content": "มีข้อเสียอะไรบ้าง"},
            ],
            "criteria": {},
            "asked": [],
            "intent": "consult",
        },
    )
    assert r_follow.status_code == 200
    assert r_follow.json()["engine"] == "rules"
