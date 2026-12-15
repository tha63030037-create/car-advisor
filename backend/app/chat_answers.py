"""Chat answers that are computed or written here, never left to the model.

Review 15 Dec 2026: on the live site the model read a salary of 35,000 as a monthly car budget, gave no
instalment figure for a 600,000 baht car, and told a condo buyer with no charger that an EV needs none.
"""
import re

from app import matching_config as cfg
from app.matching import monthly_installment, price_for_installment

_AMOUNT = r"\d+(?:\.\d+)?(?:\s*(?:ล้าน|แสน|หมื่น|พัน|k|K))?"
_HEDGE = r"\s*(?:ประมาณ|ราว ?ๆ?|ก็|อยู่ที่|คือ|แค่)?\s*"
INCOME_RE = re.compile(r"(?:เงินเดือน|รายได้(?:ต่อเดือน)?|ได้เดือนละ)" + _HEDGE + "(" + _AMOUNT + ")")
PAY_RE = re.compile(r"(?:ผ่อน|ค่างวด|งวด)(?:ได้)?\s*(?:เดือนละ|ต่อเดือน|งวดละ)" + _HEDGE + "(" + _AMOUNT + ")")
DOWN_PCT_RE = re.compile(r"ดาวน์\s*(\d{1,2})\s*(?:%|เปอร์เซ็นต์)")
DOWN_AMT_RE = re.compile(r"(?:ดาวน์|เงินดาวน์)" + _HEDGE + "(" + _AMOUNT + r")(?!\s*(?:%|เปอร์))")
YEARS_RE = re.compile(r"(?<!\d)([1-8])\s*ปี")
MONTHS_RE = re.compile(r"(?<!\d)(12|24|36|48|60|72|84)\s*(?:งวด|เดือน)")

MONEY_RE = re.compile(r"ผ่อน|ดาวน์|ค่างวด|งวดละ|เงินเดือน|รายได้")
# situations this calculator does not answer
NOT_A_CALCULATION_RE = re.compile(r"โปร|แคมเปญ|ผ่อนหมด|ผ่อนผัน|รีไฟแนนซ์|ค้างค่างวด|ผ่อนไม่ไหว|โดนยึด|มือสอง")
ASKS_AMOUNT_RE = re.compile(r"เท่าไ|กี่บาท|กี่พัน|กี่หมื่น|ไหว")
ASKS_MEANING_RE = re.compile(r"คืออะไร|คือ\s*อะไร|หมายถึง|แปลว่า|ต่างกัน(?:ยังไง|อย่างไร)")

NO_CHARGER_RE = re.compile(
    r"ไม่มี(?:ที่|จุด|ตู้|ปลั๊ก)?\s*(?:สำหรับ)?\s*ชาร์?[จต]"
    r"|(?:ติด(?:ตั้ง)?(?:ที่|ตู้)?)?ชาร์?[จต](?:ที่(?:บ้าน|คอนโด|พัก))?\s*ไม่ได้")

