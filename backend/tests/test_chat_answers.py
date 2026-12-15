# -*- coding: utf-8 -*-
"""Review 15 Dec 2026: money figures, basic terms and the no-charger case are answered by code."""
from app import chat
from app.chat_answers import no_charger


def ask(*texts):
    msgs = [chat.ChatMessage(role="user", content=t) for t in texts]
    return chat.consult_turn(chat.ChatRequest(messages=msgs, intent="consult"))


def test_salary_is_not_read_as_a_monthly_car_budget(monkeypatch):
    monkeypatch.setattr(chat, "pick_provider", lambda: (None, None))
    reply = ask("เงินเดือน 35000 ผ่อนไหวไหม รุ่นไหนดี").reply
    assert "10,500" in reply  # 30% of the salary
    assert "730,000" in reply


def test_instalment_for_a_stated_price(monkeypatch):
    monkeypatch.setattr(chat, "pick_provider", lambda: (None, None))
    reply = ask("ดาวน์คืออะไร รถ 6 แสน ผ่อนเดือนละเท่าไหร่").reply
    assert "8,625" in reply and "150,000" in reply


def test_down_payment_percent_and_years(monkeypatch):
    monkeypatch.setattr(chat, "pick_provider", lambda: (None, None))
    reply = ask("รถ 8 แสน ดาวน์ 20% ผ่อน 4 ปี เดือนละเท่าไหร่").reply
    assert "48 งวด" in reply and "14,933" in reply


def test_salary_against_a_price_it_cannot_carry(monkeypatch):
    monkeypatch.setattr(chat, "pick_provider", lambda: (None, None))
    assert "เกินกำลังผ่อน" in ask("เงินเดือน 18000 รถ 1.2 ล้าน ผ่อนไหวไหม").reply


def test_terms_are_explained(monkeypatch):
    monkeypatch.setattr(chat, "pick_provider", lambda: (None, None))
    assert "ดาว" in ask("NCAP ห้าดาวคืออะไร").reply
    assert "เงินก้อนแรก" in ask("ดาวน์คืออะไร").reply


def test_no_charger_leaves_pure_evs_out():
    assert no_charger("อยู่คอนโดไม่มีที่ชาร์จ") and no_charger("ที่บ้านชาร์จไม่ได้")
    assert not no_charger("ที่บ้านมีที่ชาร์จ")
    msgs = [chat.ChatMessage(role="user", content="อยู่คอนโดไม่มีที่ชาร์จ ต้องนั่ง 7 คน งบ 9 แสน แนะนำรถหน่อย")]
    ctx, _, picked = chat._consult_car_context(msgs)
    assert picked and all(c["fuelType"] != "ev" for c in picked)
    assert chat.NO_CHARGER_NOTE in ctx
