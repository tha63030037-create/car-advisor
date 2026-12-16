# -*- coding: utf-8 -*-
"""Regression tests for the 26 Nov 2026 scoring review (results looked arbitrary)."""
from app.matching import CARS_V2, Criteria, recommend, score_safety

BY_NAME = {c["name"]: c for c in CARS_V2}


UI_DEFAULT = dict(budget=3, lifestyle=3, design=1, powertrain=2, brand=1)  # card zones the page starts with


def run(**kw):
    base = dict(budget=900000, lifestyles=["city"], priorities=UI_DEFAULT, top_n=200)
    base.update(kw)
    return recommend(Criteria(**base))


def test_untested_cars_never_beat_a_well_equipped_five_star_car():
    untested = [score_safety(c) for c in CARS_V2 if c.get("crash_stars") is None]
    best_five = max(score_safety(c) for c in CARS_V2 if c.get("crash_stars") == 5)
    assert max(untested) < best_five
    assert min(untested) > 0  # unknown is a middle result, never 0


def test_cards_with_no_preference_drop_out_of_the_match_percent():
    # Thanaree 14 Dec 2026 (scoring audit, option ก): "อะไรก็ได้" cards no longer give every car free
    # points; they get weight 0 and the cards the buyer cares about are re-scaled to 100%
    r = run(lifestyles=[], body_preferred=[])
    assert set(r["inactive_criteria"]) == {"lifestyle", "design", "powertrain", "brand"}
    assert r["effective_weights_pct"]["budget"] == 100
    for row in r["results"]:
        assert set(row["contribution"]) == {"budget", "lifestyle", "design", "powertrain", "brand"}
        assert row["criteria"]["lifestyle"] == 0.5 and row["criteria"]["design"] == 1.0  # still shown
        assert row["points"]["design"]["max"] == 0 and row["points"]["lifestyle"]["max"] == 0
        assert abs(row["score"] - 100 * row["criteria"]["budget"]) < 0.2


def test_match_percent_uses_only_the_cards_the_buyer_answered():
    from app.matching import CARS_V2
    c = Criteria(budget=1000000, lifestyles=["city"], body_preferred=["suv"], fuel_preferred=["any"],
                 priorities={"budget": 3, "lifestyle": 3, "design": 1, "powertrain": 2, "brand": 1})
    r = recommend(c)
    assert set(r["inactive_criteria"]) == {"powertrain", "brand"}
    assert r["effective_weights_pct"] == {"budget": 43, "lifestyle": 43, "design": 14, "powertrain": 0, "brand": 0}
    row = r["results"][0]
    expect = 100 * (3 * row["criteria"]["budget"] + 3 * row["criteria"]["lifestyle"] + row["criteria"]["design"]) / 7
    assert abs(row["score"] - expect) < 0.2


def test_long_sedan_is_not_compact():
    assert BY_NAME["BYD Seal 6"]["_features"]["compact"] < 0.3
    assert BY_NAME["Toyota Yaris Cross"]["_features"]["compact"] > 0.6


def test_city_weights_energy_cost_and_length_equally():
    # 14 Dec 2026 audit item 4: city = (energy cost per km + length) / 2 (was 2:1 from 5 Dec)
    for car in BY_NAME.values():
        f = car["_features"]
        if f["city_cost"] is None or f["compact"] is None:
            continue
        expected = (f["city_cost"] + f["compact"]) / 2
        assert abs(car["lifestyle_fit"]["city"] - expected) < 1e-3


def test_work_cargo_puts_pickups_first():
    top3 = run(lifestyles=["work_cargo"])["results"][:3]
    assert all(BY_NAME[x["name"]].get("has_cargo_bed") for x in top3)


def test_running_cost_and_safety_are_not_scored():
    # cards removed 2 Dec 2026: yearly cost and crash results stay on the result as information only
    row = run()["results"][0]
    assert "running_cost" not in row["criteria"] and "safety" not in row["criteria"]
    assert "annual_cost" in row and "crash_stars" in row


