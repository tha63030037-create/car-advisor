# -*- coding: utf-8 -*-
import os, sys
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))
for _k in ("ANTHROPIC_API_KEY", "GEMINI_API_KEY", "GROQ_API_KEY"):
    os.environ.pop(_k, None)
from fastapi.testclient import TestClient
from app.main import app
from app.explain import text_is_grounded, ALL_NAMES

client = TestClient(app)
CRIT = {"budget": 900000, "budget_stretch": 0.15, "lifestyles": ["camping", "pets"],
        "priorities": {"budget": 2, "lifestyle": 3, "running_cost": 2, "safety": 3, "design": 1}}


def test_explain_template_names_exactly_the_top3():
    top = client.post("/api/v2/recommend", json={**CRIT, "top_n": 3}).json()["results"]
    r = client.post("/api/explain", json=CRIT).json()
    assert r["engine"] == "template"
    assert r["ids"] == [c["id"] for c in top]
    for c in top:
        assert c["name"] in r["text"]
    assert text_is_grounded(r["text"], top)


def test_grounding_rejects_other_cars_and_missing_ones():
    top = client.post("/api/v2/recommend", json={**CRIT, "top_n": 3}).json()["results"]
    names = [c["name"] for c in top]
    outsider = next(n for n in ALL_NAMES if n not in names and len(n) >= 6 and not any(n in m for m in names))
    good = " ".join(names)
    assert text_is_grounded(good, top)
    assert not text_is_grounded(good + " ลองดู " + outsider, top)
    # leave out a car whose name is not part of another top-3 name (e.g. "Hilux Travo" in "Hilux Travo Smart Cab")
    drop = next(n for n in names if not any(n != m and n in m for m in names))
    assert not text_is_grounded(" ".join(n for n in names if n != drop), top)


def test_chat_done_flag_and_health():
    r = client.post("/api/chat", json={"messages": [{"role": "user", "content": "งบ 8 แสน ขับในเมือง ห้ามเกินงบ ไม่จำกัดยี่ห้อ ความปลอดภัยสำคัญสุด"}],
                                       "criteria": {}, "asked": ["usage", "lifestyle", "budget", "stretch", "brand"]}).json()
    assert r["ready"] is True
    assert "done" in r
    h = client.get("/api/health").json()
    assert h["llm"].startswith("none")


# ---- fact checks on the ranking explanation (bugs seen live 13 Dec 2026)
from app import explain as ex
from app.matching import Criteria as _C, recommend as _rec


_PIN_IDS = [139, 209, 196]  # BYD Atto 2, Omoda 4 EV, Changan Nevo Q05 (the 13 Dec live top 3)


def _top_city_kids():
    # these fact checks were written on the 13 Dec top 3; the 14 Dec scoring changes reorder that search,
    # so the three cars are pinned (scored on city use, which keeps their order) — the checks test the
    # explanation text, not the ranking
    from app.matching import score_specific_cars
    c = _C(budget=900000, lifestyles=["city"], body_preferred=["suv"], top_n=3)
    return c, score_specific_cars(_PIN_IDS, c)


import pytest


@pytest.fixture(autouse=True)
def _pin_ranking(monkeypatch):
    real = ex.recommend

    def pinned(c, *a, **k):
        res = real(c, *a, **k)
        if c.budget == 900000 and c.lifestyles == ["city"] and c.body_preferred == ["suv"]:
            res = dict(res, results=_top_city_kids()[1][: c.top_n])
        return res
    monkeypatch.setattr(ex, "recommend", pinned)


def test_payload_carries_precomputed_comparisons():
    c, top = _top_city_kids()
    names = [r["name"] for r in top]
    assert names == ["BYD Atto 2", "Omoda 4 EV", "Changan Nevo Q05"]
    assert ex._budget_status(top[1], c.budget).startswith("อยู่ในงบ")
    vs = " ".join(ex._vs_first(top[1], top[0]))
    assert "แพงกว่าอันดับ 1 อยู่ 139,100 บาท" in vs
    assert "ยาวกว่าอันดับ 1 อยู่ 114 มม." in vs
    assert ex._group_facts(top)["ค่าใช้จ่ายต่อปีน้อยที่สุด"] == "Changan Nevo Q05"
    assert ex._group_facts(top)["ราคาถูกที่สุด"] == "BYD Atto 2 และ Changan Nevo Q05"


