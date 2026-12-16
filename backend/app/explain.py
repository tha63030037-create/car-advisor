# -*- coding: utf-8 -*-
"""
Salesperson-style explanation of the top 3 (IS spec 5.4).

The ranking is recomputed here from the criteria, so the text can only talk about
cars the matching engine actually picked. The LLM gets those 3 cars' database
fields and nothing else; its answer is rejected if it names a car outside the top 3
or leaves one of them out. Without a key, or when the LLM output fails the check,
a template built from the same numbers is returned, so the page never goes blank.
"""
import json
import re
from typing import Any, Dict, List, Optional, Tuple
from pydantic import BaseModel, Field

from app import llm_cache
from app import matching_config as match_cfg
from app.chat import PERSONA, _call_llm, pick_provider
from app.database import CARS
from app.matching import CARS_V2, Criteria, annual_cost, recommend, safety_warning, score_specific_cars, verified
cfg = match_cfg

EXPLAIN_PROMPT = PERSONA + """

ตอนนี้คุณกำลังอธิบายผลการจับคู่ให้ลูกค้าฟัง คุณจะได้รับ: เงื่อนไขของลูกค้า และรถ 3 คันพร้อมข้อมูลจากฐานข้อมูลและคะแนนรายเกณฑ์ เรียงตามอันดับแล้ว

สิ่งที่ต้องเขียน
- แต่ละคันขึ้นบรรทัดใหม่ด้วย "อันดับ N <ชื่อรุ่นตามที่ให้มา>" แล้วตามด้วย 2 ประโยคสั้นๆ เท่านั้น
  ประโยคที่ 1: จุดเด่น 1–2 ข้อที่ตรงกับสิ่งที่ลูกค้าบอก
  ประโยคที่ 2: ข้อที่ต้องแลก 1 ข้อ ขึ้นต้นด้วย "ข้อแลกคือ"
- ตัวอย่างที่ดี: "อันดับ 1 <ชื่อรุ่น>\nตัวรถยาว 4,310 มม. จอดในที่แคบง่าย และมี ISOFIX สำหรับเบาะเด็กครับ ข้อแลกคือค่าใช้จ่ายต่อปีมากกว่าอันดับ 3 ครับ"
- เรื่องงบ ให้ใช้ budget_status ของคันนั้นตามที่ให้มาเท่านั้น: ถ้าบอกว่าอยู่ในงบ ห้ามพูดว่าเกินงบหรือต้องขยายงบ (budget_stretch คือเพดานที่ลูกค้ายอมเกินได้ ไม่ได้แปลว่ารถเกินงบ) ถ้าเกินงบ ให้บอกตามตัวเลขใน budget_status และบอกว่าได้อะไรเพิ่มมา
- การเทียบกับอันดับ 1 (แพงกว่า/ถูกกว่า, ยาวกว่า/สั้นกว่า, ค่าใช้จ่ายต่อปีมากกว่า/น้อยกว่า) ให้ใช้ประโยคใน vs_rank1 ห้ามคำนวณส่วนต่างเอง
- คำว่า "ที่สุด" ในกลุ่ม 3 คัน (ถูกที่สุด สั้นที่สุด ประหยัดที่สุด) ให้ใช้ตาม group_facts เท่านั้น
- ถ้าคันใดมี safety_warning ต้องบอกลูกค้าเรื่องผลทดสอบชนนั้นตรง ๆ ในเหตุผลของคันนั้น
- ห้ามอนุมานต่อจากตัวเลข เช่น รถยาวกว่าไม่ได้แปลว่าห้องโดยสารกว้างกว่า และห้ามพูดถึงพื้นที่เก็บของ ความกว้างภายใน หรือความนุ่มนวล ถ้าข้อมูลไม่ได้บอกไว้ตรงๆ
- "งบ" หมายถึงงบของลูกค้าเท่านั้น ห้ามเรียกราคารถว่างบ
- รถไฟฟ้าให้เรียก "ค่าไฟ" ไม่ใช่ "ค่าน้ำมัน" ให้ดู energy_label ของแต่ละคัน: ไฮบริดและ e-Power เติมน้ำมันเท่านั้น ห้ามเรียกว่าค่าไฟ แม้ชื่อรุ่นจะมีคำว่า e-Power
- ระบบช่วยขับขี่ (ADAS) และค่าที่อยู่ใน estimated_fields ห้ามบอกว่า "มี" หรือ "ไม่มี" ให้บอกว่ายังไม่ยืนยัน และห้ามนำไปเป็นจุดเด่นหรือข้อแลก
- ไม่ต้องเขียนย่อหน้าสรุปค่าใช้จ่ายต่อปีของทั้ง 3 คัน ระบบจะต่อท้ายให้เอง

กติกา
- ใช้เฉพาะตัวเลขและคุณสมบัติที่อยู่ในข้อมูลที่ส่งมา ห้ามใช้ความรู้อื่นเกี่ยวกับรถรุ่นนั้น
- ห้ามเทียบกับรถนอกข้อมูล เช่น "รถเบนซินทั่วไป" ถ้าไม่มีข้อแลกจากข้อมูล ไม่ต้องเขียนประโยค "ข้อแลกคือ"
- เขียนภาษาไทยทั้งหมด ยกเว้นชื่อรุ่นรถและคำย่อ เช่น ISOFIX, EV, NCAP (ห้ามใช้คำอังกฤษอย่าง cargo, trunk)
- ค่าที่อยู่ใน estimated_fields ต้องบอกว่าเป็นค่าประมาณ
- ห้ามเปลี่ยนลำดับของรถ และห้ามพูดถึงรถรุ่นอื่นนอกจาก 3 คันนี้
- ห้ามพูดเรื่องไฟแนนซ์
- เขียนราคาและตัวเลขเป็นตัวเลขอารบิกพร้อมจุลภาค เช่น 1,399,000 บาท ห้ามเขียนเป็นคำอ่าน
- ถ้ามีรถน้อยกว่า 3 คัน ให้อธิบายเท่าที่มี ไม่ต้องขอโทษ
- ถ้ามี evidence (หลักฐานจาก GraphRAG) ให้ใส่รหัสหลักฐานต่อท้ายประโยคที่ใช้ข้อมูลนั้น เช่น [S3] ใช้เฉพาะรหัสที่ให้มา
- ตอบเป็นข้อความธรรมดา ไม่ใช้ markdown ไม่เกิน 130 คำ ไม่ต้องมีคำนำหรือคำสรุปท้าย"""

ALL_NAMES = sorted({c["name"] for c in CARS}, key=len, reverse=True)


def _baht(n):
    return format(int(round(n)), ",")


# estimated values a reply may actually talk about; the other field names only cost tokens
_MENTIONABLE = ("length_mm", "cargo_l", "ground_clearance_mm", "drivetrain", "isofix", "doors",
                "maintenance_5y_thb", "economy", "seats", "adas")


def _mentioned(fields):
    return [f for f in fields or [] if f in _MENTIONABLE]