def test_card_order_changes_the_ranking():
    def top5(pr):
        return [x["id"] for x in run(budget=850000, body_preferred=["suv"], fuel_preferred=["hybrid"], priorities=pr, top_n=5)["results"]]
    life = top5(dict(budget=1, lifestyle=3, design=1, powertrain=1))
    cheap = top5(dict(budget=3, lifestyle=1, design=1, powertrain=1))
    assert life != cheap


def test_scores_are_spread_out_not_all_ninety_plus():
    rows = run(fuel_preferred=["hybrid"], body_preferred=["suv"])["results"]  # the form requires both
    # cars inside the [70%, 100%] budget band receive full 1.0 budget score; fit_score & total score still spread meaningfully
    assert all(r["criteria"]["budget"] == 1.0 for r in rows if 630000 <= r["price"] <= 900000)
    assert max(r["fit_score"] for r in rows[:10]) > min(r["fit_score"] for r in rows[:10])
    # >= 7: meaningful differentiation across top 10
    assert len({r["score"] for r in rows[:10]}) >= 7


def test_liking_a_brand_is_a_preference_not_a_filter():
    from app.chat import ChatRequest, guard_brand_only
    liked = ChatRequest(messages=[{"role": "user", "content": "ชอบ subaru ที่สุด"}], criteria={}, asked=[])
    out = guard_brand_only(liked, {"brand_only": ["Subaru"]})
    assert out["brand_only"] == [] and out["brand_preferred"] == ["Subaru"]
    only = ChatRequest(messages=[{"role": "user", "content": "เอาแค่ subaru ไม่เอาแบรนด์อื่น"}], criteria={}, asked=[])
    assert guard_brand_only(only, {"brand_only": ["Subaru"]})["brand_only"] == ["Subaru"]


def test_user_is_told_where_their_brand_and_body_ended_up():
    r = run(budget=1500000, body_preferred=["coupe"], brand_preferred=["Subaru"])
    assert r["passed_filters"] > 3
    texts = " ".join(n["text"] for n in r["preference_notes"])
    assert "Subaru Crosstrek" in texts and "Subaru BRZ" in texts  # cheapest Subaru & coupe are both over budget


def test_one_car_left_comes_with_near_misses():
    r = run(budget=1500000, body_preferred=["coupe"], brand_only=["Subaru"])
    assert r["too_few_results"] and r["near_misses"][0]["name"] == "Subaru BRZ"


def test_liked_brand_is_read_even_if_the_model_drops_it():
    from app.chat import ChatRequest, guard_brand_only
    req = ChatRequest(messages=[{"role": "user", "content": "ชอบ subaru ที่สุด อยากได้คูเป้"}], criteria={}, asked=[])
    assert guard_brand_only(req, {"brand_only": []})["brand_preferred"] == ["Subaru"]


def test_income_is_parsed_apart_from_the_budget():
    from app.chat import rules_extract
    c = rules_extract("เงินเดือน 3 หมื่น ขับในเมือง งบ 8 แสน", {})
    assert c["monthly_income"] == 30000 and c["budget"] == 800000 and c["lifestyles"] == ["city"]


def test_crash_tests_come_from_several_programmes_with_a_source():
    tested = [c for c in CARS_V2 if c.get("crash_test")]
    assert len(tested) >= 200
    progs = {c["crash_test"]["program"] for c in tested}
    assert {"ASEAN NCAP", "ANCAP", "Euro NCAP"} <= progs
    assert progs <= {"ASEAN NCAP", "ANCAP", "Euro NCAP", "JNCAP", "C-NCAP", "NHTSA", "Bharat NCAP"}
    assert all(c["crash_test"]["url"].startswith("https://") for c in tested)
    assert all((c["crash_test"]["year"] or 2020) >= 2013 for c in tested)
    assert all(c["crash_test"].get("note") for c in tested if c["crash_test"]["year"] and c["crash_test"]["year"] < 2018)


