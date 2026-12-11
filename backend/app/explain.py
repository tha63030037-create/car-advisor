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
from typing import Any, Dict, List

from app import matching_config as cfg
from app.chat import PERSONA, _call_llm, pick_provider
from app.database import CARS
from app.matching import Criteria, recommend

EXPLAIN_PROMPT = PERSONA + """

ตอนนี้คุณกำลังอธิบายผลการจับคู่ให้ลูกค้าฟัง คุณจะได้รับ: เงื่อนไขของลูกค้า และรถ 3 คันพร้อมข้อมูลจากฐานข้อมูลและคะแนนรายเกณฑ์ เรียงตามอันดับแล้ว

สิ่งที่ต้องเขียน
- เหตุผลของแต่ละคัน 2–3 ประโยค โยงกับชีวิตจริงและสิ่งที่ลูกค้าบอกว่าสำคัญที่สุด ขึ้นต้นแต่ละคันด้วย "อันดับ N <ชื่อรุ่นตามที่ให้มา>"
- คันอันดับ 1 เขียนให้ชัดว่าทำไมรูมแนะนำคันนี้ อันดับ 2–3 บอกว่าเหมาะกับใครที่อาจชอบมากกว่า
- ตัวอย่างที่ดี: "รูมเลือกรุ่น A ให้คุณครับ ตัวรถที่สั้นกว่าและวงเลี้ยวที่แคบกว่าน่าจะช่วยตอนหักเข้าช่องจอดคอนโดได้ทุกวัน ส่วนที่ต้องแลกคือพื้นที่ท้ายรถ ถ้าของที่ขนเดือนละครั้งมีชิ้นใหญ่ ลองวัดชิ้นนั้นเทียบกับช่องเก็บของก่อนตัดสินใจครับ" ; ตัวอย่างที่แย่: "ทั้งสองรุ่นตอบโจทย์ไลฟ์สไตล์ที่แตกต่างกันครับ คุณสามารถเลือกได้ตามความชอบเลยครับ"
- ถ้าคันใดเกินงบ ให้บอกตรง ๆ ว่าเกินเท่าไร และได้อะไรเพิ่มมา
- ถ้าคันใดมี safety_warning ต้องบอกลูกค้าเรื่องผลทดสอบชนนั้นตรง ๆ ในเหตุผลของคันนั้น
- บอกข้อที่ต้องแลก (ข้อด้อย) ของแต่ละคันอย่างน้อย 1 ข้อ
- ปิดท้ายด้วย 1 ย่อหน้า เปรียบเทียบค่าใช้จ่ายต่อปี (พลังงาน + บำรุงรักษา) ของทั้ง 3 คัน

กติกา
- ใช้เฉพาะตัวเลขและคุณสมบัติที่อยู่ในข้อมูลที่ส่งมา ห้ามใช้ความรู้อื่นเกี่ยวกับรถรุ่นนั้น
- ค่าที่อยู่ใน estimated_fields ต้องบอกว่าเป็นค่าประมาณ
- ห้ามเปลี่ยนลำดับของรถ และห้ามพูดถึงรถรุ่นอื่นนอกจาก 3 คันนี้
- ห้ามพูดเรื่องไฟแนนซ์
- เขียนราคาและตัวเลขเป็นตัวเลขอารบิกพร้อมจุลภาค เช่น 1,399,000 บาท ห้ามเขียนเป็นคำอ่าน
- ถ้ามีรถน้อยกว่า 3 คัน ให้อธิบายเท่าที่มี ไม่ต้องขอโทษ
- ถ้ามี evidence (หลักฐานจาก GraphRAG) ให้ใส่รหัสหลักฐานต่อท้ายประโยคที่ใช้ข้อมูลนั้น เช่น [S3] ใช้เฉพาะรหัสที่ให้มา
- ตอบเป็นข้อความธรรมดา ไม่ใช้ markdown ไม่เกิน 220 คำ"""

ALL_NAMES = sorted({c["name"] for c in CARS}, key=len, reverse=True)


def _baht(n):
    return format(int(round(n)), ",")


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
        "estimated_fields": r["estimated_fields"],
    }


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
    costs = [r for r in top if r["annual_cost"]]
    if costs:
        cheap = min(costs, key=lambda r: r["annual_cost"]["total"])
        line = " · ".join("%s ~%s บาท/ปี" % (r["name"], _baht(r["annual_cost"]["total"])) for r in costs)
        parts.append("ค่าใช้จ่ายต่อปี (พลังงาน + บำรุงรักษา): %s — %s ประหยัดที่สุดครับ" % (line, cheap["name"]))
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


def explain(criteria: Criteria) -> Dict[str, Any]:
    c = criteria.model_copy(update={"top_n": 3})
    res = recommend(c)
    top = res["results"][:3]
    note = near_miss_text(res)
    if not top:
        return {"text": note or "ยังไม่มีรถที่ผ่านเงื่อนไขครับ ลองผ่อนเงื่อนไขดูนะครับ", "engine": "template", "ids": []}
    from app.chat import _graph_context, _keep_known_citations, _cited_sources
    g = _graph_context({"lifestyles": c.lifestyles}, "", [r["id"] for r in top])
    extra = {"sources": g["sources"] if g else [], "graph_paths": g["paths"] if g else []}
    provider, key = pick_provider()
    if provider:
        payload = {"criteria": c.model_dump(exclude={"top_n"}), "cars": [_facts(r) for r in top],
                   "evidence": g["context"] if g else ""}
        msgs = [{"role": "user", "content": json.dumps(payload, ensure_ascii=False)}]
        try:
            text = _call_llm(provider, key, EXPLAIN_PROMPT, msgs).strip()
            text = re.sub(r"[*#`]", "", text)
            # small models sometimes emit a stray glyph from another script inside Thai words
            text = re.sub(r"[^\u0000-\u024F\u0E00-\u0E7F\u2000-\u206F\u20AC\u0E3F]", "", text)[:2500]
            if text and text_is_grounded(text, top):
                text = _keep_known_citations(text, g)
                extra["sources"] = _cited_sources(text, g)
                return {"text": text + ("\n\n" + note if note else ""), "engine": "llm:" + provider, "ids": [r["id"] for r in top], **extra}
            print("[explain] LLM text failed the grounding check, using template")
        except Exception as e:
            print("[explain] LLM failed, using template:", repr(e)[:400])
    return {"text": template_text(top) + ("\n\n" + note if note else ""), "engine": "template", "ids": [r["id"] for r in top], **extra}