def _compact(d):
    return {k: v for k, v in d.items() if v not in (None, [], {}, "")}


def _facts(r: Dict[str, Any]) -> Dict[str, Any]:
    """Only the fields the explanation may use."""
    return {
        "rank": r["rank"], "name": r["name"], "price": r["price"], "match_pct": round(r["score"]),
        "fuel": r.get("fuelType"), "seats": r.get("seats"),
        "criteria_scores_0_100": {cfg.CRITERIA_TH[k]: (None if v is None else round(v * 100))
                                  for k, v in r["criteria"].items()},
        "best_at": [t["label"] for t in r["top_criteria"]],
        "over_budget": r["over_budget"],
        "crash_test": r.get("crash_test"),
        "safety_warning": r.get("safety_warning"),
        "annual_cost": r["annual_cost"],
        "lifestyle": [{"lifestyle": l["label"], "has": l["has"], "missing": l["missing"]}
                      for l in r["lifestyle_detail"]],
        "estimated_fields": _mentioned(r["estimated_fields"]),
        "length_mm": r.get("length_mm"),
        "energy_cost_baht_per_km": _per_km(r),
        "energy_label": _energy_label(r),
    }


# ------------------------------------------------ precomputed comparisons (LLM must not do arithmetic)
def _budget_status(r, budget):
    diff = r["price"] - budget
    if diff > 0:
        return "เกินงบ %s บาท (%d%% ของงบ %s บาท)" % (_baht(diff), round(100.0 * diff / budget), _baht(budget))
    if diff < 0:
        return "อยู่ในงบ ต่ำกว่างบ %s บาท" % _baht(-diff)
    return "อยู่ในงบ ราคาเท่ากับงบพอดี"


def _vs_first(r, first):
    """Thai sentences comparing a car with the rank-1 car, computed here so the model only words them."""
    if r is first:
        return []
    out = []
    d = r["price"] - first["price"]
    out.append("ราคาเท่ากับอันดับ 1" if d == 0 else
               "ราคา%sอันดับ 1 อยู่ %s บาท" % ("แพงกว่า" if d > 0 else "ถูกกว่า", _baht(abs(d))))
    la, lb = r.get("length_mm"), first.get("length_mm")
    if la and lb:
        dl = la - lb
        out.append("ความยาวเท่ากับอันดับ 1" if dl == 0 else
                   "ตัวรถ%sอันดับ 1 อยู่ %s มม. (%s มม. เทียบกับ %s มม.)"
                   % ("ยาวกว่า" if dl > 0 else "สั้นกว่า", _baht(abs(dl)), _baht(la), _baht(lb)))
    ca, cb = (r.get("annual_cost") or {}).get("total"), (first.get("annual_cost") or {}).get("total")
    if ca and cb:
        dc = ca - cb
        out.append("ค่าใช้จ่ายต่อปีเท่ากับอันดับ 1" if dc == 0 else
                   "ค่าใช้จ่ายต่อปี%sอันดับ 1 อยู่ %s บาท" % ("มากกว่า" if dc > 0 else "น้อยกว่า", _baht(abs(dc))))
    ka, kb = _per_km(r), _per_km(first)
    if ka and kb:
        out.append("ค่าพลังงานต่อ กม. เท่ากับอันดับ 1" if ka == kb else
                   "ค่าพลังงานต่อ กม. %sอันดับ 1 (%.2f เทียบกับ %.2f บาท/กม.)" % ("สูงกว่า" if ka > kb else "ต่ำกว่า", ka, kb))
    return out


def _energy_label(r):
    """How to name the running cost: only EVs (and plug-ins rated in km/kWh) run on electricity."""
    car = next((c for c in CARS_V2 if c["id"] == r.get("id")), None) or {}
    if car.get("fuelType") == "ev" or car.get("economy_unit") == "km/kWh":
        return "ค่าไฟ"
    return "ค่าน้ำมัน (เติมน้ำมันเท่านั้น ไม่ใช่ค่าไฟ)"


def _per_km(r):
    """Energy cost in baht per km (fuel or electricity), from the official economy figure."""
    econ = r.get("economy")
    if not econ:
        return None
    if r.get("fuelType") == "ev" or r.get("economy_unit") == "km/kWh":
        unit_price = cfg.EV_PRICE_THB_PER_KWH
    else:
        unit_price = cfg.FUEL_PRICE_THB.get(r.get("fuelType"))
    return round(unit_price / float(econ), 2) if unit_price else None


def _lowest(top, key):
    vals = [(key(r), r["name"]) for r in top if key(r)]
    if not vals:
        return []
    low = min(v for v, _ in vals)
    return [n for v, n in vals if v == low]


def _group_facts(top):
    facts = {}
    for label, key in (("ราคาถูกที่สุด", lambda r: r["price"]),
                       ("ค่าใช้จ่ายต่อปีน้อยที่สุด", lambda r: (r.get("annual_cost") or {}).get("total")),
                       ("ตัวรถสั้นที่สุด", lambda r: r.get("length_mm")),
                       ("ค่าน้ำมันหรือค่าไฟต่อ กม. ต่ำที่สุด", _per_km)):
        names = _lowest(top, key)
        if names:
            facts[label] = " และ ".join(names)
    return facts


def _electric_only(r):
    """Plug-in / range-extender rated in km/kWh: the running cost counts no fuel at all."""
    car = next((c for c in CARS_V2 if c["id"] == r.get("id")), None)
    return bool(car) and car["fuelType"] != "ev" and car.get("economy_unit") == "km/kWh"


def _cost_line(top):
    costs = [r for r in top if r["annual_cost"]]
    if not costs:
        return ""
    cheap = " และ ".join(_lowest(costs, lambda r: r["annual_cost"]["total"]))
    line = " · ".join("%s ~%s บาท/ปี%s" % (r["name"], _baht(r["annual_cost"]["total"]),
                                          " (เฉพาะตอนใช้ไฟ ไม่รวมน้ำมัน)" if _electric_only(r) else "")
                      for r in costs)
    return "ค่าใช้จ่ายต่อปี (พลังงาน + บำรุงรักษา): %s — %s ประหยัดที่สุดครับ" % (line, cheap)


_NUM_RE = re.compile(r"\d[\d,]*(?:\.\d+)?")
_OVER_CLAIM_RE = re.compile(r"(?<!ไม่)(?<!ไม่ได้)(?:เกินงบ|ขยายงบ|เงินส่วนเกิน|เกิน\s*[\d,]{5,}\s*บาท)|งบ(?:ประมาณ)?[^\n]{0,25}(?:ต้องขยาย|บานปลาย)")
_OVER_WORD_RE = re.compile(r"ต้องขยาย|ขยายงบ|เกินงบ|บานปลาย|เงินส่วนเกิน|เกิน")
_DENIED_RE = re.compile(r"(?:ไม่|ไม่ได้|ไม่ต้อง|ไม่จำเป็น(?:ต้อง)?|ไม่มีทาง|ไม่ถึงกับต้อง|ไม่ทำให้)\s*(?:ต้อง)?\s*(?:ใช้|จ่าย)?\s*$")


