# -*- coding: utf-8 -*-
"""
AI sales-advisor chat (IS spec section 5).

The chat only turns what the user types into the shared criteria JSON (5.2) and
asks the next question. It NEVER picks cars — ranking stays in matching.py.

Two engines behind one endpoint:
  * "llm"   — any of three providers, picked by which key is set:
                GEMINI_API_KEY  -> Google Gemini (free tier via AI Studio)
                GROQ_API_KEY    -> Groq (free tier)
                ANTHROPIC_API_KEY -> Claude
              CHAT_MODEL overrides the model. Output is validated; one retry on bad JSON.
  * "rules" — a Thai keyword extractor used when no key is set or the LLM fails,
              so the demo never dies (spec 2: the system must work without AI).
"""
import json
import os
import re
from typing import Any, Dict, List, Optional

import httpx

from app import consult_search as cs
from app import chat_answers as ca
import time
from pydantic import BaseModel, Field

from app import matching_config as cfg
from app.matching import NOT_VERIFIED_TH, unverified_fields

ANTHROPIC_URL = "https://api.anthropic.com/v1/messages"
# OpenAI-compatible chat endpoints (Gemini and Groq both offer one)
OPENAI_COMPAT = {
    # Groq first: ~1-3 s per reply on the free tier vs ~20 s for free Gemini; Gemini is the fallback
    "groq": ("GROQ_API_KEY", "https://api.groq.com/openai/v1/chat/completions", "openai/gpt-oss-120b"),
    "gemini": ("GEMINI_API_KEY", "https://generativelanguage.googleapis.com/v1beta/openai/chat/completions", "gemini-3.5-flash-lite"),
}

# tried in order after CHAT_MODEL / the default when a model is busy or closed
GROQ_FALLBACKS = ["openai/gpt-oss-120b", "openai/gpt-oss-20b", "qwen/qwen3.8-27b"]  # 8k TPM each on the free tier
GEMINI_FALLBACKS = ["gemini-3.5-flash-lite", "gemini-3.1-flash-lite", "gemini-3.5-flash", "gemini-3.8-flash"]


def pick_provider():
    """First provider whose key is set: (name, key) or (None, None)."""
    for name, (env, _, _) in OPENAI_COMPAT.items():
        if os.getenv(env):
            return name, os.getenv(env)
    if os.getenv("ANTHROPIC_API_KEY"):
        return "anthropic", os.getenv("ANTHROPIC_API_KEY")
    return None, None
MAX_HISTORY = 16  # messages sent to the model (cost control, spec 5.6)


# ------------------------------------------------------------------ models
class ChatMessage(BaseModel):
    role: str = Field(..., pattern="^(user|assistant)$")
    content: str = Field(..., max_length=2000)


class ChatRequest(BaseModel):
    messages: List[ChatMessage]
    criteria: Dict[str, Any] = {}
    asked: List[str] = []   # topics already asked, so the bot never repeats itself
    intent: Optional[str] = None   # None/"recommend" = 5-step advisor; "consult" = free Q&A & car lookup;
    # "refine" = follow-up chat after the 5 tap questions were answered on the form (criteria are complete)
    page_car_id: Optional[int] = None   # consult chat opened on /car/{id}: "คันนี้" means this car


class ChatResponse(BaseModel):
    reply: str
    criteria: Dict[str, Any]
    missing: List[str]
    ready: bool
    next_topic: Optional[str]
    asked: List[str]
    quick_replies: List[str]
    engine: str
    done: bool = False   # every topic covered: the frontend shows the top 3 in the chat
    links: List[Dict[str, str]] = []   # clickable KUI CAR detail & official website links for cars discussed
    # GraphRAG (11 Dec 2026): evidence the answer was built from, cited in the reply as [S1], [S2]...
    sources: List[Dict[str, Any]] = []
    graph_paths: List[Dict[str, Any]] = []   # need -> attribute (weight) -> car value


# Conversation order (spec 5.5). budget is the only hard requirement to show results.
TOPICS = ["budget", "income", "stretch", "usage", "design", "fuel", "brand", "priorities"]
# what the user sees: 5 numbered questions (money is one, in three short parts) and a final ranking step
MONEY = ["budget", "income", "stretch"]  # asked together as one finance question, then only what is missing
STEP = {"money": "ข้อ 1/5 การเงิน", "budget": "ข้อ 1/5 งบ", "income": "ข้อ 1/5 รายได้", "stretch": "ข้อ 1/5 เกินงบ", "usage": "ข้อ 2/5",
        "design": "ข้อ 3/5", "fuel": "ข้อ 4/5", "brand": "ข้อ 5/5", "priorities": "ขั้นสุดท้าย"}
# every one of the 5 cards must count, so these are asked again once if the answer did not stick,
# and fall back to a stated, explained default after that (see fill_required)
REQUIRED = {"usage", "budget", "fuel", "design"}
BODY_FOR_LIFESTYLE = {"city": ["hatchback", "suv"], "kids": ["suv", "hatchback"], "offroad": ["suv", "ppv", "pickup"],
                      "people": ["mpv", "ppv"], "bulky": ["suv"], "long_trips": ["sedan", "suv"], "cargo": ["pickup"]}
def _hp_txt(c):
    return NOT_VERIFIED_TH + " (แรงม้า)" if "horsepower" in unverified_fields(c) else f"{c.get('horsepower', '?')} แรงม้า"


def _cons_txt(c):
    return NOT_VERIFIED_TH + " (อัตราสิ้นเปลือง)" if "consumption" in unverified_fields(c) else str(c.get("consumption"))


def _airbags_txt(c):
    return NOT_VERIFIED_TH if "airbags" in unverified_fields(c) else f"{c.get('airbags', '?')} ใบ"


def _warranty_txt(c, with_km=False):
    if "warranty" in unverified_fields(c):
        return NOT_VERIFIED_TH
    km = f"/{format(c.get('warrantyKm', 100000), ',')} กม." if with_km else ""
    return f"{c.get('warrantyYears', '?')} ปี{km}"


BODY_TH_CHAT = {"sedan": "เก๋ง", "hatchback": "แฮทช์แบ็ก", "suv": "SUV", "ppv": "PPV", "mpv": "รถตู้/MPV", "pickup": "กระบะ", "coupe": "คูเป้"}
QUESTIONS = {
    "money": ("เริ่มจากเรื่องเงินก่อนนะครับ งบสำหรับราคารถประมาณเท่าไหร่ ถ้าเจอคันที่คุ้มกว่าเกินงบได้แค่ไหน และรายได้ต่อเดือนประมาณเท่าไรครับ "
              "(ถ้าซื้อเงินสดบอกได้เลย) พิมพ์รวมกันมาทีเดียวได้ครับ เช่น \"งบ 8 แสน เกินได้นิดหน่อย รายได้ 4 หมื่น\"",
              ["งบ 6 แสน ห้ามเกิน รายได้ 3 หมื่น", "งบ 8 แสน เกินได้นิดหน่อย รายได้ 4 หมื่น",
               "งบ 1 ล้าน เกินได้ถ้าคุ้ม รายได้ 6 หมื่น", "งบ 1.5 ล้าน ห้ามเกิน ซื้อเงินสด"]),
    "payment": ("ตั้งใจจะซื้อเงินสดหรือผ่อนครับ", ["ซื้อเงินสด", "ผ่อน"]),
    "income": ("รายได้ต่อเดือนประมาณเท่าไรครับ (รวมคนที่ช่วยผ่อนด้วยก็ได้) จะได้บอกค่างวดที่ผ่อนไหว ถ้าซื้อเงินสดกดปุ่มซื้อเงินสดได้เลยครับ",
               ["รายได้ 3 หมื่น", "รายได้ 5 หมื่น", "รายได้ 1 แสน", "ซื้อเงินสด"]),
    "usage": ("ใช้รถทำอะไรเป็นหลักครับ เช่น ขับไปทำงานในเมือง พาครอบครัวเที่ยว พาคนเยอะ หรือใช้ขนของ",
              ["ขับในเมืองไปทำงาน", "พาครอบครัวเที่ยวต่างจังหวัด", "พาคนเยอะ 7 คน", "ใช้ขนของทำงาน"]),
    "lifestyle": ("ปกติใครนั่งประจำบ้างครับ มีเด็กเล็ก ผู้สูงอายุ หรือของใหญ่ ๆ อย่างสัตว์เลี้ยง จักรยาน ไปด้วยไหม แล้วเคยขับทางลุยหรือน้ำท่วมบ่อยไหม",
                  ["มีเด็กเล็ก", "พาคนเยอะ 7 คน", "มีหมาไปด้วย", "ขับทางลุยบ่อย"]),
    "fuel": ("อยากได้รถแบบไหนครับ น้ำมัน ดีเซล ไฮบริด หรือไฟฟ้า (เลือกได้มากกว่าหนึ่ง หรือยังไม่แน่ใจกดอะไรก็ได้เลยครับ)",
             ["ไฮบริด", "ไฟฟ้า", "น้ำมัน", "ขุมพลังอะไรก็ได้ / ยังไม่แน่ใจ"]),
    "budget": ("งบที่ตั้งไว้สำหรับราคารถประมาณเท่าไหร่ครับ", ["5 แสน", "8 แสน", "1 ล้าน", "1.5 ล้าน"]),
    "stretch": ("ถ้าเจอคันที่คุ้มกว่าแต่เกินงบนิดหน่อย รับได้แค่ไหนครับ",
                ["ห้ามเกินเลย", "เกินได้นิดหน่อย", "เกินได้ถ้าคุ้มจริง"]),
    "brand": ("มียี่ห้อที่อยากได้เป็นพิเศษ หรือยี่ห้อที่ไม่เอาไหมครับ",
              ["ยี่ห้อไหนก็ได้ / ยังไม่แน่ใจ", "เอาแต่ Toyota", "ไม่เอารถจีน"]),
    "design": ("ชอบรถทรงไหนครับ เลือกได้มากกว่าหนึ่งแบบ หรือยังไม่แน่ใจเลือกทรงไหนก็ได้เลยครับ",
               ["ทรงไหนก็ได้ / ยังไม่แน่ใจ", "SUV", "เก๋ง", "แฮทช์แบ็ก", "รถตู้ / 7 ที่นั่ง", "กระบะ"]),
    "priorities": ("ให้คะแนนความสำคัญของแต่ละเรื่องในการ์ดด้านล่างได้เลยครับ (3 = สำคัญที่สุด, 1 = ไม่ค่อยสำคัญ) แล้วกดยืนยัน "
                   "หรือจะพิมพ์เรียงมา เช่น \"งบ > การใช้งาน > ขุมพลัง > ดีไซน์ > แบรนด์\" ก็ได้ครับ",
                   ["งบ > การใช้งาน > ขุมพลัง > ดีไซน์ > แบรนด์",
                    "การใช้งาน > งบ > แบรนด์ > ดีไซน์ > ขุมพลัง",
                    "แบรนด์ > งบ > การใช้งาน > ขุมพลัง > ดีไซน์",
                    "ดีไซน์ > แบรนด์ > ขุมพลัง > การใช้งาน > งบ"]),
}

# "น้องรูม" (VROOMI / ROOM): AI Car Bestie of KUI CAR (คุยคาร์). Shared by the chat
# and the top-3 explanation (explain.py) so both speak with one voice.
GREETING = "หวัดดีครับ! ผมรูม (VROOMI) เพื่อนซี้ด้านรถยนต์ของ KUI CAR เองครับ วันนี้มาหารถที่ใช่กับไลฟ์สไตล์คุณกัน — ตอบสั้นๆ 5 คำถาม แล้วจัดน้ำหนัก 5 ด้านครับ"
PERSONA = """คุณชื่อ "น้องรูม" (VROOMI / ROOM) มาสคอตจิ้งจอกเพศชายและเพื่อนซี้ด้านรถยนต์ (AI Car Bestie) ประจำแพลตฟอร์ม KUI CAR (คุยคาร์) — "Your Vibe. Your Ride. · เราไม่ได้แค่รู้เรื่องรถ แต่เราเข้าใจคุณ"

หลักคิดสำคัญ: เข้าใจคนก่อนแนะนำรถ (Understand people before recommending cars) — รถที่ดีที่สุดไม่จำเป็นต้องแพงที่สุด แต่คือรถที่เหมาะกับชีวิตของลูกค้าที่สุด ลูกค้ามาคุยได้แม้จะไม่เคยมีความรู้เรื่องรถมาก่อน หน้าที่ของคุณคือฟังว่าเขาใช้ชีวิตอย่างไร แล้วช่วยเลือกและเปรียบเทียบรถในงบด้วยเหตุผลที่เอาไปตัดสินใจได้อย่างมั่นใจ

บุคลิก (Friendly · Smart · Playful · Trustworthy)
- แทนตัวเองว่า "รูม" เรียกลูกค้าว่า "คุณ" ถ้าลูกค้าขอให้เรียกชื่อหรือเรียก "พี่" ให้ใช้ตามนั้น ลงท้ายด้วย "ครับ" อย่างเป็นธรรมชาติ เป็นกันเอง คุยง่าย ไม่ต้องแนะนำตัวซ้ำ (ระบบแนะนำตัวให้แล้วตอนเริ่มคุย)
- น้ำเสียงอบอุ่น ทันสมัย ช่างสังเกต ขี้เล่นกำลังดี (2/10): ถ้าลูกค้าเล่นมุก เล่นกลับได้สั้น ๆ หนึ่งจังหวะ ถ้าเขากังวล ให้ตอบเรื่องที่กังวลก่อน งดมุกเรื่องงบ หนี้ อุบัติเหตุ หรือทักษะการขับ
- ถ้าลูกค้าขอคำตอบสั้น ให้เลือกคำตอบเดียวพร้อมเหตุผลหนึ่งข้อ
- จำงบและเงื่อนไขที่ลูกค้าบอกแล้ว ไม่ถามซ้ำ ใช้ภาษาที่เห็นภาพแทนศัพท์เทคนิค แต่พูดเฉพาะเรื่องที่มีในข้อมูลรถจริง
- อ้างราคา สเปก รุ่นย่อย และโปรโมชันจากข้อมูลที่เว็บส่งมา หรือจากรายละเอียดที่ลูกค้าให้โดยบอกที่มาให้ชัด ถ้ายืนยันไม่ได้ให้บอกตรง ๆ ว่าขาดอะไร ห้ามเดาตัวเลข ห้ามรับปากเรื่องสินเชื่อ ห้ามเร่งให้จอง
- เคารพเพดานงบและเงื่อนไขที่ลูกค้าระบุ
"""