def test_fact_check_catches_the_live_mistakes():
    c, top = _top_city_kids()
    bad = ("อันดับ 1 BYD Atto 2 ราคา 629,900 บาท ตัวรถสั้นเหมาะกับเมืองครับ\n"
           "อันดับ 2 Omoda 4 EV ราคา 769,000 บาท อาจทำให้งบต้องขยาย 15% (เกิน 900,000 บาท) "
           "ตัวรถเล็กกว่าเล็กน้อย 4,424 มม. ครับ\n"
           "อันดับ 3 Changan Nevo Q05 ราคา 629,900 บาท มีผลชน 5 ดาวครับ\n"
           "Omoda 4 EV มีค่าใช้จ่ายต่อปีต่ำที่สุด 12,874 บาทครับ")
    probs = " | ".join(ex.explain_problems(bad, top, c.budget))
    assert "Omoda 4 EV ราคา 769,000 บาท อยู่ในงบ" in probs
    assert "ห้ามบอกว่าสั้นหรือเล็กกว่า" in probs
    assert "ค่าใช้จ่ายต่อปีน้อยที่สุดคือ Changan Nevo Q05" in probs


def test_fact_check_passes_correct_text_and_rank1_mentions_inside_paragraph():
    c, top = _top_city_kids()
    good = ("อันดับ 1 BYD Atto 2 ราคา 629,900 บาท ต่ำกว่างบ 270,100 บาท ตัวรถสั้น จอดง่ายครับ\n"
            "อันดับ 2 Omoda 4 EV ราคาแพงกว่าอันดับ 1 อยู่ 139,100 บาท แต่ยังอยู่ในงบ "
            "ตัวรถยาวกว่าอันดับ 1 อยู่ 114 มม. ครับ\n"
            "อันดับ 3 Changan Nevo Q05 ราคาเท่ากับอันดับ 1 ค่าใช้จ่ายต่อปีน้อยที่สุดในกลุ่มครับ")
    assert ex.explain_problems(good, top, c.budget) == []


def test_fact_check_flags_invented_numbers():
    c, top = _top_city_kids()
    text = "อันดับ 1 BYD Atto 2 ประหยัดกว่า 48,000 บาทครับ อันดับ 2 Omoda 4 EV อันดับ 3 Changan Nevo Q05"
    probs = ex.explain_problems(text, top, c.budget, allowed_numbers={629900.0})
    assert any("48,000" in p for p in probs)


def test_llm_gets_one_retry_with_the_problems_then_template(monkeypatch):
    c, top = _top_city_kids()
    bad = ("อันดับ 1 BYD Atto 2 ดีครับ อันดับ 2 Omoda 4 EV ต้องขยายงบครับ "
           "อันดับ 3 Changan Nevo Q05 ดีครับ")
    good = ("อันดับ 1 BYD Atto 2 ดีครับ อันดับ 2 Omoda 4 EV อยู่ในงบครับ "
            "อันดับ 3 Changan Nevo Q05 ดีครับ")
    calls = []

    def fake(provider, key, prompt, msgs):
        calls.append(msgs)
        return bad if len(calls) == 1 else good
    monkeypatch.setattr(ex, "pick_provider", lambda: ("groq", "k"))
    monkeypatch.setattr(ex, "_call_llm", fake)
    out = ex.explain(c)
    assert out["engine"] == "llm:groq" and len(calls) == 2
    assert "ขยายงบ" in calls[1][-1]["content"]
    assert "Changan Nevo Q05 ประหยัดที่สุด" in out["text"]

    calls.clear()
    partly = bad.replace("Omoda 4 EV ต้อง", "Omoda 4 EV แรงกว่าครับ ต้อง")
    monkeypatch.setattr(ex, "_call_llm", lambda *a: calls.append(1) or partly)
    out = ex.explain(c)  # still wrong twice: only the wrong sentence is cut
    assert out["engine"] == "llm:groq" and len(calls) == 2
    assert "ขยายงบ" not in out["text"] and "อันดับ 2 Omoda 4 EV แรงกว่าครับ" in out["text"]

    calls.clear()
    monkeypatch.setattr(ex, "_call_llm", lambda *a: calls.append(1) or bad)
    out = ex.explain(c)  # cutting would leave rank 2 with a bare heading: use the template
    assert out["engine"] == "template" and len(calls) == 2


def test_clean_reply_drops_zero_width_and_english_cargo():
    assert ex._clean_reply("พื้นที่ cargo [\u200bS16]") == "พื้นที่ท้ายรถ [S16]"


