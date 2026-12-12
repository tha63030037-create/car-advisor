"use client";

/**
 * /chat — Optional AI Car Companion ("ตัวเสริม" separated from the 5-step guided advisor flow).
 * Reads the buyer's saved criteria from sessionStorage when available, answers open questions
 * with GraphRAG [S#] sources and graph paths, and links back to the main advisor/compare flow.
 */
import React, { useEffect, useRef, useState } from "react";
import Link from "next/link";
import {
  baht, GraphPath, GraphSource, loadLastCriteria, postJSON, SOURCE_KIND_TH,
} from "../lib/api";

type Msg = {
  kind: "bot" | "user";
  text: string;
  links?: { label: string; url: string }[];
  sources?: GraphSource[];
  paths?: GraphPath[];
};

const START_CHIPS = [
  "EV กับไฮบริดเลือกอะไรดี?",
  "รถคันแรกควรดูอะไรบ้าง?",
  "Corolla Cross กับ HR-V ต่างกันยังไง?",
  "มีลูก 2 คน ขับในเมือง แนะนำรุ่นไหนดี?",
];

const CONTEXT_CHIPS = [
  "เปรียบเทียบตัวเลือกยอดนิยมในงบนี้ให้หน่อย",
  "ไปโชว์รูมควรถามเซลส์เรื่องอะไรบ้าง?",
  "ค่าใช้จ่ายต่อเดือนกับค่าบำรุงรักษาประมาณเท่าไร?",
];

