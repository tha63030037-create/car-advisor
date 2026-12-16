# -*- coding: utf-8 -*-
"""
GraphRAG for KUI CAR (advisor review, 11 Dec 2026).

A knowledge graph built from the app's own data, and a retriever that walks it to give the chat
facts with sources instead of letting the language model answer from memory.

Graph (all built at import, deterministic, no network):

    need (7 usage domains)  --weight-->  attribute (12 measurable car properties)
    car                     --score 0-1, raw value-->  attribute
    car                     --has-->  evidence chunk (one per car x topic, with metadata)
    attribute               --discussed in-->  owner-voice theme (Pantip)

Evidence chunks (car x topic): spec values with the source of that field (estimated values have no
link, source_kind "estimate"), price with its price source, crash tests, the vehicle warranty, and Pantip owner threads grouped by theme (titles and links
only, see app/reviews.py). Every chunk has metadata: car_id, topic, source kind, url, date.

Retrieval (`retrieve`): link the question to graph entities by keyword (cars by name, needs,
attributes, owner-voice themes), then expand along the edges from the buyer's chosen needs to the
attributes that measure them and on to each car's values and evidence. The result is a context
block with numbered sources [S1], [S2]... for the LLM, plus the paths and sources for the UI.

There are no vector embeddings: entity linking is a fixed keyword list, so anyone can check why a
chunk was retrieved, and the same question always retrieves the same facts.
"""
import re
from typing import Any, Dict, List, Optional

from app import matching_config as cfg
from app import reviews

# ------------------------------------------------------------------ schema
# attribute -> (Thai label, features from matching._features that measure it, raw field, unit)
ATTRIBUTES = {
    "length": ("ความยาวรถ", ["compact"], "length_mm", "มม."),
    "energy_cost": ("ค่าน้ำมันหรือค่าไฟต่อ กม.", ["city_cost", "trip_cost"], "economy", ""),
    "ev_range": ("ระยะวิ่งรถไฟฟ้าต่อการชาร์จ", ["ev_range"], "ev_range_km", "กม."),
    "boot": ("ความจุท้ายรถ หรือมีกระบะ", ["cargo_trip", "cargo_work", "cargo_large"], "cargo_l", "ลิตร"),
    "fold_flat": ("เบาะหลังพับราบ", ["fold_flat"], "rear_seat_fold_flat", ""),
    "ground_clearance": ("ความสูงใต้ท้องรถ", ["ground_clearance"], "ground_clearance_mm", "มม."),
    "four_wd": ("ขับเคลื่อน 4WD/AWD", ["four_wd"], "drivetrain", ""),
    "seats": ("จำนวนที่นั่ง", ["seven_seats"], "seats", "ที่นั่ง"),
    "rear_ac": ("ช่องแอร์หลัง", ["rear_ac"], "rear_ac_vents", ""),
    "isofix": ("จุดยึดเบาะเด็ก ISOFIX", ["isofix"], "isofix", ""),
    "doors": ("ประตูหลัง", ["rear_doors"], "doors", "ประตู"),
    # 14 Dec 2026: part of "มีเด็กเล็ก"; evidence comes from the crash-test chunks (with their own links)
    "crash": ("ผลทดสอบการชน", ["crash_safety"], "crash_stars", "ดาว"),
}
FEATURE_TO_ATTR = {f: a for a, (_, feats, _, _) in ATTRIBUTES.items() for f in feats}

# attribute -> Pantip themes where owners talk about it (reviews.THEMES keys)
ATTR_THEMES = {
    "energy_cost": ["economy"],
    "ev_range": ["battery"],
}
# themes every buyer should see whatever they chose (problems and after-sales)
ALWAYS_THEMES = ["problem", "service"]