def test_chat_asks_body_type_and_never_leaves_a_card_out():
    from app.chat import next_topic, fill_required
    base = {"lifestyles": ["merit_family"], "seats_min": 7, "monthly_income": 40000, "budget": 1200000,
            "budget_stretch": 0.1, "priorities": {"budget": 3}}
    base["payment"] = "cash"
    base["fuel_preferred"] = ["any"]
    asked = ["usage", "lifestyle", "payment", "budget", "stretch", "fuel", "brand"]
    assert next_topic(base, asked) == "design"
    assert next_topic(base, asked + ["design"]) == "design"          # asked once more if unanswered
    assert next_topic(base, asked + ["design", "design"]) is None   # then a stated default fills it
    filled, notes = fill_required(base)
    assert filled["body_preferred"] == ["mpv", "ppv"] and notes
    r = recommend(Criteria(**{k: v for k, v in filled.items() if k != "seats_min"}, seats_min=7, top_n=5))
    # every card is asked; the ones answered "any" are left out of the match % (option ก, 14 Dec 2026)
    assert "design" not in r["inactive_criteria"] and "lifestyle" not in r["inactive_criteria"]


def test_income_informs_but_never_filters_or_scores():
    a = run(budget=3000000)
    b = run(budget=3000000, payment="finance", monthly_income=30000)
    assert a["passed_filters"] == b["passed_filters"]
    assert [x["id"] for x in a["results"][:10]] == [x["id"] for x in b["results"][:10]]
    assert b["results"][0]["monthly"]["installment"] > 0 and b["affordability"]["budget_above_income"]
    c = run(budget=3000000, payment="cash", monthly_income=30000)
    assert c["results"][0]["monthly"] is None and c["affordability"] is None


def test_bigger_down_payment_lowers_installment():
    a = run(budget=1200000, payment="finance", monthly_income=30000)
    b = run(budget=1200000, payment="finance", monthly_income=30000, down_payment_pct=0.5, loan_years=7)
    assert b["affordability"]["budget_installment"] < a["affordability"]["budget_installment"]


def test_chat_order_money_first_and_cash_skips_income():
    from app.chat import next_topic, rules_extract
    assert next_topic({}, []) == "budget"
    assert next_topic({"budget": 800000}, ["budget"]) == "income"
    assert next_topic({"budget": 800000, "payment": "cash"}, ["budget"]) == "stretch"
    assert rules_extract("ซื้อเงินสด", {})["payment"] == "cash"
    c = rules_extract("รายได้ 4 หมื่น", {})
    assert c["monthly_income"] == 40000 and c["payment"] == "finance"


def test_spoken_thai_money_and_rules_override_llm():
    from app.chat import parse_budget, _rules_override, ChatRequest
    assert parse_budget("ล้านสอง") == 1200000
    assert parse_budget("สองล้านห้า") == 2500000
    assert parse_budget("แปดแสนห้า") == 850000
    assert parse_budget("ล้านห้าแสน") == 1500000
    req = ChatRequest(messages=[{"role": "user", "content": "ซื้อสดงบล้านสอง ชอบซีดาน ไม่เอารถจีน"}], criteria={}, asked=[])
    # the model misread the budget and missed payment and the exclusion
    out = _rules_override(req, {"budget": 2000000, "body_preferred": ["sedan"]})
    assert out["budget"] == 1200000 and out["payment"] == "cash"
    assert "BYD" in out["brand_exclude"] and out["body_preferred"] == ["sedan"]


def test_aftersales_from_brand_registrations():
    from app.matching import aftersales_score
    assert aftersales_score({"brand": "Toyota"}) == 1.0
    assert aftersales_score({"brand": "Subaru"}) == 0.0          # 223 cars Jan-Oct 2569
    assert 0.7 < aftersales_score({"brand": "BYD"}) < 0.9
    assert aftersales_score({"brand": "Unknown"}) == 0.5          # not in the list: middle, not zero


