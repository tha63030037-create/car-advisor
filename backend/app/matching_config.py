# -*- coding: utf-8 -*-
"""
Every tunable number of the v2 matching engine lives here, so each one can be
explained to the committee and changed without touching the engine.
"""

# 4.2 Card zones -> points
ZONE_POINTS = {"most": 3, "important": 2, "less": 1}
# running_cost and safety cards removed (Thanaree, 2 Dec 2026): yearly cost and crash results are still shown
# on each car, but no longer scored.
# brand card added (Thanaree, 2 Dec 2026): optional to answer but always scored.
CRITERIA = ["budget", "lifestyle", "design", "powertrain", "brand"]
CRITERIA_TH = {
    "budget": "งบประมาณ",
    "lifestyle": "การใช้งาน",
    "design": "รูปทรงและดีไซน์",
    "powertrain": "ขุมพลัง",
    "brand": "แบรนด์รถ",
}

# 4.3 Stretchable budget
# Budget card (revised 11 Dec 2026 after the advisor review): a car at or under the budget scores full
# marks (cheaper is never a penalty). Above the budget the score falls in a straight line and reaches
# BUDGET_SCORE_AT_CEILING at budget + stretch (default 15%); dearer than that is filtered out.
BUDGET_SCORE_AT_CEILING = 0.0
# The buyer's price range is [budget_min, budget]. Inside it = full marks. Far cheaper than the range is not
# what the buyer is shopping for (budget 5,000,000 should not lead with a 330,000 city EV), so below
# budget_min the score drops by the % the price is under budget_min. With no budget_min given, the range
# starts this share below the budget (30%: budget 1,000,000 -> 700,000-1,000,000 is full marks).
DEFAULT_BUDGET_BAND = 0.30
DEFAULT_STRETCH = 0.15
STRETCH_OPTIONS = {"none": 0.0, "little": 0.10, "worth_it": 0.20}

# 4.4 Lifestyle feature thresholds (sources noted for the committee)
CARGO_OK_L = 400            # ~ a mid SUV boot; fits camping gear / a large dog crate
CARGO_WORK_L = 500          # loading goods without a pickup bed
GROUND_OFFROAD_MM = 200     # common rule of thumb for unpaved camp roads
CITY_ECON_KML = 17          # petrol km/l considered economical in city use
LONG_TRIP_ECON_KML = 16
LOW_MAINT_5Y_THB = 40000    # below this counts as "low maintenance"

# Lifestyles = what the car is used for (Thanaree, 28 Nov 2026), each measured only by physical specs
# from the maker's spec sheet. Driver-assist systems live in the safety card alone (no double count).
LIFESTYLES = ["city", "long_trips", "offroad", "cargo", "people", "kids", "bulky"]
LIFESTYLE_TH = {
    "city": "ขับในเมือง รถติด จอดในที่แคบ",
    "long_trips": "ขับทางไกล ต่างจังหวัดบ่อย",
    "offroad": "ทางลุย ลูกรัง ขึ้นเขา น้ำท่วม",
    "cargo": "บรรทุกของ ใช้ทำงาน",
    "people": "พาคนเยอะ ครอบครัวใหญ่ ผู้สูงอายุ",
    "kids": "มีเด็กเล็ก",
    "bulky": "ขนของใหญ่ สัตว์เลี้ยง จักรยาน อุปกรณ์แคมป์",
}
# the advisor's family lifestyles (and old saved searches) map onto the usage list
LEGACY_LIFESTYLES = {
    "school_run": ["kids", "city"],
    "camping": ["offroad", "bulky"],
    "merit_family": ["people"],
    "pets": ["bulky"],
    "work_cargo": ["cargo"],
}
FEATURE_TH = {
    "compact": "ตัวรถสั้น เข้าช่องจอดแคบได้ง่าย",
    "city_cost": "ค่าน้ำมันหรือค่าไฟต่อ กม. ต่ำ",
    "ev_range": "วิ่งไกลต่อการชาร์จ",
    "trip_cost": "ค่าน้ำมันหรือค่าไฟเดินทางไกลต่ำ",
    "cargo_trip": "ท้ายรถพอสำหรับเดินทาง",
    "ground_clearance": "ใต้ท้องสูง",
    "four_wd": "ขับเคลื่อนสี่ล้อ",
    "cargo_work": "กระบะหรือท้ายรถขนของได้",
    "fold_flat": "เบาะหลังพับราบ",
    "seven_seats": "7 ที่นั่งขึ้นไป",
    "rear_ac": "ช่องแอร์หลัง",
    "isofix": "จุดยึดเบาะเด็ก ISOFIX",
    "rear_doors": "มีประตูหลัง",
    "crash_safety": "ผลทดสอบการชนดี",
    "cargo_large": "ท้ายรถจุเยอะ",
}
# equal weight inside each lifestyle: no hand-set 1/2/3 points to defend
LIFESTYLE_FEATURES = {
    # Thanaree 5 Dec 2026: energy cost per km counts twice as much as length in city driving
    # 14 Dec 2026 audit item 4: back to 1:1, since 2:1 made "city" pick EVs almost every time
    "city": {"city_cost": 1, "compact": 1},
    # 11 Dec 2026 (advisor review): a long trip also costs fuel per km, so petrol/diesel/hybrid cars are no
    # longer all on full marks just because they have no EV range to worry about
    "long_trips": {"ev_range": 1, "cargo_trip": 1, "trip_cost": 1},
    "offroad": {"ground_clearance": 1, "four_wd": 1},
    "cargo": {"cargo_work": 1, "fold_flat": 1},
    "people": {"seven_seats": 1, "rear_ac": 1},
    # 14 Dec 2026 (Thanaree): crash-test stars added, since ISOFIX + rear doors gave 240 of 263 cars full marks
    "kids": {"isofix": 1, "rear_doors": 1, "crash_safety": 1},
    "bulky": {"cargo_large": 1, "fold_flat": 1},
}
EV_RANGE_KM = (300, 500)          # claimed range: <= 300 km scores 0, >= 500 km scores 1; non-EV = left out
CARGO_TRIP_L = (250, 400)         # luggage for a family trip