def _over_claims(text):
    """Where the text says a car costs more than the budget. "ไม่ต้องขยายงบ" says the opposite."""
    out = []
    for m in _OVER_CLAIM_RE.finditer(text):
        word = list(_OVER_WORD_RE.finditer(m.group(0)))
        start = m.start() + (word[-1].start() if word else 0)
        if not _DENIED_RE.search(text[:start]):
            out.append(m)
    return out


_STARS_RE = re.compile(r"(\d)\s*ดาว")
# "น้อยกว่า 948 บาท": a whole-baht difference, not a per-km figure
_DIFF_RE = re.compile(r"(?:น้อย|มาก|แพง|ถูก|สูง|ต่ำ|ประหยัด)กว่า(?:อันดับ\s*\d|อยู่|ถึง|ราว|ประมาณ|\s)*?"
                      r"(\d[\d,]*)(?![\d,]|\.\d)\s*บาท(?!\s*(?:/|ต่อ))")


def _tiny_differences(text, top):
    """A difference of a few baht that no two cars have: the model lost part of the real number."""
    real = set()
    for key in (lambda r: r["price"], lambda r: (r.get("annual_cost") or {}).get("total")):
        vals = [key(r) for r in top if key(r) is not None]
        real.update(abs(a - b) for a in vals for b in vals)
    return ["ส่วนต่าง %s บาท ไม่ตรงกับข้อมูล ให้ใช้ตัวเลขใน vs_rank1" % m.group(1)
            for m in _DIFF_RE.finditer(text)
            if int(m.group(1).replace(",", "")) < 100 and int(m.group(1).replace(",", "")) not in real]
_COMPARE_LEN_RE = re.compile(r"(?:(ยาว)|(สั้น))กว่า")
_SHORTER_RE = re.compile(r"(?:สั้น|เล็ก)กว่า")
_LONGER_RE = re.compile(r"(?:ยาว|ใหญ่)กว่า")
_LENGTH_WORD_RE = re.compile(r"ยาว|มม|ตัวรถ|ขนาด")
_LOWEST_RE = re.compile(r"(?:ต่ำ|ถูก|ประหยัด|น้อย)(?:ที่)?สุด")
_PER_KM_RE = re.compile(r"ต่อ\s*(?:กม|กิโล)|/\s*กม")
_KM_NUM_RE = re.compile(r"(\d+(?:\.\d+)?)\s*บาท\s*(?:/|ต่อ)\s*(?:กม|กิโล)")


_NAMED_AFTER_RE = re.compile(r"\s*(?:คือ|ได้แก่|เป็นของ)\s*")


_METRIC_RES = (("per_km", re.compile(r"ต่อ\s*(?:กม|กิโล)|/\s*กม")),
               ("yearly", re.compile(r"ต่อปี|รายปี|/\s*ปี")),
               ("price", re.compile(r"ราคา")),
               ("other", re.compile(r"ยาว|สั้น|กว้าง|แรงม้า|กำลัง|ท้าย|ใต้ท้อง|ระยะ|ที่นั่ง|ประกัน")))


def _claim_metric(lead, claim):
    """per_km / yearly / price / other / None: the keyword nearest before a "lowest" claim."""
    best, pos = None, -1
    for name, rx in _METRIC_RES:
        for m in rx.finditer(lead):
            if m.end() > pos:
                best, pos = name, m.end()
    if best is None and claim.startswith("ถูก"):
        return "price"
    return best


def _numbers_before_per_km(sent):
    return [float(x) for x in _KM_NUM_RE.findall(sent)]


_EN_WORDS = {"พื้นที่ cargo": "พื้นที่ท้ายรถ", "cargo": "พื้นที่ท้ายรถ", "trunk": "ท้ายรถ", "boot space": "พื้นที่ท้ายรถ"}


def _numbers(s):
    out = set()
    for m in _NUM_RE.findall(s or ""):
        try:
            out.add(float(m.replace(",", "")))
        except ValueError:
            pass
    return out


def _segments(text, top):
    """Split the reply into one chunk per car, keyed by rank ("อันดับ N ...")."""
    # a rank header is "อันดับ N <car name>"; "แพงกว่าอันดับ 1 อยู่ ..." inside a paragraph is not
    names = [re.escape(r["name"]) for r in top]
    head = re.compile(r"อันดับ\s*(\d)\s*(?:คือ|ได้แก่|:)?\s*(?=" + "|".join(names) + ")") if names else None
    marks = [(m.start(), int(m.group(1))) for m in head.finditer(text)] if head else []
    segs = {}
    for i, (pos, rank) in enumerate(marks):
        end = marks[i + 1][0] if i + 1 < len(marks) else len(text)
        if rank not in segs:
            segs[rank] = text[pos:end]
    return segs


def _sentences(s):
    # a "." right after a Thai letter or digit is an abbreviation ("กม.", "มม.") or a decimal, not a sentence end
    return [x for x in re.split(r"(?<=ครับ)|(?<=ค่ะ)|\n|(?<![\u0E00-\u0E7F0-9])\.", s) if x and x.strip()]


def _valid_stars(r):
    vals = {r.get("crash_stars"), r.get("asean_ncap_stars")}
    vals.update(t.get("stars") for t in (r.get("crash_tests") or []) if isinstance(t, dict))
    return {int(v) for v in vals if v}


# "สูงกว่ารถเบนซินทั่วไป": the data holds only the cars being shown, so this is never grounded
_OUTSIDE_RE = re.compile(r"กว่า\s*(?:รถ|คัน|รุ่น)[^\s,.]{0,20}?(?:ทั่วไป|ในตลาด)"
                         r"|กว่า\s*รถ(?:ยนต์)?\s*(?:เบนซิน|ดีเซล|น้ำมัน|สันดาป)")


def _claim_problems(chunks, top, budget):
    """Checks tied to the car a sentence talks about; works with or without "อันดับ N" paragraphs."""
    problems = []
    by_name = {r["name"]: r for r in top}
    names = sorted(by_name, key=len, reverse=True)
    if not names:
        return problems
    name_re = re.compile("|".join(re.escape(n) for n in names))
    for owner, chunk in chunks:
        for sent in _sentences(chunk):
            found = [(m.start(), m.group(0)) for m in name_re.finditer(sent)]

            def subject(pos):
                before = [n for i, n in found if i < pos]
                return by_name.get(before[-1] if before else owner)

            for m in _STARS_RE.finditer(sent):
                r = subject(m.start())
                if r and int(m.group(1)) not in _valid_stars(r):
                    have = ", ".join(str(v) for v in sorted(_valid_stars(r)))
                    problems.append("%s %s ห้ามบอกว่าได้ %s ดาว"
                                    % (r["name"], ("มีผลชน " + have + " ดาว") if have else "ยังไม่มีผลทดสอบชน", m.group(1)))
            if budget:
                for m in _over_claims(sent):
                    r = subject(m.start())
                    if r and r["price"] <= budget:
                        problems.append("%s ราคา %s บาท อยู่ในงบ %s บาท ห้ามบอกว่าเกินงบหรือต้องขยายงบ"
                                        % (r["name"], _baht(r["price"]), _baht(budget)))
            for m in _COMPARE_LEN_RE.finditer(sent):  # "A ... ยาวกว่า B": check only when both cars are clear
                a = subject(m.start())
                after = [n for i, n in found if i >= m.end()]
                b = by_name.get(after[0]) if after else None
                if a and b and a is not b and a.get("length_mm") and b.get("length_mm"):
                    wrong = a["length_mm"] <= b["length_mm"] if m.group(1) else a["length_mm"] >= b["length_mm"]
                    if wrong:
                        problems.append("%s ยาว %s มม. ส่วน %s ยาว %s มม. เทียบความยาวผิดด้าน"
                                        % (a["name"], _baht(a["length_mm"]), b["name"], _baht(b["length_mm"])))
    return problems