# keyword entity linking: words in a question -> graph nodes
ATTR_WORDS = {
    "length": ["ความยาว", "ยาวกี่", "ยาวเท่าไหร่", "ยาวเท่าไร", "ยาวไหม", "ยาวมั้ย", "คันยาว", "จอด", "ที่แคบ", "ซอย", "ขนาดรถ", "คันเล็ก", "คันใหญ่"],
    "energy_cost": ["กินน้ำมัน", "ประหยัด", "ค่าน้ำมัน", "ค่าไฟ", "สิ้นเปลือง", "km/l", "กม./ลิตร", "ต่อกิโล"],
    "ev_range": ["วิ่งได้กี่", "ระยะวิ่ง", "ชาร์จ", "แบต", "range"],
    "boot": ["ท้ายรถ", "ที่เก็บของ", "กระโปรงท้าย", "ความจุท้าย", "สัมภาระ", "กระเป๋า", "กระบะ", "ขนของ"],
    "fold_flat": ["พับเบาะ", "เบาะพับ", "พับราบ"],
    "ground_clearance": ["ใต้ท้อง", "ลุยน้ำ", "น้ำท่วม", "ลูกรัง"],
    "four_wd": ["4wd", "awd", "4x4", "ขับสี่", "ขับเคลื่อน"],
    "seats": ["ที่นั่ง", "7 ที่", "เจ็ดที่", "นั่งได้กี่"],
    "rear_ac": ["แอร์หลัง", "แอร์แถวหลัง"],
    "isofix": ["isofix", "คาร์ซีท", "เบาะเด็ก"],
    "doors": ["ประตู"],
    "crash": ["ทดสอบชน", "ผลชน", "ncap", "ปลอดภัย"],
    "warranty": ["รับประกัน", "ประกันรถ", "ประกันกี่ปี", "ประกันศูนย์", "warranty"],
}
# words that contain an attribute keyword but mean something else ("สุดท้าย" is not the boot,
# "ระยะยาว" is not the car's length); blanked out before keywords are looked up
FALSE_FRIENDS = ["สุดท้าย", "ท้ายที่สุด", "ระยะยาว", "ยาวนาน", "ประกันภัย", "ประกันชั้น", "ระดับ"]
TOPIC_WORDS = {
    "safety": ["ปลอดภัย", "ชน", "ncap", "ดาว", "ถุงลม", "airbag"],
    "price": ["ราคา", "กี่บาท", "แพง", "ถูก", "โปร", "ส่วนลด"],
}
# what buyers ask about that the app has no data for: said so in the context, so the model does not
# answer it with a neighbouring attribute (wading depth from ground clearance, battery warranty from range)
NOT_IN_DATA = [
    (["ประกันแบต", "รับประกันแบต", "battery warranty"], "การรับประกันแบตเตอรี่ (ระบบมีแค่ประกันตัวรถ)"),
    (["ลุยน้ำ", "ลุยน้ำได้", "น้ำท่วม"], "ความลึกลุยน้ำ (wading depth) ระบบมีแค่ความสูงใต้ท้องรถ"),
    (["รุ่นย่อย", "ตัวท็อป", "ตัวท๊อป", "ตัวล่าง"], "สเปกแยกตามรุ่นย่อย (ระบบเก็บรุ่นเริ่มต้นรุ่นเดียว)"),
    (["ขายต่อ", "ราคาตก", "มือสอง"], "ราคาขายต่อหรือราคามือสอง"),
]

_URL_RE = re.compile(r"(?:https?://)?((?:[a-z0-9-]+\.)+(?:com|co\.th|th|org|net|io|cn|co|jp|de)(?:/[^\s·,()]*)?)", re.I)


# which part of a car's `source` text backs which attribute ("Ground clearance 160 mm: headlightmag.com/...")
FIELD_SOURCE_WORDS = {
    "price": ["price"],
    "length": ["length", "dimension"],
    "energy_cost": ["consumption", "km/l", "kwh/100", "eco sticker"],
    "ev_range": ["ev range", "electric range", " range "],
    "boot": ["cargo", "boot", "trunk", "luggage"],
    "fold_flat": ["fold"],
    "ground_clearance": ["ground clearance"],
    "four_wd": ["drivetrain", "awd", "4wd"],
    "seats": ["seat"],
    "rear_ac": ["rear a/c", "rear ac", "rear vent", "air vent"],
    "isofix": ["isofix"],
    "doors": ["door"],
    "warranty": ["warranty"],
}
SPEC_SHEET_WORDS = ["specs", "spec sheet", "price & specs"]


