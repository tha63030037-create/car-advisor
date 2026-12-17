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


def test_consult_scoring_question_explains_5_factors_and_links_how_it_works(monkeypatch):
    import app.chat as chat

    monkeypatch.setattr(chat, "pick_provider", lambda: (None, None))

    r = client.post(
        "/api/chat",
        json={
            "messages": [{"role": "user", "content": "น้องเอาคะแนนอะไรไปคิดบ้างอะ"}],
            "criteria": {},
            "asked": [],
            "intent": "consult",
        },
    )
    assert r.status_code == 200
    data = r.json()
    assert data["engine"] == "rules"
    for term in ("งบประมาณ", "การใช้งาน", "ขุมพลัง", "แบรนด์"):
        assert term in data["reply"]
    assert any(l.get("url") == "/how-it-works" for l in data.get("links", []))


def test_consult_comparison_followup_retains_both_cars_and_passes_guardrail(monkeypatch):
    import app.chat as chat

    msgs = [
        chat.ChatMessage(role="user", content="Subaru Forester ดีไหม"),
        chat.ChatMessage(role="assistant", content="Subaru Forester เป็น SUV ขับเคลื่อน AWD ที่เหมาะกับสายลุยและครอบครัวครับ"),
        chat.ChatMessage(role="user", content="น้องรูมทำไมเมื่อกี้เทียบกับ MINI Countryman แล้ว MINI Countryman ได้คะแนนน้อยกว่าอะ"),
    ]
    ctx_txt, allowed_cars, picked_cars = chat._consult_car_context(msgs)
    names = [c["name"] for c in picked_cars]
    assert any("MINI Countryman" in n for n in names), f"Missing MINI Countryman in {names}"
    assert any("Subaru Forester" in n for n in names), f"Missing Subaru Forester in {names}"

    monkeypatch.setattr(chat, "pick_provider", lambda: (None, None))
    r = client.post(
        "/api/chat",
        json={
            "messages": [m.model_dump() for m in msgs],
            "criteria": {},
            "asked": [],
            "intent": "consult",
        },
    )
    assert r.status_code == 200
    data = r.json()
    assert data["engine"] == "rules"
    assert any(l.get("url") == "/how-it-works" for l in data.get("links", []))



def test_consult_links_follow_cars_named_in_reply_not_whole_budget_browse(monkeypatch):
    """A budget browse sends up to 8 cars to the model; the buttons must show the car Roomi recommends,
    not the first cars of the browse list (pickups appeared under a family-car answer)."""
    import app.chat as chat

    msgs = [chat.ChatMessage(role="user", content="งบ 9 แสน มีลูก 2 คน ขับในเมือง แนะนำหน่อย")]
    _, _, picked = chat._consult_car_context(msgs)
    assert len(picked) >= 4
    chosen = picked[3]

    monkeypatch.setattr(chat, "pick_provider", lambda: ("fake", "k"))
    monkeypatch.setattr(
        chat, "_call_llm",
        lambda *a, **k: '{"reply": "แนะนำ %s ครับ เหมาะกับครอบครัวในเมือง", "quick_replies": []}' % chosen["name"],
    )
    r = client.post(
        "/api/chat",
        json={"messages": [m.model_dump() for m in msgs], "criteria": {}, "asked": [], "intent": "consult"},
    )
    assert r.status_code == 200
    data = r.json()
    car_urls = [l["url"] for l in data.get("links", []) if l["url"].startswith("/car/")]
    assert car_urls == ["/car/%s" % chosen["id"]], car_urls


def test_consult_scoring_question_does_not_show_car_buttons_from_earlier_turns(monkeypatch):
    import app.chat as chat

    monkeypatch.setattr(chat, "pick_provider", lambda: (None, None))
    msgs = [
        {"role": "user", "content": "Omoda 4 EV ดีไหม"},
        {"role": "assistant", "content": "Omoda 4 EV เหมาะกับขับในเมืองครับ"},
        {"role": "user", "content": "KUI CAR ให้คะแนนรถยังไง"},
    ]
    r = client.post("/api/chat", json={"messages": msgs, "criteria": {}, "asked": [], "intent": "consult"})
    assert r.status_code == 200
    links = r.json().get("links", [])
    assert not any(l["url"].startswith("/car/") for l in links), links
    assert any(l["url"] == "/how-it-works" for l in links)


def test_fix_terms_replaces_bad_domain_transliteration():
    import app.chat as chat

    assert chat._fix_terms("การใช้งานจริง (7 ดอมิน)") == "การใช้งานจริง (7 แบบ)"
    assert chat._fix_terms("7 โดเมน") == "7 แบบ"


def test_fix_terms_replaces_code_names_with_thai_words():
    import app.chat as chat

    live = "คำนวณคะแนนรวมแยกเป็น price_score (ตามสัดส่วนราคา‑งบ) และ fit_score (ตามสเปก‑การใช้งาน)"
    out = chat._fix_terms(live)
    assert "price_score" not in out and "fit_score" not in out
    assert "คะแนนราคา" in out and "คะแนนสเปกตรงโจทย์" in out
    assert chat._fix_terms("คะแนนราคา (price_score) กับคะแนนสเปกตรงโจทย์ (fit_score)") == "คะแนนราคา กับคะแนนสเปกตรงโจทย์"
    assert "matching_config" not in chat._fix_terms("ตามเกณฑ์ (matching_config.py) ครับ")


