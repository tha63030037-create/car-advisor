# -*- coding: utf-8 -*-
import json
import os
import sys

import pytest
from fastapi.testclient import TestClient

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from app import matching_config as cfg  # noqa: E402
from app.matching import (CARS_V2, Criteria, Priorities, recommend,  # noqa: E402
                          score_budget, weights_from_priorities)
from app.main import app  # noqa: E402

client = TestClient(app)
PERSONAS = json.load(open(os.path.join(os.path.dirname(__file__), "personas.json"), encoding="utf-8"))["personas"]


# ---- 4.3 budget card (revised 11 Dec 2026 after the advisor review)
def test_budget_under_budget_is_full_marks():
    # advisor's example: budget 5,000,000, car 4,900,000 must not lose points
    assert score_budget(4900000, 5000000, 0.15) == 1.0
    assert score_budget(630000, 900000, 0.15) == 1.0               # 30% under = still in the range
    assert score_budget(500000, 500000, 0.15) == 1.0


def test_budget_far_below_the_range_drops():
    # default range = 70-100% of the budget; under that, minus the % under the bottom of the range
    assert round(score_budget(350000, 1000000, 0.15), 2) == 0.5
    # the UI sends its range chip: 800,000-1,200,000
    assert score_budget(800000, 1200000, 0.15, budget_min=800000) == 1.0
    assert round(score_budget(600000, 1200000, 0.15, budget_min=800000), 2) == 0.75


def test_budget_over_budget_falls_to_zero_at_ceiling():
    assert round(score_budget(525000, 500000, 0.15), 2) == 0.67   # 5% over
    assert round(score_budget(550000, 500000, 0.15), 2) == 0.33   # 10% over
    assert score_budget(575000, 500000, 0.15) == 0.0              # 15% over = the ceiling
    assert score_budget(600000, 500000, 0.15) is None             # filtered out
    assert score_budget(510000, 500000, 0.0) is None


def test_price_and_fit_are_reported_apart():
    r = recommend(Criteria(budget=1000000, lifestyles=["city"], top_n=5))
    for row in r["results"]:
        assert 0 <= row["price_score"] <= 100 and 0 <= row["fit_score"] <= 100
        assert abs(sum(p["got"] for p in row["points"].values()) - row["score"]) < 0.5
        assert abs(sum(p["max"] for p in row["points"].values()) - 100) < 0.5


# ---- 4.2 weights from card zones
def test_weights_examples_from_spec():
    general = weights_from_priorities(Priorities(budget=3, lifestyle=3, design=1, powertrain=2, brand=1))
    assert round(general["budget"] * 100) == 30   # 3 of 10 points (5 cards)
    nobudget = weights_from_priorities(Priorities(budget=1, lifestyle=3, design=3, powertrain=2, brand=1))
    assert round(nobudget["budget"] * 100) == 10   # 1 of 10 points
    equal = weights_from_priorities(Priorities(budget=2, lifestyle=2, design=2, powertrain=2, brand=2))
    assert all(abs(v - 1 / 5) < 1e-9 for v in equal.values())   # 5 cards


def test_priority_points_validated():
    with pytest.raises(Exception):
        Priorities(budget=5)


# ---- 4.1 filters never leak
def test_brand_only_is_a_filter():
    res = recommend(Criteria(budget=3000000, brand_only=["Toyota"], top_n=125))
    assert res["results"]
    assert all(r["brand"] == "Toyota" for r in res["results"])


def test_brand_fix_mg_and_mazda_models():
    brands = {c["name"]: c["brand"] for c in CARS_V2}
    assert brands["MG3 Hybrid+"] == "MG"
    assert brands["MG4 Electric"] == "MG"
    assert brands["Mazda2 Sedan"] == "Mazda"
    assert brands["Changan Deepal S07"] == "Deepal"


def test_seats_and_ceiling_filters():
    c = Criteria(budget=1200000, budget_stretch=0.15, seats_min=7, top_n=125)
    res = recommend(c)
    assert all(r["seats"] >= 7 for r in res["results"])
    assert all(r["price"] <= 1200000 * 1.15 for r in res["results"])


def test_over_budget_label():
    res = recommend(Criteria(budget=900000, budget_stretch=0.2, top_n=125))
    over = [r for r in res["results"] if r["price"] > 900000]
    assert over
    assert all(r["over_budget"]["label"].startswith("เกินงบ") for r in over)
    assert all(r["over_budget"] is None for r in res["results"] if r["price"] <= 900000)


def test_too_few_results_reports_biggest_filter():
    res = recommend(Criteria(budget=500000, budget_stretch=0.0, brand_only=["Volvo"]))
    assert res["too_few_results"] is True
    assert res["filter_impact"][0]["removed"] >= res["filter_impact"][-1]["removed"]


