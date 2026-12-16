"""Recurring problems that owners report in Pantip comments, per model family.

Collected weekly by scripts/fetch_pantip_owners.py from the public comments of recent threads
(robots.txt allows them). Stored per issue: how many different owners raised it, and links to
where they did. No comment text and no user names are kept, and questions are fixed templates
below, so nothing on the showroom sheet is written by an AI or copied from a person.
"""
import json
import os
import re

PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data", "owner_issues.json")
MIN_OWNERS = 2   # one person's bad luck is not a pattern

# Off by default (retest 16 Dec 2026): spot checks found most matched comments were not written by an
# owner of that model (another car, a question, hearsay), so the app does not show these questions.
# Collection and data stay; set OWNER_COMMENT_QUESTIONS=1 to show them again once matching is reliable.
def enabled():
    return os.getenv("OWNER_COMMENT_QUESTIONS", "0") == "1"

# a comment counts as an owner's own report only if it says so
OWNER_WORDS = ("ใช้มา", "ใช้อยู่", "รถผม", "รถหนู", "รถเรา", "คันผม", "คันหนู", "คันเรา", "ของผม", "ของหนู", "ของเรา",
               "ออกรถ", "ถอยมา", "ขับมา", "เจ้าของ", "ที่บ้านใช้", "ผมใช้", "หนูใช้", "เราใช้", "ผมเจอ", "เคยเจอ", "เจอมา")

# key -> (Thai label, subject regex, symptom regex or None, showroom question)
ISSUES = {
    "aircon": ("แอร์", r"แอร์", r"ไม่เย็น|ไม่ค่อยเย็น|เสีย|พัง|มีกลิ่น|เหม็น|รั่ว|คอม",
               "เจ้าของรถหลายคนเล่าว่าแอร์มีปัญหา ศูนย์เคยแก้อาการนี้ไหม รับประกันคอมแอร์กี่ปี"),
    "brakes": ("เบรก", r"เบรก|เบรค", r"เสียง|ดัง|สั่น|จม|ลึก|ไม่อยู่|ติด",
               "เจ้าของรถหลายคนเล่าเรื่องเบรก รุ่นที่ขายตอนนี้แก้แล้วหรือยัง ขอลองเบรกตอนลองขับ"),
    "screen": ("จอ / กล้อง / ระบบในรถ", r"จอ|กล้อง|carplay|android auto|บลูทูธ|bluetooth|ซอฟต์แวร์|ซอฟแวร์|ระบบ",
               r"ค้าง|ดับ|รีสตาร์ท|รีเซ็ต|ไม่ติด|ไม่ขึ้น|หลุด|บั๊ก|error|แฮงค์|แฮง",
               "เจ้าของรถหลายคนเล่าว่าจอหรือระบบในรถค้าง/หลุด อัปเดตซอฟต์แวร์ล่าสุดแก้แล้วไหม ขอลองเชื่อมมือถือดู"),
    "noise": ("เสียงดัง / ช่วงล่าง", r"เสียง|ช่วงล่าง|โช้ค|ลูกหมาก|บูช", r"ดัง|ก๊อก|กึก|เอี๊ยด|หอน|ลมเข้า|กระด้าง|สั่น",
              "เจ้าของรถหลายคนเล่าว่ามีเสียงดังหรือช่วงล่างมีอาการ ขอลองขับทางขรุขระและความเร็วสูงเพื่อฟังเอง"),
    "transmission": ("เกียร์", r"เกียร์|cvt|dct", r"กระตุก|กระชาก|ช้า|ลังเล|สั่น|เสีย|ไม่เข้า",
                     "เจ้าของรถหลายคนเล่าว่าเกียร์กระตุกหรือมีอาการ ขอลองขับช่วงรถติดและออกตัว และถามว่ามีอัปเดตแก้ไหม"),
    "battery12v": ("แบต 12V / สตาร์ท", r"แบต 12|แบต12|แบตเล็ก|สตาร์ท", r"หมด|ไม่ติด|เสื่อม|ดับ",
                   "เจ้าของรถหลายคนเล่าว่าแบต 12V หมดหรือสตาร์ทไม่ติด รับประกันแบตลูกนี้ไหม และสาเหตุคืออะไร"),
    "ev_battery": ("แบตใหญ่ / ชาร์จ", r"แบต|ชาร์จ|charge", r"เสื่อม|ลด|ชาร์จไม่|ไม่เข้า|error|ช้า|ร้อน",
                   "เจ้าของรถหลายคนเล่าเรื่องแบตหรือการชาร์จ ประกันแบตครอบคลุมอาการนี้ไหม ขอใบผลสุขภาพแบต (SoH)"),
    "leak": ("น้ำรั่ว / น้ำมันซึม", r"น้ำ|น้ำมัน|หลังคา|ประตู|ยางขอบ", r"รั่ว|ซึม|หยด|น้ำเข้า",
             "เจ้าของรถหลายคนเล่าเรื่องน้ำหรือน้ำมันรั่วซึม ศูนย์เคยเคลมเรื่องนี้ไหม ขอดูใต้ท้องรถและขอบยางประตู"),
    "service": ("ศูนย์ / รออะไหล่", r"อะไหล่", r"รอ|นาน|ไม่มี|ขาด",
                "เจ้าของรถหลายคนเล่าว่ารออะไหล่นาน ถ้าต้องรออะไหล่ ปกติกี่วัน และมีรถให้ใช้ระหว่างซ่อมไหม"),
    "rust_paint": ("สี / สนิม", r"สี|สนิม|ตัวถัง", r"ลอก|ร่อน|ด่าง|ขึ้น|บวม",
                   "เจ้าของรถหลายคนเล่าเรื่องสีหรือสนิม รับประกันสีและตัวถังกี่ปี"),
}

_TAG = re.compile(r"<[^>]+>")


def clean(text):
    return " ".join(_TAG.sub(" ", text or "").split()).lower()


def is_owner_report(text):
    return any(w in text for w in OWNER_WORDS)


def issues_in(text):
    """Issue keys whose subject and symptom both appear in one sentence of the comment."""
    out = []
    for sent in re.split(r"[.!?\n]| {2,}|ครับ|ค่ะ|คะ", text):
        for key, (_, subj, sym, _) in ISSUES.items():
            if key not in out and re.search(subj, sent) and (sym is None or re.search(sym, sent)):
                out.append(key)
    return out


_data = None


def _load():
    global _data
    if _data is None:
        try:
            with open(PATH, encoding="utf-8") as f:
                _data = json.load(f)
        except (OSError, ValueError):
            _data = {"families": {}}
    return _data


def family_key(brand, base):
    return f"{brand}|{base}"


def for_family(key):
    """Recurring issues of one model family, most owners first: [{key, label, owners, question, links}]."""
    fam = _load()["families"].get(key) or {}
    out = []
    for k, v in fam.get("issues", {}).items():
        if k in ISSUES and v.get("owners", 0) >= MIN_OWNERS:
            out.append({"key": k, "label": ISSUES[k][0], "owners": v["owners"], "question": ISSUES[k][3], "links": v.get("links", [])})
    return sorted(out, key=lambda x: -x["owners"])


def fetched():
    return _load().get("fetched")