export default function ChatPage() {
  const [msgs, setMsgs] = useState<Msg[]>([]);
  const [input, setInput] = useState("");
  const [busy, setBusy] = useState(false);
  const [engine, setEngine] = useState("");
  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  const [savedCriteria, setSavedCriteria] = useState<any | null>(null);
  const [quick, setQuick] = useState<string[]>(START_CHIPS);
  const streamRef = useRef<HTMLDivElement | null>(null);
  const autoAsked = useRef(false);

  useEffect(() => {
    const c = loadLastCriteria();
    if (c) {
      setSavedCriteria(c);
      setQuick(CONTEXT_CHIPS);
    }
    const q = new URLSearchParams(window.location.search).get("q");
    if (q && q.trim() && !autoAsked.current) {
      autoAsked.current = true;
      askQuestion(q.trim(), c);
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  useEffect(() => {
    const st = streamRef.current;
    if (!st || (msgs.length === 0 && !busy)) return;
    st.scrollTo({ top: st.scrollHeight, behavior: "smooth" });
  }, [msgs, busy]);

  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  const apiCriteria = (c: any | null) => {
    if (!c) return undefined;
    const { _ui: _ignored, ...rest } = c;
    void _ignored;
    return rest.budget ? rest : undefined;
  };

  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  const askQuestion = async (text: string, criteriaOverride?: any) => {
    const t = text.trim();
    if (!t || busy) return;
    const activeCrit = criteriaOverride !== undefined ? criteriaOverride : savedCriteria;
    const history = [
      ...msgs.map((m) => ({ role: m.kind === "user" ? "user" : "assistant", content: m.text })),
      { role: "user", content: t },
    ];
    setMsgs((cur) => [...cur, { kind: "user", text: t }]);
    setInput("");
    setQuick([]);
    setBusy(true);
    try {
      const hasContext = !!apiCriteria(activeCrit);
      const asked = hasContext
        ? ["budget", "income", "stretch", "usage", "design", "fuel", "brand", "priorities"].flatMap((x) => [x, x])
        : [];
      // eslint-disable-next-line @typescript-eslint/no-explicit-any
      const r: any = await postJSON("/api/chat", {
        messages: history.slice(-12),
        criteria: apiCriteria(activeCrit) || {},
        asked,
        intent: hasContext ? "refine" : "consult",
      });
      setEngine(r.engine || "");
      setMsgs((cur) => [
        ...cur,
        {
          kind: "bot",
          text: r.reply,
          links: Array.isArray(r.links) && r.links.length ? r.links : undefined,
          sources: Array.isArray(r.sources) && r.sources.length ? r.sources : undefined,
          paths: Array.isArray(r.graph_paths) && r.graph_paths.length ? r.graph_paths : undefined,
        },
      ]);
      setQuick(
        Array.isArray(r.quick_replies) && r.quick_replies.length
          ? r.quick_replies.slice(0, 4)
          : (hasContext ? CONTEXT_CHIPS : START_CHIPS),
      );
    } catch {
      setMsgs((cur) => [...cur, { kind: "bot", text: "ขอโทษครับ ตอนนี้รูมตอบไม่ได้ ลองพิมพ์ใหม่อีกครั้งนะครับ" }]);
      setQuick(START_CHIPS);
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="chat-page">
      <div className="chat-shell">
        <header className="ch-head">
          {/* eslint-disable-next-line @next/next/no-img-element */}
          <img src="/mascot/room-avatar.png" alt="น้องรูม" className="ch-av" />
          <div className="ch-title">
            <b>คุยกับน้องรูม (VROOMI) · ผู้ช่วยเสริม AI</b>
            <span>{busy ? "กำลังค้นข้อมูลจาก 263 รุ่น…" : "ถามเรื่องสเปก ราคา ปัญหา Pantip และคำแนะนำได้ตลอด"}</span>
          </div>
          <div className="ch-acts">
            <Link href="/advisor" className="ch-main-btn">🎯 ตอบ 5 ข้อแนะนำรถ</Link>
            <Link href="/compare" className="ch-sec-btn">⚖️ เทียบรถ</Link>
          </div>
        </header>

        {savedCriteria?.budget && (
          <div className="ch-ctx">
            <span>📌 ใช้งบจากโจทย์ล่าสุดของคุณ: <b>{baht(savedCriteria.budget)} บาท</b></span>
            <Link href="/advisor">กลับไปแก้โจทย์ 5 ข้อ →</Link>
          </div>
        )}

        <div className="ch-stream" ref={streamRef} aria-live="polite">
          <div className="ch-row bot">
            {/* eslint-disable-next-line @next/next/no-img-element */}
            <img src="/mascot/room-avatar.png" alt="" className="av" />
            <div className="bubble">
              หวัดดีครับ ผมรูม (VROOMI) 👋 หน้านี้เป็นโหมดคุยปรึกษาอิสระ ถามเรื่องรถรุ่นไหน ค่าน้ำมัน/ไฟ ผลชน หรือเสียงผู้ใช้ใน Pantip ได้เลยครับ
              ถ้าอยากจัดอันดับรถเป็นขั้นตอน กดปุ่ม <b>“🎯 ตอบ 5 ข้อแนะนำรถ”</b> ด้านบนได้ทันทีครับ
            </div>
          </div>

          {msgs.map((m, i) => (
            <div key={i} className={`ch-row ${m.kind}`}>
              {m.kind === "bot" && (
                // eslint-disable-next-line @next/next/no-img-element
                <img src="/mascot/room-avatar.png" alt="" className="av" />
              )}
              <div className="bubble">
                {m.text}
                {m.links && (
                  <div className="blinks">
                    {m.links.map((l, j) =>
                      l.url.startsWith("http")
                        ? <a key={j} href={l.url} target="_blank" rel="noopener noreferrer">🌐 {l.label}</a>
                        : <Link key={j} href={l.url}>📄 {l.label}</Link>,
                    )}
                  </div>
                )}
                {m.paths && m.paths.length > 0 && (
                  <details className="gsrc">
                    <summary>ทำไมรูมตอบแบบนี้ (เส้นทางในกราฟ)</summary>
                    <ul>
                      {m.paths.slice(0, 6).map((p, j) => (
                        <li key={j}>
                          {p.need_label} → {p.attribute_label} ({Math.round(p.weight * 100)}%) → {p.car}: {p.value || "ไม่มีข้อมูล"}
                          {p.estimated ? " (ค่าประมาณ)" : ""}
                          {p.source ? ` [${p.source}]` : ""}
                        </li>
                      ))}
                    </ul>
                  </details>
                )}
                {m.sources && m.sources.length > 0 && (
                  <details className="gsrc">
                    <summary>ที่มา ({m.sources.length})</summary>
                    <ol>
                      {m.sources.map((s) => (
                        <li key={s.id}>
                          <b>[{s.id}]</b> <span className="gk">{SOURCE_KIND_TH[s.source_kind] || s.source_kind}</span> {s.text}
                          {s.estimated ? " (ค่าประมาณ)" : ""}
                          {s.url && <> · <a href={s.url} target="_blank" rel="noopener noreferrer">เปิดลิงก์ ↗</a></>}
                        </li>
                      ))}
                    </ol>
                  </details>
                )}
              </div>
            </div>
          ))}

          {busy && (
            <div className="ch-row bot">
              <div className="bubble typing"><span /><span /><span /></div>
            </div>
          )}
        </div>

        {quick.length > 0 && !busy && (
          <div className="ch-quick">
            {quick.map((q) => (
              <button key={q} type="button" onClick={() => askQuestion(q)}>{q}</button>
            ))}
          </div>
        )}

        <form className="ch-ask" onSubmit={(e) => { e.preventDefault(); askQuestion(input); }}>
          <input
            value={input}
            onChange={(e) => setInput(e.target.value)}
            maxLength={500}
            aria-label="ถามน้องรูม AI"
            placeholder="พิมพ์ถามน้องรูม เช่น BYD Atto 3 กับ Deepal S07 คันไหนลุยน้ำดีกว่า..."
          />
          <button type="submit" disabled={busy || !input.trim()}>ส่ง</button>
        </form>
        {engine === "rules" && <p className="tiny center">โหมดอ่านคำสำคัญ (ไม่ได้เชื่อม LLM)</p>}
      </div>

      <style jsx global>{`
        .chat-page {
          min-height: calc(100vh - 64px);
          background: linear-gradient(180deg, #f7f3ff 0%, #f6f8fb 45%);
          padding: 18px 12px 32px;
          color: #0b1b3b;
        }
        .chat-page .chat-shell {
          max-width: 860px;
          margin: 0 auto;
          background: #fff;
          border: 1px solid #e6e8ef;
          border-radius: 24px;
          box-shadow: 0 12px 32px rgba(11, 27, 59, 0.08);
          display: flex;
          flex-direction: column;
          height: calc(100vh - 104px);
          min-height: 560px;
          overflow: hidden;
        }
        .chat-page .ch-head {
          display: flex;
          align-items: center;
          gap: 10px;
          padding: 12px 16px;
          background: linear-gradient(110deg, #0b1b3b, #5a00d6 72%, #8b3dff);
          color: #fff;
          flex-wrap: wrap;
        }
        .chat-page .ch-av { width: 40px; height: 40px; border-radius: 50%; background: #fff; }
        .chat-page .ch-title { flex: 1; min-width: 200px; display: grid; line-height: 1.25; }
        .chat-page .ch-title b { font-size: 16px; }
        .chat-page .ch-title span { font-size: 12px; opacity: 0.88; }
        .chat-page .ch-acts { display: flex; gap: 6px; flex-wrap: wrap; }
        .chat-page .ch-main-btn,
        .chat-page .ch-sec-btn {
          border-radius: 999px;
          padding: 7px 14px;
          font-size: 13px;
          font-weight: 700;
          text-decoration: none;
          color: #fff;
          display: inline-flex;
          align-items: center;
        }
        .chat-page .ch-main-btn { background: rgba(255, 255, 255, 0.24); }
        .chat-page .ch-sec-btn { background: rgba(255, 255, 255, 0.14); font-weight: 600; }
        .chat-page .ch-main-btn:hover,
        .chat-page .ch-sec-btn:hover { background: rgba(255, 255, 255, 0.34); }
        .chat-page .ch-ctx {
          padding: 8px 16px;
          background: #f3ecff;
          border-bottom: 1px solid #e2d6ff;
          font-size: 13px;
          display: flex;
          justify-content: space-between;
          align-items: center;
          gap: 8px;
          flex-wrap: wrap;
        }
        .chat-page .ch-ctx a { color: #5a00d6; font-weight: 700; text-decoration: none; }
        .chat-page .ch-stream {
          flex: 1;
          overflow-y: auto;
          padding: 18px 16px 10px;
          display: flex;
          flex-direction: column;
          gap: 10px;
          background: #fbfafe;
        }
        .chat-page .ch-row { display: flex; gap: 8px; align-items: flex-end; max-width: 100%; }
        .chat-page .ch-row.user { justify-content: flex-end; }
        .chat-page .av { width: 30px; height: 30px; border-radius: 50%; flex-shrink: 0; }
        .chat-page .bubble {
          padding: 10px 14px;
          border-radius: 18px;
          max-width: min(620px, 86%);
          font-size: 15px;
          line-height: 1.55;
          white-space: pre-wrap;
        }
        .chat-page .ch-row.bot .bubble { background: #fff; border: 1px solid #e6e8ef; border-bottom-left-radius: 6px; }
        .chat-page .ch-row.user .bubble { background: linear-gradient(110deg, #5a00d6, #8b3dff); color: #fff; border-bottom-right-radius: 6px; }
        .chat-page .blinks { display: flex; flex-wrap: wrap; gap: 6px; margin-top: 8px; }
        .chat-page .blinks a {
          font-size: 13px; padding: 4px 10px; border-radius: 999px;
          background: #f3ecff; color: #5a00d6; text-decoration: none; font-weight: 600;
        }
        .chat-page .gsrc { margin-top: 8px; font-size: 12.5px; color: #64748b; }
        .chat-page .gsrc summary { cursor: pointer; font-weight: 600; color: #5a00d6; }
        .chat-page .gsrc ol, .chat-page .gsrc ul { margin: 6px 0 0; padding-left: 18px; display: grid; gap: 4px; }
        .chat-page .gsrc a { color: #5a00d6; }
        .chat-page .gk { display: inline-block; padding: 0 6px; border-radius: 6px; background: #f3ecff; font-size: 11.5px; }
        .chat-page .typing { display: inline-flex; gap: 4px; }
        .chat-page .typing span { width: 7px; height: 7px; border-radius: 50%; background: #b8a6e8; animation: chBlink 1s infinite; }
        .chat-page .typing span:nth-child(2) { animation-delay: 0.2s; }
        .chat-page .typing span:nth-child(3) { animation-delay: 0.4s; }
        @keyframes chBlink { 50% { opacity: 0.3; } }
        .chat-page .ch-quick { display: flex; gap: 6px; overflow-x: auto; padding: 8px 12px 0; border-top: 1px solid #e6e8ef; }
        .chat-page .ch-quick button {
          flex-shrink: 0; border: 1.5px solid #d9ccff; background: #fff; color: #5a00d6;
          border-radius: 999px; padding: 7px 12px; font: inherit; font-size: 13px; font-weight: 600; cursor: pointer;
        }
        .chat-page .ch-ask { display: flex; gap: 8px; padding: 10px 12px 12px; }
        .chat-page .ch-ask input {
          flex: 1; min-height: 44px; border: 1.5px solid #e6e8ef; border-radius: 999px;
          padding: 0 16px; font: inherit; font-size: 15px;
        }
        .chat-page .ch-ask input:focus { outline: 2px solid #8b3dff; border-color: transparent; }
        .chat-page .ch-ask button {
          border: 0; background: #5a00d6; color: #fff; border-radius: 999px;
          padding: 0 20px; font: inherit; font-weight: 700; cursor: pointer;
        }
        .chat-page .ch-ask button:disabled { opacity: 0.4; }
        .chat-page .tiny.center { font-size: 12px; color: #64748b; text-align: center; margin: 0 0 8px; }
        @media (max-width: 700px) {
          .chat-page { padding: 8px 6px 20px; }
          .chat-page .chat-shell { height: calc(100vh - 82px); border-radius: 18px; }
        }
      `}</style>
    </div>
  );
}
