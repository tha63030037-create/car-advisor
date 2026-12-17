# -*- coding: utf-8 -*-
"""
Excel report of the in-app SUS questionnaire for the admin page (⬇ Excel).

Sheets, all with Thai headers:
  1. สรุป           headline numbers, how to read them, SUS by flow, the 5 ranking cards
  2. คะแนนรายคน     one row per submission (every answer counts, also repeats from one browser): Q1-Q12, SUS, level, comment
  3. คะแนนรายข้อ     each question: how many picked 1-5, mean, and what a good answer looks like
  4. ความเห็น        free-text comments
  5. ข้อมูลดิบ       every submission, including answers later replaced by the same browser
"""
import io
from typing import Optional

from openpyxl import Workbook
from openpyxl.formatting.rule import ColorScaleRule
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter

from app import sus

CARD_TH = {"budget": "งบประมาณ", "lifestyle": "การใช้งาน", "design": "รูปทรงดีไซน์",
           "powertrain": "ขุมพลัง", "brand": "แบรนด์รถ"}

FONT = "Tahoma"  # renders Thai on every Excel install
NAVY = "1F2A44"
GOLD = "C9A14A"
HEAD_FILL = PatternFill("solid", fgColor=NAVY)
SUB_FILL = PatternFill("solid", fgColor="EEF2F7")
POS_FILL = PatternFill("solid", fgColor="E8F5E9")
NEG_FILL = PatternFill("solid", fgColor="FDECEA")
THIN = Side(style="thin", color="D0D7E2")
BOX = Border(left=THIN, right=THIN, top=THIN, bottom=THIN)
CENTER = Alignment(horizontal="center", vertical="center", wrap_text=True)
LEFT = Alignment(horizontal="left", vertical="center", wrap_text=True)


def _f(bold=False, size=11, color="1F2937"):
    return Font(name=FONT, bold=bold, size=size, color=color)


def _title(ws, text, sub=None, width=8):
    ws["A1"] = text
    ws["A1"].font = _f(True, 16, NAVY)
    ws.merge_cells(start_row=1, start_column=1, end_row=1, end_column=width)
    if sub:
        ws["A2"] = sub
        ws["A2"].font = _f(size=10, color="64748B")
        ws["A2"].alignment = LEFT
        ws.merge_cells(start_row=2, start_column=1, end_row=2, end_column=width)
    ws.row_dimensions[1].height = 26


def _header(ws, row, labels):
    for c, text in enumerate(labels, 1):
        cell = ws.cell(row=row, column=c, value=text)
        cell.font = _f(True, 10, "FFFFFF")
        cell.fill = HEAD_FILL
        cell.alignment = CENTER
        cell.border = BOX
    ws.row_dimensions[row].height = 34


def _cell(ws, row, col, value, align=CENTER, bold=False, fill=None, fmt=None, color="1F2937"):
    c = ws.cell(row=row, column=col, value=value)
    c.font = _f(bold, 10, color)
    c.alignment = align
    c.border = BOX
    if fill:
        c.fill = fill
    if fmt:
        c.number_format = fmt
    return c


def _widths(ws, widths):
    for i, w in enumerate(widths, 1):
        ws.column_dimensions[get_column_letter(i)].width = w


def _scale_1_5(ws, rng, good_high=True):
    """Red-amber-green so a bad answer stands out; flipped for the negative SUS items."""
    lo, hi = ("F8696B", "63BE7B") if good_high else ("63BE7B", "F8696B")
    ws.conditional_formatting.add(rng, ColorScaleRule(start_type="num", start_value=1, start_color=lo,
                                                      mid_type="num", mid_value=3, mid_color="FFEB84",
                                                      end_type="num", end_value=5, end_color=hi))


