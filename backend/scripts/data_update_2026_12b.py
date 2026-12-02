# -*- coding: utf-8 -*-
"""Brand coverage pass (2 Dec 2026): the 25 best-selling brands in Thailand (Jan-Oct 2026
registrations, car250.com/10-2569-th-11.html) checked against each brand's current model list
on checkraka.com; models on sale but missing from the app are added.

Commercial vans and trucks (Toyota Commuter/Hiace, Wuling Porta EV, Suzuki Carry, BYD T3) are left
out on purpose: the app recommends personal cars. Prices = cheapest trim shown, regular price.
Base specs that no source in this pass confirmed are listed as "Not yet verified".

Run once:  python3 scripts/data_update_2026_12b.py && python3 scripts/build_car_specs.py
"""
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from data_update_2026_11 import DB, OV, EST, car, slug  # noqa: E402

D = "2026-12-02"
CR = " (checkraka.com brand page, read 2 Dec 2026)"
S = {
    "isuzu": "checkraka.com/car/isuzu/d-max/: Spacecab 2.2 Ddi S M/T 668,000; Hi-Lander 4-Door 2.2 Ddi L M/T 885,000; D-MAX EV 4 Door 1,591,000 (MY2025-2026)" + CR,
    "jaecoo": "checkraka.com/car/jaecoo/6t-reev/: 6T REEV 2WD Max 879,900 (MY2026)" + CR,
    "omoda4": "car250.com/2569-2026-th-news-11-1.html (OMODA 4 EV Long Range Urban 599,900; 218 hp; 65.05 kWh; 570 km NEDC; Nov 2026)",
    "gacm8": "checkraka.com/car/aion/: GAC M8 PHEV Standard 2,499,000 (MY2025)" + CR,
    "ford": "pptvhd36.com/automotive/news/271914 (Ford Ranger Super Duty 3.0 V6 diesel 4-door 1,599,000; 27 Mar 2026)",
    "deepal": "checkraka.com/car/DEEPAL/: Hunter K50 REEV Plus AWD 1,099,000 (MY2025); EO7 Plus 1,649,000 (MY2024)" + CR,
    "chery": "checkraka.com/car/Chery/: V27 REEV SUV 999,900 (MY2026); Tiggo8 CSH PHEV 2WD ESTEEM 949,000 (MY2025)" + CR,
    "benz": "checkraka.com/car/mercedes-benz/: CLE 300 4MATIC Coupe AMG Dynamic Night Edition 3,990,000 (MY2026); S 580 e AMG Premium 7,580,000 (MY2024)" + CR,
    "xpeng": "checkraka.com/car/xpeng/: L03 Standard Range Plus 899,000 (MY2026)" + CR,
    "wuling": "checkraka.com/car/wuling/: Binguo EV Lite 349,000 (MY2025)" + CR + "; car250.com/2569-2026-th-news-11-1.html (Wuling Mini EV LITE 299,900, 4 seats, Nov 2026)",
    "hyundai": "checkraka.com/car/hyundai/: Palisade Exclusive 2WD 1,999,000" + CR,
    "honda": "checkraka.com/car/honda/: e:N2 1,429,000 (MY2026)" + CR + "; car250.com/2569-2026-th-news-11-1.html (Honda Avancier hybrid 1,889,000, Thai launch 1 Dec 2026)",
    "nissan": "car250.com/2569-2026-th-news-11-1.html (Nissan Elgrand e-POWER e-4ORCE Thai spec 2,989,000, Nov 2026)",
    "wey": "gwm.co.th/en/models/wey-g9 (Hi4 ULTRA 2,349,000; 442 PS; 7 seats; read 2 Dec 2026); carnewschina.com/2025/11/29 (Thai launch 2,349,000)",
    "shark": "car250.com/byd-shark-6-th-phev-2025-2.html (BYD SHARK 6 Thai price 1,699,000, fully imported; 430 hp; 5 seats; 6 airbags; warranty 6 yr/150,000 km; 24 Mar 2025); checkraka.com/car/byd/ lists Shark 6 DMO Standard 1,699,900 (MY2025)",
}

UPDATES = {}
DISCONTINUE = {}