GLOSSARY = (
    (r"ncap|ผลชน|ทดสอบชน|ดาวความปลอดภัย",
     "NCAP คือโครงการทดสอบการชนรถ แล้วให้คะแนนเป็นดาว 0–5 ดาว ยิ่งมากยิ่งปกป้องได้ดีในการทดสอบครับ "
     "บ้านเราดูบ่อยคือ ASEAN NCAP ส่วนรถบางรุ่นมีผลจาก Euro NCAP หรือที่อื่น เกณฑ์ของแต่ละที่และแต่ละปีไม่เท่ากัน "
     "เลยควรดูชื่อสถาบันกับปีที่ทดสอบประกอบ และรถที่ยังไม่มีผลทดสอบไม่ได้แปลว่าปลอดภัยหรือไม่ปลอดภัยครับ"),
    (r"ดาวน์|ค่างวด",
     "เงินดาวน์คือเงินก้อนแรกที่จ่ายเองตอนออกรถ ส่วนที่เหลือกู้ไฟแนนซ์แล้วผ่อนเป็นงวดรายเดือนครับ "
     "ดาวน์มาก ค่างวดและดอกเบี้ยรวมก็น้อยลง บอกราคารถมาได้เลย เดี๋ยวรูมคำนวณค่างวดให้ครับ"),
    (r"phev|ปลั๊กอิน",
     "PHEV คือไฮบริดเสียบปลั๊ก มีทั้งแบตที่ชาร์จจากบ้านและเครื่องยนต์น้ำมันครับ ชาร์จสม่ำเสมอจะประหยัด "
     "ถ้าไม่ได้ชาร์จ จะกินน้ำมันใกล้รถน้ำมันหรือมากกว่าที่โฆษณา"),
    (r"\bhev\b|ไฮบริด",
     "ไฮบริด (HEV) คือรถที่มีเครื่องยนต์น้ำมันกับมอเตอร์ไฟฟ้าช่วยกัน ไม่ต้องเสียบชาร์จ เติมน้ำมันอย่างเดียวครับ "
     "ได้เปรียบเรื่องประหยัดตอนขับในเมืองรถติด"),
    (r"\bev\b|รถไฟฟ้า",
     "EV คือรถไฟฟ้าล้วน ใช้ไฟจากแบตอย่างเดียว ต้องชาร์จครับ ค่าไฟต่อกิโลมักถูกกว่าน้ำมัน "
     "แต่ควรมีที่ชาร์จที่บ้านหรือที่ทำงานเป็นประจำ"),
    (r"adas",
     "ADAS คือระบบช่วยขับ เช่น เบรกอัตโนมัติเมื่อจะชน เตือนออกนอกเลน และปรับความเร็วตามคันหน้าครับ "
     "เป็นตัวช่วย คนขับยังต้องคุมรถเองตลอด"),
    (r"isofix|ไอโซฟิกซ์",
     "ISOFIX คือจุดยึดคาร์ซีทที่ติดกับโครงรถโดยตรง ใส่ง่ายและแน่นกว่าคาดด้วยเข็มขัดครับ "
     "ก่อนซื้อลองดูที่รถจริงว่ามีกี่ตำแหน่ง"),
)


def baht(x):
    return format(int(round(x)), ",")


def _num(text):
    m = re.match(r"(\d+(?:\.\d+)?)\s*(ล้าน|แสน|หมื่น|พัน|k|K)?", text)
    unit = {"ล้าน": 1000000, "แสน": 100000, "หมื่น": 10000, "พัน": 1000, "k": 1000, "K": 1000, None: 1}
    return int(float(m.group(1)) * unit[m.group(2)])


def no_charger(text):
    return bool(NO_CHARGER_RE.search(text or ""))


def glossary_answer(text):
    """A plain definition for "NCAP คืออะไร" and the like, else None."""
    if len(text) > 70 or not ASKS_MEANING_RE.search(text):
        return None
    low = text.lower()
    found = [a for pattern, a in GLOSSARY if re.search(pattern, low)]
    return "\n\n".join(found[:2]) or None


