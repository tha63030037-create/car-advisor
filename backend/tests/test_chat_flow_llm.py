# -*- coding: utf-8 -*-
"""The chat is a fixed sequence: money (budget, income, stretch) > usage > body > fuel > brand > ranking.
The model only acknowledges and extracts; it cannot re-ask, skip or reorder, and the [] it sends
for fields it did not hear must not erase earlier answers."""
import json, os, sys
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))
from app import chat
from app.chat import ChatRequest, ChatMessage, parse_ranking

MONEY = {"budget": 800000, "payment": "cash", "budget_stretch": 0.1}
MONEY_ASKED = ["budget", "income", "stretch"]


def _turn(monkeypatch, model_json, criteria, asked, said="ok"):
    monkeypatch.setattr(chat, "pick_provider", lambda: ("groq", "test"))
    monkeypatch.setattr(chat, "_call_llm", lambda *a, **k: json.dumps(model_json, ensure_ascii=False))
    req = ChatRequest(messages=[ChatMessage(role="user", content=said)], criteria=criteria, asked=asked)
    return chat.chat_turn(req)


def test_sequence_order():
    c, asked, seen = {}, [], []
    fill = {"budget": ("budget", 800000), "income": ("payment", "cash"), "stretch": ("budget_stretch", 0.1),
            "usage": ("lifestyles", ["city"]), "design": ("body_preferred", ["suv"]), "fuel": ("fuel_preferred", ["any"]),
            "brand": None, "priorities": ("priorities", {k: 2 for k in chat.cfg.CRITERIA})}
    while (t := chat.next_topic(c, asked)) is not None:
        seen.append(t); asked.append(t)
        if fill[t]:
            c[fill[t][0]] = fill[t][1]
    assert seen == ["budget", "income", "stretch", "usage", "design", "fuel", "brand", "priorities"]


def _no_keys(monkeypatch):
    for k in ("ANTHROPIC_API_KEY", "GEMINI_API_KEY", "GROQ_API_KEY"):
        monkeypatch.delenv(k, raising=False)


def test_first_question_is_the_combined_money_question(monkeypatch):
    _no_keys(monkeypatch)
    r = chat.chat_turn(ChatRequest(messages=[], criteria={}, asked=[]))
    assert r.reply.startswith(chat.GREETING + "\n\nข้อ 1/5 การเงิน · ")
    assert r.asked == ["budget", "income", "stretch"] and r.quick_replies == chat.QUESTIONS["money"][1]


def test_one_money_answer_fills_all_three_and_moves_on(monkeypatch):
    _no_keys(monkeypatch)
    for said, want in (("งบ 8 แสน เกินได้นิดหน่อย รายได้ 4 หมื่น", (800000, 0.1, 40000, "finance")),
                       ("งบ 1.5 ล้าน ห้ามเกิน ซื้อเงินสด", (1500000, 0.0, None, "cash"))):
        r = chat.chat_turn(ChatRequest(messages=[ChatMessage(role="user", content=said)], criteria={}, asked=list(MONEY_ASKED)))
        c = r.criteria
        assert (c.get("budget"), c.get("budget_stretch"), c.get("monthly_income"), c.get("payment")) == want, said
        assert r.next_topic == "usage" and "ข้อ 2/5" in r.reply
    for q in chat.QUESTIONS["money"][1]:  # every button is a full answer
        r = chat.chat_turn(ChatRequest(messages=[ChatMessage(role="user", content=q)], criteria={}, asked=list(MONEY_ASKED)))
        assert r.next_topic == "usage", q


def test_missing_budget_is_followed_up_alone(monkeypatch):
    _no_keys(monkeypatch)
    r = chat.chat_turn(ChatRequest(messages=[ChatMessage(role="user", content="ซื้อเงินสด เกินได้นิดหน่อย")], criteria={},
                                   asked=list(MONEY_ASKED)))
    assert r.next_topic == "budget" and "ข้อ 1/5 งบ · " + chat.QUESTIONS["budget"][0] in r.reply


def test_empty_lists_do_not_wipe_earlier_answers(monkeypatch):
    crit = dict(MONEY, lifestyles=["city"], brand_exclude=["BYD"])
    r = _turn(monkeypatch, {"ack": "รับทราบครับ", "criteria": {"lifestyles": [], "brand_exclude": [], "body_preferred": []}},
              crit, MONEY_ASKED + ["usage"])
    assert r.criteria["lifestyles"] == ["city"] and r.criteria["brand_exclude"] == ["BYD"]
    assert r.next_topic == "design"