def explain_problems(text: str, top: List[Dict[str, Any]], budget: int, allowed_numbers=None) -> List[str]:
    """Factual checks on the model's wording. Returns what is wrong, in Thai, so the model can retry."""
    problems = []
    by_rank = {r["rank"]: r for r in top if r.get("rank")}
    first = by_rank.get(1)
    segs = _segments(text, top)
    for rank, seg in segs.items():
        r = by_rank.get(rank)
        if not r:
            continue
        if budget and r["price"] <= budget and _over_claims(seg):
            problems.append("%s ราคา %s บาท อยู่ในงบ %s บาท ห้ามบอกว่าเกินงบหรือต้องขยายงบ"
                            % (r["name"], _baht(r["price"]), _baht(budget)))
        if first is not None and r is not first and r.get("length_mm") and first.get("length_mm"):
            for sent in _sentences(seg):
                if not _LENGTH_WORD_RE.search(sent):
                    continue
                if _SHORTER_RE.search(sent) and r["length_mm"] > first["length_mm"]:
                    problems.append("%s ยาว %s มม. ซึ่งยาวกว่าอันดับ 1 (%s มม.) ห้ามบอกว่าสั้นหรือเล็กกว่า"
                                    % (r["name"], _baht(r["length_mm"]), _baht(first["length_mm"])))
                    break
                if _LONGER_RE.search(sent) and r["length_mm"] < first["length_mm"]:
                    problems.append("%s ยาว %s มม. ซึ่งสั้นกว่าอันดับ 1 (%s มม.) ห้ามบอกว่ายาวหรือใหญ่กว่า"
                                    % (r["name"], _baht(r["length_mm"]), _baht(first["length_mm"])))
                    break
    names = sorted((r["name"] for r in top), key=len, reverse=True)
    cheapest_cost = set(_lowest(top, lambda r: (r.get("annual_cost") or {}).get("total")))
    in_budget = [r for r in top if budget and r["price"] <= budget]
    cheapest_cost_in_budget = set(_lowest(in_budget, lambda r: (r.get("annual_cost") or {}).get("total")))
    cheapest_price = set(_lowest(top, lambda r: r["price"]))
    cheapest_km = set(_lowest(top, _per_km))
    km_values = [v for v in (_per_km(r) for r in top) if v]
    # sentences with the car they talk about: the first car named in the sentence, else the car of its paragraph
    chunks = [(by_rank[k]["name"] if k in by_rank else None, seg) for k, seg in segs.items()] or [(None, text)]
    # longest names first in one pattern, so "Toyota Yaris" is not read inside "Toyota Yaris Cross"
    name_re = re.compile("|".join(re.escape(n) for n in names)) if names else None
    for owner, chunk in chunks:
        for sent in _sentences(chunk):
            per_km = bool(_PER_KM_RE.search(sent))
            if per_km and km_values:
                for v in _numbers_before_per_km(sent):
                    if all(abs(v - k) > 0.02 for k in km_values):
                        problems.append("ค่าพลังงาน %.2f บาท/กม. ไม่ตรงกับข้อมูล (มีแค่ %s)"
                                        % (v, ", ".join("%.2f" % k for k in km_values)))
            found = [(m.start(), m.group(0)) for m in name_re.finditer(sent)] if name_re else []
            for m in _LOWEST_RE.finditer(sent):
                lead = sent[max(0, m.start() - 30):m.start()]
                if "คะแนน" in lead:  # "คะแนนการใช้งานต่ำสุด" is about a score, not a cost
                    continue
                after = _NAMED_AFTER_RE.match(sent[m.end():])
                car = None
                if after and name_re:
                    hit = name_re.match(sent[m.end() + after.end():])
                    car = hit.group(0) if hit else None
                if not car:  # the car named closest before the claim, else the paragraph's car
                    before = [n for i, n in found if i < m.start()]
                    car = before[-1] if before else owner
                if not car:
                    continue
                # what is "lowest" is decided by the words closest before the claim, not by
                # anything else the sentence happens to mention
                metric = _claim_metric(lead, m.group(0))
                if metric == "per_km":
                    if cheapest_km and car not in cheapest_km:
                        problems.append("ค่าน้ำมันหรือค่าไฟต่อ กม. ต่ำที่สุดคือ %s ไม่ใช่ %s"
                                        % (" และ ".join(sorted(cheapest_km)), car))
                elif metric == "yearly":
                    ok = cheapest_cost_in_budget if "ในงบ" in sent else cheapest_cost
                    if ok and car not in ok:
                        problems.append("ค่าใช้จ่ายต่อปีน้อยที่สุดคือ %s ไม่ใช่ %s" % (" และ ".join(sorted(ok)), car))
                elif metric == "price" and car not in cheapest_price:
                    problems.append("ราคาถูกที่สุดคือ %s ไม่ใช่ %s" % (" และ ".join(sorted(cheapest_price)), car))
    problems += _claim_problems(chunks, top, budget)
    problems += _tiny_differences(text, top)
    if _OUTSIDE_RE.search(text):
        problems.append("ห้ามเทียบกับรถที่ไม่มีในข้อมูล เช่น รถทั่วไปหรือรถเบนซินในตลาด")
    if allowed_numbers is not None:
        bad = sorted({n for n in _numbers(text) if n >= 1000 and n not in allowed_numbers
                      and not (2000 <= n <= 2100 or 2500 <= n <= 2600)})
        if bad:
            problems.append("ตัวเลขเหล่านี้ไม่มีในข้อมูลที่ให้ไป ห้ามคำนวณหรือแต่งเอง: %s"
                            % ", ".join(_baht(b) for b in bad[:5]))
    return list(dict.fromkeys(problems))


_FIELDS = ("group_facts|vs_rank1|budget_status|safety_warning|estimated_fields|annual_cost|"
           "energy_cost_baht_per_km|close_call|choose_by|score_behind|max_gap_pct|match_pct|price_score|fit_score|criteria_scores_0_100|over_budget|crash_test")


