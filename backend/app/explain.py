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
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field

from app import matching_config as match_cfg
from app.chat import PERSONA, _call_llm, pick_provider
from app.database import CARS
from app.matching import CARS_V2, Criteria, annual_cost, recommend, safety_warning, score_specific_cars
cfg = match_cfg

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


def _run_llm_grounded(prompt: str, payload: Dict[str, Any], allowed: List[Dict[str, Any]], g: Any):
    """Call LLM and accept the reply only when it names every allowed car and invents none."""
    from app.chat import _cited_sources, _keep_known_citations
    provider, key = pick_provider()
    if not provider:
        return None, None, None
    msgs = [{"role": "user", "content": json.dumps(payload, ensure_ascii=False)}]
    try:
        text = _call_llm(provider, key, prompt, msgs).strip()
        text = re.sub(r"[*#`]", "", text)
        # small models sometimes emit a stray glyph from another script inside Thai words
        text = re.sub(r"[^\u0000-\u024F\u0E00-\u0E7F\u2000-\u206F\u20AC\u0E3F]", "", text)[:2500]
        if text and text_is_grounded(text, allowed):
            text = _keep_known_citations(text, g)
            return text, "llm:" + provider, _cited_sources(text, g)
        print("[explain] LLM text failed the grounding check, using template")
    except Exception as e:
        print("[explain] LLM failed, using template:", repr(e)[:400])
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
    payload = {"criteria": c.model_dump(exclude={"top_n"}), "cars": [_facts(r) for r in top],
               "evidence": g["context"] if g else ""}
    text, engine, cited = _run_llm_grounded(EXPLAIN_PROMPT, payload, top, g)
    if text and engine:
        extra["sources"] = cited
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
- ห้ามพูดเรื่องไฟแนนซ์หรือการจัดอันดับความน่าเชื่อถือของดาวชนข้ามสถาบัน NCAP
- เขียนราคาและตัวเลขเป็นตัวเลขอารบิกพร้อมจุลภาค เช่น 1,399,000 บาท
- ถ้ามี evidence (หลักฐานจาก GraphRAG) ให้ใส่รหัสหลักฐานต่อท้ายประโยคที่ใช้ข้อมูลนั้น เช่น [S2] ใช้เฉพาะรหัสที่ให้มา
- ตอบเป็นข้อความธรรมดา ไม่ใช้ markdown ไม่เกิน 240 คำ"""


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
        "horsepower": car.get("horsepower"),
        "economy": car.get("economy"),
        "economy_unit": car.get("economy_unit"),
        "warrantyYears": car.get("warrantyYears"),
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
        "estimated_fields": r.get("estimated_fields", []),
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


def compare_template_text(entries: List[Dict[str, Any]], personalized: bool) -> str:
    parts = []
    if personalized:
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

    costs = [r for r in entries if r.get("annual_cost")]
    if costs:
        cheap = min(costs, key=lambda r: r["annual_cost"]["total"])
        line = " · ".join("%s ~%s บาท/ปี" % (r["name"], _baht(r["annual_cost"]["total"])) for r in costs)
        parts.append("ค่าใช้จ่ายต่อปี (พลังงาน + บำรุงรักษา): %s — %s ประหยัดที่สุดครับ" % (line, cheap["name"]))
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
        winner_id: Optional[int] = top["id"]
        winner_reason: Optional[str] = "เข้ากับคุณสูงสุด %d%% (ด้านราคา %d/100 · การใช้งานและสเปก %d/100%s)" % (
            round(top["score"]), round(top["price_score"]), round(top["fit_score"]),
            (" · เด่นเรื่อง" + top_labels) if top_labels else "",
        )
    else:
        entries = [_unpersonalized_entry(by_id[cid]) for cid in valid_ids]
        winner_id = None
        winner_reason = None

    ids = [e["id"] for e in entries]
    lifestyles = list(req.criteria.lifestyles) if req.criteria else []
    from app.chat import _graph_context
    g = _graph_context({"lifestyles": lifestyles}, "", ids)
    extra = {"sources": g["sources"] if g else [], "graph_paths": g["paths"] if g else []}

    payload: Dict[str, Any] = {
        "mode": "personalized" if personalized else "neutral",
        "criteria": req.criteria.model_dump(exclude={"top_n"}) if req.criteria else None,
        "cars": [_compare_facts(e, personalized) for e in entries],
        "evidence": g["context"] if g else "",
    }
    text, engine, cited = _run_llm_grounded(COMPARE_EXPLAIN_PROMPT, payload, entries, g)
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
        "cars": cars_summary,
        **extra,
    }