def _segments(source):
    return [x.strip() for x in re.split(r"\s·\s", source or "") if x.strip()]


def field_url(source, attr):
    """URL of the source segment that names this attribute; else the spec-sheet segment (specs are
    read from it); None when the source text names neither. Never just "the first site"."""
    segs = _segments(source)
    words = FIELD_SOURCE_WORDS.get(attr, [])
    for seg in segs:
        # "Not yet verified: horsepower, consumption" names the field only to say it is unchecked
        low = " %s " % _NOT_VERIFIED_RE.sub(" ", seg.lower())
        if attr == "seats" and "fold" in low:
            continue
        if any(w in low for w in words):
            u = _urls(seg)
            if u:
                return u[0]
    if attr == "price":
        return None
    for seg in segs:
        nv = " ".join(_NOT_VERIFIED_RE.findall(seg.lower()))
        if any(w.strip() in nv for w in words):
            continue  # this spec sheet says the field was not checked against it
        if any(w in seg.lower() for w in SPEC_SHEET_WORDS):
            u = _urls(seg)
            if u:
                return u[0]
    return None


_NOT_VERIFIED_RE = re.compile(r"not yet verified:[^.·]*", re.I)


def _calculated_consumption(source):
    """Consumption worked out by us (battery kWh / official range), not a published figure."""
    return any("calculated" in seg.lower() and "consumption" in seg.lower() for seg in _segments(source))


def _calculated_url(source):
    """Link of the 'Consumption calculated ...' line (the battery / range page), or None."""
    for seg in _segments(source):
        if "calculated" in seg.lower() and "consumption" in seg.lower():
            u = _urls(seg)
            return u[0] if u else None
    return None


def _not_verified(source, word):
    """'Not yet verified: horsepower, airbags, consumption, warranty' in the source text."""
    m = re.search(r"not yet verified:([^.·]*)", source or "", re.I)
    return bool(m and word in m.group(1).lower())


OLD_YEAR_RE = re.compile(r"(?<!\d)(?:19[5-9]\d|200\d|201[0-8]|25[0-5]\d|256[01])(?!\d)")


def _old_generation(title):
    """A Pantip title about a model year up to 2018 (or BE 2561) is about an older generation."""
    return bool(OLD_YEAR_RE.search(title or ""))


def _crash_note(t):
    notes = []
    if t.get("program") and "asean" not in t["program"].lower():
        notes.append("ทดสอบรุ่นที่ขายในตลาดต่างประเทศ")
    y = t.get("year")
    if y and int(y) <= 2018:
        notes.append("ผลเก่า เกณฑ์ก่อนปี 2019")
    if not y:
        notes.append("ไม่ระบุปีที่ทดสอบ")
    return (" (%s)" % ", ".join(notes)) if notes else ""


def _urls(text):
    out = []
    for m in _URL_RE.finditer(text or ""):
        u = m.group(1).rstrip(".;:")
        if u not in out:
            out.append("https://" + u)
    return out


# ------------------------------------------------------------------ build
_G = None


UNVERIFIED_TH = "ยังไม่ยืนยัน ต้องถามโชว์รูม"


