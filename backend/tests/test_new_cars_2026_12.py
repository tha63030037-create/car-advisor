# -*- coding: utf-8 -*-
"""26 Dec 2026: 34 cars added (ids 282-315), then six Land Rovers (316-321). Two of the new brands are everyday words (Smart, Lotus), so the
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


def test_second_check_values_reach_the_catalogue():
    """data_update_2026_12f: checked values are used and are no longer listed as unverified."""
    cars = {c["id"]: c for c in CARS_V2}
    assert cars[313]["warrantyYears"] == cars[314]["warrantyYears"] == 3
    assert cars[295]["drivetrain"] == cars[296]["drivetrain"] == "AWD"
    assert cars[290]["consumption"] == "14.0 km/l" and cars[290]["economy"] == 14.0
    assert cars[308]["adas"]["aeb"] is False and "adas" not in cars[308]["estimated"]
    still_open = {c["id"] for c in CARS_V2 if c["id"] >= 282 and "Not yet verified" in c["source"]}
    assert still_open == {293, 294, 297, 310, 315}


def test_rear_photos_exist_and_carry_their_own_credit():
    rears = [c["photo"]["rear"] for c in CARS_V2 if c["photo"].get("rear")]
    assert len(rears) == 30
    for r in rears:
        assert os.path.exists(os.path.join(PHOTOS, r["file"])), r["file"]
        assert "Wikimedia Commons" in r["credit"] and "|https://commons.wikimedia.org/" in r["credit"]


LAND_ROVERS = {242, 316, 317, 318, 319, 320, 321}


def test_land_rover_line_up_matches_the_thai_price_sheet():
    cars = {c["id"]: c for c in CARS_V2 if c["brand"] == "Land Rover"}
    assert set(cars) == LAND_ROVERS
    assert {c["price"] for c in cars.values()} == {6999000, 7499000, 7999000, 8999000, 4999000, 8499000, 13799000}
    assert {c["brand_group"] for c in cars.values()} == {"euro"}
    assert all(c["official_url"] == "https://www.landrover.co.th/" for c in cars.values())
    # the 6,999,000 baht Defender is the plug-in hybrid
    assert cars[242]["fuelType"] == "hybrid" and cars[242]["horsepower"] == 404 and cars[242]["consumption"] == "2.24 km/kWh"


@pytest.mark.parametrize("q", ["land rover มีรุ่นไหน", "แลนด์โรเวอร์", "range rover มีรุ่นไหนบ้าง"])
def test_land_rover_brand_question_lists_the_brand_only(q):
    assert set(_cars(q)) == {c["name"] for c in CARS_V2 if c["id"] in LAND_ROVERS}


@pytest.mark.parametrize("q,name", [
    ("velar ราคา", "Land Rover Range Rover Velar"),
    ("เรนจ์โรเวอร์ สปอร์ต", "Land Rover Range Rover Sport"),
    ("defender 90", "Land Rover Defender 90"),
    ("defender 110 ดีเซล", "Land Rover Defender 110 Diesel"),
    ("ดีเฟนเดอร์ 130 กี่ที่นั่ง", "Land Rover Defender 130"),
])
def test_land_rover_models_are_found(q, name):
    assert _cars(q)[0] == name


def test_land_rover_words_do_not_catch_other_things():
    assert _cars("land cruiser") == ["Toyota Land Cruiser FJ"]
    assert _cars("windows defender คืออะไร") == []
    assert "Land Rover Evoque" in chat.cs.outside_names("range rover evoque ราคา", CARS_V2)


def test_land_rover_values_come_from_thai_pages():
    """data_update_2026_12h: the electric range is the one Thai pages give."""
    cars = {c["id"]: c for c in CARS_V2}
    assert [cars[i]["economy"] for i in (242, 320, 321)] == [2.24, 3.09, 3.04]
    for i in LAND_ROVERS:
        assert "Not yet verified" not in cars[i]["source"], cars[i]["name"]
        assert "landrover.co.th" in cars[i]["source"] or "zigwheels.co.th" in cars[i]["source"]