def test_pantip_titles_only_and_themes():
    from app import reviews
    assert "problem" in reviews.themes_of("แอร์ไม่เย็น มีปัญหาครับ")
    assert "problem" not in reviews.themes_of("เสียงลมดังตอน 100")   # "เสียง" is noise, not a breakdown
    assert "noise" in reviews.themes_of("เสียงลมดังตอน 100")


def test_checklist_five_pantip_topics():
    from app.checklist import checklist
    out = checklist(93, budget=800000)
    keys = [s["key"] for s in out["sections"]]
    assert keys == ["model", "trim", "ev", "after", "money", "resale"]   # order chosen by Thanaree 12 Dec and out["engine"] == "rules"
    money = out["sections"][4]
    assert money["facts"][0]["value"] == "899,000 บาท" and "99,000" in money["facts"][0]["note"]
    for s in out["sections"]:   # every question names the research finding behind it
        assert len(s["items"]) == len(s["sources"]) and all(s["sources"])
        assert all(f["tag"] in ("ทางการ", "ประมาณ", "เจ้าของรถ", "ถามโชว์รูม") for f in s["facts"])


def test_checklist_trims_and_rivals_from_real_data():
    from app.checklist import checklist
    out = checklist(1)
    trim = out["sections"][1]
    labels = [f["label"] for f in trim["facts"]]
    assert any("Yaris Ativ HEV" in l for l in labels)          # sibling trim in the catalogue
    assert any("Honda City" in l for l in labels)              # rival named in real thread titles
    ev = out["sections"][2]                                    # petrol car: tank range, no battery
    assert "ถัง" in ev["title"] and "ถัง" in " ".join(ev["must"]) and "แบต" not in " ".join(ev["must"])


def test_powertrain_card_match_neighbour_any():
    from app.matching import score_powertrain
    hyb, ev, dsl, pet = ({"fuelType": f} for f in ("hybrid", "ev", "diesel", "petrol"))
    assert score_powertrain(hyb, ["hybrid"]) == 1.0
    assert score_powertrain(pet, ["hybrid"]) == 0.5 and score_powertrain(ev, ["hybrid"]) == 0.5
    assert score_powertrain(dsl, ["hybrid"]) == 0.0
    assert score_powertrain(dsl, ["any"]) == 1.0 and score_powertrain(dsl, []) == 1.0


def test_usage_lifestyles_and_legacy_mapping():
    from app.matching import Criteria, CARS_V2
    from app import matching_config as cfg
    c = Criteria(budget=900000, lifestyles=["camping", "school_run", "city"])
    assert c.lifestyles == ["offroad", "bulky", "kids", "city"]
    # driver-assist systems are scored in the safety card only, never in a lifestyle
    feats = {k for v in cfg.LIFESTYLE_FEATURES.values() for k in v}
    assert not feats & {"aeb", "lane_assist", "adaptive_cruise", "parking_aid"}
    # a petrol car has no EV range to score: the feature is left out, not a free full mark (14 Dec 2026)
    car = next(x for x in CARS_V2 if x["fuelType"] == "petrol")
    assert car["_features"]["ev_range"] is None


def test_five_cards_and_chat_asks_fuel():
    from app.matching import recommend, Criteria
    from app.chat import rules_extract, QUESTIONS, REQUIRED
    r = recommend(Criteria(budget=1000000, lifestyles=["city"], body_preferred=["suv"], fuel_preferred=["hybrid"], top_n=3))
    assert set(r["results"][0]["criteria"]) == {"budget", "lifestyle", "design", "powertrain", "brand"}
    assert "fuel" in REQUIRED and "fuel" in QUESTIONS
    assert rules_extract("อยากได้ไฮบริด", {})["fuel_preferred"] == ["hybrid"]
    assert rules_extract("ไม่สนใจแบบรถ", {})["fuel_preferred"] == ["any"]
    assert "petrol" not in (rules_extract("อยากประหยัดค่าน้ำมัน", {}).get("fuel_preferred") or [])


