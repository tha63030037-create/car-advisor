# -*- coding: utf-8 -*-
"""
v2 matching engine (IS spec section 4).

Two stages:
  1. Filters (4.1) remove cars the user would never accept.
  2. Scoring ranks what is left with *this user's* weights (4.2) over five
     criteria scored 0-1 (4.3-4.5), combined into a 0-100 match score (4.6).

The engine is deterministic and has no AI in it: the same criteria always
give the same ranking. The old fixed-weight engine (services.py) is kept
untouched as the comparison baseline.
"""
import re
import json
import os
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field, field_validator

from app import matching_config as cfg
from app import car_store
from app.database import CARS

DATA_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data", "car_specs.json")
CRASH_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data", "crash_tests.json")
DIM_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data", "car_dimensions.json")
ANGLES_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data", "car_angles.json")
REAR_PHOTOS_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data", "car_rear_photos.json")
OFFICIAL_URLS_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data", "official_urls.json")


# ------------------------------------------------------------------ models
class Priorities(BaseModel):
    """Card zone points per criterion: 3 = most important, 2 = important, 1 = less."""
    budget: int = 2
    lifestyle: int = 2
    design: int = 2
    powertrain: int = 2
    brand: int = 1

    @field_validator("*")
    @classmethod
    def _points(cls, v):
        if v not in (1, 2, 3):
            raise ValueError("priority points must be 1, 2 or 3")
        return v


class Criteria(BaseModel):
    """Shared by quiz and chat (spec 5.2). Unknown values stay null — never guessed."""
    budget: int = Field(..., gt=0)
    budget_stretch: float = Field(cfg.DEFAULT_STRETCH, ge=0, le=0.5)
    # bottom of the buyer's price range (the UI's range chip); None = budget x (1 - DEFAULT_BUDGET_BAND)
    budget_min: Optional[int] = Field(None, ge=0)
    brand_only: List[str] = []
    brand_exclude: List[str] = []
    # "ชอบ Subaru" is a taste, not a filter: it counts inside the design card and other brands stay in
    brand_preferred: List[str] = []
    seats_min: Optional[int] = Field(None, ge=1, le=15)
    fuel_only: Optional[List[str]] = None
    fuel_exclude: List[str] = []
    body_preferred: List[str] = []
    # opt-in: drop cars whose ASEAN NCAP result is below this; untested cars stay in
    min_ncap_stars: Optional[int] = Field(None, ge=1, le=5)
    lifestyles: List[str] = []
    # powertrain card: kinds the buyer prefers; ["any"] = no preference (everyone scores full)
    fuel_preferred: List[str] = []
    # monthly income (household, before tax); required by the UI, optional here so old callers still work
    # "cash" or "finance" (decided 26 Nov: the budget is the user's own; income only informs an installment
    # estimate for people who finance and never changes scores or filters)
    payment: Optional[str] = Field(None, pattern="^(cash|finance)$")
    monthly_income: Optional[int] = Field(None, gt=0, le=10000000)
    # loan assumptions the user may change; defaults from matching_config
    down_payment_pct: float = Field(cfg.FIN_DOWN, ge=0, le=0.9)
    loan_years: int = Field(cfg.FIN_YEARS, ge=1, le=8)
    km_per_year: int = Field(cfg.DEFAULT_KM_PER_YEAR, gt=0, le=200000)
    priorities: Priorities = Priorities()
    top_n: int = Field(cfg.DEFAULT_TOP_N, ge=1, le=200)

    @field_validator("fuel_preferred")
    @classmethod
    def _known_fuels(cls, v):
        bad = [x for x in v if x not in cfg.FUELS and x != "any"]
        if bad:
            raise ValueError("unknown fuel types: %s" % ", ".join(bad))
        return v

    @field_validator("lifestyles")
    @classmethod
    def _known_lifestyles(cls, v):
        out = []
        for x in v:  # old family lifestyles map onto the usage list
            for y in cfg.LEGACY_LIFESTYLES.get(x, [x]):
                if y not in out:
                    out.append(y)
        v = out
        bad = [x for x in v if x not in cfg.LIFESTYLES]
        if bad:
            raise ValueError("unknown lifestyles: %s" % ", ".join(bad))
        return v


