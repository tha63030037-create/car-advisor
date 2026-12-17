# -*- coding: utf-8 -*-
"""
SUS (System Usability Scale) scoring and summary for the in-app questionnaire.

Score (Brooke 1996): odd items contribute (answer - 1), even items (5 - answer); sum x 2.5 -> 0..100.
Reading the mean (Sauro 2011; Bangor, Kortum & Miller 2009): 68 = average of ~500 studies,
80.3+ = top 10% (grade A), below 51 = bottom 15% (grade F).
"""
import csv
import datetime
import io
import statistics
from typing import List, Optional

Q11_TH = "ฉันเชื่อว่ารถที่ KUI CAR แนะนำ เหมาะกับงบและการใช้งานของฉันจริง"
Q12_TH = "ฉันเข้าใจว่าทำไมรถแต่ละคันได้คะแนนเท่านั้น"
FLOW_TH = {"quick": "3 คำถามหลัก", "steps": "ทีละข้อ", "chat": "แชท", "manual": "ตอบเอง", "both": "ทั้งสองแบบ",
           "compare": "หน้าเทียบรถ", "unknown": "ไม่ระบุ"}
TH_TZ = datetime.timezone(datetime.timedelta(hours=7))

SUS_ITEMS_TH = [
    "ฉันคิดว่าอยากใช้ KUI CAR บ่อย ๆ เวลาหาข้อมูลซื้อรถ",
    "ฉันรู้สึกว่า KUI CAR ซับซ้อนเกินความจำเป็น",
    "ฉันคิดว่า KUI CAR ใช้งานง่าย",
    "ฉันคิดว่าต้องมีคนช่วยอธิบายทุกขั้นตอน ถึงจะใช้ KUI CAR ได้",
    "ฉันรู้สึกว่าส่วนต่าง ๆ ของ KUI CAR (แชท ผลแนะนำ รายละเอียดรถ เทียบรถ) ทำงานเชื่อมกันได้ดี",
    "ฉันรู้สึกว่า KUI CAR มีหลายจุดที่ไม่สอดคล้องกัน",
    "ฉันคิดว่าคนส่วนใหญ่น่าจะเรียนรู้วิธีใช้ KUI CAR ได้เร็ว",
    "ฉันรู้สึกว่า KUI CAR ใช้งานยุ่งยาก",
    "ฉันรู้สึกมั่นใจขณะใช้งาน KUI CAR",
    "ฉันต้องเรียนรู้หลายอย่างก่อนจะใช้ KUI CAR ได้",
]


def sus_score(answers: List[int]) -> Optional[float]:
    if not answers or len(answers) != 10 or any(not isinstance(a, int) or a < 1 or a > 5 for a in answers):
        return None
    total = sum((a - 1) if i % 2 == 0 else (5 - a) for i, a in enumerate(answers))
    return total * 2.5


def band(score: Optional[float]) -> Optional[str]:
    """Thai label for a SUS score."""
    if score is None:
        return None
    if score >= 80.3:
        return "ดีมาก (เกรด A, กลุ่ม 10% บนสุด)"
    if score >= 68:
        return "ดี (สูงกว่าค่าเฉลี่ย 68)"
    if score >= 51:
        return "พอใช้ (ต่ำกว่าค่าเฉลี่ย 68)"
    return "ควรปรับปรุง (ต่ำกว่า 51, เกรด F)"


def answers_of(row) -> Optional[dict]:
    cr = row.category_ratings or {}
    sus = [cr.get(f"sus_{i}") for i in range(1, 11)]
    if any(v is None for v in sus):
        return None
    return {"sus": [int(v) for v in sus], "trust": cr.get("trust"), "understand": cr.get("understand")}


def nth_per_device(rows) -> dict:
    """{row id: 1, 2, 3...} = which submission this was from its browser (session_id).
    Every submission counts as its own respondent (shared phones, group testing); this number and
    the session_id column let the research data drop repeats later if needed."""
    seen, nth = {}, {}
    for r in sorted(rows, key=lambda r: (r.created_at or 0, r.id or 0)):
        seen[r.session_id] = seen.get(r.session_id, 0) + 1
        nth[r.id] = seen[r.session_id]
    return nth


def _mean(vals):
    vals = [v for v in vals if isinstance(v, (int, float))]
    return round(float(statistics.mean(vals)), 2) if vals else None