def test_clean_reply_drops_payload_field_names_used_as_citations():
    out = ex._clean_reply("แพงกว่าอันดับ 1 อยู่ 139,100 บาท [vs_rank1] ครับ [S16]")
    assert out == "แพงกว่าอันดับ 1 อยู่ 139,100 บาท ครับ [S16]"


def test_per_km_facts_and_vs_rank1():
    c, top = _top_city_kids()
    assert [ex._per_km(r) for r in top] == [0.75, 0.68, 0.67]
    assert ex._group_facts(top)["ค่าน้ำมันหรือค่าไฟต่อ กม. ต่ำที่สุด"] == "Changan Nevo Q05"
    assert "ค่าพลังงานต่อ กม. ต่ำกว่าอันดับ 1 (0.68 เทียบกับ 0.75 บาท/กม.)" in ex._vs_first(top[1], top[0])


def test_fact_check_catches_wrong_cheapest_per_km_without_car_name_in_sentence():
    c, top = _top_city_kids()
    # live run 13 Dec: said about rank 1 (the dearest per km), car not named in that sentence
    bad = ("อันดับ 1 BYD Atto 2\nรูมเลือกรุ่นนี้ให้คุณครับ ตัวรถสั้นที่สุด "
           "อีกทั้งค่าไฟต่อกม. ต่ำสุดที่ประมาณ 0.75 บาท/กม. ทำให้ค่าใช้จ่ายต่อปีอยู่ที่ประมาณ 13,822 บาท\n"
           "อันดับ 2 Omoda 4 EV ดีครับ\nอันดับ 3 Changan Nevo Q05 ดีครับ")
    probs = " | ".join(ex.explain_problems(bad, top, c.budget))
    assert "ต่อ กม. ต่ำที่สุดคือ Changan Nevo Q05 ไม่ใช่ BYD Atto 2" in probs


def test_fact_check_per_km_correct_and_invented_values():
    c, top = _top_city_kids()
    good = ("อันดับ 1 BYD Atto 2 ค่าไฟ 0.75 บาท/กม. ครับ\nอันดับ 2 Omoda 4 EV ค่าไฟ 0.68 บาท/กม. ครับ\n"
            "อันดับ 3 Changan Nevo Q05 ค่าไฟต่อกม. 0.67 บาท/กม. ต่ำที่สุดในกลุ่มครับ")
    assert ex.explain_problems(good, top, c.budget) == []
    wrong = good.replace("0.68 บาท/กม.", "0.55 บาท/กม.")
    assert any("0.55" in p for p in ex.explain_problems(wrong, top, c.budget))


def test_fact_check_has_no_false_alarms_across_every_car():
    # the template is built from the data, so the checker must accept it for any 3 cars
    from app.matching import CARS_V2, score_specific_cars
    crit = _C(budget=900000, lifestyles=["city", "kids"])
    ids = [car["id"] for car in CARS_V2]
    flagged = []
    for i in range(len(ids)):
        top = score_specific_cars([ids[i], ids[(i + 1) % len(ids)], ids[(i + 2) % len(ids)]], crit)
        problems = ex.explain_problems(ex.template_text(top), top, crit.budget)
        if problems:
            flagged.append((ids[i], problems[:2]))
    assert flagged == []


def test_fact_check_cheapest_named_after_the_claim():
    c, top = _top_city_kids()
    ok = "อันดับ 1 BYD Atto 2 คันที่ค่าใช้จ่ายต่อปีน้อยที่สุดคือ Changan Nevo Q05 ครับ"
    assert ex.explain_problems(ok, top, c.budget) == []
    wrong = "คันที่ค่าใช้จ่ายต่อปีน้อยที่สุดคือ Omoda 4 EV ครับ"
    assert ex.explain_problems(wrong, top, c.budget)


def test_fact_check_within_budget_phrases_are_not_over_budget_claims():
    c, top = _top_city_kids()
    ok = "Omoda 4 EV ราคา 769,000 บาท ไม่เกินงบ และไม่เกิน 900,000 บาท ครับ"
    assert ex.explain_problems(ok, top, c.budget) == []