# -------------------------------------------------------------------- data
def _load_cars():
    with open(DATA_PATH, encoding="utf-8") as f:
        specs = {s["id"]: s for s in json.load(f)}
    merged = []
    for car in CARS:
        s = specs.get(car["id"])
        if s is None:
            raise RuntimeError("car_specs.json is missing car id %s — run scripts/build_car_specs.py" % car["id"])
        merged.append(dict(car, **{k: v for k, v in s.items() if k != "id"}))
    with open(DIM_PATH, encoding="utf-8") as f:
        dims = json.load(f)
    lengths, verified_len = dims["length_mm"], dims.get("verified", {})
    with open(CRASH_PATH, encoding="utf-8") as f:
        crash_raw = json.load(f)
    crash = crash_raw["results"]
    extra_crash = crash_raw.get("additional", {})
    for car in merged:
        # primary crash-test result per car: ASEAN NCAP first, then crash_tests.json (see crash_tests.json)
        if car.get("asean_ncap_stars") is not None:
            car["crash_test"] = {"program": "ASEAN NCAP", "stars": car["asean_ncap_stars"], "year": None,
                                 "url": "https://www.aseancap.org/x/results.php", "note": None}
        else:
            car["crash_test"] = crash.get(str(car["id"]))
        car["crash_stars"] = car["crash_test"]["stars"] if car["crash_test"] else None
        tests = [dict(car["crash_test"])] if car["crash_test"] else []
        seen = {(t["program"], t.get("year")) for t in tests}
        for ex in extra_crash.get(str(car["id"]), []):
            key = (ex["program"], ex.get("year"))
            if key not in seen:
                tests.append(dict(ex))
                seen.add(key)
        car["crash_tests"] = tests
    for car in merged:
        car["length_mm"] = lengths.get(str(car["id"]))
        if car["length_mm"] is not None and not verified_len.get(str(car["id"])):
            car["estimated"] = list(car.get("estimated", [])) + ["length_mm"]
    if os.path.exists(ANGLES_PATH):
        with open(ANGLES_PATH, encoding="utf-8") as f:
            angles_map = json.load(f)
        for car in merged:
            ang = angles_map.get(str(car["id"]))
            if ang and ang.get("angle1") and ang.get("angle2") and ang.get("angle3"):
                photo = dict(car["photo"])
                photo["file"] = ang["angle2"]
                photo["angles"] = {
                    "rear": ang["angle1"],
                    "front34": ang["angle2"],
                    "side": ang["angle3"],
                }
                car["photo"] = photo
    if os.path.exists(REAR_PHOTOS_PATH):
        with open(REAR_PHOTOS_PATH, encoding="utf-8") as f:
            rear_map = json.load(f)
        for car in merged:
            rear = rear_map.get(str(car["id"]))
            if rear and not car["photo"].get("angles"):
                car["photo"] = dict(car["photo"], rear=rear)
    if os.path.exists(OFFICIAL_URLS_PATH):
        with open(OFFICIAL_URLS_PATH, encoding="utf-8") as f:
            urls_data = json.load(f)
        model_urls = urls_data.get("model_urls", {})
        brand_urls = urls_data.get("brand_urls", {})
        for car in merged:
            mu = model_urls.get(str(car["id"]))
            if mu:
                car["official_url"] = mu
                car["official_url_scope"] = "model"
            elif car["brand"] in brand_urls:
                car["official_url"] = brand_urls[car["brand"]]
                car["official_url_scope"] = "brand"
            else:
                car["official_url"] = None
                car["official_url_scope"] = None
    return merged


def _scale(x, zero, one):
    """Linear 0-1 between the value that scores 0 and the value that scores 1 (either direction)."""
    if x is None:
        return None
    t = (x - zero) / float(one - zero)
    return round(max(0.0, min(1.0, t)), 4)


def energy_cost_per_km(car):
    econ, fuel = car.get("economy"), car["fuelType"]
    if not econ:
        return None
    # EVs, and plug-in hybrids rated on electricity (Thanaree 5 Dec 2026: city trips run on the battery)
    if fuel == "ev" or car.get("economy_unit") == "km/kWh":
        return cfg.EV_PRICE_THB_PER_KWH / econ
    return cfg.FUEL_PRICE_THB[fuel] / econ


def _features(car):
    """Lifestyle features scored 0-1 for one car; None means unknown (skipped, never 0).
    Measurable ones (length, running cost, boot, ground clearance) are continuous; equipment is yes/no."""
    est = set(car.get("estimated") or [])

    def opt(x, field=None):
        # a yes/no item we could not confirm ("ยังไม่ยืนยัน") is unknown: never a strength, never a
        # "missing", never in the fit % (retest 16 Dec 2026: estimated ISOFIX / rear vents did all three)
        if x is None or (field and field in est):
            return None
        return 1.0 if x else 0.0

    per_km = energy_cost_per_km(car)
    cargo, bed = car.get("cargo_l"), car.get("has_cargo_bed")
    four = car.get("drivetrain")
    doors = car.get("doors")
    rng = car.get("ev_range_km")
    return {
        "compact": _scale(car.get("length_mm"), *cfg.COMPACT_LENGTH_MM),
        "city_cost": None if per_km is None else _scale(per_km, *cfg.CITY_COST_PER_KM),
        # only an EV has a range to worry about; for other cars the feature is left out (item 8, 14 Dec
        # 2026 audit: it used to hand every non-EV a free full mark)
        "ev_range": (_scale(rng, *cfg.EV_RANGE_KM) if rng else None) if car["fuelType"] == "ev" else None,
        "trip_cost": None if per_km is None else _scale(per_km, *cfg.CITY_COST_PER_KM),
        "cargo_trip": 1.0 if bed else _scale(cargo, *cfg.CARGO_TRIP_L),
        "ground_clearance": _scale(car.get("ground_clearance_mm"), *cfg.GROUND_MM),
        "four_wd": None if four is None or "drivetrain" in est else (1.0 if four in ("4WD", "AWD") else 0.0),
        "cargo_work": 1.0 if bed else _scale(cargo, *cfg.CARGO_WORK_L_RANGE),
        "fold_flat": None if bed else opt(car.get("rear_seat_fold_flat"), "rear_seat_fold_flat"),  # n/a with a pickup bed
        "seven_seats": 1.0 if car["seats"] >= 7 else 0.0,
        "rear_ac": opt(car.get("rear_ac_vents"), "rear_ac_vents"),
        "isofix": opt(car.get("isofix"), "isofix"),
        "rear_doors": None if doors is None or "doors" in est else (1.0 if doors >= 4 else 0.0),
        "cargo_large": 1.0 if bed else _scale(cargo, *cfg.CARGO_LARGE_L),
        # stars / 5 from the car's crash test; untested = the middle result (3 stars), never 0
        "crash_safety": (car["crash_stars"] if car.get("crash_stars") is not None else cfg.NCAP_UNKNOWN_STARS) / 5.0,
    }