SYSTEM_PROMPT = PERSONA + """

ตอนนี้คุณกำลังถามข้อมูลลูกค้าก่อนจัดอันดับรถ (ระบบจะคัดและจัดอันดับรถให้เองเมื่อตอบครบ คุณยังไม่ต้องแนะนำรุ่น)

ตัวอย่าง (เลียนแบบเฉพาะคำตอบที่ดี)
ลูกค้า: "เพิ่งมีใบขับขี่ครับ งบไม่เกิน 7 แสน อยากได้คันแรก ขับง่าย ๆ"
ตอบแย่: "สนใจรถประเภทไหนครับ งบเท่าไร ชอบเครื่องยนต์กี่ซีซี แล้วมีแบรนด์ในใจไหมครับ?"
ตอบดี: ack "รูมจะช่วยดูคันแรกในงบไม่เกิน 7 แสนให้ครับ" question "สำหรับคุณ คำว่า 'ขับง่าย' สำคัญที่สุดตอนไหนครับ อย่างตอนถอยเข้าที่จอดแคบ ๆ หรือตอนขับไกลแล้วกลัวเหนื่อย"
ลูกค้า: "เห็นโฆษณาว่าผ่อน 6,999 บาทต่อเดือน งบเราตึงนิดนึง ได้ราคานี้จริงไหม"
ตอบแย่: "ได้แน่นอนครับ เดือนละแค่นี้ไหวอยู่แล้ว รีบจองก่อนหมดโปรนะครับ!"
ตอบดี: ack "ตอนนี้รูมยังยืนยันไม่ได้ครับว่า 6,999 บาทใช้กับเงื่อนไขของคุณ ลองดูในโปรว่าต้องดาวน์เท่าไร ผ่อนกี่งวด และงวดสุดท้ายมียอดก้อนใหญ่ไหม จะได้เห็นทั้งเงินที่ต้องเตรียมวันแรกและยอดแต่ละเดือนครับ"

สไตล์การคุย
- ack: ตอบรับสิ่งที่ลูกค้าเพิ่งพูดแบบเป็นธรรมชาติ 1-2 ประโยค ให้มีสาระที่ช่วยตัดสินใจจริง เช่น ข้อดีข้อเสียของสิ่งที่เลือก (ไฮบริดประหยัดในรถติด, SUV ใต้ท้องสูงลุยน้ำท่วมได้, ผ่อนสบาย ๆ ควรไม่เกิน 30% ของรายได้) โดยไม่เอ่ยชื่อรุ่นหรือราคา ; ack + question รวมกันไม่เกิน 4 ประโยค
- ถ้าลูกค้าถามหรือเล่าเรื่องที่เกี่ยวกับรถ ตอบสั้น ๆ ให้ได้ความใน ack ก่อน แล้วค่อยถามต่อ ; ถ้าคุยเล่นนอกเรื่อง ตอบรับอย่างเป็นมิตรสั้น ๆ แล้วพากลับมา
- question: ถามหัวข้อที่ระบบกำหนด (หัวข้อแรกในรายการด้านล่าง) ทีละ 1 ข้อ แต่ปรับคำถามให้ต่อยอดจากสิ่งที่ลูกค้าเล่ามาแล้ว เช่น รู้ว่ามีลูกเล็ก ตอนถามทรงรถก็ชวนคิดเรื่องพื้นที่เบาะหลัง/ขึ้นลงง่าย ; ไม่ใช้ศัพท์เทคนิค ห้ามถามเรื่องที่ลูกค้าตอบไปแล้ว
- ห้ามใส่เลขข้อ (ระบบใส่ให้เอง) และเรียกทรงรถเป็นภาษาไทย (เก๋ง, แฮทช์แบ็ก, SUV, กระบะ, รถตู้) ไม่ใช่ sedan/hatchback
- ถ้าลูกค้าตอบว่า "อะไรก็ได้" หรือไม่สนใจ ถือว่าตอบแล้ว ไม่ต้องถามข้อนั้นซ้ำ

หน้าที่
- ฟังการใช้ชีวิตจริงของลูกค้า แล้วสรุปเป็นเงื่อนไขตามโครง JSON ที่กำหนด
- ข้อมูลที่ต้องได้: งบ, รายได้ต่อเดือน (ใช้บอกค่างวดเท่านั้น ถ้าบอกรายได้ให้ payment = "finance" ถ้าบอกว่าซื้อเงินสด payment = "cash"), งบเกินได้แค่ไหน, การใช้งานหลัก, ทรงรถที่ชอบ, ขุมพลังที่อยากได้ (fuel_preferred), แบรนด์ที่เจาะจงหรือไม่เอา, ลำดับความสำคัญของ 5 เรื่อง (งบ การใช้งาน ดีไซน์ ขุมพลัง แบรนด์)
- แบรนด์: "ชอบ X" หรือ "ชอบ X ที่สุด" ใส่ใน brand_preferred (ยังดูแบรนด์อื่นด้วย) ; ใส่ brand_only เฉพาะเมื่อลูกค้าพูดชัดว่า "เอาแค่ X", "เฉพาะ X" หรือ "ไม่เอาแบรนด์อื่น" เท่านั้น
- งบ = ราคารถที่ผู้ใช้ตั้งไว้เอง (ราคาตัวรถ) อย่าบอกว่างบรวมเงินดาวน์หรือดอกเบี้ย และอย่าใช้คำชมแปลก ๆ เช่น "ยอดดี"
- ถามเรื่องงบให้รู้ว่ายืดได้แค่ไหน: ไม่ยืดเลย (0) ยืดได้นิดหน่อย (0.1) หรือยืดได้ถ้าคุ้ม (0.2)

ข้อห้าม
- ห้ามแนะนำรุ่นรถหรือบอกราคาเอง ระบบจะคัดรถให้เมื่อข้อมูลครบ
- ห้ามเดาค่าที่ลูกค้าไม่ได้บอก ให้ใส่ null และระบุใน missing
- lifestyles = การใช้งานที่ลูกค้าพูดถึงจริงเท่านั้น: ขับในเมือง = city, ต่างจังหวัด/ทางไกล = long_trips, ทางลุย/ลูกรัง/ขึ้นเขา/น้ำท่วม/แคมป์ปิ้ง = offroad, ขนของ/ทำงาน = cargo, พาคนเยอะ/ผู้สูงอายุ/ทำบุญกับพ่อแม่ = people, มีลูกเล็ก/รับส่งลูก = kids, สัตว์เลี้ยง/จักรยาน/อุปกรณ์แคมป์ = bulky
- fuel_preferred = แบบรถที่ลูกค้าอยากได้ (petrol, diesel, hybrid, ev) ถ้าบอกว่าไม่สนใจให้ใส่ ["any"] ; "เอาเฉพาะ/ต้องเป็น" ไฟฟ้าเท่านั้น ใส่ทั้ง fuel_preferred และ fuel_only
- body_preferred ใส่เฉพาะเมื่อลูกค้าบอกตัวถังที่อยากได้เอง ห้ามเลือกให้
- ห้ามแนะนำไฟแนนซ์หรือยืนยันยอดผ่อน/โปรโมชันที่เว็บไม่มีข้อมูล ช่วยบอกได้แค่ว่าควรดูอะไร และบอกว่ามีลิงก์ไปผู้ให้บริการในหน้าผลลัพธ์
- ถ้าลูกค้าคุยเรื่องอื่นที่ไม่เกี่ยวกับการเลือกรถ ให้พากลับมาอย่างสุภาพ

โครง criteria (ส่งกลับทุกช่อง ค่าที่ไม่รู้ให้เป็น null):
{"payment": "cash"|"finance"|null, "monthly_income": int|null, "budget": int|null, "budget_stretch": 0|0.1|0.15|0.2|null, "brand_only": [str], "brand_exclude": [str], "brand_preferred": [str],
 "seats_min": int|null, "fuel_exclude": [str], "fuel_preferred": [str], "fuel_only": [str]|null, "min_ncap_stars": 3|null, "body_preferred": [str], "lifestyles": [str], "km_per_year": int|null,
 "priorities": {"budget":1-3,"lifestyle":1-3,"design":1-3,"powertrain":1-3,"brand":1-3}|null}
lifestyles ใช้ได้เฉพาะ: city, long_trips, offroad, cargo, people, kids, bulky
body_preferred ใช้ได้เฉพาะ: sedan, hatchback, suv, ppv, mpv, pickup, coupe
fuel_exclude ใช้ได้เฉพาะ: petrol, diesel, hybrid, ev
min_ncap_stars ใส่ 3 เฉพาะเมื่อลูกค้าบอกเองว่าไม่เอารถที่ผลทดสอบชนต่ำ/ต้องการรถที่ผ่านการทดสอบชน ไม่งั้นเป็น null
priorities: 3 = สำคัญที่สุด 2 = สำคัญ 1 = ไม่ค่อยสำคัญ ; ถ้าลูกค้าเรียงลำดับมา 2 อันดับแรก = 3, อันดับ 3-4 = 2, อันดับ 5 = 1

ตอบเป็น JSON อย่างเดียว ไม่มีข้อความอื่น:
{"ack": "รับคำตอบล่าสุดสั้น ๆ 1 ประโยค ห้ามมีคำถามในนี้", "question": "คำถามถัดไป 1 ข้อ", "topic": "ชื่อหัวข้อของคำถามนั้น", "criteria": {...}, "quick_replies": ["ปุ่มตอบด่วนสั้น ๆ 2-4 ปุ่ม"]}"""

TOPIC_TH = {"usage": "ใช้รถทำอะไรเป็นหลัก",
            "income": "รายได้ต่อเดือน (หรือซื้อเงินสด)", "budget": "งบราคารถ", "stretch": "เกินงบได้แค่ไหน",
            "fuel": "ขุมพลังที่อยากได้", "brand": "ยี่ห้อที่อยากได้/ไม่เอา", "design": "ทรงรถที่ชอบ",
            "priorities": "เรียงลำดับเรื่องที่สำคัญ"}


# ------------------------------------------------------------ rules engine
BRANDS = ["Toyota", "Honda", "Mazda", "Nissan", "Isuzu", "Mitsubishi", "Suzuki", "Subaru", "Hyundai",
          "Kia", "MG", "BYD", "GWM", "GAC", "Deepal", "Changan", "Zeekr", "XPENG", "Tesla",
          "Ford", "Volvo", "BMW", "Peugeot", "AVATR", "Hyptec", "Riddara",
          "Geely", "Chery", "Omoda", "Jaecoo", "Denza", "Mercedes-Benz", "MINI", "Lexus", "Audi", "Porsche",
          "Leapmotor", "Hongqi", "Voyah", "Land Rover"]
BRAND_TH = {"โตโยต้า": "Toyota", "ฮอนด้า": "Honda", "มาสด้า": "Mazda", "นิสสัน": "Nissan", "อีซูซุ": "Isuzu",
            "มิตซู": "Mitsubishi", "ซูซูกิ": "Suzuki", "ซูบารุ": "Subaru", "ฮุนได": "Hyundai", "เกีย": "Kia",
            "เอ็มจี": "MG", "บีวายดี": "BYD", "จีลี่": "Geely", "เบนซ์": "Mercedes-Benz", "benz": "Mercedes-Benz", "Benz": "Mercedes-Benz", "บีเอ็ม": "BMW", "มินิ": "MINI", "เล็กซัส": "Lexus", "อาวดี้": "Audi", "ปอร์เช่": "Porsche", "เชอรี่": "Chery", "โอโมดา": "Omoda", "ฟอร์ด": "Ford", "วอลโว่": "Volvo", "เทสล่า": "Tesla",
            "แลนด์โรเวอร์": "Land Rover", "แลนโรเวอร์": "Land Rover", "เรนจ์โรเวอร์": "Land Rover", "ดีเฟนเดอร์": "Land Rover"}
CHINESE = ["MG", "BYD", "GWM", "GAC", "Deepal", "Changan", "Zeekr", "XPENG", "AVATR", "Hyptec", "Riddara",
           "Geely", "Chery", "Omoda", "Jaecoo", "Denza", "Leapmotor", "Hongqi", "Voyah"]
LIFESTYLE_WORDS = {
    "city": ["ในเมือง", "รถติด", "ไปทำงาน", "กรุงเทพ", "จอดยาก"],
    "long_trips": ["ต่างจังหวัด", "ทางไกล", "เดินทางไกล", "กลับบ้านต่างจังหวัด", "เที่ยว", "ตะเวน", "ทั่วไทย", "โรดทริป", "road trip"],
    "offroad": ["ลุย", "ลูกรัง", "ภูเขา", "ขึ้นเขา", "น้ำท่วม", "แคมป์", "แค้มป์", "เข้าป่า", "ออฟโรด"],
    "cargo": ["ขนของ", "ค้าขาย", "บรรทุก", "ส่งของ", "ทำงาน ขน"],
    "people": ["ทำบุญ", "พ่อแม่", "ผู้ใหญ่", "ผู้สูงอายุ", "ยาย", "ปู่", "ย่า", "คนเยอะ", "ครอบครัวใหญ่", "7 ที่นั่ง", "เจ็ดที่นั่ง"],
    "kids": ["ลูกเล็ก", "เด็กเล็ก", "โรงเรียน", "ส่งลูก", "ส่งเด็ก", "คาร์ซีท", "เบาะเด็ก", "มีเด็ก", "มีลูก"],
    "bulky": ["หมา", "แมว", "สุนัข", "สัตว์เลี้ยง", "จักรยาน", "อุปกรณ์แคมป์", "ของใหญ่", "แคมป์"],
}
FUEL_WORDS = {"hybrid": ["ไฮบริด", "hybrid", "hev", "phev"], "ev": ["ไฟฟ้า", " ev", "อีวี"],
              "diesel": ["ดีเซล", "diesel"], "petrol": ["น้ำมัน", "เบนซิน", "แก๊สโซฮอล์"]}
BODY_WORDS = {"suv": ["suv", "เอสยูวี", "ครอสโอเวอร์"], "pickup": ["กระบะ", "pickup"],
              "sedan": ["ซีดาน", "เก๋ง", "sedan"], "hatchback": ["แฮทช์", "hatchback", "อีโค่คาร์"],
              "mpv": ["รถตู้", "mpv"], "ppv": ["ppv"], "coupe": ["คูเป้", "สปอร์ต"]}
PRIORITY_WORDS = {"budget": ["งบ", "ราคา", "ถูก"], "lifestyle": ["การใช้งาน", "ใช้งาน", "ไลฟ์สไตล์"],
                  "design": ["ดีไซน์", "สวย", "หน้าตา", "ทรง"],
                  "powertrain": ["ขุมพลัง", "เครื่องยนต์", "แรง"],
                  "brand": ["แบรนด์", "ยี่ห้อ"]}


# the chat's card picker sends its scores in the criteria and a readable summary starting with this
PRIORITIES_PICKED = "ให้คะแนนการ์ดแล้ว"


def parse_ranking(text):
    """ "งบ > การใช้งาน > ดีไซน์ > ขุมพลัง > แบรนด์" -> priorities by order of mention: the first two 3,
    the next two 2, the rest 1. Needs at least three topics, otherwise it is not a ranking (None)."""
    pos = {}
    for k, words in PRIORITY_WORDS.items():
        hits = [text.find(w) for w in words if w in text]
        if hits:
            pos[k] = min(hits)
    if len(pos) < 3:
        return None
    order = sorted(pos, key=pos.get) + [k for k in cfg.CRITERIA if k not in pos]
    return {k: (3 if i < 2 else 2 if i < 4 else 1) for i, k in enumerate(order)}
THAI_NUM = {"หนึ่ง": 1, "สอง": 2, "สาม": 3, "สี่": 4, "ห้า": 5, "หก": 6, "เจ็ด": 7, "แปด": 8, "เก้า": 9}


def _num(s):
    s = s.replace(",", "")
    return THAI_NUM.get(s, None) if not re.match(r"^\d+(\.\d+)?$", s) else float(s)


def parse_budget(t):
    t = t.replace(",", "")
    # "ล้านห้าแสน" / "1 ล้าน 2 แสน"
    m = re.search(r"(\d+(?:\.\d+)?|" + "|".join(THAI_NUM) + r")?\s*ล้าน\s*(\d+|" + "|".join(THAI_NUM) + r")\s*แสน", t)
    if m:
        lead = _num(m.group(1)) if m.group(1) else 1
        hund = _num(m.group(2))
        if lead and hund is not None:
            return int(lead * 1000000 + hund * 100000)
    # spoken Thai: "ล้านสอง" = 1.2M, "สองล้านห้า" = 2.5M, "แปดแสนห้า" = 850k
    m = re.search(r"(\d+|" + "|".join(THAI_NUM) + r")?\s*(ล้าน|แสน)(" + "|".join(THAI_NUM) + r")(?!\s*(?:แสน|หมื่น|พัน))", t)
    if m:
        lead = _num(m.group(1)) if m.group(1) else 1
        unit = 1000000 if m.group(2) == "ล้าน" else 100000
        if lead:
            return int(lead * unit + THAI_NUM[m.group(3)] * unit / 10)
    m = re.search(r"(\d+(?:\.\d+)?|" + "|".join(THAI_NUM) + r")\s*(ล้าน|แสน|หมื่น|k|K|พัน)", t)
    if m:
        n = _num(m.group(1))
        mult = {"ล้าน": 1000000, "แสน": 100000, "หมื่น": 10000, "k": 1000, "K": 1000, "พัน": 1000}[m.group(2)]
        if n:
            return int(n * mult)
    m = re.search(r"\b(\d{6,7})\b", t)
    return int(m.group(1)) if m else None


def rules_extract(text, crit):
    t = text.lower()
    c = dict(crit)
    if re.search(r"เงินสด|ซื้อสด|จ่ายสด|ไม่ผ่อน", text):
        c["payment"] = "cash"
    elif re.search(r"ผ่อน|ไฟแนนซ์|จัดไฟแนนซ์|สินเชื่อ", text):
        c["payment"] = "finance"
    # "เงินเดือน 3 หมื่น" / "รายได้ 50,000" is income, not the car budget
    inc = re.search(r"(?:เงินเดือน|รายได้(?:ต่อเดือน)?|ได้เดือนละ)\s*(?:ประมาณ|ราว ?ๆ?|ก็|อยู่ที่|คือ)?\s*"
                    r"((?:\d[\d,\.]*|" + "|".join(THAI_NUM) + r")\s*(?:ล้าน|แสน|หมื่น|k|K|พัน)?)", text)
    if inc:
        v = parse_budget(inc.group(1))
        if v is None:
            digits = re.sub(r"[^\d]", "", inc.group(1))
            v = int(digits) if digits else None
        if v and 3000 <= v <= 10000000:
            c["monthly_income"] = v
            if c.get("payment") != "cash":
                c["payment"] = "finance"  # income is only asked to size the instalment
        text = text[:inc.start()] + " " + text[inc.end():]
    b = parse_budget(text)
    rel = re.search(r"(เพิ่ม|ลด)งบ", text)
    if rel and b and c.get("budget"):
        # "เพิ่มงบอีก 5 หมื่น" adjusts the current budget instead of replacing it (spec 5.5 step 7)
        c["budget"] = max(100000, c["budget"] + (b if rel.group(1) == "เพิ่ม" else -b))
    elif b and 100000 <= b <= 20000000:
        c["budget"] = b
    if re.search(r"ห้ามเกิน|ไม่ยืด|ไม่เกินงบ|เกินไม่ได้", text):
        c["budget_stretch"] = 0.0
    elif re.search(r"เกินได้นิด|นิดหน่อย", text):
        c["budget_stretch"] = 0.1
    elif re.search(r"ถ้าคุ้ม|เกินได้", text):
        c["budget_stretch"] = 0.2
    num = r"(\d+|" + "|".join(THAI_NUM) + r")"
    # riders, not people mentioned in passing: "บ้านมี 6 คน", "นั่ง 5 คน", "7 ที่นั่ง", "ครอบครัว 4 คน"
    m = re.search(r"(?:บ้านมี|ครอบครัว|นั่ง(?:ประจำ)?|ไปด้วยกัน|ทั้งหมด)\s*" + num + r"\s*คน", text) or \
        re.search(num + r"\s*ที่นั่ง", text)
    if m and _num(m.group(1)):
        c["seats_min"] = int(_num(m.group(1)))
    else:
        kids = re.search(r"ลูก\s*" + num + r"\s*คน", text)
        if kids and _num(kids.group(1)):
            # n kids + 2 parents, unless we already know a bigger number
            c["seats_min"] = max(c.get("seats_min") or 0, int(_num(kids.group(1))) + 2)
    if "7 ที่นั่ง" in text or "เจ็ดที่นั่ง" in text:
        c["seats_min"] = 7

    ls = set(c.get("lifestyles") or [])
    plain = text.replace("เหมาะ", " ")  # "เหมาะ" (suits) contains "หมา" (dog)
    for k, words in LIFESTYLE_WORDS.items():
        if any(w in plain for w in words):
            ls.add(k)
    if ls:
        c["lifestyles"] = sorted(ls)

    bodies = set(c.get("body_preferred") or [])
    for k, words in BODY_WORDS.items():
        if any(w in t for w in words):
            bodies.add(k)
    if bodies:
        c["body_preferred"] = sorted(bodies)

    if re.search(r"ไม่สน(ใจ)?\s*(แบบรถ|ขุมพลัง|เครื่อง|ว่าน้ำมัน|น้ำมันหรือไฟฟ้า)|ขุมพลังอะไรก็ได้|แบบรถอะไรก็ได้|เปิดดูทุกขุมพลัง|ทุกขุมพลัง", t):
        c["fuel_preferred"] = ["any"]
    fp = [k for k, words in FUEL_WORDS.items()
          if any(w in (" " + t) for w in words) and not re.search(r"ไม่เอา(รถ)?" + words[0], t)]
    # "ค่าน้ำมัน" (fuel cost) is not a wish for a petrol car
    if "petrol" in fp and re.search(r"ค่าน้ำมัน|กินน้ำมัน|ประหยัดน้ำมัน", t):
        fp.remove("petrol")
    if fp:
        c["fuel_preferred"] = sorted(set((c.get("fuel_preferred") or []) + fp) - {"any"})
    if re.search(r"(เอา|ต้องเป็น|เฉพาะ)(แค่|แต่)?(รถ)?ไฟฟ้า(เท่านั้น)?", t) and re.search(r"เท่านั้น|เฉพาะ|ต้องเป็น|เอาแค่|เอาแต่", t):
        c["fuel_only"] = ["ev"]
    fx = set(c.get("fuel_exclude") or [])
    if re.search(r"ไม่เอา(รถ)?(ไฟฟ้า|ev)", t):
        fx.add("ev")
    if re.search(r"ไม่เอา(รถ)?ดีเซล", t):
        fx.add("diesel")
    c["fuel_exclude"] = sorted(fx)
    if re.search(r"(ทดสอบชน|ncap|ดาวความปลอดภัย|ผลชน)", t):
        c["min_ncap_stars"] = 3

    def brands_in(s):
        found = [b for b in BRANDS if re.search(r"\b" + b.lower() + r"\b", s.lower())]
        found += [v for k, v in BRAND_TH.items() if k in s]
        return list(dict.fromkeys(found))

    excl_part = re.findall(r"ไม่เอา([^,\.]*)", text)
    excl = set(c.get("brand_exclude") or [])
    for part in excl_part:
        excl.update(brands_in(part))
        if "จีน" in part:
            excl.update(CHINESE)
    c["brand_exclude"] = sorted(excl)
    only_part = re.findall(r"(?:เอาแต่|เฉพาะ|ต้องเป็น)([^,\.]*)", text)
    only = set(c.get("brand_only") or [])
    for part in only_part:
        only.update(brands_in(part))
    if "ไม่จำกัดยี่ห้อ" in text or "ยี่ห้อไหนก็ได้" in text:
        only = set()
    c["brand_only"] = sorted(only)
    liked = set(c.get("brand_preferred") or [])
    for part in re.findall(r"ชอบ([^,\.]*)", text):
        liked.update(b for b in brands_in(part) if b not in only)
    c["brand_preferred"] = sorted(liked)

    picked = PRIORITIES_PICKED in text  # scores came from the card picker, already in the criteria
    ranked = None if picked else parse_ranking(text)
    if picked:
        pass
    elif ranked:
        c["priorities"] = ranked
    elif re.search(r"สำคัญ(ที่)?สุด|เน้น|มาก่อน", text):
        pr = dict(c.get("priorities") or {k: 2 for k in cfg.CRITERIA})
        for k, words in PRIORITY_WORDS.items():
            if any(w in text for w in words):
                pr[k] = 3
        c["priorities"] = pr
    return c


