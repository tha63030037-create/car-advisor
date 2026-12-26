# -*- coding: utf-8 -*-
"""Catalogue expansion (26 Dec 2026): models on sale in Thailand that the catalogue did not have.

Appends to database.py, car_specs.json, car_specs_overrides.json, car_dimensions.json and
car_specs_audit.csv IN PLACE. It never rewrites an existing car, so the hand edits in car_specs.json
survive (do not run build_car_specs.py afterwards).

Rule: a value counts as confirmed only when the cited page states it for the priced trim. Everything
else is filled by the same rule-based estimate as older cars and stays in "estimated" /
"Not yet verified", which the app shows as "ยังไม่ยืนยัน".

New cars start in PHOTO_PENDING (hidden) until a real photo is in frontend/public/cars.

Left out on purpose: Honda Super-ONE EV (30 cars only), Range Rover line (only 2022-23 prices found,
since raised), JY AIR (no 2026 price found), vans (Hiace, Commuter, PV5 Cargo, Farizon), cars above
10 million baht, and trims of cars we already have (Xforce HEV Max, MU-X Bi-turbo, RD6 Horizon).

Run once from backend/:  python3 scripts/data_update_2026_12e.py
"""
import csv
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import build_car_specs as rules  # noqa: E402  (only its estimate rules are used)

BACKEND = os.path.dirname(HERE)
DB = os.path.join(BACKEND, "app", "database.py")
DATA = os.path.join(BACKEND, "app", "data")
D, READ = "2026-12-26", "read 26 Dec 2026"
UNLIMITED = 999999

MB = "9carthai.com/mercedes-benz-price/ (updated 10 Dec 2026)"
BMW = "bmw.co.th/en/topics/price-list.html (official suggested retail price without BSI, valid to 31 Dec 2026)"
AUDI = ("emea-dam.audi.com/adobe/assets/urn:aaid:aem:2e39fcb4-a135-4a27-ac83-c26c4fbb4195/original/as/"
        "Audi-Pricelist.pdf (Audi Thailand price list, effective 16 Jun 2026)")
AUDI_W = (5, 150000, AUDI)
FULL = {"aeb": True, "lane_assist": True, "adaptive_cruise": True, "parking_sensors": True, "camera_360": True}


def adas(**kw):
    return dict(FULL, **kw)


