# -*- coding: utf-8 -*-
"""
Anonymous result-click log for validating the recommendations (IS evaluation):
after the ranking is shown, which rank does the user open? If people mostly open
rank 1-3, the SAW weights match what they want; if they skip to rank 7, the weights
need another look. Logging never breaks the page: every failure is swallowed.
"""
import csv
import io
import json
from collections import Counter
from typing import Optional

from app.feedback_db import SessionLocal, ResultClickModel

# like / pass / ask / select = match-card & final selection buttons
ALLOWED_ACTIONS = {"detail", "official", "score", "showroom", "compare", "chat_pick", "like", "pass", "ask", "select"}
# quick = the 3 main questions, steps = guided advisor steps, compare = /compare page,
# car_page = "select" on /car/:id by someone who answered the questions this visit and this car is in their ranking,
# browse = "select" on /car/:id by someone who came from the all-cars list without answering (no ranking at all)
ALLOWED_SOURCES = {"form", "chat", "refine", "advisor", "quick", "steps", "compare", "car_page", "browse"}
# Clicks that did not come from a ranking the visitor was shown: kept, but never counted in the rank numbers
UNRANKED_SOURCES = {"browse"}


def is_untagged_car_page_select(r) -> bool:
    """
    Rows written before the browse fix: the /car/:id button logged source "form", rank 1 (or the car's rank
    when the visitor had answered) and no search_id, so a browse-only pick looked like a step-4 pick from the
    results. The advisor always sends a search_id, so these rows can be told apart; until they are re-tagged
    (see docs/sql/tag_browse_selects.sql) they are left out of the rank numbers.
    """
    return r.source == "form" and r.action == "select" and not r.search_id


def is_ranked_click(r) -> bool:
    return r.source not in UNRANKED_SOURCES and (r.rank or 0) >= 1 and not is_untagged_car_page_select(r)


def _int(v, lo, hi):
    try:
        v = int(v)
    except (TypeError, ValueError):
        return None
    return v if lo <= v <= hi else None


def _str(v, n):
    if v is None:
        return None
    v = str(v).strip()[:n]
    return v or None


def log_click(payload: dict) -> bool:
    """payload: car_id, rank, action, source, session_id, search_id, car_name. Bad input is ignored."""
    if not isinstance(payload, dict):
        return False
    car_id = _int(payload.get("car_id"), 1, 100000)
    action = _str(payload.get("action"), 30)
    source = _str(payload.get("source"), 30)
    # a browse click has no ranking behind it: stored as rank 0 ("not ranked") whatever the page sent
    rank = 0 if source in UNRANKED_SOURCES else _int(payload.get("rank"), 1, 100)
    if car_id is None or rank is None or action not in ALLOWED_ACTIONS or source not in ALLOWED_SOURCES:
        return False
    try:
        db = SessionLocal()
        try:
            db.add(ResultClickModel(
                session_id=_str(payload.get("session_id"), 64),
                source=source,
                search_id=None if source in UNRANKED_SOURCES else _int(payload.get("search_id"), 1, 2_000_000_000),
                car_id=car_id,
                car_name=_str(payload.get("car_name"), 255),
                rank=rank,
                action=action,
            ))
            db.commit()
        finally:
            db.close()
        return True
    except Exception as e:
        print(f"[result_click] skipped: {type(e).__name__}")
        return False


CSV_COLUMNS = ["id", "created_at", "session_id", "source", "search_id", "car_id", "car_name", "rank", "action"]


def row_dict(r):
    return {c: (getattr(r, c).isoformat() if c == "created_at" and getattr(r, c) else getattr(r, c))
            for c in CSV_COLUMNS}


def to_csv(rows) -> str:
    buf = io.StringIO()
    buf.write("﻿")  # Excel opens Thai text correctly with a BOM
    w = csv.DictWriter(buf, fieldnames=CSV_COLUMNS)
    w.writeheader()
    for r in rows:
        w.writerow(row_dict(r))
    return buf.getvalue()


def _pct(n, d):
    return round(100.0 * n / d, 1) if d else None


def summarize(rows):
    """
    Two views for the report, counted only over clicks on a ranking the visitor was shown:
    - all clicks: share of clicks on rank 1 / top 3 / top 5
    - first click per ranking (per search_id, or per session when there is no search id):
      share whose first opened car was rank 1 / in the top 3 (the cleaner "did we rank right" number)
    Picks made from the all-cars list without answering (source "browse") are reported on their own,
    and old untagged /car/:id picks are counted but kept out of the rank numbers.
    """
    all_rows = sorted(rows, key=lambda r: (r.created_at or 0, r.id or 0))
    rows = [r for r in all_rows if is_ranked_click(r)]
    browse = [r for r in all_rows if r.source in UNRANKED_SOURCES]
    untagged = [r for r in all_rows if is_untagged_car_page_select(r)]
    total = len(rows)
    ranks = [r.rank for r in rows]
    first = {}
    for r in rows:
        key = ("s", r.search_id) if r.search_id else ("u", r.session_id or f"row{r.id}")
        first.setdefault(key, r)
    firsts = [r.rank for r in first.values()]
    return {
        "total_clicks": total,
        "unique_sessions": len({r.session_id for r in rows if r.session_id}),
        "rankings_with_a_click": len(firsts),
        "pct_clicks_rank1": _pct(sum(1 for k in ranks if k == 1), total),
        "pct_clicks_top3": _pct(sum(1 for k in ranks if k <= 3), total),
        "pct_clicks_top5": _pct(sum(1 for k in ranks if k <= 5), total),
        "pct_first_click_rank1": _pct(sum(1 for k in firsts if k == 1), len(firsts)),
        "pct_first_click_top3": _pct(sum(1 for k in firsts if k <= 3), len(firsts)),
        "clicks_by_rank": {str(k): v for k, v in sorted(Counter(ranks).items())},
        "by_action": dict(Counter(r.action for r in rows).most_common()),
        "by_source": dict(Counter(r.source for r in all_rows).most_common()),
        "most_clicked_cars": dict(Counter(r.car_name for r in rows if r.car_name).most_common(10)),
        "all_rows": len(all_rows),
        "browse": {
            "selects": sum(1 for r in browse if r.action == "select"),
            "clicks": len(browse),
            "unique_sessions": len({r.session_id for r in browse if r.session_id}),
            "most_selected_cars": dict(Counter(r.car_name for r in browse if r.car_name and r.action == "select").most_common(10)),
        },
        "untagged_car_page_selects": len(untagged),
    }


def parse_body(raw: bytes) -> Optional[dict]:
    """The page sends the click with navigator.sendBeacon as text/plain JSON (no CORS preflight)."""
    try:
        data = json.loads(raw.decode("utf-8")[:4000])
        return data if isinstance(data, dict) else None
    except Exception:
        return None