def _fmt_value(car, attr):
    _, _, field, unit = ATTRIBUTES[attr]
    v = car.get(field)
    if attr == "energy_cost":
        from app.matching import energy_cost_per_km
        per_km = energy_cost_per_km(car)
        if per_km is None:
            return None
        return "%s · ราว %.2f บาท/กม." % (car.get("consumption") or "", per_km)
    if attr == "boot" and car.get("has_cargo_bed"):
        return "มีกระบะ"
    if attr == "ev_range" and car["fuelType"] != "ev":
        return "ไม่ใช่รถไฟฟ้า (เติมน้ำมันได้ทุกปั๊ม)"
    if v is None and attr == "crash":
        return "ยังไม่มีผลทดสอบ (คิดคะแนนกลางเท่า 3 ดาว)"
    if v is None:
        return None
    if isinstance(v, bool):
        # an unconfirmed yes/no is not stated either way (retest 16 Dec 2026)
        if field in (car.get("estimated") or []):
            return UNVERIFIED_TH
        return "มี" if v else "ไม่มี"
    if isinstance(v, (int, float)) and unit:
        return "%s %s" % (format(v, ","), unit)
    return str(v)


def _attr_chunk(g, cid, attr):
    """Evidence for one car attribute: its spec line, or for crash results the crash-test chunk."""
    if attr == "crash":
        return next((k for k in g["chunks"] if k.startswith("car:%d:safety:" % cid)), None)
    return "car:%d:spec:%s" % (cid, attr)


