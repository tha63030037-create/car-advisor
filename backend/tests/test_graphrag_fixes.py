# -*- coding: utf-8 -*-
"""Fixes from the GraphRAG review of 14 Dec 2026 (reviews/graphrag-review-2026-12-14.md):
[S#] numbering, honest source links for estimated values, evidence for every car, Thai car names,
keyword false positives, stricter citation check, old Pantip threads, crash notes, warranty."""
import json
import re

from app import chat, graphrag, reviews
from app.chat import ChatMessage, ChatRequest
from app.matching import CARS_V2

BY_ID = {c["id"]: c for c in CARS_V2}


def _names(ids):
    return [BY_ID[i]["name"] for i in ids]


# ---------------------------------------------------------------- #1 one retrieval per turn
DONE = {"budget": 600000, "payment": "cash", "budget_stretch": 0.1, "lifestyles": ["city", "long_trips"],
        "body_preferred": ["any"], "fuel_preferred": ["any"], "brand_only": [],
        "priorities": {k: 2 for k in chat.cfg.CRITERIA}}
ALL_ASKED = ["budget", "income", "stretch", "usage", "design", "fuel", "brand", "priorities"]


def test_followup_shows_the_sources_the_model_was_given(monkeypatch):
    """The user raises the budget, so the top 3 changes. [S1] on screen must be the S1 the model read."""
    seen = {}

    def fake_llm(provider, key, system, history, json_mode=False):
        # the first spec source (the price lines would trip the price guard, which is not under test)
        sid, seen["s1"] = next((i, t) for i, t in re.findall(r"^  \[(S\d+)\] ([^\n]*?)(?: — https?://\S+)?$", system, re.M)
                               if "ราคา" not in t)
        seen["sid"] = sid
        num = re.findall(r"\d+(?:\.\d+)?", seen["s1"].split(":", 1)[1])[0]
        crit = dict(DONE, budget=1500000)
        return json.dumps({"criteria": crit, "ack": "คันแรกในลิสต์ตัวเลข %s [%s] ครับ" % (num, sid),
                           "question": "", "topic": None}, ensure_ascii=False)

    monkeypatch.setattr(chat, "pick_provider", lambda: ("groq", "test"))
    monkeypatch.setattr(chat, "_call_llm", fake_llm)
    req = ChatRequest(messages=[ChatMessage(role="user", content="เพิ่มงบเป็น 1.5 ล้าน")],
                      criteria=dict(DONE), asked=list(ALL_ASKED))
    r = chat.chat_turn(req)
    after_crit = chat._followup_context(r.criteria)[1]["results"][:3]
    after = chat._graph_context(r.criteria, "", [x["id"] for x in after_crit])
    sid = seen["sid"]
    old_shown = next(x["text"] for x in after["sources"] if x["id"] == sid)
    assert old_shown != seen["s1"]  # the old code (second retrieval) would have shown this one
    assert "[%s]" % sid in r.reply
    assert [x["id"] for x in r.sources] == [sid] and r.sources[0]["text"] == seen["s1"]


def test_reply_without_citations_shows_no_sources():
    g = graphrag.retrieve([1], ["city"], "")
    assert chat._cited_sources("Yaris Ativ เหมาะกับในเมืองครับ", g) == []
    shown = chat._shown_paths(g, [])
    assert shown and all(p["source"] is None for p in shown)


# ---------------------------------------------------------------- #2 estimated values are not linked
def test_estimated_spec_has_no_link_and_says_estimate():
    ch = graphrag.graph()["chunks"]
    isofix = ch["car:1:spec:isofix"]  # Yaris Ativ ISOFIX is an estimate
    assert isofix["estimated"] and isofix["url"] is None and isofix["source_kind"] == "estimate"
    # an unconfirmed yes/no says so instead of "มี" (retest 16 Dec 2026)
    assert graphrag.UNVERIFIED_TH in isofix["text"] and "มี" not in isofix["text"].split(":")[1].replace("ยังไม่ยืนยัน ต้องถามโชว์รูม", "")
    for k, c in ch.items():
        if c.get("estimated"):
            assert c["url"] is None and c["source_kind"] == "estimate", k


