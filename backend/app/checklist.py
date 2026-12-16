"""Showroom prep checklist (POV: buyers distrust sales staff and fear being pushed past budget).

Five sections, one per topic buyers really ask about (Pantip research, 11 Dec 2026): trims, after
purchase, money, resale, EV/battery. Each holds facts we hold with a source tag ([ทางการ] official,
[ประมาณ] our estimate, [เจ้าของรถ] Pantip owners, [ถามโชว์รูม] unknown, ask), this model's Pantip
threads in that topic, and showroom questions that each name the research finding behind them.
Rules only: no LLM, so nothing on the sheet can be invented.
"""
from app.matching import car_by_id
from app import owner_issues, reviews

BAHT = lambda n: f"{int(n):,}"  # noqa: E731


FUEL_TH = {"ev": "ไฟฟ้า", "hybrid": "ไฮบริด", "petrol": "เบนซิน", "diesel": "ดีเซล"}

# Topic shares: Pantip thread titles of 120 models (1,358 threads, fetched 7 Dec 2026), research doc 11 Dec 2026.
TOPIC_META = {
    "model":  ("1. ถามเฉพาะรุ่นนี้", None, "มาจากข้อมูลของรุ่นนี้: ค่าที่ยังไม่ยืนยัน ผลทดสอบชน และปัญหาที่เจ้าของรถเล่าใน Pantip (3 ปีล่าสุด)"),
    "trim":   ("2. เลือกรุ่นย่อย", 24.7, "Pantip 24.7% ของกระทู้ถามว่ารุ่นย่อยไหนคุ้ม และเทียบกับคู่แข่งรุ่นไหน"),
    "ev":     ("3. EV: แบต / ชาร์จ / ระยะทาง", 3.5, "Pantip 3.5% (แบต ชาร์จ วิ่งได้กี่ กม.) · เกณฑ์ประกันภัย EV 1 มิ.ย. 2567"),
    "after":  ("4. ปัญหาและการดูแลหลังซื้อ", 17.5, "Pantip 17.5% (เช็กระยะ ยาง อาการ ศูนย์) · J.D. Power IQS 2025: เจ้าของรถใหม่ 89% เจอปัญหา จอ/อินโฟเทนเมนต์มากสุด · สคบ. รับเรื่องร้องเรียน EV กว่า 1,300 เรื่อง"),
    "money":  ("5. เรื่องเงิน", 9.9, "Pantip 9.9% (ส่วนลด ผ่อน 0% ดาวน์) · Motor Expo: โต๊ะเจรจาวนที่ส่วนลด ของแถม ดอกเบี้ย · เกณฑ์ สคบ. / ธปท."),
    "resale": ("6. มูลค่าขายต่อ", 5.9, "Pantip 5.9% (มือสอง ขายต่อ ราคาตก เทิร์นรถ) · สคบ.: ราคา EV ตกเร็วเป็นเรื่องร้องเรียนหลัก"),
}

ADAS_TH = {"aeb": "เบรกฉุกเฉินอัตโนมัติ", "lane_assist": "ช่วยรักษาเลน", "adaptive_cruise": "ครูซคอนโทรลอัตโนมัติ",
           "parking_sensors": "เซ็นเซอร์ถอยจอด", "camera_360": "กล้อง 360°"}

# must-tag of questions every buyer should ask (picked from what Pantip threads ask most, not from one thread):
# shown as a plain tag, never as "ที่มา: Pantip" without a link
GENERAL = "คำถามทั่วไปที่ผู้ซื้อควรถาม"
T_OFF, T_EST, T_OWN, T_ASK = "ทางการ", "ประมาณ", "เจ้าของรถ", "ถามโชว์รูม"


def _fact(label, value, tag, note=None):
    return {"label": label, "value": value, "tag": tag, "note": note}


def _q(text, why, must=None, url=None):
    """must = short source tag; set only on the must-ask questions printed on the 1-page sheet.
    url = the public page the question came from (an owner's thread), shown as a link next to it."""
    return {"text": text, "why": why, "must": must, "url": url}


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


# words in an owner's thread title -> what to check on this model at the showroom
OWNER_CHECKS = (
    (("สตาร์ทไม่ติด",), "เรื่องสตาร์ทไม่ติด", "สาเหตุคืออะไร แก้แล้วหรือยัง"),
    (("เบรค", "เบรก"), "เรื่องระบบเบรก", "ศูนย์มีอัปเดตหรือเรียกคืนไหม และขอลองเบรกตอนลองขับ"),
    (("กล้อง", "หน้าจอ", "จอดับ", "จอไม่"), "เรื่องกล้องหรือหน้าจอ", "ศูนย์แก้อาการนี้แล้วหรือยัง และขอลองเปิดใช้จริง"),
    (("แอร์",), "เรื่องแอร์", "เป็นปัญหาที่ศูนย์เคยแก้ไหม ขอลองเปิดตอนลองขับ"),
    (("เสียง", "ช่วงล่าง", "โช้ค"), "เรื่องเสียงหรือช่วงล่าง", "ขอลองขับบนทางขรุขระและความเร็วสูงเพื่อฟังเอง"),
    (("แบตหมด", "แบตเสื่อม", "ชาร์จไม่"), "เรื่องแบตหรือการชาร์จ", "ประกันครอบคลุมไหม"),
)
MODEL_QUESTIONS = 5