# Each car: name, body, fuel, price + price source, seats, transmission, lifestyle, network, nationality,
# then `hp`, `airbags`, `warranty` as (value..., source) when confirmed or a bare estimate when not.
# `battery` = (kWh, range km, standard, source): consumption is calculated from it, as for older cars.
# `economy` = (km/l, source) or a bare estimate. `spec` = confirmed car_specs fields, `spec_src` = where.
# `partial` = fields whose value is stated only in part (kept in "estimated").
NEW = [
    dict(name="Leapmotor B03X", body="suv", fuel="ev", price=499000, trim="Life/Style 39.8 kWh, launch price (regular 549,000)",
         price_src="headlightmag.com/official-price-leapmotor-b03x/", life=["city", "firstCar"], net="growing", nat="china",
         hp=(177, "headlightmag.com/official-price-leapmotor-b03x/"), airbags=(7, "headlightmag.com/official-price-leapmotor-b03x/"),
         warranty=(8, 150000, "headlightmag.com/official-price-leapmotor-b03x/"),
         battery=(39.8, 340, "NEDC", "headlightmag.com/official-price-leapmotor-b03x/"), length=4270,
         spec=dict(drivetrain="2WD", cargo_l=407, isofix=True, roof_rails=True, rear_seat_fold_flat=True,
                   adas=adas(camera_360=False)),
         spec_src="9carthai.com/new-leapmotor-b03x-price/"),
    dict(name="Smart #1", body="suv", fuel="ev", price=1449000, trim="Premium",
         price_src="headlightmag.com/official-price-smart-hashtag-1/", life=["city", "business"], net="medium", nat="other",
         hp=(272, "car250.com/smart1-2026-111.html"), airbags=7,
         warranty=(4, 100000, "headlightmag.com/official-price-smart-hashtag-1/"),
         battery=(66, 440, "WLTP", "car250.com/smart1-2026-111.html"), length=4270,
         spec=dict(drivetrain="2WD", ground_clearance_mm=182, cargo_l=313, rear_ac_vents=True, roof_rails=True,
                   rear_seat_fold_flat=True, adas=dict(FULL)), partial=["adas"],
         spec_src="car250.com/smart1-2026-111.html"),
    dict(name="Smart #3", body="suv", fuel="ev", price=1549000, trim="Premium",
         price_src="autolifethailand.tv/official-price-smart-3-ev-bev-suv-coupe-thailand-thonburi-mercedes-benz/ (20 Oct 2026)",
         life=["city", "business"], net="medium", nat="other",
         hp=(272, "car250.com/smart-3-premium-sport-coupe-suv.html"), airbags=7, warranty=(4, 100000),
         battery=(66, 455, "WLTP", "car250.com/smart-3-premium-sport-coupe-suv.html"), length=4400,
         spec=dict(drivetrain="2WD", ground_clearance_mm=160, cargo_l=370, rear_ac_vents=True, isofix=True,
                   rear_seat_fold_flat=True, adas=dict(FULL)),
         spec_src="car250.com/smart-3-premium-sport-coupe-suv.html (12 parking sensors: price page)"),
    dict(name="Smart #5", body="suv", fuel="ev", price=1749000, trim="Premium",
         price_src="autolifethailand.tv/official-price-smart-5-ev-bev-suv-boxy-thailand-thonburi-mercedes-benz/",
         life=["family", "business"], net="medium", nat="other",
         hp=(363, "car250.com/smart-5-premium-suv.html"), airbags=7, warranty=(4, 100000),
         battery=(100, 590, "WLTP", "car250.com/smart-5-premium-suv.html"), length=4695,
         spec=dict(drivetrain="2WD", ground_clearance_mm=197, cargo_l=630, rear_ac_vents=True, isofix=True,
                   roof_rails=True, rear_seat_fold_flat=True, adas=dict(FULL)),
         spec_src="car250.com/smart-5-premium-suv.html (12 parking sensors: price page)"),
    dict(name="XPENG L05", body="suv", fuel="ev", price=1199000, trim="Long Range Plus",
         price_src="bangkokmotorhaus.com/news/new-cars/xpeng-l05-thailand-price-1199000/", life=["family", "city"],
         net="growing", nat="china", hp=(249, "headlightmag.com/official-price-xpeng-l05/"),
         airbags=(7, "headlightmag.com/official-price-xpeng-l05/"),
         warranty=(5, 120000, "bangkokmotorhaus.com/news/new-cars/xpeng-l05-thailand-price-1199000/"),
         battery=(71.1, 550, "NEDC", "headlightmag.com/official-price-xpeng-l05/"), length=4870,
         spec=dict(drivetrain="2WD", ground_clearance_mm=148, cargo_l=702, rear_ac_vents=True, isofix=True,
                   rear_seat_fold_flat=True, adas=dict(FULL)), partial=["adas"],
         spec_src="headlightmag.com/official-price-xpeng-l05/ (boot 702 L: price page)"),
    dict(name="Mitsubishi Pajero Sport Prime", body="ppv", fuel="diesel", price=1199000, trim="2.4 6AT 2WD",
         price_src="headlightmag.com/official-price-mitsubishi-pajero-sport-prime-my2026/ (25 Nov 2026)", seats=7,
         life=["family", "adventure"], net="wide", nat="japan",
         hp=(184, "headlightmag.com/official-price-mitsubishi-pajero-sport-prime-my2026/"),
         airbags=(7, "headlightmag.com/official-price-mitsubishi-pajero-sport-prime-my2026/"),
         warranty=(5, 100000, "headlightmag.com/official-price-mitsubishi-pajero-sport-prime-my2026/"),
         economy=(15.2, "mitsubishi-motors.co.th/en/cars/pajero-sport/models/prime"),
         spec=dict(drivetrain="2WD", rear_ac_vents=True, isofix=True, roof_rails=True, rear_seat_fold_flat=True,
                   adas=adas(lane_assist=False)), partial=["adas"],
         spec_src="headlightmag.com/official-price-mitsubishi-pajero-sport-prime-my2026/"),
    dict(name="Hongqi EHS4", body="suv", fuel="ev", price=899000, trim="price given at Motor Expo 2026",
         price_src="pptvhd36.com/automotive/news/288133", life=["family", "city"], net="growing", nat="china",
         hp=(214, "autolifethailand.tv/official-price-hongqi-ehs4-suv-thailand/"),
         airbags=(7, "pptvhd36.com/automotive/news/288133"), warranty=(5, 150000, "pptvhd36.com/automotive/news/288133"),
         battery=(68.7, 570, "NEDC", "pptvhd36.com/automotive/news/288133"), length=4540,
         spec=dict(drivetrain="2WD", ground_clearance_mm=170, cargo_l=460, rear_ac_vents=True, isofix=True,
                   rear_seat_fold_flat=True, adas=dict(FULL)), partial=["adas"],
         spec_src="autolifethailand.tv/official-price-hongqi-ehs4-suv-thailand/"),
    dict(name="Voyah Dream", body="mpv", fuel="ev", price=2590000, trim="BEV Prime AWD", seats=7,
         price_src="autolifethailand.tv/official-price-voyah-dream-mpv-ev-2026/", life=["family", "business"],
         net="growing", nat="china", hp=(637, "autolifethailand.tv/official-price-voyah-dream-mpv-ev-2026/"), airbags=9,
         warranty=(6, 200000), battery=(98.1, 540, "NEDC", "car250.com/voyah-dream-bev.html"), length=5325,
         spec=dict(drivetrain="AWD", ground_clearance_mm=133, isofix=True, adas=dict(FULL)), partial=["adas"],
         spec_src="car250.com/voyah-dream-bev.html"),
    dict(name="GWM Tank 500 Diesel", body="ppv", fuel="diesel", price=1399000, trim="2.4T PRO 2WD", seats=7,
         price_src="car250.com/new-tank-500-3-0t-diesel-2026-08.html (21 Aug 2026)", life=["family", "adventure"],
         net="growing", nat="china", hp=(184, "car250.com/gwm-tank-500-09.html"), airbags=6,
         warranty=(5, 150000, "car250.com/gwm-tank-500-09.html"), economy=13.0, length=4886,
         spec=dict(drivetrain="2WD", cargo_l=795, rear_ac_vents=True, roof_rails=True, adas=dict(FULL)),
         partial=["adas"], spec_src="car250.com/gwm-tank-500-09.html"),
    dict(name="GWM Haval H6 PHEV", body="suv", fuel="hybrid", price=1049000, trim="PHEV PRO, plug-in hybrid, regular price",
         price_src="9carthai.com/haval-price/ (15 Jun 2026)", life=["family", "city"], net="growing", nat="china",
         hp=(326, "car250.com/new-haval-h6-2025-th-111.html"), airbags=(6, "car250.com/new-haval-h6-2025-th-111.html"),
         warranty=(5, 150000, "car250.com/new-haval-h6-2025-th-111.html"),
         battery=(27.54, 150, "NEDC", "car250.com/new-haval-h6-2025-th-111.html"), length=4703,
         spec=dict(ground_clearance_mm=170, adas=dict(FULL)), partial=["adas"],
         spec_src="car250.com/new-haval-h6-2025-th-111.html"),
    dict(name="Kia Carnival HEV", body="mpv", fuel="hybrid", price=2499000, trim="Premium 7-seat, regular price", seats=7,
         price_src="headlightmag.com/special-price-kia-carnival-hev-october-2026/", life=["family", "business"],
         net="medium", nat="korea", hp=(245, "car250.com/kia-carnival-hev-hybrid-th.html"),
         airbags=(8, "headlightmag.com/special-price-kia-carnival-hev-october-2026/"),
         warranty=(7, 150000, "headlightmag.com/special-price-kia-carnival-hev-october-2026/"),
         economy=(15.9, "car250.com/kia-carnival-hev-hybrid-th.html"), length=5155,
         spec=dict(ground_clearance_mm=172, rear_ac_vents=True, isofix=True, roof_rails=True, rear_seat_fold_flat=True,
                   adas=dict(FULL)), spec_src="car250.com/kia-carnival-hev-hybrid-th.html"),
    dict(name="Lotus Emeya", body="sedan", fuel="ev", price=4890000, trim="600", net="medium", nat="other",
         price_src="autolifethailand.tv/official-price-lotus-emeya-my26-ev-bev/", life=["business", "adventure"],
         hp=(603, "headlightmag.com/?p=310635"), airbags=8,
         warranty=(5, 160000, "autolifethailand.tv/official-price-lotus-emeya-my26-ev-bev/"),
         battery=(102, 610, "WLTP", "autolifethailand.tv/official-price-lotus-emeya-my26-ev-bev/"), length=5139,
         spec=dict(drivetrain="AWD", ground_clearance_mm=141, cargo_l=509),
         spec_src="headlightmag.com/?p=310635"),
    dict(name="Lotus Eletre", body="suv", fuel="ev", price=5290000, trim="600", net="medium", nat="other",
         price_src="autolifethailand.tv/official-price-lotus-eletre-my26-ev-bev/", life=["family", "business"],
         hp=(603, "autoinfo.co.th/online/568841"), airbags=8,
         warranty=(5, 160000, "autolifethailand.tv/official-price-lotus-eletre-my26-ev-bev/"),
         battery=(102, 600, "WLTP", "autolifethailand.tv/official-price-lotus-eletre-my26-ev-bev/"), length=5103,
         spec=dict(drivetrain="AWD", cargo_l=610, rear_seat_fold_flat=True),
         spec_src="autolifethailand.tv/official-price-lotus-eletre-my26-ev-bev/"),
    dict(name="Porsche Cayenne E-Hybrid", body="suv", fuel="hybrid", price=7590000, trim="plug-in hybrid",
         price_src="porsche.com/pap/_thailand_/models/cayenne/cayenne-models/cayenne-e-hybrid (official)",
         life=["business", "family"], net="medium", nat="other", length=4930,
         hp=(470, "porsche.com/pap/_thailand_/models/cayenne/cayenne-models/cayenne-e-hybrid"), airbags=8,
         warranty=(2, UNLIMITED), economy=3.3, economy_unit="km/kWh",
         spec=dict(cargo_l=545, rear_seat_fold_flat=True),
         spec_src="porsche.com/pap/_thailand_/models/cayenne/cayenne-models/cayenne-e-hybrid"),
    dict(name="Porsche Panamera 4 E-Hybrid", body="sedan", fuel="hybrid", price=8790000, trim="plug-in hybrid", seats=4,
         price_src="porsche.com/pap/_thailand_/models/panamera/panamera-models/panamera-4-e-hybrid/ (official)",
         life=["business", "adventure"], net="medium", nat="other", length=5052,
         hp=(470, "porsche.com/pap/_thailand_/models/panamera/panamera-models/panamera-4-e-hybrid/"), airbags=8,
         warranty=(2, UNLIMITED), economy=3.7, economy_unit="km/kWh", spec=dict(cargo_l=430),
         spec_src="porsche.com/pap/_thailand_/models/panamera/panamera-models/panamera-4-e-hybrid/"),
    dict(name="Mercedes-Benz GLC 300 Electric", body="suv", fuel="ev", price=3490000, trim="4MATIC, built in Thailand",
         price_src=MB, life=["family", "business"], net="medium", nat="other",
         hp=(421, "headlightmag.com/official-price-mercedes-benz-glc-electric/"), airbags=8,
         warranty=(3, UNLIMITED, "autolifethailand.tv/official-price-mercedes-benz-glc-ev-suv-thailand/"),
         battery=(85, 616, "WLTP", "headlightmag.com/official-price-mercedes-benz-glc-electric/"), length=4845,
         spec=dict(drivetrain="AWD", cargo_l=570, rear_ac_vents=True, rear_seat_fold_flat=True, adas=dict(FULL)),
         partial=["adas"], spec_src="autolifethailand.tv/official-price-mercedes-benz-glc-ev-suv-thailand/"),
    dict(name="Mercedes-Benz C 350 e", body="sedan", fuel="hybrid", price=2890000, trim="plug-in hybrid, regular price",
         price_src=MB, life=["business", "city"], net="medium", nat="other",
         hp=(313, "autolifethailand.tv/official-discount-price-mercedes-benz-c-350-e-plug-in-hybrid-motor-expo-2026/"),
         airbags=(9, "autolifethailand.tv/official-discount-price-mercedes-benz-c-350-e-plug-in-hybrid-motor-expo-2026/"),
         warranty=(3, UNLIMITED), length=4793,
         battery=(25.4, 100, "WLTP", "autolifethailand.tv/official-discount-price-mercedes-benz-c-350-e-plug-in-hybrid-motor-expo-2026/"),
         spec=dict(drivetrain="2WD", cargo_l=315, adas=adas(camera_360=False)), partial=["adas"],
         spec_src="autolifethailand.tv/official-discount-price-mercedes-benz-c-350-e-plug-in-hybrid-motor-expo-2026/"),
    dict(name="Mercedes-Benz E 350 e", body="sedan", fuel="hybrid", price=3650000, trim="Exclusive, plug-in hybrid",
         price_src=MB, life=["business", "family"], net="medium", nat="other",
         hp=(313, "headlightmag.com/2024-03-26-official-price-mercedes-benz-e-class-214/"),
         airbags=(9, "headlightmag.com/2024-03-26-official-price-mercedes-benz-e-class-214/"),
         warranty=(3, UNLIMITED, "headlightmag.com/2024-03-26-official-price-mercedes-benz-e-class-214/"), length=4950,
         battery=(25.4, 115, "WLTP", "autolifethailand.tv/official-price-mercedes-benz-e350e-exclusive/"),
         spec=dict(drivetrain="2WD", cargo_l=370, adas=dict(FULL)),
         spec_src="headlightmag.com/2024-03-26-official-price-mercedes-benz-e-class-214/"),
    dict(name="Mercedes-Benz GLC 350 e", body="suv", fuel="hybrid", price=3690000, trim="4MATIC, plug-in hybrid",
         price_src=MB, life=["family", "business"], net="medium", nat="other",
         hp=(313, "autolifethailand.tv/official-price-mercedes-benz-glc-350-e-4matic-x254/"),
         airbags=(9, "autolifethailand.tv/official-price-mercedes-benz-glc-350-e-4matic-x254/"),
         warranty=(3, UNLIMITED), length=4716,
         battery=(31.2, 120, "WLTP", "autolifethailand.tv/official-price-mercedes-benz-glc-350-e-4matic-x254/"),
         spec=dict(drivetrain="AWD", ground_clearance_mm=145, cargo_l=470, rear_seat_fold_flat=True, adas=dict(FULL)),
         partial=["adas"], spec_src="autolifethailand.tv/official-price-mercedes-benz-glc-350-e-4matic-x254/"),
    dict(name="BMW 330e", body="sedan", fuel="hybrid", price=2879000, trim="M Sport, plug-in hybrid", price_src=BMW,
         life=["business", "city"], net="medium", nat="other", airbags=6, warranty=(3, UNLIMITED, BMW),
         hp=(292, "bmw.co.th/content/dam/bmw/marketTH/common/Brochure/2025/3-20250625-01_EN.pdf.asset.1763550156076.pdf"),
         economy=4.5, economy_unit="km/kWh", length=4713,
         spec=dict(drivetrain="2WD", cargo_l=375, isofix=True),
         spec_src="bmw.co.th/content/dam/bmw/marketTH/common/Brochure/2025/3-20250625-01_EN.pdf.asset.1763550156076.pdf"),
    dict(name="BMW M340i", body="sedan", fuel="petrol", price=3879000, trim="xDrive", price_src=BMW,
         life=["adventure", "business"], net="medium", nat="other", airbags=6, warranty=(3, UNLIMITED, BMW),
         hp=(387, "bmw.co.th/content/dam/bmw/marketTH/common/Brochure/2025/3-20250625-01_EN.pdf.asset.1763550156076.pdf"),
         economy=(13.3, "bmw.co.th/content/dam/bmw/marketTH/common/Brochure/2025/3-20250625-01_EN.pdf.asset.1763550156076.pdf"),
         length=4714, spec=dict(drivetrain="AWD", cargo_l=480, isofix=True),
         spec_src="bmw.co.th/content/dam/bmw/marketTH/common/Brochure/2025/3-20250625-01_EN.pdf.asset.1763550156076.pdf"),
    dict(name="BMW 520d", body="sedan", fuel="diesel", price=3609000, trim="M Sport", price_src=BMW,
         life=["business", "family"], net="medium", nat="other", warranty=(3, UNLIMITED, BMW),
         hp=(197, "headlightmag.com/2024-02-27-official-price-bmw-520d-m-sport-g60/"),
         airbags=(7, "headlightmag.com/2024-02-27-official-price-bmw-520d-m-sport-g60/"), economy=18.0, length=5060,
         spec=dict(drivetrain="2WD", cargo_l=520), spec_src="headlightmag.com/2024-02-27-official-price-bmw-520d-m-sport-g60/"),
    dict(name="BMW 430i Convertible", body="coupe", fuel="petrol", price=4379000, trim="M Sport", price_src=BMW, seats=4,
         life=["adventure"], net="medium", nat="other", airbags=6, warranty=(3, UNLIMITED, BMW),
         hp=(258, "bmw.co.th/content/dam/bmw/marketTH/common/Brochure/2024/4-20241113-02_EN.pdf.asset.1739511118774.pdf"),
         economy=(16.1, "bmw.co.th/content/dam/bmw/marketTH/common/Brochure/2024/4-20241113-02_EN.pdf.asset.1739511118774.pdf"),
         length=4768, spec=dict(cargo_l=300),
         spec_src="bmw.co.th/content/dam/bmw/marketTH/common/Brochure/2024/4-20241113-02_EN.pdf.asset.1739511118774.pdf"),
    dict(name="BMW X5 xDrive50e", body="suv", fuel="hybrid", price=4809000, trim="M Sport, plug-in hybrid (G05)", price_src=BMW,
         life=["family", "business"], net="medium", nat="other", airbags=6, warranty=(3, UNLIMITED, BMW),
         hp=(489, "headlightmag.com/?p=232581"), economy=3.3, economy_unit="km/kWh", length=4935,
         spec=dict(drivetrain="AWD", cargo_l=500, rear_seat_fold_flat=True, adas=dict(FULL)), partial=["adas"],
         spec_src="headlightmag.com/?p=232581"),
    dict(name="Audi S6 Sportback e-tron", body="sedan", fuel="ev", price=6099000, trim="quattro", price_src=AUDI,
         life=["business", "adventure"], net="medium", nat="other", hp=(551, AUDI), warranty=AUDI_W, length=4928,
         airbags=(7, "autolifethailand.tv/official-price-audi-s6-sportback-e-tron-ev-bev-thailand"),
         battery=(100, 675, "WLTP", "autolifethailand.tv/official-price-audi-s6-sportback-e-tron-ev-bev-thailand"),
         spec=dict(drivetrain="AWD", cargo_l=502, isofix=True, rear_seat_fold_flat=True, adas=dict(FULL)), partial=["adas"],
         spec_src="autolifethailand.tv/official-price-audi-s6-sportback-e-tron-ev-bev-thailand"),
    dict(name="Audi Q3 Sportback", body="suv", fuel="petrol", price=2599000, trim="S line Tech Plus", price_src=AUDI,
         life=["city", "business"], net="medium", nat="other", hp=(150, AUDI), warranty=AUDI_W, airbags=7,
         economy=(18.2, "checkraka.com/car/audi/Q3/1461761/"), length=None,
         spec=dict(isofix=True, roof_rails=True, adas=adas(adaptive_cruise=False, camera_360=False)), partial=["adas"],
         spec_src="checkraka.com/car/audi/Q3/1461761/"),
    dict(name="Audi A7 Sportback", body="sedan", fuel="hybrid", price=4999000, trim="55 TFSI e quattro S line, plug-in hybrid",
         price_src=AUDI, life=["business"], net="medium", nat="other", hp=(367, AUDI), warranty=AUDI_W, airbags=6, length=None,
         battery=(17.9, 69, "WLTP", "emea-dam.audi.com/adobe/assets/urn:aaid:aem:b385e9c4-e3fc-447a-9cad-c29be2d52e23/original/as/A7-Sportback.pdf"),
         spec=dict(drivetrain="AWD", cargo_l=380, isofix=True),
         spec_src="emea-dam.audi.com/adobe/assets/urn:aaid:aem:b385e9c4-e3fc-447a-9cad-c29be2d52e23/original/as/A7-Sportback.pdf"),
    dict(name="Audi A6", body="sedan", fuel="petrol", price=3799000, trim="40 TFSI S line", price_src=AUDI,
         life=["business", "family"], net="medium", nat="other", hp=(190, AUDI), warranty=AUDI_W, airbags=6, economy=15.0,
         length=4939, spec=dict(drivetrain="2WD", cargo_l=530),
         spec_src="zigwheels.co.th/en/new-cars/audi/a6-sedan/40-tfsi-s-line"),
    dict(name="Audi RS 5 Sportback", body="sedan", fuel="hybrid", price=6799000, trim="quattro, plug-in hybrid", price_src=AUDI,
         life=["adventure", "business"], net="medium", nat="other", hp=(639, AUDI), warranty=AUDI_W, airbags=6, length=4896,
         battery=(25.9, 87, "WLTP", "headlightmag.com/official-price-audi-and-rs-5-sportback-rs-5-avant/"),
         spec=dict(drivetrain="AWD", cargo_l=331, rear_seat_fold_flat=True, adas=dict(FULL)), partial=["adas"],
         spec_src="headlightmag.com/official-price-audi-and-rs-5-sportback-rs-5-avant/"),
    dict(name="Lexus ES 350h", body="sedan", fuel="hybrid", price=3890000, trim="Grand Luxury",
         price_src="autolifethailand.tv/official-price-lexus-es350e-bev-es350h-hybrid-thailand/",
         life=["business", "family"], net="medium", nat="japan",
         hp=(247, "autolifethailand.tv/official-price-lexus-es350e-bev-es350h-hybrid-thailand/"),
         airbags=(8, "autolifethailand.tv/official-price-lexus-es350e-bev-es350h-hybrid-thailand/"),
         warranty=(5, UNLIMITED, "autolifethailand.tv/official-price-lexus-es350e-bev-es350h-hybrid-thailand/"),
         economy=(22.7, "autolifethailand.tv/official-price-lexus-es350e-bev-es350h-hybrid-thailand/ (22.72 km/l)"), length=5140,
         spec=dict(drivetrain="2WD", ground_clearance_mm=138, cargo_l=493, isofix=True, adas=dict(FULL)), partial=["adas"],
         spec_src="autolifethailand.tv/official-price-lexus-es350e-bev-es350h-hybrid-thailand/"),
    dict(name="Mitsubishi Triton Mega Cab", body="pickup", fuel="diesel", price=649000, trim="STREET 2.4 6MT, low-ride", seats=4,
         price_src="headlightmag.com/official-price-mitsubishi-triton-street-my2026/", gear="manual", life=["business"],
         net="wide", nat="japan", hp=(150, "headlightmag.com/official-price-mitsubishi-triton-street-my2026/"), airbags=3,
         warranty=(5, 100000, "headlightmag.com/official-price-mitsubishi-triton-street-my2026/"), economy=16.0,
         spec=dict(drivetrain="2WD", isofix=True, adas=dict(aeb=True, lane_assist=False, adaptive_cruise=False,
                                                           parking_sensors=False, camera_360=False)), partial=["adas"],
         spec_src="headlightmag.com/official-price-mitsubishi-triton-street-my2026/"),
    dict(name="Nissan Navara King Cab", body="pickup", fuel="diesel", price=667000, trim="SL 6MT", seats=4, gear="manual",
         price_src="9carthai.com/new-nissan-navara-king-cab-price (2 Jun 2026)", life=["business"], net="wide", nat="japan",
         hp=(160, "9carthai.com/new-nissan-navara-king-cab-price"), airbags=(2, "9carthai.com/new-nissan-navara-king-cab-price"),
         warranty=(5, 100000), economy=14.0, length=5220, spec=dict(ground_clearance_mm=205),
         spec_src="9carthai.com/new-nissan-navara-king-cab-price"),
    dict(name="Nissan Navara Single Cab", body="pickup", fuel="diesel", price=606000, trim="SL 6MT 2WD", seats=2, gear="manual",
         price_src="9carthai.com/new-nissan-navara-single-cab-price/ (2 Jun 2026)", life=["business"], net="wide", nat="japan",
         hp=(160, "en.nissan.co.th/vehicles/new-vehicles/navara-single-cab/specifications.html"),
         airbags=(2, "en.nissan.co.th/vehicles/new-vehicles/navara-single-cab/specifications.html"), warranty=(5, 100000),
         economy=(13.9, "en.nissan.co.th/vehicles/new-vehicles/navara-single-cab/specifications.html"), length=5235,
         spec=dict(drivetrain="2WD", ground_clearance_mm=205, doors=2),
         spec_src="en.nissan.co.th/vehicles/new-vehicles/navara-single-cab/specifications.html"),
    dict(name="Ford Ranger Open Cab", body="pickup", fuel="diesel", price=779000, trim="XL+ 2.0L Turbo HR 10AT", seats=4,
         price_src="checkraka.com/car/ford/Ranger/1461846/ (MY2026)", life=["business"], net="wide", nat="other",
         hp=(170, "checkraka.com/car/ford/Ranger/1461846/"), airbags=(2, "9carthai.com/new-ford-ranger-open-cab-price"),
         warranty=(5, 150000), economy=14.0, length=None, spec=dict(doors=2),
         spec_src="checkraka.com/car/ford/Ranger/1461846/"),
]

