# -*- coding: utf-8 -*-
"""Brand coverage pass 3 (2 Dec 2026): gaps found after pass 2 by checking each luxury brand's full
Thai price list (9carthai.com BMW page updated 30 Nov 2026, Mercedes-Benz page 28 Sep 2026) and the
pickup cab styles (Isuzu D-Max Cab4, Toyota Revo Smart Cab).

Left out on purpose: cars above 10 million baht (Lexus LX/LS, BMW M3/M4/M5/XM Label, AMG GT/SL,
Maybach, AMG G 63), commercial vans (Vito, Sprinter), AMG-only variants, and models whose Thai sale
in 2026 could not be confirmed (Ford Mustang, Suzuki Celerio, Mercedes A-Class/GLB/EQA/EQB/CLS,
BMW i4: none is on the current brand price lists). Prices = cheapest trim, regular price.

Run once:  python3 scripts/data_update_2026_12d.py && python3 scripts/build_car_specs.py
"""
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from data_update_2026_11 import DB, OV, EST, car, slug  # noqa: E402

D = "2026-12-02"
BM = " (9carthai.com/bmw-price/, updated 30 Nov 2026, read 2 Dec 2026)"
MB = " (9carthai.com/mercedes-benz-price/, updated 28 Sep 2026, read 2 Dec 2026)"
S = {
    "bmw": "BMW Thailand price list: iX2 xDrive30 M Sport 3,399,000; X4 xDrive20d M Sport 4,189,000; Z4 sDrive30i M Sport 4,249,000; X6 xDrive40i M Sport 5,959,000; X7 xDrive40d M Sport 6,659,000; 740d M Sport 6,739,000; i7 xDrive50 M Sport 6,999,000; M2 6,649,000; XM 50e 6,999,000" + BM,
    "benz": "Mercedes-Benz Thailand price list: GLC 350 e 4MATIC Coupe 3,990,000; G 580 with EQ Technology 9,600,000" + MB,
    "cab4": "headlightmag.com/official-price-isuzu-d-max-cab4-minorchange-2026/ (official price, 21 Oct 2025): D-Max Cab4 2.2 S 6MT 749,000 to Z 8AT 939,000; 2.2 Ddi 163 hp / 400 Nm; warranty 3 yr/100,000 km",
    "smartcab": "9carthai.com/new-toyota-revo-smart-cab-price/ (updated 29 Jul 2026): Revo Smart Cab Z Edition 2.4 Entry MT 669,000 to MID AT 790,000; 2.4 diesel 150 hp / 400 Nm",
}

UPDATES = {}
DISCONTINUE = {}

NEW = [
    car("BMW iX2", "suv", "ev", 3399000, "5.8 km/kWh", 5, 313, 8, ["city", "business"], "medium", "other", 5, 999999, "bmw", "xDrive30 M Sport"),
    car("BMW X4", "suv", "diesel", 4189000, "16 km/l", 5, 190, 8, ["business"], "medium", "other", 5, 999999, "bmw", "xDrive20d M Sport"),
    car("BMW Z4", "coupe", "petrol", 4249000, "13 km/l", 2, 258, 4, ["adventure"], "medium", "other", 5, 999999, "bmw", "sDrive30i M Sport roadster"),
    car("BMW X6", "suv", "petrol", 5959000, "11 km/l", 5, 381, 8, ["business"], "medium", "other", 5, 999999, "bmw", "xDrive40i M Sport"),
    car("BMW X7", "suv", "diesel", 6659000, "12 km/l", 7, 352, 8, ["family", "business"], "medium", "other", 5, 999999, "bmw", "xDrive40d M Sport"),
    car("BMW 7 Series", "sedan", "diesel", 6739000, "14 km/l", 5, 300, 8, ["business"], "medium", "other", 5, 999999, "bmw", "740d M Sport"),
    car("BMW i7", "sedan", "ev", 6999000, "4.5 km/kWh", 5, 455, 8, ["business"], "medium", "other", 5, 999999, "bmw", "xDrive50 M Sport"),
    car("BMW M2", "coupe", "petrol", 6649000, "10 km/l", 4, 480, 6, ["adventure"], "medium", "other", 5, 999999, "bmw"),
    car("BMW XM", "suv", "hybrid", 6999000, "25 km/l", 5, 476, 8, ["business"], "medium", "other", 5, 999999, "bmw", "50e plug-in hybrid"),
    car("Mercedes-Benz GLC Coupe", "suv", "hybrid", 3990000, "30 km/l", 5, 313, 8, ["business"], "medium", "other", 5, 999999, "benz", "GLC 350 e 4MATIC Coupe plug-in hybrid"),
    car("Mercedes-Benz G-Class", "suv", "ev", 9600000, "4.0 km/kWh", 5, 587, 9, ["adventure", "business"], "medium", "other", 5, 999999, "benz", "G 580 with EQ Technology (electric)"),
    car("Isuzu D-Max Cab4", "pickup", "diesel", 749000, "15 km/l", 5, 163, 2, ["business", "family"], "wide", "japan", 3, 100000, "cab4", "2.2 S 6MT, low-ride double cab"),
    car("Toyota Hilux Revo Smart Cab", "pickup", "diesel", 669000, "16 km/l", 4, 150, 3, ["business"], "wide", "japan", 3, 100000, "smartcab", "Z Edition 2.4 Entry MT"),
]