def _clean_reply(text):
    # models write car names with no-break spaces / hyphens ("BYD\u202fAtto\u202f2", "D\u2011Max"),
    # which then fail the name check
    text = re.sub(r"[\u00a0\u2000-\u200a\u202f]", " ", text)
    text = re.sub(r"[\u2010-\u2012]", "-", text)
    text = re.sub(r"[\u200b-\u200f\u2060\ufeff]", "", text)
    # field names the model sometimes cites as if they were sources, e.g. "[vs_rank1]"
    text = re.sub(r"\[\s*(S\d+)\s*\]", r"[\1]", text)  # "[ S1 ]" -> "[S1]"
    text = re.sub(r"\s*\[(?!S\d+\])\s*[A-Za-z_][\w ]{0,30}\]", "", text)
    # names of the data fields, which the model sometimes quotes to the customer
    text = re.sub(r"\s*[\(（][^\(\)（）]{0,20}\b(?:%s)\b[^\(\)（）]{0,20}[\)）]" % _FIELDS, "", text)
    text = re.sub(r"\s*(?:ตาม|จาก)(?:ข้อมูล)?\s*\b(?:%s)\b" % _FIELDS, "", text)
    text = re.sub(r"\s*\b(?:%s)\b" % _FIELDS, "", text)
    text = re.sub(r"(?<=\S) {2,}", " ", text)
    for en, th in _EN_WORDS.items():
        text = re.sub(r"\b" + re.escape(en) + r"\b", th, text, flags=re.I)
    return text


def _weakness(r):
    if r.get("safety_warning"):
        return r["safety_warning"]
    if r["over_budget"]:
        return "ราคาเกินงบ %s" % r["over_budget"]["label"].replace("เกินงบ ", "")
    for l in r["lifestyle_detail"]:
        if l["missing"]:
            return "ยังไม่มี %s สำหรับ%s" % (", ".join(l["missing"][:2]), l["label"])
    scored = [(v, k) for k, v in r["criteria"].items() if v is not None]
    if scored:
        v, k = min(scored)
        if v >= 1:
            return "ไม่พบข้อด้อยจากเกณฑ์ที่ให้คะแนน"
        return "คะแนน%sต่ำสุดในทุกเกณฑ์ของคันนี้ (%d/100)" % (cfg.CRITERIA_TH[k], round(v * 100))
    return "ข้อมูลบางส่วนยังไม่ครบ"


def template_text(top: List[Dict[str, Any]]) -> str:
    parts = []
    for r in top:
        s = "อันดับ %d %s เข้ากับคุณ %d%% ราคา %s บาท" % (r["rank"], r["name"], round(r["score"]), _baht(r["price"]))
        if r["top_criteria"]:
            s += " เด่นเรื่อง" + " และ".join(t["label"] for t in r["top_criteria"])
        s += " ข้อที่ต้องรู้: " + _weakness(r)
        if r["estimated_fields"]:
            s += " (ข้อมูลบางส่วนเป็นค่าประมาณ)"
        parts.append(s + " ครับ")
    cost = _cost_line(top)
    if cost:
        parts.append(cost)
    return "\n\n".join(parts)


def text_is_grounded(text: str, top: List[Dict[str, Any]]) -> bool:
    """Every top-3 name appears, and no other car in the database is named."""
    allowed = {r["name"] for r in top}
    if not all(n in text for n in allowed):
        return False
    # longest names first, so "Toyota Hilux Travo Standard Cab" is not read as the allowed "Toyota Hilux Travo"
    rest = text
    for n in sorted(set(ALL_NAMES) | allowed, key=len, reverse=True):
        if n not in rest:
            continue
        if n not in allowed and len(n) >= 6:
            return False
        rest = rest.replace(n, " ")
    return True


def near_miss_text(res) -> str:
    """Deterministic note added when fewer than 3 cars pass: what was left out and why."""
    pref = [n["text"] + " ครับ" for n in res.get("preference_notes") or []]
    if not res.get("too_few_results"):
        return "\n\n".join(pref)
    n = res["passed_filters"]
    lines = ["มีรถผ่านเงื่อนไขของคุณ %d คันครับ" % n if n else "ยังไม่มีรถที่ผ่านเงื่อนไขของคุณครับ"]
    if res.get("near_misses"):
        lines.append("รุ่นที่เกือบเข้าเงื่อนไข: " + " · ".join(
            "%s %s บาท (%s)" % (m["name"], _baht(m["price"]), m["reason"]) for m in res["near_misses"][:3]))
    top = (res.get("filter_impact") or [{}])[0]
    if top.get("label"):
        lines.append("เงื่อนไขที่ตัดรถออกมากที่สุดคือ %s ถ้าผ่อนข้อนี้จะเห็นตัวเลือกมากขึ้นครับ" % top["label"])
    lines += pref
    return "\n\n".join(lines)


# ------------------------------------------------ last resort: cut the wrong part, keep the rest
_UNIT_SEP_RE = re.compile(r"(\n|(?<=ครับ)|(?<=ค่ะ)|(?<![\u0E00-\u0E7F0-9])\.(?=\s)|, | แต่ )")


def _emptied(text, header, names):
    """Cars this text mentions by heading or bullet with nothing said about them."""
    heads = list(header.finditer(text))
    empty = set()
    for i, m in enumerate(heads):
        body = text[m.end():heads[i + 1].start() if i + 1 < len(heads) else len(text)]
        body = re.sub(r"^[ \t:\-–]*\n?", "", body).split("\n\n")[0]
        if not body.strip():
            empty.add(m.group(0).strip())
    bare = re.compile(r"[\s\-–•·:,.\d)]*(?:%s)[\s\-–:,.]*" % "|".join(map(re.escape, names)))
    lines = text.split("\n")
    for i, line in enumerate(lines):
        if bare.fullmatch(line) and not header.match(line) and (i + 1 == len(lines) or not lines[i + 1].strip()):
            empty.add(line.strip())
    return empty


def drop_wrong_parts(text, allowed, check, max_cuts=4):
    """
    Remove the sentences or clauses that make `check` fail, one at a time. Returns (text, removed),
    or (None, removed) when that cannot be done without losing a car or most of the reply.
    """
    names = sorted((r["name"] for r in allowed), key=len, reverse=True)
    header = re.compile(r"\s*อันดับ\s*\d\s*(?:คือ|ได้แก่|:)?\s*(?:%s)" % "|".join(map(re.escape, names)))
    parts = _UNIT_SEP_RE.split(text)  # units at even positions, separators at odd ones
    removed = []
    problems = check(text)
    while problems and len(removed) < max_cuts:
        best = None
        for i in range(0, len(parts), 2):
            unit = parts[i]
            if not unit.strip():
                continue
            h = header.match(unit)
            keep = h.group(0) if h else ""  # a rank heading stays, only what it says goes
            if keep == unit:
                continue
            trial = parts[:i] + [keep] + parts[i + 1:]
            left = check("".join(trial))
            if len(left) < len(problems) and (best is None or (len(left), len(unit)) < best[0]):
                best = ((len(left), len(unit)), trial, left, unit)
        if best is None:
            break
        _, parts, problems, unit = best
        removed.append(unit.strip())
    out = "".join(parts)
    out = re.sub(r"(?:, )+(?=, )", "", out)
    out = re.sub(r"(?m)^[ \t]*, |, [ \t]*$", "", out)
    out = re.sub(r"\n{3,}", "\n\n", out).strip()
    if (problems or check(out) or not text_is_grounded(out, allowed) or len(out) < 0.5 * len(text)
            or _emptied(out, header, names) - _emptied(text, header, names)):
        return None, removed
    return out, removed


