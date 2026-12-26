# -*- coding: utf-8 -*-
"""Land Rover line-up asked for by a customer (26 Dec 2026), plus two values found for earlier cars.

* adds the six models on the official Thai price sheet that the catalogue did not have
* corrects "Land Rover Defender" (id 242): the 6,999,000 baht car is the Defender 110 plug-in hybrid with
  404 hp, not a 300 hp petrol car. Its brand was stored as "Land" in the Chinese group; same group mistake
  fixed for Jeep
* BMW 430i Convertible airbags and Triton Mega Cab consumption, which were still unverified

Same rule and same in-place editing as data_update_2026_12e.py / _12f.py. Left out on purpose: Range Rover
SV (18.7 million baht), Defender OCTA, Trophy and Battersea trims (same cars), and Evoque / Discovery
(not on the price sheet).

Run once from backend/:  python3 scripts/data_update_2026_12g.py
"""
import csv
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import data_update_2026_12e as add  # noqa: E402
import data_update_2026_12f as fix  # noqa: E402

READ = add.READ
SHEET = "cdn-jaguarlandrover.com/system/apio/th/TH_LandRover_PriceSheet.pdf (Land Rover Thailand price sheet, effective 1 Jan 2027)"
TD_DEF = "landrover.com/content/dam/lrdx/pdfs/xi/wltp/Land-Rover-Defender-TD-Insert-1L6632600000XIEN01P.pdf (official technical data)"
TD_RRS = "landrover.com/content/dam/lrdx/pdfs/xi/wltp/Land-Rover-Range-Rover-Sport-TD-Insert-1L4612700000XIEN01P.pdf (official technical data)"
TD_RR = "landrover.com/content/dam/lrdx/pdfs/xi/wltp/Land-Rover-Range-Rover-TD-Insert-1L4602700000XIEN01P.pdf (official technical data)"
VELAR = "pdfgen.config.rangerover.com/lr/en_xi/l560_k25/4cj1q/ (official configurator sheet, Velar P400e)"
AIRBAG_DEF = "headlightmag.com/official-price-land-rover-defender-90-110/ (front, side and curtain; Thai Defender 90 and 110)"
WARRANTY = (3, 100000, "landrover.co.th/ownership/warranty/standard-warranty and the price sheet")
FULL = add.FULL

