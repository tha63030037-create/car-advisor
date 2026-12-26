# -*- coding: utf-8 -*-
"""26 Dec 2026: 34 cars added (ids 282-315). Two of the new brands are everyday words (Smart, Lotus), so the
chat must find the cars without mistaking "smart tv" or the supermarket "Lotus's" for a car question."""
import os
import sys

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))
os.environ.setdefault("FEEDBACK_DATABASE_URL", "sqlite:///./test_feedback.db")

import pytest

import app.chat as chat
from app import database
from app.matching import CARS_V2

PHOTOS = os.path.join(os.path.dirname(__file__), "..", "..", "frontend", "public", "cars")


def _cars(text):
    return [c["name"] for c in chat._consult_car_context([chat.ChatMessage(role="user", content=text)], None)[2]]


@pytest.mark.parametrize("q,name", [
    ("smart 1 ดีไหม", "Smart #1"),
    ("Smart #3 ราคาเท่าไหร่", "Smart #3"),
    ("lotus emeya ราคา", "Lotus Emeya"),
    ("leapmotor b03x ดีไหม", "Leapmotor B03X"),
    ("ลีพมอเตอร์ b03x", "Leapmotor B03X"),
    ("voyah dream", "Voyah Dream"),
    ("hongqi ehs4 วิ่งได้กี่กิโล", "Hongqi EHS4"),
    ("bmw 520d ประหยัดไหม", "BMW 520d"),
    ("navara king cab", "Nissan Navara King Cab"),
    ("tank 500 ดีเซล", "GWM Tank 500 Diesel"),
    ("audi rs5", "Audi RS 5 Sportback"),
    ("x5 50e", "BMW X5 xDrive50e"),
    ("ไทรทัน เมกะแค็บ", "Mitsubishi Triton Mega Cab"),
    ("พานาเมร่า", "Porsche Panamera 4 E-Hybrid"),
])
def test_new_cars_are_found_by_name(q, name):
    assert name in _cars(q)


@pytest.mark.parametrize("q", ["รถ smart มีรุ่นไหน", "รถ lotus มีรุ่นไหน"])
def test_word_brands_are_found_after_the_word_for_car(q):
    assert len(_cars(q)) >= 2


@pytest.mark.parametrize("q", ["lotus's ไปไหม", "โลตัสเปิดกี่โมง", "smart phone ดีไหม", "smart tv ยี่ห้อไหนดี",
                               "dream car ของฉัน", "ฝันอยากได้ dream car"])
def test_everyday_words_are_not_taken_for_the_new_cars(q):
    assert _cars(q) == []


def test_no_chinese_brands_covers_the_new_chinese_brands():
    assert {"Leapmotor", "Hongqi", "Voyah"} <= set(chat.CHINESE)
    assert set(chat.CHINESE) <= set(chat.BRANDS)


def test_every_shown_car_has_its_photo_and_credit():
    for c in database.CARS:
        if c["id"] >= 282:
            assert os.path.exists(os.path.join(PHOTOS, c["photo"]["file"])), c["name"]
            assert "Wikimedia Commons" in c["photo"]["credit"], c["name"]


def test_shown_cars_have_unique_ids_and_names():
    assert len({c["id"] for c in CARS_V2}) == len(CARS_V2)
    assert len({c["name"] for c in CARS_V2}) == len(CARS_V2)