def build():
    """Nodes, edges and evidence chunks from the live catalogue (CARS_V2)."""
    from app.matching import CARS_V2
    nodes: Dict[str, Dict[str, Any]] = {}
    edges: List[Dict[str, Any]] = []
    chunks: Dict[str, Dict[str, Any]] = {}

    for ls in cfg.LIFESTYLES:
        nodes["need:" + ls] = {"type": "need", "key": ls, "label": cfg.LIFESTYLE_TH[ls]}
    for a, (label, _, _, _) in ATTRIBUTES.items():
        nodes["attr:" + a] = {"type": "attribute", "key": a, "label": label}
    for th, (label, _) in reviews.THEMES.items():
        nodes["theme:" + th] = {"type": "theme", "key": th, "label": label}

    # need -> attribute, weight = share of the need's score (features of one attribute are summed)
    for ls, feats in cfg.LIFESTYLE_FEATURES.items():
        total = float(sum(feats.values()))
        per_attr: Dict[str, float] = {}
        for f, w in feats.items():
            per_attr[FEATURE_TO_ATTR[f]] = per_attr.get(FEATURE_TO_ATTR[f], 0) + w / total
        for a, w in per_attr.items():
            edges.append({"from": "need:" + ls, "to": "attr:" + a, "rel": "measured_by", "weight": round(w, 4),
                          "features": [f for f in feats if FEATURE_TO_ATTR[f] == a]})
    for a, ths in ATTR_THEMES.items():
        for th in ths:
            edges.append({"from": "attr:" + a, "to": "theme:" + th, "rel": "discussed_in"})

    for car in CARS_V2:
        cid = "car:%d" % car["id"]
        nodes[cid] = {"type": "car", "key": car["id"], "label": car["name"], "price": car["price"],
                      "fuelType": car["fuelType"], "bodyType": car["bodyType"]}
        est = set(car.get("estimated") or [])
        src = car.get("source") or ""
        feats = car["_features"]
        for a, (label, fs, field, _) in ATTRIBUTES.items():
            scores = {f: feats.get(f) for f in fs}
            value = _fmt_value(car, a)
            # an unconfirmed value is left out of the score but still shown, marked as such
            if all(v is None for v in scores.values()) and not (field in est and value is not None):
                continue
            # consumption: "calculated 12.5 kWh/100km = battery / official range" is our own arithmetic
            # (labelled, linked to the battery/range page); "Not yet verified: consumption" with no
            # such line is an unchecked value (no link)
            calculated = a == "energy_cost" and field not in est and _calculated_consumption(src)
            estimated = field in est or (a == "length" and "length_mm" in est) \
                or (a == "energy_cost" and not calculated and _not_verified(src, "consumption"))
            edges.append({"from": cid, "to": "attr:" + a, "rel": "has_value", "scores": scores,
                          "value": value, "estimated": estimated})
            if value is not None and a != "crash":  # crash evidence = the crash-test chunks below
                # an estimated value has no source to link to: linking the maker's site would make it
                # look checked against the spec sheet (review 14 Dec, #2)
                url = None if estimated else (_calculated_url(src) if calculated else field_url(src, a))
                chunks["%s:spec:%s" % (cid, a)] = {
                    "car_id": car["id"], "topic": "spec", "attr": a,
                    "source_kind": "estimate" if estimated else ("calculated" if calculated else "spec_sheet"),
                    "text": "%s: %s %s%s" % (car["name"], label, value, " (ค่าประมาณ)" if estimated and value != UNVERIFIED_TH else (
                        " (คำนวณจากความจุแบต ÷ ระยะวิ่งทางการ ไม่ใช่ตัวเลขที่ผู้ผลิตประกาศ)" if calculated else "")),
                    "url": url, "date": car.get("collected_on"), "estimated": estimated,
                }
        if car.get("warrantyYears"):
            w_est = _not_verified(src, "warranty")
            km = car.get("warrantyKm")
            chunks["%s:spec:warranty" % cid] = {
                "car_id": car["id"], "topic": "spec", "attr": "warranty",
                "source_kind": "estimate" if w_est else "spec_sheet",
                "text": "%s: รับประกันตัวรถ %s ปี%s%s" % (
                    car["name"], car["warrantyYears"], (" หรือ %s กม." % format(km, ",")) if km else "",
                    " (ค่าประมาณ)" if w_est else ""),
                "url": None if w_est else field_url(src, "warranty"),
                "date": car.get("collected_on"), "estimated": w_est,
            }
        chunks["%s:price" % cid] = {
            "car_id": car["id"], "topic": "price", "source_kind": "price",
            "text": "%s: ราคาเริ่มต้นในไทย %s บาท" % (car["name"], format(car["price"], ",")),
            # the page the number was read from (often a price list), not the maker's model page
            "url": field_url(src, "price") or car.get("official_url"),
            "date": car.get("collected_on"), "estimated": False,
        }
        for t in car.get("crash_tests") or []:
            res = ("%s ดาว" % t["stars"]) if t.get("stars") is not None else (t.get("rating") or "")
            key = "%s:safety:%s:%s" % (cid, t["program"], t.get("year"))
            chunks[key] = {
                "car_id": car["id"], "topic": "safety", "source_kind": "crash_test",
                "text": "%s: ผลทดสอบชน %s %s%s%s" % (car["name"], t["program"], res,
                                                     (" (ปี %s)" % t["year"]) if t.get("year") else "", _crash_note(t)),
                "url": t.get("url"), "date": str(t.get("year") or ""), "estimated": False,
            }
        if not car.get("crash_tests"):
            chunks["%s:safety:none" % cid] = {
                "car_id": car["id"], "topic": "safety", "source_kind": "no_data",
                "text": "%s: ยังไม่มีผลทดสอบการชนในระบบ (คะแนนคิดเป็นกลางเท่า 3 ดาว)" % car["name"],
                "url": None, "date": None, "estimated": False,
            }
        pt = reviews.for_car(car["id"], car["name"])
        if pt.get("found"):
            by_theme: Dict[str, List[Dict[str, Any]]] = {}
            for t in pt["threads"]:
                if _old_generation(t.get("title")):
                    continue  # "City 2009" is not about the car we sell now (review #7)
                for th in t["themes"]:
                    by_theme.setdefault(th, []).append(t)
            for th, ts in by_theme.items():
                ts = sorted(ts, key=lambda x: x.get("date") or "", reverse=True)
                chunks["%s:owners:%s" % (cid, th)] = {
                    "car_id": car["id"], "topic": "owners", "theme": th, "source_kind": "pantip",
                    "text": "%s: กระทู้ Pantip เรื่อง%s %d กระทู้ เช่น %s" % (
                        car["name"], reviews.THEMES[th][0], len(ts),
                        " / ".join('"%s"' % x["title"] for x in ts[:3])),
                    "url": ts[0]["url"], "urls": [x["url"] for x in ts[:3]],
                    "date": ts[0].get("date"), "count": len(ts), "estimated": False,
                }
    for k, ch in chunks.items():
        edges.append({"from": "car:%d" % ch["car_id"], "to": "chunk:" + k, "rel": "has_evidence"})
    return {"nodes": nodes, "edges": edges, "chunks": chunks,
            "pantip_fetched": reviews._load().get("fetched")}


