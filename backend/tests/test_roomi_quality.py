# -*- coding: utf-8 -*-
"""Roomi (consult chat) quality checks, 14 Dec 2026: Thai car names, browse filters,
no invented cars when nothing was retrieved, and the car page the user is on."""
import os
import sys

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))
os.environ.setdefault("FEEDBACK_DATABASE_URL", "sqlite:///./test_feedback.db")

from fastapi.testclient import TestClient

import app.chat as chat
from app.main import app

client = TestClient(app)


def picked(text, page_car_id=None):
    _, _, cars = chat._consult_car_context([chat.ChatMessage(role="user", content=text)], page_car_id)
    return cars


def test_thai_model_names_are_found_and_not_refused():
    assert [c["name"] for c in picked("คอโรลล่าครอส ดีไหม")] == ["Toyota Corolla Cross Hybrid"]
    assert [c["name"] for c in picked("ฮอนด้า ซิตี้ ราคาเท่าไร")][0] == "Honda City"
    names = [c["name"] for c in picked("ยาริส เอทีฟ กับ ซิตี้ อันไหนประหยัดกว่า")]
    assert "Toyota Yaris Ativ" in names and "Honda City" in names
    assert "Toyota Yaris" not in names  # plain Yaris is not "ยาริส เอทีฟ"
    for q in ("คอโรลล่าครอส ดีไหม", "ยาริส เอทีฟ กับ ซิตี้ อันไหนประหยัดกว่า", "Toyota Camry 2027 ออกเมื่อไร"):
        assert chat._consult_guardrail(q, picked(q)) is None, q


def test_gear_is_not_kia():
    assert "kia" not in chat.cs.normalize("อยากได้รถเกียร์ออโต้")


def test_browse_respects_seats_body_and_fuel():
    cars = picked("งบ 8 แสน อยากได้รถครอบครัว 7 ที่นั่ง มีรุ่นไหนบ้าง")
    assert cars and all(c["seats"] >= 7 and c["price"] <= 840000 for c in cars)
    cars = picked("PPV ดีเซลราคาไม่เกิน 1.3 ล้าน")
    assert cars and all(c["bodyType"] == "ppv" and c["fuelType"] == "diesel" for c in cars)
    cars = picked("MPV ไฮบริด")
    assert cars and all(c["bodyType"] == "mpv" and c["fuelType"] == "hybrid" for c in cars)
    cars = picked("แฮทช์แบ็กไม่เกิน 7 แสนมีอะไรบ้าง")
    assert cars and all(c["bodyType"] == "hatchback" for c in cars)


def test_children_count_is_not_a_seat_requirement():
    assert "seats_min" not in chat.cs.parse_filters("งบ 9 แสน มีลูก 2 คน ขับในเมือง")


def test_knowledge_questions_get_no_car_list():
    for q in ("แบตรถไฟฟ้าเสื่อมกี่ปี", "รถ EV ชาร์จที่คอนโดไม่ได้ ควรซื้อไหม", "ซื้อรถอะไรดี"):
        assert picked(q) == [], q


def test_car_page_is_this_car():
    assert [c["id"] for c in picked("คันนี้ดีไหม", page_car_id=1)] == [1]


def test_reply_naming_cars_without_context_is_rejected():
    assert chat._has_hallucinated_car("ลองดู Toyota Yaris Ativ ราคา 549,000 บาท", [], "ซื้อรถอะไรดี")
    assert chat._has_hallucinated_car("ลองดู โตโยต้า ยาริส เอทีฟ ครับ", [], "ซื้อรถอะไรดี")
    assert not chat._has_hallucinated_car("งบ 800,000 บาทกำลังดีครับ", [], "งบ 8 แสน")
    # a longer allowed name that contains a shorter real name is not a second car
    allowed = [("Honda City Hatchback e:HEV RS", 779000)]
    assert not chat._has_hallucinated_car("แนะนำ Honda City Hatchback e:HEV RS ครับ", allowed, "")


def test_invented_car_gets_one_retry_then_clean_answer(monkeypatch):
    replies = iter([
        '{"reply": "ลองดู Toyota Yaris Ativ ราคา 549,000 บาทครับ", "quick_replies": []}',
        '{"reply": "งบประมาณเท่าไหร่ครับ รูมจะคัดจากรุ่นจริงให้", "quick_replies": ["งบ 8 แสน 5 ที่นั่ง"]}',
    ])
    monkeypatch.setattr(chat, "pick_provider", lambda: ("fake", "k"))
    monkeypatch.setattr(chat, "_call_llm", lambda *a, **k: next(replies))
    r = client.post("/api/chat", json={"messages": [{"role": "user", "content": "ซื้อรถอะไรดี"}],
                                       "criteria": {}, "asked": [], "intent": "consult"})
    data = r.json()
    assert data["engine"] == "llm:fake"
    assert "Yaris" not in data["reply"] and "งบ" in data["reply"]


def _post(text):
    return client.post("/api/chat", json={"messages": [{"role": "user", "content": text}],
                                          "criteria": {}, "asked": [], "intent": "consult"}).json()


def test_car_outside_our_data_is_answered_with_real_links_rules(monkeypatch):
    monkeypatch.setattr(chat, "pick_provider", lambda: (None, None))
    data = _post("Ferrari 296 ดีไหม")
    assert "ยังไม่มีในฐานข้อมูล" in data["reply"]
    urls = [l["url"] for l in data["links"]]
    assert any(u.startswith("https://www.google.com/search?q=Ferrari+296") for u in urls)
    assert any(u.startswith("https://pantip.com/search?q=") for u in urls)
    data = _post("วีออส ดีไหม")
    assert "https://www.toyota.co.th" in [l["url"] for l in data["links"]]  # brand site from our own data


def test_car_outside_our_data_llm_answer_gets_links(monkeypatch):
    monkeypatch.setattr(chat, "pick_provider", lambda: ("fake", "k"))
    monkeypatch.setattr(chat, "_call_llm", lambda *a, **k: (
        '{"reply": "รุ่นนี้ยังไม่มีในฐานข้อมูลของ KUI CAR ครับ Xiaomi SU7 เป็นซีดานไฟฟ้า", '
        '"quick_replies": [], "outside_cars": ["Xiaomi SU7"]}'))
    data = _post("Xiaomi SU7 จะเข้าไทยไหม")
    assert data["engine"] == "llm:fake"
    assert any("Xiaomi+SU7" in l["url"] for l in data["links"])


def test_model_calls_our_car_outside_gets_our_link(monkeypatch):
    monkeypatch.setattr(chat, "pick_provider", lambda: ("fake", "k"))
    monkeypatch.setattr(chat, "_call_llm", lambda *a, **k: (
        '{"reply": "Toyota Yaris Ativ เป็นเก๋งเล็กครับ", "quick_replies": [], "outside_cars": ["Toyota Yaris Ativ"]}'))
    data = _post("รถเก๋งเล็ก ๆ ที่คนพูดถึงเยอะคือรุ่นไหน")
    assert any(l["url"].startswith("/car/") for l in data["links"])
    assert not any("google.com" in l["url"] for l in data["links"])