def summarize(rows):
    nth = nth_per_device(rows)
    parsed = [(r, answers_of(r)) for r in rows]
    parsed = [(r, a) for r, a in parsed if a]
    scores = [sus_score(a["sus"]) for _, a in parsed]
    n = len(scores)
    mean = round(float(statistics.mean(scores)), 1) if n else None
    return {
        "respondents": n,
        "total_submissions": len(rows),
        "devices": len({r.session_id for r, _ in parsed}),
        "repeat_submissions": sum(1 for r, _ in parsed if nth.get(r.id, 1) > 1),
        "sus_mean": mean,
        "sus_median": round(statistics.median(scores), 1) if n else None,
        "sus_sd": round(statistics.stdev(scores), 1) if n >= 2 else None,
        "sus_min": min(scores) if n else None,
        "sus_max": max(scores) if n else None,
        "sus_band": band(mean),
        "pct_at_or_above_68": round(100.0 * sum(1 for s in scores if s >= 68) / n, 1) if n else None,
        "benchmark": {"average": 68, "grade_a": 80.3, "grade_f_below": 51},
        "item_means": [
            {"item": i + 1, "text": SUS_ITEMS_TH[i], "positive": i % 2 == 0,
             "mean": _mean([a["sus"][i] for _, a in parsed]),
             "counts": _counts([a["sus"][i] for _, a in parsed])}
            for i in range(10)
        ],
        "trust_counts": _counts([a["trust"] for _, a in parsed]),
        "understand_counts": _counts([a["understand"] for _, a in parsed]),
        "respondents_table": [
            {"no": i + 1, "created_at": _th_time(r.created_at), "flow_used": flow_of(r),
             "sus": a["sus"], "sus_score": sus_score(a["sus"]), "trust": a["trust"],
             "understand": a["understand"], "message": r.message or ""}
            for i, (r, a) in enumerate(sorted(parsed, key=lambda p: (p[0].created_at or 0, p[0].id or 0)))
        ],
        "trust_mean": _mean([a["trust"] for _, a in parsed]),
        "understand_mean": _mean([a["understand"] for _, a in parsed]),
        "by_flow_used": _by_flow(parsed),
        "comments": [
            {"created_at": _th_time(r.created_at),
             "sus": sus_score(a["sus"]), "message": r.message}
            for r, a in sorted(parsed, key=lambda p: p[0].created_at or 0, reverse=True)
            if (r.message or "").strip()
        ][:50],
    }


def _counts(vals):
    """How many people picked 1..5 for one item."""
    return {str(k): sum(1 for v in vals if v == k) for k in range(1, 6)}


def _th_time(dt) -> Optional[str]:
    """Stored times are UTC; show Thai time (UTC+7) in the admin page and the Excel report."""
    if not dt:
        return None
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=datetime.timezone.utc)
    return dt.astimezone(TH_TZ).strftime("%Y-%m-%d %H:%M")


def flow_of(row) -> str:
    """How the respondent searched (chat / manual / both), stored as reasons[1]."""
    rs = row.reasons or []
    return (rs[1] if len(rs) > 1 and rs[1] else "unknown")


def _by_flow(parsed):
    groups = {}
    for r, a in parsed:
        groups.setdefault(flow_of(r), []).append(sus_score(a["sus"]))
    return {k: {"n": len(v), "sus_mean": round(float(statistics.mean(v)), 1)} for k, v in groups.items()}


def to_csv(rows) -> str:
    buf = io.StringIO()
    buf.write("﻿")  # Excel opens Thai text correctly with a BOM
    w = csv.writer(buf)
    w.writerow(["id", "created_at_utc", "session_id", "nth_from_device"] + [f"q{i}" for i in range(1, 11)]
               + ["sus_score", "q11_trust", "q12_understand", "flow_used", "comment"])
    nth = nth_per_device(rows)
    for r in sorted(rows, key=lambda r: (r.created_at or 0, r.id or 0)):
        a = answers_of(r)
        if not a:
            continue
        flow = flow_of(r)
        w.writerow([r.id, r.created_at.strftime("%Y-%m-%d %H:%M:%S") if r.created_at else "", r.session_id, nth.get(r.id, 1)]
                   + a["sus"] + [sus_score(a["sus"]), a["trust"], a["understand"], flow, r.message or ""])
    return buf.getvalue()