def money_answer(text, cars, picked, parse_price):
    """Instalment / affordability in numbers, or None when the message is not such a question.

    cars: the whole catalogue; picked: cars the user named or has open; parse_price: chat.parse_budget.
    """
    t = text.replace(",", "")
    if not MONEY_RE.search(t) or NOT_A_CALCULATION_RE.search(t):
        return None

    income = pay = down_amt = None
    down, years = cfg.FIN_DOWN, cfg.FIN_YEARS
    m = INCOME_RE.search(t)
    if m:
        income = _num(m.group(1))
        t = t[:m.start()] + " " + t[m.end():]
        if not 3000 <= income <= 3000000:
            income = None
    m = PAY_RE.search(t)
    if m:
        pay = _num(m.group(1))
        t = t[:m.start()] + " " + t[m.end():]
        if not 1000 <= pay <= 300000:
            pay = None
    m = DOWN_PCT_RE.search(t)
    if m:
        down = min(int(m.group(1)), 90) / 100.0
        t = t[:m.start()] + " " + t[m.end():]
    else:
        m = DOWN_AMT_RE.search(t)
        if m and _num(m.group(1)) >= 1000:
            down_amt = _num(m.group(1))
            t = t[:m.start()] + " " + t[m.end():]
    m = MONTHS_RE.search(t)
    if m:
        years = int(m.group(1)) // 12
    else:
        m = YEARS_RE.search(t)
        if m:
            years = int(m.group(1))

    price = parse_price(t)
    if price is not None and not 100000 <= price <= 20000000:
        price = None
    asks = bool(ASKS_AMOUNT_RE.search(t))
    if not (income or pay):
        # without a salary or a monthly figure, only a "how much is the instalment" question counts
        if not (asks and (price or picked)):
            return None

    targets = [(None, price)] if price else [(c["name"], c["price"]) for c in picked[:3]]
    lines = []
    for name, p in targets:
        d = min(down_amt / float(p), 0.9) if down_amt else down
        inst = monthly_installment(p, d, years)
        head = "%s ราคา %s บาท" % (name or "รถ", baht(p))
        line = "%s: ดาวน์ %s บาท (%d%%) ผ่อน %d งวด เดือนละประมาณ %s บาท" % (
            head, baht(p * d), round(d * 100), years * 12, baht(inst))
        if income:
            share = inst / income
            verdict = "อยู่ในเกณฑ์ผ่อนสบาย" if share <= cfg.INCOME_COMFORT else (
                "ผ่อนตึง ควรดาวน์เพิ่มหรือดูรุ่นถูกลง" if share <= cfg.INCOME_MAX else "เกินกำลังผ่อน ไม่แนะนำครับ")
            line += " = %d%% ของเงินเดือน %s" % (round(share * 100), verdict)
        lines.append(line)

    if income and not targets:
        comfy = income * cfg.INCOME_COMFORT
        limit = price_for_installment(comfy, down, years)
        lines.append("เงินเดือน %s บาท ค่างวดที่ผ่อนสบายคือไม่เกินราว %s บาทต่อเดือน (%d%% ของเงินเดือน)"
                     % (baht(income), baht(comfy), round(cfg.INCOME_COMFORT * 100)))
        lines.append("เทียบเป็นราคารถประมาณ %s บาท เมื่อดาวน์ %d%% (ราว %s บาท) ผ่อน %d งวด"
                     % (baht(round(limit, -4)), round(down * 100), baht(round(limit * down, -3)), years * 12))
        examples, brands = [], set()
        for c in sorted(cars, key=lambda c: -c["price"]):
            if c["price"] <= limit and c["brand"] not in brands:
                examples.append("%s %s บาท" % (c["name"], baht(c["price"])))
                brands.add(c["brand"])
            if len(examples) == 3:
                break
        if examples:
            lines.append("ตัวอย่างรุ่นในช่วงราคานี้ (ยังไม่ได้จัดตามการใช้งาน): " + " · ".join(examples))
    if pay and not targets:
        p = price_for_installment(pay, down, years)
        lines.append("ผ่อนเดือนละ %s บาท %d งวด ดาวน์ %d%% ได้รถราคาประมาณ %s บาท"
                     % (baht(pay), years * 12, round(down * 100), baht(round(p, -4))))
        if income:
            lines.append("ค่างวดนี้คิดเป็น %d%% ของเงินเดือน" % round(100.0 * pay / income))
    if not lines:
        return None
    lines.append("ตัวเลขประมาณการ คิดดอกเบี้ยคงที่สมมติ %g%% ต่อปี ยังไม่รวมประกัน ค่าน้ำมัน/ค่าไฟ และหนี้อื่น "
                 "อัตราจริงขึ้นกับไฟแนนซ์และเครดิตของแต่ละคนครับ" % (cfg.FIN_FLAT_RATE * 100))
    return "\n".join(lines)