EXTRA_GROUPS = {"Lotus": "euro", "Smart": "euro"}


def fmt(n):
    return format(n, ",")


def slug(name):
    return re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")


def build(cid, c):
    """(base record, car_specs row, overrides entry) for one new car."""
    unverified, notes = [], []
    price_url = c["price_src"]
    notes.append("Price %s — %s: %s, %s" % (fmt(c["price"]), c["trim"], price_url, READ))

    def pick(key, label, show=str):
        v = c[key]
        if isinstance(v, tuple):
            notes.append("%s %s: %s, %s" % (label, show(v[0]), v[1], READ))
            return v[0]
        unverified.append(label.lower())
        return v

    hp = pick("hp", "Horsepower")
    airbags = pick("airbags", "Airbags")
    w = c["warranty"]
    if len(w) == 3:
        notes.append("Warranty %d yr / %s km: %s, %s" % (w[0], "unlimited" if w[1] == UNLIMITED else fmt(w[1]), w[2], READ))
    else:
        unverified.append("warranty")

    electric = c["fuel"] == "ev" or "battery" in c or c.get("economy_unit") == "km/kWh"
    unit = "km/kWh" if electric else "km/l"
    est_economy = False
    if "battery" in c:
        kwh, rng, std, src = c["battery"]
        economy = round(rng / float(kwh), 2)
        notes.append("%s %d km %s: %s, %s" % ("EV range" if c["fuel"] == "ev" else "Electric range", rng, std, src, READ))
        notes.append("Consumption calculated %.1f kWh/100km = battery %s kWh / official range %d km %s "
                     "(not a published consumption figure): https://%s, %s" % (kwh * 100.0 / rng, kwh, rng, std, src, READ))
    elif isinstance(c["economy"], tuple):
        economy = c["economy"][0]
        notes.append("Consumption %s km/l: %s, %s" % (economy, c["economy"][1], READ))
    else:
        economy, est_economy = c["economy"], True
        unverified.append("consumption")
    notes.append("Specs %s: %s, %s" % (", ".join(sorted(k for k in c["spec"] if k not in c.get("partial", []))),
                                       c["spec_src"], READ))
    if c.get("length"):
        notes.append("Length %s mm: %s, %s" % (fmt(c["length"]), c["spec_src"], READ))
    source = "New model added 26 Dec 2026"
    if unverified:
        source += ". Not yet verified: " + ", ".join(unverified)
    source = " · ".join([source] + notes)

    base = {"id": cid, "name": c["name"], "bodyType": c["body"], "fuelType": c["fuel"], "price": c["price"],
            "consumption": "%s %s" % (economy, unit), "seats": c.get("seats", 5), "lifestyle": c["life"],
            "serviceNetwork": c["net"], "nationality": c["nat"], "transmission": c.get("gear", "auto"),
            "horsepower": hp, "warrantyYears": w[0], "warrantyKm": w[1], "airbags": airbags,
            "photo": {"file": "%d-%s.jpg" % (cid, slug(c["name"])), "credit": None}}

    row, est = rules.derive(base)
    row["brand_group"] = EXTRA_GROUPS.get(row["brand"], row["brand_group"])
    row.update({"economy": economy, "economy_unit": unit})
    row.update(c["spec"])
    confirmed = set(c["spec"]) - set(c.get("partial", []))
    est = [f for f in est if f not in confirmed] + (["economy"] if est_economy else [])
    if c["fuel"] == "ev":
        row["ev_range_km"] = c["battery"][1]
    row["photo_is_ai_generated"] = False
    row.update({"source": source, "collected_on": D, "price_thb_entry": c["price"], "estimated": sorted(est)})

    ov = {"price_thb_entry": c["price"], "collected_on": D, "source": source}
    ov.update({k: row[k] for k in c["spec"]})
    ov.update({k: row[k] for k in ("economy", "economy_unit", "ev_range_km") if k in row})
    ov["estimated"] = sorted(set(c.get("partial", [])) | ({"economy"} if est_economy else set()))
    return base, row, ov