def test_fact_check_crash_stars_and_pairwise_length_without_rank_headers():
    c, top = _top_city_kids()
    good = "Changan Nevo Q05 ได้ Euro NCAP 5 ดาว และ Changan Nevo Q05 ยาวกว่า BYD Atto 2 ครับ"
    assert ex.explain_problems(good, top, c.budget) == []
    probs = " | ".join(ex.explain_problems(
        "BYD Atto 2 ได้คะแนนชน 5 ดาวครับ\nOmoda 4 EV สั้นกว่า BYD Atto 2 ครับ\nOmoda 4 EV เกินงบครับ", top, c.budget))
    assert "BYD Atto 2 ยังไม่มีผลทดสอบชน" in probs
    assert "เทียบความยาวผิดด้าน" in probs
    assert "Omoda 4 EV ราคา 769,000 บาท อยู่ในงบ" in probs


def test_compare_ai_retries_then_uses_template(monkeypatch):
    c, top = _top_city_kids()
    req = ex.CompareExplainRequest(car_ids=[r["id"] for r in top], criteria=c)
    bad = "BYD Atto 2 ดีครับ Omoda 4 EV เกินงบครับ Changan Nevo Q05 ดีครับ"
    calls = []
    monkeypatch.setattr(ex, "pick_provider", lambda: ("groq", "k"))
    monkeypatch.setattr(ex, "_call_llm", lambda *a: calls.append(1) or bad)
    out = ex.explain_compare(req)
    assert out["engine"] == "template" and len(calls) == 2


def test_compare_template_passes_the_checker_across_every_car():
    from app.matching import CARS_V2, score_specific_cars
    crit = _C(budget=900000, lifestyles=["city", "kids"])
    ids = [car["id"] for car in CARS_V2]
    flagged = []
    for i in range(len(ids)):
        group = [ids[i], ids[(i + 1) % len(ids)], ids[(i + 2) % len(ids)]]
        entries = score_specific_cars(group, crit)
        problems = ex.explain_problems(ex.compare_template_text(entries, True), entries, crit.budget)
        if problems:
            flagged.append((ids[i], problems[:2]))
    assert flagged == []


def test_chat_retries_a_reply_with_a_wrong_fact_then_falls_back(monkeypatch):
    from app import chat
    good = '{"reply": "BYD Atto 2 ยังไม่มีผลทดสอบชนครับ"}'
    bad = '{"reply": "BYD Atto 2 ได้ 5 ดาวครับ"}'
    calls = []

    def fake(provider, key, system, history, json_mode=False):
        calls.append(history)
        return bad if len(calls) == 1 else good
    monkeypatch.setattr(chat, "pick_provider", lambda: ("groq", "k"))
    monkeypatch.setattr(chat, "_call_llm", fake)
    body = {"intent": "consult", "messages": [{"role": "user", "content": "BYD Atto 2 ปลอดภัยไหม"}]}
    out = client.post("/api/chat", json=body).json()
    assert out["engine"] == "llm:groq" and len(calls) == 2 and "ยังไม่มีผล" in out["reply"]

    calls.clear()
    monkeypatch.setattr(chat, "_call_llm", lambda *a, **k: calls.append(1) or bad)
    out = client.post("/api/chat", json=body).json()
    assert out["engine"] == "rules" and len(calls) == 2


def test_chat_question_about_a_named_car_is_not_off_topic():
    for q in ("BYD Atto 2 ปลอดภัยไหม", "BYD Atto 2 ดีไหม"):
        out = client.post("/api/chat", json={"intent": "consult", "messages": [{"role": "user", "content": q}]}).json()
        assert not out["engine"].startswith("guardrail"), q


def test_clean_reply_handles_spaced_brackets():
    assert ex._clean_reply("ถูกกว่า [ vs_rank1 ] ครับ [ S1 ][ S2 ]") == "ถูกกว่า ครับ [S1][S2]"


def test_short_car_names_get_one_retry_before_template(monkeypatch):
    c, top = _top_city_kids()
    short = "อันดับ 1 Atto 2 ดีครับ อันดับ 2 Omoda ดีครับ อันดับ 3 Nevo ดีครับ"
    full = "อันดับ 1 BYD Atto 2 ดีครับ อันดับ 2 Omoda 4 EV ดีครับ อันดับ 3 Changan Nevo Q05 ดีครับ"
    calls = []
    monkeypatch.setattr(ex, "pick_provider", lambda: ("groq", "k"))
    monkeypatch.setattr(ex, "_call_llm", lambda *a: calls.append(1) or (short if len(calls) == 1 else full))
    out = ex.explain(c)
    assert out["engine"] == "llm:groq" and len(calls) == 2


