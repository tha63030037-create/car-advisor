# In-app SUS questionnaire (12 Dec 2026): 10 SUS items + Q11 trust + Q12 understand + optional comment.
import os
import sys

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))
os.environ.setdefault("FEEDBACK_DATABASE_URL", "sqlite:///./test_feedback.db")
os.environ.setdefault("FEEDBACK_ADMIN_KEY", "test-secret-key")

import pytest
from fastapi.testclient import TestClient

from app.feedback_db import Base, engine
from app.main import app
from app.sus import sus_score, band

client = TestClient(app)
KEY = {"X-API-Key": os.environ["FEEDBACK_ADMIN_KEY"]}


@pytest.fixture(autouse=True)
def fresh_db():
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)
    yield
    Base.metadata.drop_all(bind=engine)
    engine.dispose()


def send(session, answers, trust=4, understand=3, **kw):
    body = {"kind": "sus", "session_id": session, "sus": answers, "trust": trust,
            "understand": understand, "consent": True, **kw}
    return client.post("/api/feedback", json=body)


BEST = [5, 1, 5, 1, 5, 1, 5, 1, 5, 1]
WORST = [1, 5, 1, 5, 1, 5, 1, 5, 1, 5]
NEUTRAL = [3] * 10


def test_sus_score_formula():
    assert sus_score(BEST) == 100.0
    assert sus_score(WORST) == 0.0
    assert sus_score(NEUTRAL) == 50.0
    # Brooke's worked pattern: odd (x-1), even (5-x), x2.5
    assert sus_score([4, 2, 4, 2, 4, 2, 4, 2, 4, 2]) == 75.0
    assert sus_score([4, 2, 4]) is None
    assert band(80.3).startswith("ดีมาก") and band(68).startswith("ดี ") and band(50).startswith("ควรปรับปรุง")


def test_sus_every_submission_counts_even_from_one_device():
    """16 Dec 2026: a shared phone passes between people, so a second answer from one device is a
    new respondent, not a replacement. Each row keeps its session_id and nth_from_device for dedupe."""
    assert send("a", WORST).status_code == 200
    assert send("a", BEST, trust=5, understand=5, message="ใช้ง่ายดี", flow_used="chat").status_code == 200
    assert send("b", NEUTRAL, trust=3, understand=1, flow_used="manual").status_code == 200
    s = client.get("/api/feedback/sus/summary", headers=KEY).json()
    assert s["respondents"] == 3 and s["total_submissions"] == 3
    assert s["devices"] == 2 and s["repeat_submissions"] == 1
    assert s["sus_mean"] == 50.0  # (0 + 100 + 50) / 3: a's first answer still counts
    assert s["sus_min"] == 0.0 and s["sus_max"] == 100.0
    assert s["by_flow_used"]["chat"] == {"n": 1, "sus_mean": 100.0}
    assert s["comments"][0]["message"] == "ใช้ง่ายดี"
    assert len(s["respondents_table"]) == 3
    csv_text = client.get("/api/feedback/sus", headers=KEY).text
    lines = csv_text.strip().splitlines()
    assert "nth_from_device" in lines[0] and len(lines) == 4  # header + 3 rows
    nth = {(l.split(",")[2], l.split(",")[3]) for l in lines[1:]}
    assert nth == {("a", "1"), ("a", "2"), ("b", "1")}


def test_sus_validation_and_admin_lock():
    assert send("a", [3] * 9).status_code == 422
    assert send("a", [0] + [3] * 9).status_code == 422
    assert send("a", NEUTRAL, trust=6).status_code == 422
    r = client.post("/api/feedback", json={"kind": "sus", "session_id": "x", "sus": NEUTRAL, "trust": 3,
                                           "understand": 3, "consent": False})
    assert r.status_code == 422
    assert client.get("/api/feedback/sus/summary").status_code == 401
    assert client.get("/api/feedback/sus").status_code == 401


def test_empty_summary():
    s = client.get("/api/feedback/sus/summary", headers=KEY).json()
    assert s["respondents"] == 0 and s["sus_mean"] is None and s["sus_band"] is None