def test_scoring_prompt_has_no_code_names():
    import app.chat as chat

    body = chat.HOW_IT_WORKS_CONTEXT.split("\n", 4)[-1]  # skip the rule line that lists the banned names
    for name in ("price_score", "fit_score", "matching_config", "(budget)", "(design)", "(powertrain)", "(brand)"):
        assert name not in body, name


def test_consult_finds_number_models_and_other_market_names():
    from app.chat import _consult_car_context, ChatMessage, _keep_known_citations, OUTSIDE_SAID_RE, _drop_vague_other
    _, _, picked = _consult_car_context([ChatMessage(role="user", content="ฮอนด้า ซิตี้ กับ มาสด้า 2 คันไหนประหยัดกว่า")])
    names = [c["name"] for c in picked]
    assert "Honda City" in names and any(n.startswith("Mazda2") for n in names)
    _, _, picked = _consult_car_context([ChatMessage(role="user", content="BYD Seagull ดีไหม")])
    assert [c["name"] for c in picked] == ["BYD Atto 1"]
    _, _, picked = _consult_car_context([ChatMessage(role="user", content="โตโยต้า 7 ที่นั่ง งบ 5 แสน")])
    assert picked == []
    assert OUTSIDE_SAID_RE.search("Ferrari 296 GTB ไม่ได้อยู่ในฐานข้อมูลของ KUI CAR")
    cut = _drop_vague_other("ไม่มีข้อมูลราคาครับ แต่เรามีรุ่นอื่นในฐานข้อมูลที่อาจตรงกับความต้องการของคุณครับ")
    assert "รุ่นอื่น" not in cut and cut
    g = {"sources": [{"id": "S1", "text": "ราคาเริ่มต้นในไทย 989,000 บาท"}]}
    out = _keep_known_citations("ราคา 989,000 บาท [S1] แรง 122 แรงม้า [​S1]", g)
    assert out.count("[S1]") == 1 and "​" not in out


def test_links_follow_thai_names_in_the_reply():
    from app.chat import _consult_car_context, ChatMessage, _links_for_reply
    q = "ฮอนด้า ซิตี้ กับ มาสด้า 2 คันไหนประหยัดกว่า"
    _, _, picked = _consult_car_context([ChatMessage(role="user", content=q)])
    links = _links_for_reply("ฮอนด้า ซิตี้ 20 km/l ส่วนมาสด้า 2 19 km/l ซิตี้ประหยัดกว่าเล็กน้อยครับ", q, picked)
    urls = [l["url"] for l in links]
    assert "/car/22" in urls and ("/car/36" in urls or "/car/37" in urls)


def test_budget_is_the_users_number_no_margin():
    from app import consult_search as cs
    from app.matching import CARS_V2
    f = cs.parse_filters("งบ 8 แสน 7 ที่นั่ง")
    assert all(c["price"] <= 800000 for c in cs.browse(CARS_V2, f))
    assert "800,000" in cs.describe(f) and "840,000" not in cs.describe(f)
    assert "525,000" not in cs.describe(cs.parse_filters("โตโยต้า 7 ที่นั่ง งบ 5 แสน"))


def test_this_one_in_a_comparison_means_the_car_just_discussed():
    """17 Dec 2026: after talking about Mirage, 'Mazda2 Hatchback กับคนนี้เทียบกันสิ' matched Mazda2
    Hatchback + Sedan, never looked back, and the bot said Mirage was not in the database."""
    import app.chat as chat
    msgs = [
        chat.ChatMessage(role="user", content="Mitsubishi Mirageคันนี้"),
        chat.ChatMessage(role="assistant", content="Mitsubishi Mirage มีราคาเริ่มต้นที่ 509,000 บาท มี 5 ประตู แฮทช์แบ็ก"),
        chat.ChatMessage(role="user", content="Mazda2 Hatchback กับคนนี้เทียบกันสิ"),
    ]
    _, allowed, picked = chat._consult_car_context(msgs)
    names = [c["name"] for c in picked]
    assert "Mitsubishi Mirage" in names and "Mazda2 Hatchback" in names
    assert ("Mitsubishi Mirage", 509000) in allowed


def test_comparison_without_this_one_does_not_pull_old_cars():
    import app.chat as chat
    msgs = [
        chat.ChatMessage(role="user", content="Mitsubishi Mirage"),
        chat.ChatMessage(role="assistant", content="Mitsubishi Mirage ราคา 509,000 บาท"),
        chat.ChatMessage(role="user", content="เทียบ Mazda2 Hatchback กับ Mazda2 Sedan"),
    ]
    _, _, picked = chat._consult_car_context(msgs)
    assert "Mitsubishi Mirage" not in [c["name"] for c in picked]
