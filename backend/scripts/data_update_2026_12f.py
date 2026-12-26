# -*- coding: utf-8 -*-
"""Second check of the 34 cars added by data_update_2026_12e.py (26 Dec 2026).

Fills values that were still "Not yet verified", corrects the ones a source contradicts, swaps the
BMW M340i photo for the current facelift car and credits it. Edits the data files IN PLACE (do not run
build_car_specs.py: it would wipe the hand edits).

Rule: a value is confirmed only when the cited page states it for the priced trim. An airbag count is
also accepted when the page lists every airbag position, and the note then says it was counted from
that list. Anything else stays in "Not yet verified" / "estimated" (shown as "ยังไม่ยืนยัน").

Run once from backend/:  python3 scripts/data_update_2026_12f.py
"""
import csv
import json
import os
import re
import sys

BACKEND = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, BACKEND)
DB = os.path.join(BACKEND, "app", "database.py")
DATA = os.path.join(BACKEND, "app", "data")
READ = "read 26 Dec 2026"
MARK = "Second check 26 Dec 2026"
UNLIMITED = 999999

GWM500 = "gwm.co.th/content/dam/gwm/pages/th/en/model/tank-500-hev/GWM TANK 500 Diesel_HEV Specification.pdf"
H6 = "gwm.co.th/content/dam/gwm/pages/th/en/model/haval-h6-hev/GWM NEW Haval H6 Specification.pdf"
BMW3 = "bmw.co.th/content/dam/bmw/marketTH/common/Brochure/2025/3-20250625-01_EN.pdf.asset.1763550156076.pdf"
BMWX5 = "bmw.co.th/content/dam/bmw/marketTH/common/Brochure/2024/X5-20250130-01_EN_WLTP.pdf.asset.1740723766282.pdf"
A7 = "emea-dam.audi.com/adobe/assets/urn:aaid:aem:b385e9c4-e3fc-447a-9cad-c29be2d52e23/original/as/A7-Sportback.pdf"
CAYENNE = "porsche.com/pap/_thailand_/models/cayenne/cayenne-models/cayenne-e-hybrid"
PANAMERA = "porsche.com/pap/_thailand_/models/panamera/panamera-models/panamera-4-e-hybrid/"
NO_KM_LIMIT = " + no mileage limit: porsche.com/international/accessoriesandservice/porscheservice/vehicleinformation/"
SMART4 = "autospinn.com/2026/12/smart-smart-2-motor-expo-2026-153814"
LIST = " (counted from the airbag positions listed)"


def adas(aeb, lane, acc, sensors, cam):
    return {"aeb": aeb, "lane_assist": lane, "adaptive_cruise": acc, "parking_sensors": sensors, "camera_360": cam}