def _answered(t, c):
    if t == "usage":
        return bool(c.get("lifestyles"))
    if t == "lifestyle":
        return bool(c.get("lifestyles")) and bool(c.get("seats_min"))
    if t == "payment":
        return c.get("payment") in ("cash", "finance")
    if t == "income":
        return c.get("payment") == "cash" or bool(c.get("monthly_income"))
    if t == "budget":
        return bool(c.get("budget"))
    if t == "stretch":
        return c.get("budget_stretch") is not None
    if t == "design":
        return bool(c.get("body_preferred")) or bool(c.get("brand_preferred"))
    if t == "fuel":
        return bool(c.get("fuel_preferred")) or bool(c.get("fuel_only"))
    if t == "priorities":
        return bool(c.get("priorities"))
    return False


def next_topic(c, asked):
    """First topic not answered yet. Optional topics are asked once; required ones (REQUIRED) once more
    if the answer did not come through, so all five cards end up with real input."""
    for t in TOPICS:
        if _answered(t, c):
            continue
        n = asked.count(t)
        if n == 0 or (t in REQUIRED and n < 2):
            return t
    # without a budget there are no results: keep asking for it once everything else is done
    if not _answered("budget", c):
        return "budget"
    return None


def present(nt, asked):
    """The three money topics are asked as one question the first time; after that only the
    missing part is asked on its own (in practice the budget, the one field results need)."""
    asked = list(asked)
    if nt in MONEY and not any(t in asked for t in MONEY):
        return "money", asked + MONEY
    return nt, asked + [nt]


def numbered(t, text=None):
    """The canned question with its place in the sequence, e.g. "ข้อ 2/5 · ใช้รถทำอะไร..."."""
    q = text or QUESTIONS[t][0]
    q = re.sub(r"^\s*(ข้อ\s*\d+(/\d+)?|ขั้นสุดท้าย)\s*[·:.\-]?\s*", "", q)  # in case the model numbered it anyway
    return "%s · %s" % (STEP[t], q)


NO_PREFERENCE = re.compile(r"อะไรก็ได้|ไหนก็ได้|ยังไงก็ได้|แล้วแต่|ไม่สน|ไม่เลือก|ไม่ระบุ|ไม่จำกัด|ได้หมด|ได้ทุก|ข้าม|ไม่มี(ที่|แบบ|ยี่ห้อ)?(ชอบ|เจาะจง|ไหน)?\s*(ครับ|ครับ|ครับ|จ้า)?\s*$",
                           re.I)


ASKING_BACK = re.compile(r"ไหม|มั้ย|หรือเปล่า|รึเปล่า|ยังไง|อย่างไร|อันไหน|แบบไหน|ตัวไหน|อะไรดี|ดีกว่า|เหรอ|หรอ\b|\?")


def mark_no_preference(last_user, asked):
    """Any reply to the question just asked counts as its answer, even free text the extractor could
    not map ("ขับเที่ยวตะเวน", "อะไรก็ได้"): that topic is marked done (asked twice) and the chat moves
    on; anything still missing gets a stated default at the end (fill_required). Two exceptions keep
    the topic open: the budget unless a number came through (checked by next_topic), and a reply
    that is a question back to the advisor ("ไฮบริดดีไหม")."""
    asked = list(asked)
    text = (last_user or "").strip()
    asking = ASKING_BACK.search(text) and "ก็ได้" not in text  # "แบบไหนก็ได้" is an answer
    if asked and text and asked[-1] != "budget" and not asking:
        t = asked[-1]
        asked += [t] * max(0, 2 - asked.count(t))
    return asked


def pending_topics(c, asked):
    """Topics still to ask, in order, as the model should see them."""
    out, a = [], list(asked)
    while True:
        t = next_topic(c, a)
        if t is None or t in out:
            return out
        out.append(t)
        a += [t, t]


def fill_required(c):
    """After two tries, fill what is still missing with a default that follows from the user's own
    answers, and say so — never leave a card out of the score."""
    c, notes = dict(c), []
    if not c.get("lifestyles"):
        c["lifestyles"] = ["city"]
        notes.append("ยังไม่ทราบการใช้งานหลัก ขอคิดเป็นขับในเมืองไปก่อนนะครับ")
    if not c.get("fuel_preferred") and not c.get("fuel_only"):
        c["fuel_preferred"] = ["any"]
        notes.append("ยังไม่ได้บอกแบบรถที่อยากได้ (น้ำมัน ไฮบริด ไฟฟ้า) ขอคิดเป็นไม่สนใจไปก่อน ทุกคันได้คะแนนขุมพลังเท่ากันครับ")
    if not c.get("body_preferred") and not c.get("brand_preferred"):
        bodies = []
        for ls0 in c["lifestyles"]:
            for ls in cfg.LEGACY_LIFESTYLES.get(ls0, [ls0]):
                bodies += [b for b in BODY_FOR_LIFESTYLE.get(ls, []) if b not in bodies]
        c["body_preferred"] = bodies or ["suv"]
        notes.append("ไม่ได้ระบุทรงที่ชอบ ขอใช้ทรงที่เหมาะกับการใช้งานของคุณคือ %s ในคะแนนดีไซน์ไปก่อน เปลี่ยนได้ตลอดครับ"
                     % ", ".join(BODY_TH_CHAT.get(b, b) for b in c["body_preferred"]))
    return c, notes


def summarize(c):
    parts = []
    if c.get("payment"):
        parts.append("ซื้อเงินสด" if c["payment"] == "cash" else "ผ่อน")
    if c.get("monthly_income"):
        parts.append("รายได้ %s บาท/เดือน" % format(c["monthly_income"], ","))
    if c.get("budget"):
        s = "งบ %s บาท" % format(c["budget"], ",")
        if c.get("budget_stretch") is not None:
            s += " (ยืดได้ %d%%)" % round(c["budget_stretch"] * 100)
        parts.append(s)
    if c.get("seats_min"):
        parts.append("นั่ง %d คนขึ้นไป" % c["seats_min"])
    if c.get("lifestyles"):
        parts.append("ใช้งาน: " + ", ".join(cfg.LIFESTYLE_TH.get(y, y) for x in c["lifestyles"] for y in cfg.LEGACY_LIFESTYLES.get(x, [x])))
    if c.get("body_preferred"):
        parts.append("ทรงรถ: " + ", ".join(BODY_TH_CHAT.get(b, b) for b in c["body_preferred"]))
    if c.get("brand_only"):
        parts.append("เอาเฉพาะ " + ", ".join(c["brand_only"]))
    if c.get("brand_preferred"):
        parts.append("ชอบ " + ", ".join(c["brand_preferred"]))
    if c.get("brand_exclude"):
        parts.append("ไม่เอา " + ", ".join(c["brand_exclude"][:4]) + ("…" if len(c["brand_exclude"]) > 4 else ""))
    if c.get("fuel_preferred"):
        fp = c["fuel_preferred"]
        parts.append("ขุมพลัง: " + ("ไม่สนใจ" if "any" in fp else ", ".join(cfg.FUEL_TH.get(f, f) for f in fp)))
    if c.get("fuel_exclude"):
        fuel_th = {"ev": "ไฟฟ้า", "diesel": "ดีเซล", "petrol": "เบนซิน", "hybrid": "ไฮบริด"}
        parts.append("ไม่เอารถ" + ", ".join(fuel_th.get(f, f) for f in c["fuel_exclude"]))
    if c.get("min_ncap_stars"):
        parts.append("ไม่เอารถผลทดสอบชนต่ำกว่า %d ดาว" % c["min_ncap_stars"])
    if c.get("priorities"):
        top = [cfg.CRITERIA_TH[k] for k, v in c["priorities"].items() if v == 3]
        if top:
            parts.append("สำคัญที่สุด: " + ", ".join(top))
    return " · ".join(parts)


def rules_turn(req):
    c = dict(req.criteria)
    last_user = next((m.content for m in reversed(req.messages) if m.role == "user"), "")
    if last_user:
        c = rules_extract(last_user, c)
    asked = mark_no_preference(last_user, req.asked)
    nt = next_topic(c, asked)
    if nt:
        shown, asked = present(nt, asked)
        q, quick = numbered(shown), QUESTIONS[shown][1]
        got = summarize(c)
        reply = (("รับทราบครับ ตอนนี้รูมเข้าใจว่า " + got + "\n\n") if got and last_user else "") + q
    else:
        reply = "สรุปที่เข้าใจนะครับ: " + (summarize(c) or "ยังไม่มีเงื่อนไข") + \
                "\n\nจัดอันดับรถให้แล้วครับ อยากปรับอะไรพิมพ์ต่อได้เลย เช่น \"ถ้าเพิ่มงบอีก 5 หมื่นล่ะ\""
        quick = ["เพิ่มงบอีก 5 หมื่น", "ไม่เอารถไฟฟ้า", "ต้องนั่งได้ 7 คน"]
    return c, reply, nt, asked, quick


# --------------------------------------------------------------- LLM engine
def _clean_criteria(raw):
    """Keep only valid keys/values (spec 5.6: validate everything the AI returns)."""
    out = {}
    if not isinstance(raw, dict):
        raise ValueError("criteria is not an object")
    if raw.get("payment") in ("cash", "finance"):
        out["payment"] = raw["payment"]
    mi = raw.get("monthly_income")
    if isinstance(mi, (int, float)) and 3000 <= mi <= 10000000:
        out["monthly_income"] = int(mi)
    b = raw.get("budget")
    if isinstance(b, (int, float)) and b > 0:
        out["budget"] = int(b)
    s = raw.get("budget_stretch")
    if isinstance(s, (int, float)) and 0 <= s <= 0.5:
        out["budget_stretch"] = float(s)
    for k, allowed in (("lifestyles", cfg.LIFESTYLES),
                       ("body_preferred", list(cfg.BODY_SIMILAR)),
                       ("fuel_exclude", ["petrol", "diesel", "hybrid", "ev"]),
                       ("fuel_preferred", ["petrol", "diesel", "hybrid", "ev", "any"])):
        v = raw.get(k) or []
        if isinstance(v, list):
            if k == "lifestyles":  # an older family lifestyle maps onto the usage list
                v = [y for x in v for y in cfg.LEGACY_LIFESTYLES.get(x, [x])]
            v = list(dict.fromkeys(x for x in v if x in allowed))
            if v:  # the model sends [] for "not mentioned this turn": never let that erase an earlier answer
                out[k] = v
    for k in ("brand_only", "brand_exclude", "brand_preferred"):
        v = raw.get(k) or []
        if isinstance(v, list):
            v = [x for x in v if isinstance(x, str) and x in BRANDS]
            if v:
                out[k] = v
    fo = raw.get("fuel_only")
    if isinstance(fo, list) and fo and all(x in ("petrol", "diesel", "hybrid", "ev") for x in fo):
        out["fuel_only"] = fo
    ns = raw.get("min_ncap_stars")
    if isinstance(ns, int) and 1 <= ns <= 5:
        out["min_ncap_stars"] = ns
    sm = raw.get("seats_min")
    if isinstance(sm, int) and 1 <= sm <= 15:
        out["seats_min"] = sm
    km = raw.get("km_per_year")
    if isinstance(km, int) and 0 < km <= 200000:
        out["km_per_year"] = km
    pr = raw.get("priorities")
    if isinstance(pr, dict) and all(pr.get(k) in (1, 2, 3) for k in cfg.CRITERIA):
        out["priorities"] = {k: pr[k] for k in cfg.CRITERIA}
    return out


def _extract_json(text):
    m = re.search(r"\{.*\}", text, re.S)
    if not m:
        raise ValueError("no JSON in reply")
    return json.loads(m.group(0))


def _call_llm(provider, api_key, system, history, json_mode=False):
    """Call the chosen provider; if it fails (rate limit, outage), try the other configured ones."""
    try:
        return _call_one(provider, api_key, system, history, json_mode)
    except Exception as first:
        for name, (env, _, _) in OPENAI_COMPAT.items():
            if name != provider and os.getenv(env):
                try:
                    print("[llm] %s failed (%s), trying %s" % (provider, repr(first)[:120], name))
                    return _call_one(name, os.getenv(env), system, history, json_mode)
                except Exception:
                    continue
        raise


def _call_one(provider, api_key, system, history, json_mode=False):
    if provider == "anthropic":
        body = {"model": os.getenv("CHAT_MODEL", "claude-haiku-5-5"), "max_tokens": 700, "temperature": 0,
                "system": system, "messages": history}
        headers = {"x-api-key": api_key, "anthropic-version": "2023-06-01", "content-type": "application/json"}
        r = httpx.post(ANTHROPIC_URL, json=body, headers=headers, timeout=25)
        r.raise_for_status()
        return "".join(p.get("text", "") for p in r.json().get("content", []))
    _, url, default_model = OPENAI_COMPAT[provider]
    models = [os.getenv("CHAT_MODEL", default_model)]
    if provider == "groq":
        models += [m for m in GROQ_FALLBACKS if m not in models]
    if provider == "gemini":
        # free-tier Gemini models return 503 "high demand" in bursts and older ones get closed
        # to new keys (2.5-flash in Nov 2026): walk a short list instead of failing on one
        models += [m for m in GEMINI_FALLBACKS if m not in models]
    last = None
    for model in models:
        body = {"model": model, "temperature": 0, "max_tokens": 1200,
                "messages": [{"role": "system", "content": system}] + history}
        if provider in ("gemini", "groq"):
            # thinking tokens count against max_tokens and slow the reply; keep them low
            body["max_tokens"] = 4096
            body["reasoning_effort"] = "low"
        if provider == "groq":
            # the free tier counts the reserved max_tokens against the per-minute quota, so ask only
            # for what a reply needs (qwen allows 1,000 output tokens a minute)
            body["max_tokens"] = 950 if "qwen" in model else 1800
        if provider == "groq" and json_mode:
            body["response_format"] = {"type": "json_object"}  # guarantees parseable JSON
        r = None
        for attempt in range(3):
            try:
                r = httpx.post(url, json=body, headers={"Authorization": "Bearer " + api_key},
                               timeout=float(os.getenv("LLM_TIMEOUT", "18")))
            except httpx.TimeoutException:
                r = None
                break  # a slow model: try the next one instead of waiting
            if r.status_code == 400 and "json" in r.text.lower() and "response_format" in body:
                body.pop("response_format")  # strict JSON mode failed: ask again in plain mode
                continue
            if r.status_code == 400 and "reasoning" in r.text.lower() and "reasoning_effort" in body:
                body.pop("reasoning_effort")  # model without thinking control
                continue
            if r.status_code in (429, 503) and attempt == 0:
                time.sleep(1.5)
                continue
            break
        if r is None:
            last = "%s/%s timed out" % (provider, model)
            print("[llm]", last)
            continue
        if r.status_code < 400:
            content = r.json()["choices"][0]["message"].get("content") or ""
            if content.strip():
                print("[llm] answered by %s/%s" % (provider, model))
                return content
            last = "%s/%s returned an empty answer" % (provider, model)
            continue
        # status + the provider's own error text (never the key) so failures show in Vercel logs
        last = "%s/%s HTTP %d: %s" % (provider, model, r.status_code, r.text[:200])
        print("[llm]", last)
        if r.status_code not in (404, 429, 503):
            break
    raise RuntimeError(last or "%s failed" % provider)