def lifestyle_fit(car):
    """0-1 fit per lifestyle = share of known features the car has (spec 4.4)."""
    feats = _features(car)
    fit = {}
    for ls, wts in cfg.LIFESTYLE_FEATURES.items():
        known = {k: w for k, w in wts.items() if feats[k] is not None}
        tw = sum(known.values())
        # weighted mean of the 0-1 feature scores the car has data for
        fit[ls] = round(sum(feats[k] * w for k, w in known.items()) / float(tw), 4) if tw else None
    return fit, feats


CARS_V2 = car_store.load(_load_cars(), CARS)
# Pre-computed once at import (spec 3: stored, not recomputed per request)
for _c in CARS_V2:
    _c["lifestyle_fit"], _c["_features"] = lifestyle_fit(_c)


def _percentile(vals, q):
    vals = sorted(vals)
    if not vals:
        return 0.0
    k = (len(vals) - 1) * q / 100.0
    lo, hi = int(k), min(int(k) + 1, len(vals) - 1)
    return vals[lo] + (vals[hi] - vals[lo]) * (k - lo)


def cost_scale(km_per_year):
    """Fixed yearly-cost scale over the whole catalogue (not just the cars that passed filters)."""
    totals = [v["total"] for v in (annual_cost(c, km_per_year) for c in CARS_V2) if v is not None]
    p_lo, p_hi = cfg.COST_SCALE_PERCENTILES
    return _percentile(totals, p_lo), _percentile(totals, p_hi)


def aftersales_score(car):
    """0-1 from the brand's Thai registrations (more cars on the road = more service and parts)."""
    import math
    reg = cfg.BRAND_REGISTRATIONS_2569.get(car.get("brand"))
    if not reg:
        return cfg.AFTERSALES_UNKNOWN
    lo, hi = (math.log10(v) for v in cfg.AFTERSALES_REG_RANGE)
    return max(0.0, min(1.0, (math.log10(reg) - lo) / (hi - lo)))


# ----------------------------------------------------------------- helpers
def neutral_cards(c):
    """Cards the buyer has no preference on: every car scores the same there."""
    return {k for k, none in (("design", not c.body_preferred), ("brand", not c.brand_preferred),
                              ("powertrain", not c.fuel_preferred or "any" in c.fuel_preferred),
                              ("lifestyle", not c.lifestyles)) if none}


def effective_weights(weights, neutral):
    """Option ก (14 Dec 2026): neutral cards get weight 0 and the rest are re-scaled to sum to 1."""
    if not cfg.NEUTRAL_CARDS_DROP_OUT or not neutral:
        return weights
    kept = {k: (0.0 if k in neutral else v) for k, v in weights.items()}
    total = sum(kept.values())
    return {k: v / total for k, v in kept.items()} if total else weights


def weights_from_priorities(p):
    pts = {k: getattr(p, k) for k in cfg.CRITERIA}
    total = float(sum(pts.values()))
    return {k: v / total for k, v in pts.items()}


def annual_cost(car, km_per_year):
    econ, fuel = car.get("economy"), car["fuelType"]
    if not econ:
        energy = None
    elif fuel == "ev" or car.get("economy_unit") == "km/kWh":
        energy = km_per_year / econ * cfg.EV_PRICE_THB_PER_KWH
    else:
        energy = km_per_year / econ * cfg.FUEL_PRICE_THB[fuel]
    m5 = car.get("maintenance_5y_thb")
    maint = None if m5 is None else m5 / 5.0
    if energy is None and maint is None:
        return None
    return {
        "energy": None if energy is None else round(energy),
        "maintenance": None if maint is None else round(maint),
        "total": round((energy or 0) + (maint or 0)),
    }


def monthly_installment(price, down=cfg.FIN_DOWN, years=cfg.FIN_YEARS):
    """Estimated monthly installment with a flat interest rate (defaults in matching_config)."""
    financed = price * (1 - down)
    return financed * (1 + cfg.FIN_FLAT_RATE * years) / (12 * years)


def price_for_installment(amount, down=cfg.FIN_DOWN, years=cfg.FIN_YEARS):
    return amount * 12 * years / ((1 - down) * (1 + cfg.FIN_FLAT_RATE * years))