# Owner threads count only when they are about a car like the one on sale now.
OWNER_MAX_AGE_DAYS = 3 * 365
OWNER_MIN_YEAR = 2020          # a title naming an older model year is about an older generation
# titles about audio, mods or finding a shop are not a fault in the car
OWNER_SKIP = ("เครื่องเสียง", "เสียงเพลง", "ลำโพง", "ซับวูฟ", "แต่งรถ", "ทำช่วงล่าง", "อัปเกรด", "อยากเล่น", "ร้าน")
# generation codes owners use for models sold before the current one
OLD_GEN = {"accord": ("g8", "g9", "g10"), "civic": ("fd", "fb", "fc", "fk"), "cr-v": ("g3", "g4", "g5"),
           "city": ("gm2", "gm6"), "jazz": ("ge", "gk")}


def _owner_title_ok(title, when, today=None):
    from datetime import date
    import re
    today = today or date.today()
    if not when:
        return False
    try:
        if (today - date.fromisoformat(when)).days > OWNER_MAX_AGE_DAYS:
            return False
    except ValueError:
        return False
    low = title.lower()
    if any(w in low for w in OWNER_SKIP):
        return False
    words = set(re.findall(r"[a-z0-9-]+", low))
    if any(m in words and words & set(codes) for m, codes in OLD_GEN.items()):
        return False
    for y in re.findall(r"(?<!\d)(19\d\d|20\d\d|25\d\d)(?!\d)", title):
        y = int(y) - 543 if int(y) >= 2500 else int(y)
        if y < OWNER_MIN_YEAR:
            return False
    return True


def _owner_checks(car, ths, today=None):
    """Owner questions: recurring problems from Pantip comments first (2+ owners of this model family),
    then recent thread titles that name this model and a symptom. Each links where owners said it."""
    out = []
    issues = owner_issues.for_family(owner_issues.family_key(*_base(car))) if owner_issues.enabled() else []
    for i in issues:
        out.append(_q(i["question"], f"จากเจ้าของรถบน Pantip: {i['owners']} คนเล่าเรื่อง{i['label']}ในคอมเมนต์",
                      "จากเจ้าของรถบน Pantip", i["links"][0] if i["links"] else None))
    if len(out) >= 2:
        return out[:2]
    covered = {_TOPIC_OF_ISSUE.get(i["key"]) for i in issues}
    return (out + [q for q in _title_checks(car, ths, today) if q["topic"] not in covered])[:2]


# which title topic an owner issue already covers, so one problem is not asked twice
_TOPIC_OF_ISSUE = {"aircon": "เรื่องแอร์", "brakes": "เรื่องระบบเบรก", "screen": "เรื่องกล้องหรือหน้าจอ",
                   "noise": "เรื่องเสียงหรือช่วงล่าง", "battery12v": "เรื่องสตาร์ทไม่ติด", "ev_battery": "เรื่องแบตหรือการชาร์จ"}


def _title_checks(car, ths, today=None):
    """Questions from recent owner threads that name this model and a symptom, each linking its thread."""
    token = car["model"].split()[0].lower()
    if car["model"].split()[0] in GENERIC_FIRST or len(token) < 2:
        token = car["model"].lower()
    hits = {}   # topic -> threads, newest first
    for t in sorted(ths, key=lambda t: t.get("date") or "", reverse=True):
        title = " ".join(t["title"].split())
        low = title.lower()
        if token not in low or not _owner_title_ok(title, t.get("date"), today):
            continue
        th = reviews.themes_of(title)
        if "problem" not in th and "noise" not in th:
            continue
        for words, topic, ask in OWNER_CHECKS:
            if any(w in low for w in words):
                hits.setdefault(topic, (ask, []))[1].append((title, t["id"]))
                break
    out = []
    # topics more owners raised first; a single thread still counts but says so
    for topic, (ask, items) in sorted(hits.items(), key=lambda kv: -len(kv[1][1])):
        title, tid = items[0]
        short = title if len(title) <= 70 else title[:70] + "…"
        n = f"{len(items)} กระทู้ เช่น " if len(items) > 1 else ""
        q = _q(f"มีเจ้าของรถตั้งกระทู้{topic} {ask}", f"จากเจ้าของรถบน Pantip: {n}“{short}”",
               "จากเจ้าของรถบน Pantip", "https://pantip.com/topic/" + tid)
        out.append({**q, "topic": topic})
    return out[:2]


