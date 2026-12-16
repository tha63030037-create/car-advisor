# -*- coding: utf-8 -*-
"""Verification pass (16 Dec 2026): replace "Not yet verified" base specs (horsepower, airbags,
consumption, warranty) and unmatched prices with values read from a cited source.

Rules for this pass:
  * a value is changed only when a source states it for the trim whose price we show
    (official brand site first, then official-price articles such as headlightmag.com);
  * no value is inferred from another trim, a kW figure, or a list of airbag types without a count;
  * whatever no source confirmed stays in the car's "Not yet verified" list.

car_specs.json holds hand edits that build_car_specs.py does not reproduce, so this script edits
app/database.py, app/data/car_specs.json, app/data/car_specs_overrides.json and the audit CSV in
place instead of re-running the build.

Run once from the backend folder:  python3 scripts/verify_specs_2026_12_16.py
"""
import csv
import io
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
BACKEND = os.path.dirname(HERE)
DATA = os.path.join(BACKEND, "app", "data")
DB = os.path.join(BACKEND, "app", "database.py")
SPECS = os.path.join(DATA, "car_specs.json")
OV = os.path.join(DATA, "car_specs_overrides.json")
AUDIT = os.path.join(DATA, "car_specs_audit.csv")

sys.path.insert(0, HERE)
from verified_2026_12_16 import FINDINGS  # noqa: E402

DAY = "16 Dec 2026"
FIELD_WORD = {"horsepower": "horsepower", "airbags": "airbags", "consumption": "consumption", "warranty": "warranty"}
NYV = re.compile(r"(\s*)Not yet verified:([^.·]*)(\.?)", re.I)


def fmt(n):
    return format(n, ",")


def rewrite_source(src, cid, f):
    """Drop verified words from the 'Not yet verified' list, put a price segment first, append spec segments."""
    src = src or ""
    done = [FIELD_WORD[k] for k in f if k in FIELD_WORD]

    def fix(m):
        words = [w.strip() for w in m.group(2).split(",") if w.strip()]
        keep = [w for w in words if w.lower() not in done]
        if not keep:
            return m.group(3) if m.group(3) else ""
        return "%sNot yet verified: %s%s" % (m.group(1), ", ".join(keep), m.group(3))

    src = NYV.sub(fix, src).strip()
    segs = [s for s in src.split(" · ") if s.strip()]
    if "price" in f:
        price, note = f["price"]
        segs.insert(0, "Price %s (checked %s): %s" % (fmt(price), DAY, note))
    for k in ("horsepower", "airbags", "consumption", "warranty"):
        if k in f:
            if k == "warranty":
                y, km, note = f[k]
                val = "%d yr / %s km" % (y, fmt(km) if km < 999999 else "unlimited")
            else:
                val, note = f[k]
            segs.append("%s %s verified %s: %s" % (k.capitalize(), val, DAY, note))
    return " · ".join(segs)


def patch_db_line(line, f):
    if "price" in f:
        line = re.sub(r"'price': \d+", "'price': %d" % f["price"][0], line, count=1)
    if "horsepower" in f:
        line = re.sub(r"'horsepower': \d+", "'horsepower': %d" % f["horsepower"][0], line, count=1)
    if "airbags" in f:
        line = re.sub(r"'airbags': \d+", "'airbags': %d" % f["airbags"][0], line, count=1)
    if "consumption" in f:
        line = re.sub(r"'consumption': '[^']*'", "'consumption': '%s'" % f["consumption"][0], line, count=1)
    if "warranty" in f:
        y, km, _ = f["warranty"]
        line = re.sub(r"'warrantyYears': \d+", "'warrantyYears': %d" % y, line, count=1)
        line = re.sub(r"'warrantyKm': \d+", "'warrantyKm': %d" % km, line, count=1)
    return line


def main():
    raw = open(DB, encoding="utf-8", newline="").read()
    lines = raw.splitlines(keepends=True)
    seen = set()
    for i, line in enumerate(lines):
        m = re.match(r"\s*\{'id': (\d+),", line)
        if m and int(m.group(1)) in FINDINGS:
            cid = int(m.group(1))
            lines[i] = patch_db_line(line, FINDINGS[cid])
            seen.add(cid)
    missing = set(FINDINGS) - seen
    assert not missing, "ids not in database.py: %s" % sorted(missing)
    open(DB, "w", encoding="utf-8", newline="").write("".join(lines))

    specs = json.load(open(SPECS, encoding="utf-8"))
    for row in specs:
        f = FINDINGS.get(row["id"])
        if not f:
            continue
        row["source"] = rewrite_source(row.get("source"), row["id"], f)
        if "price" in f:
            row["price_thb_entry"] = f["price"][0]
        row["collected_on"] = "2026-12-16"
    with open(SPECS, "w", encoding="utf-8") as fh:
        json.dump(specs, fh, ensure_ascii=False, indent=2)
        fh.write("\n")

    ov = json.load(open(OV, encoding="utf-8"))
    for cid, f in FINDINGS.items():
        e = ov.get(str(cid))
        if e is None:
            continue  # car_specs.json carries this car's note; nothing to mirror
        if "source" in e:
            e["source"] = rewrite_source(e["source"], cid, f)
        if "price" in f and "price_thb_entry" in e:
            e["price_thb_entry"] = f["price"][0]
    with open(OV, "w", encoding="utf-8") as fh:
        json.dump(ov, fh, ensure_ascii=False, indent=2)
        fh.write("\n")

    by_id = {r["id"]: r for r in specs}
    text = open(AUDIT, encoding="utf-8-sig", newline="").read()
    rows = list(csv.reader(io.StringIO(text)))
    head = rows[0]
    for r in rows[1:]:
        cid = int(r[0])
        f = FINDINGS.get(cid)
        if not f:
            continue
        if "price" in f:
            r[head.index("price")] = str(f["price"][0])
        if "airbags" in f:
            r[head.index("airbags")] = str(f["airbags"][0])
        r[head.index("source")] = by_id[cid]["source"]
    with open(AUDIT, "w", encoding="utf-8-sig", newline="") as fh:
        csv.writer(fh).writerows(rows)
    print("updated %d cars" % len(FINDINGS))


if __name__ == "__main__":
    main()