def test_spec_links_come_from_the_part_of_the_source_that_names_the_field():
    src = ("Specs verified 2026-12-08: toyota.co.th (Yaris Ativ) · Price MY2026 (569,000): car250.com/a.html"
           " · Ground clearance 160 mm: headlightmag.com/?p=328029")
    assert graphrag.field_url(src, "ground_clearance") == "https://headlightmag.com/?p=328029"
    assert graphrag.field_url(src, "price") == "https://car250.com/a.html"
    assert graphrag.field_url(src, "seats") == "https://toyota.co.th"  # read from the spec sheet
    assert graphrag.field_url("New model. Price 629,900", "ground_clearance") is None


def test_price_links_to_where_the_price_was_read():
    p = graphrag.graph()["chunks"]["car:1:price"]
    assert "car250.com" in p["url"] and p["source_kind"] == "price"


# ---------------------------------------------------------------- #3 every car gets evidence
def test_three_cars_five_needs_every_car_has_evidence():
    r = graphrag.retrieve([1, 22, 83], ["city", "long_trips", "kids", "cargo", "people"], "")
    per = {cid: sum(1 for s in r["sources"] if s["car_id"] == cid) for cid in (1, 22, 83)}
    assert min(per.values()) >= 10, per
    assert len(r["sources"]) <= 36
    # spec evidence comes before owner threads
    kinds = [s["topic"] for s in r["sources"]]
    assert kinds.index("owners") > kinds.index("spec")
    # every path with a value has a citation (only "not an EV" lines have none)
    assert all(p["source"] or p["value"] == graphrag.NOT_EV for p in r["paths"])
    # the first lines of the path list cover all 3 cars (the UI shows 6)
    assert {p["car_id"] for p in r["paths"][:3]} == {1, 22, 83}


def test_retrieve_reports_cars_it_did_not_walk():
    r = graphrag.retrieve([1, 22, 83, 84, 85, 999999], ["city"], "")
    assert r["car_ids"] == [1, 22, 83, 84] and r["dropped_car_ids"] == [85, 999999]


# ---------------------------------------------------------------- #4 Thai and short car names
def test_thai_and_short_names_link_to_cars():
    cases = {
        "ยาริส เอทีฟ กับ ซีวิค": ["Toyota Yaris Ativ", "Honda Civic e:HEV"],
        "ซิตี้ กับ Atto 3": ["Honda City", "BYD Atto 3"],
        "ฟอร์จูนเนอร์ กับ MG4": ["Toyota Fortuner", "MG4 Electric"],
        "BYD Sealion 7 กับ BYD Seal": ["BYD Sealion 7", "BYD Seal"],
        "Toyota Yaris Ativ ดีไหม": ["Toyota Yaris Ativ"],
    }
    for q, want in cases.items():
        assert _names(graphrag.link_entities(q)["cars"]) == want, q


# ---------------------------------------------------------------- #5 keyword false positives
def test_keywords_do_not_fire_on_lookalike_words():
    e = graphrag.link_entities("สุดท้ายแล้ว ใช้ระยะยาวคันไหนดี")
    assert "boot" not in e["attributes"] and "length" not in e["attributes"]
    assert "crash" in graphrag.link_entities("ผล NCAP เป็นยังไง")["attributes"]  # upper case works
    assert "problem" not in reviews.themes_of("ผ่านระดับ 5 ดาว")
    assert "problem" in reviews.themes_of("เครื่องดับกลางทาง")


# ---------------------------------------------------------------- #6 citation must fit the claim
def test_citation_without_number_must_match_topic_and_car():
    g = graphrag.retrieve([1, 22], ["kids"], "")
    sid = {(s["car_id"], s["topic"], s.get("attr")): s["id"] for s in g["sources"]}
    price1, iso1, iso22 = sid[(1, "price", None)], sid[(1, "spec", "isofix")], sid[(22, "spec", "isofix")]
    out = chat._keep_known_citations("Yaris Ativ มี ISOFIX [%s]" % price1, g)
    assert "[%s]" % price1 not in out
    out = chat._keep_known_citations("Yaris Ativ มี ISOFIX [%s]" % iso1, g)
    assert "[%s]" % iso1 in out
    out = chat._keep_known_citations("Honda City มี ISOFIX [%s]" % iso1, g)  # another car's source
    assert "[%s]" % iso1 not in out
    out = chat._keep_known_citations("ทั้งคู่มี ISOFIX [%s][%s]" % (iso1, iso22), g)
    assert "[%s]" % iso1 in out and "[%s]" % iso22 in out