# airbags=(n, src), warranty=(years, km, src), economy=(value, note + src), length=(mm, src)
# spec=[(confirmed fields, src), ...]; guess / airbags_guess = better estimates that stay unverified
FIX = {
    282: dict(spec=[(dict(ground_clearance_mm=175), "car250.com/leapmotor-b03x-30.html")]),
    283: dict(airbags=(7, "car250.com/smart1-2026-111.html" + LIST)),
    284: dict(airbags=(7, "autolifethailand.tv/official-price-smart-3-ev-bev-suv-coupe-thailand-thonburi-mercedes-benz/" + LIST),
              warranty=(4, 100000, SMART4)),
    285: dict(airbags=(7, "headlightmag.com/official-price-smart-hashtag-5/" + LIST),
              warranty=(4, 100000, "headlightmag.com/official-price-smart-hashtag-5/")),
    287: dict(spec=[(dict(adas=adas(True, False, True, True, True)),
                     "headlightmag.com/official-price-mitsubishi-pajero-sport-prime-my2026/ (no lane keeping listed; rear sensors only)")]),
    289: dict(airbags=(9, "headlightmag.com/estimated-price-voyah-dream-bev" + LIST),
              warranty=(6, 200000, "car250.com/voyah-dream-bev.html (launch campaign)"),
              spec=[(dict(adas=adas(True, True, True, True, True)), "headlightmag.com/estimated-price-voyah-dream-bev"),
                    (dict(rear_seat_fold_flat=True), "autospinn.com/2026/11/review-voyah-dream-2026-153522")]),
    290: dict(airbags=(6, GWM500), economy=(14.0, "Consumption 14 km/l (ECO sticker): autoinfo.co.th/special/569789"),
              spec=[(dict(ground_clearance_mm=224, rear_seat_fold_flat=True, isofix=True,
                          adas=adas(True, True, True, True, True)), GWM500)]),
    291: dict(spec=[(dict(rear_seat_fold_flat=True, rear_ac_vents=True, roof_rails=True, isofix=True,
                          adas=adas(True, True, True, True, True)), H6)]),
    293: dict(spec=[(dict(rear_seat_fold_flat=True), "autolifethailand.tv/official-price-lotus-emeya-my26-ev-bev/")]),
    295: dict(airbags=(10, CAYENNE + LIST),
              warranty=(2, UNLIMITED, "autolifethailand.tv/official-price-porsche-cayenne-s-e-hybrid-coupe-my2026/" + NO_KM_LIMIT),
              economy=(4.07, "Consumption 24.6 kWh/100km (official weighted combined, equals 4.07 km/kWh): " + CAYENNE),
              spec=[(dict(drivetrain="AWD", ground_clearance_mm=208, isofix=True, adas=adas(True, True, False, True, True)),
                     CAYENNE + " (cruise control is listed, adaptive cruise is not)")]),
    296: dict(airbags=(10, PANAMERA + LIST),
              warranty=(2, UNLIMITED, "dealer.porsche.com/th/bangkok/th-TH/News-and-Events/5-Years-Exclusive-Campaign" + NO_KM_LIMIT),
              economy=(3.72, "Consumption 26.9 kWh/100km (official weighted combined, equals 3.72 km/kWh): " + PANAMERA),
              spec=[(dict(drivetrain="AWD", ground_clearance_mm=131, isofix=True, adas=adas(True, True, False, True, True)),
                     PANAMERA + " (cruise control is listed, adaptive cruise is not)")]),
    297: dict(airbags_guess=9,  # GLC 400 Electric has 9 (team-bhp.com); not stated for the Thai GLC 300
              economy=(6.43, "Consumption 15.1-16.0 kWh/100km (published, middle value 15.55 equals 6.43 km/kWh): "
                             "headlightmag.com/official-price-mercedes-benz-glc-electric/"),
              spec=[(dict(adas=adas(True, True, True, True, True)),
                     "autolifethailand.tv/official-price-mercedes-benz-glc-ev-suv-thailand/")]),
    298: dict(warranty=(3, UNLIMITED, "autolifethailand.tv/official-price-mercedes-benz-c350e-night-edition/"),
              spec=[(dict(rear_seat_fold_flat=True, adas=adas(True, True, True, True, False)),
                     "autolifethailand.tv/official-discount-price-mercedes-benz-c-350-e-plug-in-hybrid-motor-expo-2026/")]),
    300: dict(warranty=(3, UNLIMITED, "headlightmag.com/2023-08-10-picture-specs-mercedes-benz-glc-350-e-4matic-amg-dynamic/"),
              spec=[(dict(roof_rails=True, adas=adas(True, True, True, True, True)),
                     "headlightmag.com/2023-08-10-picture-specs-mercedes-benz-glc-350-e-4matic-amg-dynamic/"),
                    (dict(rear_ac_vents=True), "autolifethailand.tv/official-price-mercedes-benz-glc-350-e-4matic-x254/")]),
    301: dict(airbags=(6, BMW3 + LIST),
              economy=(4.54, "Consumption 20.7-23.4 kWh/100km WLTP (official, middle value 22.05 equals 4.54 km/kWh): " + BMW3)),
    302: dict(airbags=(6, BMW3 + LIST)),
    303: dict(economy=(18.5, "Consumption 18.5 km/l (ECO sticker): bmw.co.th/en_TH/all-models/5-series/sedan/"
                             "5-series-sedan-2023-g60-technical-data.html/520d-m-sport-pro.bmw"),
              spec=[(dict(ground_clearance_mm=154), "headlightmag.com/2024-02-27-official-price-bmw-520d-m-sport-g60/")]),
    305: dict(airbags=(6, BMWX5 + LIST),
              economy=(4.01, "Consumption 22.9-27.0 kWh/100km WLTP (official, middle value 24.95 equals 4.01 km/kWh): " + BMWX5),
              spec=[(dict(roof_rails=True), BMWX5)]),
    306: dict(spec=[(dict(adas=adas(True, False, True, True, True)),
                     "autolifethailand.tv/official-price-audi-s6-sportback-e-tron-ev-bev-thailand (lane departure warning only)")]),
    307: dict(airbags=(6, "autolifethailand.tv/official-price-all-new-audi-q3-sportback-tech-plus-pro-thailand-2026/"),
              spec=[(dict(drivetrain="2WD", cargo_l=488, rear_seat_fold_flat=True, rear_ac_vents=True),
                     "autolifethailand.tv/official-price-all-new-audi-q3-sportback-tech-plus-pro-thailand-2026/"),
                    (dict(adas=adas(True, False, True, True, False)),
                     "headlightmag.com/2026-05-28-picture-specs-audi-q3-s-line-tech-plus-mhev (same trim; lane departure warning only, rear camera)")]),
    308: dict(airbags=(6, A7 + LIST),
              spec=[(dict(adas=adas(False, False, False, True, True)),
                     A7 + " (S line: no pre sense, no lane assist, plain cruise control)")]),
    309: dict(airbags=(6, "headlightmag.com/official-price-audi-a6-sedan-40-tfsi-s-line/" + LIST),
              economy=(17.2, "Consumption 5.6-6.0 l/100km (official, middle value 5.8 equals 17.2 km/l): thairath.co.th/news/auto/testdrive/2874957"),
              spec=[(dict(rear_seat_fold_flat=True, rear_ac_vents=True, isofix=True),
                     "headlightmag.com/official-price-audi-a6-sedan-40-tfsi-s-line/")],
              guess=dict(adas=adas(True, False, False, True, False))),
    310: dict(guess=dict(adas=adas(True, False, True, True, True))),
    312: dict(airbags=(3, "autolifethailand.tv/official-price-mitsubishi-triton-street-mega-cab/"),
              length=(5265, "autostation.com/cars/mitsubishi-triton-street-officially-launched-in-thailand/"),
              guess=dict(ground_clearance_mm=179)),
    313: dict(warranty=(3, 100000, "nissan.co.th/vehicles/new-vehicles/navara-king-cab/after-sales.html"),
              economy=(14.1, "Consumption 14.1 km/l: en.nissan.co.th/vehicles/new-vehicles/navara-king-cab/comparison.html"),
              spec=[(dict(drivetrain="2WD", rear_ac_vents=True),
                     "en.nissan.co.th/vehicles/new-vehicles/navara-king-cab/comparison.html")],
              guess=dict(isofix=False)),
    314: dict(warranty=(3, 100000, "nissan.co.th/vehicles/new-vehicles/navara-single-cab/after-sales.html"),
              spec=[(dict(isofix=False, rear_ac_vents=False, adas=adas(False, False, False, False, False)),
                     "en.nissan.co.th/vehicles/new-vehicles/navara-single-cab/specifications.html (none in the official equipment list)")]),
    315: dict(warranty=(5, 150000, "ford.co.th/showroom/trucks/ford-ranger/xl-plus/"),
              length=(5370, "ford.co.th Ranger XL+ Open Cab brochure 2024 (tc-ranger-brochure4p-ras-web-2024.pdf)"),
              spec=[(dict(drivetrain="2WD"), "ford.co.th/showroom/trucks/ford-ranger/xl-plus/"),
                    (dict(ground_clearance_mm=235), "ford.co.th Ranger XL+ Open Cab brochure 2024 (tc-ranger-brochure4p-ras-web-2024.pdf)")],
              guess=dict(adas=adas(False, False, False, False, False), isofix=False)),
}
M340I_PHOTO = ("ภาพ: Harvey Bold / Wikimedia Commons (CC0) · ดัดแปลง: ตัดพื้นหลัง|https://commons.wikimedia.org/wiki/File:"
               "2024_BMW_M340i_xDrive_-_2998cc_3.0_(374PS)_Petrol_-_Brooklyn_Grey_-_11-2024,_Front.jpg")