def affordability(price, income, annual_cost_total=None, down=cfg.FIN_DOWN, years=cfg.FIN_YEARS):
    if not income:
        return None
    inst = monthly_installment(price, down, years)
    pct = inst / income
    level = "comfortable" if pct <= cfg.INCOME_COMFORT else ("tight" if pct <= cfg.INCOME_MAX else "over")
    label = {"comfortable": "ผ่อนสบาย", "tight": "ผ่อนตึง", "over": "เกินกำลังผ่อน"}[level]
    running = None if annual_cost_total is None else round(annual_cost_total / 12)
    return {"installment": round(inst), "pct_of_income": round(100 * pct, 1), "level": level, "label": label,
            "running_per_month": running,
            "total_per_month": round(inst + (running or 0)),
            "total_pct_of_income": round(100 * (inst + (running or 0)) / income, 1)}


def _norm_brand(b):
    return b.strip().lower()


def _fuels(car):
    return {car["fuelType"]}


# ----------------------------------------------------------------- filters
def _filter_checks(c):
    """Each filter as (name, Thai label, predicate). Order is the order shown to users."""
    ceiling = c.budget * (1 + c.budget_stretch)
    only = {_norm_brand(b) for b in c.brand_only}
    excl = {_norm_brand(b) for b in c.brand_exclude}
    checks = []
    if only:
        checks.append(("brand_only", "เอาเฉพาะแบรนด์ " + ", ".join(c.brand_only),
                       lambda car: _norm_brand(car["brand"]) in only))
    if excl:
        checks.append(("brand_exclude", "ไม่เอาแบรนด์ " + ", ".join(c.brand_exclude),
                       lambda car: _norm_brand(car["brand"]) not in excl))
    if c.seats_min:
        checks.append(("seats_min", "ต้องนั่งได้อย่างน้อย %d คน" % c.seats_min,
                       lambda car: car["seats"] >= c.seats_min))
    if c.fuel_only:
        fo = set(c.fuel_only)
        checks.append(("fuel_only", "เชื้อเพลิง: " + ", ".join(c.fuel_only),
                       lambda car: bool(_fuels(car) & fo)))
    if c.fuel_exclude:
        fx = set(c.fuel_exclude)
        checks.append(("fuel_exclude", "ไม่เอาเชื้อเพลิง: " + ", ".join(c.fuel_exclude),
                       lambda car: not (_fuels(car) & fx)))
    if c.min_ncap_stars:
        checks.append(("min_ncap_stars", "ไม่เอารถผลทดสอบชนต่ำกว่า %d ดาว (รถที่ยังไม่มีผลทดสอบยังอยู่)" % c.min_ncap_stars,
                       lambda car: car.get("crash_stars") is None or car["crash_stars"] >= c.min_ncap_stars))
    checks.append(("budget_ceiling", "ราคาไม่เกินงบ + ยืดได้ %d%%" % round(c.budget_stretch * 100),
                   lambda car: car["price"] <= ceiling))
    return checks


def apply_filters(cars, c):
    checks = _filter_checks(c)
    passed = [car for car in cars if all(fn(car) for _, _, fn in checks)]
    removed_by = []
    for name, label, fn in checks:
        n = sum(1 for car in cars if not fn(car))
        removed_by.append({"filter": name, "label": label, "removed": n})
    removed_by.sort(key=lambda x: -x["removed"])
    return passed, removed_by


# ----------------------------------------------------------------- scores
def budget_floor(budget, budget_min=None):
    if budget_min is None:
        return budget * (1 - cfg.DEFAULT_BUDGET_BAND)
    return min(budget_min, budget)


def score_budget(price, budget, m, budget_min=None):
    """Budget card (revised 11 Dec 2026, advisor review). The buyer's range is [budget_min, budget].
    - Inside the range = full marks (budget 5,000,000 and a 4,900,000 car = 1.0).
    - Above the budget the score falls in a straight line to cfg.BUDGET_SCORE_AT_CEILING at
      budget + stretch (default 15%): 5% over = 0.67, 10% over = 0.33. Dearer than that is filtered out.
    - Below budget_min it drops by the % the price is under budget_min (far cheaper than the range is
      not what the buyer is shopping for). No budget_min = 30% under the budget."""
    m = max(m, 0.0)
    if price > budget * (1 + m) + 1e-6:
        return None  # filtered out
    if price > budget:
        over = (price - budget) / float(budget)
        floor = cfg.BUDGET_SCORE_AT_CEILING
        return round(1 - (1 - floor) * over / m, 4) if m else 1.0
    lo = budget_floor(budget, budget_min)
    if price >= lo or lo <= 0:
        return 1.0
    return round(max(0.0, price / float(lo)), 4)


def score_powertrain(car, preferred):
    """Powertrain card: 1 for a kind the buyer picked, 0.5 for a neighbouring kind, else 0."""
    if not preferred or "any" in preferred:
        return 1.0
    f = car["fuelType"]
    if f in preferred:
        return 1.0
    if any(f in cfg.FUEL_NEIGHBOURS.get(p, []) for p in preferred):
        return cfg.FUEL_NEIGHBOUR_SCORE
    return 0.0


