"use client";

import Link from "next/link";
import React, { useEffect, useMemo, useState } from "react";
import { submitSusFeedback } from "../lib/feedbackApi";
import "./feedback.css";

// SUS (System Usability Scale, Brooke 1996), Thai wording = the Google Form version (8 Dec 2026)
const SUS_ITEMS = [
  "ฉันคิดว่าอยากใช้ KUI CAR บ่อย ๆ เวลาหาข้อมูลซื้อรถ",
  "ฉันรู้สึกว่า KUI CAR ซับซ้อนเกินความจำเป็น",
  "ฉันคิดว่า KUI CAR ใช้งานง่าย",
  "ฉันคิดว่าต้องมีคนช่วยอธิบาย ถึงจะใช้ KUI CAR ได้",
  "ฉันรู้สึกว่าส่วนต่าง ๆ ของ KUI CAR (แชท ผลแนะนำ รายละเอียดรถ เทียบรถ) ทำงานเชื่อมกันได้ดี",
  "ฉันรู้สึกว่า KUI CAR มีหลายจุดที่ไม่สอดคล้องกัน",
  "ฉันคิดว่าคนส่วนใหญ่น่าจะเรียนรู้วิธีใช้ KUI CAR ได้เร็ว",
  "ฉันรู้สึกว่า KUI CAR ใช้งานยุ่งยาก",
  "ฉันรู้สึกมั่นใจขณะใช้งาน KUI CAR",
  "ฉันต้องเรียนรู้หลายอย่างก่อนจะใช้ KUI CAR ได้",
];
const OWN_ITEMS = [
  { key: "trust", text: "ฉันเชื่อว่ารถที่ KUI CAR แนะนำ เหมาะกับงบและการใช้งานของฉันจริง" },
  { key: "understand", text: "ฉันเข้าใจว่าทำไมรถแต่ละคันได้คะแนนเท่านั้น" },
] as const;
const FLOWS = [
  { v: "chat", t: "คุยกับน้องรูม" },
  { v: "manual", t: "ตอบคำถามเอง" },
  { v: "both", t: "ลองทั้งสองแบบ" },
] as const;
const TOTAL = SUS_ITEMS.length + OWN_ITEMS.length;
const DONE_KEY = "kuicar:sus-done";

type Answers = Record<string, number>;

function Likert({ id, n, text, value, onPick, missing }: { id: string; n: number; text: string; value?: number; onPick: (v: number) => void; missing: boolean }) {
  return (
    <div role="group" aria-labelledby={`l-${id}`} className={`sus-q ${missing ? "miss" : ""}`} id={`q-${id}`}>
      <p className="sus-label" id={`l-${id}`}><span className="sus-n num">{n}</span>{text}</p>
      <div className="sus-scale" role="radiogroup" aria-label={`ข้อ ${n}`}>
        <span className="sus-end" aria-hidden>ไม่เห็นด้วยอย่างยิ่ง</span>
        {[1, 2, 3, 4, 5].map((v) => (
          <button key={v} type="button" role="radio" aria-checked={value === v} aria-label={`${v} จาก 5`}
            className={`sus-dot num ${value === v ? "on" : ""}`} onClick={() => onPick(v)}>
            {v}
          </button>
        ))}
        <span className="sus-end" aria-hidden>เห็นด้วยอย่างยิ่ง</span>
      </div>
      {missing && <p className="sus-err">ยังไม่ได้ตอบข้อนี้</p>}
    </div>
  );
}

