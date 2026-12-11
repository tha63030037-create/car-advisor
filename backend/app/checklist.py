"""Showroom prep checklist (POV: buyers distrust sales staff and fear being pushed past budget).

Built from the car's own data by rules, so every item can be traced to a fact we hold. When an
LLM key is set, the model may add up to three car-specific tips, but only from the same facts
(and the Pantip thread titles); if it fails, the rules-only list is returned.
"""
import json
import re

from app.chat import _call_llm, pick_provider
from app.matching import car_by_id
from app import reviews

BAHT = lambda n: f"{int(n):,}"  # noqa: E731


def _add(items, sources, text, source):
    items.append(text)
    sources.append(source)


def _rules(car, budget=None):
    price, fuel, body = car["price"], car["fuelType"], car["bodyType"]
    est = set(car.get("estimated") or [])
    ask, ask_src = [], []
    drive, drive_src = [], []
    money, money_src = [], []

    # --- 1. what to ask the salesperson at the showroom
    _add(ask, ask_src,
         f"ยืนยันรุ่นย่อยเริ่มต้น ราคาขายปกติคือ {BAHT(price)} บาท และขอใบเสนอราคาเป็นลายลักษณ์อักษร แยกราคารถ ของแถม และค่าจดทะเบียน/ดำเนินการ",
         "สเปกทางการผู้ผลิต")
    w_km = f" / {BAHT(car['warrantyKm'])} กม." if car.get("warrantyKm") and car["warrantyKm"] < 999999 else " ไม่จำกัดระยะทาง"
    _add(ask, ask_src,
         f"ยืนยันการรับประกันตัวรถ {car['warrantyYears']} ปี{w_km} และรายการชิ้นส่วนที่ไม่อยู่ในประกัน",
         "สเปกทางการผู้ผลิต")
    if car.get("ground_clearance_mm"):
        _add(ask, ask_src,
             f"ใต้ท้องรถสูง {car['ground_clearance_mm']} มม. — ถามระดับน้ำสูงสุดที่ลุยได้ปลอดภัย และเงื่อนไขประกันภัยกรณีน้ำท่วมเข้าห้องเครื่อง/แบตเตอรี่",
             "สเปกผู้ผลิต · เช็กโชว์รูม")
    else:
        _add(ask, ask_src,
             "ถามความสูงใต้ท้องรถ ระดับน้ำท่วมที่ลุยได้ปลอดภัย และเงื่อนไขการรับประกัน/เคลมประกันภัยเมื่อลุยน้ำรอระบาย",
             "มาตรฐานโชว์รูม / Motor Show")

    reg = (car.get("aftersales") or {}).get("registrations")
    if reg:
        _add(ask, ask_src,
             f"แบรนด์นี้มียอดจดทะเบียนปี 2569 ราว {BAHT(reg)} คัน — ถามศูนย์บริการใกล้บ้าน ระยะเวลารออะไหล่ตัวถังหากเกิดอุบัติเหตุ และรถสำรองระหว่างซ่อม",
             "กรมการขนส่งทางบก 2569")
    else:
        _add(ask, ask_src,
             "ถามตำแหน่งศูนย์บริการใกล้บ้าน ระยะเวลารออะไหล่ตัวถังเฉลี่ยหากเกิดอุบัติเหตุ และสิทธิรถสำรองระหว่างซ่อม",
             "มาตรฐานโชว์รูม / Motor Show")

    if fuel == "ev":
        _add(ask, ask_src,
             "รับประกันแบตเตอรี่แรงดันสูงกี่ปี (มาตรฐานตลาด 7–8 ปี) เคลมเมื่อสุขภาพแบต (SOH) เหลือต่ำกว่ากี่ % และค่าดูแลรักษาระยะยาวหลังปีที่ 7",
             "มาตรฐานโชว์รูม EV / Motor Show")
        _add(ask, ask_src,
             "แถมเครื่องชาร์จที่บ้าน (Wallbox) พร้อมติดตั้งไหม ต้องขอเพิ่มขนาดมิเตอร์ไฟ (TOU) หรือไม่ และใครเป็นผู้รับผิดชอบค่าใช้จ่าย",
             "มาตรฐานโชว์รูม EV / Motor Show")
    elif fuel == "hybrid":
        _add(ask, ask_src,
             "รับประกันแบตเตอรี่ไฮบริดกี่ปี (เช็กเงื่อนไข 5–10 ปี) และค่าเปลี่ยน/ดูแลแบตเตอรี่หลังหมดประกันราวเท่าไร",
             "มาตรฐานโชว์รูม / Motor Show")

    if car.get("maintenance_5y_thb"):
        note = " (ตัวเลขนี้เป็นค่าประมาณของเรา)" if "maintenance_5y_thb" in est else ""
        src = "ค่าประมาณจากสเปก" if "maintenance_5y_thb" in est else "สเปกทางการผู้ผลิต"
        _add(ask, ask_src,
             f"ขอตารางค่าบำรุงรักษาตามระยะ 5 ปี เทียบกับที่เราประเมินไว้ราว {BAHT(car['maintenance_5y_thb'])} บาท{note}",
             src)

    if car.get("crash_test"):
        t = car["crash_test"]
        star_txt = f"ได้ {t['stars']} ดาว" if t.get("stars") is not None else (t.get("rating") or "")
        _add(ask, ask_src,
             f"รถคันที่ขายในไทยเป็นสเปกเดียวกับที่ทดสอบ {t['program']} {star_txt} (รวมโครงสร้างและถุงลม) หรือไม่",
             f"ผลทดสอบชน {t['program']}")
    else:
        _add(ask, ask_src,
             "รุ่นนี้ยังไม่พบผลทดสอบการชนสาธารณะจากสถาบัน NCAP/IIHS — ถามผู้ขายว่าผ่านมาตรฐานความปลอดภัยตลาดใดบ้าง",
             "ฐานข้อมูล NCAP / IIHS")

    adas = car.get("adas") or {}
    if "adas" in est or not adas:
        _add(ask, ask_src,
             "ยืนยันว่ารุ่นย่อยเริ่มต้นราคานี้มีระบบเบรกฉุกเฉินอัตโนมัติ (AEB) และช่วยรักษาเลนจริงหรือไม่",
             "สเปกผู้ผลิต · เช็กโชว์รูม")

    # --- 2. what to try on the test drive
    _add(drive, drive_src,
         "ขับทั้งช่วงรถติดและทางด่วน ฟังเสียงลมและเสียงยางที่ความเร็ว 100 กม./ชม.",
         "มาตรฐานทดลองขับ / Motor Show")
    _add(drive, drive_src,
         "ลองถอยจอดเข้าซองแคบ ดูมุมอับเสา A/C และความคมชัดของกล้อง-เซ็นเซอร์รอบคัน",
         "มาตรฐานทดลองขับ / Motor Show")
    if car.get("seats", 5) >= 7:
        _add(drive, drive_src,
             "ลองนั่งแถวสามจริง และพับเบาะดูว่าผู้สูงอายุหรือคนในบ้านขึ้นลงสะดวกไหม",
             "มาตรฐานทดลองขับ / Motor Show")
    else:
        _add(drive, drive_src,
             "ให้คนที่จะนั่งประจำลองนั่งเบาะหลัง เช็กพื้นที่วางขา มุมเอนพนักพิง และช่องแอร์หลัง",
             "มาตรฐานทดลองขับ / Motor Show")
    if body == "pickup":
        _add(drive, drive_src,
             "ถามน้ำหนักบรรทุกสูงสุดที่รับได้ และลองขับตอนกระบะเปล่าเพื่อเช็กอาการท้ายดีด",
             "สเปกทางการผู้ผลิต")
    elif car.get("cargo_l"):
        _add(drive, drive_src,
             f"เปิดท้ายดูความจุจริง (~{car['cargo_l']} ลิตร) ลองพับเบาะหลังว่าพอใส่ของที่ใช้ประจำหรือไม่",
             "สเปกทางการผู้ผลิต")
    if fuel == "ev":
        _add(drive, drive_src,
             "เช็กอัตราสิ้นเปลืองไฟจริงระหว่างเปิดแอร์และทดลองปรับระดับเบรกชาร์จไฟคืน (Regen)",
             "มาตรฐานทดลองขับ EV")
    if car.get("ground_clearance_mm") and car["ground_clearance_mm"] < 150:
        _add(drive, drive_src,
             f"ใต้ท้องสูง {car['ground_clearance_mm']} มม. ค่อนข้างต่ำ — ลองขับขึ้นทางลาดชันห้างหรือลูกระนาดสูง",
             "สเปกทางการผู้ผลิต")
    _add(drive, drive_src,
         "ลองเชื่อมต่อ Apple CarPlay / Android Auto และทดสอบระบบสั่งงานภาษาไทยกับหน้าจอจริง",
         "มาตรฐานทดลองขับ / Motor Show")

    # --- 3. separate finance & pricing rules
    _add(money, money_src,
         f"ไม่ควรจ่ายเกินราคาขายปกติ {BAHT(price)} บาทสำหรับรุ่นเริ่มต้น หากมีบวกเพิ่มให้ขอแยกรายการเป็นลายลักษณ์อักษร",
         "สเปกทางการผู้ผลิต")
    if budget and price > budget:
        _add(money, money_src,
             f"รุ่นนี้สูงกว่างบที่คุณตั้งไว้ {BAHT(price - budget)} บาท ตั้งเพดานส่วนตัวให้ชัดก่อนคุยเพื่อไม่ให้หลุดงบ",
             "งบประมาณที่คุณตั้งไว้")
    _add(money, money_src,
         "ถามไฟแนนซ์โดยตรง: ขอดอกเบี้ยแบบลดต้นลดดอก (Effective Rate) เทียบกับคงที่ (Flat Rate) และเงื่อนไขส่วนลดดอกเบี้ยเมื่อปิดบัญชีก่อนกำหนด",
         "คุยกับไฟแนนซ์ (แยกจากเซลส์)")
    _add(money, money_src,
         "เช็กกับไฟแนนซ์ว่ามีการพ่วงประกันสินเชื่อ (คุ้มครองวงเงิน) หรือไม่ — กฎหมายไม่ได้บังคับทำ สามารถเลือกไม่รับได้",
         "คุยกับไฟแนนซ์ (แยกจากเซลส์)")
    _add(money, money_src,
         "ขอเทียบของแถม (ฟิล์ม ประกันชั้น 1 พรม) เป็นส่วนลดเงินสด และเทียบใบเสนอราคาอย่างน้อย 2 โชว์รูมก่อนวางเงินจอง",
         "มาตรฐานโชว์รูม / Motor Show")

    return [
        {"key": "ask", "title": "1. ถามพนักงานขายที่โชว์รูม", "items": ask, "sources": ask_src},
        {"key": "drive", "title": "2. เช็กตอนทดลองขับ (Test Drive)", "items": drive, "sources": drive_src},
        {"key": "money", "title": "3. แยกส่วนคุยกับไฟแนนซ์ & เงื่อนไขเงิน", "items": money, "sources": money_src},
    ]