COMMON = dict(body="suv", price_src=SHEET, net="medium", nat="other", warranty=WARRANTY)
NEW = [
    dict(COMMON, name="Land Rover Defender 90", fuel="diesel", price=7499000, trim="3.0 AWD X-Dynamic SE Plus, 3 doors",
         life=["adventure"], hp=(249, SHEET), airbags=(6, AIRBAG_DEF),
         economy=(11.6, TD_DEF + ", WLTP 8.3-9.0 l/100km, middle value 8.65"), length=4583,
         spec=dict(drivetrain="AWD", doors=3, ground_clearance_mm=225, cargo_l=297, isofix=True,
                   rear_seat_fold_flat=True, adas=dict(FULL)),
         spec_src=TD_DEF + "; equipment: landrover.co.th/showroom/defender-90-2026-d250-diesel-mild-hybrid-santorini-black-110878"),
    dict(COMMON, name="Land Rover Defender 110 Diesel", fuel="diesel", price=7999000, trim="3.0 AWD X-Dynamic SE Plus, 5 doors",
         life=["adventure", "family"], hp=(249, SHEET), airbags=(6, AIRBAG_DEF),
         economy=(11.4, TD_DEF + ", WLTP 8.5-9.1 l/100km, middle value 8.8"), length=5018,
         spec=dict(drivetrain="AWD", doors=5, ground_clearance_mm=228, cargo_l=786, isofix=True, adas=dict(FULL)),
         partial=["adas"], spec_src=TD_DEF + "; ISOFIX: headlightmag.com/official-price-land-rover-defender-90-110/"),
    dict(COMMON, name="Land Rover Defender 130", fuel="diesel", price=8999000, trim="3.0 X-Dynamic SE Plus, long wheelbase",
         seats=8, life=["family", "adventure"], hp=(350, SHEET), airbags=6,
         economy=(11.1, TD_DEF + ", WLTP 8.7-9.3 l/100km, middle value 9.0"), length=5358,
         spec=dict(drivetrain="AWD", doors=5, ground_clearance_mm=218, cargo_l=290, rear_ac_vents=True,
                   rear_seat_fold_flat=True),
         spec_src=TD_DEF + "; seats, vents and folding: autoinfo.co.th/online/434839"),
    dict(COMMON, name="Land Rover Range Rover Velar", fuel="hybrid", price=4999000, trim="2.0 AWD Dynamic SE Plus, plug-in hybrid",
         life=["family", "business"], hp=(404, SHEET),
         airbags=(6, "autospinn.com/2025/06/range-rover-velar-thailand-official-price-and-spec-143789"),
         battery=(19.2, 58, "WLTP", "landrover.co.th/range-rover/range-rover-velar/overview"), length=4797,
         spec=dict(drivetrain="AWD", ground_clearance_mm=214, cargo_l=503, isofix=True, rear_seat_fold_flat=True, adas=dict(FULL)),
         spec_src=VELAR + "; equipment: landrover.co.th/showroom/range-rover-velar-2026-phev-p400e-petrol-plug-in-electric-hybrid-fuji-white-105787"
                          " and autospinn.com/2025/06/range-rover-velar-thailand-official-price-and-spec-143789"),
    dict(COMMON, name="Land Rover Range Rover Sport", fuel="hybrid", price=8499000, trim="3.0 AWD SE Plus, plug-in hybrid",
         life=["family", "business"], hp=(460, SHEET), airbags=6,
         battery=(38.2, 118, "WLTP", TD_RRS), length=4946,
         spec=dict(drivetrain="AWD", ground_clearance_mm=209, cargo_l=647, adas=dict(FULL)),
         partial=["ground_clearance_mm", "adas"], spec_src=TD_RRS),
    dict(COMMON, name="Land Rover Range Rover", fuel="hybrid", price=13799000, trim="3.0 AWD Autobiography LWB Plus, plug-in hybrid",
         life=["business", "family"], hp=(460, SHEET), airbags=6,
         battery=(38.2, 109, "WLTP (middle of 102-116)", TD_RR), length=5252,
         spec=dict(drivetrain="AWD", ground_clearance_mm=215, cargo_l=818), spec_src=TD_RR),
]

C = "https://commons.wikimedia.org/wiki/File:"
# id: (front (author, licence, file), rear (author, licence, file), note under the rear photo)
PHOTOS = {
    316: (("A1C6", "CC BY-SA 4.0", "2024_Land_Rover_Defender_90_X-Dynamic_HSE_D250.jpg"),
          ("Fukswityu", "CC BY-SA 4.0", "2023_Land_Rover_Defender_90_rear.jpg"), None),
    317: (("Vauxford", "CC BY-SA 4.0", "2020_Land_Rover_Defender_SE_D240_Automatic_2.0_Front.jpg"),
          ("Vauxford", "CC BY-SA 4.0", "2020_Land_Rover_Defender_SE_D240_Automatic_2.0_Rear.jpg"),
          "ตัวถังเดียวกัน ภาพเป็นรุ่นปี 2020"),
    318: (("Ethan Llamas", "CC BY-SA 4.0", "Land_Rover_Defender_L663_130_2.0TD_X-Dynamic_HSE_Sedona_Red_Metallic_-_front.jpg"),
          ("Ethan Llamas", "CC BY-SA 4.0", "Land_Rover_Defender_L663_130_2.0TD_X-Dynamic_HSE_Sedona_Red_Metallic_-_rear.jpg"),
          "ตัวถังเดียวกัน ภาพเป็นรุ่นย่อย X-Dynamic HSE"),
    319: (("Aos.1905", "CC BY-SA 4.0", "Range_Rover_Velar_P400e_Dynamic_HSE_at_Japan_Mobility_Show_Kansai_2025.jpg"),
          ("Aos.1905", "CC BY 4.0", "Land_Rover_Range_Rover_Velar_Dynamic_SE_(rear_three-quarter_view)_at_EV_LIFE_KOBE_2026.jpg"), None),
    320: (("Mr.choppers", "CC BY-SA 3.0", "2023_Range_Rover_Sport_P400_Dynamic_SE_in_Fuji_White,_front_left.jpg"),
          ("Mr.choppers", "CC BY-SA 3.0", "2023_Range_Rover_Sport_P400_Dynamic_SE_in_Fuji_White,_rear_left.jpg"),
          "ตัวถังเดียวกัน ภาพเป็นรุ่นย่อย P400 Dynamic SE"),
    321: (("HJUdall", "CC0", "23_Land_Rover_Range_Rover_P530_SE_LWB.jpg"),
          ("Tokumeigakarinoaoshima", "CC BY-SA 4.0", "Land_Rover_RANGE_ROVER_AUTOBIOGRAPHY_P550_AWD_PHEV_(L460)_rear.jpg"),
          "ตัวถังรุ่นเดียวกัน ภาพเป็นรุ่นย่อย P550e"),
}
NCAP = "https://www.euroncap.com/en/results/"
CRASH = {
    316: (NCAP + "land+rover/defender/41395", 2020, "Current L663 Defender (tested as Defender 110)."),
    317: (NCAP + "land+rover/defender/41395", 2020, "Current L663 Defender (tested as Defender 110)."),
    319: (NCAP + "land-rover/range-rover-velar/28393", 2017, "Rating applies to all Velars; tested in 2017."),
    320: ("https://cdn.euroncap.com/media/74720/euroncap-2022-land-rover-range-rover-sport-datasheet.pdf", 2022, None),
    321: (NCAP + "land-rover/range-rover/47130", 2022, "Covers the plug-in hybrid and the long wheelbase."),
}