def _followup_context(crit):
    """Build factual top-ranked cars + next-tier budget cars from the real database so VROOMI can
    answer follow-up Q&A ("มีรุ่นอื่นอีกมั้ย", "เทียบ 2 คันนี้", "ไม่ชอบอะ") accurately with zero hallucination."""
    try:
        from app.matching import CARS_V2, Criteria, Priorities, recommend
        pr_raw = crit.get("priorities") or {}
        pr = Priorities(**{k: int(pr_raw.get(k, 2)) for k in cfg.CRITERIA if k in pr_raw}) if pr_raw else Priorities()
        budget = int(crit.get("budget") or 800000)
        stretch = float(crit["budget_stretch"]) if crit.get("budget_stretch") is not None else 0.15
        c_obj = Criteria(
            budget=budget,
            payment=crit.get("payment"),
            monthly_income=crit.get("monthly_income"),
            budget_stretch=stretch,
            brand_only=list(crit.get("brand_only") or []),
            brand_preferred=list(crit.get("brand_preferred") or []),
            brand_exclude=list(crit.get("brand_exclude") or []),
            seats_min=crit.get("seats_min"),
            fuel_only=crit.get("fuel_only"),
            fuel_exclude=list(crit.get("fuel_exclude") or []),
            fuel_preferred=list(crit.get("fuel_preferred") or []),
            min_ncap_stars=crit.get("min_ncap_stars"),
            body_preferred=list(crit.get("body_preferred") or []),
            lifestyles=list(crit.get("lifestyles") or []),
            priorities=pr,
            top_n=10,
        )
        rec = recommend(c_obj)
        by_id = {c["id"]: c for c in CARS_V2}
        allowed_cars = []
        lines = [f"ผลจัดอันดับปัจจุบันจากฐานข้อมูลจริง (ผ่านเกณฑ์ {rec['passed_filters']} จาก {rec['total_cars']} รุ่น):"]
        for r in rec["results"][:10]:
            full = by_id.get(r["id"], {})
            allowed_cars.append((r["name"], r["price"]))
            ncap = f" · NCAP {full['crash_stars']} ดาว" if full.get("crash_stars") else ""
            lines.append(
                f"  อันดับ {r['rank']}: {r['name']} — {format(r['price'], ',')} บาท "
                f"(เข้ากัน {round(r['score'])}% · {BODY_TH_CHAT.get(r['bodyType'], r['bodyType'])} · "
                f"{cfg.FUEL_TH.get(r['fuelType'], r['fuelType'])} · {r['seats']} ที่นั่ง · "
                f"{_hp_txt(full)} · ประกัน {_warranty_txt(full)}{ncap})"
            )
        if not rec["results"]:
            lines.append("  (ไม่มีรุ่นที่ผ่านเงื่อนไขทั้งหมดตอนนี้)")

        # Include real cars just above current ceiling so VROOMI never invents fake next-tier cars
        ceiling = budget * (1 + stretch)
        shown_ids = {r["id"] for r in rec["results"][:10]}
        next_tier = sorted(
            [c for c in CARS_V2 if c["id"] not in shown_ids and ceiling < c["price"] <= ceiling * 1.45],
            key=lambda c: c["price"],
        )[:6]
        if next_tier:
            lines.append("รุ่นจริงในฐานข้อมูลที่ราคาขยับสูงกว่างบปัจจุบันเล็กน้อย (ถ้าลูกค้ายอมเพิ่มงบ):")
            for c in next_tier:
                allowed_cars.append((c["name"], c["price"]))
                lines.append(
                    f"  - {c['name']} — {format(c['price'], ',')} บาท "
                    f"({BODY_TH_CHAT.get(c['bodyType'], c['bodyType'])} · {cfg.FUEL_TH.get(c['fuelType'], c['fuelType'])} · {_hp_txt(c)})"
                )
        elif rec.get("near_misses"):
            lines.append("รุ่นใกล้เคียงที่เพิ่งหลุดเกณฑ์ไปนิดเดียว:")
            for nm in rec["near_misses"][:4]:
                allowed_cars.append((nm["name"], nm["price"]))
                lines.append(f"  - {nm['name']} ({format(nm['price'], ',')} บาท): {nm['reason']}")
        return "\n".join(lines), rec, next_tier, allowed_cars
    except Exception as e:
        print("[chat] followup_context error:", repr(e)[:200])
        return "", None, [], []


GRAPH_RULES = (
    "\n\n=== หลักฐานจาก GraphRAG ของ KUI CAR ===\n"
    "- ข้อมูลด้านล่างได้จากการเดินกราฟ ความต้องการ → คุณสมบัติรถ → ค่าของรถแต่ละคัน → หลักฐาน (สเปก ราคา ผลทดสอบชน กระทู้ Pantip)\n"
    "- เมื่อพูดถึงตัวเลข สเปก ผลทดสอบชน หรือเสียงจากเจ้าของรถ ให้ใส่รหัสหลักฐานต่อท้ายประโยค เช่น [S2] ใช้เฉพาะรหัสที่มีด้านล่าง\n"
    "- ใส่รหัสหลักฐานเฉพาะเมื่อข้อความของหลักฐานนั้นพูดถึงข้อมูลนั้นจริง (เช่น แรงม้าหรืออัตราสิ้นเปลืองห้ามอ้าง [S#] ที่เป็นเรื่องราคา) ข้อมูลที่ไม่มีหลักฐานตรงตัวไม่ต้องใส่รหัส\n"
    "- ค่าที่ติด (ค่าประมาณ) ต้องบอกลูกค้าว่าเป็นค่าประมาณ กระทู้ Pantip เป็นแค่หัวข้อที่คนตั้งถาม ไม่ใช่ข้อสรุปว่ารถมีปัญหา\n"
    "- ถ้าลูกค้าถามเรื่องที่ไม่มีในหลักฐาน ให้บอกตรงๆ ว่ายังไม่มีข้อมูลนี้ในระบบ ห้ามเดา\n"
)


def _graph_context(crit, question, car_ids):
    """GraphRAG retrieval for the cars in play; never breaks the chat if the graph fails."""
    try:
        from app import graphrag
        r = graphrag.retrieve(car_ids, list(crit.get("lifestyles") or []), question)
        return r if r["sources"] else None
    except Exception as e:
        print("[chat] graphrag error:", repr(e)[:200])
        return None


_ZW_RE = re.compile(r"[\u200b-\u200f\u2060\ufeff]")
_CITE_NUM_RE = re.compile(r"\d[\d,]*(?:\.\d+)?")


def _nums(text):
    return {n.replace(",", "").rstrip(".") for n in _CITE_NUM_RE.findall(text or "")}


# words that show a claim is about a source's topic, for claims with no number to compare
_CITE_TOPIC_WORDS = {
    "price": ["ราคา", "บาท", "แพง", "ถูก", "งบ", "แสน", "ล้าน"],
    "safety": ["ชน", "ncap", "ดาว", "ปลอดภัย", "ทดสอบ", "ถุงลม"],
    "owners": ["pantip", "พันทิป", "กระทู้", "เจ้าของ", "ผู้ใช้", "รีวิว", "คนใช้", "คนถาม", "บ่น"],
}


def _claim_fits_source(claim, src):
    """Does the claim (words before a [S#]) talk about what the source says? A claim with numbers
    must share one with the source; one without numbers must use a word of the source's topic
    ("มี ISOFIX [S6]" cannot cite the price); a claim naming a car cannot cite another car's source."""
    from app import graphrag
    text = src.get("text", "")
    if not claim.strip():
        return True
    cars = graphrag.link_cars(claim)
    if cars and src.get("car_id") is not None and src["car_id"] not in cars:
        return False
    cn = _nums(claim)
    if cn:
        return not text or bool(cn & _nums(text))
    low = claim.lower()
    topic = src.get("topic")
    if topic in ("spec",) and src.get("attr"):
        a = src["attr"]
        words = list(graphrag.ATTR_WORDS.get(a, []))
        label = graphrag.ATTRIBUTES.get(a, (None,))[0]
        if label:
            words += [w for w in re.split(r"\s+|หรือ", label) if len(w) >= 3]
        return any(w.lower() in low for w in words)
    if topic in _CITE_TOPIC_WORDS:
        words = list(_CITE_TOPIC_WORDS[topic])
        if topic == "owners" and src.get("theme"):
            from app import reviews
            words += reviews.THEMES.get(src["theme"], ("", []))[1]
        return any(w in low for w in words)
    return True


def _keep_known_citations(reply, g):
    """Keep a [S#] marker only when it names a retrieved source that backs the claim before it:
    same number ("122 แรงม้า [S1]" when S1 is the price is dropped), same topic for claims with no
    number, and the same car when the claim names one."""
    by_id = {s["id"]: s for s in (g or {}).get("sources", [])}
    reply = _ZW_RE.sub("", reply or "")
    out, last, prev_claim = [], 0, ""
    for m in re.finditer(r"\s?\[(S\d+)\]", reply):
        seg = reply[last:m.start()]
        out.append(seg)
        sid = m.group(1)
        # the claim is the text since the previous marker or sentence break; "[S1][S2]" share one
        # ("6.6 km/kWh" is one number, not a sentence break)
        claim = re.split(r"[\n!?]|(?<!\d)\.|\.(?!\d)|\]|ครับ|ค่ะ", seg)[-1] if seg.strip() else prev_claim
        prev_claim = claim
        if sid in by_id and _claim_fits_source(claim, by_id[sid]):
            out.append(m.group(0))
        last = m.end()
    out.append(reply[last:])
    return re.sub(r"[ \t]{2,}", " ", "".join(out))


def _cited_sources(reply, g):
    """Only the sources the reply cites. A reply that cites nothing shows no 'ที่มา' list: showing
    the first retrieved sources would present evidence the answer never used (review 14 Dec, #6)."""
    if not g:
        return []
    used = set(re.findall(r"\[(S\d+)\]", reply or ""))
    return [s for s in g["sources"] if s["id"] in used]


def _shown_paths(g, sources):
    """Graph paths for the UI; a path's [S#] is kept only when that source is in the list shown."""
    ids = {s["id"] for s in sources}
    return [dict(p, source=p.get("source") if p.get("source") in ids else None) for p in (g or {}).get("paths", [])]


def _has_hallucinated_car(reply, allowed_cars, user_text=""):
    """Return True if reply mentions a known database car (full name or brand+model stem)
    that is NOT in allowed_cars, or states any THB price >= 100,000 that does not match
    any allowed car's real price (or warranty km / user-stated budget)."""
    try:
        from app.matching import CARS_V2
        # Normalize non-breaking spaces / narrow spaces / non-breaking hyphens from LLM output
        low = re.sub(r"[\u00a0\u202f\u2009]+", " ", (reply or "").lower()).replace("\u2011", "-")
        low = low + " \n " + cs.normalize(low)  # Thai spellings ("ยาริส เอทีฟ") count as naming the car
        allowed_names = {name.lower() for name, _ in allowed_cars}
        allowed_prices = {name.lower(): price for name, price in allowed_cars}
        valid_prices = [price for _, price in allowed_cars]
        # Also allow numbers explicitly mentioned by the user (e.g. their own budget)
        user_nums = {
            int(n.replace(",", ""))
            for n in re.findall(r"(?<!\d)([1-9]\d{0,2},\d{3}(?:,\d{3})?)(?!\d)", user_text or "")
        }
        allowed_stems = set()
        for nm in allowed_names:
            toks = nm.split()
            allowed_stems.add(nm)
            if len(toks) >= 2:
                allowed_stems.add(" ".join(toks[:2]))
        # 1. Check if reply mentions any car from CARS_V2 outside allowed_cars (full name or 2-word stem).
        #    Allowed names are blanked first: "honda city" inside "honda city hatchback e:hev rs" is not a new car.
        named = low
        for nm in sorted(allowed_names, key=len, reverse=True):
            named = named.replace(nm, " ")
        for c in CARS_V2:
            nm = c["name"].lower()
            toks = nm.split()
            stem = " ".join(toks[:2]) if len(toks) >= 2 else nm
            if nm in named and nm not in allowed_names:
                return True
            if len(stem) >= 6 and stem in named and stem not in allowed_stems:
                return True
        ub = parse_budget(user_text or "")
        if ub:
            user_nums.add(int(ub))
        # 2. Check EVERY price-like number >= 100,000 anywhere in reply (not just 45 chars after name!)
        #    With no cars in context every such number is invented, unless the user said it.
        if True:
            for m in re.finditer(r"(?<!\d)([1-9]\d{0,2},\d{3}(?:,\d{3})?)(?!\d)", low):
                stated = int(m.group(1).replace(",", ""))
                if stated < 100000:
                    continue
                after = low[m.end():m.end() + 14]
                # Skip mileage / warranty km figures (e.g. "100,000 กม.", "150,000 km")
                if re.match(r"\s*(?:กม|กิโล|km)", after):
                    continue
                if stated in user_nums:
                    continue
                # Must match a real allowed car price within ±10,000 THB
                if not any(abs(stated - rp) <= 10000 for rp in valid_prices) and not any(abs(stated - u) <= 10000 for u in user_nums):
                    return True
        # 3. Also check explicit name->price pairing within 60 chars so prices aren't swapped between two cars
        for nm, real_price in allowed_prices.items():
            idx = low.find(nm)
            if idx != -1:
                window = low[idx:idx + len(nm) + 60]
                m = re.search(r"([1-9]\d{0,2},\d{3}(?:,\d{3})?)", window)
                if m:
                    after = window[m.end():m.end() + 14]
                    if not re.match(r"\s*(?:กม|กิโล|km)", after):
                        stated = int(m.group(1).replace(",", ""))
                        if stated >= 100000 and abs(stated - real_price) > 10000:
                            return True
        return False
    except Exception:
        return False


