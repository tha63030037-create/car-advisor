# -*- coding: utf-8 -*-
"""
GraphRAG for KUI CAR (advisor review, 11 Dec 2026).

A knowledge graph built from the app's own data, and a retriever that walks it to give the chat
facts with sources instead of letting the language model answer from memory.

Graph (all built at import, deterministic, no network):

    need (7 usage domains)  --weight-->  attribute (11 measurable car properties)
    car                     --score 0-1, raw value-->  attribute
    car                     --has-->  evidence chunk (one per car x topic, with metadata)
    attribute               --discussed in-->  owner-voice theme (Pantip)

Evidence chunks (car x topic): spec values with the spec-sheet source and an `estimated` flag,
price and official page, crash tests, and Pantip owner threads grouped by theme (titles and links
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
    "ground_clearance": ["noise"],   # ช่วงล่าง / ยาง
}
# themes every buyer should see whatever they chose (problems and after-sales)
ALWAYS_THEMES = ["problem", "service"]

# keyword entity linking: words in a question -> graph nodes
ATTR_WORDS = {
    "length": ["ยาว", "จอด", "ที่แคบ", "ซอย", "ขนาดรถ", "คันเล็ก", "คันใหญ่"],
    "energy_cost": ["กินน้ำมัน", "ประหยัด", "ค่าน้ำมัน", "ค่าไฟ", "สิ้นเปลือง", "km/l", "กม./ลิตร", "ต่อกิโล"],
    "ev_range": ["วิ่งได้กี่", "ระยะวิ่ง", "ชาร์จ", "แบต", "range"],
    "boot": ["ท้าย", "สัมภาระ", "กระเป๋า", "กระบะ", "ขนของ", "ลิตร"],
    "fold_flat": ["พับเบาะ", "เบาะพับ", "พับราบ"],
    "ground_clearance": ["ใต้ท้อง", "ลุยน้ำ", "น้ำท่วม", "ลูกรัง", "ช่วงล่าง"],
    "four_wd": ["4wd", "awd", "4x4", "ขับสี่", "ขับเคลื่อน"],
    "seats": ["ที่นั่ง", "7 ที่", "เจ็ดที่", "นั่งได้กี่"],
    "rear_ac": ["แอร์หลัง", "แอร์แถวหลัง"],
    "isofix": ["isofix", "คาร์ซีท", "เบาะเด็ก"],
    "doors": ["ประตู"],
    "crash": ["ทดสอบชน", "ผลชน", "NCAP", "ปลอดภัย"],
}
TOPIC_WORDS = {
    "safety": ["ปลอดภัย", "ชน", "ncap", "ดาว", "ถุงลม", "airbag"],
    "price": ["ราคา", "กี่บาท", "แพง", "ถูก", "โปร", "ส่วนลด"],
}

_URL_RE = re.compile(r"(?:https?://)?((?:[a-z0-9-]+\.)+(?:com|co\.th|th|org|net|io|cn|co|jp|de)(?:/[^\s·,()]*)?)", re.I)


def _urls(text):
    out = []
    for m in _URL_RE.finditer(text or ""):
        u = m.group(1).rstrip(".;:")
        if u not in out:
            out.append("https://" + u)
    return out


# ------------------------------------------------------------------ build
_G = None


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
    if v is None:
        return None
    if isinstance(v, bool):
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
        spec_urls = _urls(car.get("source"))
        feats = car["_features"]
        for a, (label, fs, field, _) in ATTRIBUTES.items():
            scores = {f: feats.get(f) for f in fs}
            if all(v is None for v in scores.values()):
                continue
            value = _fmt_value(car, a)
            estimated = field in est or (a == "length" and "length_mm" in est)
            edges.append({"from": cid, "to": "attr:" + a, "rel": "has_value", "scores": scores,
                          "value": value, "estimated": estimated})
            if value is not None and a != "crash":  # crash evidence = the crash-test chunks below
                chunks["%s:spec:%s" % (cid, a)] = {
                    "car_id": car["id"], "topic": "spec", "attr": a, "source_kind": "spec_sheet",
                    "text": "%s: %s %s%s" % (car["name"], label, value, " (ค่าประมาณ)" if estimated else ""),
                    "url": spec_urls[0] if spec_urls else None, "date": car.get("collected_on"),
                    "estimated": estimated,
                }
        chunks["%s:price" % cid] = {
            "car_id": car["id"], "topic": "price", "source_kind": "official_price",
            "text": "%s: ราคาเริ่มต้นในไทย %s บาท" % (car["name"], format(car["price"], ",")),
            "url": car.get("official_url") or (spec_urls[0] if spec_urls else None),
            "date": car.get("collected_on"), "estimated": False,
        }
        for t in car.get("crash_tests") or []:
            res = ("%s ดาว" % t["stars"]) if t.get("stars") is not None else (t.get("rating") or "")
            key = "%s:safety:%s:%s" % (cid, t["program"], t.get("year"))
            chunks[key] = {
                "car_id": car["id"], "topic": "safety", "source_kind": "crash_test",
                "text": "%s: ผลทดสอบชน %s %s%s" % (car["name"], t["program"], res,
                                                   (" (ปี %s)" % t["year"]) if t.get("year") else ""),
                "url": t.get("url"), "date": str(t.get("year") or ""), "estimated": False,
            }
        pt = reviews.for_car(car["id"], car["name"])
        if pt.get("found"):
            by_theme: Dict[str, List[Dict[str, Any]]] = {}
            for t in pt["threads"]:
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
def link_entities(text, candidate_ids: Optional[List[int]] = None):
    """Words in the question -> needs, attributes, themes, topics and cars (by name)."""
    low = (text or "").lower()
    from app.chat import LIFESTYLE_WORDS
    needs = [ls for ls, ws in LIFESTYLE_WORDS.items() if any(w in low for w in ws)]
    attrs = [a for a, ws in ATTR_WORDS.items() if any(w in low for w in ws)]
    themes = reviews.themes_of(low)
    topics = [t for t, ws in TOPIC_WORDS.items() if any(w in low for w in ws)]
    g = graph()
    cars = []
    for nid, n in g["nodes"].items():
        if n["type"] == "car" and n["label"].lower() in low:
            cars.append(n["key"])
    # longest names first so "BYD Seal" does not also match inside "BYD Sealion 7"
    cars = sorted(set(cars), key=lambda i: -len(g["nodes"]["car:%d" % i]["label"]))
    cars = [c for c in cars if not any(c != o and g["nodes"]["car:%d" % c]["label"].lower() in g["nodes"]["car:%d" % o]["label"].lower()
                                       for o in cars)]
    return {"needs": needs, "attributes": attrs, "themes": themes, "topics": topics, "cars": cars}


def retrieve(car_ids: List[int], needs: List[str], question: str = "", max_chunks: int = 24):
    """Walk the graph from the buyer's needs (and what the question mentions) to each car's values
    and evidence. Returns {paths, sources, context, entities}."""
    g = graph()
    ent = link_entities(question)
    car_ids = list(dict.fromkeys(list(ent["cars"]) + list(car_ids)))[:4]
    needs = list(dict.fromkeys(list(needs) + ent["needs"]))
    want_attrs = list(ent["attributes"])
    # need -> attribute edges (weights)
    need_edges = [e for e in g["edges"] if e["rel"] == "measured_by" and e["from"][5:] in needs]
    attrs = list(dict.fromkeys([e["to"][5:] for e in need_edges] + want_attrs))
    themes = list(dict.fromkeys(ent["themes"] + [th for a in attrs for th in ATTR_THEMES.get(a, [])] + ALWAYS_THEMES))
    topics = list(dict.fromkeys(ent["topics"] + ["price", "safety"]))

    car_val = {}
    for e in g["edges"]:
        if e["rel"] == "has_value" and e["to"][5:] in attrs:
            cid = int(e["from"][4:])
            if cid in car_ids:
                car_val[(cid, e["to"][5:])] = e

    paths = []
    picked: List[str] = []
    for cid in car_ids:
        name = g["nodes"].get("car:%d" % cid, {}).get("label")
        if not name:
            continue
        for e in need_edges:
            a = e["to"][5:]
            v = car_val.get((cid, a))
            feat_scores = [v["scores"].get(f) for f in e["features"]] if v else []
            feat_scores = [s for s in feat_scores if s is not None]
            paths.append({
                "need": e["from"][5:], "need_label": cfg.LIFESTYLE_TH[e["from"][5:]], "weight": e["weight"],
                "attribute": a, "attribute_label": ATTRIBUTES[a][0], "car_id": cid, "car": name,
                "value": v["value"] if v else None,
                "score": round(sum(feat_scores) / len(feat_scores), 3) if feat_scores else None,
                "estimated": bool(v and v["estimated"]),
                "chunk": _attr_chunk(g, cid, a),
            })
        for a in attrs:
            ck = _attr_chunk(g, cid, a)
            if ck:
                picked.append(ck)
        for t in topics:
            picked += [k for k in g["chunks"] if k.startswith("car:%d:%s" % (cid, t))]
        for th in themes:
            picked.append("car:%d:owners:%s" % (cid, th))

    picked = [k for k in dict.fromkeys(picked) if k in g["chunks"]][:max_chunks]
    sources, cite = [], {}
    for k in picked:
        ch = g["chunks"][k]
        cite[k] = "S%d" % (len(sources) + 1)
        sources.append({"id": cite[k], "chunk": k, **{x: ch.get(x) for x in
                        ("car_id", "topic", "attr", "theme", "source_kind", "text", "url", "date", "estimated")}})
    for p in paths:
        p["source"] = cite.get(p.pop("chunk"))

    lines = []
    if paths:
        lines.append("เส้นทางในกราฟ (ความต้องการ → คุณสมบัติ (น้ำหนัก) → ค่าของรถ):")
        for p in paths:
            lines.append("  %s → %s (%d%%) → %s: %s%s%s" % (
                p["need_label"], p["attribute_label"], round(100 * p["weight"]), p["car"],
                p["value"] or "ไม่มีข้อมูล", " (ค่าประมาณ)" if p["estimated"] else "",
                (" [%s]" % p["source"]) if p["source"] else ""))
    if sources:
        lines.append("หลักฐาน (อ้างด้วยรหัสในวงเล็บ):")
        for s in sources:
            lines.append("  [%s] %s%s" % (s["id"], s["text"], (" — " + s["url"]) if s.get("url") else ""))
    return {"entities": ent, "car_ids": car_ids, "needs": needs, "paths": paths, "sources": sources,
            "context": "\n".join(lines)}
