# -*- coding: utf-8 -*-
"""Data refresh (2 Dec 2026): every car re-checked against current Thai price lists,
discontinued models removed, models sold in Thailand but missing from the app added
(chosen from Jan-Oct 2026 registrations, car250.com/10-2569-th-11.html).

Prices = cheapest trim, regular price (promos noted, not used). Base specs of new cars
that no source in this pass confirmed are listed as "Not yet verified".

Run once:  python3 scripts/data_update_2026_12.py && python3 scripts/build_car_specs.py
"""
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from data_update_2026_11 import DB, OV, EST, car, slug  # noqa: E402

D = "2026-12-02"

S = {
    "toyota": "car250.com/?p=446253 (Toyota all-model list, updated 29 Aug 2026)",
    "honda_stepwgn": "car250.com/honda-step-wgn-ehev-spada-th-2026.html (Step WGN e:HEV SPADA on sale in Thailand 1,780,000, 6 Feb 2026)",
    "hyundai": "9carthai.com/hyundai-price/ (updated 16 Sep 2026)",
    "tesla": "9carthai.com/tesla-price/ (updated 30 Mar 2026)",
    "mg": "car250.com/price/new-mg (MG IM6 1,340,000-1,740,000, 23 Apr 2026); car250.com/mg-price-2026-01.html (MG5 1.5L 579,900)",
    "volvo": "car250.com/price/ราคา-volvo (XC60 MY2025 3,590,000, 28 Nov 2025; ES90 2,990,000, 22 Oct 2025)",
    "isuzu": "9carthai.com/isuzu-price/ (5 Nov 2026; V-Cross 4-door from 2.2 Bi-Turbo (Z) AT 1,064,000 — 940,000 is the 2-door)",
    "mitsu": "9carthai.com/mitsubishi-price/ (19 Oct 2026)",
    "pajero": "9carthai.com/mitsubishi-price/ (19 Oct 2026) and car250.com/price/new-mitsubishi (all-new Pajero 1.49-1.99 million, diesel 204 hp, 19 Oct 2026); Pajero Sport is no longer on the list",
    "nissan": "9carthai.com/nissan-price/ (updated 1 Jun 2026)",
    "suzuki": "9carthai.com/suzuki-price/ (updated 7 Jul 2026)",
    "mazda": "9carthai.com/mazda-price/ (7 Oct 2026; MX-5 is listed as RF only, 2,820,000-3,069,000)",
    "changan": "car250.com/price (NEVO Q05 589,900-649,900 after a Motor Expo cut of 60,000 on 1 Dec 2026 — regular 649,900)",
    "avatr": "car250.com/price/ราคา-avatr (AVATR 07 EV 1,659,000-1,859,000, Mar 2026)",
    "wuling": "car250.com/new-wuling-starlight-darion-mpv-2026-01.html (Starlight Darion EV new price 839,000-899,000 after a 40,000 increase)",
    "leap": "autolifethailand.tv/official-price-leapmotor-b10-ev-bev-jan-2026 (LeapMotor B10 official 698,000-798,000, unchanged for 2026); paultan.org/2025/10/13 (218 PS RWD)",
    "lepas": "zigwheels.co.th/new-cars/lepas/l6/specifications (Comfort SRP 769,900, 215 hp); paultan.org/2026/07/27/2026-lepas-l6-ev-launched-in-thailand (7 airbags)",
    "aiones": "9carthai.com/new-aion-es-price/ (AION ES 846,000; dual front airbags; 13.6 kWh/100 km; 19 Feb 2026)",
    "jaecoo7": "autospinn.com/2025/05/jaecoo-7-thailand-official-price-and-spec-142914 (JAECOO 7 SHS Dynamic 899,000, Max 999,000; system 347 hp)",
    "jaecoo6": "car250.com/jaecoo-6-ev-2026-th.html (J6 EV Long Range 2WD PRO 899,000, promo 799,000; 184 hp; 6 airbags; 18.4 kWh/100 km; warranty 8 yr/200,000 km; 5 Apr 2026)",
    "geely": "car250.com/price/ราคา-geely (STARRAY EM-R PRO 699,900 / MAX 799,900)",
}

# id: (changes, source key, note)
UPDATES = {
    13: ({"price": 1643000}, "toyota", "2.4 Legender is the entry Legender"),
    15: ({"price": 744000, "horsepower": 150}, "toyota", "sold as Hilux Revo Double Cab Z Edition; entry 2.4 Entry 4x2"),
    128: ({"price": 895000, "horsepower": 204}, "toyota", "cheapest 4-door Travo is Double Cab Prerunner 2.8 Smart MT (767,000 is the Standard Cab, 2-3 seats)"),
    124: ({"price": 1599000}, "hyundai", "Santa Fe Exclusive"),
    102: ({"price": 3590000}, "volvo", "XC60 PHEV MY2025"),
    54: ({"price": 1064000}, "isuzu", ""),
    48: ({"price": 789900}, "nissan", "Kicks e-POWER V"),
    75: ({"price": 579900}, "mg", ""),
}

DISCONTINUE = {
    16: "Hilux Revo Rocco is no longer on Toyota's list (29 Aug 2026); Hilux Travo replaced it",
    58: "Pajero Sport is no longer on Mitsubishi's list (19 Oct 2026); replaced by the all-new Pajero",
    64: "Ertiga is no longer on Suzuki's list (7 Jul 2026); last stock sold out",
    107: "duplicate: Mazda Thailand lists the MX-5 as RF only (see id 45)",
}