def test_model_question_is_replaced_by_the_sequence(monkeypatch):
    r = _turn(monkeypatch, {"ack": "รับทราบครับ", "question": "ใช้รถทำอะไรเป็นหลักครับ", "topic": "usage", "criteria": {}},
              dict(MONEY, lifestyles=["city"]), MONEY_ASKED + ["usage"])
    assert r.next_topic == "design" and "ใช้รถทำอะไร" not in r.reply
    assert "ข้อ 3/5 · " + chat.QUESTIONS["design"][0] in r.reply and r.quick_replies == chat.QUESTIONS["design"][1]


def test_model_cannot_skip_budget(monkeypatch):
    r = _turn(monkeypatch, {"ack": "ได้ครับ", "question": "ชอบรถทรงไหนครับ", "topic": "design", "criteria": {}}, {}, ["budget"])
    assert r.next_topic == "budget" and chat.QUESTIONS["budget"][0] in r.reply and "สวัสดี" not in r.reply


def test_budget_is_asked_again_at_the_end_until_given(monkeypatch):
    crit = {"payment": "cash", "budget_stretch": 0.1, "lifestyles": ["city"], "fuel_preferred": ["any"],
            "body_preferred": ["suv"], "priorities": {k: 2 for k in chat.cfg.CRITERIA}}
    asked = ["budget", "budget", "income", "stretch", "usage", "design", "fuel", "brand", "priorities"]
    r = _turn(monkeypatch, {"ack": "ขอบคุณครับ", "criteria": {}}, crit, asked)
    assert r.next_topic == "budget" and r.done is False


def test_income_means_finance_and_moves_to_stretch(monkeypatch):
    r = _turn(monkeypatch, {"ack": "รับทราบครับ", "criteria": {}}, {"budget": 800000}, ["budget", "income"], said="รายได้ 5 หมื่น")
    assert r.criteria["monthly_income"] == 50000 and r.criteria["payment"] == "finance"
    assert r.next_topic == "stretch"


def test_ranking_is_read_by_order():
    pr = parse_ranking("ขุมพลัง > งบ > การใช้งาน > แบรนด์ > ดีไซน์")
    assert pr == {"powertrain": 3, "budget": 3, "lifestyle": 2, "brand": 2, "design": 1}
    assert parse_ranking("งบสำคัญสุด") is None
    for q in chat.QUESTIONS["priorities"][1]:  # every ranking button parses to a full ranking
        assert sorted(parse_ranking(q).values()) == [1, 2, 2, 3, 3]


def test_done_after_ranking(monkeypatch):
    crit = dict(MONEY, lifestyles=["city"], body_preferred=["suv"], fuel_preferred=["any"])
    asked = MONEY_ASKED + ["usage", "design", "fuel", "brand", "priorities"]
    r = _turn(monkeypatch, {"ack": "ขอบคุณครับ", "criteria": {}}, crit, asked,
              said="ขุมพลัง > งบ > การใช้งาน > ดีไซน์")
    assert r.criteria["priorities"]["powertrain"] == 3 and r.done is True and r.next_topic is None


def test_model_may_word_the_right_topic_its_own_way(monkeypatch):
    q = "มีน้องเล็กด้วย ชอบทรงไหนครับ SUV ขึ้นลงง่าย หรือเก๋งนั่งสบาย"
    r = _turn(monkeypatch, {"ack": "มีลูกเล็กต้องเน้นพื้นที่หลังครับ", "question": "ข้อ 3/5 · " + q, "topic": "design", "criteria": {}},
              dict(MONEY, lifestyles=["kids"]), MONEY_ASKED + ["usage"])
    assert r.reply == "มีลูกเล็กต้องเน้นพื้นที่หลังครับ\n\nข้อ 3/5 · " + q
    assert r.quick_replies == chat.QUESTIONS["design"][1]


def test_anything_counts_as_an_answer(monkeypatch):
    base = dict(MONEY, lifestyles=["city"])
    for said in ("อะไรก็ได้", "ทรงไหนก็ได้ครับ", "ไม่สนใจ", "แล้วแต่เลย"):
        r = _turn(monkeypatch, {"ack": "รับทราบครับ", "criteria": {}}, base, MONEY_ASKED + ["usage", "design"], said=said)
        assert r.next_topic == "fuel", said
    for k in ("ANTHROPIC_API_KEY", "GEMINI_API_KEY", "GROQ_API_KEY"):
        monkeypatch.delenv(k, raising=False)
    r = chat.chat_turn(ChatRequest(messages=[ChatMessage(role="user", content="อะไรก็ได้")], criteria=base,
                                   asked=MONEY_ASKED + ["usage", "design"]))
    assert r.next_topic == "fuel"


def test_anything_does_not_skip_budget(monkeypatch):
    r = _turn(monkeypatch, {"ack": "ได้ครับ", "criteria": {}}, {}, ["budget"], said="อะไรก็ได้")
    assert r.next_topic == "budget"