def _run_llm_grounded(prompt: str, payload: Dict[str, Any], allowed: List[Dict[str, Any]], g: Any,
                      check=None, retries: int = 1):
    """Call LLM and accept the reply only when it names every allowed car and invents none.

    `check(text) -> [problems]` adds factual checks; on a failure the model gets one retry with
    the problems listed, and if that still fails the caller falls back to the template.
    """
    from app.chat import _cited_sources, _keep_known_citations
    provider, key = pick_provider()
    if not provider:
        return None, None, None
    content = json.dumps(payload, ensure_ascii=False)
    cache_key = llm_cache.key_for(prompt, content)
    hit = llm_cache.get(cache_key)
    if hit:
        hit = (_clean_reply(hit[0]), hit[1])
    if hit and text_is_grounded(hit[0], allowed) and not (check(hit[0]) if check else []):
        text = _keep_known_citations(hit[0], g)
        return text, hit[1], _cited_sources(text, g)
    msgs = [{"role": "user", "content": content}]

    def accept(text):
        llm_cache.put(cache_key, text, "llm:" + provider)
        text = _keep_known_citations(text, g)
        return text, "llm:" + provider, _cited_sources(text, g)

    candidate = None  # the latest reply that names the right cars but has a wrong fact
    for attempt in range(retries + 1):
        try:
            text = _call_llm(provider, key, prompt, msgs).strip()
        except Exception as e:
            print("[explain] LLM failed:", repr(e)[:400])
            break
        text = re.sub(r"[*#`]", "", text)
        # small models sometimes emit a stray glyph from another script inside Thai words
        text = re.sub(r"[^\u0000-\u024F\u0E00-\u0E7F\u2000-\u206F\u20AC\u0E3F]", "", text)[:2500]
        text = _clean_reply(text)
        if not text:
            break
        if not text_is_grounded(text, allowed):
            print("[explain] names missing from reply:", [r["name"] for r in allowed if r["name"] not in text],
                  "| start:", ascii(text[:160]))
            problems = ["ต้องเขียนชื่อรุ่นเต็มตามที่ให้มาให้ครบทุกคัน (%s) และห้ามพูดถึงรถรุ่นอื่น"
                        % ", ".join(r["name"] for r in allowed)]
        else:
            problems = check(text) if check else []
            if not problems:
                return accept(text)
            candidate = text
        print("[explain] LLM text failed the fact check:", problems[:3])
        msgs = msgs + [{"role": "assistant", "content": text},
                       {"role": "user", "content": "คำตอบมีข้อผิดพลาด แก้แล้วเขียนใหม่ทั้งหมด:\n- " + "\n- ".join(problems)}]
    if candidate:
        trimmed, removed = drop_wrong_parts(candidate, allowed, check)
        print("[explain] cut from the reply:" if trimmed else "[explain] could not cut, using template:",
              " || ".join(removed)[:900])
        if trimmed:
            return accept(trimmed)
    return None, None, None


def explain(criteria: Criteria) -> Dict[str, Any]:
    c = criteria.model_copy(update={"top_n": 3})
    res = recommend(c)
    top = res["results"][:3]
    note = near_miss_text(res)
    if not top:
        return {"text": note or "ยังไม่มีรถที่ผ่านเงื่อนไขครับ ลองผ่อนเงื่อนไขดูนะครับ", "engine": "template", "ids": []}
    from app.chat import _graph_context
    g = _graph_context({"lifestyles": c.lifestyles}, "", [r["id"] for r in top])
    extra = {"sources": g["sources"] if g else [], "graph_paths": g["paths"] if g else []}
    cars = []
    for r in top:
        f = _facts(r)
        f["budget_status"] = _budget_status(r, c.budget)
        f["vs_rank1"] = _vs_first(r, top[0])
        cars.append(f)
    payload = {"criteria": _compact(c.model_dump(exclude={"top_n"})), "cars": cars,
               "group_facts": _group_facts(top), "evidence": g["context"] if g else ""}
    allowed_numbers = _numbers(json.dumps(payload, ensure_ascii=False))
    check = lambda t: explain_problems(t, top, c.budget, allowed_numbers)
    text, engine, cited = _run_llm_grounded(EXPLAIN_PROMPT, payload, top, g, check=check)
    if text and engine:
        extra["sources"] = cited
        cost = _cost_line(top)
        text = text + ("\n\n" + cost if cost else "")
        return {"text": text + ("\n\n" + note if note else ""), "engine": engine, "ids": [r["id"] for r in top], **extra}
    return {"text": template_text(top) + ("\n\n" + note if note else ""), "engine": "template", "ids": [r["id"] for r in top], **extra}


# ---------------------------------------------------------------- compare AI
class CompareExplainRequest(BaseModel):
    car_ids: List[int] = Field(..., min_length=2, max_length=3)
    criteria: Optional[Criteria] = None