NEW = [
    car("Toyota Vellfire", "mpv", "hybrid", 4419000, "17 km/l", 7, 250, 7, ["family", "business"], "wide", "japan", 5, 150000, "toyota", "2.5 HEV"),
    car("Toyota Majesty", "mpv", "diesel", 1994000, "11 km/l", 11, 177, 3, ["family", "business"], "wide", "japan", 5, 150000, "toyota", "Premium 2.8 AT, 11 seats"),
    car("Toyota GR Supra", "coupe", "petrol", 5349000, "12 km/l", 2, 387, 7, ["adventure"], "wide", "japan", 5, 150000, "toyota"),
    car("Toyota Hilux Travo-e", "pickup", "ev", 1491000, "5.0 km/kWh", 5, 196, 7, ["business", "adventure"], "wide", "japan", 5, 150000, "toyota", "Double Cab 4TREX, dual motor"),
    car("Honda Step WGN e:HEV", "mpv", "hybrid", 1780000, "20 km/l", 7, 184, 6, ["family"], "wide", "japan", 5, 150000, "honda_stepwgn", "SPADA, 2.0 hybrid, CBU Japan"),
    car("Hyundai Ioniq 6", "sedan", "ev", 1899000, "6.5 km/kWh", 5, 229, 7, ["business", "city"], "growing", "korea", 5, 150000, "hyundai"),
    car("Tesla Model Y L", "suv", "ev", 1999000, "5.8 km/kWh", 6, 456, 8, ["family"], "growing", "other", 4, 80000, "tesla", "Premium AWD, 3 rows 6 seats"),
    car("MG IM6", "suv", "ev", 1340000, "5.8 km/kWh", 5, 400, 7, ["family", "business"], "growing", "china", 8, 160000, "mg"),
    car("Volvo ES90", "sedan", "ev", 2990000, "5.8 km/kWh", 5, 333, 8, ["business", "family"], "medium", "other", 5, 999999, "volvo", "92 kWh"),
    car("Mitsubishi Pajero", "ppv", "diesel", 1499000, "13 km/l", 7, 204, 7, ["adventure", "family"], "wide", "japan", 5, 100000, "pajero", "all-new 2026, GLS 2WD"),
    car("Mitsubishi Mirage", "hatchback", "petrol", 509000, "22 km/l", 5, 78, 2, ["city", "firstCar"], "wide", "japan", 5, 100000, "mitsu", "ACTIVE AT"),
    car("Nissan X-Trail e-Power", "suv", "hybrid", 1699000, "18 km/l", 5, 213, 6, ["family"], "medium", "japan", 5, 150000, "nissan", "e-4ORCE 4WD, CBU Japan"),
    car("Changan Nevo Q05", "suv", "ev", 649900, "6.5 km/kWh", 5, 218, 6, ["city", "family"], "growing", "china", 8, 160000, "changan"),
    car("AVATR 07", "suv", "ev", 1659000, "5.8 km/kWh", 5, 340, 7, ["family", "business"], "growing", "china", 8, 160000, "avatr"),
    car("Wuling Starlight Darion EV", "mpv", "ev", 839000, "6.0 km/kWh", 7, 204, 4, ["family"], "growing", "china", 6, 150000, "wuling", "Comfort, 7 seats, 69.2 kWh"),
    car("Leapmotor B10", "suv", "ev", 698000, "6.5 km/kWh", 5, 215, 7, ["city", "family"], "growing", "china", 5, 100000, "leap", "Life, RWD, 56.2 kWh"),
    car("Lepas L6", "suv", "ev", 769900, "6.3 km/kWh", 5, 215, 7, ["city", "family"], "growing", "china", 8, 160000, "lepas", "Comfort"),
    car("GAC Aion ES", "sedan", "ev", 846000, "7.4 km/kWh", 5, 134, 2, ["city", "business"], "growing", "china", 8, 160000, "aiones", "13.6 kWh/100 km, 442 km NEDC"),
    car("Jaecoo 7 SHS", "suv", "hybrid", 899000, "20 km/l", 5, 347, 7, ["family", "city"], "growing", "china", 8, 160000, "jaecoo7", "Dynamic, plug-in hybrid 18.3 kWh"),
    car("Jaecoo 6 EV", "suv", "ev", 899000, "5.4 km/kWh", 5, 184, 6, ["adventure", "family"], "growing", "china", 8, 200000, "jaecoo6", "Long Range 2WD PRO; 799,000 shown as a promotional discount"),
    car("Geely Starray EM-R", "suv", "hybrid", 699900, "20 km/l", 5, 218, 6, ["family", "city"], "growing", "china", 8, 160000, "geely", "plug-in hybrid, 18.4 kWh"),
]

# base fields a source in this pass confirmed, per new car (the rest stay "Not yet verified")
VERIFIED_NEW_FIELDS = {
    "Mitsubishi Pajero": ["horsepower"],
    "Leapmotor B10": ["horsepower", "airbags", "warranty"],
    "Wuling Starlight Darion EV": ["horsepower", "airbags", "warranty"],
    "Lepas L6": ["horsepower"],
    "GAC Aion ES": ["airbags", "consumption"],
    "Jaecoo 7 SHS": ["horsepower"],
    "Jaecoo 6 EV": ["horsepower", "airbags", "consumption", "warranty"],
    "Toyota Majesty": [],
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
