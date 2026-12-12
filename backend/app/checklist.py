"""Showroom prep checklist (POV: buyers distrust sales staff and fear being pushed past budget).

Five sections, one per topic buyers really ask about (Pantip research, 11 Dec 2026): trims, after
purchase, money, resale, EV/battery. Each holds facts we hold with a source tag ([ทางการ] official,
[ประมาณ] our estimate, [เจ้าของรถ] Pantip owners, [ถามโชว์รูม] unknown, ask), this model's Pantip
threads in that topic, and showroom questions that each name the research finding behind them.
Rules only: no LLM, so nothing on the sheet can be invented.
"""
from app.matching import car_by_id
from app import reviews

BAHT = lambda n: f"{int(n):,}"  # noqa: E731


FUEL_TH = {"ev": "ไฟฟ้า", "hybrid": "ไฮบริด", "petrol": "เบนซิน", "diesel": "ดีเซล"}

# Topic shares: Pantip thread titles of 120 models (1,358 threads, fetched 7 Dec 2026), research doc 11 Dec 2026.
TOPIC_META = {
    "trim":   ("1. เลือกรุ่นย่อย", 24.7, "Pantip 24.7% ของกระทู้ถามว่ารุ่นย่อยไหนคุ้ม และเทียบกับคู่แข่งรุ่นไหน"),
    "ev":     ("2. EV: แบต / ชาร์จ / ระยะทาง", 3.5, "Pantip 3.5% (แบต ชาร์จ วิ่งได้กี่ กม.) · เกณฑ์ประกันภัย EV 1 มิ.ย. 2567"),
    "after":  ("3. ปัญหาและการดูแลหลังซื้อ", 17.5, "Pantip 17.5% (เช็กระยะ ยาง อาการ ศูนย์) · J.D. Power IQS 2025: เจ้าของรถใหม่ 89% เจอปัญหา จอ/อินโฟเทนเมนต์มากสุด · สคบ. รับเรื่องร้องเรียน EV กว่า 1,300 เรื่อง"),
    "money":  ("4. เรื่องเงิน", 9.9, "Pantip 9.9% (ส่วนลด ผ่อน 0% ดาวน์) · Motor Expo: โต๊ะเจรจาวนที่ส่วนลด ของแถม ดอกเบี้ย · เกณฑ์ สคบ. / ธปท."),
    "resale": ("5. มูลค่าขายต่อ", 5.9, "Pantip 5.9% (มือสอง ขายต่อ ราคาตก เทิร์นรถ) · สคบ.: ราคา EV ตกเร็วเป็นเรื่องร้องเรียนหลัก"),
}

ADAS_TH = {"aeb": "เบรกฉุกเฉินอัตโนมัติ", "lane_assist": "ช่วยรักษาเลน", "adaptive_cruise": "ครูซคอนโทรลอัตโนมัติ",
           "parking_sensors": "เซ็นเซอร์ถอยจอด", "camera_360": "กล้อง 360°"}

T_OFF, T_EST, T_OWN, T_ASK = "ทางการ", "ประมาณ", "เจ้าของรถ", "ถามโชว์รูม"


def _fact(label, value, tag, note=None):
    return {"label": label, "value": value, "tag": tag, "note": note}


def _q(text, why, must=None):
    """must = short source tag; set only on the must-ask questions printed on the 1-page sheet."""
    return {"text": text, "why": why, "must": must}


def _base(car):
    """Model family key: brand + first word of the model (two words when the first is a generic prefix)."""
    words = car["model"].split()
    n = 2 if words[0] in GENERIC_FIRST and len(words) > 1 else 1
    return (car["brand"], " ".join(words[:n]))


GENERIC_FIRST = {"Model", "GR", "Haval", "Tank", "ORA", "Aion", "Atto", "Deepal"}


def siblings(car):
    from app.matching import CARS_V2
    me = _base(car)
    out = [c for c in CARS_V2 if c["id"] != car["id"] and _base(c) == me]
    return sorted(out, key=lambda c: c["price"])[:4]


