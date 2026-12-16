"""Owner-thread questions in "1. ถามเฉพาะรุ่นนี้": only recent threads about the current car, each linked."""
from datetime import date

from app import checklist

TODAY = date(2026, 12, 16)
CAR = {"model": "Swift", "brand": "Suzuki"}


def th(tid, title, when):
    return {"id": tid, "title": title, "date": when}


def test_recent_symptom_thread_becomes_linked_question():
    qs = checklist._owner_checks(CAR, [th("1", "Suzuki Swift เวลาเบรคแล้วมีเสียงดัง", "2026-10-01")], TODAY)
    assert len(qs) == 1
    assert qs[0]["must"] == "จากเจ้าของรถบน Pantip"
    assert qs[0]["url"] == "https://pantip.com/topic/1"


def test_old_threads_old_model_years_and_mods_are_skipped():
    ths = [th("2", "Suzuki Swift เบรคมีเสียงดัง", "2021-01-01"),            # older than 3 years
           th("3", "Suzuki Swift 2014 เบรคมีเสียงดัง", "2026-10-01"),       # older generation
           th("4", "Swift ปี 2558 แอร์มีปัญหา", "2026-10-01"),              # Buddhist year, older generation
           th("5", "แนะนำเครื่องเสียง Suzuki Swift เสียงแตก", "2026-10-01"),  # audio, not a fault
           th("6", "Suzuki Swift เบรคมีเสียงดัง", None)]                      # no date
    assert checklist._owner_checks(CAR, ths, TODAY) == []


def test_old_generation_code_is_skipped():
    car = {"model": "Accord", "brand": "Honda"}
    ths = [th("7", "HONDA ACCORD G9 อาการแอร์ไม่เย็น", "2026-10-01")]
    assert checklist._owner_checks(car, ths, TODAY) == []


def test_topic_raised_by_more_owners_comes_first_and_says_how_many():
    ths = [th("8", "Suzuki Swift แอร์ไม่เย็น มีอาการ", "2026-11-01"),
           th("9", "Suzuki Swift เบรคมีเสียงดัง", "2026-10-01"),
           th("10", "Suzuki Swift เบรคมีอาการสั่น", "2026-09-01")]
    qs = checklist._owner_checks(CAR, ths, TODAY)
    assert "ระบบเบรก" in qs[0]["text"] and "2 กระทู้" in qs[0]["why"]
    assert "แอร์" in qs[1]["text"]


def test_sheet_carries_links_in_step_with_questions():
    from app.matching import CARS_V2
    for c in CARS_V2[:40]:
        for s in checklist.checklist(c["id"])["sections"]:
            assert len(s["must_url"]) == len(s["must"]) == len(s["must_src"])


# --- recurring issues from owners' comments (app/owner_issues.py, scripts/fetch_pantip_owners.py) ---
from app import owner_issues  # noqa: E402


def comment(no, mid, msg, replies=()):
    return {"comment_no": no, "user": {"mid": mid}, "message": msg,
            "replies": [{"reply_no": i + 1, "user": {"mid": m}, "message": t} for i, (m, t) in enumerate(replies)]}


def test_owner_report_needs_own_car_words_and_subject_with_symptom():
    assert owner_issues.issues_in(owner_issues.clean("รถผมใช้มา 2 ปี แอร์ไม่เย็นเลย")) == ["aircon"]
    assert not owner_issues.is_owner_report(owner_issues.clean("ได้ยินว่าแอร์ไม่เย็น จริงไหม"))
    assert owner_issues.issues_in(owner_issues.clean("ของผมแอร์เย็นดี เบรกก็ดี")) == []


def test_tally_counts_distinct_owners_and_keeps_no_text():
    import importlib.util
    import json
    import os
    spec = importlib.util.spec_from_file_location("fpo", os.path.join(os.path.dirname(__file__), "..", "scripts", "fetch_pantip_owners.py"))
    fpo = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(fpo)
    data = {"111": {"comments": [comment(1, 7, "รถผม<br>แอร์ไม่เย็น เข้าศูนย์สองรอบ"),
                                 comment(2, 7, "ของผมแอร์มีกลิ่นด้วย"),            # same person again
                                 comment(3, 9, "ไม่มีปัญหาครับ", [(12, "คันเราเกียร์กระตุกตอนรถติด")])]},
            "222": {"comments": [comment(1, 8, "ใช้มาปีนึง แอร์เสียแล้ว")]}}
    got = fpo.tally(data)
    assert got["aircon"]["owners"] == 2
    assert got["aircon"]["links"] == ["https://pantip.com/topic/111#comment1", "https://pantip.com/topic/222#comment1"]
    assert got["transmission"]["owners"] == 1
    assert "แอร์" not in json.dumps(got, ensure_ascii=False)


def test_recurring_issue_comes_before_title_questions(monkeypatch):
    fam = {"issues": {"aircon": {"owners": 3, "links": ["https://pantip.com/topic/5#comment2"]},
                      "brakes": {"owners": 1, "links": ["https://pantip.com/topic/6#comment1"]}}}
    monkeypatch.setattr(owner_issues, "_data", {"families": {"Suzuki|Swift": fam}})
    monkeypatch.setenv("OWNER_COMMENT_QUESTIONS", "1")
    ths = [th("1", "Suzuki Swift แอร์ไม่เย็น มีอาการ", "2026-10-01"),
           th("2", "Suzuki Swift เบรคมีเสียงดัง", "2026-10-01")]
    qs = checklist._owner_checks(CAR, ths, TODAY)
    assert qs[0]["url"] == "https://pantip.com/topic/5#comment2" and "3 คน" in qs[0]["why"]
    assert "ระบบเบรก" in qs[1]["text"]          # brakes: 1 owner is not enough, the title question stays
    assert len(qs) == 2 and not any("แอร์" in q["text"] and "ตั้งกระทู้" in q["text"] for q in qs)


def test_comment_questions_are_off_by_default(monkeypatch):
    """Retest 16 Dec 2026: matched comments were mostly not by owners of that model, so they are hidden."""
    fam = {"issues": {"aircon": {"owners": 3, "links": ["https://pantip.com/topic/5#comment2"]}}}
    monkeypatch.setattr(owner_issues, "_data", {"families": {"Suzuki|Swift": fam}})
    monkeypatch.delenv("OWNER_COMMENT_QUESTIONS", raising=False)
    ths = [th("2", "Suzuki Swift เบรคมีเสียงดัง", "2026-10-01")]
    qs = checklist._owner_checks(CAR, ths, TODAY)
    assert not any("หลายคนเล่า" in q["text"] for q in qs)
    assert qs and "ระบบเบรก" in qs[0]["text"] and qs[0]["url"].startswith("https://pantip.com/topic/")


def test_no_pantip_source_tag_without_a_link():
    from app.matching import CARS_V2
    for car in CARS_V2[:40]:
        for s in checklist.checklist(car["id"])["sections"]:
            for src, url in zip(s["must_src"], s["must_url"]):
                assert url or "Pantip" not in src, (car["id"], src)