def test_brand_card_is_optional_and_counts_only_when_a_brand_is_picked():
    no_brand = run(fuel_preferred=["any"], body_preferred=["suv"])
    assert no_brand["effective_weights_pct"]["brand"] == 0 and "brand" in no_brand["inactive_criteria"]
    assert all(r["criteria"]["brand"] == 1.0 for r in no_brand["results"])
    liked = run(fuel_preferred=["any"], body_preferred=["suv"], brand_preferred=["Subaru"])
    for r in liked["results"]:
        assert r["criteria"]["brand"] == (1.0 if r["brand"] == "Subaru" else 0.0)
        assert r["criteria"]["design"] in (0.0, 0.5, 1.0)  # design is body type only now


def test_ten_cars_are_recommended_by_default():
    from app.matching import recommend, Criteria
    r = recommend(Criteria(budget=1000000, lifestyles=["city"], body_preferred=["suv"], fuel_preferred=["any"]))
    assert len(r["results"]) == 10


def test_plug_in_hybrid_rated_on_electricity_costs_like_an_ev():
    # Thanaree 5 Dec 2026: a PHEV with an electric rating is costed at the home-charging price
    from app import matching
    car = BY_NAME["BMW 530e"]
    assert car["economy_unit"] == "km/kWh"
    assert abs(matching.energy_cost_per_km(car) - 6.0 / car["economy"]) < 1e-9


def test_multi_institute_crash_tests_and_iihs_fair_warning():
    from app.matching import CARS_V2, safety_warning
    multi = [c for c in CARS_V2 if len(c.get("crash_tests") or []) >= 2]
    assert len(multi) >= 40
    by_id = {c["id"]: c for c in CARS_V2}
    for cid in (18, 105):  # Toyota GR86 & Subaru BRZ
        car = by_id[cid]
        progs = {t["program"] for t in car["crash_tests"]}
        assert {"JNCAP", "IIHS"} <= progs
        assert any(t.get("rating") == "Top Safety Pick+" for t in car["crash_tests"])
        assert safety_warning(car) is None
    x5_progs = {t["program"] for t in by_id[169]["crash_tests"]}
    assert {"Euro NCAP", "IIHS", "NHTSA"} <= x5_progs


def test_checklist_includes_sources_flood_parts_and_finance(monkeypatch):
    for k in ("GEMINI_API_KEY", "GROQ_API_KEY", "ANTHROPIC_API_KEY"):
        monkeypatch.delenv(k, raising=False)
    from app.checklist import checklist
    out = checklist(82, budget=550000)  # BYD Dolphin (EV)
    assert out is not None and out.get("summary")
    assert out["summary"].get("registrations_source")
    for s in out["sections"]:
        assert len(s.get("sources", [])) == len(s["items"])
    by = {s["key"]: " ".join(s["items"]) for s in out["sections"]}
    assert "น้ำ" in by["after"] and "อะไหล่" in by["after"]
    assert "แบต" in by["ev"] and "wallbox" in by["ev"]
    assert "เงินจอง" in by["money"] and "effective" in by["money"]


def test_checklist_first_section_is_about_this_model():
    from app.checklist import checklist
    atto, v27, cross = (checklist(i)["sections"][0] for i in (139, 216, 3))
    assert atto["key"] == "model" and atto["items"] != v27["items"]
    assert any("629,900" in q for q in atto["items"])
    assert any("กินน้ำมัน" in q for q in v27["items"])            # fuel is not in its yearly cost
    assert any("จากเจ้าของรถบน Pantip" in s for s in cross["sources"])    # quotes a thread about this model
    for s in (atto, v27, cross):
        assert 1 <= len(s["must"]) <= 5 and len(s["items"]) == len(s["sources"])