def _untested(car, key):
    """The crash feature of a car with no crash test is a stand-in middle value, not a fact."""
    return key == "crash_safety" and car.get("crash_stars") is None


def _has_cut(key):
    # crash: 4-5 stars is a strong point; 3 stars or less is a limit (other features: half way)
    return 0.8 if key == "crash_safety" else 0.5


def score_lifestyle(car, lifestyles):
    if not lifestyles:
        return None, []  # not chosen: scored as cfg.UNKNOWN_SCORE in recommend() (the card still counts)
    vals, detail = [], []
    for ls in lifestyles:
        f = car["lifestyle_fit"].get(ls)
        keys = cfg.LIFESTYLE_FEATURES[ls]
        feats = car["_features"]
        unknown = {k for k in keys if feats[k] is None or _untested(car, k)}
        detail.append({
            "lifestyle": ls,
            "label": cfg.LIFESTYLE_TH[ls],
            "fit": f,
            "has": [cfg.FEATURE_TH[k] for k in keys if k not in unknown and feats[k] >= _has_cut(k)],
            "missing": [cfg.FEATURE_TH[k] for k in keys if k not in unknown and feats[k] < _has_cut(k)],
            "unknown": [cfg.FEATURE_TH[k] for k in keys if k in unknown],
        })
        if f is not None:
            vals.append(f)
    return (sum(vals) / len(vals) if vals else None), detail


def score_safety(car):
    adas = car.get("adas") or {}
    known = [bool(adas[k]) for k in cfg.ADAS_ITEMS if adas.get(k) is not None]
    parts = [min(1.0, car["airbags"] / float(cfg.MAX_AIRBAGS))]
    if known:
        parts.append(sum(known) / float(len(known)))
    equipment = sum(parts) / len(parts)
    stars = car.get("crash_stars")
    if stars is None:
        stars = cfg.NCAP_UNKNOWN_STARS
    return cfg.NCAP_SHARE * (stars / 5.0) + (1 - cfg.NCAP_SHARE) * equipment


def safety_warning(car):
    for t in car.get("crash_tests") or []:
        if t.get("program") == "IIHS" and "Top Safety Pick" in (t.get("rating") or ""):
            return None
        if t.get("stars") is not None and t["stars"] >= 4:
            return None
    stars = car.get("crash_stars")
    if stars is not None and stars <= cfg.NCAP_WARN_MAX_STARS:
        return "ผลทดสอบชน %s %d ดาว (เต็ม 5)" % (car["crash_test"]["program"], stars)
    return None


def score_design(car, preferred):
    """Body type match: 1 for a chosen body type, 0.5 for a close one, else 0; no body type chosen =
    any shape will do, so every car alike at full marks (same as the fuel and brand cards)."""
    if not preferred:
        return cfg.BODY_NO_PREFERENCE
    body = car["bodyType"]
    if body in preferred:
        return 1.0
    if any(body in cfg.BODY_SIMILAR.get(p, []) for p in preferred):
        return 0.5
    return 0.0


def score_brand(car, brands):
    """Brand card (2 Dec 2026): 1 for a brand the buyer likes, else 0; no brand picked = every car alike."""
    if not brands:
        return cfg.BRAND_NO_PREFERENCE
    return 1.0 if _norm_brand(car["brand"]) in {_norm_brand(b) for b in brands} else 0.0


def near_misses(cars, c, limit=4):
    """Cars that fail exactly one filter, so the user hears what they are missing instead of
    getting a list of one. Cars matching a stated brand/body preference come first."""
    checks = _filter_checks(c)
    ceiling = round(c.budget * (1 + c.budget_stretch))
    pref_brands = {_norm_brand(b) for b in (c.brand_preferred or [])}
    out = []
    for car in cars:
        failed = [(name, label) for name, label, fn in checks if not fn(car)]
        if len(failed) != 1:
            continue
        name, label = failed[0]
        if name == "budget_ceiling":
            reason = "ราคาเกินเพดานงบ %s บาท อยู่ %s บาท" % (format(int(ceiling), ","), format(int(car["price"] - ceiling), ","))
        else:
            reason = "ไม่ผ่านเงื่อนไข: " + label
        pref = (_norm_brand(car["brand"]) in pref_brands) + (car["bodyType"] in (c.body_preferred or []))
        out.append((-pref, abs(car["price"] - c.budget), {
            "id": car["id"], "name": car["name"], "price": car["price"], "bodyType": car["bodyType"],
            "photo": car["photo"], "failed_filter": name, "reason": reason,
        }))
    out.sort(key=lambda x: (x[0], x[1]))
    if out and out[0][0] < 0:  # something matches a stated preference: show only those
        out = [x for x in out if x[0] < 0]
    return [x[2] for x in out[:limit]]


BODY_TH = {"sedan": "ซีดาน", "hatchback": "แฮทช์แบ็ก", "suv": "SUV", "ppv": "PPV", "mpv": "MPV / รถตู้",
           "pickup": "กระบะ", "coupe": "คูเป้"}


