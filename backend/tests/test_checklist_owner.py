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