def test_no_preference_is_full_marks_but_never_a_strong_point():
    r = run(body_preferred=[], brand_preferred=[], fuel_preferred=["any"])
    for row in r["results"]:
        assert row["criteria"]["design"] == row["criteria"]["brand"] == row["criteria"]["powertrain"] == 1.0
        assert [t["key"] for t in row["top_criteria"]] and {t["key"] for t in row["top_criteria"]} <= {"budget", "lifestyle"}


def test_compared_car_far_over_budget_gets_no_budget_marks():
    from app.matching import score_specific_cars
    car = BY_NAME["Honda e:N2"]
    row = score_specific_cars([car["id"]], Criteria(budget=int(car["price"] / 1.43), lifestyles=["city"]))[0]
    assert row["price_score"] == 0.0 and row["contribution"]["budget"] == 0.0


def test_close_body_types_work_both_ways():
    from app.matching_config import BODY_SIMILAR
    for a in ("suv", "ppv", "mpv", "pickup", "sedan", "hatchback"):
        for b in BODY_SIMILAR[a]:
            if b != "coupe":
                assert a in BODY_SIMILAR[b], (a, b)


def test_kids_scores_crash_tests_and_untested_is_the_middle():
    # Thanaree 14 Dec 2026: ISOFIX + rear doors gave 240 of 263 cars full marks for "kids"
    from app.matching import CARS_V2, score_lifestyle
    for car in CARS_V2:
        stars = car.get("crash_stars")
        assert car["_features"]["crash_safety"] == (stars if stars is not None else 3) / 5.0
    full = sum(1 for car in CARS_V2 if car["lifestyle_fit"]["kids"] == 1.0)
    assert full < 200
    untested = next(car for car in CARS_V2 if car.get("crash_stars") is None)
    _, detail = score_lifestyle(untested, ["kids"])
    assert "ผลทดสอบการชนดี" in detail[0]["unknown"]
    assert "ผลทดสอบการชนดี" not in detail[0]["has"] + detail[0]["missing"]
    four = next(car for car in CARS_V2 if car.get("crash_stars") == 4)
    _, detail = score_lifestyle(four, ["kids"])
    assert "ผลทดสอบการชนดี" in detail[0]["has"]


def test_picked_body_type_comes_first_and_others_go_to_their_own_box():
    # 14 Dec 2026 audit item 1: picking coupe used to rank SUVs above real coupes
    r = run(budget=3500000, budget_min=2000000, lifestyles=["long_trips"], body_preferred=["coupe"], fuel_preferred=["petrol"])
    designs = [x["criteria"]["design"] for x in r["results"]]
    assert designs == sorted(designs, reverse=True) and designs[0] == 1.0
    assert all(d > 0 for d in designs)
    assert r["other_body_results"] and all(x["criteria"]["design"] == 0 for x in r["other_body_results"])
    assert [x["rank"] for x in r["results"]] == list(range(1, len(r["results"]) + 1))


def test_ties_are_broken_by_use_then_crash_then_running_cost():
    from app.matching import tie_key
    c = Criteria(budget=800000, lifestyles=["cargo", "offroad"], body_preferred=["pickup"], fuel_preferred=["diesel"])
    rows = recommend(c)["results"]
    assert [tie_key(x, c) for x in rows] == sorted(tie_key(x, c) for x in rows)


def test_long_trips_non_ev_has_no_free_range_mark():
    from app.matching import CARS_V2
    from app import matching_config as cfg
    for car in CARS_V2:
        if car["fuelType"] != "ev":
            f = car["_features"]
            known = [f[k] for k in ("cargo_trip", "trip_cost") if f[k] is not None]
            if known:
                assert abs(car["lifestyle_fit"]["long_trips"] - sum(known) / len(known)) < 1e-3