MANUAL = {"Isuzu D-Max Cab4", "Toyota Hilux Revo Smart Cab"}

VERIFIED_NEW_FIELDS = {
    "Isuzu D-Max Cab4": ["horsepower", "warranty"],
    "Toyota Hilux Revo Smart Cab": ["horsepower"],
}


def main():
    s = open(DB, encoding="utf-8", newline="").read()
    nl = "\r\n" if "\r\n" in s else "\n"
    o = json.load(open(OV, encoding="utf-8"))

    def line_of(i):
        m = re.search(r"    \{'id': %d, [^\r\n]*\}," % i, s)
        assert m, i
        return m.group(0)

    for i, (chg, src, note) in UPDATES.items():
        line = line_of(i)
        new = line
        for k, v in chg.items():
            new, n = re.subn(r"'%s': (\d+|'[^']*')" % k, lambda _m: "'%s': %s" % (k, v if isinstance(v, int) else repr(v)), new, count=1)
            assert n == 1, (i, k)
        s = s.replace(line, new)
        e = o.setdefault(str(i), {})
        e["price_thb_entry"] = chg["price"]
        txt = "Price %s%s: %s (checked 2 Dec 2026)" % (format(chg["price"], ","), (" — " + note) if note else "", S[src])
        e["source"] = txt + (" · Earlier: " + e["source"] if e.get("source") else "")
        e["collected_on"] = D

    m = re.search(r"DISCONTINUED = \{" + nl + r"(.*?)" + nl + r"\}", s, re.S)
    body = m.group(1)
    for i, why in DISCONTINUE.items():
        if "    %d:" % i not in body:
            body += nl + "    %d: %r," % (i, why)
            e = o.setdefault(str(i), {})
            e["discontinued"] = True
            e["source"] = why + " (checked 2 Dec 2026)" + (" · Earlier: " + e["source"] if e.get("source") else "")
            e["collected_on"] = D
    s = s[:m.start(1)] + body + s[m.end(1):]

    ids = [int(x) for x in re.findall(r"\{'id': (\d+),", s)]
    nid = max(ids) + 1
    existing = set(re.findall(r"'name': '([^']+)'", s))
    end = s.index(nl + "]" + nl)
    lines = []
    for c in NEW:
        if c["name"] in existing:
            continue
        src, note = c.pop("_src"), c.pop("_note")
        rec = {"id": nid}
        rec.update(c)
        if c["name"] in MANUAL:
            rec["transmission"] = "manual"
        rec["photo"] = {"file": "%d-%s.jpg" % (nid, slug(c["name"])), "credit": None}
        lines.append("    " + repr(rec) + ",")
        est = [f for f in EST if f not in VERIFIED_NEW_FIELDS.get(c["name"], [])]
        ov = {"price_thb_entry": c["price"], "collected_on": D,
              "source": "New model added 2 Dec 2026. Price %s%s: %s. Not yet verified: %s"
                        % (format(c["price"], ","), (" — " + note) if note else "", S[src], ", ".join(est))}
        if "consumption" in est:
            ov["estimated"] = ["economy"]
        o[str(nid)] = ov
        nid += 1
    s = s[:end] + nl + nl.join(lines) + s[end:]
    open(DB, "w", encoding="utf-8", newline="").write(s)
    json.dump(o, open(OV, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
    print("updated %d, discontinued %d, added %d" % (len(UPDATES), len(DISCONTINUE), len(lines)))


if __name__ == "__main__":
    main()