def load(name):
    with open(os.path.join(DATA, name), encoding="utf-8") as f:
        return json.load(f)


def save(name, data, tail="\n"):
    with open(os.path.join(DATA, name), "w", encoding="utf-8", newline="") as f:
        f.write(json.dumps(data, ensure_ascii=False, indent=2) + tail)


def main():
    text = open(DB, encoding="utf-8", newline="").read()
    have = set(re.findall(r"'name': '([^']+)'", text))
    clash = [c["name"] for c in NEW if c["name"] in have]
    assert not clash, "already in the catalogue: %s" % clash
    first = max(int(x) for x in re.findall(r"\{'id': (\d+),", text)) + 1
    built = [build(first + n, c) for n, c in enumerate(NEW)]

    end = text.index("\n]\n")
    text = text[:end] + "".join("\n    %r," % b for b, _, _ in built) + text[end:]
    ids = "{%s}" % ", ".join(str(b["id"]) for b, _, _ in built)
    assert "PHOTO_PENDING = set()" in text
    text = text.replace("PHOTO_PENDING = set()", "PHOTO_PENDING = " + ids)
    open(DB, "w", encoding="utf-8", newline="").write(text)

    specs, over, dims = load("car_specs.json"), load("car_specs_overrides.json"), load("car_dimensions.json")
    for (base, row, ov), c in zip(built, NEW):
        specs.append(row)
        over[str(base["id"])] = ov
        if c.get("length"):
            dims["length_mm"][str(base["id"])] = c["length"]
            dims["verified"][str(base["id"])] = "%s, %s" % (c["spec_src"], READ)
    save("car_specs.json", specs)
    save("car_specs_overrides.json", over)
    save("car_dimensions.json", dims)

    path = os.path.join(DATA, "car_specs_audit.csv")
    with open(path, encoding="utf-8-sig", newline="") as f:
        cols = next(csv.reader(f))
    with open(path, "a", encoding="utf-8", newline="") as f:
        out = csv.writer(f)
        for base, row, _ in built:
            flat = dict(row, **row["adas"])
            flat.update({k: base[k] for k in ("price", "bodyType", "fuelType", "seats", "airbags")})
            flat["n_estimated"] = len(row["estimated"])
            out.writerow([flat.get(k) for k in cols])
    print("added %d cars, ids %d-%d (hidden until photos are in)" % (len(built), first, first + len(built) - 1))


if __name__ == "__main__":
    main()