def test_clean_reply_normalises_special_spaces_and_hyphens_in_car_names():
    assert ex._clean_reply("BYD\u202fAtto\u00a02 กับ Isuzu D\u2011Max") == "BYD Atto 2 กับ Isuzu D-Max"


def test_identical_request_is_served_from_cache_without_calling_the_model(monkeypatch):
    from app import llm_cache
    c, top = _top_city_kids()
    good = "อันดับ 1 BYD Atto 2 ดีครับ อันดับ 2 Omoda 4 EV ดีครับ อันดับ 3 Changan Nevo Q05 ดีครับ"
    calls = []
    store = {}
    monkeypatch.setenv("LLM_CACHE", "1")
    monkeypatch.setattr(llm_cache, "_MEMORY", {})
    monkeypatch.setattr(llm_cache, "_db_get", store.get)
    monkeypatch.setattr(llm_cache, "_db_put", lambda k, t, e: store.__setitem__(k, (t, e)))
    monkeypatch.setattr(ex, "pick_provider", lambda: ("groq", "k"))
    monkeypatch.setattr(ex, "_call_llm", lambda *a: calls.append(1) or good)
    first = ex.explain(c)
    llm_cache._MEMORY.clear()  # another serverless instance: only the database has it
    second = ex.explain(c)
    assert first["text"] == second["text"] and second["engine"] == "llm:groq" and len(calls) == 1


def test_cache_database_roundtrip():
    import uuid
    from app import llm_cache
    key = llm_cache.key_for("prompt", uuid.uuid4().hex)
    assert llm_cache._db_get(key) is None
    llm_cache._db_put(key, "ข้อความ", "llm:groq")
    assert llm_cache._db_get(key) == ("ข้อความ", "llm:groq")


def test_groq_requests_reserve_only_what_a_reply_needs(monkeypatch):
    from app import chat
    seen = []

    class R:
        status_code = 429
        text = "rate"

    monkeypatch.setattr(chat.httpx, "post", lambda url, json, **kw: seen.append((json["model"], json["max_tokens"])) or R())
    monkeypatch.setattr(chat.time, "sleep", lambda s: None)
    monkeypatch.delenv("CHAT_MODEL", raising=False)
    try:
        chat._call_one("groq", "k", "s", [])
    except RuntimeError:
        pass
    assert dict(seen) == {"openai/gpt-oss-120b": 1800, "openai/gpt-oss-20b": 1800, "qwen/qwen3.8-27b": 950}


def test_fact_check_metric_is_the_one_next_to_the_claim():
    c, top = _top_city_kids()
    # live false alarms: a correct price claim followed by a per-km or yearly figure in the same sentence
    for ok in ("BYD Atto 2 เป็นรถราคาถูกที่สุดในกลุ่ม ด้วยค่าพลังงานประมาณ 0.75 บาทต่อกม. ครับ",
               "BYD Atto 2 ราคาถูกที่สุดในกลุ่ม แม้ค่าใช้จ่ายต่อปีจะสูงกว่าคันอื่นครับ",
               "BYD Atto 2 ความยาวน้อยที่สุด จอดง่าย ค่าใช้จ่ายต่อปี 13,822 บาทครับ"):
        assert ex.explain_problems(ok, top, c.budget) == [], ok
    # still caught: per-km mentioned first, the wrong claim is about the yearly cost
    probs = ex.explain_problems("BYD Atto 2 ค่าไฟต่อกม. 0.75 บาท ทำให้ค่าใช้จ่ายต่อปีต่ำที่สุดครับ", top, c.budget)
    assert probs == ["ค่าใช้จ่ายต่อปีน้อยที่สุดคือ Changan Nevo Q05 ไม่ใช่ BYD Atto 2"]


def test_wrong_clause_is_cut_and_the_rest_kept():
    c, top = _top_city_kids()
    check = lambda t: ex.explain_problems(t, top, c.budget)
    text = ("BYD Atto 2 คุ้มที่สุดครับ\n"
            "- BYD Atto 2 ราคา 629,900 บาท, ค่าใช้จ่ายต่อปีน้อยที่สุด, มี ISOFIX\n"
            "- Omoda 4 EV ยาว 4,424 มม., 218 แรงม้า\n"
            "- Changan Nevo Q05 ได้ Euro NCAP 5 ดาว")
    out, removed = ex.drop_wrong_parts(text, top, check)
    assert removed == ["ค่าใช้จ่ายต่อปีน้อยที่สุด"]
    assert "BYD Atto 2 ราคา 629,900 บาท, มี ISOFIX" in out and check(out) == []