def load(name):
    with open(os.path.join(DATA, name), encoding="utf-8") as f:
        return json.load(f)


def save(name, data):
    with open(os.path.join(DATA, name), "w", encoding="utf-8", newline="") as f:
        f.write(json.dumps(data, ensure_ascii=False, indent=2) + "\n")


def new_source(source, fix):
    """Drop what is now checked from "Not yet verified" and swap superseded notes for the new ones."""
    head, *notes = source.split(" · ")
    m = re.match(r"(.*?)\. Not yet verified: (.*)$", head)
    open_items = m.group(2).split(", ") if m else []
    head = m.group(1) if m else head
    done = {"airbags": "airbags" in fix, "warranty": "warranty" in fix, "consumption": "economy" in fix}
    open_items = [x for x in open_items if not done.get(x)]
    if "economy" in fix:
        notes = [n for n in notes if not n.startswith("Consumption")]
    add = []
    if "airbags" in fix:
        add.append("Airbags %d: %s" % fix["airbags"])
    if "warranty" in fix:
        y, km, src = fix["warranty"]
        add.append("Warranty %d yr / %s km: %s" % (y, "unlimited" if km == UNLIMITED else format(km, ","), src))
    if "economy" in fix:
        add.append(fix["economy"][1])
    for fields, src in fix.get("spec", []):
        add.append("Specs %s: %s" % (", ".join(sorted(fields)), src))
    if "length" in fix:
        add.append("Length %s mm: %s" % (format(fix["length"][0], ","), fix["length"][1]))
    if open_items:
        head += ". Not yet verified: " + ", ".join(open_items)
    if not add:
        return " · ".join([head] + notes)
    return " · ".join([head] + notes + [MARK] + ["%s, %s" % (a, READ) for a in add])