# Powertrain card (Thanaree, 28 Nov 2026): the buyer's preferred kind of car. Match = 1, a neighbour = 0.5
# (a hybrid sits between petrol and EV; petrol and diesel are both engines), else 0. "Any" = 1 for all.
FUELS = ["petrol", "diesel", "hybrid", "ev"]
FUEL_TH = {"petrol": "น้ำมัน", "diesel": "ดีเซล", "hybrid": "ไฮบริด", "ev": "ไฟฟ้า"}
FUEL_NEIGHBOURS = {"petrol": ["diesel", "hybrid"], "diesel": ["petrol"], "hybrid": ["petrol", "ev"], "ev": ["hybrid"]}
FUEL_NEIGHBOUR_SCORE = 0.5

DEFAULT_KM_PER_YEAR = 15000
FUEL_PRICE_THB = {"petrol": 38.0, "hybrid": 38.0, "diesel": 32.0}
EV_PRICE_THB_PER_KWH = 6.0   # home/public charging mix
ADAS_ITEMS = ["aeb", "lane_assist", "adaptive_cruise", "parking_sensors", "camera_360"]
MAX_AIRBAGS = 8              # most in the database; keeps safety scores stable across searches
# ASEAN NCAP crash result, when known, is the strongest safety evidence: it takes this share of the
# safety score and equipment (airbags + ADAS) the rest. Unknown = equipment only (never treated as 0).
NCAP_SHARE = 0.5
NCAP_WARN_MAX_STARS = 2      # at or below this, the result card and the explanation carry a warning

# 4.5 Design: body types treated as "close" to each preference
BODY_SIMILAR = {
    "sedan": ["hatchback", "coupe"],
    "hatchback": ["sedan"],
    "coupe": ["sedan"],
    "suv": ["ppv", "mpv"],
    "ppv": ["suv", "pickup", "mpv"],
    "mpv": ["suv", "ppv"],
    "pickup": ["ppv"],
}

# 4.4 (revised 26 Nov 2026) continuous feature scales: value at which a feature scores 0 and 1.
# Replaces yes/no thresholds, which put most cars on 0, .33, .67 or 1 and produced ties.
COMPACT_LENGTH_MM = (5000, 4000)     # >= 5.00 m scores 0, <= 4.00 m scores 1 (widened 5 Dec 2026 so mid-size sedans are not zeroed).
# Why length = tight parking: the legal minimum Thai parking bay is 2.40 x 5.00 m (Building Control Act,
# via autospinn.com), so a 5 m car fills the bay end to end and a 4 m car leaves about 1 m to manoeuvre.
CITY_COST_PER_KM = (4.0, 0.8)        # energy baht/km: >= 4.0 scores 0, <= 0.8 scores 1 (widened 5 Dec 2026 so ordinary petrol cars are not zeroed)
HIGHWAY_COST_PER_KM = (2.6, 1.2)
CARGO_LARGE_L = (250, 500)
CARGO_WORK_L_RANGE = (300, 900)   # a boot never matches a pickup bed (bed = 1)
GROUND_MM = (150, 210)
MAINT_5Y_THB = (60000, 25000)
# Safety: a car with no ASEAN NCAP result is treated as a middle result (3 of 5 stars) — never as 0,
# and never better than a car that was tested and scored 4-5 stars.
NCAP_UNKNOWN_STARS = 3
# Running cost is scored on a fixed scale taken from the whole catalogue (5th-95th percentile of
# yearly cost), so a car's score no longer changes when other cars are filtered in or out.
COST_SCALE_PERCENTILES = (5, 95)