def _summary_sheet(ws, s, cards):
    _title(ws, "รายงานแบบสอบถามความพึงพอใจ KUI CAR (SUS)",
           "คะแนน SUS 0–100 (Brooke 1996) · นับทุกคำตอบที่ส่ง (เครื่องเดียวส่งได้หลายคน) · เวลาเป็นเวลาไทย", 4)
    _widths(ws, [34, 18, 18, 44])
    r = 4
    _header(ws, r, ["ตัวชี้วัด", "ค่า", "", "วิธีอ่าน"])
    ws.merge_cells(start_row=r, start_column=2, end_row=r, end_column=3)
    rows = [
        ("จำนวนผู้ตอบ (คน)", s["respondents"], "0", "นับทุกคำตอบที่ส่ง รวมคำตอบหลายคนจากเครื่องเดียวกัน"
         + (" · ผู้ตอบยังน้อย อย่าเพิ่งสรุป" if 0 < s["respondents"] < 5 else "")),
        ("จำนวนเครื่องที่ส่ง", s["devices"], "0", "นับจากรหัสเครื่อง (ไม่ซ้ำ)"),
        ("คำตอบที่มาจากเครื่องที่เคยส่งแล้ว", s["repeat_submissions"], "0",
         "ถ้าต้องการนับเครื่องละ 1 คำตอบ ให้กรองคอลัมน์ \"ครั้งที่ของเครื่องนี้\" = 1 ในแผ่น ข้อมูลดิบ"),
        ("คะแนน SUS เฉลี่ย", s["sus_mean"], "0.0", s["sus_band"] or "—"),
        ("มัธยฐาน", s["sus_median"], "0.0", ""),
        ("ส่วนเบี่ยงเบนมาตรฐาน (SD)", s["sus_sd"], "0.0", ""),
        ("ต่ำสุด / สูงสุด", f'{_n(s["sus_min"])} / {_n(s["sus_max"])}', None, ""),
        ("ผู้ตอบที่ได้ 68 ขึ้นไป (%)", s["pct_at_or_above_68"], "0.0", "68 = ค่าเฉลี่ยของงานวิจัยกว่า 500 ชิ้น"),
        ("ข้อ 11 เชื่อผลแนะนำ (เฉลี่ย 1–5)", s["trust_mean"], "0.00", sus.Q11_TH),
        ("ข้อ 12 เข้าใจเหตุผลของคะแนน (เฉลี่ย 1–5)", s["understand_mean"], "0.00", sus.Q12_TH),
    ]
    for label, val, fmt, note in rows:
        r += 1
        _cell(ws, r, 1, label, LEFT, bold=True, fill=SUB_FILL)
        c = _cell(ws, r, 2, val if val is not None else "—", fmt=fmt, bold=True)
        ws.merge_cells(start_row=r, start_column=2, end_row=r, end_column=3)
        _cell(ws, r, 4, note, LEFT, color="475569")
        if label == "คะแนน SUS เฉลี่ย" and val is not None:
            c.font = _f(True, 14, "15803D" if val >= 68 else "B91C1C")

    r += 2
    ws.cell(row=r, column=1, value="เกณฑ์อ่านคะแนน SUS (Sauro 2011; Bangor et al. 2009)").font = _f(True, 12, NAVY)
    r += 1
    _header(ws, r, ["ช่วงคะแนน", "ระดับ", "", "ความหมาย"])
    ws.merge_cells(start_row=r, start_column=2, end_row=r, end_column=3)
    for rng, lvl, mean, fill in [("80.3 ขึ้นไป", "ดีมาก (A)", "กลุ่ม 10% บนสุด", POS_FILL),
                                 ("68 – 80.2", "ดี", "สูงกว่าค่าเฉลี่ย", POS_FILL),
                                 ("51 – 67.9", "พอใช้", "ต่ำกว่าค่าเฉลี่ย", None),
                                 ("ต่ำกว่า 51", "ควรปรับปรุง (F)", "กลุ่ม 15% ล่างสุด", NEG_FILL)]:
        r += 1
        _cell(ws, r, 1, rng, fill=fill)
        _cell(ws, r, 2, lvl, fill=fill)
        ws.merge_cells(start_row=r, start_column=2, end_row=r, end_column=3)
        _cell(ws, r, 4, mean, LEFT, fill=fill)

    if s["by_flow_used"]:
        r += 2
        ws.cell(row=r, column=1, value="SUS แยกตามวิธีที่ผู้ใช้หารถ").font = _f(True, 12, NAVY)
        r += 1
        _header(ws, r, ["วิธีที่ใช้", "ผู้ตอบ (คน)", "SUS เฉลี่ย", "ระดับ"])
        for k, v in sorted(s["by_flow_used"].items(), key=lambda kv: -kv[1]["n"]):
            r += 1
            _cell(ws, r, 1, sus.FLOW_TH.get(k, k), LEFT)
            _cell(ws, r, 2, v["n"], fmt="0")
            _cell(ws, r, 3, v["sus_mean"], fmt="0.0")
            _cell(ws, r, 4, sus.band(v["sus_mean"]), LEFT)

    imp = (cards or {}).get("priority_importance") or {}
    if imp:
        r += 2
        ws.cell(row=r, column=1, value=f'ผู้ใช้ให้ความสำคัญกับการ์ดไหน (จากการจัดอันดับ {cards.get("searches_with_priorities", 0)} ครั้ง)').font = _f(True, 12, NAVY)
        r += 1
        _header(ws, r, ["การ์ด", "ค่าเฉลี่ย (เต็ม 3)", "จำนวนครั้ง", "สำคัญมาก / กลาง / น้อย (ครั้ง)"])
        for i, (k, v) in enumerate(imp.items()):
            r += 1
            z = v["zone_counts"]
            _cell(ws, r, 1, f"#{i + 1} {CARD_TH.get(k, k)}", LEFT, bold=i == 0)
            _cell(ws, r, 2, v["mean"], fmt="0.00", bold=i == 0)
            _cell(ws, r, 3, v["n"], fmt="0")
            _cell(ws, r, 4, f'{z.get(3, z.get("3", 0))} / {z.get(2, z.get("2", 0))} / {z.get(1, z.get("1", 0))}')
    ws.sheet_view.showGridLines = False