export default function FeedbackPage() {
  const [ans, setAns] = useState<Answers>({});
  const [flow, setFlow] = useState<"chat" | "manual" | "both" | null>(null);
  const [message, setMessage] = useState("");
  const [consent, setConsent] = useState(false);
  const [tried, setTried] = useState(false);
  const [sending, setSending] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [done, setDone] = useState(false);
  const [answeredBefore, setAnsweredBefore] = useState(false);

  useEffect(() => {
    try { setAnsweredBefore(!!localStorage.getItem(DONE_KEY)); } catch { /* private mode */ }
  }, []);

  const keys = useMemo(() => [...SUS_ITEMS.map((_, i) => `sus_${i + 1}`), ...OWN_ITEMS.map((o) => o.key)], []);
  const answered = keys.filter((k) => ans[k]).length;
  const complete = answered === TOTAL && consent;
  const pick = (k: string) => (v: number) => setAns((a) => ({ ...a, [k]: v }));

  const submit = async (e: React.FormEvent) => {
    e.preventDefault();
    setTried(true);
    if (!complete) {
      const first = keys.find((k) => !ans[k]);
      document.getElementById(first ? `q-${first}` : "sus-consent")?.scrollIntoView({ behavior: "smooth", block: "center" });
      return;
    }
    setSending(true);
    setError(null);
    try {
      await submitSusFeedback({
        sus: SUS_ITEMS.map((_, i) => ans[`sus_${i + 1}`]),
        trust: ans.trust,
        understand: ans.understand,
        message,
        flow_used: flow,
        consent,
      });
      try { localStorage.setItem(DONE_KEY, new Date().toISOString()); } catch { /* ignore */ }
      setDone(true);
      window.scrollTo({ top: 0, behavior: "smooth" });
    } catch (err) {
      setError(err instanceof Error ? err.message : "ส่งไม่สำเร็จ ลองใหม่อีกครั้ง");
    } finally {
      setSending(false);
    }
  };

  if (done) {
    return (
      <div className="wrap page sus">
        <div className="panel sus-thanks">
          <div className="sus-check" aria-hidden>✓</div>
          <h1 className="page-title">ขอบคุณมากครับ</h1>
          <p className="muted">คำตอบของคุณถูกบันทึกแบบไม่ระบุตัวตน และช่วยให้ KUI CAR ดีขึ้น</p>
          <div className="sus-actions">
            <Link href="/advisor" className="btn btn-primary">กลับไปหารถต่อ</Link>
            <Link href="/" className="btn btn-ghost">หน้าแรก</Link>
          </div>
        </div>
      </div>
    );
  }

  return (
    <div className="wrap page sus">
      <h1 className="page-title">ความเห็นหลังทดลองใช้ KUI CAR</h1>
      <p className="page-lede">
        ขอบคุณที่แวะมาช่วยครับ มี 12 ข้อ ใช้เวลาราว 2 นาที ส่วนใหญ่แค่กดเลือก 1–5 ไม่มีถูกหรือผิด ตอบตามที่รู้สึกจริงได้เลย
        คำตอบช่วยให้เรารู้ว่า KUI CAR ต้องปรับตรงไหน และใช้ในงานค้นคว้าอิสระ หลักสูตร MADT สถาบันบัณฑิตพัฒนบริหารศาสตร์ (NIDA) เท่านั้น ไม่เก็บชื่อหรืออีเมล
      </p>
      {answeredBefore && (
        <p className="alert warn sus-note">เครื่องนี้เคยส่งแบบสอบถามแล้ว ถ้าส่งอีกครั้ง ระบบจะนับคำตอบล่าสุดแทนคำตอบเดิม</p>
      )}

      <form onSubmit={submit} noValidate>
        <section className="panel sus-sec">
          <div className="sus-sec-head">
            <h2 className="h2">ส่วนที่ 1: ความง่ายในการใช้งาน</h2>
            <span className="muted small">1 = ไม่เห็นด้วยอย่างยิ่ง · 5 = เห็นด้วยอย่างยิ่ง</span>
          </div>
          {SUS_ITEMS.map((t, i) => {
            const k = `sus_${i + 1}`;
            return <Likert key={k} id={k} n={i + 1} text={t} value={ans[k]} onPick={pick(k)} missing={tried && !ans[k]} />;
          })}
        </section>

        <section className="panel sus-sec">
          <h2 className="h2">ส่วนที่ 2: คำถามเฉพาะ KUI CAR</h2>
          {OWN_ITEMS.map((o, i) => (
            <Likert key={o.key} id={o.key} n={11 + i} text={o.text} value={ans[o.key]} onPick={pick(o.key)} missing={tried && !ans[o.key]} />
          ))}
          <div role="group" aria-labelledby="l-flow" className="sus-q">
            <p className="sus-label" id="l-flow">ครั้งนี้คุณหารถด้วยวิธีไหน <span className="muted small">(ไม่บังคับ)</span></p>
            <div className="chips">
              {FLOWS.map((f) => (
                <button key={f.v} type="button" className={`chip ${flow === f.v ? "on" : ""}`} aria-pressed={flow === f.v}
                  onClick={() => setFlow(flow === f.v ? null : f.v)}>{f.t}</button>
              ))}
            </div>
          </div>
          <label className="sus-q sus-text">
            <span>อยากให้ KUI CAR ปรับหรือเพิ่มอะไร <span className="muted small">(ไม่บังคับ)</span></span>
            <textarea value={message} onChange={(e) => setMessage(e.target.value.slice(0, 1000))} rows={3}
              placeholder="เช่น อยากให้มีรถรุ่นนี้ หรือส่วนไหนที่งง" />
            <span className="muted small sus-count num">{message.length}/1000</span>
          </label>
        </section>

        <div className="panel sus-submit">
          <label className={`sus-consent ${tried && !consent ? "miss" : ""}`} id="sus-consent">
            <input type="checkbox" checked={consent} onChange={(e) => setConsent(e.target.checked)} />
            <span>ฉันยินยอมให้ใช้คำตอบนี้เพื่อการศึกษา (ไม่เก็บชื่อ อีเมล หรือข้อมูลที่ระบุตัวตน)</span>
          </label>
          {error && <p className="alert">{error}</p>}
          <div className="sus-bar">
            <span className="muted small num">ตอบแล้ว {answered}/{TOTAL} ข้อ</span>
            <button type="submit" className="btn btn-primary" disabled={sending}>
              {sending ? "กำลังส่ง…" : "ส่งแบบสอบถาม"}
            </button>
          </div>
          {tried && !complete && <p className="sus-err">ยังตอบไม่ครบ {TOTAL - answered > 0 ? `${TOTAL - answered} ข้อ` : ""}{!consent ? " และยังไม่ได้กดยินยอม" : ""}</p>}
        </div>
      </form>
    </div>
  );
}