def graph():
    global _G
    if _G is None:
        _G = build()
    return _G


def summary():
    """Schema-level view for the report and the UI: needs, attributes, weighted edges, counts."""
    g = graph()
    count = {}
    for n in g["nodes"].values():
        count[n["type"]] = count.get(n["type"], 0) + 1
    topics = {}
    for ch in g["chunks"].values():
        topics[ch["topic"]] = topics.get(ch["topic"], 0) + 1
    return {
        "needs": [{"key": n["key"], "label": n["label"]} for n in g["nodes"].values() if n["type"] == "need"],
        "attributes": [{"key": n["key"], "label": n["label"]} for n in g["nodes"].values() if n["type"] == "attribute"],
        "need_attribute_edges": [{"need": e["from"][5:], "attribute": e["to"][5:], "weight": e["weight"]}
                                 for e in g["edges"] if e["rel"] == "measured_by"],
        "attribute_theme_edges": [{"attribute": e["from"][5:], "theme": e["to"][6:]}
                                  for e in g["edges"] if e["rel"] == "discussed_in"],
        "node_counts": count, "chunk_counts": topics, "edge_count": len(g["edges"]),
        "pantip_fetched": g["pantip_fetched"],
    }


# ---------------------------------------------------------------- retrieve
_SUFFIX_RE = re.compile(r"\b(?:e:hev|hev|hybrid|phev|dm-i|ev|turbo|awd|2wd|4wd|electric)\b")
_GENERIC = {"ev", "hev", "hybrid", "phev", "gt", "rs", "pro", "max", "plus", "mini", "s", "x", "e", "model", "electric", "cross"}
_NAME_PATTERNS = None


def _name_patterns():
    """(pattern, car id, rank) for every way the catalogue lets a buyer name a car: full name,
    brand + model, model, model without the powertrain suffix ("civic" for Civic e:HEV), and
    brand+number ("mg4"). Rank 2 beats rank 1 when two cars claim the same words."""
    global _NAME_PATTERNS
    if _NAME_PATTERNS is None:
        from app.matching import CARS_V2
        out = []
        for c in CARS_V2:
            brand = (c.get("brand") or "").lower().strip()
            model = re.sub(r"\s+", " ", (c.get("model") or "").lower()).strip()
            core = re.sub(r"\s+", " ", _SUFFIX_RE.sub("", model)).strip()
            pats = {c["name"].lower(): 2}
            if model:
                pats.setdefault("%s %s" % (brand, model), 2)
                pats.setdefault(model, 2)
            if core and core != model:
                pats.setdefault("%s %s" % (brand, core), 1)
                pats.setdefault(core, 1)
            first = (core or model).split(" ")[0] if (core or model) else ""
            if first.isdigit():  # MG4 Electric (model "4 Electric"), Mazda2: "mg4", "mg 4"
                pats.setdefault(brand + first, 1)
                pats.setdefault("%s %s" % (brand, first), 1)
            for pat, rank in pats.items():
                if len(pat) < 3 or pat.isdigit() or pat in _GENERIC or pat == brand:
                    continue
                out.append((pat, c["id"], rank))
        _NAME_PATTERNS = out
    return _NAME_PATTERNS


