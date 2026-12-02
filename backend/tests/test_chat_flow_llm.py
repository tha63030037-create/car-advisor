# -*- coding: utf-8 -*-
"""The model writes the wording, the server decides what to ask next: a model that re-asks an
answered topic, skips the budget, or sends [] for fields it did not hear must not break the flow."""
import json, os, sys
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))
from app import chat
from app.chat import ChatRequest, ChatMessage


def _turn(monkeypatch, model_json, criteria, asked, said="ok"):
    monkeypatch.setattr(chat, "pick_provider", lambda: ("groq", "test"))
    monkeypatch.setattr(chat, "_call_llm", lambda *a, **k: json.dumps(model_json, ensure_ascii=False))
    req = ChatRequest(messages=[ChatMessage(role="user", content=said)], criteria=criteria, asked=asked)
    return chat.chat_turn(req)


def test_empty_lists_do_not_wipe_earlier_answers(monkeypatch):
    crit = {"lifestyles": ["city"], "seats_min": 4, "brand_exclude": ["BYD"]}
    r = _turn(monkeypatch, {"ack": "รับทราบค่ะ", "question": "ซื้อเงินสดหรือผ่อนคะ", "topic": "payment",
                            "criteria": {"lifestyles": [], "brand_exclude": [], "body_preferred": []}},
              crit, ["usage", "lifestyle"])
    assert r.criteria["lifestyles"] == ["city"] and r.criteria["brand_exclude"] == ["BYD"]
    assert r.next_topic == "payment" and "ซื้อเงินสดหรือผ่อน" in r.reply


def test_model_reasking_answered_topic_is_replaced(monkeypatch):
    crit = {"lifestyles": ["city"], "seats_min": 2}
    r = _turn(monkeypatch, {"ack": "รับทราบค่ะ", "question": "ใช้รถทำอะไรเป็นหลักคะ", "topic": "usage",
                            "criteria": {}}, crit, ["usage", "lifestyle"])
    assert r.next_topic == "payment"
    assert "ใช้รถทำอะไร" not in r.reply and chat.QUESTIONS["payment"][0] in r.reply
    assert r.quick_replies == chat.QUESTIONS["payment"][1]


def test_model_cannot_skip_budget(monkeypatch):
    crit = {"lifestyles": ["city"], "seats_min": 2, "payment": "cash"}
    r = _turn(monkeypatch, {"ack": "ได้ค่ะ", "question": "ชอบรถทรงไหนคะ", "topic": "design", "criteria": {}},
              crit, ["usage", "lifestyle", "payment"])
    assert r.next_topic == "budget" and chat.QUESTIONS["budget"][0] in r.reply
    assert r.asked[-1] == "budget"


def test_budget_is_asked_again_at_the_end_until_given(monkeypatch):
    crit = {"lifestyles": ["city"], "seats_min": 2, "payment": "cash", "budget_stretch": 0.1,
            "fuel_preferred": ["any"], "body_preferred": ["suv"],
            "priorities": {k: 2 for k in chat.cfg.CRITERIA}}
    asked = ["usage", "lifestyle", "payment", "budget", "budget", "stretch", "fuel", "brand", "design", "priorities"]
    r = _turn(monkeypatch, {"ack": "ขอบคุณค่ะ", "question": "", "topic": None, "criteria": {}}, crit, asked)
    assert r.next_topic == "budget" and r.done is False and chat.QUESTIONS["budget"][0] in r.reply


def test_answer_in_same_message_moves_on(monkeypatch):
    crit = {"lifestyles": ["city"], "seats_min": 2, "payment": "cash"}
    r = _turn(monkeypatch, {"ack": "งบ 8 แสนนะคะ", "question": "ถ้าเจอคันที่คุ้มกว่าแต่เกินงบนิดหน่อย รับได้แค่ไหนคะ",
                            "topic": "stretch", "criteria": {"budget": 800000}},
              crit, ["usage", "lifestyle", "payment", "budget"], said="งบ 8 แสน")
    assert r.criteria["budget"] == 800000 and r.next_topic == "stretch"
    assert r.reply.startswith("งบ 8 แสนนะคะ") and "ข้อ 6/10 · " + chat.QUESTIONS["stretch"][0] in r.reply


def test_questions_always_follow_the_fixed_sequence(monkeypatch):
    r = _turn(monkeypatch, {"ack": "รับทราบค่ะ", "question": "อยากได้รถสีอะไรคะ", "topic": "payment", "criteria": {}},
              {"lifestyles": ["city"], "seats_min": 2}, ["usage", "lifestyle"])
    assert "สีอะไร" not in r.reply and "ข้อ 3/10 · " + chat.QUESTIONS["payment"][0] in r.reply
    assert r.quick_replies == chat.QUESTIONS["payment"][1]