def preference_notes(cars, rows, c):
    """Tell the user where the brands and body types they asked for ended up, in plain words —
    even when they are not in the top 10, or did not pass the filters at all."""
    notes = []
    ceiling = round(c.budget * (1 + c.budget_stretch))
    checks = _filter_checks(c)
    for b in c.brand_preferred or []:
        mine = [r for r in rows if _norm_brand(r["brand"]) == _norm_brand(b)]
        if mine:
            best = mine[0]
            low = min(((v, k) for k, v in best["criteria"].items() if v is not None and k != "design"), default=None)
            why = (" คะแนนที่ดึงลงคือ%s (%d/100)" % (cfg.CRITERIA_TH[low[1]], round(low[0] * 100))) if low and low[0] < 0.6 else ""
            notes.append({"kind": "brand", "key": b, "car_id": best["id"],
                          "text": "%s ที่เข้ากับคุณที่สุดคือ %s อยู่อันดับ %d เข้ากัน %d%%%s" % (b, best["name"], best["rank"], round(best["score"]), why)})
        else:
            theirs = sorted((x for x in cars if _norm_brand(x["brand"]) == _norm_brand(b)), key=lambda x: x["price"])
            if theirs:
                x = theirs[0]
                failed = [label for _, label, fn in checks if not fn(x)]
                notes.append({"kind": "brand", "key": b, "car_id": x["id"],
                              "text": "%s ไม่มีรุ่นที่ผ่านเงื่อนไข รุ่นที่ถูกที่สุดคือ %s %s บาท (%s)" % (b, x["name"], format(x["price"], ","), ", ".join(failed) or "ไม่ผ่านเงื่อนไข")})
    for body in c.body_preferred or []:
        if any(r["bodyType"] == body for r in rows):
            continue
        theirs = sorted((x for x in cars if x["bodyType"] == body), key=lambda x: x["price"])[:3]
        if theirs:
            why = "ในงบ (เพดาน %s บาท)" % format(ceiling, ",")
            notes.append({"kind": "body", "key": body, "car_id": theirs[0]["id"],
                          "text": "ไม่มี%s%s รุ่นที่ถูกที่สุดคือ %s" % (BODY_TH.get(body, body), why,
                                  ", ".join("%s %s บาท" % (x["name"], format(x["price"], ",")) for x in theirs))})
    return notes


# ------------------------------------------------------------------ main
def _score_car(car, c, weights, cost):
    """Score one car against criteria + weights without dropping cars that fail filters."""
    s_budget = score_budget(car["price"], c.budget, c.budget_stretch, c.budget_min)
    s_life, life_detail = score_lifestyle(car, c.lifestyles)
    # above the ceiling (only reachable when cars are compared by id): no budget marks, not the middle score
    if s_budget is None:
        s_budget = 0.0
    scores = {
        "budget": s_budget,
        "lifestyle": s_life,
        "design": score_design(car, c.body_preferred),
        "powertrain": score_powertrain(car, c.fuel_preferred),
        "brand": score_brand(car, c.brand_preferred),
    }
    # no data / no input = the middle score (shown on the card); a card with no preference drops out below
    scores = {k: (cfg.UNKNOWN_SCORE if v is None else v) for k, v in scores.items()}
    neutral = neutral_cards(c)
    weights = effective_weights(weights, neutral)
    contrib = {k: weights[k] * scores[k] for k in cfg.CRITERIA}
    total = 100 * sum(contrib.values())

    # Separated non-budget spec/lifestyle fit score (for side-by-side comparison vs budget)
    fit_keys = [k for k in cfg.CRITERIA if k != "budget"]
    fit_w_sum = sum(weights[k] for k in fit_keys) or 1.0
    fit_score = 100.0 * sum(weights[k] * scores[k] for k in fit_keys) / fit_w_sum

    over = None
    if car["price"] > c.budget:
        amt = car["price"] - c.budget
        over = {"amount": amt, "pct": round(100.0 * amt / c.budget, 1),
                "label": "เกินงบ %.1f%% (+%s บาท)" % (100.0 * amt / c.budget, format(amt, ","))}

    # a card the buyer has no preference on is never a car's strong point
    top2 = sorted((k for k in contrib if k not in neutral), key=lambda k: -contrib[k])[:2]
    return {
        "id": car["id"],
        "name": car["name"],
        "brand": car["brand"],
        "price": car["price"],
        "bodyType": car["bodyType"],
        "fuelType": car["fuelType"],
        "seats": car["seats"],
        "photo": car["photo"],
        "official_url": car.get("official_url"),
        "official_url_scope": car.get("official_url_scope"),
        "score": round(total, 1),
        "price_score": round(100 * scores["budget"], 1),
        "fit_score": round(fit_score, 1),
        "points": {k: {"got": round(100 * contrib[k], 1), "max": round(100 * weights[k], 1)} for k in cfg.CRITERIA},
        "budget_diff": car["price"] - c.budget,
        "match_label": "เข้ากัน %d%%" % round(total),
        "criteria": {k: (None if v is None else round(v, 3)) for k, v in scores.items()},
        "contribution": {k: round(100 * v, 1) for k, v in contrib.items()},
        "top_criteria": [{"key": k, "label": cfg.CRITERIA_TH[k]} for k in top2],
        "over_budget": over,
        "asean_ncap_stars": car.get("asean_ncap_stars"),
        "crash_stars": car.get("crash_stars"),
        "unverified": unverified_fields(car),
        "crash_test": car.get("crash_test"),
        "crash_tests": car.get("crash_tests", []),
        "safety_warning": safety_warning(car),
        "annual_cost": cost,
        "monthly": None if c.payment == "cash" else affordability(car["price"], c.monthly_income, cost["total"] if cost else None, c.down_payment_pct, c.loan_years),
        "lifestyle_detail": life_detail,
        "estimated_fields": car.get("estimated", []),
        "consumption": car.get("consumption"),
        "economy": car.get("economy"),
        "economy_unit": car.get("economy_unit"),
        "ev_range_km": car.get("ev_range_km"),
        "warrantyYears": car.get("warrantyYears"),
        "warrantyKm": car.get("warrantyKm"),
        "horsepower": car.get("horsepower"),
        "airbags": car.get("airbags"),
        "ground_clearance_mm": car.get("ground_clearance_mm"),
        "length_mm": car.get("length_mm"),
        "cargo_l": car.get("cargo_l"),
        "has_cargo_bed": car.get("has_cargo_bed"),
        "drivetrain": car.get("drivetrain"),
        "aftersales_registrations": cfg.BRAND_REGISTRATIONS_2569.get(car["brand"]),
    }