def link_cars(text):
    """Cars named in a question, Thai spellings included ("ยาริส เอทีฟ", "ซีวิค", "Atto 3").
    Each stretch of text names one car: the longest match wins at its position, so "BYD Seal กับ
    BYD Sealion 7" finds both cars ("seal" must end at a word edge, not inside "sealion")."""
    from app import consult_search as cs
    norm = cs.normalize(re.sub(r"[\u00a0\u202f\u2009]+", " ", text or ""))
    hits = []
    for pat, cid, rank in _name_patterns():
        for m in re.finditer(r"(?<![a-z0-9])" + re.escape(pat) + r"(?![a-z0-9])", norm):
            hits.append((m.start(), m.end(), rank, cid))
    taken, cars = [], []
    for s0, e0, rank, cid in sorted(hits, key=lambda h: (-(h[1] - h[0]), -h[2], h[0])):
        clash = [t for t in taken if s0 < t[1] and t[0] < e0]
        if any(t != (s0, e0, rank) for t in clash):
            continue  # inside a longer (or better) match already taken
        taken.append((s0, e0, rank))
        cars.append((s0, cid))
    out = []
    for _, cid in sorted(cars):
        if cid not in out:
            out.append(cid)
    return out


def _strip_false_friends(low):
    for w in FALSE_FRIENDS:
        low = low.replace(w, " ")
    return low


def link_entities(text, candidate_ids: Optional[List[int]] = None):
    """Words in the question -> needs, attributes, themes, topics, cars (by name, Thai too) and
    topics the app has no data for."""
    low = (text or "").lower()
    from app.chat import LIFESTYLE_WORDS
    needs = [ls for ls, ws in LIFESTYLE_WORDS.items() if any(w in low for w in ws)]
    clean = _strip_false_friends(low)
    attrs = [a for a, ws in ATTR_WORDS.items() if any(w.lower() in clean for w in ws)]
    themes = reviews.themes_of(low)
    topics = [t for t, ws in TOPIC_WORDS.items() if any(w in clean for w in ws)]
    missing = [label for ws, label in NOT_IN_DATA if any(w in low for w in ws)]
    if any(w in low for w in NOT_IN_DATA[0][0]):  # battery warranty: show the car warranty, not the range
        attrs = [a for a in attrs if a != "ev_range"] + (["warranty"] if "warranty" not in attrs else [])
    return {"needs": needs, "attributes": attrs, "themes": themes, "topics": topics,
            "cars": link_cars(text), "not_in_data": missing}


def _round_robin(lists, cap):
    """Take one item from each car's list in turn, so the 3rd car is never left with no evidence."""
    out, i = [], 0
    while len(out) < cap and any(i < len(l) for l in lists):
        for l in lists:
            if i < len(l) and len(out) < cap and l[i] not in out:
                out.append(l[i])
        i += 1
    return out


MAX_CARS = 4
NOT_EV = "ไม่ใช่รถไฟฟ้า (ข้อนี้ไม่นับในคะแนน)"


