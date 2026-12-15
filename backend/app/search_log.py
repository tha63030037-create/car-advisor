# -*- coding: utf-8 -*-
"""
Anonymous search log for the IS evaluation: which budgets, uses and card weights
people pick and what the engine ranks first. Only written when the frontend marks
the call as a real user search (X-Source header), so the home-page demo personas
and the car-detail page's rank lookups are not counted.
Logging never breaks a recommendation: every failure is swallowed.
"""
import csv
import io
from collections import Counter
from typing import Optional

from app.feedback_db import SessionLocal, SearchLogModel

ALLOWED_SOURCES = {"form", "chat", "advisor", "refine", "quick", "steps"}


def _clean(v, n=64):
    if not v:
        return None
    v = str(v).strip()[:n]
    return v or None


def log_search(criteria, result, session_id: Optional[str], source: Optional[str]) -> Optional[int]:
    """Returns the new row id (so result clicks can point back to this ranking), or None."""
    source = _clean(source, 30)
    if source not in ALLOWED_SOURCES:
        return None
    try:
        rows = result.get("results") or []
        top = rows[0] if rows else {}
        pr = criteria.priorities
        priorities = pr.model_dump() if hasattr(pr, "model_dump") else (dict(pr) if pr else None)
        filters = {k: getattr(criteria, k, None) for k in (
            "brand_only", "brand_exclude", "brand_preferred", "seats_min",
            "fuel_only", "fuel_exclude", "min_ncap_stars")}
        filters = {k: v for k, v in filters.items() if v not in (None, [], "")}
        row = SearchLogModel(
            session_id=_clean(session_id),
            source=source,
            budget=int(criteria.budget) if criteria.budget else None,
            budget_stretch=criteria.budget_stretch,
            payment=_clean(criteria.payment, 20),
            monthly_income=int(criteria.monthly_income) if criteria.monthly_income else None,
            lifestyles=list(criteria.lifestyles or []),
            body_preferred=list(criteria.body_preferred or []),
            fuel_preferred=list(criteria.fuel_preferred or []),
            filters=filters or None,
            priorities=priorities,
            passed_filters=result.get("passed_filters"),
            top1_id=top.get("id"),
            top1_name=_clean(top.get("name"), 255),
            top1_score=top.get("score"),
            top3=[{"id": r.get("id"), "name": r.get("name"), "score": r.get("score")} for r in rows[:3]],
        )
        db = SessionLocal()
        try:
            db.add(row)
            db.commit()
            return row.id
        finally:
            db.close()
    except Exception as e:
        print(f"[search_log] skipped: {type(e).__name__}")
        return None


CSV_COLUMNS = ["id", "created_at", "session_id", "source", "budget", "budget_stretch", "payment",
               "monthly_income", "lifestyles", "body_preferred", "fuel_preferred", "filters",
               "priorities", "passed_filters", "top1_id", "top1_name", "top1_score", "top3"]


def row_dict(r):
    return {c: (getattr(r, c).isoformat() if c == "created_at" and getattr(r, c) else getattr(r, c))
            for c in CSV_COLUMNS}


def to_csv(rows) -> str:
    import json
    buf = io.StringIO()
    buf.write("﻿")  # Excel opens Thai text correctly with a BOM
    w = csv.DictWriter(buf, fieldnames=CSV_COLUMNS)
    w.writeheader()
    for r in rows:
        d = row_dict(r)
        for k, v in d.items():
            if isinstance(v, (list, dict)):
                d[k] = json.dumps(v, ensure_ascii=False)
        w.writerow(d)
    return buf.getvalue()


def summarize(rows):
    budgets = sorted(r.budget for r in rows if r.budget)
    life = Counter(l for r in rows for l in (r.lifestyles or []))
    top1 = Counter(r.top1_name for r in rows if r.top1_name)
    sources = Counter(r.source for r in rows)
    first_card = Counter()
    for r in rows:
        p = r.priorities or {}
        if p:
            best = max(p.values())
            for k, v in p.items():
                if v == best:
                    first_card[k] += 1
    # how important users rate each of the 5 ranking cards (zone 3 = most important, 1 = least)
    importance = {}
    with_pr = [r.priorities for r in rows if r.priorities]
    for card in ("budget", "lifestyle", "design", "powertrain", "brand"):
        vals = [int(p[card]) for p in with_pr if p.get(card) in (1, 2, 3)]
        if vals:
            importance[card] = {
                "mean": round(sum(vals) / len(vals), 2),
                "n": len(vals),
                "zone_counts": {z: vals.count(z) for z in (3, 2, 1)},
            }
    importance = dict(sorted(importance.items(), key=lambda kv: -kv[1]["mean"]))
    return {
        "priority_importance": importance,
        "searches_with_priorities": len(with_pr),
        "total_searches": len(rows),
        "unique_sessions": len({r.session_id for r in rows if r.session_id}),
        "by_source": dict(sources),
        "budget_median": budgets[len(budgets) // 2] if budgets else None,
        "budget_min": budgets[0] if budgets else None,
        "budget_max": budgets[-1] if budgets else None,
        "lifestyles": dict(life.most_common()),
        "top_priority_cards": dict(first_card.most_common()),
        "top1_cars": dict(top1.most_common(10)),
    }