NEW = [
    car("Isuzu D-Max Spacecab", "pickup", "diesel", 668000, "16 km/l", 4, 150, 2, ["business"], "wide", "japan", 3, 100000, "isuzu", "2.2 Ddi S M/T"),
    car("Isuzu D-Max Hi-Lander", "pickup", "diesel", 885000, "15 km/l", 5, 150, 7, ["business", "family"], "wide", "japan", 3, 100000, "isuzu", "4-Door 2.2 Ddi L M/T"),
    car("Isuzu D-Max EV", "pickup", "ev", 1591000, "4.0 km/kWh", 5, 190, 7, ["business", "adventure"], "wide", "japan", 3, 100000, "isuzu", "4-door, 4WD"),
    car("Jaecoo 6T REEV", "suv", "hybrid", 879900, "20 km/l", 5, 204, 6, ["adventure", "family"], "growing", "china", 8, 160000, "jaecoo", "range-extender EV, 190 km electric NEDC"),
    car("Omoda 4 EV", "suv", "ev", 599900, "6.5 km/kWh", 5, 218, 6, ["city", "firstCar"], "growing", "china", 8, 160000, "omoda4", "Long Range Urban"),
    car("BYD Shark 6", "pickup", "hybrid", 1699000, "20 km/l", 5, 430, 6, ["business", "adventure"], "growing", "china", 6, 150000, "shark", "plug-in hybrid 4WD"),
    car("GWM WEY G9", "mpv", "hybrid", 2349000, "16 km/l", 7, 442, 7, ["family", "business"], "medium", "china", 5, 150000, "wey", "Hi4 plug-in hybrid"),
    car("GAC M8 PHEV", "mpv", "hybrid", 2499000, "16 km/l", 7, 365, 7, ["family", "business"], "growing", "china", 8, 160000, "gacm8", "Standard"),
    car("Ford Ranger Super Duty", "pickup", "diesel", 1599000, "10 km/l", 5, 250, 9, ["business", "adventure"], "wide", "other", 3, 100000, "ford", "3.0 V6 diesel"),
    car("Deepal E07", "suv", "ev", 1649000, "5.5 km/kWh", 5, 272, 7, ["family", "adventure"], "growing", "china", 8, 160000, "deepal", "Plus; price from a MY2024 listing"),
    car("Deepal Hunter K50", "pickup", "hybrid", 1099000, "15 km/l", 5, 435, 6, ["adventure", "business"], "growing", "china", 8, 160000, "deepal", "REEV Plus AWD"),
    car("Chery V27", "suv", "hybrid", 999900, "18 km/l", 5, 340, 6, ["adventure", "family"], "growing", "china", 7, 150000, "chery", "range-extender EV"),
    car("Chery Tiggo 8 CSH", "suv", "hybrid", 949000, "20 km/l", 7, 326, 6, ["family"], "growing", "china", 7, 150000, "chery", "PHEV 2WD ESTEEM, 7 seats"),
    car("Mercedes-Benz CLE", "coupe", "petrol", 3990000, "12 km/l", 4, 258, 7, ["business"], "medium", "other", 5, 999999, "benz", "CLE 300 4MATIC Coupe"),
    car("Mercedes-Benz S-Class", "sedan", "hybrid", 7580000, "30 km/l", 5, 510, 10, ["business"], "medium", "other", 5, 999999, "benz", "S 580 e plug-in hybrid"),
    car("XPENG L03", "suv", "ev", 899000, "6.5 km/kWh", 5, 218, 7, ["family", "city"], "growing", "china", 7, 150000, "xpeng", "Standard Range Plus"),
    car("Wuling Binguo EV", "hatchback", "ev", 349000, "8.0 km/kWh", 4, 68, 2, ["city", "firstCar"], "growing", "china", 5, 100000, "wuling", "Lite"),
    car("Wuling Mini EV", "hatchback", "ev", 299900, "9.0 km/kWh", 4, 41, 2, ["city", "firstCar"], "growing", "china", 5, 100000, "wuling", "LITE, 4 seats"),
    car("Hyundai Palisade", "suv", "diesel", 1999000, "12 km/l", 7, 200, 6, ["family"], "growing", "korea", 5, 100000, "hyundai", "Exclusive 2WD"),
    car("Honda e:N2", "suv", "ev", 1429000, "6.3 km/kWh", 5, 204, 6, ["city", "family"], "wide", "japan", 5, 150000, "honda"),
    car("Honda Avancier", "suv", "hybrid", 1889000, "18 km/l", 5, 200, 6, ["family", "business"], "wide", "japan", 5, 150000, "honda", "new-generation hybrid, launched 1 Dec 2026"),
    car("Nissan Elgrand e-Power", "mpv", "hybrid", 2989000, "15 km/l", 7, 250, 6, ["family", "business"], "medium", "japan", 5, 150000, "nissan", "e-4ORCE"),
]

VERIFIED_NEW_FIELDS = {
    "Omoda 4 EV": ["horsepower"],
    "BYD Shark 6": ["horsepower", "airbags", "warranty"],
    "GWM WEY G9": ["horsepower"],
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