def retrieve(car_ids: List[int], needs: List[str], question: str = "", max_chunks: int = 36):
    """Walk the graph from the buyer's needs (and what the question mentions) to each car's values
    and evidence. Returns {paths, sources, context, entities}. Source ids [S1].. are given once here;
    a turn must use one retrieval for both the model's context and what the screen shows."""
    g = graph()
    ent = link_entities(question)
    asked = list(dict.fromkeys(list(ent["cars"]) + list(car_ids)))
    car_ids = [c for c in asked if "car:%d" % c in g["nodes"]][:MAX_CARS]
    dropped = [c for c in asked if c not in car_ids]
    needs = list(dict.fromkeys(list(needs) + ent["needs"]))
    want_attrs = list(ent["attributes"])
    # need -> attribute edges (weights)
    need_edges = [e for e in g["edges"] if e["rel"] == "measured_by" and e["from"][5:] in needs]
    attrs = list(dict.fromkeys(want_attrs + [e["to"][5:] for e in need_edges]))
    themes = list(dict.fromkeys(ent["themes"] + [th for a in attrs for th in ATTR_THEMES.get(a, [])] + ALWAYS_THEMES))
    topics = list(dict.fromkeys(ent["topics"] + ["price", "safety"]))

    car_val = {}
    for e in g["edges"]:
        if e["rel"] == "has_value" and e["to"][5:] in attrs:
            cid = int(e["from"][4:])
            if cid in car_ids:
                car_val[(cid, e["to"][5:])] = e

    paths = []
    per_car: List[List[str]] = []
    for cid in car_ids:
        name = g["nodes"]["car:%d" % cid]["label"]
        for e in need_edges:
            a = e["to"][5:]
            v = car_val.get((cid, a))
            feat_scores = [v["scores"].get(f) for f in e["features"]] if v else []
            feat_scores = [s for s in feat_scores if s is not None]
            paths.append({
                "need": e["from"][5:], "need_label": cfg.LIFESTYLE_TH[e["from"][5:]], "weight": e["weight"],
                "attribute": a, "attribute_label": ATTRIBUTES[a][0], "car_id": cid, "car": name,
                "value": v["value"] if v else (NOT_EV if a == "ev_range" and g["nodes"]["car:%d" % cid]["fuelType"] != "ev" else None),
                "score": round(sum(feat_scores) / len(feat_scores), 3) if feat_scores else None,
                "estimated": bool(v and v["estimated"]),
                "chunk": _attr_chunk(g, cid, a),
            })
        # spec values first, then price and crash tests, owner threads last
        # price first (short, always asked), then spec values, crash tests, owner threads last
        mine = ["car:%d:price" % cid] + [_attr_chunk(g, cid, a) for a in attrs]
        for t in topics:
            mine += [k for k in g["chunks"] if k.startswith("car:%d:%s" % (cid, t))]
        is_ev = g["nodes"]["car:%d" % cid]["fuelType"] == "ev"
        # "battery" threads of a petrol car are about the 12 V battery, not range: only when asked
        mine += ["car:%d:owners:%s" % (cid, th) for th in themes
                 if th != "battery" or is_ev or th in ent["themes"]]
        per_car.append([k for k in dict.fromkeys(mine) if k and k in g["chunks"]])

    picked = _round_robin(per_car, max_chunks)
    sources, cite = [], {}
    for k in picked:
        ch = g["chunks"][k]
        cite[k] = "S%d" % (len(sources) + 1)
        sources.append({"id": cite[k], "chunk": k, **{x: ch.get(x) for x in
                        ("car_id", "topic", "attr", "theme", "source_kind", "text", "url", "urls", "date", "estimated")}})
    for p in paths:
        p["source"] = cite.get(p.pop("chunk"))
    # need -> attribute -> every car, so a list cut at 6 lines still shows all cars side by side
    order = {c: i for i, c in enumerate(car_ids)}
    paths.sort(key=lambda p: (needs.index(p["need"]) if p["need"] in needs else 99, -p["weight"], p["attribute"], order[p["car_id"]]))

    lines = []
    if paths:
        lines.append("เส้นทางในกราฟ (ความต้องการ → คุณสมบัติ (น้ำหนัก) → ค่าของรถ):")
        for p in paths:
            lines.append("  %s → %s (%d%%) → %s: %s%s%s" % (
                p["need_label"], p["attribute_label"], round(100 * p["weight"]), p["car"],
                p["value"] or "ไม่มีข้อมูล", " (ค่าประมาณ)" if p["estimated"] and p["value"] != UNVERIFIED_TH else "",
                (" [%s]" % p["source"]) if p["source"] else ""))
    if sources:
        lines.append("หลักฐาน (อ้างด้วยรหัสในวงเล็บ ค่าที่ติด (ค่าประมาณ) ไม่มีแหล่งยืนยัน):")
        for s in sources:
            lines.append("  [%s] %s%s" % (s["id"], s["text"], (" — " + s["url"]) if s.get("url") else ""))
    if ent["not_in_data"]:
        lines.append("ข้อมูลที่ลูกค้าถามแต่ระบบไม่มี (บอกตรงๆ ว่ายังไม่มี ห้ามตอบด้วยค่าใกล้เคียงแทน): " + "; ".join(ent["not_in_data"]))
    return {"entities": ent, "car_ids": car_ids, "dropped_car_ids": dropped, "needs": needs, "paths": paths,
            "sources": sources, "context": "\n".join(lines)}
