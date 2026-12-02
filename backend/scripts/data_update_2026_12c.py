# -*- coding: utf-8 -*-
"""Brand coverage pass 2 (2 Dec 2026): every brand on sale in Thailand (checkraka.com brand list, 71 brands) in Thailand (Jan-Oct 2026
registrations, car250.com/10-2569-th-11.html) checked against each brand's current model list
on checkraka.com; models on sale but missing from the app are added.

Left out on purpose: models whose listing shows only 2023-or-older model years (likely run-out), cars above 10 million baht (911, G-Class, LX, Maybach, supercar brands) and commercial vans/trucks (Toyota Commuter/Hiace, Wuling Porta EV, Suzuki Carry, BYD T3) are left
out on purpose: the app recommends personal cars. Prices = cheapest trim shown, regular price.
Base specs that no source in this pass confirmed are listed as "Not yet verified".

Run once:  python3 scripts/data_update_2026_12c.py && python3 scripts/build_car_specs.py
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
    "volvo": "checkraka.com/car/volvo/: XC90 Ultra T8 PHEV 4,690,000 (MY2025); EX90 Plus Twin Motor 7 Seats 4,290,000 (MY2024); EC40 Ultra Single Motor 2,090,000 (MY2024)" + CR,
    "mini": "checkraka.com/car/mini/: Countryman S ALL4 Hightrim 2,499,000 (MY2024); Hatch 3 Door Cooper S Classic 2,599,000 (MY2024); Convertible Cooper S 3,199,000 (MY2025)" + CR,
    "porsche": "checkraka.com/car/porsche/: Cayenne S Coupe Electric 7,550,000 (MY2026); Taycan 4S 8,290,000 (MY2026); 718 Boxster 6,390,000 (MY2026)" + CR,
    "audi": "checkraka.com/car/audi/: A5 Sportback TFSI e quattro Tech Plus 3.299 M (MY2025); Q5 e-hybrid quattro Tech Pro 4.149 M (MY2025); Q6 e-tron Performance 4.699 M (MY2024); Q7 TFSI e quattro S line 4.799 M (MY2024); Q8 TFSI e quattro S line 5.799 M (MY2024)" + CR,
    "kia": "checkraka.com/car/kia/: Sorento Premium Plus PHEV 1.749 M (MY2024)" + CR,
    "landrover": "checkraka.com/car/land-rover/: Defender 110 2.0 AWD X-Dynamic SE Plus 6,999,000 (MY2026)" + CR,
    "benz": "checkraka.com/car/mercedes-benz/: GLS 450 d 4MATIC AMG Dynamic 6,980,000 (MY2024); V 300 d Exclusive 5,820,000 (MY2024); EQS 450 4MATIC SUV AMG Dynamic 5,640,000 (MY2024)" + CR,
    "bmw": "checkraka.com/car/bmw/: Series 4 420i Coupe M Sport 3,599,000 (MY2025)" + CR,
    "jaecoo": "checkraka.com/car/Jaecoo/: 6T EV Long Range AWD 1,079,000 (MY2025)" + CR,
    "mg": "checkraka.com/car/mg/: VS HEV 100th Anniversary Special Edition 789,900 (MY2024)" + CR,
    "denza": "checkraka.com/car/denza/: Z9GT 2,999,900 (MY2026)" + CR,
    "ora": "checkraka.com/car/gwm-ora/: Good Cat Pro 599,000 (MY2024); 1,909 registered Jan-Oct 2026 (car250.com/10-2569-th-11.html)" + CR,
    "poer": "checkraka.com/car/gwm-poer/: Sahar Diesel 2.4T Ultra Double Cab Auto 899,000 (MY2025)" + CR,
    "xpeng": "car250.com/xpeng-g9l-ev.html (XPENG G9L Performance AWD Ultra 2.39 million in the headline, official price still to be confirmed; 585 PS; 6 seats; 10 airbags; 11 Nov 2026)",
    "suzuki": "autospinn.com/2026/04/suzuki-e-vitara-2026-148955 (Suzuki e VITARA from 2,890,000; 7 airbags; warranty 3 yr/100,000 km; 23 Apr 2026)",
    "leap": "checkraka.com/car/leapmotor: C10 Style 978,000 (MY2025)" + CR + "; 9carthai.com/new-leapmotor-c10-price/ (214 hp, 5 seats, warranty 5 yr/100,000 km)",
    "peugeot": "checkraka.com/car/peugeot: 408 Allure 1,499,000 (MY2024)" + CR,
    "hongqi": "checkraka.com/car/hongqi: E-HS9 Standard 2,990,000 (MY2026)" + CR,
    "forthing": "car250.com/2569-2026-th-news-11-1.html (Forthing Friday BEV 689,900, 480 km NEDC); checkraka.com/car/forthing lists Friday EV Exclusive 789,900 (MY2026)",
    "firefly": "checkraka.com/car/firefly: Firefly 400 Standard 799,000 (MY2026)" + CR,
    "jeep": "checkraka.com/car/jeep: Wrangler Rubicon 4 doors 5,490,000 (MY2024)" + CR,
}

UPDATES = {}
DISCONTINUE = {}

NEW = [
    car("Volvo XC90", "suv", "hybrid", 4690000, "30 km/l", 7, 455, 7, ["family", "business"], "medium", "other", 5, 999999, "volvo", "Ultra T8 plug-in hybrid"),
    car("Volvo EX90", "suv", "ev", 4290000, "4.8 km/kWh", 7, 408, 8, ["family", "business"], "medium", "other", 5, 999999, "volvo", "Plus Twin Motor, 7 seats"),
    car("Volvo EC40", "suv", "ev", 2090000, "5.6 km/kWh", 5, 238, 7, ["city", "business"], "medium", "other", 5, 999999, "volvo", "Ultra Single Motor"),
    car("MINI Countryman", "suv", "petrol", 2499000, "14 km/l", 5, 218, 7, ["city", "family"], "medium", "other", 4, 999999, "mini", "S ALL4"),
    car("MINI Cooper S", "hatchback", "petrol", 2599000, "16 km/l", 4, 204, 6, ["city"], "medium", "other", 4, 999999, "mini", "Hatch 3 Door Cooper S Classic"),
    car("MINI Convertible", "coupe", "petrol", 3199000, "15 km/l", 4, 204, 6, ["city"], "medium", "other", 4, 999999, "mini", "Cooper S"),
    car("Porsche Cayenne Electric", "suv", "ev", 7550000, "4.5 km/kWh", 5, 666, 8, ["family", "business"], "medium", "other", 4, 999999, "porsche", "Cayenne S Coupe Electric"),
    car("Porsche Taycan", "sedan", "ev", 8290000, "4.8 km/kWh", 4, 598, 8, ["business"], "medium", "other", 4, 999999, "porsche", "Taycan 4S"),
    car("Porsche 718 Boxster", "coupe", "petrol", 6390000, "10 km/l", 2, 300, 4, ["adventure"], "medium", "other", 4, 999999, "porsche"),
    car("Audi A5", "sedan", "hybrid", 3299000, "30 km/l", 5, 367, 8, ["business"], "medium", "other", 5, 999999, "audi", "Sportback TFSI e quattro Tech Plus"),
    car("Audi Q5", "suv", "hybrid", 4149000, "30 km/l", 5, 367, 8, ["family", "business"], "medium", "other", 5, 999999, "audi", "e-hybrid quattro Tech Pro"),
    car("Audi Q6 e-tron", "suv", "ev", 4699000, "5.0 km/kWh", 5, 388, 8, ["family", "business"], "medium", "other", 5, 999999, "audi", "Performance"),
    car("Audi Q7", "suv", "hybrid", 4799000, "28 km/l", 7, 394, 8, ["family", "business"], "medium", "other", 5, 999999, "audi", "TFSI e quattro S line"),
    car("Audi Q8", "suv", "hybrid", 5799000, "28 km/l", 5, 462, 8, ["business"], "medium", "other", 5, 999999, "audi", "TFSI e quattro S line"),
    car("Kia Sorento", "suv", "hybrid", 1749000, "30 km/l", 7, 265, 6, ["family"], "growing", "korea", 5, 150000, "kia", "Premium Plus PHEV"),
    car("Land Rover Defender", "suv", "petrol", 6999000, "10 km/l", 5, 300, 6, ["adventure", "family"], "medium", "other", 3, 999999, "landrover", "110 2.0 AWD X-Dynamic SE Plus"),
    car("Mercedes-Benz GLS", "suv", "diesel", 6980000, "12 km/l", 7, 367, 9, ["family", "business"], "medium", "other", 5, 999999, "benz", "GLS 450 d 4MATIC"),
    car("Mercedes-Benz V-Class", "mpv", "diesel", 5820000, "12 km/l", 7, 237, 6, ["family", "business"], "medium", "other", 5, 999999, "benz", "V 300 d Exclusive"),
    car("Mercedes-Benz EQS SUV", "suv", "ev", 5640000, "4.5 km/kWh", 7, 360, 9, ["family", "business"], "medium", "other", 5, 999999, "benz", "EQS 450 4MATIC SUV"),
    car("BMW 4 Series", "coupe", "petrol", 3599000, "15 km/l", 4, 184, 6, ["business"], "medium", "other", 3, 999999, "bmw", "420i Coupe M Sport"),
    car("Jaecoo 6T EV", "suv", "ev", 1079000, "5.0 km/kWh", 5, 279, 6, ["adventure", "family"], "growing", "china", 8, 200000, "jaecoo", "Long Range AWD"),
    car("MG VS HEV", "suv", "hybrid", 789900, "23 km/l", 5, 224, 6, ["family", "city"], "wide", "china", 5, 150000, "mg", "100th Anniversary Special Edition"),
    car("Denza Z9GT", "sedan", "hybrid", 2999900, "25 km/l", 5, 870, 8, ["business"], "growing", "china", 8, 160000, "denza", "plug-in hybrid shooting brake"),
    car("GWM ORA Good Cat", "hatchback", "ev", 599000, "7.0 km/kWh", 5, 143, 6, ["city", "firstCar"], "medium", "china", 5, 150000, "ora", "Pro"),
    car("GWM Poer Sahar Diesel", "pickup", "diesel", 899000, "12 km/l", 5, 184, 6, ["business", "adventure"], "medium", "china", 5, 150000, "poer", "2.4T Ultra Double Cab"),
    car("XPENG G9L", "suv", "ev", 2390000, "5.0 km/kWh", 6, 585, 10, ["family", "business"], "growing", "china", 7, 150000, "xpeng", "Performance AWD Ultra; price from launch headline"),
    car("Suzuki e Vitara", "suv", "ev", 2890000, "6.0 km/kWh", 5, 174, 7, ["city", "family"], "medium", "japan", 3, 100000, "suzuki"),
    car("Leapmotor C10", "suv", "ev", 978000, "6.0 km/kWh", 5, 214, 6, ["family", "city"], "growing", "china", 5, 100000, "leap", "Style"),
    car("Peugeot 408", "sedan", "petrol", 1499000, "15 km/l", 5, 155, 6, ["business", "city"], "medium", "other", 5, 150000, "peugeot", "Allure"),
    car("Hongqi E-HS9", "suv", "ev", 2990000, "4.5 km/kWh", 7, 435, 8, ["family", "business"], "growing", "china", 5, 150000, "hongqi", "Standard"),
    car("Forthing Friday", "suv", "ev", 689900, "6.0 km/kWh", 5, 204, 6, ["family", "city"], "growing", "china", 5, 150000, "forthing", "BEV"),
    car("Firefly 400", "hatchback", "ev", 799000, "7.0 km/kWh", 5, 143, 6, ["city", "firstCar"], "growing", "china", 5, 150000, "firefly", "Standard"),
    car("Jeep Wrangler", "suv", "petrol", 5490000, "9 km/l", 5, 272, 4, ["adventure"], "medium", "other", 3, 100000, "jeep", "Rubicon 4 doors"),
]

VERIFIED_NEW_FIELDS = {
    "XPENG G9L": ["horsepower", "airbags"],
    "Suzuki e Vitara": ["airbags", "warranty"],
    "Leapmotor C10": ["horsepower", "warranty"],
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