# ---- ranking behaviour the demo relies on
def test_moving_budget_card_changes_ranking():
    base = dict(budget=850000, budget_stretch=0.2, lifestyles=["city"], body_preferred=["suv"], fuel_preferred=["hybrid"], top_n=10)
    a = recommend(Criteria(priorities=Priorities(budget=3, lifestyle=1, design=1, powertrain=1, brand=1), **base))
    b = recommend(Criteria(priorities=Priorities(budget=1, lifestyle=3, design=1, powertrain=1, brand=1), **base))
    assert [r["id"] for r in a["results"]] != [r["id"] for r in b["results"]]


def test_result_exposes_fit_score_and_buyer_specs():
    res = recommend(Criteria(budget=900000, lifestyles=["city"]))
    r = res["results"][0]
    assert 0 <= r["fit_score"] <= 100
    assert r["budget_diff"] == r["price"] - 900000
    for key in ("consumption", "warrantyYears", "airbags", "aftersales_registrations"):
        assert key in r


def test_deterministic():
    c = Criteria(**PERSONAS[4]["criteria"])
    assert recommend(c)["results"] == recommend(c)["results"]


def test_scores_in_range_and_sorted():
    res = recommend(Criteria(budget=1500000, lifestyles=["camping", "pets"], top_n=125))
    scores = [r["score"] for r in res["results"]]
    assert scores == sorted(scores, reverse=True)
    assert all(0 <= s <= 100 for s in scores)
    for r in res["results"]:
        assert all(v is None or 0 <= v <= 1 for v in r["criteria"].values())


def test_unknown_lifestyle_rejected():
    with pytest.raises(Exception):
        Criteria(budget=500000, lifestyles=["moon_trip"])


# ---- personas: hard rules hold for every result, not just top 3
@pytest.mark.parametrize("p", PERSONAS, ids=[p["id"] for p in PERSONAS])
def test_persona_hard_rules(p):
    res = recommend(Criteria(**dict(p["criteria"], top_n=125)))
    assert len(res["results"]) >= cfg.MIN_RESULTS
    rules = p["hard_rules"]
    for r in res["results"]:
        if "max_price" in rules:
            assert r["price"] <= rules["max_price"]
        if "min_seats" in rules:
            assert r["seats"] >= rules["min_seats"]
        if "brand_only" in rules:
            assert r["brand"] in rules["brand_only"]


# ---- API
def test_api_v2_recommend():
    resp = client.post("/api/v2/recommend", json=PERSONAS[0]["criteria"])
    assert resp.status_code == 200
    body = resp.json()
    assert body["engine"] == "v2" and body["results"]


def test_api_v2_rejects_bad_input():
    assert client.post("/api/v2/recommend", json={"budget": -5}).status_code == 422


def test_api_v2_config_exposes_options():
    body = client.get("/api/v2/options").json()
    assert set(body["lifestyles"]) == set(cfg.LIFESTYLES)
    assert body["criteria"] == cfg.CRITERIA


def test_old_engine_still_available():
    resp = client.post("/api/recommend", json=PERSONAS[0]["old_quiz"])
    assert resp.status_code == 200


def test_ncap_result_counts_in_safety_and_warns():
    from app.matching import score_safety, safety_warning
    base = {"airbags": 6, "adas": {"aeb": True, "lane_assist": True}}
    unknown = score_safety(dict(base))
    def tested(n):
        return dict(base, crash_stars=n, crash_test={"program": "ASEAN NCAP", "stars": n})
    zero = score_safety(tested(0))
    five = score_safety(tested(5))
    assert zero < unknown < five
    assert safety_warning(tested(0)) is not None
    assert safety_warning(tested(5)) is None
    assert safety_warning(dict(base)) is None


def test_discontinued_cars_are_not_recommended():
    from app.database import DISCONTINUED
    from app.matching import CARS_V2
    assert not {c["id"] for c in CARS_V2} & set(DISCONTINUED)


def test_ncap_filter_drops_low_rated_but_keeps_untested():
    base = dict(budget=600000, budget_stretch=0.2, top_n=200)
    off = recommend(Criteria(**base))
    on = recommend(Criteria(min_ncap_stars=4, **base))
    ids_off = {r["id"] for r in off["results"]}
    ids_on = {r["id"] for r in on["results"]}
    assert 63 in ids_off and 63 not in ids_on            # Suzuki Swift, 3 stars
    untested = {r["id"] for r in off["results"] if r["crash_stars"] is None}
    assert untested and untested <= ids_on               # untested cars are not dropped
    assert any(f["filter"] == "min_ncap_stars" for f in on["filter_impact"])