def _respondents_sheet(ws, s):
    table = s["respondents_table"]
    n_cols = 18
    _title(ws, "คะแนนรายคน (1 = ไม่เห็นด้วยอย่างยิ่ง … 5 = เห็นด้วยอย่างยิ่ง)",
           "หัวคอลัมน์สีเขียว = ข้อเชิงบวก (ยิ่งสูงยิ่งดี) · สีแดง = ข้อเชิงลบ (ยิ่งต่ำยิ่งดี) · "
           "SUS = (ข้อคี่ −1) + (5 − ข้อคู่) รวมกัน × 2.5", n_cols)
    hr = 4
    labels = (["ลำดับ", "วันที่ส่ง", "วิธีที่ใช้"] + [f"ข้อ {i}" for i in range(1, 11)]
              + ["คะแนน SUS", "ระดับ", "ข้อ 11 เชื่อผล", "ข้อ 12 เข้าใจเหตุผล", "ความเห็น"])
    _header(ws, hr, labels)
    for i in range(10):  # tint the item headers by direction
        ws.cell(row=hr, column=4 + i).fill = PatternFill("solid", fgColor="2E7D32" if i % 2 == 0 else "C62828")
    for row in table:
        r = hr + row["no"]
        _cell(ws, r, 1, row["no"])
        _cell(ws, r, 2, row["created_at"] or "")
        _cell(ws, r, 3, sus.FLOW_TH.get(row["flow_used"], row["flow_used"]))
        for i, v in enumerate(row["sus"]):
            _cell(ws, r, 4 + i, v)
        sc = _cell(ws, r, 14, row["sus_score"], bold=True, fmt="0.0")
        sc.fill = POS_FILL if row["sus_score"] >= 68 else NEG_FILL
        _cell(ws, r, 15, (sus.band(row["sus_score"]) or "").split(" (")[0])
        _cell(ws, r, 16, row["trust"])
        _cell(ws, r, 17, row["understand"])
        _cell(ws, r, 18, row["message"], LEFT)
    if table:
        first, last = hr + 1, hr + len(table)
        r = last + 1
        _cell(ws, r, 1, "ค่าเฉลี่ย", bold=True, fill=SUB_FILL)
        ws.merge_cells(start_row=r, start_column=1, end_row=r, end_column=3)
        for col in list(range(4, 15)) + [16, 17]:
            L = get_column_letter(col)
            _cell(ws, r, col, f"=AVERAGE({L}{first}:{L}{last})", bold=True, fill=SUB_FILL,
                  fmt="0.0" if col == 14 else "0.00")
        for col in (15, 18):
            _cell(ws, r, col, "", fill=SUB_FILL)
        for i in range(10):
            L = get_column_letter(4 + i)
            _scale_1_5(ws, f"{L}{first}:{L}{last}", good_high=i % 2 == 0)
        _scale_1_5(ws, f"P{first}:Q{last}")
    _widths(ws, [7, 17, 13] + [7] * 10 + [10, 14, 10, 11, 48])
    ws.freeze_panes = ws.cell(row=hr + 1, column=4)
    if table:
        ws.auto_filter.ref = f"A{hr}:{get_column_letter(n_cols)}{hr + len(table)}"
    ws.sheet_view.showGridLines = False


