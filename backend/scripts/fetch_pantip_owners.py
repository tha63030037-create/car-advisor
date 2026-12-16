"""Count recurring problems that owners report in the comments of recent Pantip threads.

Input: app/data/pantip_reviews.json (thread ids per car, from fetch_pantip.py).
For each model family (siblings such as City and City e:HEV share one), it reads the public
comments of up to MAX_THREADS recent threads (last 3 years, current generation, not about
audio/mods) and keeps, per issue in app/owner_issues.ISSUES:
  owners - how many different commenters described it as their own car's problem
  links  - up to 3 links to those comments
No comment text, user names or user ids are written to disk. robots.txt (checked 16 Dec 2026)
disallows only /ads.php for general crawlers; requests are spaced DELAY seconds apart.

Run:  python3 scripts/fetch_pantip_owners.py   (after fetch_pantip.py; the weekly Action runs both)
Writes app/data/owner_issues.json.
"""
import json
import os
import sys
import time
from datetime import date

import httpx

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from app import owner_issues as oi  # noqa: E402
from app.checklist import _base, _owner_title_ok  # noqa: E402
from app.matching import CARS_V2 as CARS  # noqa: E402

DATA = os.path.join(os.path.dirname(__file__), "..", "app", "data")
OUT = os.path.join(DATA, "owner_issues.json")
UA = "Mozilla/5.0 (compatible; AICarAdvisor/1.0; NIDA independent study; +https://car-advisor-three.vercel.app)"
DELAY = 1.5
MAX_THREADS = 12          # per model family, newest first
COMMENTS = "https://pantip.com/forum/topic/render_comments?tid={tid}&param=story1&type=1"


def family_threads():
    with open(os.path.join(DATA, "pantip_reviews.json"), encoding="utf-8") as f:
        pantip = json.load(f)["cars"]
    fams = {}
    for car in CARS:
        key = oi.family_key(*_base(car))
        fam = fams.setdefault(key, {"cars": [], "threads": {}})
        fam["cars"].append(car["id"])
        for t in (pantip.get(str(car["id"])) or {}).get("threads", []):
            if _owner_title_ok(" ".join(t["title"].split()), t.get("date")):
                fam["threads"][t["id"]] = t.get("date")
    return fams


def comments_of(data):
    """Top-level comments and their replies as (comment_no, reply_no or None, user_mid, text)."""
    for c in data.get("comments") or []:
        mid = (c.get("user") or {}).get("mid")
        yield c.get("comment_no"), None, mid, c.get("message") or ""
        for r in c.get("replies") or []:
            yield c.get("comment_no"), r.get("reply_no"), (r.get("user") or {}).get("mid"), r.get("message") or ""


def tally(threads_json):
    """threads_json: {tid: comments JSON}. Returns {issue: {"owners": n, "links": [...]}}."""
    owners, links = {}, {}
    for tid, data in threads_json.items():
        for no, _reply, mid, raw in comments_of(data):
            text = oi.clean(raw)
            if not mid or not oi.is_owner_report(text):
                continue
            for k in oi.issues_in(text):
                owners.setdefault(k, set()).add(mid)
                url = f"https://pantip.com/topic/{tid}#comment{no}"
                if len(links.setdefault(k, [])) < 3 and not any(u.startswith(f"https://pantip.com/topic/{tid}#") for u in links[k]):
                    links[k].append(url)
    return {k: {"owners": len(v), "links": links[k]} for k, v in owners.items()}


def main():
    fams = family_threads()
    out = {}
    with httpx.Client(headers={"User-Agent": UA, "Accept-Language": "th", "X-Requested-With": "XMLHttpRequest"},
                      follow_redirects=True, timeout=20) as client:
        for n, (key, fam) in enumerate(sorted(fams.items()), 1):
            tids = sorted(fam["threads"], key=lambda t: fam["threads"][t] or "", reverse=True)[:MAX_THREADS]
            got = {}
            for tid in tids:
                try:
                    r = client.get(COMMENTS.format(tid=tid))
                    if r.status_code == 200:
                        got[tid] = r.json()
                except (httpx.HTTPError, ValueError) as e:
                    print("  !", tid, repr(e)[:80])
                time.sleep(DELAY)
            issues = tally(got)
            if issues:
                out[key] = {"cars": fam["cars"], "threads_read": len(got), "issues": issues}
            print("%3d/%d %-28s threads %2d  %s" % (n, len(fams), key, len(got),
                  ", ".join(f"{k}:{v['owners']}" for k, v in issues.items()) or "-"))
    payload = {"source": "Pantip public comments of recent threads; counts and links only, no text or names",
               "fetched": date.today().isoformat(), "min_owners": oi.MIN_OWNERS, "families": out}
    with open(OUT, "w", encoding="utf-8") as f:
        json.dump(payload, f, ensure_ascii=False, indent=1)
        f.write("\n")
    ready = sum(1 for v in out.values() if any(i["owners"] >= oi.MIN_OWNERS for i in v["issues"].values()))
    print(f"families with a recurring owner issue: {ready} / {len(fams)}")


if __name__ == "__main__":
    main()
