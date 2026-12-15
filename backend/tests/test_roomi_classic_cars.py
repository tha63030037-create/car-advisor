# -*- coding: utf-8 -*-
"""15 Dec 2026: "น้องรูมรู้จัก rx7 มั้ย" was refused as off-topic. Old, sports and foreign cars typed by
model name alone (rx7, ae86, s2000, gtr, skyline, 350z, e46...) must get the out-of-database answer with
the label and real links, while non-car questions are still refused."""
import os
import sys

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))
os.environ.setdefault("FEEDBACK_DATABASE_URL", "sqlite:///./test_feedback.db")

import pytest
from fastapi.testclient import TestClient

import app.chat as chat
from app.main import app
from app.matching import CARS_V2

client = TestClient(app)


def _post(text):
    return client.post("/api/chat", json={"messages": [{"role": "user", "content": text}],
                                          "criteria": {}, "asked": [], "intent": "consult"}).json()


def _guard(text):
    _, _, cars = chat._consult_car_context([chat.ChatMessage(role="user", content=text)], None)
    return chat._consult_guardrail(text, cars)


@pytest.mark.parametrize("q,name", [
    ("น้องรูมรู้จัก rx7 มั้ย", "Mazda RX-7"),
    ("rx-7 ดีไหม", "Mazda RX-7"),
    ("รู้จัก rx 7 ไหม", "Mazda RX-7"),
    ("อาร์เอ็กซ์เซเว่น", "Mazda RX-7"),
    ("rx8 เครื่องโรตารี่ดีไหม", "Mazda RX-8"),
    ("รู้จัก ae86 ไหม", "Toyota AE86 (Corolla Levin/Sprinter Trueno)"),
    ("86 ดีไหม", "Toyota 86"),
    ("s2000 เป็นไง", "Honda S2000"),
    ("honda nsx", "Honda NSX"),
    ("gtr r34 แรงไหม", "Nissan Skyline GT-R"),
    ("nissan gtr ดีไหม", "Nissan GT-R"),
    ("จีทีอาร์", "Nissan GT-R"),
    ("silvia s15", "Nissan Silvia"),
    ("350z", "Nissan Fairlady Z"),
    ("supra mk4", "Toyota Supra MK4"),
    ("evo 9", "Mitsubishi Lancer Evolution"),
    ("corvette", "Chevrolet Corvette"),
    ("benz w124", "Mercedes-Benz W124"),
    ("e46", "BMW E46"),
    ("civic ek", "Honda Civic EK"),
])
def test_classic_and_sports_cars_pass_and_are_named(q, name):
    assert _guard(q) is None, q
    assert name in chat.cs.outside_names(q, CARS_V2), q


@pytest.mark.parametrize("q,car", [
    ("mx5 ดีไหม", "Mazda MX-5"),
    ("miata", "Mazda MX-5"),
    ("อยากได้ supra", "Toyota GR Supra"),
    ("gr supra ราคา", "Toyota GR Supra"),
])
def test_short_names_of_cars_we_have_find_our_car(q, car):
    _, _, cars = chat._consult_car_context([chat.ChatMessage(role="user", content=q)], None)
    assert car in [c["name"] for c in cars], q
    assert chat.cs.outside_names(q, CARS_V2) == [], q
    assert _guard(q) is None


@pytest.mark.parametrize("q", [
    "จองกุกหล่อไหม", "สูตรต้มยำกุ้ง", "iphone 15 ดีไหม", "ps5 ซื้อดีไหม", "covid19 หายยัง",
    "ไปเที่ยวญี่ปุ่นที่ไหนดี", "bts ไปสยาม", "samsung galaxy s24 ดีไหม", "การ์ดจอ rtx 4090 แรงไหม",
])
def test_real_off_topic_is_still_refused(q):
    resp = _guard(q)
    assert resp is not None and resp.engine.startswith("guardrail"), q


def test_brandless_code_goes_to_model_not_refused():
    assert chat.cs.car_code("รู้จัก kp61 ไหม") == "kp61"
    assert chat.cs.car_code("iphone 15") == ""
    assert _guard("รู้จัก kp61 ไหม") is None


def test_rx7_rules_answer_is_labelled_with_links(monkeypatch):
    monkeypatch.setattr(chat, "pick_provider", lambda: (None, None))
    data = _post("น้องรูมรู้จัก rx7 มั้ย")
    assert data["engine"] == "rules"
    assert "Mazda RX-7" in data["reply"] and "ยังไม่มีในฐานข้อมูล" in data["reply"]
    urls = [l["url"] for l in data["links"]]
    assert "https://www.mazda.co.th" in [u.rstrip("/") for u in urls] or any("mazda" in u for u in urls)
    assert any(u.startswith("https://www.google.com/search?q=Mazda+RX-7") for u in urls)
    assert any(u.startswith("https://pantip.com/search?q=Mazda+RX-7") for u in urls)


def test_rx7_llm_answer_gets_label_and_links_even_if_model_forgets(monkeypatch):
    seen = {}

    def fake(provider, key, system, history, json_mode=False):
        seen["system"] = system
        return '{"reply": "RX-7 เป็นสปอร์ตเครื่องโรตารี่ในตำนานของมาสด้าครับ", "quick_replies": []}'

    monkeypatch.setattr(chat, "pick_provider", lambda: ("fake", "k"))
    monkeypatch.setattr(chat, "_call_llm", fake)
    data = _post("น้องรูมรู้จัก rx7 มั้ย")
    assert data["engine"] == "llm:fake"
    assert "Mazda RX-7" in seen["system"]  # the model is told this car is outside our data
    assert data["reply"].startswith("Mazda RX-7 ยังไม่มีในฐานข้อมูลของ KUI CAR")
    assert any("RX-7" in l["url"] for l in data["links"])


def test_rx7_llm_invented_numbers_fall_back_to_rules(monkeypatch):
    monkeypatch.setattr(chat, "pick_provider", lambda: ("fake", "k"))
    monkeypatch.setattr(chat, "_call_llm", lambda *a, **k: (
        '{"reply": "Mazda RX-7 ยังไม่มีในฐานข้อมูลครับ แรง 280 แรงม้า ราคา 2.5 ล้าน", '
        '"quick_replies": [], "outside_cars": ["Mazda RX-7"]}'))
    data = _post("rx7 ดีไหม")
    assert "280" not in data["reply"] and "2.5 ล้าน" not in data["reply"]
    assert "ยังไม่มีในฐานข้อมูล" in data["reply"]
    assert any("RX-7" in l["url"] for l in data["links"])


def test_unknown_code_rules_answer_has_search_links(monkeypatch):
    monkeypatch.setattr(chat, "pick_provider", lambda: (None, None))
    data = _post("รู้จัก kp61 ไหม")
    assert "KP61" in data["reply"] and "ยังไม่มีในฐานข้อมูล" in data["reply"]
    assert any("pantip.com/search?q=KP61" in l["url"] for l in data["links"])


def test_codes_that_are_units_or_terms_are_not_cars():
    for q in ("ev 500 กม ได้จริงไหม", "euro 5 คืออะไร", "ค่า vat 7 เปอร์เซ็นต์", "200 hp เยอะไหม"):
        assert chat.cs.car_code(q) == "", q
    assert chat.cs.classic_names(chat.cs.normalize("ที่ชาร์จ charger แบบไหนดี")) == []
    assert chat.cs.classic_names(chat.cs.normalize("corona ระบาดอีกแล้ว")) == []
    assert chat.cs.classic_names(chat.cs.normalize("ไปตีกอล์ฟ golf ที่ไหนดี")) == []