def _items_sheet(ws, s):
    _title(ws, "คะแนนรายข้อ: มีกี่คนตอบแต่ละระดับ",
           "1 = ไม่เห็นด้วยอย่างยิ่ง · 5 = เห็นด้วยอย่างยิ่ง · ข้อเชิงลบ (ข้อคู่) ค่าเฉลี่ยยิ่งต่ำยิ่งดี", 11)
    hr = 4
    _header(ws, hr, ["ข้อ", "คำถาม", "ประเภท", "ตอบ 1", "ตอบ 2", "ตอบ 3", "ตอบ 4", "ตอบ 5",
                     "ผู้ตอบ", "ค่าเฉลี่ย", "ผลข้อนี้"])
    items = [(it["item"], it["text"], it["positive"], it["counts"], it["mean"]) for it in s["item_means"]]
    items += [(11, sus.Q11_TH, True, s["trust_counts"], s["trust_mean"]),
              (12, sus.Q12_TH, True, s["understand_counts"], s["understand_mean"])]
    for i, (no, text, positive, counts, mean) in enumerate(items):
        r = hr + 1 + i
        fill = POS_FILL if positive else NEG_FILL
        _cell(ws, r, 1, no, bold=True)
        _cell(ws, r, 2, text, LEFT)
        _cell(ws, r, 3, ("เชิงบวก" if positive else "เชิงลบ") + (" (นอก SUS)" if no > 10 else ""), fill=fill)
        for k in range(1, 6):
            _cell(ws, r, 3 + k, counts.get(str(k), 0) or 0, fmt="0")
        _cell(ws, r, 9, sum(counts.values()), fmt="0")
        _cell(ws, r, 10, mean if mean is not None else "—", bold=True, fmt="0.00")
        _cell(ws, r, 11, _verdict(mean, positive))
        ws.row_dimensions[r].height = 32
    last = hr + len(items)
    ws.conditional_formatting.add(f"D{hr + 1}:H{last}", ColorScaleRule(
        start_type="num", start_value=0, start_color="FFFFFF", end_type="max", end_color="7FB3E0"))
    _widths(ws, [6, 60, 16, 8, 8, 8, 8, 8, 8, 10, 12])
    ws.freeze_panes = ws.cell(row=hr + 1, column=3)
    ws.sheet_view.showGridLines = False


def _verdict(mean: Optional[float], positive: bool) -> str:
    if mean is None:
        return "—"
    good = mean if positive else 6 - mean
    return "ดี" if good >= 4 else ("กลาง ๆ" if good >= 3 else "ควรปรับปรุง")


def _comments_sheet(ws, s):
    _title(ws, "ความเห็นเพิ่มเติมจากผู้ตอบ", None, 3)
    _header(ws, 3, ["วันที่ส่ง", "คะแนน SUS", "ความเห็น"])
    rows = [t for t in s["respondents_table"] if t["message"].strip()]
    for i, t in enumerate(rows):
        r = 4 + i
        _cell(ws, r, 1, t["created_at"] or "")
        _cell(ws, r, 2, t["sus_score"], fmt="0.0")
        _cell(ws, r, 3, t["message"], LEFT)
    if not rows:
        ws.cell(row=4, column=1, value="ยังไม่มีความเห็น").font = _f(color="64748B")
    _widths(ws, [17, 11, 90])
    ws.freeze_panes = "A4"
    ws.sheet_view.showGridLines = False


def _raw_sheet(ws, rows):
    _header(ws, 1, ["id", "วันที่ส่ง (เวลาไทย)", "รหัสเครื่อง"] + [f"ข้อ {i}" for i in range(1, 11)]
            + ["คะแนน SUS", "ข้อ 11", "ข้อ 12", "วิธีที่ใช้", "ความเห็น", "ครั้งที่ของเครื่องนี้"])
    nth = sus.nth_per_device(rows)
    r = 1
    for row in sorted(rows, key=lambda x: (x.created_at or 0, x.id or 0)):
        a = sus.answers_of(row)
        if not a:
            continue
        r += 1
        vals = ([row.id, sus._th_time(row.created_at) or "", row.session_id] + a["sus"]
                + [sus.sus_score(a["sus"]), a["trust"], a["understand"],
                   sus.FLOW_TH.get(sus.flow_of(row), sus.flow_of(row)), row.message or "",
                   nth.get(row.id, 1)])
        for c, v in enumerate(vals, 1):
            _cell(ws, r, c, v, LEFT if c in (3, 18) else CENTER)
    _widths(ws, [6, 17, 22] + [6] * 10 + [10, 7, 7, 12, 40, 22])
    ws.freeze_panes = "A2"
    if r > 1:
        ws.auto_filter.ref = f"A1:S{r}"


def _n(v):
    return "—" if v is None else f"{v:.1f}"


def to_xlsx(rows, cards: Optional[dict] = None) -> bytes:
    s = sus.summarize(rows)
    wb = Workbook()
    ws = wb.active
    ws.title = "สรุป"
    _summary_sheet(ws, s, cards)
    _respondents_sheet(wb.create_sheet("คะแนนรายคน"), s)
    _items_sheet(wb.create_sheet("คะแนนรายข้อ"), s)
    _comments_sheet(wb.create_sheet("ความเห็น"), s)
    _raw_sheet(wb.create_sheet("ข้อมูลดิบ"), rows)
    for w in wb.worksheets:
        w.sheet_properties.tabColor = GOLD if w.title == "สรุป" else NAVY
        w.page_setup.orientation = "landscape"
        w.page_setup.fitToWidth = 1
        w.page_setup.fitToHeight = 0
        w.sheet_properties.pageSetUpPr.fitToPage = True
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()