COMPARE_EXPLAIN_PROMPT = PERSONA + """

ตอนนี้ลูกค้ากำลังเปรียบเทียบรถ 2–3 คันด้วยตัวเอง และอยากให้คุณช่วยเปรียบเทียบและฟันธงจากข้อมูลจริงเท่านั้น

สิ่งที่ต้องเขียน
- ถ้ามี criteria (โหมดส่วนตัว): ย่อหน้าแรกฟันธงให้ชัดว่า "ถ้าเน้นโจทย์ของคุณ คันไหนคุ้ม/เหมาะที่สุด และเพราะอะไร" อิงงบประมาณและการใช้งานจริงของลูกค้า
- ถ้าไม่มี criteria (เทียบกลางๆ): ย่อหน้าแรกสรุปภาพรวมความต่างของรถกลุ่มนี้ว่าแต่ละคันเด่นสำหรับคนใช้แบบไหน โดยไม่แต่งตั้งผู้ชนะลอยๆ
- ถัดมาเทียบจุดเด่นและข้อที่ต้องแลก (trade-off) ของทุกคันที่ส่งมาให้ครบทุกชื่อรุ่น และระบุตรงๆ ถ้าคันไหนเกินงบ หรือมี safety_warning
- ปิดท้ายด้วย 1 ย่อหน้า เปรียบเทียบค่าใช้จ่ายต่อปี (พลังงาน + บำรุงรักษา) และการรับประกัน/ขนาดรถ ของทั้งกลุ่ม

กติกา
- ต้องกล่าวถึงชื่อรุ่นของรถทุกคันที่ส่งมาให้ครบ และห้ามพูดถึงรถรุ่นอื่นนอกเหนือจากนี้เด็ดขาด
- ใช้เฉพาะตัวเลขและคุณสมบัติที่อยู่ในข้อมูลที่ส่งมา ห้ามเดาเพิ่มเอง
- ค่าที่อยู่ใน estimated_fields ต้องบอกว่าเป็นค่าประมาณ
- เรื่องงบ ให้ใช้ budget_status ของคันนั้นเท่านั้น และคำว่า "ที่สุด" ให้ใช้ตาม group_facts เท่านั้น ห้ามคำนวณส่วนต่างเอง
- ห้ามพูดเรื่องไฟแนนซ์หรือการจัดอันดับความน่าเชื่อถือของดาวชนข้ามสถาบัน NCAP
- เขียนราคาและตัวเลขเป็นตัวเลขอารบิกพร้อมจุลภาค เช่น 1,399,000 บาท
- ถ้ามี evidence (หลักฐานจาก GraphRAG) ให้ใส่รหัสหลักฐานต่อท้ายประโยคที่ใช้ข้อมูลนั้น เช่น [S2] ใช้เฉพาะรหัสที่ให้มา
- ตอบเป็นข้อความธรรมดา ไม่ใช้ markdown ไม่เกิน 240 คำ
ถ้าข้อมูลมี close_call: รถเหล่านั้นสูสีกัน ห้ามฟันธงว่าคันใดดีที่สุด คุ้มที่สุด หรือเหมาะที่สุด ให้บอกว่าสูสีกัน แล้วบอกตาม choose_by ว่าคันไหนเหมาะถ้าเน้นเรื่องไหน โดยเขียนชื่อรุ่นขึ้นต้นประโยค ถ้าคันนั้น score_behind เป็น true ให้บอกด้วยว่าคะแนนตามหลังกลุ่มที่สูสี
"""


def _unpersonalized_entry(car: Dict[str, Any]) -> Dict[str, Any]:
    return {
        "id": car["id"],
        "name": car["name"],
        "brand": car["brand"],
        "price": car["price"],
        "bodyType": car["bodyType"],
        "fuelType": car["fuelType"],
        "seats": car["seats"],
        "score": None,
        "price_score": None,
        "fit_score": None,
        "criteria": {},
        "top_criteria": [],
        "over_budget": None,
        "crash_test": car.get("crash_test"),
        "safety_warning": safety_warning(car),
        "annual_cost": annual_cost(car, cfg.DEFAULT_KM_PER_YEAR),
        "lifestyle_detail": [],
        "estimated_fields": car.get("estimated", []),
        "crash_stars": car.get("crash_stars"),
        "crash_tests": car.get("crash_tests", []),
        "asean_ncap_stars": car.get("asean_ncap_stars"),
        "length_mm": car.get("length_mm"),
        "horsepower": verified(car, "horsepower", car.get("horsepower")),
        "economy": verified(car, "consumption", car.get("economy")),
        "economy_unit": car.get("economy_unit"),
        "warrantyYears": verified(car, "warranty", car.get("warrantyYears")),
        "aftersales_registrations": cfg.BRAND_REGISTRATIONS_2569.get(car["brand"]),
    }


def _compare_facts(r: Dict[str, Any], personalized: bool) -> Dict[str, Any]:
    out: Dict[str, Any] = {
        "id": r["id"],
        "name": r["name"],
        "price": r["price"],
        "fuel": r.get("fuelType"),
        "body": r.get("bodyType"),
        "seats": r.get("seats"),
        "horsepower": r.get("horsepower"),
        "warrantyYears": r.get("warrantyYears"),
        "crash_test": r.get("crash_test"),
        "safety_warning": r.get("safety_warning"),
        "annual_cost": r.get("annual_cost"),
        "estimated_fields": _mentioned(r.get("estimated_fields", [])),
        "length_mm": r.get("length_mm"),
        "energy_cost_baht_per_km": _per_km(r),
        "energy_label": _energy_label(r),
    }
    if personalized:
        out.update({
            "rank": r.get("rank"),
            "match_pct": round(r["score"]) if r.get("score") is not None else None,
            "price_score": round(r["price_score"]) if r.get("price_score") is not None else None,
            "fit_score": round(r["fit_score"]) if r.get("fit_score") is not None else None,
            "best_at": [t["label"] for t in r.get("top_criteria", [])],
            "over_budget": r.get("over_budget"),
            "lifestyle": [{"lifestyle": l["label"], "has": l["has"], "missing": l["missing"]}
                          for l in r.get("lifestyle_detail", [])],
        })
    return out


CLOSE_GAP = 2  # match points; the same value as frontend/src/app/components/CloseCall.tsx