CHECK_PROMPT = """ตอบเป็นภาษาไทยเท่านั้น คุณช่วยผู้ซื้อรถเตรียมตัวก่อนไปโชว์รูมในไทย เขียนเคล็ดลับเฉพาะรุ่นนี้ไม่เกิน 3 ข้อ แต่ละข้อไม่เกิน 30 คำ
ใช้เฉพาะข้อมูลใน JSON ที่ให้ (สเปก และหัวข้อกระทู้ Pantip ที่คนถามบ่อย) ห้ามแต่งตัวเลขหรือปัญหาที่ไม่มีในข้อมูล
ถ้าหัวข้อกระทู้บอกเรื่องที่คนกังวล ให้แปลงเป็นคำถามที่ควรถามเซลส์ ห้ามคัดลอกหัวข้อกระทู้ตรง ๆ
ตอบเป็น JSON เท่านั้น: {"tips": ["...", "..."]}"""


def checklist(car_id, budget=None):
    car = car_by_id(car_id)
    if car is None:
        return None
    sections = _rules(car, budget)
    tips, engine = [], "rules"
    provider, key = pick_provider()
    if provider:
        facts = {k: car.get(k) for k in ("name", "price", "fuelType", "bodyType", "seats", "warrantyYears", "warrantyKm",
                                         "crash_test", "ground_clearance_mm", "cargo_l", "serviceNetwork", "consumption")}
        facts["pantip_titles"] = [t["title"] for t in (reviews.threads(car_id) or [])[:15]]
        try:
            text = _call_llm(provider, key, CHECK_PROMPT, [{"role": "user", "content": json.dumps(facts, ensure_ascii=False)}], json_mode=True)
            m = re.search(r"\{.*\}", text, re.S)
            got = json.loads(m.group(0)).get("tips", []) if m else []
            tips = [re.sub(r"[*#`]", "", str(t)).strip()[:200] for t in got if str(t).strip()]
            # keep Thai tips only: the model sometimes answers in English
            tips = [t for t in tips if len(re.findall(r"[\u0E00-\u0E7F]", t)) >= len(t) * 0.4]
            # drop a tip that carries a number we never gave the model (e.g. an invented tyre size)
            given = re.sub(r"[,\s]", "", json.dumps(facts, ensure_ascii=False))
            tips = [t for t in tips if all(n in given for n in re.findall(r"\d+(?:\.\d+)?", t.replace(",", "")))][:3]
            engine = "llm:" + provider if tips else "rules"
        except Exception as e:  # rules list is complete on its own
            print("[checklist] LLM failed:", repr(e)[:200])
    if tips:
        sections.insert(0, {
            "key": "tips",
            "title": "จุดสังเกตเฉพาะรุ่น (สรุปจากสเปกและกระทู้ Pantip)",
            "items": tips,
            "sources": ["กระทู้ Pantip + สเปกผู้ผลิต"] * len(tips),
        })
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
    return {"car_id": car_id, "name": car["name"], "engine": engine, "sections": sections, "summary": summary}