def test_free_text_answer_moves_on_and_is_read_by_rules(monkeypatch):
    # the live bug: the model understood "touring" but left lifestyles empty, so 2/5 was asked again
    r = _turn(monkeypatch, {"ack": "เข้าใจว่าใช้เที่ยวเป็นหลักครับ", "criteria": {"lifestyles": []}}, dict(MONEY),
              MONEY_ASKED + ["usage"], said="พี่ก็ขับรถไปเที่ยวตะเวนตาจะแตะของพี่นั่นแหละน้องนะ")
    assert r.next_topic == "design" and "long_trips" in r.criteria["lifestyles"]


def test_any_free_text_answer_advances_every_question(monkeypatch):
    crit, asked, seen = {"budget": 800000}, ["budget", "income"], []
    for _ in range(6):
        r = _turn(monkeypatch, {"ack": "รับทราบครับ", "criteria": {}}, crit, asked, said="ก็แบบที่เหมาะกับพี่แหละ")
        crit, asked = r.criteria, r.asked
        seen.append(r.next_topic)
    assert seen == ["stretch", "usage", "design", "fuel", "brand", "priorities"]


def test_question_back_does_not_advance(monkeypatch):
    r = _turn(monkeypatch, {"ack": "ไฮบริดประหยัดตอนรถติดครับ", "criteria": {}}, dict(MONEY, lifestyles=["city"], body_preferred=["suv"]),
              MONEY_ASKED + ["usage", "design", "fuel"], said="แบบไหนประหยัดสุดครับ")
    assert r.next_topic == "fuel"


def test_suits_is_not_dog():
    assert "bulky" not in (chat.rules_extract("เอาที่เหมาะกับครอบครัว", {}).get("lifestyles") or [])
    assert "bulky" in chat.rules_extract("มีหมาไปด้วย", {})["lifestyles"]


def test_card_picker_scores_are_kept(monkeypatch):
    pr = {"budget": 3, "lifestyle": 3, "design": 3, "powertrain": 1, "brand": 1}
    crit = dict(MONEY, lifestyles=["city"], body_preferred=["suv"], fuel_preferred=["any"], priorities=pr)
    asked = MONEY_ASKED + ["usage", "design", "fuel", "brand", "priorities"]
    said = "ให้คะแนนการ์ดแล้ว · สำคัญที่สุด: งบประมาณ, การใช้งาน, รูปทรงดีไซน์ · ไม่ค่อยสำคัญ: ขุมพลัง, แบรนด์"
    r = _turn(monkeypatch, {"ack": "ขอบคุณครับ", "criteria": {"priorities": {"budget": 1, "lifestyle": 1, "design": 1, "powertrain": 3, "brand": 3}}},
              crit, asked, said=said)
    assert r.criteria["priorities"] == pr and r.done is True
    _no_keys(monkeypatch)
    r = chat.chat_turn(ChatRequest(messages=[ChatMessage(role="user", content=said)], criteria=crit, asked=asked))
    assert r.criteria["priorities"] == pr and r.done is True


def test_followup_after_done_does_not_repeat_canned_summary(monkeypatch):
    pr = {"budget": 3, "lifestyle": 3, "design": 1, "powertrain": 3, "brand": 1}
    crit = dict(MONEY, budget=500000, payment="cash", lifestyles=["kids"], body_preferred=["suv", "hatchback"],
                fuel_preferred=["ev"], priorities=pr)
    asked = MONEY_ASKED + ["usage", "design", "fuel", "brand", "priorities"]
    ans = "ในงบ 5 แสน นอกจาก 3 อันดับแรกยังมี Wuling Binguo EV กับ GAC AION UT ครับ หรือถ้าลองเพิ่มงบอีก 1 แสนจะได้ดู BYD Dolphin ด้วยครับ"
    r = _turn(monkeypatch, {"ack": ans, "question": "", "criteria": {}}, crit, asked,
              said="มีรุ่นอื่นอีกมั้ยน้องนอกจากอันนี้")
    assert r.done is True
    assert not r.reply.startswith("ได้ข้อมูลครบแล้วครับ")
    assert "Wuling Binguo EV" in r.reply
    assert len(r.quick_replies) >= 2
    # rules fallback also gives helpful alternatives instead of repeating the canned summary
    _no_keys(monkeypatch)
    r2 = chat.chat_turn(ChatRequest(messages=[ChatMessage(role="user", content="ไม่ชอบอะ มีอีกมั้ย")], criteria=crit, asked=asked))
    assert r2.done is True and not r2.reply.startswith("ได้ข้อมูลครบแล้วครับ") and len(r2.quick_replies) >= 2