def score_specific_cars(car_ids, c, cars=None):
    """Score a specific list of car IDs for side-by-side comparison without dropping over-budget cars."""
    cars = CARS_V2 if cars is None else cars
    by_id = {car["id"]: car for car in cars}
    weights = weights_from_priorities(c.priorities)
    seen = []
    for cid in car_ids:
        if cid in by_id and cid not in seen:
            seen.append(cid)
    rows = [_score_car(by_id[cid], c, weights, annual_cost(by_id[cid], c.km_per_year)) for cid in seen]
    rows.sort(key=lambda r: tie_key(r, c))
    for i, r in enumerate(rows, 1):
        r["rank"] = i
    return rows


def tie_key(r, c):
    """Sort order (item 2 of the 14 Dec 2026 audit). Equal match % is broken by: the use score, then the
    crash test (untested = 3 stars), then the lower yearly running cost, then the price closest to budget."""
    life = r["criteria"]["lifestyle"] if c.lifestyles else 0
    stars = r.get("crash_stars")
    cost = (r.get("annual_cost") or {}).get("total")
    return (-r["score"], -life, -(stars if stars is not None else cfg.NCAP_UNKNOWN_STARS),
            cost if cost is not None else float("inf"), abs(r["price"] - c.budget))


def recommend(c, cars=None):
    cars = CARS_V2 if cars is None else cars
    weights = weights_from_priorities(c.priorities)
    passed, removed_by = apply_filters(cars, c)

    costs = {car["id"]: annual_cost(car, c.km_per_year) for car in passed}
    rows = [_score_car(car, c, weights, costs[car["id"]]) for car in passed]


    rows.sort(key=lambda r: tie_key(r, c))
    # item 1 of the 14 Dec 2026 audit: the body type the buyer picked comes first, then a close body type;
    # other body types move to a separate "ทรงอื่นที่น่าสนใจ" list (unless too few cars of the picked shape)
    other_body = []
    if c.body_preferred:
        tier = lambda r: 0 if r["criteria"]["design"] >= 1.0 else (1 if r["criteria"]["design"] > 0 else 2)
        rows.sort(key=lambda r: tier(r))  # stable: keeps the score order inside each tier
        shaped = [r for r in rows if tier(r) < 2]
        if len(shaped) >= cfg.MIN_RESULTS:
            other_body = [r for r in rows if tier(r) == 2][:cfg.OTHER_BODY_SHOWN]
            rows = shaped
    for i, r in enumerate(rows, 1):
        r["rank"] = i
    for r in other_body:
        r["rank"] = None

    too_few = len(rows) < cfg.MIN_RESULTS
    return {
        "engine": "v2",
        "weights": {k: round(v, 4) for k, v in weights.items()},
        "weights_pct": {k: round(100 * v) for k, v in weights.items()},
        # cards answered "อะไรก็ได้" (or no use picked) are left out of the match % (option ก, 14 Dec 2026)
        "inactive_criteria": [k for k in cfg.CRITERIA if k in neutral_cards(c)] if cfg.NEUTRAL_CARDS_DROP_OUT else [],
        "effective_weights_pct": {k: round(100 * v) for k, v in effective_weights(weights, neutral_cards(c)).items()},
        "total_cars": len(cars),
        "passed_filters": len(rows),
        "results": rows[: c.top_n],
        "other_body_results": other_body,
        # 4.1: never relax filters silently — tell the user which one cut the most
        "too_few_results": too_few,
        "filter_impact": removed_by if too_few else removed_by[:3],
        "near_misses": near_misses(cars, c) if too_few else [],
        "preference_notes": preference_notes(cars, rows, c),
        "affordability": None if (c.payment == "cash" or not c.monthly_income) else {
            "income": c.monthly_income,
            "comfortable_price": int(round(price_for_installment(c.monthly_income * cfg.INCOME_COMFORT, c.down_payment_pct, c.loan_years), -3)),
            "max_price": int(round(price_for_installment(c.monthly_income * cfg.INCOME_MAX, c.down_payment_pct, c.loan_years), -3)),
            "budget_installment": round(monthly_installment(c.budget, c.down_payment_pct, c.loan_years)),
            "budget_pct_of_income": round(100 * monthly_installment(c.budget, c.down_payment_pct, c.loan_years) / c.monthly_income, 1),
            "budget_above_income": c.budget > price_for_installment(c.monthly_income * cfg.INCOME_COMFORT, c.down_payment_pct, c.loan_years),
            "assumptions": "ดาวน์ %d%% ผ่อน %d ปี ดอกเบี้ย %.1f%% ต่อปีแบบคงที่ (ค่าประมาณ ไม่ใช่ข้อเสนอสินเชื่อ)" % (
                round(c.down_payment_pct * 100), c.loan_years, cfg.FIN_FLAT_RATE * 100),
        },
    }