def credit(p):
    return "ภาพ: %s / Wikimedia Commons (%s) · ดัดแปลง: ตัดพื้นหลัง|%s%s" % (p[0], p[1], C, p[2])


def edit_line(text, cid, base):
    start = text.index("{'id': %d," % cid)
    end = text.index("\n", start)
    line = text[start:end]
    for key, val in base.items():
        line, n = re.subn(r"('%s': )('[^']*'|None|\d+)" % key, lambda m: m.group(1) + repr(val), line, count=1)
        assert n == 1, (cid, key)
    return text[:start] + line + text[end:]


def main():
    add.NEW = NEW
    add.main()  # appends ids 316-321, hidden until their photos are credited below

    correct_earlier_cars()

    text = open(add.DB, encoding="utf-8", newline="").read()
    text = re.sub(r"PHOTO_PENDING = \{[^}]*\}", "PHOTO_PENDING = set()", text)
    rears = fix.load("car_rear_photos.json")
    crash = fix.load("crash_tests.json")
    rows = []
    for cid, (front, rear, note) in PHOTOS.items():
        name = NEW[cid - 316]["name"]
        text = edit_line(text, cid, {"credit": credit(front)})
        rears[str(cid)] = {"file": "%d-rear.jpg" % cid, "credit": credit(rear), "note": note}
        for f, p in (("%d-%s.jpg" % (cid, add.slug(name)), front), ("%d-rear.jpg" % cid, rear)):
            assert os.path.exists(os.path.join(add.BACKEND, "..", "frontend", "public", "cars", f)), f
            rows.append([cid, name, f, "real photo (Wikimedia Commons)", p[0], p[1], C + p[2],
                         "background removed and placed on a light studio backdrop; derivative shared under the same licence"])
    for cid, (url, year, note) in CRASH.items():
        crash["results"][str(cid)] = {"program": "Euro NCAP", "stars": 5, "year": year, "url": url, "note": note}
    crash["results"]["242"]["note"] = "Current L663 Defender. ANCAP also rated it (110 variants, excluding V8)."
    text = edit_line(text, 242, {"name": "Land Rover Defender 110 PHEV", "fuelType": "hybrid", "horsepower": 404, "warrantyKm": 100000,
                                 "consumption": "2.63 km/kWh"})
    text = edit_line(text, 312, {"consumption": "15.5 km/l"})
    open(add.DB, "w", encoding="utf-8", newline="").write(text)
    fix.save("car_rear_photos.json", rears)
    with open(os.path.join(add.DATA, "crash_tests.json"), "w", encoding="utf-8") as f:
        f.write(json.dumps(crash, ensure_ascii=False, indent=1) + "\n")
    with open(os.path.join(add.BACKEND, "..", "docs", "photo_sources.csv"), "a", encoding="utf-8", newline="") as f:
        csv.writer(f, lineterminator="\n").writerows(rows)
    refresh_audit({242, 304, 312})