def _model_questions(car, raw, ths):
    """What only this model raises: values we could not confirm, its crash result, its owners' threads."""
    name, price = car["name"], car["price"]
    est = set(raw.get("estimated") or [])
    adas = raw.get("adas") or {}
    qs = []
    unsure = [ADAS_TH[k] for k in ADAS_TH if adas.get(k) is None or "adas" in est]
    absent = [ADAS_TH[k] for k in ADAS_TH if adas.get(k) is False and "adas" not in est]
    if unsure:
        qs.append(_q(f"{name} รุ่นราคา {BAHT(price)} บาท มี{', '.join(unsure)}ไหม ขอดูในเอกสารสเปก",
                     "ข้อมูลของเรายังไม่ยืนยันกับผู้ผลิต", "ยังไม่ยืนยัน"))
    elif absent:
        qs.append(_q(f"ถ้าต้องการ{', '.join(absent)} ต้องซื้อรุ่นย่อยไหน เพิ่มเงินเท่าไร",
                     "ข้อมูลผู้ผลิต: รุ่นราคาเริ่มต้นไม่มี", "สเปกผู้ผลิต"))
    if car["fuelType"] != "ev" and raw.get("economy_unit") == "km/kWh":
        qs.append(_q("ถ้าแบตหมดแล้ววิ่งด้วยเครื่องยนต์ กินน้ำมันกี่กม./ลิตร และถังจุกี่ลิตร",
                     "ค่าใช้จ่ายต่อปีในแอปคิดเฉพาะตอนใช้ไฟ", "ข้อมูลในแอป"))
    stars = raw.get("crash_stars")
    if not raw.get("crash_test"):
        qs.append(_q("รุ่นนี้เคยทดสอบการชนกับหน่วยงานไหน ได้ผลอย่างไร และรุ่นที่ซื้อมีถุงลมกี่ใบ",
                     "เรายังไม่พบผลทดสอบชนของรุ่นนี้", "ยังไม่พบผลทดสอบในข้อมูล"))
    elif stars is not None and stars <= 3:
        qs.append(_q(f"รุ่นนี้ได้ผลทดสอบชน {stars} ดาว รถที่ขายตอนนี้เพิ่มอุปกรณ์ความปลอดภัยจากคันที่ทดสอบไหม",
                     f"{raw['crash_test']['program']} {stars} ดาว", raw["crash_test"]["program"]))
    qs += _owner_checks(car, ths)
    if "isofix" in est and raw.get("isofix"):
        qs.append(_q("มีจุดยึดเบาะเด็ก ISOFIX กี่ตำแหน่ง ขอดูของจริงในรถ", "ข้อมูลของเรายังเป็นค่าประมาณ", "ยังไม่ยืนยัน"))
    price_q = _q(f"ราคา {BAHT(price)} บาทยังเป็นราคาปัจจุบันไหม มีราคาโปรถึงวันไหน และเป็นรถปีผลิตอะไร",
                 "ราคาในแอปเป็นราคาป้ายที่บันทึกไว้ ราคาจริงเปลี่ยนตามแคมเปญ", "ข้อมูลในแอป")
    return qs[:MODEL_QUESTIONS - 1] + [price_q]