# ----------------------------------------------------------- catalogue views
FEATURE_TH = cfg.FEATURE_TH  # lifestyle features shown on the car page


_UNVERIFIED_RE = re.compile(r"not yet verified:([^.·]*)", re.I)
_UNVERIFIED_KEYS = {"horsepower": "horsepower", "airbags": "airbags", "consumption": "consumption",
                    "warranty": "warranty"}


def unverified_fields(car):
    """Spec values our data lists as 'Not yet verified' (horsepower, airbags, consumption, warranty).
    They are shown as "ยังไม่ยืนยัน" and never stated as fact in chat."""
    m = _UNVERIFIED_RE.search(car.get("source") or "")
    if not m:
        return []
    words = m.group(1).lower()
    return [key for word, key in _UNVERIFIED_KEYS.items() if word in words]


NOT_VERIFIED_TH = "ยังไม่ยืนยัน"


def price_source_matches(car):
    """False when no source note quotes the price we display (e.g. the note still cites an older price,
    or only says 'official price' with no number). Such cars get a 'check with the dealer' flag."""
    shown = "{:,}".format(int(car.get("price") or 0))
    return any(shown in seg for seg in (car.get("source") or "").split(" · "))


def verified(car, key, value):
    """`value`, or None when our data says this spec is not yet verified (so nothing states it as fact)."""
    return None if key in unverified_fields(car) else value


def car_public(car, full=True):
    """One car for the catalogue / detail / compare screens (no scoring)."""
    base = {k: car.get(k) for k in ("id", "name", "brand", "model", "brand_group", "bodyType", "fuelType", "price",
                                     "seats", "horsepower", "airbags", "warrantyYears", "warrantyKm", "photo",
                                     "asean_ncap_stars", "crash_stars", "crash_test", "crash_tests",
                                     "photo_is_ai_generated", "official_url", "official_url_scope")}
    base["unverified"] = unverified_fields(car)
    base["price_source_ok"] = price_source_matches(car)
    if not full:
        return base
    feats = car["_features"]
    base.update({k: car.get(k) for k in ("consumption", "economy", "economy_unit", "drivetrain", "doors",
                                          "ground_clearance_mm", "cargo_l", "has_cargo_bed", "adas",
                                          "maintenance_5y_thb", "source", "collected_on", "estimated",
                                          "transmission", "serviceNetwork", "length_mm")})
    base["annual_cost"] = annual_cost(car, cfg.DEFAULT_KM_PER_YEAR)
    base["km_per_year"] = cfg.DEFAULT_KM_PER_YEAR
    def _feat_label(k):
        if k == "ev_range" and car.get("fuelType") != "ev":
            return "เติมน้ำมันวิ่งทางไกลสะดวก"
        return FEATURE_TH[k]

    known = {k: v for k, v in feats.items() if v is not None and not _untested(car, k) and k in FEATURE_TH}
    base["features_has"] = [_feat_label(k) for k, v in known.items() if v >= _has_cut(k)]
    base["features_missing"] = [_feat_label(k) for k, v in known.items() if v < _has_cut(k)]
    base["lifestyle_fit"] = {cfg.LIFESTYLE_TH.get(k, k): v for k, v in car["lifestyle_fit"].items()}
    base["safety_warning"] = safety_warning(car)
    return base


def catalogue(full=False):
    return [car_public(c, full) for c in CARS_V2]


def car_by_id(cid):
    for c in CARS_V2:
        if c["id"] == cid:
            out = car_public(c, True)
            out["aftersales"] = {"score": round(aftersales_score(c), 2),
                                 "registrations": cfg.BRAND_REGISTRATIONS_2569.get(c["brand"]),
                                 "source": cfg.AFTERSALES_SOURCE}
            return out
    return None