def test_sus_summary_has_per_item_table():
    send("a", BEST, trust=5, understand=4, message="ดีมาก")
    send("b", NEUTRAL, trust=3, understand=3)
    s = client.get("/api/feedback/sus/summary", headers=KEY).json()
    assert s["item_means"][0]["counts"] == {"1": 0, "2": 0, "3": 1, "4": 0, "5": 1}
    assert s["trust_counts"]["5"] == 1 and s["understand_counts"]["3"] == 1
    t = s["respondents_table"]
    assert [r["no"] for r in t] == [1, 2] and t[0]["sus"] == BEST and t[0]["sus_score"] == 100.0
    assert t[0]["message"] == "ดีมาก"


def test_sus_excel_report():
    import io
    from openpyxl import load_workbook
    send("a", WORST)
    send("a", BEST, trust=5, understand=5, message="ใช้ง่ายดี", flow_used="chat")
    send("b", NEUTRAL, flow_used="manual")
    r = client.get("/api/feedback/sus/xlsx", headers=KEY)
    assert r.status_code == 200 and "spreadsheetml" in r.headers["content-type"]
    wb = load_workbook(io.BytesIO(r.content))
    assert wb.sheetnames == ["สรุป", "คะแนนรายคน", "คะแนนรายข้อ", "ความเห็น", "ข้อมูลดิบ"]
    per = wb["คะแนนรายคน"]
    assert per["A4"].value == "ลำดับ" and per["D4"].value == "ข้อ 1" and per["N4"].value == "คะแนน SUS"
    assert [per[f"N{i}"].value for i in (5, 6, 7)] == [0.0, 100.0, 50.0]  # every answer counts
    assert per["N8"].value.startswith("=AVERAGE(")
    items = wb["คะแนนรายข้อ"]
    assert items["A5"].value == 1 and items["H5"].value == 1 and items["A16"].value == 12
    assert wb["ข้อมูลดิบ"].max_row == 4  # header + 3 submissions
    raw = wb["ข้อมูลดิบ"]
    assert raw["S1"].value == "ครั้งที่ของเครื่องนี้" and [raw[f"S{i}"].value for i in (2, 3, 4)] == [1, 2, 1]
    assert client.get("/api/feedback/sus/xlsx").status_code == 401


def test_sus_excel_report_empty():
    r = client.get("/api/feedback/sus/xlsx", headers=KEY)
    assert r.status_code == 200 and r.content[:2] == b"PK"


def test_ratelimit_blocks_burst():
    import pytest
    from fastapi import HTTPException
    from app import ratelimit

    class R:
        headers = {"x-forwarded-for": "1.2.3.4"}
        client = None

    for _ in range(3):
        ratelimit.check(R, "t", 3, 60)
    with pytest.raises(HTTPException) as e:
        ratelimit.check(R, "t", 3, 60)
    assert e.value.status_code == 429


def test_group_on_shared_wifi_can_all_answer_sus():
    """Retest 16 Dec 2026: a class on one wifi shares one IP; each device must still get through."""
    from app import ratelimit
    ratelimit._hits.clear()
    for i in range(30):
        assert send(f"device-{i}", NEUTRAL).status_code == 200, i
    ratelimit._hits.clear()


def test_shared_phone_can_send_many_answers():
    """One phone passed around a group: 30 answers in an hour all go through."""
    from app import ratelimit
    ratelimit._hits.clear()
    for i in range(30):
        assert send("shared-phone", NEUTRAL).status_code == 200, i
    ratelimit._hits.clear()


def test_one_device_cannot_flood_sus():
    from app import ratelimit
    from app.feedback_router import SUS_PER_SESSION_HOUR
    ratelimit._hits.clear()
    codes = [send("same-device", NEUTRAL).status_code for _ in range(SUS_PER_SESSION_HOUR + 1)]
    assert set(codes[:-1]) == {200} and codes[-1] == 429
    ratelimit._hits.clear()


def test_admin_key_in_url_is_not_accepted():
    assert client.get("/api/feedback/sus/xlsx?api_key=" + KEY["X-API-Key"]).status_code == 401
    assert client.get("/api/feedback/sus/xlsx", headers=KEY).status_code == 200


def test_api_docs_off_on_vercel(monkeypatch):
    import importlib
    from app import main
    monkeypatch.setenv("VERCEL", "1")
    prod = TestClient(importlib.reload(main).app)
    assert prod.get("/docs").status_code == 404 and prod.get("/openapi.json").status_code == 404
    monkeypatch.delenv("VERCEL")
    importlib.reload(main)