# earlier cars: (values for car_specs.json, new notes, what the notes confirm)
FIXES = {
    242: (dict(brand="Land Rover", model="Defender 110 PHEV", brand_group="euro", maintenance_5y_thb=89000,
               cargo_l=670, doors=5, isofix=True, economy=2.63, economy_unit="km/kWh"),
          ["Horsepower 404 (plug-in hybrid): " + SHEET, "Airbags 6: " + AIRBAG_DEF,
           "Consumption calculated 38.0 kWh/100km = battery 19.2 kWh / official range 50-51 km WLTP (not a published "
           "consumption figure): " + TD_DEF,
           "Specs cargo_l (786 l less 116 l for the battery), doors: " + TD_DEF,
           "Specs isofix: headlightmag.com/official-price-land-rover-defender-90-110/",
           "Warranty 3 yr / 100,000 km: " + WARRANTY[2],
           "Length 5,018 mm with the rear spare wheel: " + TD_DEF],
          {"horsepower", "airbags", "consumption", "warranty"}),
    304: ({}, ["Airbags 6 (front, side and head airbags, counted from the positions listed): bmw.co.th/content/dam/bmw/marketTH/"
               "common/Brochure/2024/4-20241113-02_EN.pdf.asset.1739511118774.pdf"], {"airbags"}),
    312: (dict(economy=15.5),
          ["Consumption 15.5 km/l: mitsuchookiat.com/models/triton-mega-cab-street (Mitsubishi dealer page for this trim); road test of "
           "the same 150 hp 6MT Mega Cab gave 15.54 km/l: headlightmag.com/2024-09-17-acceleration-fuel-consumption-mitsubishi-mega-cab-pro/"],
          {"consumption"}),
}


def checked_source(source, notes, done):
    """Take `done` out of the "Not yet verified" list and append the new notes."""
    m = re.search(r"Not yet verified: ([a-z, ]+)", source)
    still = [x for x in m.group(1).strip().split(", ") if x not in done]
    source = source.replace(m.group(0).rstrip(), "Not yet verified: " + ", ".join(still)) if still else \
        source.replace(". " + m.group(0).rstrip(), "")
    return " · ".join([source, "Third check 26 Dec 2026"] + ["%s, %s" % (n, READ) for n in notes])


def correct_earlier_cars():
    specs, over, dims = (fix.load(n) for n in ("car_specs.json", "car_specs_overrides.json", "car_dimensions.json"))
    for row in specs:
        if row["brand"] == "Jeep":
            row["brand_group"] = "usa"
        if row["id"] not in FIXES:
            continue
        values, notes, done = FIXES[row["id"]]
        ov = over[str(row["id"])]
        source = checked_source(row["source"], notes, done)
        row.update(values, source=source)
        ov.update({k: v for k, v in values.items() if k not in ("brand", "model", "brand_group", "maintenance_5y_thb")}, source=source)
        checked = set(values) - {"maintenance_5y_thb"}
        for rec in (row, ov):
            rec["estimated"] = [f for f in rec.get("estimated", []) if f not in checked]
    dims["length_mm"]["242"] = 5018
    dims["verified"]["242"] = "%s, %s" % (TD_DEF, READ)
    fix.save("car_specs.json", specs)
    fix.save("car_specs_overrides.json", over)
    fix.save("car_dimensions.json", dims)


def refresh_audit(ids):
    path = os.path.join(add.DATA, "car_specs_audit.csv")
    raw = open(path, encoding="utf-8", newline="").read()
    from app.database import CARS  # imported after the write, so it sees the new values
    cars = {c["id"]: c for c in CARS}
    by_id = {c["id"]: c for c in fix.load("car_specs.json")}
    rows = list(csv.reader(raw.lstrip("\ufeff").splitlines(True)))
    for r in rows[1:]:
        cid = int(r[0])
        if cid in ids:
            flat = dict(by_id[cid], **by_id[cid]["adas"])
            flat.update({k: cars[cid][k] for k in ("price", "bodyType", "fuelType", "seats", "airbags")})
            flat["n_estimated"] = len(by_id[cid]["estimated"])
            r[:] = ["" if flat.get(k) is None else str(flat[k]) for k in rows[0]]
    with open(path, "w", encoding="utf-8", newline="") as f:
        if raw.startswith("\ufeff"):
            f.write("\ufeff")
        csv.writer(f, lineterminator="\r\n" if "\r\n" in raw else "\n").writerows(rows)


if __name__ == "__main__":
    main()