def main():
    specs, over, dims = load("car_specs.json"), load("car_specs_overrides.json"), load("car_dimensions.json")
    by_id = {c["id"]: c for c in specs}
    assert MARK not in by_id[290]["source"], "already applied"
    text = open(DB, encoding="utf-8", newline="").read()

    for cid, fix in FIX.items():
        row, ov = by_id[cid], over[str(cid)]
        source = new_source(row["source"], fix)
        base = {}
        if "airbags" in fix:
            base["airbags"] = fix["airbags"][0]
        if "airbags_guess" in fix:
            base["airbags"] = fix["airbags_guess"]
        if "warranty" in fix:
            base["warrantyYears"], base["warrantyKm"] = fix["warranty"][:2]
        confirmed = {}
        for fields, _ in fix.get("spec", []):
            confirmed.update(fields)
        if "economy" in fix:
            confirmed["economy"] = fix["economy"][0]
            base["consumption"] = "%s %s" % (fix["economy"][0], row["economy_unit"])
        guess = fix.get("guess", {})
        for rec in (row, ov):
            rec.update(confirmed)
            rec.update(guess)
            rec["source"] = source
        row["estimated"] = [f for f in row["estimated"] if f not in confirmed]
        ov["estimated"] = sorted((set(ov["estimated"]) | set(guess)) - set(confirmed))
        if "length" in fix:
            dims["length_mm"][str(cid)] = fix["length"][0]
            dims["verified"][str(cid)] = "%s, %s" % (fix["length"][1], READ)

        start = text.index("{'id': %d," % cid)
        end = text.index("\n", start)
        line = text[start:end]
        for key, val in base.items():
            line, n = re.subn(r"('%s': )('[^']*'|\d+)" % key, lambda m: m.group(1) + repr(val), line)
            assert n == 1, (cid, key)
        text = text[:start] + line + text[end:]

    old = re.search(r"'302-bmw-m340i\.jpg', 'credit': '([^']*)'", text)
    text = text.replace(old.group(1), M340I_PHOTO)
    open(DB, "w", encoding="utf-8", newline="").write(text)
    save("car_specs.json", specs)
    save("car_specs_overrides.json", over)
    save("car_dimensions.json", dims)

    path = os.path.join(DATA, "car_specs_audit.csv")
    raw = open(path, encoding="utf-8", newline="").read()
    from app.database import CARS  # imported after the write, so it sees the new values
    cars = {c["id"]: c for c in CARS}
    rows = list(csv.reader(raw.lstrip("\ufeff").splitlines(True)))
    cols = rows[0]
    for r in rows[1:]:
        cid = int(r[0])
        if cid not in FIX:
            continue
        row = by_id[cid]
        flat = dict(row, **row["adas"])
        flat.update({k: cars[cid][k] for k in ("price", "bodyType", "fuelType", "seats", "airbags")})
        flat["n_estimated"] = len(row["estimated"])
        r[:] = ["" if flat.get(k) is None else str(flat[k]) for k in cols]
    with open(path, "w", encoding="utf-8", newline="") as f:
        if raw.startswith("\ufeff"):
            f.write("\ufeff")
        csv.writer(f, lineterminator="\r\n" if "\r\n" in raw else "\n").writerows(rows)
    print("updated %d cars" % len(FIX))


if __name__ == "__main__":
    main()