# Monthly income (added 26 Nov 2026; since 26 Nov late evening only asked of buyers who finance and used
# for information only: installment and its share of income, never a filter or a score). Thai car-buying guides put the installment at no more than 30% of
# income (Sanook Auto, Autospinn); lenders rarely approve more than about half of income (Sanook Auto).
# The installment is an estimate with fixed assumptions, not a finance quote.
FIN_DOWN = 0.25          # down payment share (guides suggest 15-25%+)
FIN_YEARS = 5            # 60 monthly payments
FIN_FLAT_RATE = 0.03     # flat interest per year, assumed
INCOME_COMFORT = 0.30    # installment <= 30% of income: comfortable
INCOME_MAX = 0.50        # above 50%: lenders rarely approve -> labelled 'เกินกำลังผ่อน'

# Every card always counts with its full weight (Thanaree, 2 Dec 2026): a card is never skipped.
# When a car has no data for a card, or the buyer gave no input for it, the card scores this middle
# value for that car (same idea as an untested car counting as 3 of 5 stars).
UNKNOWN_SCORE = 0.5
# Brand card: a brand the buyer likes = 1, any other brand = 0. No brand picked = no preference, so
# every car scores this (like "ไม่สนใจ" on the powertrain card); the card still keeps its weight.
BRAND_NO_PREFERENCE = 1.0
# Body type, same rule (Thanaree, 14 Dec 2026): "any shape" = full marks for every car.
BODY_NO_PREFERENCE = 1.0
# Match % (Thanaree, 14 Dec 2026, option ก of the scoring audit): a card the buyer has no preference on
# ("อะไรก็ได้" body / brand / powertrain, or no use picked) gives every car the same score, so it is left out
# of the match % altogether (weight 0) instead of handing every car free points. Budget always counts.
NEUTRAL_CARDS_DROP_OUT = True

MIN_RESULTS = 3
OTHER_BODY_SHOWN = 3   # cars of another body type shown in the separate "ทรงอื่นที่น่าสนใจ" box
DEFAULT_TOP_N = 10

# After-sales (added 28 Nov 2026, from the empathy map: buyers lean to brands that are "easy to fix,
# cheap parts, easy to resell"). Proxy: how many cars of the brand were registered in Thailand
# Jan-Oct 2569 (Department of Land Transport, compiled by car250.com, 14 Nov 2026). More cars on the
# road means more service points, parts and buyers for a used car. Log scale: <= 300 cars scores 0,
# >= 100,000 scores 1. A brand not in the list scores in the middle (0.5), like an untested car.
AFTERSALES_SHARE = 0.25            # share of the running-cost card; the rest is yearly energy + maintenance
AFTERSALES_REG_RANGE = (300, 100000)
AFTERSALES_UNKNOWN = 0.5
AFTERSALES_SOURCE = "ยอดจดทะเบียนรถใหม่ ม.ค.–ต.ค. 2569 กรมการขนส่งทางบก (รวบรวมโดย car250.com 14 พ.ย. 2569)"
BRAND_REGISTRATIONS_2569 = {
    "Toyota": 208209, "Honda": 64016, "Isuzu": 54912, "BYD": 37721, "Omoda": 29894, "Jaecoo": 29894,
    "MG": 28191, "Mitsubishi": 22538, "GWM": 16895, "GAC": 16515, "Hyptec": 16515, "Geely": 14795,
    "Ford": 13908, "Deepal": 12096, "Tesla": 9732, "Chery": 8526, "BMW": 7850, "Mazda": 7507,
    "Nissan": 6750, "Mercedes-Benz": 6041, "Zeekr": 5951, "Changan": 5672, "XPENG": 5443,
    "Suzuki": 3978, "Wuling": 2754, "Hyundai": 2120, "Riddara": 1694, "MINI": 1559, "Volvo": 1503, "Porsche": 1276,
    "Kia": 1238, "AVATR": 1200, "Denza": 1049, "Lexus": 699, "Audi": 360, "Neta": 299, "Subaru": 223,
    "Peugeot": 72,
}