def _close_cars(entries: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """The cars tied with the best one (the best included), or [] when one car is clearly ahead."""
    top = max(e["score"] for e in entries)
    close = [e for e in entries if top - e["score"] <= CLOSE_GAP]
    return close if len(close) > 1 else []


def _edges(cars: List[Dict[str, Any]]) -> List[Tuple[str, Dict[str, Any]]]:
    """(what the buyer may care about, the one car that wins on it). Ties and missing data give nothing."""
    out = []
    for label, value, best in (
        ("ราคาถูกสุด", lambda e: e["price"], min),
        ("ค่าใช้จ่ายต่อปีต่ำสุด", lambda e: (e.get("annual_cost") or {}).get("total"), min),
        ("ตัวรถสั้น จอดง่าย", lambda e: e.get("length_mm"), min),
        ("แรงม้าสูงสุด", lambda e: e.get("horsepower"), max),
    ):
        vals = [value(e) for e in cars]
        if all(v is not None for v in vals) and vals.count(best(vals)) == 1:
            out.append((label, cars[vals.index(best(vals))]))
    stars = [e.get("crash_stars") for e in cars]
    known = [v for v in stars if v is not None]
    # an untested car is not a worse car, so only say which one has a good result to show
    if known and max(known) >= 4 and stars.count(max(known)) == 1:
        out.append(("ผลทดสอบชนที่ยืนยันแล้ว (%d ดาว)" % max(known), cars[stars.index(max(known))]))
    return out


_WINNER_RE = re.compile(r"(?:คุ้ม(?:ค่า)?|เหมาะ(?:สม)?(?:กับ(?:คุณ|โจทย์(?:ของคุณ)?))?|ดี|ตอบโจทย์(?:คุณ)?(?:ได้)?)ที่สุด|ฟันธง")


def _winner_claims(text):
    """Problems for a reply that crowns one car although the cars are tied."""
    for m in _WINNER_RE.finditer(text):
        if not re.search(r"ไม่[^\n.;]{0,25}$", text[:m.start()]):
            return ["รถกลุ่มนี้สูสีกัน ห้ามฟันธงหรือบอกว่าคันใดคุ้ม เหมาะ หรือดีที่สุด ให้บอกว่าสูสีกัน"]
    return []


def _trade_offs(edges: List[Tuple[str, Dict[str, Any]]], close: List[Dict[str, Any]] = ()) -> str:
    """With `close` given, a car outside the tie is marked, so the advice does not read as part of it."""
    tied = {e["id"] for e in close}
    return "; ".join("%s%s เหมาะถ้าเน้น%s" % (car["name"], " (คะแนนตามหลัง)" if tied and car["id"] not in tied else "", label)
                     for label, car in edges)


def _names(cars: List[Dict[str, Any]]) -> str:
    names = [c["name"] for c in cars]
    return ", ".join(names[:-1]) + " และ " + names[-1]


def compare_template_text(entries: List[Dict[str, Any]], personalized: bool) -> str:
    parts = []
    close = _close_cars(entries) if personalized else []
    if close:
        parts.append(
            "สรุปสำหรับโจทย์ของคุณ: %s สูสีกัน คะแนนห่างกันไม่เกิน %d%% ยังไม่มีคันที่ชนะชัดครับ เลือกตามเรื่องที่คุณให้ความสำคัญได้เลย"
            % (_names(close), CLOSE_GAP)
        )
    elif personalized:
        w = entries[0]
        parts.append(
            "สรุปสำหรับโจทย์ของคุณ: %s เข้ากับคุณที่สุด (%d%% · ด้านราคา %d/100 · การใช้งานและสเปก %d/100) ราคา %s บาท%s ครับ"
            % (w["name"], round(w["score"]), round(w["price_score"]), round(w["fit_score"]),
               _baht(w["price"]),
               (" — " + w["over_budget"]["label"]) if w.get("over_budget") else "")
        )
    else:
        cheapest = min(entries, key=lambda r: r["price"])
        parts.append(
            "เปรียบเทียบ %d รุ่นจากข้อมูลจริง: ราคาตั้งแต่ %s บาท (%s) ไปจนถึง %s บาทครับ"
            % (len(entries), _baht(cheapest["price"]), cheapest["name"], _baht(max(r["price"] for r in entries)))
        )

    for r in entries:
        bits = ["%s ราคา %s บาท" % (r["name"], _baht(r["price"]))]
        if personalized and r.get("top_criteria"):
            bits.append("เด่นเรื่อง" + " และ".join(t["label"] for t in r["top_criteria"]))
        elif r.get("horsepower"):
            bits.append("%d แรงม้า · %d ที่นั่ง" % (r["horsepower"], r["seats"]))
        if personalized:
            bits.append("ข้อควรรู้: " + _weakness(r))
        elif r.get("safety_warning"):
            bits.append("ข้อควรรู้: " + r["safety_warning"])
        if r.get("estimated_fields"):
            bits.append("(ข้อมูลบางส่วนเป็นค่าประมาณ)")
        parts.append(" · ".join(bits) + " ครับ")

    line = _cost_line(entries)
    if line:
        parts.append(line)
    return "\n\n".join(parts)


def explain_compare(req: CompareExplainRequest) -> Dict[str, Any]:
    by_id = {car["id"]: car for car in CARS_V2}
    valid_ids: List[int] = []
    for cid in req.car_ids:
        if cid in by_id and cid not in valid_ids:
            valid_ids.append(cid)
    valid_ids = valid_ids[:3]
    if len(valid_ids) < 2:
        raise ValueError("ต้องเลือกรถที่ยังมีขายอย่างน้อย 2 รุ่นเพื่อเปรียบเทียบ")

    personalized = req.criteria is not None
    if personalized and req.criteria is not None:
        entries = score_specific_cars(valid_ids, req.criteria)
        top = entries[0]
        top_labels = " และ".join(t["label"] for t in top.get("top_criteria", []))
        close = _close_cars(entries)
        if close:  # no winner to announce: say so and give the real choice between them
            winner_id: Optional[int] = None
            edges = _trade_offs(_edges(entries), close)
            winner_reason: Optional[str] = "%s คะแนนห่างกันไม่เกิน %d%% · %s" % (
                _names(close), CLOSE_GAP, edges or "สเปกหลักใกล้กันมาก ลองนั่งและขับจริงก่อนตัดสินใจ")
        else:
            winner_id = top["id"]
            winner_reason = "เข้ากับคุณสูงสุด %d%% (ด้านราคา %d/100 · การใช้งานและสเปก %d/100%s)" % (
                round(top["score"]), round(top["price_score"]), round(top["fit_score"]),
                (" · เด่นเรื่อง" + top_labels) if top_labels else "",
            )
            others = [(label, car) for label, car in _edges(entries) if car["id"] != top["id"]]
            if others:
                winner_reason += " · ข้อแลก: " + _trade_offs(others)
    else:
        entries = [_unpersonalized_entry(by_id[cid]) for cid in valid_ids]
        close = []
        winner_id = None
        winner_reason = None

    ids = [e["id"] for e in entries]
    lifestyles = list(req.criteria.lifestyles) if req.criteria else []
    from app.chat import _graph_context
    g = _graph_context({"lifestyles": lifestyles}, "", ids)
    extra = {"sources": g["sources"] if g else [], "graph_paths": g["paths"] if g else []}

    payload: Dict[str, Any] = {
        "mode": "personalized" if personalized else "neutral",
        "criteria": _compact(req.criteria.model_dump(exclude={"top_n"})) if req.criteria else None,
        "cars": [_compare_facts(e, personalized) for e in entries],
        "evidence": g["context"] if g else "",
    }
    budget = req.criteria.budget if req.criteria else None
    if budget:
        for f, e in zip(payload["cars"], entries):
            f["budget_status"] = _budget_status(e, budget)
    payload["group_facts"] = _group_facts(entries)
    if close:
        payload["close_call"] = {
            "cars": [e["name"] for e in close],
            "max_gap_pct": CLOSE_GAP,
            "choose_by": [{"priority": label, "car": car["name"], "score_behind": car not in close}
                          for label, car in _edges(entries)],
        }
    allowed_numbers = _numbers(json.dumps(payload, ensure_ascii=False))
    text, engine, cited = _run_llm_grounded(
        COMPARE_EXPLAIN_PROMPT, payload, entries, g,
        check=lambda t: explain_problems(t, entries, budget, allowed_numbers) + (_winner_claims(t) if close else []))
    if text and engine:
        extra["sources"] = cited
    else:
        text = compare_template_text(entries, personalized)
        engine = "template"

    cars_summary = [
        {
            "id": e["id"],
            "name": e["name"],
            "price": e["price"],
            "fuelType": e["fuelType"],
            "bodyType": e["bodyType"],
            "score": e.get("score"),
            "price_score": e.get("price_score"),
            "fit_score": e.get("fit_score"),
            "annual_cost_total": e["annual_cost"]["total"] if e.get("annual_cost") else None,
            "over_budget": e.get("over_budget"),
            "safety_warning": e.get("safety_warning"),
        }
        for e in entries
    ]
    return {
        "text": text,
        "engine": engine,
        "ids": ids,
        "personalized": personalized,
        "winner_id": winner_id,
        "winner_reason": winner_reason,
        "tie_ids": [e["id"] for e in close],
        "cars": cars_summary,
        **extra,
    }