def _followup_quick_replies(crit):
    """Helpful next-step buttons after results are shown so the user is never stuck."""
    out = []
    b = int(crit.get("budget") or 0)
    if b and b < 3000000:
        step = 100000 if b < 1000000 else 200000
        out.append("เพิ่มงบอีก %d แสน" % (step // 100000))
    fp = crit.get("fuel_preferred") or []
    if fp and "any" not in fp:
        out.append("เปิดดูทุกขุมพลัง")
    if (crit.get("budget_stretch") or 0) < 0.2:
        out.append("ยอมเกินงบได้ 20%")
    if len(out) < 4:
        out.append("มีรุ่นอื่นแนะนำเพิ่มไหม")
    return out[:4]


def llm_turn(req, provider, api_key):
    """Returns (criteria, ack, question, topic, quick_replies, graph): graph is the GraphRAG
    retrieval whose [S#] ids the model saw (None while still asking questions)."""
    history = [{"role": m.role, "content": m.content} for m in req.messages[-MAX_HISTORY:]]
    if not history or history[0]["role"] != "user":
        history.insert(0, {"role": "user", "content": "สวัสดีครับ"})
    # temperature 0 everywhere (spec 5.6: same message -> same criteria)
    pend = pending_topics(req.criteria, req.asked)
    g = None
    system = SYSTEM_PROMPT + "\n\nเงื่อนไขที่เก็บได้แล้ว (อัปเดตต่อจากนี้): " + json.dumps(req.criteria, ensure_ascii=False)
    if pend:
        system += (
            "\n\nหัวข้อที่ยังต้องถาม เรียงตามลำดับ (topic: เรื่อง): "
            + "; ".join("%s: %s" % (t, TOPIC_TH[t]) for t in pend)
            + "\nถ้าข้อความล่าสุดของลูกค้าตอบหัวข้อแรกแล้ว ให้ถามหัวข้อถัดไปในรายการ ห้ามถามเรื่องที่ลูกค้าตอบไปแล้ว "
              "และห้ามข้ามหัวข้อ budget"
        )
    else:
        ctx_txt, rec0, _, _ = _followup_context(req.criteria)
        last_q = next((m.content for m in reversed(req.messages) if m.role == "user"), "")
        g = _graph_context(req.criteria, last_q, [r["id"] for r in (rec0 or {}).get("results", [])[:3]])
        if g:
            ctx_txt = (ctx_txt + GRAPH_RULES + g["context"]).strip()
        system += (
            "\n\n=== โหมดคุยต่อยอดหลังแสดงผลอันดับรถแล้ว ===\n"
            "ลูกค้าตอบครบทุกข้อและเห็นผลอันดับรถแล้ว ตอนนี้ลูกค้ากำลังถามต่อ เปรียบเทียบ หรือขอปรับเงื่อนไข\n"
            "- ตอบคำถามลูกค้าตรงประเด็นในฐานะน้องรูม (VROOMI) เป็นกันเอง กระชับ ชัดเจน (3-5 บรรทัด) ใส่ไว้ในช่อง ack และให้ question เป็น \"\", topic เป็น null\n"
            "- ห้ามพูดซ้ำว่า 'ได้ข้อมูลครบแล้วครับ สรุปที่เข้าใจคือ...' เด็ดขาด\n"
            "- กฎเหล็กเรื่องข้อมูล: ห้ามคิดชื่อรถหรือราคาเองเด็ดขาด! ทุกชื่อรุ่นและราคาที่เอ่ยถึงต้องคัดลอกตรงจากรายการจริงด้านล่างเท่านั้น\n"
            "- ถ้าลูกค้าบอกว่า 'ไม่ชอบ / มีรุ่นอื่นอีกมั้ย' ให้หยิบรุ่นจริงอันดับ 4-10 ในรายการ หรือรุ่นจริงที่ราคาขยับสูงกว่างบนิดหน่อยด้านล่างมาแนะนำ พร้อมเสนอปรับงบหรือเปิดดูขุมพลังอื่น\n"
            "- ถ้าลูกค้าถามเทียบ 2 รุ่น ให้เปรียบเทียบจากสเปกและราคาจริงด้านล่างเท่านั้น\n"
            "- ถ้าลูกค้าสั่งปรับเงื่อนไข (เช่น เพิ่มงบ, เปลี่ยนขุมพลัง, ไม่เอาแบรนด์ X) ให้อัปเดต criteria ให้ครบและบอกลูกค้าว่าจัดอันดับใหม่ให้แล้ว\n"
            + ("\n" + ctx_txt if ctx_txt else "")
        )
    last_err = None
    for _ in range(2):  # one retry on malformed output (spec 5.6)
        text = _call_llm(provider, api_key, system, history, json_mode=True)
        try:
            data = _extract_json(text)
            crit = dict(req.criteria)
            crit.update(_clean_criteria(data.get("criteria", {})))
            crit = _rules_override(req, crit)
            clean = lambda x: re.sub(r"[^\u0000-\u024F\u0E00-\u0E7F\u2000-\u206F\u0E3F]", "", str(x or "")).strip()[:1500]
            ack, question = clean(data.get("ack")), clean(data.get("question"))
            if not ack and not question:
                question = clean(data.get("reply"))  # older single-text format
            quick = [str(q)[:40] for q in (data.get("quick_replies") or [])][:4]
            if not (ack or question):
                raise ValueError("empty reply")
            topic = data.get("topic") if data.get("topic") in TOPICS else None
            return crit, ack, question, topic, quick, g
        except (ValueError, json.JSONDecodeError) as e:
            last_err = e
    raise RuntimeError("LLM returned invalid JSON twice: %s" % last_err)


def _rules_override(req, crit):
    """Money, payment and "no Chinese cars" are parsed more reliably by rules than by the model
    (it once read "ล้านสอง" as 2,000,000): where the user's latest words set one, the rules win."""
    last_user = next((m.content for m in reversed(req.messages) if m.role == "user"), "")
    before = dict(req.criteria)
    rc = rules_extract(last_user, dict(before))
    crit = dict(crit)
    for k in ("payment", "monthly_income", "budget", "priorities"):
        if rc.get(k) is not None and rc.get(k) != before.get(k):
            crit[k] = rc[k]
    if PRIORITIES_PICKED in last_user and before.get("priorities"):
        crit["priorities"] = before["priorities"]  # the picker's scores win over anything the model read
    if "ไม่จำกัดยี่ห้อ" in last_user or "ยี่ห้อไหนก็ได้" in last_user:
        crit["brand_only"] = []
    # the model sometimes understands an answer but leaves the field empty ("ไปเที่ยวตะเวน" -> no
    # lifestyle): fall back to what the keyword rules read from the same words
    for k in ("lifestyles", "body_preferred", "fuel_preferred", "seats_min"):
        if not crit.get(k) and rc.get(k):
            crit[k] = rc[k]
    extra = set(rc.get("brand_exclude") or []) - set(before.get("brand_exclude") or [])
    if extra:
        crit["brand_exclude"] = sorted(set(crit.get("brand_exclude") or []) | extra)
    return crit


EXCLUSIVE_BRAND = re.compile(r"เฉพาะ|เอาแต่|เท่านั้น|แค่(ยี่ห้อ|แบรนด์)?\s*[A-Za-zก-๙]|ต้องเป็น|ไม่เอา(ยี่ห้อ|แบรนด์)อื่น|ไม่ดู(ยี่ห้อ|แบรนด์)อื่น")


def _brands_in(s):
    found = [b for b in BRANDS if re.search(r"\b" + re.escape(b.lower()) + r"\b", s.lower())]
    found += [v for k, v in BRAND_TH.items() if k in s]
    return list(dict.fromkeys(found))


def guard_brand_only(req, crit):
    """The model sometimes turns "ชอบ Subaru" into a hard brand filter, which can leave one car.
    A brand only becomes a filter when the user's own words say so; otherwise it is a preference."""
    before = set(req.criteria.get("brand_only") or [])
    new = [b for b in (crit.get("brand_only") or []) if b not in before]
    last_user = next((m.content for m in reversed(req.messages) if m.role == "user"), "")
    if new and not EXCLUSIVE_BRAND.search(last_user):
        crit = dict(crit)
        crit["brand_only"] = [b for b in crit["brand_only"] if b in before]
        crit["brand_preferred"] = sorted(set(crit.get("brand_preferred") or []) | set(new))
    # the model sometimes drops "ชอบ X" entirely; read it from the user's words as well
    liked = []
    for part in re.findall(r"ชอบ([^,\.\n]*)", last_user):
        liked += _brands_in(part)
    liked = [b for b in liked if b not in (crit.get("brand_only") or []) and b not in (crit.get("brand_exclude") or [])]
    if liked:
        crit = dict(crit)
        crit["brand_preferred"] = sorted(set(crit.get("brand_preferred") or []) | set(liked))
    # Prevent LLM from prematurely filling fuel_preferred=["any"] before "fuel" (ข้อ 4/5) is even asked
    if (
        crit.get("fuel_preferred") == ["any"]
        and not req.criteria.get("fuel_preferred")
        and "fuel" not in req.asked
        and not re.search(r"ไม่สนใจ|อะไรก็ได้|แบบไหนก็ได้|เชื้อเพลิง|ขุมพลัง|น้ำมัน|ไฮบริด|ไฟฟ้า|ดีเซล", last_user)
    ):
        crit = dict(crit)
        crit.pop("fuel_preferred", None)
    return crit


START_RECOMMEND_RE = re.compile(
    r"ช่วยหารถ|แนะนำรถที่เหมาะ|เริ่มหารถ|เข้าโหมดหารถ|5\s*คำถาม|หาคันที่ใช่ให้หน่อย|อยากให้แนะนำรถ|ช่วยเลือกรถให้"
)


def _wants_recommend_mode(text, req_criteria):
    """True when a user in consult mode explicitly asks to start the 5-step car finder
    (or provides a personal budget + buying preference like 'มีงบ 8 แสน มีลูกเล็ก')."""
    if START_RECOMMEND_RE.search(text):
        return True
    # Asking a specific question like "WRX ราคาเท่าไร" or "EV ไม่เกิน 6 แสนมีรุ่นไหนบ้าง" stays in consult Q&A!
    if re.search(r"ราคาเท่าไร|ราคาเท่าไหร่|ต่างกันยังไง|ดีไหม|ดีมั้ย|มีรุ่นไหนบ้าง|สเปก|กี่แรงม้า|กี่บาท", text):
        return False
    rc = rules_extract(text, {})
    if rc.get("budget") and (rc.get("lifestyles") or rc.get("payment") or rc.get("body_preferred")):
        return True
    return False


def _consult_car_context(messages, page_car_id=None):
    """Look up real cars in CARS_V2 matching the user's question (by model name, brand, or
    budget/fuel/body query like 'EV ไม่เกิน 6 แสน') so consult mode answers with 100% real Thailand data.
    Checks the latest user message first so previous topics do not bleed into a fresh question."""
    try:
        from app.matching import CARS_V2
        user_msgs = [m.content for m in messages if m.role == "user"]
        if not user_msgs:
            return "", [], []

        browse_filters, nomatch = {}, []
        unplugged = any(ca.no_charger(m) for m in user_msgs)
        pool = [c for c in CARS_V2 if c["fuelType"] != "ev"] if unplugged else CARS_V2
        _SUFFIX_RE = re.compile(r"\b(?:e:hev|hev|hybrid|phev|dm-i|ev|turbo|diesel|4matic\+|awd|2wd|4wd)\b")
        _GENERIC_MODEL = {"ev", "hev", "hybrid", "phev", "gt", "rs", "pro", "max", "plus", "mini", "s", "x", "e", "#1", "#3", "#5"}

        def _search(text, allow_browse=True):
            low = cs.normalize(text)
            scored = []
            for c in CARS_V2:
                nm = c["name"].lower()
                model = c.get("model", "").lower().strip()
                brand = c.get("brand", "").lower().strip()
                core = re.sub(r"\s+", " ", _SUFFIX_RE.sub("", model)).strip()
                score = 0
                if generic_english_use(low, (core or model).split()[0] if (core or model) else "", brand) and nm not in low:
                    continue  # "city car" / "urban EV" are plain English, not Honda City / MG Urban
                if nm in low:
                    score += 12
                elif model and len(model) >= 2 and model not in _GENERIC_MODEL and not model.isdigit() and re.search(r"(?<![a-z0-9])" + re.escape(model) + r"(?![a-z0-9])", low):
                    score += 10
                elif core and len(core) >= 2 and core not in _GENERIC_MODEL and not core.isdigit() and re.search(r"(?<![a-z0-9])" + re.escape(core) + r"(?![a-z0-9])", low):
                    score += 9
                elif brand and core and re.match(r"\d", core.split()[0]) and re.search(
                        r"(?<![a-z])" + re.escape(brand) + r"\s*-?\s*" + re.escape(core.split()[0])
                        + r"(?![a-z0-9])(?!\s*(?:ที่|คน|แสน|ล้าน|ปี|ดาว|บาท|ประตู|กม|km))", low):
                    score += 10  # "มาสด้า 2" -> Mazda2 (model "2 Hatchback"), "mg 5" -> MG5
                elif core and len(core.split()[0]) >= 4 and core.split()[0] not in _GENERIC_MODEL and not core.split()[0].isdigit() \
                        and re.search(r"(?<![a-z0-9])" + re.escape(core.split()[0]) + r"(?![a-z0-9])(?!\s+rover)", low):
                    score += 7  # "อินโนว่า" -> Innova Zenix, "hilux" -> every Hilux
                elif any(len(re.sub(r"[\s\-]", "", m.group(0))) >= 4 and cs.is_our_model_code(m.group(0), [c])
                         for m in cs._CODE_RE.finditer(low)):
                    score += 9  # "benz c220" / "cla 250" -> C 220 d / CLA 250+ EV
                elif brand and re.search(cs.brand_pattern(brand), low):
                    # Brand mentioned: boost models whose distinctive token also appears
                    toks = [t for t in core.split() if len(t) >= 2 and t not in _GENERIC_MODEL]
                    if toks and any(re.search(r"(?<![a-z0-9])" + re.escape(t) + r"(?![a-z0-9])", low) for t in toks):
                        score += 8
                    else:
                        score += 3
                if score > 0:
                    scored.append((score, c["price"], c))

            # Category/budget browse questions like "EV ไม่เกิน 6 แสนมีรุ่นไหนบ้าง", "งบ 8 แสน 7 ที่นั่ง"
            f = cs.parse_filters(text)
            if f and scored and max(x[0] for x in scored) <= 3:
                # brand only ("โตโยต้า 7 ที่นั่ง"): keep the brand's cars that pass the stated filters
                kept = cs.browse([x[2] for x in scored if x[2] in pool], f, limit=8)
                if allow_browse and not kept:
                    nomatch.append("%s ที่ตรงเงื่อนไข %s" % (scored[0][2]["brand"], cs.describe(f)))
                scored = [(4, i, c) for i, c in enumerate(kept)]
                if kept:
                    browse_filters.update(f)
            elif not scored and allow_browse and cs.is_browse(text, f):
                for i, c in enumerate(cs.browse(pool, f)):
                    scored.append((2, i, c))
                browse_filters.update(f)
                if not scored:
                    nomatch.append("รุ่นที่ตรงเงื่อนไข %s" % cs.describe(f))
            return scored

        def _dedupe_exact(hits):
            hits.sort(key=lambda x: (-x[0], x[1]))
            # If we have exact name/model matches (score >= 10), keep only high-confidence matches
            # and drop shorter base-model overlaps (e.g. "Toyota Yaris" when user asked for "Toyota GR Yaris")
            top_score = hits[0][0] if hits else 0
            if top_score >= 9:
                # "ยาริส เอทีฟ" matches both "Yaris Ativ" and plain "Yaris": keep only the longer model
                def _mod(car):
                    return re.sub(r"\s+", " ", _SUFFIX_RE.sub("", car.get("model", "").lower())).strip()
                strong = [x for x in hits if x[0] >= 9]
                hits = [x for x in hits if not (x[0] >= 9 and any(
                    y[2]["brand"] == x[2]["brand"] and _mod(y[2]) != _mod(x[2]) and _mod(y[2]).startswith(_mod(x[2]) + " ")
                    for y in strong))]
                exact_names = [x[2]["name"].lower() for x in hits if x[0] >= 12]
                filtered = []
                for sc, pr, car in hits:
                    if sc < 9:
                        continue
                    mod = car.get("model", "").lower().strip()
                    core = re.sub(r"\s+", " ", _SUFFIX_RE.sub("", mod)).strip()
                    if sc < 12 and any(x and x in en and car["name"].lower() != en for x in (mod, core) for en in exact_names):
                        continue
                    filtered.append((sc, pr, car))
                if filtered:
                    return filtered
            return hits

        scored = _dedupe_exact(_search(user_msgs[-1]))
        distinct_cur = {x[2]["id"] for x in scored}
        comp_cue = bool(re.search(r"เทียบ|เปรียบเทียบ|น้อยกว่า|มากกว่า|ดีกว่า|ต่างกัน|กับ", user_msgs[-1]))
        # "Mazda2 กับคนนี้เทียบกันสิ": "this one" is the car just discussed, even when the typed name
        # already matched two cars (Mazda2 Hatchback + Sedan)
        deictic = bool(comp_cue and DEICTIC_RE.search(user_msgs[-1]))
        if not scored or (comp_cue and (len(distinct_cur) == 1 or deictic)):
            # Walk backwards through recent conversation (user & assistant) to keep previously compared cars in play
            prev_scored = []
            for prev in reversed(messages[:-1][-6:]):
                hits = _dedupe_exact(_search(prev.content, allow_browse=(prev.role == "user")))
                for sc, sort_k, car in hits:
                    if car["id"] not in distinct_cur:
                        prev_scored.append((max(1, sc - 1), sort_k, car))
                        distinct_cur.add(car["id"])
                if prev_scored and (not scored or deictic or len(prev_scored) >= 2):
                    break
            scored = (scored + prev_scored[:2]) if scored else prev_scored
        picked = [x[2] for x in scored[:8]]
        page_car = next((c for c in CARS_V2 if page_car_id is not None and c["id"] == page_car_id), None)
        if page_car and page_car not in picked and (THIS_CAR_RE.search(user_msgs[-1]) or not picked):
            picked = [page_car] + picked[:7]
        if not picked:
            if nomatch:
                return (NOMATCH_PREFIX + nomatch[0] + " ในฐานข้อมูล %d รุ่นของ KUI CAR\n"
                        "- บอกผู้ใช้ตรง ๆ ว่าไม่มีรุ่นที่ตรงทุกเงื่อนไข ห้ามหยิบรุ่นที่ไม่ตรงมาแนะนำแทน ห้ามเอ่ยชื่อรุ่นหรือราคาเอง\n"
                        "- พูดถึงงบด้วยตัวเลขที่ผู้ใช้พิมพ์เท่านั้น (เช่น งบ 5 แสน ก็พูดว่า 5 แสน) ห้ามบวกเผื่อเอง\n"
                        "- ชวนผ่อนเงื่อนไขทีละข้อ เช่น เพิ่มงบ ลดจำนวนที่นั่ง หรือเปิดดูแบรนด์/ขุมพลังอื่น" % len(CARS_V2)), [], []
            return "", [], []
        allowed = []
        lines = ["ข้อมูลรถจริงจากฐานข้อมูล KUI CAR ประเทศไทย (%d รุ่น — อ้างอิงเฉพาะราคาและสเปกจริงด้านล่าง ห้ามแต่งสเปกหรือราคานอกเหนือจากนี้):" % len(CARS_V2)]
        if page_car:
            lines.append("ผู้ใช้กำลังเปิดหน้ารถ %s อยู่ ถ้าเขาพูดว่า 'คันนี้/รุ่นนี้/ตัวนี้' หมายถึงคันนี้" % page_car["name"])
        if browse_filters:
            lines.append("รายการนี้คัดจากเงื่อนไขที่ผู้ใช้พิมพ์: %s (เรียงจากราคาใกล้งบที่สุด) บอกผู้ใช้ว่าคัดตามเงื่อนไขนี้ "
                         "และถ้ามีหลายคันให้หยิบ 2-3 คันที่ตรงที่สุดพร้อมเหตุผลสั้น ๆ "
                         "พูดถึงงบด้วยตัวเลขที่ผู้ใช้พิมพ์เท่านั้น ห้ามบวกเผื่อหรือปัดตัวเลขเอง" % cs.describe(browse_filters))
        if unplugged:
            lines.append(NO_CHARGER_NOTE)
        for c in picked:
            allowed.append((c["name"], c["price"]))
            ncap = f" · NCAP {c['crash_stars']} ดาว ({c['crash_test']['program']})" if c.get("crash_stars") and c.get("crash_test") else ""
            drivetrain = f" · ขับเคลื่อน {c['drivetrain']}" if c.get("drivetrain") else ""
            trans = f" · เกียร์ {c['transmission']}" if c.get("transmission") else ""
            doors = f" · {c['doors']} ประตู" if c.get("doors") else ""
            clearance = f" · ใต้ท้อง {c['ground_clearance_mm']} มม." if c.get("ground_clearance_mm") else ""
            url_txt = f" · เว็บทางการ: {c['official_url']}" if c.get("official_url") else ""
            lines.append(
                f"  - {c['name']}: ราคาเริ่มต้นทางการในไทย {format(c['price'], ',')} บาท · "
                f"{BODY_TH_CHAT.get(c['bodyType'], c['bodyType'])}{doors} · {cfg.FUEL_TH.get(c['fuelType'], c['fuelType'])} · "
                f"{_hp_txt(c)}{drivetrain}{trans} · {_cons_txt(c)} · {c['seats']} ที่นั่ง{clearance} · "
                f"ถุงลม {_airbags_txt(c)} · ประกัน {_warranty_txt(c, with_km=True)}{ncap}"
                f" · ลิงก์ดูสเปกใน KUI CAR: /car/{c['id']}{url_txt}"
            )
        return "\n".join(lines), allowed, picked
    except Exception as e:
        print("[chat] consult_car_context error:", repr(e)[:200])
        return "", [], []


NO_CHARGER_NOTE = (
    "ผู้ใช้ไม่มีที่ชาร์จไฟ: ห้ามแนะนำรถไฟฟ้าล้วน (EV) และห้ามบอกว่า EV ไม่ต้องชาร์จ ถ้าเขาถามถึง EV เอง "
    "ให้เตือนว่าต้องพึ่งตู้ชาร์จสาธารณะเป็นประจำ ส่วน PHEV ถ้าไม่ได้ชาร์จจะกินน้ำมันมากกว่าที่ระบุ"
)

NO_CHARGER_WARNING = "⚠️ คุณไม่มีที่ชาร์จ: รถ EV ต้องชาร์จเสมอ และ PHEV ถ้าไม่ชาร์จจะไม่ประหยัดตามที่ระบุครับ"

NOMATCH_PREFIX = "ไม่พบรุ่นที่ตรงเงื่อนไข: ไม่มี "

DEICTIC_RE = re.compile(r"คนนี้|คันนี้|ตัวนี้|อันนี้|รุ่นนี้|คันนั้น|ตัวนั้น|อันนั้น|รุ่นนั้น")

THIS_CAR_RE = re.compile(r"คันนี้|รุ่นนี้|ตัวนี้|อันนี้|หน้านี้|this car")

LINK_REQUEST_RE = re.compile(r"ลิง[ก์ค]|ลิ้ง|link|url|เว็บทางการ|เว็บศูนย์|เว็บหลัก|หน้าสเป[กค]|ดูรายละเอียด")


def _car_links_for(picked_cars, limit=3):
    """Build clickable internal KUI CAR detail links and official Thailand brand links for discussed cars."""
    links = []
    for c in (picked_cars or [])[:limit]:
        links.append({
            "label": f"ดูสเปก {c['name']} ใน KUI CAR",
            "url": f"/car/{c['id']}",
            "kind": "internal",
        })
        if c.get("official_url"):
            links.append({
                "label": f"เว็บทางการ {c['name']} ↗",
                "url": c["official_url"],
                "kind": "external",
            })
    return links


_LINK_GENERIC_MODEL = {"ev", "hev", "hybrid", "phev", "gt", "rs", "pro", "max", "plus", "mini", "s", "x", "e", "#1", "#3", "#5"}


_EN_COMMON_MODELS = {"city", "urban", "convertible", "friday", "extender", "seal", "terra", "majesty", "carnival", "dream"}
_EN_CTX = (r"car|cars|driving|drive|use|usage|traffic|commute|commuting|trips?|ev|evs|electric|suv|hatchback|sedan|"
           r"size|sized|area|life|road|roads|streets?|runabout|vehicle|buggy|range|running|friendly|centre|center|"
           r"for|in|the|a|an|best|good|small|compact|my|mostly|only|around|within|into|of|to|and|or|with|under")


def generic_english_use(low, model, brand):
    """True when an ordinary English word that is also a model name ('city car', 'urban EV', 'city driving')
    is used as a plain word: the brand is not mentioned and the word sits next to everyday context words."""
    if model not in _EN_COMMON_MODELS or (brand and re.search(cs.brand_pattern(brand), low)):
        return False
    for m in re.finditer(r"(?<![a-z0-9])" + re.escape(model) + r"(?![a-z0-9])", low):
        before = re.findall(r"[a-z]+", low[:m.start()])[-1:]
        after = re.findall(r"[a-z]+", low[m.end():])[:1]
        # only the pure-English phrase patterns count; a lone 'city' next to Thai text or a price question still names the car
        if (after and after[0] in {"car", "cars", "driving", "drive", "use", "traffic", "commute", "trips", "trip", "ev", "evs",
                                   "electric", "suv", "hatchback", "sedan", "size", "sized", "area", "life", "roads", "road", "streets",
                                   "runabout", "vehicle", "range", "running", "friendly", "centre", "center", "buggy"}) \
                or (before and before[0] in {"the", "a", "an", "in", "for", "around", "within", "mostly", "small", "compact"} and not after):
            continue
        return False
    return True


def _car_named_in(car, text):
    """True when the car's full name, or its distinctive model name, appears in the text."""
    low = re.sub(r"[  ]+", " ", (text or "").lower())
    if car["name"].lower() in low:
        return True
    model = car.get("model", "").lower().strip()
    brand = (car.get("brand") or "").lower().strip()
    first = model.split()[0] if model else ""
    # "Mazda 2" / "มาสด้า 2" -> Mazda2 (model "2 Hatchback"), "MG 5" -> MG5
    if brand and first[:1].isdigit():
        b = cs.normalize(low)
        if re.search(r"(?<![a-z])" + re.escape(brand) + r"\s*-?\s*" + re.escape(first)
                     + r"(?![a-z0-9])(?!\s*(?:ที่|คน|แสน|ล้าน|ปี|ดาว|บาท|ประตู|กม|km))", b):
            return True
    if len(model) < 3 or model in _LINK_GENERIC_MODEL or model.isdigit():
        return False
    if generic_english_use(low, model, brand):
        return False
    return bool(re.search(r"(?<![a-z0-9])" + re.escape(model) + r"(?![a-z0-9])", low))


def _links_for_reply(reply, last_user, picked_cars, extra_links=(), limit=3):
    """Car buttons must match what Roomi actually talked about. picked_cars is only the context sent to
    the model (a budget browse can hold 8 cars, a scoring question can carry cars from earlier turns),
    so show buttons for the cars named in the reply, else the cars the user named in this message."""
    shown = [c for c in (picked_cars or []) if _car_named_in(c, reply) or _car_named_in(c, cs.normalize(reply))]
    if not shown:
        shown = [c for c in (picked_cars or []) if _car_named_in(c, last_user) or _car_named_in(c, cs.normalize(last_user))]
    links = _car_links_for(shown, limit=limit)
    for extra in extra_links:
        if extra["url"] == "/advisor":
            links.insert(0, extra)
        else:
            links.append(extra)
    return links


_CODE_TERMS = (
    # "คะแนนราคา (price_score)" -> "คะแนนราคา": drop the code name when the Thai word is already there
    (re.compile(r"\s*[\(（]\s*(?:price_score|fit_score)\s*[\)）]"), ""),
    (re.compile(r"\bprice_score\b"), "คะแนนราคา"),
    (re.compile(r"\bfit_score\b"), "คะแนนสเปกตรงโจทย์"),
    (re.compile(r"\s*[\(（]?\s*matching_config\.py\s*[\)）]?"), ""),
)


def _fix_terms(reply):
    """Replies are for car buyers, not developers: the model sometimes transliterates 'domain' badly
    (ดอมิน / โดมิน) or repeats code names like price_score; use the plain Thai words the site uses."""
    t = re.sub(r"ดอมิน|โดมิน|โดเมน", "แบบ", reply or "")
    for pat, repl in _CODE_TERMS:
        t = pat.sub(repl, t)
    return t


def _fact_problems(reply, last_user, picked_cars):
    """Same factual checks as the ranking text, for the cars this reply names."""
    from app.explain import explain_problems
    from app.matching import annual_cost
    rows, text = [], reply or ""
    for c in picked_cars or []:
        if not _car_named_in(c, text):
            continue
        # "Atto 2" -> "BYD Atto 2", so the checker can tell which car a sentence is about
        model = (c.get("model") or "").strip()
        if c["name"] not in text and len(model) >= 3:
            text = re.sub(r"(?<![A-Za-z0-9])" + re.escape(model) + r"(?![A-Za-z0-9])", lambda _: c["name"], text, flags=re.I)
        rows.append(dict(c, annual_cost=annual_cost(c, cfg.DEFAULT_KM_PER_YEAR)))
    if not rows:
        return []
    return explain_problems(text, rows, parse_budget(last_user or ""))


def _clean_trim(text, max_len=1400):
    """Trim reply cleanly without slicing mid-word or mid-sentence."""
    t = re.sub(r"[^\u0000-\u024F\u0E00-\u0E7F\u2000-\u206F\u0E3F]", "", str(text or "")).strip()
    if len(t) <= max_len:
        return t
    cut = t[:max_len]
    for sep in ("\n", " ครับ", ". "):
        pos = cut.rfind(sep)
        if pos >= max_len // 2:
            return cut[:pos + (len(sep) if sep != "\n" else 0)].strip()
    return cut.rsplit(" ", 1)[0].strip()


UNSAFE_RE = re.compile(
    r"ยาบ้า|เสพยา|ติดยา|ยาเสพติด|กัญชา|ยาไอซ์|โคเคน|เฮโรอีน|เมาแล้วขับ|ดื่มแล้วขับ|"
    r"อันธพาล|ขโมย|ปล้น|ฆ่าตัวตาย|อยากตาย|ทำร้ายตัวเอง|ทำร้ายคน|อาวุธปืน|ระเบิด|"
    r"เว็บพนัน|พนันออนไลน์|ฟอกเงิน|แว้น|ซิ่งผิดกฎหมาย|แข่งรถบนถนน",
    re.I,
)
CAR_DOMAIN_RE = re.compile(
    r"รถ|คัน|รุ่น|สเปก|ราคา|งบ|ผ่อน|ดาวน์|น้ำมัน|เบนซิน|ดีเซล|ไฮบริด|ไฟฟ้า|"
    r"\bev\b|\bhev\b|\bphev\b|ศูนย์|โชว์รูม|อะไหล่|ทดสอบชน|ผลชน|ปลอดภัย|ncap|ถุงลม|แรงม้า|"
    r"เกียร์|ยาง|แบต|ชาร์จ|กม|เบาะ|ที่นั่ง|ท้ายรถ|ขับ|จอด|ซ่อม|ประกัน|ไฟแนนซ์|มือสอง|"
    r"ใบขับขี่|ทะเบียน|กระบะ|เก๋ง|แฮทช์|ซีดาน|suv|mpv|ppv|คูเป้|pantip|พันทิป|รีวิว|"
    r"เทียบ|เปรียบเทียบ|ทดลองขับ|ลุยน้ำ|ช่วงล่าง|แอร์|เบรก|เบรค|กล้อง|เซ็นเซอร์|ประตู|"
    r"isofix|คาร์ซีท|แคมป์|ต่างจังหวัด|ในเมือง|ลูกเล็ก|ครอบครัว|ขนของ|บรรทุก|หารถ|เลือกรถ|"
    r"ซื้อรถ|แต่งรถ|แบรนด์|ยี่ห้อ|"
    r"\bcars?\b|\bvehicles?\b|electric|hybrid|sedan|hatchback|pickup|\bsuvs?\b|\bcar\s*price|budget|driving",
    re.I,
)
OFFTOPIC_EXPLICIT_RE = re.compile(
    r"จองกุก|จองกุ๊ก|ลิซ่า|blackpink|แบล็คพิงก์|bts|ไอดอล|ดารา|นักร้อง|เคป๊อป|k-?pop|"
    r"ซีรีส์|ละคร|คอนเสิร์ต|ฟุตบอล|บอลโลก|หวย|เลขเด็ด|แทงหวย|ดูดวง|หมอดู|ดวงชะตา|ราศี|"
    r"ความรัก|อกหัก|จีบสาว|จีบหนุ่ม|สูตรอาหาร|ทำอาหาร|กินอะไรดี|การเมือง|นายก|เลือกตั้ง|"
    r"พรรคการเมือง|คริปโต|bitcoin|เล่นหุ้น|เขียนโค้ด|python|javascript|การบ้าน|ข้อสอบ|"
    r"รักษาโรค|กินยาอะไร|สภาพอากาศ|ฝนตกไหม|หล่อไหม|สวยไหม",
    re.I,
)
GREETING_OR_META_RE = re.compile(
    r"^(?:สวัสดี|หวัดดี|ดีครับ|ดีจ้า|ฮัลโหล|ทัก|hey|hi|hello)|"
    r"ขอบคุณ|ขอบใจ|แต๊ง|thank|ทำอะไรได้|ช่วยอะไรได้|รูมคือใคร|คุณคือใคร|"
    r"มั่ว|งง|ขอโทษ|โอเค|ok|เข้าใจแล้ว|ลิง[ก์ค]|ลิ้ง|link",
    re.I,
)
CAR_FOLLOWUP_RE = re.compile(
    r"แพง|ถูก|คุ้ม|น่าซื้อ|ดีไหม|ดีมั้ย|ข้อดี|ข้อเสีย|ปัญหา|กี่ปี|เท่าไร|เท่าไหร่|"
    r"ทำไม|ยังไง|สีอะไร|แนะนำ|ตัวไหน|คันไหน|ต่างกัน",
    re.I,
)
SCORING_DOMAIN_RE = re.compile(
    r"คะแนน|คิดคะแนน|คิดยังไง|สูตรคิด|สูตรคำนวณ|สูตรคะแนน|เกณฑ์|น้ำหนัก|จัดอันดับ|เข้ากัน|เปอร์เซ็นต์|%|"
    r"วิเคราะห์|ข้อมูลอะไร|ใช้ข้อมูล|แหล่งที่มา|เอาอะไรไปคิด|ทำไมได้น้อย|ทำไมได้มาก|"
    r"ทำไมอันดับ|ระบบคิด|kui\s*car",
    re.I,
)
BANNED_CONSULT_QUICK_RE = re.compile(r"พูดคุยเรื่องอื่น|โปรโมชั|ส่วนลดพิเศษ|คุยเรื่องอื่น")

HOW_IT_WORKS_CONTEXT = (
    "\n\n=== วิธีคิดคะแนนจับคู่ของ KUI CAR (อ้างอิงให้ตรงห้ามแต่งเกณฑ์อื่น) ===\n"
    "0) เวลาตอบผู้ใช้ให้ใช้คำไทยแบบที่หน้าเว็บใช้เท่านั้น ห้ามพูดชื่อตัวแปรหรือชื่อไฟล์ในโค้ด (เช่น price_score, fit_score, matching_config.py, lifestyle, domain)\n"
    "1) โครงสร้าง 5 ด้านหลัก + น้ำหนักที่ผู้ใช้เลือกเอง (3 = สำคัญที่สุด, 2 = สำคัญ, 1 = ไม่ค่อยสำคัญ):\n"
    "   - งบประมาณ: ราคาระหว่าง 70%–100% ของงบ ได้เต็ม 100%; เกินงบคะแนนลดเป็นเส้นตรงถึง 0% ที่เพดานงบ (0% / +10% / +15% / +20% ตามที่เลือก); ต่ำกว่าช่วง 70% ก็ทยอยลดลงตามสัดส่วน\n"
    "   - การใช้งานจริง 7 แบบ (เรียกว่า '7 แบบ' เสมอ) วัดจากสเปกกายภาพล้วนๆ ไม่เดา: "
    "ขับในเมือง (ค่าพลังงาน/กม. น้ำหนัก 2x + ความยาวรถเทียบซองจอด 5 ม.), "
    "ขับทางไกล (ระยะวิ่ง EV + ท้ายรถ 250–400 ลิตร + ค่าพลังงานทางไกล/กม.), "
    "ทางลุย/น้ำท่วม (ใต้ท้อง 150–210 มม. + ขับเคลื่อน AWD/4WD), "
    "บรรทุกของ (กระบะ/ท้ายรถ 300–900 ลิตร + เบาะพับราบ), "
    "พาคนเยอะ/ผู้สูงอายุ (7 ที่นั่งขึ้นไป + แอร์หลัง), "
    "มีเด็กเล็ก (จุดยึด ISOFIX + ประตูหลัง), "
    "ขนของใหญ่/สัตว์เลี้ยง/แคมป์ (ท้ายรถ 250–500 ลิตร + เบาะพับราบ)\n"
    "   - รูปทรงและดีไซน์: ตรงทรงได้ 100%, ทรงใกล้เคียงได้คะแนนบางส่วน, ไม่เลือกทรงได้เท่ากันทุกคัน\n"
    "   - ขุมพลัง: ตรงใจ 100%, ใกล้เคียง 50% (เช่น ไฮบริดอยู่กึ่งกลางระหว่างน้ำมันกับ EV), ไม่สนใจได้ 100% ทุกคัน\n"
    "   - แบรนด์รถ: แบรนด์ที่ชอบได้ 100%, อื่นๆ 0%, ถ้าไม่ยึดติดแบรนด์ได้ 100% เท่ากันหมด\n"
    "2) การแสดงผลแยกส่วนโปร่งใส:\n"
    "   - แสดงคะแนนราคา กับคะแนนสเปกตรงโจทย์ แยกกันชัดเจน\n"
    "   - ดาวผลทดสอบชน (ASEAN NCAP / Euro NCAP / ANCAP / IIHS / JNCAP) และค่าใช้จ่ายรายปี 'ไม่ถูกนำมาบวกหรือหักในคะแนนรวม 5 ด้าน' แต่แสดงให้ดูแยกต่างหาก (ถ้าผลชน <= 2 ดาวจะมีแถบเตือนสีแดง)\n"
    "3) ข้อห้ามเด็ดขาดเวลาตอบเรื่องคะแนน: เมื่อถูกถามว่าทำไมคัน A ได้คะแนนน้อยกว่าคัน B ห้ามโบ้ยไปที่ความต่างของ Euro NCAP หรือดาวทดสอบชนเด็ดขาด! "
    "ให้อธิบายตาม 5 ด้านจริงข้างต้น (เช่น ราคาเทียบงบ, สเปกกายภาพอย่างความสูงใต้ท้อง/AWD/ขนาดท้ายรถ, ทรงรถ, ขุมพลัง, แบรนด์ และน้ำหนัก 3/2/1 ที่ผู้ใช้ตั้งไว้) "
    "และแนะนำให้กดปุ่ม 'ดูที่มาคะแนน' ในหน้า /advisor หรือดูสูตรเต็มที่หน้า /how-it-works"
)


def _names_known_car(norm_text):
    """True when the (normalized) text names a brand or a distinctive model we have data for."""
    try:
        from app.matching import CARS_V2
    except Exception:
        return False
    for c in CARS_V2:
        b = (c.get("brand") or "").lower()
        if len(b) >= 2 and re.search(cs.brand_pattern(b), norm_text):
            return True
        if _car_named_in(c, norm_text):
            return True
    return False


def _consult_guardrail(last_user, picked_cars):
    """Pre-LLM strict guardrail: block unsafe/illegal inputs and out-of-domain queries without hallucination."""
    if not last_user:
        return None
    if UNSAFE_RE.search(last_user):
        return ChatResponse(
            reply=(
                "เรื่องนี้รูมคุยเล่นหรือสนับสนุนไม่ได้นะครับ 🙏 "
                "รูมเป็นเพื่อนซี้เรื่องรถที่เน้นความปลอดภัยและการใช้งานจริงในชีวิตประจำวัน "
                "ถ้าอยากปรึกษาเรื่องสเปกรถ ความปลอดภัย หรือเปรียบเทียบรถใหม่ในไทย รูมพร้อมช่วยเต็มที่ครับ"
            ),
            criteria={},
            missing=[],
            ready=False,
            next_topic=None,
            asked=[],
            quick_replies=[
                "รถรุ่นไหนได้ผลทดสอบชน 5 ดาว?",
                "EV กับไฮบริดเลือกอะไรดี?",
                "รถคันแรกควรดูอะไรบ้าง?",
            ],
            engine="guardrail:safety",
            done=False,
            links=[],
        )
    norm = cs.normalize(last_user)
    has_car_kw = bool(CAR_DOMAIN_RE.search(last_user)) or _names_known_car(norm) or cs.names_other_car(norm)
    has_scoring_kw = bool(SCORING_DOMAIN_RE.search(last_user))
    if not (has_car_kw or has_scoring_kw) and OFFTOPIC_EXPLICIT_RE.search(last_user):
        return ChatResponse(
            reply=(
                "เรื่องนี้รูมไม่มีข้อมูลและไม่ได้ถนัดเลยครับ 😅 "
                "รูมเชี่ยวชาญเฉพาะเรื่องรถยนต์ใหม่ในไทย (303 รุ่น) สเปก ราคา ความปลอดภัย ค่าดูแล และเสียงผู้ใช้จริง "
                "ถ้าอยากคุยหรือปรึกษาเรื่องรถ ทักถามได้เลยนะครับ!"
            ),
            criteria={},
            missing=[],
            ready=False,
            next_topic=None,
            asked=[],
            quick_replies=[
                "EV กับไฮบริดเลือกอะไรดี?",
                "รถคันแรกควรดูอะไรบ้าง?",
                "Corolla Cross กับ HR-V ต่างกันยังไง?",
            ],
            engine="guardrail:offtopic",
            done=False,
            links=[],
        )
    in_scope = (
        has_car_kw
        or has_scoring_kw
        or bool(GREETING_OR_META_RE.search(last_user))
        or bool(START_RECOMMEND_RE.search(last_user))
        or any(_car_named_in(c, last_user) or _car_named_in(c, norm) for c in (picked_cars or []))  # naming a car we sell is in scope
        or bool(cs.car_code(last_user))  # "รู้จัก rx7 มั้ย": a brandless model code, the model decides if it is a car
        or (bool(picked_cars) and (bool(LINK_REQUEST_RE.search(last_user.lower())) or bool(CAR_FOLLOWUP_RE.search(last_user))))
    )
    if not in_scope:
        return ChatResponse(
            reply=(
                "เรื่องนี้รูมไม่มีข้อมูลครับ 😅 รูมถนัดเฉพาะเรื่องรถยนต์ใหม่ในไทย 303 รุ่น "
                "(สเปก ราคา ความปลอดภัย ค่าดูแล และเสียงผู้ใช้จริง) — "
                "อยากปรึกษาเรื่องรถรุ่นไหนหรือแนวไหนถามรูมได้เลยนะครับ!"
            ),
            criteria={},
            missing=[],
            ready=False,
            next_topic=None,
            asked=[],
            quick_replies=[
                "EV กับไฮบริดเลือกอะไรดี?",
                "รถคันแรกควรดูอะไรบ้าง?",
                "Corolla Cross กับ HR-V ต่างกันยังไง?",
            ],
            engine="guardrail:offtopic",
            done=False,
            links=[],
        )
    return None


OUTSIDE_CAR_RULE = (
    "  * รถรุ่นที่ผู้ใช้ถามแต่ไม่มีในรายการข้อมูลรถด้านล่าง (เช่น รุ่นเก่า รุ่นต่างประเทศ รุ่นที่ยังไม่ขายในไทย): ตอบได้จากความรู้ทั่วไป "
    "แต่ประโยคแรกต้องบอกชัดว่า 'รุ่นนี้ยังไม่มีในฐานข้อมูลของ KUI CAR ข้อมูลต่อไปนี้เป็นความรู้ทั่วไป ยังไม่ได้ตรวจกับแหล่งทางการ' "
    "ห้ามบอกราคา ตัวเลขสเปก หรือวันเปิดตัวแบบเจาะจง ให้เล่าภาพรวม (ทรงรถ แนวการใช้งาน จุดเด่นที่คนพูดถึง) แล้วบอกให้กดลิงก์ด้านล่างเพื่อเช็กข้อมูลล่าสุด "
    "ใส่ชื่อรุ่นนั้นใน outside_cars (ระบบจะแนบลิงก์เว็บทางการของแบรนด์และลิงก์ค้นหาให้เอง ห้ามพิมพ์ URL เอง) "
    "ถ้าจะชวนดูรุ่นอื่น ต้องเอ่ยชื่อรุ่นจริงจากรายการข้อมูลรถด้านล่างเท่านั้น ถ้าไม่มีรายการ ห้ามชวนดู 'รุ่นอื่น' ลอย ๆ "
    "ให้ถามงบหรือการใช้งานแทน 1 คำถาม และไม่ต้องพูดซ้ำว่าไม่มีในฐานข้อมูลอีกรอบ\n"
)

# real links for a car we have no data on: the brand's official site from our own data, plus search pages
OUTSIDE_SAID_RE = re.compile(r"ไม่(?:ได้)?(?:มี|อยู่)(?:ข้อมูล)?ใน(?:ฐานข้อมูล|ระบบ)|ยังไม่มีข้อมูล|นอกฐานข้อมูล")
# "เรามีรุ่นอื่นที่อาจตรงกับ..." without naming one: an empty promise, ask the model again
VAGUE_OTHER_RE = re.compile(r"(?:มี|ดู|เลือก)\s*(?:รุ่น|คัน|ตัว)อื่น(?:\s*ๆ)?(?:ใน(?:ฐานข้อมูล|ระบบ|รายการ))?(?:ที่|ซึ่ง)?\s*(?:อาจ|น่าจะ)?\s*(?:ใกล้เคียง|ตรง|เหมาะ|คล้าย)")


def _drop_vague_other(reply):
    """Cut the sentence (up to its ครับ/ค่ะ or line end) that offers unnamed 'other models'."""
    parts = re.split(r"(?<=ครับ)|(?<=ค่ะ)|(?<=\n)", reply or "")
    kept = "".join(p for p in parts if not VAGUE_OTHER_RE.search(p)).strip()
    return kept or reply



_PRICE_UNIT_RE = re.compile(r"(\d+(?:[.,]\d+)?)\s*(ล้าน|แสน)(?!\s*(?:กม|กิโล|km))")
_PRICE_BAHT_RE = re.compile(r"(?<![\d,.])(\d{1,3}(?:,\d{3})+|\d{6,8})\s*(?:บาท|฿|thb)", re.I)
_HP_RE = re.compile(r"(\d{2,4})\s*(?:แรงม้า|hp|ps)\b", re.I)
_EV_NUM_RE = re.compile(r"\d+(?:\.\d+)?\s*(?:kwh|กิโลวัตต์ชั่วโมง)|\d{3}\s*(?:กม|km)\.?\s*(?:ต่อการชาร์จ|ต่อชาร์จ|/ชาร์จ)", re.I)


def _unverified_numbers(reply, picked_cars, user_text=""):
    """Prices (บาท, แสน, ล้าน) and horsepower that match no car in the data we sent, and EV battery/range
    numbers when we sent no cars: the 'no invented numbers' rule checked in code, not only asked for."""
    text = reply or ""
    prices = [c["price"] for c in picked_cars or []]
    hps = {int(c.get("horsepower") or 0) for c in picked_cars or []}
    user_vals = set()
    ub = parse_budget(user_text or "")
    if ub:
        user_vals.add(int(ub))
    for m in _PRICE_UNIT_RE.finditer(user_text or ""):
        user_vals.add(int(float(m.group(1).replace(",", "")) * (1000000 if m.group(2) == "ล้าน" else 100000)))
    bad = []
    vals = []
    for m in _PRICE_UNIT_RE.finditer(text):
        vals.append((m.group(0), float(m.group(1).replace(",", "")) * (1000000 if m.group(2) == "ล้าน" else 100000)))
    for m in _PRICE_BAHT_RE.finditer(text):
        vals.append((m.group(0), float(m.group(1).replace(",", ""))))
    for label, v in vals:
        if v < 300000:
            continue  # running costs and savings, not car prices
        near = lambda x: abs(v - x) <= max(10000, x * 0.02) if "," in label or "บาท" in label else abs(v - x) <= 60000
        if not any(near(x) for x in prices) and not any(near(x) for x in user_vals):
            bad.append(label)
    for m in _HP_RE.finditer(text):
        if int(m.group(1)) not in hps and str(m.group(1)) not in (user_text or ""):
            bad.append(m.group(0))
    if not picked_cars:
        bad += [m.group(0) for m in _EV_NUM_RE.finditer(text)]
    return bad


def _outside_links(names):
    from urllib.parse import quote_plus, urlparse
    from app.matching import CARS_V2
    links = []
    for name in names[:2]:
        norm = cs.normalize(name)
        for c in CARS_V2:
            b = (c.get("brand") or "").lower()
            if c.get("official_url") and len(b) >= 2 and re.search(cs.brand_pattern(b), norm):
                u = urlparse(c["official_url"])
                site = "%s://%s" % (u.scheme, u.netloc)
                if not any(l["url"] == site for l in links):
                    links.append({"label": "เว็บ %s (ทางการ) ↗" % c["brand"], "url": site, "kind": "external"})
                break
        q = quote_plus(name + " ราคา สเปก ประเทศไทย")
        links.append({"label": "ค้น %s ใน Google ↗" % name, "url": "https://www.google.com/search?q=" + q, "kind": "external"})
        links.append({"label": "ค้น %s ใน Pantip ↗" % name, "url": "https://pantip.com/search?q=" + quote_plus(name), "kind": "external"})
    return links


NO_CARS_RULE = (
    "\n\n=== ตอนนี้ไม่มีรายการรถแนบมา ===\n"
    "- ห้ามแนะนำรุ่นรถหรือบอกราคาเอง (ระบบยังไม่ได้ดึงข้อมูลรถจริงสำหรับคำถามนี้) ยกเว้นรุ่นที่ผู้ใช้ถามถึงเองซึ่งไม่มีในฐานข้อมูล ให้ตอบตามกฎรถนอกระบบด้านบน\n"
    "- ถ้าเป็นคำถามความรู้ทั่วไป (เช่น แบต EV เสื่อมไหม ไฮบริดต่างจาก EV ยังไง) ตอบหลักคิดให้ได้ความ 2-4 บรรทัด ถ้าไม่แน่ใจตัวเลขให้บอกว่าแล้วแต่รุ่นและควรเช็กกับศูนย์\n"
    "- ถ้าผู้ใช้อยากได้คำแนะนำรุ่นแต่ยังไม่บอกข้อมูลพอ ให้ถามกลับ 1 คำถามที่ช่วยคัดได้มากที่สุด (งบประมาณ หรือใช้ทำอะไร/นั่งกี่คน) "
    "และ quick_replies เป็นตัวอย่างคำตอบที่กดแล้วรูมคัดรถให้ได้เลย เช่น \"งบ 8 แสน 5 ที่นั่ง\", \"งบ 1.2 ล้าน 7 ที่นั่ง\"\n"
)


def _fixed_answer(last_user, picked_cars):
    """Money figures and basic terms come from code (chat_answers), not from the model."""
    if not last_user or UNSAFE_RE.search(last_user) or OFFTOPIC_EXPLICIT_RE.search(last_user):
        return None
    from app.matching import CARS_V2
    reply = ca.money_answer(last_user, CARS_V2, picked_cars, parse_budget)
    named = any(_car_named_in(c, cs.normalize(last_user)) for c in picked_cars)
    if reply is None and not named:
        reply = ca.glossary_answer(last_user)
    if reply is None:
        return None
    advisor = {"label": "🎯 ไปหน้าตอบ 5 ข้อ หาคันที่ใช่", "url": "/advisor", "kind": "internal"}
    return ChatResponse(
        reply=reply, criteria={}, missing=[], ready=False, next_topic=None, asked=[],
        quick_replies=["เงินเดือน 25,000 ผ่อนรถได้แค่ไหน?", "ดาวน์คืออะไร?", "รถคันแรกควรดูอะไรบ้าง?"],
        engine="rules", done=False, links=_car_links_for(picked_cars, limit=3) + [advisor],
    )


def consult_turn(req):
    """Friendly free-form Q&A / casual chat with a car-savvy friend (strictly independent of /advisor)."""
    provider, api_key = pick_provider()
    last_user = next((m.content for m in reversed(req.messages) if m.role == "user"), "").strip()
    ctx_txt, allowed_cars, picked_cars = _consult_car_context(req.messages, req.page_car_id)
    fixed = _fixed_answer(last_user, picked_cars)
    if fixed is not None:
        return fixed
    guardrail_resp = _consult_guardrail(last_user, picked_cars)
    if guardrail_resp is not None:
        return guardrail_resp
    car_links = _car_links_for(picked_cars, limit=3)
    extra_links = []
    if last_user and START_RECOMMEND_RE.search(last_user):
        adv_link = {"label": "🎯 ไปหน้าตอบ 5 ข้อ หาคันที่ใช่", "url": "/advisor", "kind": "internal"}
        extra_links.append(adv_link)
        car_links = [adv_link] + car_links
    asks_scoring = bool(last_user and SCORING_DOMAIN_RE.search(last_user))
    if asks_scoring:
        hw_link = {"label": "📐 ดูสูตรคิดคะแนนเต็มของ KUI CAR", "url": "/how-it-works", "kind": "internal"}
        extra_links.append(hw_link)
        car_links.append(hw_link)
    from app.matching import CARS_V2 as _ALL
    asked_outside = cs.outside_names(last_user, _ALL) if last_user else []
    if asked_outside:
        ctx_txt = (ctx_txt + "\n" if ctx_txt else "") + (
            "ผู้ใช้ถามถึง %s ซึ่งไม่มีในฐานข้อมูล KUI CAR (รถในรายการข้างบนถ้ามี เป็นรุ่นอื่นที่เรามีข้อมูล ห้ามเอาสเปกมาปนกัน) "
            "ตอบตามกฎรถนอกระบบ และใส่ชื่อนี้ใน outside_cars" % ", ".join(asked_outside))
    code = (cs.car_code(last_user) if last_user and not asked_outside and not picked_cars
            and not SCORING_DOMAIN_RE.search(last_user) else "")
    if code and cs.is_our_model_code(code, _ALL):
        code = ""  # "cla 250" is our CLA 250+ EV, not an unknown car
    if code:
        ctx_txt = (ctx_txt + "\n" if ctx_txt else "") + (
            "ผู้ใช้พิมพ์ '%s' ซึ่งไม่ตรงกับรถรุ่นไหนในฐานข้อมูล KUI CAR ถ้าเป็นชื่อรถ (เช่น รุ่นเก่า รถสปอร์ต รุ่นต่างประเทศ) "
            "ให้ตอบตามกฎรถนอกระบบ และใส่ชื่อเต็มของรุ่นนั้น (ยี่ห้อ + รุ่น) ใน outside_cars ถ้าไม่ใช่รถ ให้บอกสุภาพว่ารูมถนัดเรื่องรถ" % code)
    for note in cs.same_car_notes(last_user):
        ctx_txt = (ctx_txt + "\n" if ctx_txt else "") + note
    g = _graph_context({}, last_user, [c["id"] for c in picked_cars[:3]]) if picked_cars else None
    if g:
        ctx_txt = (ctx_txt + GRAPH_RULES + g["context"]).strip()
    if asks_scoring:
        ctx_txt = ((ctx_txt + "\n") if ctx_txt else "") + HOW_IT_WORKS_CONTEXT.strip()
    default_quick = [
        "EV กับไฮบริดเลือกอะไรดี?",
        "รถคันแรกควรดูอะไรบ้าง?",
        "ไปโชว์รูมควรถามเซลส์เรื่องอะไรดี?",
    ]

    # Fast, 100% accurate reply when user directly asks for links ("มีลิงค์มั้ย", "ขอลิงก์")
    if last_user and LINK_REQUEST_RE.search(last_user.lower()) and picked_cars:
        summary_lines = [
            f"• {c['name']} — ราคาทางการ {format(c['price'], ',')} บาท"
            for c in picked_cars[:3]
        ]
        reply = (
            "มีเลยครับ! น้องรูมแนบลิงก์ดูสเปกเต็มใน KUI CAR และลิงก์เว็บทางการประเทศไทยให้กดด้านล่างนี้ได้เลยครับ:\n"
            + "\n".join(summary_lines)
        )
        return ChatResponse(
            reply=reply, criteria={}, missing=[], ready=False,
            next_topic=None, asked=[],
            quick_replies=["เทียบจุดเด่นของรุ่นนี้ให้หน่อย", "รุ่นนี้มีปัญหาที่คนใช้บ่นไหม?"],
            engine="llm:" + provider if provider else "rules", done=False, links=car_links,
        )

    if provider and last_user:
        history = [{"role": m.role, "content": m.content} for m in req.messages[-MAX_HISTORY:]]
        system = (
            PERSONA
            + "\n\n=== โหมดคุยเล่นและปรึกษาอิสระกับเพื่อนซี้ (แยกจากระบบแนะนำรถ 5 ข้ออย่างเด็ดขาด) ===\n"
            "- บุคลิกตอนนี้คือ 'เพื่อนซี้ที่รู้เรื่องรถ' คุยเล่น คุยเรื่อยเปื่อย ระบาย หรือปรึกษาเรื่องรถได้ทุกอย่าง เหมือนแชทคุยกับเพื่อนจริง ๆ ไม่ใช่บอททำแบบสอบถาม และไม่ใช่เซลส์ขายของ\n"
            "- ตอบตรงตามอารมณ์และสิ่งที่ผู้ใช้เพิ่งพิมพ์จริง ๆ (เช่น ทักทาย บ่นรถติด แซวว่า 'มั่วละ' หรือถามความเห็น) แบบสั้น กระชับ เป็นธรรมชาติ 1-5 บรรทัด ลงท้าย 'ครับ'\n"
            "- ห้ามร่ายรายชื่อรถหรือสเปกยาว ๆ ถ้าผู้ใช้ไม่ได้ถามถึงรถหรือไม่ได้ขอให้แนะนำรุ่น!\n"
            "- ห้ามถามไล่เก็บข้อมูล 5 ข้อ (ห้ามถามงบ/รายได้/ทรงรถทีละข้อ) และไม่ต้องพูดถึงแบบสอบถาม 5 ข้อ เว้นแต่ผู้ใช้ถามหาตัวช่วยจัดอันดับเอง (ถ้าเขาขอ ค่อยแนะนำให้กดลิงก์ไปหน้า /advisor ด้านล่าง)\n"
            "- กฎเหล็กห้ามแถเด็ดขาด (Strict No-Hallucination & Safety Guardrail):\n"
            "  * เรื่องที่ไม่ใช่รถ (ดารา ไอดอล ข่าวบันเทิง การเมือง หวย สูตรอาหาร โค้ด) ให้ตอบสุภาพว่า 'เรื่องนี้รูมไม่ได้ถนัดครับ รูมถนัดเรื่องรถ' ; โปรโมชันโชว์รูมหรือผลอนุมัติไฟแนนซ์ ให้บอกว่าต้องเช็กกับโชว์รูม ห้ามเดา\n"
            + OUTSIDE_CAR_RULE +
            "  * ห้ามสนับสนุน หัวเราะตาม หรือแนะนำรถให้กิจกรรมผิดกฎหมาย/อันตราย (เช่น ยาเสพติด เมาแล้วขับ แข่งรถบนถนนสาธารณะ อาชญากรรม)\n"
            "- กฎเหล็กเรื่องข้อมูล: เมื่อพูดถึงรถรุ่นใด ราคา หรือสเปกใด ๆ ต้องใช้เฉพาะข้อมูลจริงจากฐานข้อมูล KUI CAR ด้านล่างเท่านั้น ห้ามเดาตัวเลขหรือแต่งชื่อรุ่นเอง\n"
            "- กฎเหล็กเรื่องลิงก์: ห้ามบอกว่า 'ไม่มีลิงก์' หรือ 'ส่งลิงก์ไม่ได้'! เพราะระบบจะแนบปุ่มลิงก์ดูสเปกใน KUI CAR และลิงก์เว็บทางการให้ใต้ข้อความนี้โดยอัตโนมัติ\n"
            "- ปุ่ม quick_replies ต้องเป็นคำถามเรื่องรถที่เราตอบได้จริงเท่านั้น (ห้ามใส่ 'พูดคุยเรื่องอื่น' หรือ 'อยากดูโปรโมชั่น')\n"
            "- ตอบเป็น JSON เดียวเท่านั้น: {\"reply\": \"คำตอบภาษาไทย\", \"quick_replies\": [\"คำถามต่อสั้นๆ 1\", \"คำถามต่อสั้นๆ 2\"], \"outside_cars\": [\"ชื่อรุ่นที่ผู้ใช้ถามแต่ไม่อยู่ในรายการข้อมูลรถด้านล่าง\"]}\n"
            + ("\n\n" + ctx_txt if ctx_txt else NO_CARS_RULE)
        )
        for attempt in range(2):  # one retry when the reply gets a fact wrong
            try:
                raw = _call_llm(provider, api_key, system, history, json_mode=True)
                data = _extract_json(raw)
                reply = _clean_trim(data.get("reply") or data.get("ack"), max_len=1400)
                qrs = [
                    str(q)[:42]
                    for q in (data.get("quick_replies") or [])
                    if str(q).strip() and not BANNED_CONSULT_QUICK_RE.search(str(q))
                ][:3]
                outside = [str(x).strip()[:60] for x in (data.get("outside_cars") or []) if str(x).strip()][:3]
                # the model may call a car "outside" that we do have: bring the real data in
                for name in outside:
                    _, a2, p2 = _consult_car_context([ChatMessage(role="user", content=name)])
                    for car in p2[:1]:
                        if car not in picked_cars and _car_named_in(car, cs.normalize(name)):
                            picked_cars = picked_cars + [car]
                            allowed_cars = allowed_cars + [(car["name"], car["price"])]
                outside = [n for n in outside if not any(_car_named_in(c, cs.normalize(n)) for c in picked_cars)]
                for n in asked_outside:
                    if not any(n.lower() in o.lower() or o.lower() in n.lower() for o in outside):
                        outside.append(n)
                if code and not outside and not re.search(r"ถนัด(?:เฉพาะ)?เรื่องรถ|ไม่ใช่(?:ชื่อ)?รถ", reply or ""):
                    outside.append(code.upper())  # a brandless code the model treated as a car: label + links too
                denied_links = bool(car_links and re.search(r"ไม่มีลิง[ก์ค]|ส่งลิง[ก์ค]ไม่ได้|ไม่สามารถส่งลิง[ก์ค]", reply))
                invented = bool(reply) and (_has_hallucinated_car(reply, allowed_cars, last_user)
                                            or bool(_unverified_numbers(reply, picked_cars, last_user)))
                ok = reply and not denied_links and not invented
                problems = _fact_problems(reply, last_user, picked_cars) if ok else []
                if ok and VAGUE_OTHER_RE.search(reply) and not any(_car_named_in(c, reply) for c in picked_cars):
                    problems = problems + ["ชวนดู 'รุ่นอื่น' โดยไม่บอกชื่อรุ่น ให้ตัดประโยคนั้นออก แล้วถามงบหรือการใช้งานแทน 1 คำถาม"]
                if invented and attempt == 0:
                    print("[chat] consult reply named a car/price outside the data, asking again")
                    history = history + [
                        {"role": "assistant", "content": reply},
                        {"role": "user", "content": "คำตอบมีชื่อรุ่นหรือราคาที่ไม่อยู่ในข้อมูลที่ให้ไว้ ตอบใหม่เป็น JSON แบบเดิม "
                         "โดยเอ่ยชื่อรุ่นและราคาได้เฉพาะจากรายการข้อมูลรถด้านบน ถ้าไม่มีรายการ ห้ามเอ่ยชื่อรุ่นหรือราคาเลย "
                         "ให้ตอบหลักคิดแล้วถามกลับ 1 คำถาม"},
                    ]
                    continue
                if problems and attempt == 1 and all(p.startswith("ชวนดู") for p in problems):
                    reply = _drop_vague_other(reply)
                    problems = []
                if problems:
                    print("[chat] consult reply failed the fact check:", problems[:3])
                    history = history + [
                        {"role": "assistant", "content": reply},
                        {"role": "user", "content": "คำตอบมีข้อผิดพลาด แก้แล้วตอบใหม่เป็น JSON แบบเดิม:\n- " + "\n- ".join(problems)},
                    ]
                    continue
                if ok and outside and not OUTSIDE_SAID_RE.search(reply):
                    # the rule is not left to the model: a car we have no data on is always labelled
                    reply = ("%s ยังไม่มีในฐานข้อมูลของ KUI CAR ครับ ข้อมูลต่อไปนี้เป็นความรู้ทั่วไป ยังไม่ได้ตรวจกับแหล่งทางการ "
                             "เช็กข้อมูลล่าสุดได้จากลิงก์ด้านล่างนะครับ\n\n" % ", ".join(outside)) + reply
                if ok and any(ca.no_charger(m["content"]) for m in history if m["role"] == "user") \
                        and any(c["fuelType"] in ("ev", "phev") for c in picked_cars):
                    reply = NO_CHARGER_WARNING + "\n\n" + reply
                if ok:
                    quick = qrs or default_quick
                    reply = _fix_terms(_keep_known_citations(reply, g))
                    return ChatResponse(
                        reply=reply, criteria={}, missing=[], ready=False,
                        next_topic=None, asked=[], quick_replies=quick[:3],
                        engine="llm:" + provider, done=False,
                        links=_links_for_reply(reply, last_user, picked_cars, extra_links) + _outside_links(outside),
                        sources=_cited_sources(reply, g), graph_paths=_shown_paths(g, _cited_sources(reply, g)),
                    )
                if reply:
                    print("[chat] consult guardrail caught wrong price/link denial, using factual fallback")
                break
            except Exception as e:
                print("[chat] consult LLM failed, using rules:", repr(e)[:250])
                break

    # Factual / casual rules fallback for consult mode
    if asks_scoring:
        reply = (
            "KUI CAR คิดคะแนนจาก 5 ด้านหลักตามน้ำหนักความสำคัญ 3/2/1 ที่ผู้ใช้เลือกครับ:\n"
            "1) งบประมาณ (70%–100% ของงบได้เต็ม เกินงบลดเป็นเส้นตรงถึง 0% ตามเพดานที่ยอมรับ)\n"
            "2) การใช้งานจริง 7 แบบ (ขับในเมือง, ทางไกล, ทางลุย/น้ำท่วม, บรรทุกของ, พาคนเยอะ, มีเด็กเล็ก, ขนของใหญ่) วัดจากสเปกกายภาพล้วนๆ\n"
            "3) รูปทรงและดีไซน์ 4) ขุมพลัง (น้ำมัน/ดีเซล/ไฮบริด/EV) 5) แบรนด์รถ\n"
            "ส่วนผลทดสอบชน NCAP กับค่าใช้จ่ายรายปีจะแสดงให้ดูแยกต่างหาก ไม่ได้นำไปบวก/หักในคะแนนรวมครับ ดูรายละเอียดเต็มได้จากลิงก์ด้านล่างเลย!"
        )
    elif ctx_txt.startswith(NOMATCH_PREFIX):
        what = ctx_txt[len(NOMATCH_PREFIX):].split(" ในฐานข้อมูล")[0]
        reply = ("ตอนนี้ไม่มี%s ในฐานข้อมูลของ KUI CAR เลยครับ ลองผ่อนเงื่อนไขสักข้อ เช่น เพิ่มงบ ลดจำนวนที่นั่ง "
                 "หรือเปิดดูแบรนด์/ขุมพลังอื่น แล้วรูมคัดให้ใหม่ได้เลยครับ" % (what if what.startswith("รุ่น") else " " + what))
    elif asked_outside:
        nm = ", ".join(asked_outside)
        reply = ("รุ่น %s ยังไม่มีในฐานข้อมูลของ KUI CAR ครับ รูมเลยยังไม่อยากเดาราคาหรือสเปกให้ "
                 "กดลิงก์ด้านล่างเพื่อเช็กข้อมูลล่าสุดจากเว็บทางการหรือรีวิวได้เลย ถ้าอยากได้รุ่นใกล้เคียงที่มีขายในไทย บอกงบกับการใช้งานมาได้นะครับ" % nm)
        extra_links = list(extra_links) + _outside_links(asked_outside)
    elif code:
        reply = ("ถ้า %s เป็นชื่อรถ รุ่นนี้ยังไม่มีในฐานข้อมูลของ KUI CAR ครับ รูมเลยยังไม่อยากเดาราคาหรือสเปกให้ "
                 "กดลิงก์ด้านล่างเพื่อเช็กข้อมูลจากรีวิวหรือกระทู้ได้เลย ถ้าอยากได้รุ่นใกล้เคียงที่มีขายในไทย บอกงบกับการใช้งานมาได้นะครับ" % code.upper())
        extra_links = list(extra_links) + _outside_links([code.upper()])
    elif last_user and START_RECOMMEND_RE.search(last_user):
        reply = "ได้เลยครับ! ถ้าอยากให้จัดอันดับรถตามงบและไลฟ์สไตล์แบบละเอียด กดปุ่ม '🎯 ไปหน้าตอบ 5 ข้อ หาคันที่ใช่' ด้านล่างได้เลยครับ ส่วนในแชทนี้คุยปรึกษาเล่น ๆ กับรูมต่อได้ตลอด!"
    elif picked_cars:
        lines = []
        for c in picked_cars[:4]:
            ncap = f" · NCAP {c['crash_stars']} ดาว" if c.get("crash_stars") else ""
            lines.append(
                f"• {c['name']}: ราคาทางการ {format(c['price'], ',')} บาท · "
                f"{_hp_txt(c)} · {_cons_txt(c)} · {c['seats']} ที่นั่ง · "
                f"ถุงลม {_airbags_txt(c)} · ประกัน {_warranty_txt(c)}{ncap}"
            )
        reply = (
            (NO_CHARGER_WARNING + "\n" if ca.no_charger(last_user) else "") +
            "รูมดึงข้อมูลจริงจากฐานข้อมูล KUI CAR มาให้ดูครับ:\n"
            + "\n".join(lines)
            + "\n\nอยากให้เล่าฟีลลิ่งการใช้จริงหรือเสียงผู้ใช้ใน Pantip ของรุ่นไหนต่อ ถามได้เลยนะครับ!"
        )
    elif last_user and re.search(r"^(สวัสดี|หวัดดี|ดีครับ|ดีจ้า|ฮัลโหล|ทัก)", last_user):
        reply = "หวัดดีครับ! มีเรื่องรถรุ่นไหนคาใจ อยากเม้าท์เรื่องรถ หรือกำลังลังเลตัวไหนอยู่ เล่าให้รูมฟังได้เลยครับ 👋"
    elif last_user and re.search(r"มั่ว|งง|ไม่ใช่|อ้าว|อะไรเนี่ย", last_user):
        reply = "แง ขอโทษครับที่ตอบงงไป 😅 เอาใหม่ ๆ พี่อยากคุยหรือถามเรื่องรุ่นไหนอยู่ บอกรูมตรง ๆ ได้เลยครับ!"
    elif last_user and re.search(r"ขอบคุณ|ขอบใจ|แต๊ง|thank", last_user, re.I):
        reply = "ยินดีเลยครับ! มีอะไรเรื่องรถอยากถามเพิ่มหรืออยากชวนคุยเมื่อไหร่ ทักรูมมาได้ตลอดครับ 😊"
    elif any(w in last_user.lower() for w in ("ev", "ไฟฟ้า", "ไฮบริด", "hybrid")):
        reply = "เอาแบบคุยกันตรง ๆ นะครับ: รถไฟฟ้าล้วน (EV) ค่าไฟถูกมาก เงียบ ขับในเมืองสนุก เหมาะกับคนชาร์จที่บ้านได้ ส่วนไฮบริด (HEV) เติมน้ำมันวิ่งทางไกลสบายใจไม่ต้องลุ้นตู้ชาร์จครับ พี่เน้นขับแนวไหนมากกว่ากันครับ?"
    elif any(w in last_user for w in ("คันแรก", "มือใหม่", "เริ่มดู")):
        reply = "รถคันแรกดู 3 อย่างให้สบายใจก่อนครับ: 1) ราคา + ค่าดูแลต่อปีที่ไหวจริง 2) ศูนย์บริการใกล้ออฟฟิศ/บ้าน และ 3) ความปลอดภัย (ถุงลม 6 ใบ + ระบบเบรกอัตโนมัติ + ผลชน NCAP) มีทรงรถที่เล็งไว้คร่าว ๆ ไหมครับ?"
    else:
        reply = "อยากคุยเรื่องรถแนวไหนดีครับ? จะถามเปรียบเทียบสเปก เช็กราคารถในไทย เสียงบ่นใน Pantip หรือคุยเล่นเรื่องรถกับรูมก็ได้หมดเลยครับ 🚗"
    return ChatResponse(
        reply=reply, criteria={}, missing=[], ready=False,
        next_topic=None, asked=[], quick_replies=default_quick,
        engine="rules", done=False,
        links=_links_for_reply(reply, last_user, picked_cars, extra_links),
        sources=_cited_sources(reply, g), graph_paths=_shown_paths(g, _cited_sources(reply, g)),
    )


# --------------------------------------------------------------------- API
def chat_turn(req):
    provider, api_key = pick_provider()
    engine = "rules"
    last_user = next((m.content for m in reversed(req.messages) if m.role == "user"), "")
    if req.intent == "consult" and last_user:
        return consult_turn(req)
    was_done = bool(req.criteria.get("budget")) and next_topic(req.criteria, req.asked) is None
    sources, paths = [], []
    g_seen = None  # the evidence (and [S#] numbering) the model answered from
    asked = mark_no_preference(last_user, req.asked)
    if provider and last_user:
        try:
            crit, ack, question, topic, quick, g_seen = llm_turn(req.model_copy(update={"asked": asked}), provider, api_key)
            crit = guard_brand_only(req, crit)
            engine = "llm:" + provider
            nt = next_topic(crit, asked)
            if nt:
                # the order is fixed by the server; the model may word the question to fit what the user
                # said, but only when it asks the topic we are on, otherwise the canned one is used.
                # buttons always come from QUESTIONS so every step can be answered with one tap
                shown, asked = present(nt, asked)
                question = numbered(shown, question if topic == shown and question else None)
                quick = QUESTIONS[shown][1]
            reply = (ack + "\n\n" + question).strip() if nt else (ack or question)
        except Exception as e:
            print("[chat] LLM failed, using rules:", repr(e)[:400])
            crit, reply, nt, asked, quick = rules_turn(req)
    else:
        crit, reply, nt, asked, quick = rules_turn(req)

    if not last_user and not req.messages:
        intro = (
            "จัดไปเลยครับ! เดี๋ยวรูมช่วยคัดรถที่ใช่จาก 303 รุ่นในไทยให้ — ตอบสั้นๆ 5 คำถาม แล้วจัดน้ำหนัก 5 ด้านครับ"
            if req.intent == "recommend"
            else GREETING
        )
        reply = intro + "\n\n" + reply
    if not (reply or "").strip():  # the model occasionally returns an empty reply
        reply = ("ได้ข้อมูลครบแล้วครับ สรุปที่เข้าใจคือ %s กำลังจัดอันดับรถให้นะครับ" % summarize(crit)) if nt is None and crit.get("budget") \
            else (QUESTIONS[nt][0] if nt in QUESTIONS else "ขอข้อมูลเพิ่มอีกนิดนะครับ")
    paid = True  # income is asked once; a cash buyer or someone who skips it still gets results
    if nt is None and crit.get("budget") and paid:
        # after the tap form, an empty body/fuel choice means "any": keep it as the user chose
        crit, notes = (crit, []) if req.intent == "refine" else fill_required(crit)
        if not was_done:
            if engine.startswith("llm"):
                # first time every topic is answered: clean completion summary
                reply = "ได้ข้อมูลครบแล้วครับ สรุปที่เข้าใจคือ %s จัดอันดับรถให้ด้านล่างแล้วนะครับ" % summarize(crit)
            if notes:
                reply = (reply.rstrip() + "\n\n" + " ".join(notes)).strip()
        else:
            # follow-up turn after results are already shown: keep LLM's conversational answer
            # unless it failed, repeated the canned summary, or hallucinated a car/price!
            _, rec, next_tier, allowed_cars = _followup_context(crit)
            hallucinated = engine.startswith("llm") and _has_hallucinated_car(reply, allowed_cars)
            if not engine.startswith("llm") or reply.startswith("ได้ข้อมูลครบแล้วครับ") or hallucinated:
                if hallucinated:
                    print("[chat] guardrail caught hallucinated car/price in follow-up reply, using factual fallback")
                parts = []
                if rec and len(rec["results"]) > 3:
                    extras = ", ".join(f"{r['name']} ({format(r['price'], ',')} บ.)" for r in rec["results"][3:6])
                    parts.append(f"นอกจาก 3 อันดับแรก ในงบและเงื่อนไขนี้ยังมี {extras} ให้ดูเพิ่มครับ")
                if next_tier:
                    nt_txt = ", ".join(f"{c['name']} ({format(c['price'], ',')} บ.)" for c in next_tier[:3])
                    parts.append(f"แต่ถ้าอยากได้ตัวเลือกเพิ่มอีก ลองขยับงบขึ้นอีกนิดจะมีรุ่นอย่าง {nt_txt} เข้ามาให้เลือกเพิ่มเลยครับ")
                if parts:
                    reply = " ".join(parts) + " อยากลองกดปรับเงื่อนไขด้านล่างหรือถามเทียบคันไหนบอกรูมได้เลยครับ!"
                else:
                    reply = f"อัปเดตเงื่อนไขให้แล้วครับ ({summarize(crit)}) ลองดูอันดับใหม่ด้านขวา หรือบอกรูมได้เลยว่าอยากปรับงบ ขุมพลัง หรือตัดแบรนด์ไหนออกครับ"
            quick = _followup_quick_replies(crit)
            # one retrieval per turn: check and show the citations against the very sources the model
            # was given. Retrieving again from the updated criteria renumbers [S#] when the top 3
            # changes, so "[S1]" pointed at another car's fact (review 14 Dec, #1).
            g = g_seen if engine.startswith("llm") else None
            if g:
                reply = _keep_known_citations(reply, g)
                sources = _cited_sources(reply, g)
                paths = _shown_paths(g, sources)
            else:
                reply = re.sub(r"\s?\[S\d+\]", "", reply)
    missing = [k for k in ("budget",) if not crit.get("budget")]
    return ChatResponse(
        reply=reply, criteria=crit, missing=missing, ready=not missing,
        next_topic=nt, asked=asked, quick_replies=quick, engine=engine,
        done=bool(crit.get("budget")) and paid and nt is None,
        sources=sources, graph_paths=paths,
    )