def _rival_tokens(car):
    """Other model names to look for in this car's thread titles (only names a buyer actually typed)."""
    from app.matching import CARS_V2
    me = _base(car)
    toks = {}
    for c in CARS_V2:
        b = _base(c)
        if b == me:
            continue
        m = b[1]
        tok = (c["brand"] + m).lower() if m.isdigit() else m.lower()
        if len(tok) >= 3:
            toks.setdefault(tok, f"{c['brand']} {m}")
    return toks


def rivals_in_titles(car, ths):
    toks = _rival_tokens(car)
    counts = {}
    for t in ths:
        tl = t["title"].lower().replace(" ", "")
        for tok, label in toks.items():
            if tok.replace(" ", "") in tl:
                counts[label] = counts.get(label, 0) + 1
    return sorted(counts.items(), key=lambda x: -x[1])[:3]


def _threads_box(ths, key):
    hit = [t for t in ths if key in reviews.topics_of(t["title"])]
    hit.sort(key=lambda t: t.get("date") or "", reverse=True)
    return {"count": len(hit), "total": len(ths),
            "samples": [{"title": t["title"], "date": t.get("date"), "url": "https://pantip.com/topic/" + t["id"]} for t in hit[:2]]}


def _topics(car, raw, budget=None):
    from app.matching import energy_cost_per_km
    price, fuel = car["price"], car["fuelType"]
    est = set(car.get("estimated") or [])
    ths = reviews.threads(car["id"]) or []
    plug = fuel == "ev" or car.get("economy_unit") == "km/kWh"
    secs = {}

    # 1. trims
    facts, qs = [], []
    for s in siblings(car):
        d = s["price"] - price
        facts.append(_fact(f"{s['name']} ({FUEL_TH.get(s['fuelType'], s['fuelType'])})",
                           f"{BAHT(s['price'])} บาท (" + ("ราคาเท่ากัน" if d == 0 else f"{'+' if d > 0 else '−'}{BAHT(abs(d))}") + ")", T_OFF,
                           "รุ่นชื่อเดียวกันที่อยู่ในแอป ราคาป้ายรุ่นเริ่มต้น"))
    adas = car.get("adas") or {}
    if "adas" in est or not adas:
        facts.append(_fact("ระบบช่วยขับ (AEB / ช่วยรักษาเลน) ในรุ่นเริ่มต้น", "ยังไม่ยืนยัน", T_ASK))
    else:
        have = [ADAS_TH.get(k, k) for k, v in adas.items() if v]
        facts.append(_fact("ระบบช่วยขับในรุ่นเริ่มต้น", ", ".join(have) or "ไม่มี", T_OFF))
    for name, n in rivals_in_titles(car, ths):
        facts.append(_fact(f"คนเอาไปเทียบกับ {name}", f"{n} กระทู้", T_OWN))
    qs.append(_q("รุ่นย่อยแต่ละรุ่นต่างกันตรงไหนบ้าง ขอดูตารางอุปกรณ์เทียบกันหน่อย (เช่น เบรกฉุกเฉินอัตโนมัติ กล้อง เบาะ)", "Pantip: คำถามอันดับ 1 คือรุ่นย่อยไหนคุ้ม", "Pantip"))
    qs.append(_q("รุ่นที่สนใจมีรถพร้อมส่งไหม ถ้าต้องรอ ประมาณกี่สัปดาห์", "Pantip: \"รอรถนานแค่ไหน\" · โชว์รูมเท่านั้นที่รู้", "Pantip"))
    if car.get("crash_test"):
        qs.append(_q(f"คันที่ขายเป็นโฉมเดียวกับที่ทดสอบ {car['crash_test']['program']} หรือไม่", "ผลทดสอบชนใช้ได้เฉพาะโฉมที่ทดสอบ"))
    qs.append(_q("ขอลองขับรุ่นย่อยที่จะซื้อจริง ไม่ใช่รุ่นท็อป", "คู่มือ Motor Expo แนะนำให้ลองขับก่อนตัดสินใจ"))
    secs["trim"] = (facts, qs)

    # 2. after purchase
    facts, qs = [], []
    if car.get("warrantyYears"):
        w = f"{car['warrantyYears']} ปี" + (f" / {BAHT(car['warrantyKm'])} กม." if car.get("warrantyKm") and car["warrantyKm"] < 999999 else " ไม่จำกัดระยะ")
        facts.append(_fact("รับประกันตัวรถ", w, T_ASK, "ตัวเลขในแอปยังไม่มีลิงก์แหล่งรายคัน ให้โชว์รูมยืนยัน"))
    if car.get("maintenance_5y_thb"):
        facts.append(_fact("ค่าบำรุงรักษา 5 ปี", f"{BAHT(car['maintenance_5y_thb'])} บาท",
                           T_EST if "maintenance_5y_thb" in est else T_OFF))
    reg = (car.get("aftersales") or {}).get("registrations")
    if reg:
        facts.append(_fact(f"ยอดจดทะเบียนรถใหม่ {car['brand']} ปี 2569", f"{BAHT(reg)} คัน", T_OFF, (car.get("aftersales") or {}).get("source")))
    if car.get("crash_test"):
        t = car["crash_test"]
        facts.append(_fact("ผลทดสอบชน", f"{t['program']} " + (f"{t['stars']} ดาว" if t.get("stars") is not None else (t.get("rating") or "")), T_OFF))
    if car.get("ground_clearance_mm"):
        facts.append(_fact("ใต้ท้องรถ", f"{car['ground_clearance_mm']} มม.", T_EST if "ground_clearance_mm" in est else T_OFF))
    qs.append(_q("ศูนย์บริการที่ใกล้บ้านที่สุดอยู่ที่ไหน ถ้าต้องรออะไหล่ ปกติรอกี่วัน", "Pantip: กระทู้ศูนย์ เช็กระยะ อะไหล่ · สคบ.: กรณีศูนย์ปิด", "Pantip · สคบ."))
    qs.append(_q("ค่าเช็กระยะรวม 5 ปีประมาณเท่าไร และมีอะไรที่ประกันไม่ครอบคลุมบ้าง", "Pantip: กระทู้เช็กระยะและเปลี่ยนยาง", "Pantip"))
    qs.append(_q("ลองเชื่อมมือถือ (CarPlay / Android Auto) และใช้เมนูจอระหว่างลองขับ", "J.D. Power IQS 2025: จอ/อินโฟเทนเมนต์เป็นปัญหาอันดับ 1"))
    qs.append(_q("รุ่นนี้ลุยน้ำได้ลึกกี่ มม. ตามคู่มือ ถ้าน้ำเข้าห้องเครื่อง/แบต ประกันคุ้มไหม", "Pantip นับรวมเรื่องน้ำท่วมในหมวดนี้ · ค่ายส่วนใหญ่ไม่ประกาศ"))
    secs["after"] = (facts, qs)

    # 3. money
    facts, qs = [], []
    p = _fact("ราคาป้ายรุ่นเริ่มต้น", f"{BAHT(price)} บาท", T_OFF)
    if budget:
        p["note"] = (f"เกินงบที่ตั้งไว้ {BAHT(price - budget)} บาท" if price > budget else f"ต่ำกว่างบ {BAHT(budget - price)} บาท")
    facts.append(p)
    per_km = energy_cost_per_km(raw)
    if per_km:
        facts.append(_fact("ค่า" + ("ไฟ" if plug else "น้ำมัน") + "ต่อ กม.", f"{per_km:.2f} บาท", T_EST,
                           "อัตราสิ้นเปลืองทางการ × ราคาพลังงานที่แอปตั้งไว้" + (" (อัตราสิ้นเปลืองเป็นค่าประมาณ)" if "economy" in est else "")))
    facts.append(_fact("ดอกเบี้ยเช่าซื้อรถใหม่", "ไม่เกิน 10% ต่อปี (effective)", T_OFF, "ประกาศ สคบ. มีผล 11 ม.ค. 2566 ยืนยันกับประกาศ ธปท. ก่อนใช้"))
    facts.append(_fact("ส่วนลดดอกเบี้ยเมื่อปิดก่อนกำหนด", "จ่ายไม่ถึง 1/3 ลด ≥60% · 1/3–2/3 ลด ≥70% · เกิน 2/3 ลดทั้งหมด", T_OFF, "ประกาศ สคบ. 2566"))
    qs.append(_q("ขอใบเสนอราคาแบบแยกรายการหน่อย ทั้งราคารถ ส่วนลด ของแถม และค่าจดทะเบียน", "Motor Expo: ข้อเสนอเป็นส่วนลด + ของแถม ต้องแยกเป็นตัวเงินจึงเทียบได้", "Motor Expo"))
    qs.append(_q("ถ้าไม่รับของแถม เปลี่ยนเป็นส่วนลดเงินสดแทนได้ไหม", "Pantip: \"ส่วนลด 20,000 ผ่อน 0% ดีไหม\"", "Pantip"))
    qs.append(_q("ประกันชั้น 1 ที่แถมเป็นของบริษัทไหน ซ่อมห้างหรืออู่ คุ้มน้ำท่วมไหม ปีที่ 2 ราวเท่าไร", "ประกันแถมบางฉบับไม่คุ้มภัยธรรมชาติ · ปีที่ 2 จ่ายเอง"))
    qs.append(_q("ถ้าไฟแนนซ์ไม่อนุมัติ หรือรอรถนานเกินกำหนด ขอเงินจองคืนได้ไหม", "คู่มือ Motor Expo ไม่พูดเรื่องนี้ ผู้ซื้อต้องถามเอง"))
    qs.append(_q("ดอกเบี้ยที่เสนอ คิดเป็นอัตราแท้จริงต่อปี (effective) เท่าไร มีค่าธรรมเนียมอื่นอีกไหม", "ธปท. คุมเช่าซื้อตั้งแต่ 3 ธ.ค. 2568 ต้องเปิดเผยค่าธรรมเนียมทั้งหมด", "สคบ. · ธปท."))
    secs["money"] = (facts, qs)

    # 4. resale: no real used-car prices in the app, so facts are only what affects resale
    facts, qs = [], []
    facts.append(_fact("ราคามือสองของรุ่นนี้", "แอปยังไม่มีข้อมูลจริง", T_ASK, "ดูประกาศขายรุ่นเดียวกันอายุ 3–5 ปีเทียบเอง"))
    net = {"wide": "ศูนย์บริการกว้างทั่วประเทศ", "growing": "ศูนย์กำลังขยาย"}.get(car.get("serviceNetwork"))
    if net:
        facts.append(_fact("เครือข่ายศูนย์", net, T_EST, "ศูนย์กว้าง = ซื้อขายมือสองง่ายกว่า"))
    if fuel == "ev":
        facts.append(_fact("ข้อควรรู้", "ราคา EV มือสองตกเร็ว เป็นเรื่องร้องเรียนหลักของ สคบ.", T_OFF, "Sanook พ.ค. 2026"))
    qs.append(_q("ถ้าเอารถคันเก่ามาเทิร์น ให้ราคาประมาณเท่าไร", "Pantip: กระทู้เทิร์นรถ/มือสองเทียบมือหนึ่ง", "Pantip"))
    qs.append(_q("รุ่นนี้จะมีโฉมใหม่หรือปรับโฉมเร็ว ๆ นี้ไหม", "Pantip: กระทู้ราคาตกหลังโฉมใหม่", "Pantip"))
    qs.append(_q("ประกันตัวรถ" + (" และประกันแบต" if fuel in ("ev", "hybrid") else "") + " โอนให้เจ้าของคนถัดไปได้ไหม", "มีผลกับราคาขายต่อ"))
    secs["resale"] = (facts, qs)

    # 5. range and energy: battery questions for EV/HEV/PHEV, tank range for every car that burns fuel
    facts, qs = [], []
    if fuel == "ev":
        qs.append(_q("ชาร์จเต็มแล้ว ใช้งานจริงวิ่งได้ประมาณกี่กิโล", "Pantip: กระทู้ \"วิ่งได้กี่ กม.\" · ตัวเลขทางการมักมากกว่าใช้จริง", "Pantip"))
    else:
        qs.append(_q("เติมน้ำมันเต็มถัง ใช้งานจริงวิ่งได้ไกลสุดประมาณกี่กิโล", "Pantip: กระทู้อัตราสิ้นเปลือง/กินน้ำมัน", "Pantip"))
        qs.append(_q("ขับในเมืองจริง ๆ กินน้ำมันประมาณกี่กิโลต่อลิตร", "Pantip: กระทู้อัตราสิ้นเปลือง · ตัวเลขทางการมักดีกว่าใช้จริง", "Pantip"))
    if fuel in ("ev", "hybrid"):
        if raw.get("ev_range_km"):
            facts.append(_fact("ระยะวิ่งต่อชาร์จ", f"{raw['ev_range_km']} กม.", T_EST if "ev_range_km" in est else T_OFF,
                               "ตัวเลขตามมาตรฐานทดสอบ ใช้จริงมักน้อยกว่า"))
        facts.append(_fact("รับประกันแบตแรงดันสูง", "แอปยังไม่มีข้อมูลรายรุ่น", T_ASK))
        qs.append(_q("แบตเตอรี่รับประกันกี่ปี กี่กิโล และความจุต้องลดเหลือเท่าไรถึงเคลมได้", "Pantip: กระทู้แบต · ค่ายรับประกันไม่เท่ากัน", "Pantip"))
        qs.append(_q("ต้องเข้าเช็กระยะที่ศูนย์ครบทุกครั้งไหม ประกันแบตถึงจะยังอยู่", "เงื่อนไขประกันแบตผูกกับการเช็กระยะ"))
        qs.append(_q("ศูนย์ออกใบผลสุขภาพแบต (SoH) ให้ได้ไหม", "ใช้ตอนเคลมและตอนขายต่อ"))
        qs.append(_q("ประกันภัยจ่ายค่าแบตเต็มก้อนหรือหักค่าเสื่อม", "เกณฑ์ประกัน EV 1 มิ.ย. 2567: วงเงินแบตลดปีละ 10% ต่ำสุด 50%"))
        if plug:
            qs.append(_q("มีเครื่องชาร์จที่บ้าน (wallbox) แถมพร้อมติดตั้งไหม ต้องเปลี่ยนมิเตอร์ไฟหรือเปล่า", "Pantip: กระทู้ชาร์จ", "Pantip"))
    secs["ev"] = (facts, qs)

    out = []
    for key, (title, share, research) in TOPIC_META.items():
        facts, qs = secs[key]
        if key == "ev" and fuel != "ev":
            title = "2. ระยะวิ่งต่อถัง" + (" & แบตไฮบริด" if fuel == "hybrid" else "")
            share = None   # the 3.5% counts battery/charging threads only
        out.append({"key": key, "title": title, "share": share, "research": research,
                    "applies": True,
                    "facts": facts, "threads": _threads_box(ths, key),
                    "items": [q["text"] for q in qs], "sources": [q["why"] for q in qs],
                    "must": [q["text"] for q in qs if q["must"]], "must_src": [q["must"] for q in qs if q["must"]]})
    return out


def checklist(car_id, budget=None):
    car = car_by_id(car_id)
    if car is None:
        return None
    from app.matching import CARS_V2
    raw = next(c for c in CARS_V2 if c["id"] == car_id)
    sections = _topics(car, raw, budget)
    pantip_list = reviews.threads(car_id) or []
    summary = {
        "name": car["name"],
        "brand": car["brand"],
        "price": car["price"],
        "fuelType": car["fuelType"],
        "bodyType": car["bodyType"],
        "seats": car["seats"],
        "warrantyYears": car.get("warrantyYears"),
        "warrantyKm": car.get("warrantyKm"),
        "ground_clearance_mm": car.get("ground_clearance_mm"),
        "crash_tests": car.get("crash_tests", []),
        "registrations": (car.get("aftersales") or {}).get("registrations"),
        "registrations_source": (car.get("aftersales") or {}).get("source"),
        "official_url": car.get("official_url"),
        "pantip_count": len(pantip_list),
    }
    return {"car_id": car_id, "name": car["name"], "engine": "rules", "pantip_fetched": reviews.fetched(), "sections": sections, "summary": summary}