# ---------------------------------------------------------------- #7 Pantip: old generations, all links
def test_old_generation_threads_are_not_evidence():
    assert graphrag._old_generation("City 2009 แอร์ไม่เย็น") and graphrag._old_generation("Camry ปี 2547")
    assert not graphrag._old_generation("City 2024 ดีไหม") and not graphrag._old_generation("ผ่อน 12000 ต่อเดือน")
    for k, c in graphrag.graph()["chunks"].items():
        if c["topic"] == "owners":
            assert len(c["urls"]) >= 1 and c["urls"][0] == c["url"]
            for title in re.findall(r'"([^"]*)"', c["text"]):
                assert not graphrag._old_generation(title), (k, title)


# ---------------------------------------------------------------- #8 crash tests say what they are
def test_crash_text_is_honest():
    no_test = next(c for c in CARS_V2 if not c.get("crash_tests"))
    r = graphrag.retrieve([no_test["id"]], ["kids"], "")
    crash = next(p for p in r["paths"] if p["attribute"] == "crash")
    assert "ยังไม่มีผลทดสอบ" in crash["value"] and "3 ดาว" in crash["value"] and crash["source"]
    atto3 = [c["text"] for k, c in graphrag.graph()["chunks"].items() if k.startswith("car:83:safety:")]
    assert atto3 and all("ตลาดต่างประเทศ" in t for t in atto3)
    yaris = graphrag.graph()["chunks"]["car:1:safety:ASEAN NCAP:None"]["text"]
    assert "ไม่ระบุปี" in yaris


# ---------------------------------------------------------------- #10 warranty and data we do not have
def test_warranty_is_evidence_and_missing_data_is_said():
    r = graphrag.retrieve([], [], "Toyota Yaris Ativ รับประกันกี่ปี")
    assert any(s.get("attr") == "warranty" and "3 ปี" in s["text"] for s in r["sources"])
    r = graphrag.retrieve([83], [], "ประกันแบตกี่ปี")
    assert "ev_range" not in r["entities"]["attributes"]
    assert "ไม่มี" in r["context"] and "แบตเตอรี่" in r["context"]
    r = graphrag.retrieve([12], [], "ลุยน้ำได้ลึกแค่ไหน")
    assert "ความลึกลุยน้ำ" in r["context"]


# ---------------------------------------------------------------- fix review 15 Dec, A/C/D
def test_unverified_consumption_is_not_linked_as_a_spec():
    src = ("Specs: FWD 224 PS: paultan.org/a Not yet verified: airbags, consumption, warranty"
           " · EV range 600 km NEDC: headlightmag.com/b")
    assert graphrag.field_url(src, "energy_cost") is None
    assert graphrag.field_url(src, "seats") == "https://paultan.org/a"
    for car in CARS_V2:
        ch = graphrag.graph()["chunks"].get("car:%d:spec:energy_cost" % car["id"])
        if ch and graphrag._not_verified(car.get("source"), "consumption"):
            assert ch["source_kind"] in ("estimate", "calculated"), car["name"]
            if ch["source_kind"] == "estimate":
                assert ch["url"] is None


def test_calculated_consumption_is_labelled():
    calc = [c for c in graphrag.graph()["chunks"].values() if c["source_kind"] == "calculated"]
    assert len(calc) >= 40
    assert all("คำนวณ" in c["text"] and c["attr"] == "energy_cost" for c in calc)
    bz = graphrag.graph()["chunks"]["car:126:spec:energy_cost"]  # Toyota bZ4X
    assert bz["source_kind"] == "calculated" and bz["url"] is None  # its spec page says "not yet verified"


def test_four_cars_many_needs_still_get_prices():
    ids = [1, 22, 83, 84]
    r = graphrag.retrieve(ids, ["city", "long_trips", "kids", "cargo"], "")
    assert {s["car_id"] for s in r["sources"] if s["topic"] == "price"} == set(ids)


def test_more_thai_names_and_length_words():
    e = graphrag.link_entities("ดีแมคซ์ ยาวเท่าไหร่")
    assert _names(e["cars"]) and all("D-Max" in n for n in _names(e["cars"]))
    assert "length" in e["attributes"]
