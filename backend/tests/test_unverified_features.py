# Retest 16 Dec 2026: values we could not confirm ("ยังไม่ยืนยัน") must not say a car has or lacks
# something, must not be a strength, and must not count in the lifestyle fit %.
import os
import sys

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from app import matching
from app.matching import CARS_V2, car_public, lifestyle_fit

FIELDS = {"isofix": "จุดยึดเบาะเด็ก ISOFIX", "rear_ac_vents": "ช่องแอร์หลัง", "rear_seat_fold_flat": "เบาะหลังพับราบ"}


def test_estimated_equipment_is_never_a_strength_or_missing():
    for car in CARS_V2:
        p = car_public(car)
        for field, label in FIELDS.items():
            if field in (car.get("estimated") or []):
                assert label not in p["features_has"] and label not in p["features_missing"], (car["id"], field)


def test_estimated_equipment_is_left_out_of_fit():
    car = dict(next(c for c in CARS_V2 if c.get("crash_stars") is not None))
    car.update(isofix=True, doors=4, estimated=[])
    sure, _ = lifestyle_fit(car)
    car.update(isofix=False, estimated=["isofix"])
    unsure, feats = lifestyle_fit(car)
    assert feats["isofix"] is None
    # with ISOFIX unknown the kids fit is the mean of rear doors and crash stars only
    assert unsure["kids"] == round((1.0 + car["crash_stars"] / 5.0) / 2, 4)
    assert sure["kids"] >= unsure["kids"]


def test_lifestyle_detail_lists_estimated_item_as_unknown():
    car = next(c for c in CARS_V2 if "rear_ac_vents" in (c.get("estimated") or []))
    _, detail = matching.score_lifestyle(car, ["people"])
    assert "ช่องแอร์หลัง" in detail[0]["unknown"]