def _topics(car, raw, budget=None):
    from app.matching import energy_cost_per_km
    price, fuel = car["price"], car["fuelType"]
    est = set(car.get("estimated") or [])
    ths = reviews.threads(car["id"]) or []
    plug = fuel == "ev" or car.get("economy_unit") == "km/kWh"
    secs = {"model": ([], _model_questions(car, raw, ths))}

    # trims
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
    qs.append(_q("รุ่นย่อยแต่ละรุ่นต่างกันตรงไหนบ้าง ขอดูตารางอุปกรณ์เทียบกันหน่อย (เช่น เบรกฉุกเฉินอัตโนมัติ กล้อง เบาะ)", "Pantip: คำถามอันดับ 1 คือรุ่นย่อยไหนคุ้ม", GENERAL))
    qs.append(_q("รุ่นที่สนใจมีรถพร้อมส่งไหม ถ้าต้องรอ ประมาณกี่สัปดาห์", "Pantip: \"รอรถนานแค่ไหน\" · โชว์รูมเท่านั้นที่รู้", GENERAL))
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
    qs.append(_q("ศูนย์บริการที่ใกล้บ้านที่สุดอยู่ที่ไหน ถ้าต้องรออะไหล่ ปกติรอกี่วัน", "Pantip: กระทู้ศูนย์ เช็กระยะ อะไหล่ · สคบ.: กรณีศูนย์ปิด", "คำถามทั่วไป · สคบ."))
    qs.append(_q("ค่าเช็กระยะรวม 5 ปีประมาณเท่าไร และมีอะไรที่ประกันไม่ครอบคลุมบ้าง", "Pantip: กระทู้เช็กระยะและเปลี่ยนยาง", GENERAL))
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
    qs.append(_q("ถ้าไม่รับของแถม เปลี่ยนเป็นส่วนลดเงินสดแทนได้ไหม", "Pantip: \"ส่วนลด 20,000 ผ่อน 0% ดีไหม\"", GENERAL))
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
    qs.append(_q("ถ้าเอารถคันเก่ามาเทิร์น ให้ราคาประมาณเท่าไร", "Pantip: กระทู้เทิร์นรถ/มือสองเทียบมือหนึ่ง", GENERAL))
    qs.append(_q("รุ่นนี้จะมีโฉมใหม่หรือปรับโฉมเร็ว ๆ นี้ไหม", "Pantip: กระทู้ราคาตกหลังโฉมใหม่", GENERAL))
    qs.append(_q("ประกันตัวรถ" + (" และประกันแบต" if fuel in ("ev", "hybrid") else "") + " โอนให้เจ้าของคนถัดไปได้ไหม", "มีผลกับราคาขายต่อ"))
    secs["resale"] = (facts, qs)

    # 5. range and energy: battery questions for EV/HEV/PHEV, tank range for every car that burns fuel
    facts, qs = [], []
    if fuel == "ev":
        qs.append(_q("ชาร์จเต็มแล้ว ใช้งานจริงวิ่งได้ประมาณกี่กิโล", "Pantip: กระทู้ \"วิ่งได้กี่ กม.\" · ตัวเลขทางการมักมากกว่าใช้จริง", GENERAL))
    else:
        qs.append(_q("เติมน้ำมันเต็มถัง ใช้งานจริงวิ่งได้ไกลสุดประมาณกี่กิโล", "Pantip: กระทู้อัตราสิ้นเปลือง/กินน้ำมัน", GENERAL))
        qs.append(_q("ขับในเมืองจริง ๆ กินน้ำมันประมาณกี่กิโลต่อลิตร", "Pantip: กระทู้อัตราสิ้นเปลือง · ตัวเลขทางการมักดีกว่าใช้จริง", GENERAL))
    if fuel in ("ev", "hybrid"):
        if raw.get("ev_range_km"):
            facts.append(_fact("ระยะวิ่งต่อชาร์จ", f"{raw['ev_range_km']} กม.", T_EST if "ev_range_km" in est else T_OFF,
                               "ตัวเลขตามมาตรฐานทดสอบ ใช้จริงมักน้อยกว่า"))
        facts.append(_fact("รับประกันแบตแรงดันสูง", "แอปยังไม่มีข้อมูลรายรุ่น", T_ASK))
        qs.append(_q("แบตเตอรี่รับประกันกี่ปี กี่กิโล และความจุต้องลดเหลือเท่าไรถึงเคลมได้", "Pantip: กระทู้แบต · ค่ายรับประกันไม่เท่ากัน", GENERAL))
        qs.append(_q("ต้องเข้าเช็กระยะที่ศูนย์ครบทุกครั้งไหม ประกันแบตถึงจะยังอยู่", "เงื่อนไขประกันแบตผูกกับการเช็กระยะ"))
        qs.append(_q("ศูนย์ออกใบผลสุขภาพแบต (SoH) ให้ได้ไหม", "ใช้ตอนเคลมและตอนขายต่อ"))
        qs.append(_q("ประกันภัยจ่ายค่าแบตเต็มก้อนหรือหักค่าเสื่อม", "เกณฑ์ประกัน EV 1 มิ.ย. 2567: วงเงินแบตลดปีละ 10% ต่ำสุด 50%"))
        if plug:
            qs.append(_q("มีเครื่องชาร์จที่บ้าน (wallbox) แถมพร้อมติดตั้งไหม ต้องเปลี่ยนมิเตอร์ไฟหรือเปล่า", "Pantip: กระทู้ชาร์จ", GENERAL))
    secs["ev"] = (facts, qs)

    out = []
    for key, (title, share, research) in TOPIC_META.items():
        facts, qs = secs[key]
        if key == "ev" and fuel != "ev":
            title = "3. ระยะวิ่งต่อถัง" + (" & แบตไฮบริด" if fuel == "hybrid" else "")
            share = None   # the 3.5% counts battery/charging threads only
        out.append({"key": key, "title": title, "share": share, "research": research,
                    "applies": True,
                    "facts": facts, "threads": _threads_box(ths, key),
                    "items": [q["text"] for q in qs], "sources": [q["why"] for q in qs],
                    "must": [q["text"] for q in qs if q["must"]], "must_src": [q["must"] for q in qs if q["must"]],
                    "must_url": [q.get("url") for q in qs if q["must"]]})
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