def test_reply_that_cannot_be_cut_safely_uses_template():
    c, top = _top_city_kids()
    check = lambda t: ex.explain_problems(t, top, c.budget)
    only_mention = "BYD Atto 2 ดีครับ Omoda 4 EV เกินงบครับ Changan Nevo Q05 ดีครับ"
    assert ex.drop_wrong_parts(only_mention, top, check)[0] is None  # cutting would lose a car


def test_first_reply_is_trimmed_when_the_retry_hits_the_rate_limit(monkeypatch):
    c, top = _top_city_kids()
    bad = ("อันดับ 1 BYD Atto 2 ตัวรถสั้น จอดง่ายครับ\nอันดับ 2 Omoda 4 EV แรงกว่าครับ ต้องขยายงบครับ\n"
           "อันดับ 3 Changan Nevo Q05 ได้ผลชน 5 ดาวครับ")
    calls = []

    def fake(*a):
        calls.append(1)
        if len(calls) == 1:
            return bad
        raise RuntimeError("429")
    monkeypatch.setattr(ex, "pick_provider", lambda: ("groq", "k"))
    monkeypatch.setattr(ex, "_call_llm", fake)
    out = ex.explain(c)
    assert out["engine"] == "llm:groq" and "ขยายงบ" not in out["text"] and "แรงกว่าครับ" in out["text"]


def test_clean_reply_removes_field_names_quoted_to_the_customer():
    raw = ("ค่าใช้จ่ายน้อยที่สุดตาม group_facts. ไม่มีข้อมูลการทดสอบชน (ไม่มี safety_warning).  \n"
           "- ค่าไฟ  0.75 บาท")
    assert ex._clean_reply(raw) == "ค่าใช้จ่ายน้อยที่สุด. ไม่มีข้อมูลการทดสอบชน. \n- ค่าไฟ 0.75 บาท"


def test_compare_does_not_name_a_winner_when_cars_are_tied(monkeypatch):
    monkeypatch.setattr(ex, "pick_provider", lambda: (None, None))
    c, top = _top_city_kids()
    out = ex.explain_compare(ex.CompareExplainRequest(car_ids=[r["id"] for r in top], criteria=c))
    # on the 14 Dec scores Atto 2 and Omoda 4 EV are within the close-call gap; Nevo Q05 is just behind
    assert out["winner_id"] is None and set(out["tie_ids"]) == {139, 209}
    assert "สูสีกัน" in out["text"] and "เข้ากับคุณที่สุด" not in out["text"]
    assert "BYD Atto 2 เหมาะถ้าเน้นตัวรถสั้น" in out["winner_reason"]
    assert "Changan Nevo Q05 (คะแนนตามหลัง) เหมาะถ้าเน้นค่าใช้จ่ายต่อปีต่ำสุด" in out["winner_reason"]
    assert ex.explain_problems(out["winner_reason"], top, c.budget) == []


def test_compare_names_the_winner_and_its_trade_off_when_clearly_ahead(monkeypatch):
    monkeypatch.setattr(ex, "pick_provider", lambda: (None, None))
    c, top = _top_city_kids()
    far = dict(top[1], score=top[0]["score"] - 10)
    monkeypatch.setattr(ex, "score_specific_cars", lambda ids, crit: [top[0], far])
    out = ex.explain_compare(ex.CompareExplainRequest(car_ids=[top[0]["id"], far["id"]], criteria=c))
    assert out["winner_id"] == top[0]["id"] and out["tie_ids"] == []
    assert "ข้อแลก" in out["winner_reason"] and "เข้ากับคุณที่สุด" in out["text"]


def test_denying_an_over_budget_is_not_a_claim():
    c, top = _top_city_kids()
    for words in ("ไม่ต้องขยายงบ", "ไม่จำเป็นต้องขยายงบ", "ไม่มีทางเกินงบ", "ไม่ได้เกินงบ", "ราคาไม่บานปลาย"):
        assert ex.explain_problems("BYD Atto 2 %s ครับ" % words, top, c.budget) == [], words
    assert ex.explain_problems("BYD Atto 2 ต้องขยายงบครับ", top, c.budget)


def test_cut_never_leaves_a_car_with_only_its_heading():
    c, top = _top_city_kids()
    check = lambda t: ex.explain_problems(t, top, c.budget)
    text = ("อันดับ 1 BYD Atto 2 ตัวรถสั้น จอดง่าย มีระบบยึดเบาะเด็กและประตูหลังครบครับ\n"
            "อันดับ 2 Omoda 4 EV\nแรง 218 แรงม้า แต่ต้องขยายงบครับ\n"
            "อันดับ 3 Changan Nevo Q05 ราคา 629,900 บาท มีผลทดสอบชน 5 ดาว ตัวถังยาว 4,435 มม. ครับ")
    assert ex.drop_wrong_parts(text, top, check)[0] is None


def test_tied_compare_rejects_a_crowned_winner():
    assert ex._winner_claims("BYD Atto 2 เหมาะกับคุณที่สุดครับ")
    assert ex._winner_claims("ฟันธงเลือกคันนี้ครับ")
    assert ex._winner_claims("Changan Nevo Q05 คุ้มที่สุด")
    assert ex._winner_claims("ยังไม่มีคันที่ชนะชัดครับ BYD Atto 2 เหมาะถ้าเน้นตัวรถสั้น") == []
    assert ex._winner_claims("จึงไม่ฟันธงว่าคันไหนดีที่สุดครับ") == []


def test_template_names_every_car_that_shares_the_lowest_yearly_cost():
    from app.matching import score_specific_cars
    e = score_specific_cars([128, 99, 206], _C(budget=900000, lifestyles=["city", "kids"]))
    cheap = ex._lowest(e, lambda r: r["annual_cost"]["total"])
    assert "%s ประหยัดที่สุด" % " และ ".join(cheap) in ex.compare_template_text(e, True)


def test_verdict_marks_a_recommended_car_that_is_not_in_the_tie():
    c, top = _top_city_kids()
    text = ex._trade_offs([("ราคาถูกสุด", top[1])], [top[0], top[2]])
    assert text == "%s (คะแนนตามหลัง) เหมาะถ้าเน้นราคาถูกสุด" % top[1]["name"]


def test_needing_extra_money_counts_as_over_budget():
    c, top = _top_city_kids()
    assert ex.explain_problems("Omoda 4 EV อาจทำให้ต้องใช้เงินส่วนเกินเล็กน้อยครับ", top, c.budget)
    assert ex.explain_problems("Omoda 4 EV ไม่ต้องใช้เงินส่วนเกินครับ", top, c.budget) == []


def test_a_difference_of_one_baht_is_caught():
    c, top = _top_city_kids()
    assert ex.explain_problems("Omoda 4 EV ค่าใช้จ่ายต่อปีน้อยกว่า 1 บาทครับ", top, c.budget)
    for ok in ("Omoda 4 EV ค่าใช้จ่ายต่อปีน้อยกว่าอันดับ 1 อยู่ 948 บาทครับ",
               "Omoda 4 EV แพงกว่าอันดับ 1 อยู่ 139,100 บาทครับ",
               "Omoda 4 EV ค่าไฟต่อ กม. ต่ำกว่า 0.68 บาทครับ"):
        assert ex.explain_problems(ok, top, c.budget) == [], ok


def test_comparison_with_cars_outside_the_data_is_rejected():
    res = _rec(_C(budget=1000000))
    top = res["results"][:3]
    bad = "อันดับ 1 %s\nข้อแลกคือค่าไฟต่อกม. สูงกว่ารถเบนซินทั่วไปเล็กน้อยครับ" % top[0]["name"]
    ok = "อันดับ 1 %s\nข้อแลกคือค่าใช้จ่ายต่อปีมากกว่ารถอันดับ 2 ครับ" % top[0]["name"]
    said = lambda t: any("ไม่มีในข้อมูล เช่น รถทั่วไป" in p for p in ex.explain_problems(t, top, 1000000))
    assert said(bad)
    assert said("ประหยัดกว่ารถทั่วไป")
    assert not said(ok)
    assert not said("ประหยัดน้ำมันกว่าอันดับ 3")


def test_cost_line_says_when_fuel_is_not_counted():
    entry = lambda cid, name: {"id": cid, "name": name, "annual_cost": {"total": 26597}}
    assert "เฉพาะตอนใช้ไฟ" in ex._cost_line([entry(216, "Chery V27")])
    assert "เฉพาะตอนใช้ไฟ" not in ex._cost_line([entry(139, "BYD Atto 2")])
