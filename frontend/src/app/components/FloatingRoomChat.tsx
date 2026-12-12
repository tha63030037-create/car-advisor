"use client";

/**
 * Floating VROOMI AI Chat Widget (bottom-right corner across the site).
 * Serves as the optional AI companion ("ตัวเสริม") accessible on any page
 * without leaving the current flow. Reuses /api/chat + GraphRAG [S#] sources.
 */
import Link from "next/link";
import { usePathname } from "next/navigation";
import React, { useCallback, useEffect, useMemo, useRef, useState } from "react";
import {
  baht,
  GraphPath,
  GraphSource,
  loadLastCriteria,
  postJSON,
  SOURCE_KIND_TH,
  useCompare,
} from "../lib/api";
import { useCatalogue } from "./Site";

type Msg = {
  kind: "bot" | "user";
  text: string;
  links?: { label: string; url: string }[];
  sources?: GraphSource[];
  paths?: GraphPath[];
};

const STORAGE_KEY = "kuicar:floating-chat";
const MAX_STORED_MSGS = 30;

const DEFAULT_CHIPS = [
  "EV กับไฮบริดเลือกอะไรดี?",
  "รถคันแรกควรดูอะไรบ้าง?",
  "Corolla Cross กับ HR-V ต่างกันยังไง?",
];

export default function FloatingRoomChat() {
  const path = usePathname() || "";
  const cmp = useCompare();
  const { cars } = useCatalogue();

  const [open, setOpen] = useState(false);
  const [msgs, setMsgs] = useState<Msg[]>([]);
  const [hydrated, setHydrated] = useState(false);
  const [input, setInput] = useState("");
  const [busy, setBusy] = useState(false);
  const [engine, setEngine] = useState("");
  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  const [savedCriteria, setSavedCriteria] = useState<any | null>(null);
  const [replyChips, setReplyChips] = useState<string[] | null>(null);
  const [hasAdvisorTray, setHasAdvisorTray] = useState(false);

  const streamRef = useRef<HTMLDivElement | null>(null);
  const inputRef = useRef<HTMLInputElement | null>(null);

  const hidden = path.startsWith("/chat") || path.startsWith("/admin");

  const carMatch = path.match(/^\/car\/(\d+)/);
  const currentCarId = carMatch ? Number(carMatch[1]) : null;
  const currentCar = useMemo(
    () => (currentCarId && cars ? cars.find((c) => c.id === currentCarId) ?? null : null),
    [currentCarId, cars],
  );

  // Restore stored chat history after hydration
  useEffect(() => {
    try {
      const raw = window.sessionStorage.getItem(STORAGE_KEY);
      if (raw) {
        const parsed = JSON.parse(raw);
        if (Array.isArray(parsed)) setMsgs(parsed.slice(-MAX_STORED_MSGS));
      }
    } catch {
      /* ignore storage errors */
    }
    setHydrated(true);
  }, []);

  // Persist chat messages
  useEffect(() => {
    if (!hydrated) return;
    try {
      window.sessionStorage.setItem(STORAGE_KEY, JSON.stringify(msgs.slice(-MAX_STORED_MSGS)));
    } catch {
      /* ignore storage errors */
    }
  }, [msgs, hydrated]);

  // Refresh saved /advisor criteria whenever popup opens or route changes
  useEffect(() => {
    setSavedCriteria(loadLastCriteria());
    setReplyChips(null);
  }, [path, open]);

  // Watch for in-flow compare tray (.cmp-tray) on /advisor so FAB never overlaps it
  useEffect(() => {
    if (typeof document === "undefined" || hidden) return;
    const syncTray = () => setHasAdvisorTray(Boolean(document.querySelector(".cmp-tray")));
    syncTray();
    const obs = new MutationObserver(syncTray);
    obs.observe(document.body, { childList: true, subtree: true });
    return () => obs.disconnect();
  }, [path, hidden]);

  // Scroll stream to bottom on open or new messages
  useEffect(() => {
    if (!open) return;
    const st = streamRef.current;
    if (st) st.scrollTo({ top: st.scrollHeight, behavior: "smooth" });
  }, [msgs, busy, open]);

  // Focus input & Escape handler when open
  useEffect(() => {
    if (!open) return;
    const timer = window.setTimeout(() => inputRef.current?.focus(), 60);
    const onKey = (e: KeyboardEvent) => {
      if (e.key === "Escape") setOpen(false);
    };
    window.addEventListener("keydown", onKey);
    return () => {
      window.clearTimeout(timer);
      window.removeEventListener("keydown", onKey);
    };
  }, [open]);

  const contextChips = useMemo(() => {
    if (currentCar) {
      return [
        `${currentCar.name} มีปัญหาที่คนใช้จริงบ่นไหม?`,
        `${currentCar.name} ค่าดูแลรายปีประมาณเท่าไร?`,
        `ไปโชว์รูมดู ${currentCar.name} ควรถามอะไรบ้าง?`,
      ];
    }
    if (savedCriteria?.budget) {
      return [
        `เปรียบเทียบรุ่นเด่นในงบ ${baht(savedCriteria.budget)} บ. ให้หน่อย`,
        "ไปโชว์รูมควรถามเซลส์เรื่องอะไรบ้าง?",
        "EV กับไฮบริดเลือกอะไรดี?",
      ];
    }
    return DEFAULT_CHIPS;
  }, [currentCar, savedCriteria]);

  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  const apiCriteria = (c: any | null) => {
    if (!c) return undefined;
    const { _ui: _ignored, ...rest } = c;
    void _ignored;
    return rest.budget ? rest : undefined;
  };

  const askQuestion = useCallback(
    async (text: string) => {
      const t = text.trim();
      if (!t || busy) return;
      const activeCrit = loadLastCriteria() || savedCriteria;
      const history = [
        ...msgs.map((m) => ({ role: m.kind === "user" ? "user" : "assistant", content: m.text })),
        { role: "user", content: t },
      ];
      setMsgs((cur) => [...cur, { kind: "user", text: t }]);
      setInput("");
      setReplyChips(null);
      setBusy(true);
      try {
        const cleanCrit = apiCriteria(activeCrit);
        const hasContext = !!cleanCrit;
        const asked = hasContext
          ? ["budget", "income", "stretch", "usage", "design", "fuel", "brand", "priorities"].flatMap((x) => [x, x])
          : [];
        // eslint-disable-next-line @typescript-eslint/no-explicit-any
        const r: any = await postJSON("/api/chat", {
          messages: history.slice(-12),
          criteria: cleanCrit || {},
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
        if (Array.isArray(r.quick_replies) && r.quick_replies.length) {
          setReplyChips(r.quick_replies.slice(0, 3));
        }
      } catch {
        setMsgs((cur) => [
          ...cur,
          { kind: "bot", text: "ขอโทษครับ ตอนนี้รูมตอบไม่ได้ ลองพิมพ์ใหม่อีกครั้งนะครับ" },
        ]);
      } finally {
        setBusy(false);
      }
    },
    [busy, msgs, savedCriteria],
  );

  // Listen for custom "kuicar:open-room-chat" events from anywhere in the app
  useEffect(() => {
    const onCustomOpen = (ev: Event) => {
      const detail = (ev as CustomEvent<{ q?: string }>).detail;
      setOpen(true);
      if (detail?.q && detail.q.trim()) {
        void askQuestion(detail.q.trim());
      }
    };
    window.addEventListener("kuicar:open-room-chat", onCustomOpen);
    return () => window.removeEventListener("kuicar:open-room-chat", onCustomOpen);
  }, [askQuestion]);

  const resetChat = () => {
    setMsgs([]);
    setReplyChips(null);
    setEngine("");
    try {
      window.sessionStorage.removeItem(STORAGE_KEY);
    } catch {
      /* ignore */
    }
  };

  if (hidden) return null;

  const hasGlobalTray = cmp.ids.length > 0 && !path.startsWith("/compare") && !path.startsWith("/advisor");
  const raised = hasGlobalTray || hasAdvisorTray;
  const activeChips = replyChips ?? contextChips;

  return (
    <div className={`vroomi-root${raised ? " raised" : ""}${open ? " is-open" : ""}`}>
      {open && (
        <section className="vroomi-pop" role="dialog" aria-label="คุยกับน้องรูม (VROOMI) ผู้ช่วย AI">
          <header className="vp-head">
            {/* eslint-disable-next-line @next/next/no-img-element */}
            <img src="/mascot/room-avatar.png" alt="น้องรูม" className="vp-av" width={36} height={36} />
            <div className="vp-title">
              <b>น้องรูม (VROOMI) · ผู้ช่วย AI</b>
              <span>{busy ? "กำลังค้นข้อมูลจาก 263 รุ่น…" : "ถามสเปก ราคา ผลชน และเสียง Pantip"}</span>
            </div>
            <div className="vp-acts">
              {msgs.length > 0 && (
                <button type="button" className="vp-ibtn" onClick={resetChat} title="เริ่มบทสนทนาใหม่" aria-label="เริ่มบทสนทนาใหม่">
                  ↺
                </button>
              )}
              <Link href="/chat" className="vp-ibtn" title="เปิดเต็มจอ" aria-label="เปิดแชทเต็มจอ" onClick={() => setOpen(false)}>
                ↗
              </Link>
              <button type="button" className="vp-ibtn" onClick={() => setOpen(false)} title="ปิดหน้าต่าง" aria-label="ปิดแชทน้องรูม">
                ✕
              </button>
            </div>
          </header>

          {(currentCar || savedCriteria?.budget) && (
            <div className="vp-ctx">
              {currentCar && <span className="vp-ctag">🚗 กำลังดู: <b>{currentCar.name}</b></span>}
              {savedCriteria?.budget && (
                <span className="vp-ctag">📌 งบ <b>{baht(savedCriteria.budget)} บ.</b></span>
              )}
            </div>
          )}

          <div className="vp-stream" ref={streamRef} aria-live="polite">
            <div className="vp-row bot">
              {/* eslint-disable-next-line @next/next/no-img-element */}
              <img src="/mascot/room-avatar.png" alt="" className="vp-mav" width={26} height={26} />
              <div className="vp-bubble">
                {currentCar
                  ? `หวัดดีครับ! เห็นกำลังดู ${currentCar.name} อยู่ 🚗 ถามรูมเรื่องจุดเด่น ปัญหาจากผู้ใช้จริงใน Pantip หรือเทียบกับรุ่นอื่นได้เลยครับ`
                  : "หวัดดีครับ ผมรูม (VROOMI) 👋 ถามเรื่องรถ ค่าน้ำมัน/ไฟ ผลทดสอบชน หรือเสียงผู้ใช้จริงใน Pantip ได้ทุกหน้าเลยครับ"}
              </div>
            </div>

            {msgs.map((m, i) => (
              <div key={i} className={`vp-row ${m.kind}`}>
                {m.kind === "bot" && (
                  // eslint-disable-next-line @next/next/no-img-element
                  <img src="/mascot/room-avatar.png" alt="" className="vp-mav" width={26} height={26} />
                )}
                <div className="vp-bubble">
                  {m.text}
                  {m.links && m.links.length > 0 && (
                    <div className="vp-links">
                      {m.links.map((l, j) =>
                        l.url.startsWith("http") ? (
                          <a key={j} href={l.url} target="_blank" rel="noopener noreferrer">
                            🌐 {l.label}
                          </a>
                        ) : (
                          <Link key={j} href={l.url} onClick={() => setOpen(false)}>
                            📄 {l.label}
                          </Link>
                        ),
                      )}
                    </div>
                  )}
                  {m.paths && m.paths.length > 0 && (
                    <details className="vp-gsrc">
                      <summary>ทำไมรูมตอบแบบนี้ (เส้นทางในกราฟ)</summary>
                      <ul>
                        {m.paths.slice(0, 5).map((p, j) => (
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
                    <details className="vp-gsrc">
                      <summary>ที่มา ({m.sources.length})</summary>
                      <ol>
                        {m.sources.map((s) => (
                          <li key={s.id}>
                            <b>[{s.id}]</b> <span className="vp-gk">{SOURCE_KIND_TH[s.source_kind] || s.source_kind}</span> {s.text}
                            {s.estimated ? " (ค่าประมาณ)" : ""}
                            {s.url && (
                              <>
                                {" "}
                                ·{" "}
                                <a href={s.url} target="_blank" rel="noopener noreferrer">
                                  เปิดลิงก์ ↗
                                </a>
                              </>
                            )}
                          </li>
                        ))}
                      </ol>
                    </details>
                  )}
                </div>
              </div>
            ))}

            {busy && (
              <div className="vp-row bot">
                <div className="vp-bubble vp-typing">
                  <span />
                  <span />
                  <span />
                </div>
              </div>
            )}
          </div>

          {activeChips.length > 0 && !busy && (
            <div className="vp-quick">
              {activeChips.map((q) => (
                <button key={q} type="button" onClick={() => askQuestion(q)}>
                  {q}
                </button>
              ))}
            </div>
          )}

          <form
            className="vp-ask"
            onSubmit={(e) => {
              e.preventDefault();
              void askQuestion(input);
            }}
          >
            <input
              ref={inputRef}
              value={input}
              onChange={(e) => setInput(e.target.value)}
              maxLength={500}
              aria-label="พิมพ์ถามน้องรูม AI"
              placeholder={currentCar ? `ถามเรื่อง ${currentCar.name}...` : "ถามน้องรูมเรื่องรถ..."}
            />
            <button type="submit" disabled={busy || !input.trim()}>
              ส่ง
            </button>
          </form>
          {engine === "rules" && <p className="vp-eng">โหมดอ่านคำสำคัญ (ไม่ได้เชื่อม LLM)</p>}
        </section>
      )}

      <button
        type="button"
        className="vroomi-fab"
        onClick={() => setOpen((v) => !v)}
        aria-expanded={open}
        aria-label={open ? "ปิดหน้าต่างน้องรูม AI" : "เปิดแชทถามน้องรูม AI"}
      >
        {!open && <span className="vf-pill">ถามน้องรูม AI</span>}
        <span className="vf-circle">
          {open ? (
            <span className="vf-x" aria-hidden>✕</span>
          ) : (
            // eslint-disable-next-line @next/next/no-img-element
            <img src="/mascot/room-avatar.png" alt="" className="vf-av" width={46} height={46} />
          )}
          <span className="vf-dot" aria-hidden />
        </span>
      </button>

      <style jsx global>{`
        .vroomi-root {
          --vf-bottom: calc(20px + env(safe-area-inset-bottom));
          position: fixed;
          right: 20px;
          bottom: var(--vf-bottom);
          z-index: 62;
          display: flex;
          flex-direction: column;
          align-items: flex-end;
          gap: 12px;
          transition: bottom 0.2s ease;
          pointer-events: none;
        }
        .vroomi-root.raised {
          --vf-bottom: calc(92px + env(safe-area-inset-bottom));
        }
        .vroomi-root > * {
          pointer-events: auto;
        }

        .vroomi-root .vroomi-fab {
          border: 0;
          background: transparent;
          padding: 0;
          display: inline-flex;
          align-items: center;
          gap: 10px;
          cursor: pointer;
          font-family: inherit;
        }
        .vroomi-root .vf-pill {
          background: #0b1b3b;
          color: #fff;
          font-size: 13px;
          font-weight: 700;
          padding: 7px 14px;
          border-radius: 999px;
          border: 1px solid rgba(139, 61, 255, 0.45);
          box-shadow: 0 8px 22px rgba(11, 27, 59, 0.24);
          white-space: nowrap;
          transition: transform 0.15s ease, background 0.15s ease;
        }
        .vroomi-root .vroomi-fab:hover .vf-pill {
          transform: translateX(-2px);
          background: #172d5c;
        }
        .vroomi-root .vf-circle {
          position: relative;
          width: 60px;
          height: 60px;
          border-radius: 50%;
          background: linear-gradient(135deg, #5a00d6 0%, #8b3dff 100%);
          border: 2.5px solid #ffffff;
          box-shadow: 0 10px 28px rgba(90, 0, 214, 0.36);
          display: grid;
          place-items: center;
          transition: transform 0.18s ease, box-shadow 0.18s ease;
        }
        .vroomi-root .vroomi-fab:hover .vf-circle {
          transform: translateY(-2px) scale(1.04);
          box-shadow: 0 14px 34px rgba(90, 0, 214, 0.44);
        }
        .vroomi-root .vf-av {
          width: 48px;
          height: 48px;
          border-radius: 50%;
          object-fit: contain;
        }
        .vroomi-root .vf-x {
          color: #fff;
          font-size: 20px;
          font-weight: 700;
          line-height: 1;
        }
        .vroomi-root .vf-dot {
          position: absolute;
          top: 2px;
          right: 2px;
          width: 12px;
          height: 12px;
          border-radius: 50%;
          background: #00e5ff;
          border: 2px solid #0b1b3b;
          box-shadow: 0 0 8px rgba(0, 229, 255, 0.9);
        }

        .vroomi-root .vroomi-pop {
          width: min(384px, calc(100vw - 24px));
          height: min(540px, calc(100vh - 116px));
          background: #fff;
          border: 1.5px solid #d9ccff;
          border-radius: 22px;
          box-shadow: 0 22px 54px rgba(11, 27, 59, 0.24);
          display: flex;
          flex-direction: column;
          overflow: hidden;
          color: #0b1b3b;
        }
        .vroomi-root .vp-head {
          display: flex;
          align-items: center;
          gap: 10px;
          padding: 11px 12px;
          background: linear-gradient(110deg, #0b1b3b 0%, #5a00d6 75%, #8b3dff 100%);
          color: #fff;
          flex-shrink: 0;
        }
        .vroomi-root .vp-av {
          width: 36px;
          height: 36px;
          border-radius: 50%;
          background: #fff;
          flex-shrink: 0;
        }
        .vroomi-root .vp-title {
          flex: 1;
          min-width: 0;
          display: grid;
          line-height: 1.25;
        }
        .vroomi-root .vp-title b {
          font-size: 14px;
          white-space: nowrap;
          overflow: hidden;
          text-overflow: ellipsis;
        }
        .vroomi-root .vp-title span {
          font-size: 11.5px;
          opacity: 0.86;
          white-space: nowrap;
          overflow: hidden;
          text-overflow: ellipsis;
        }
        .vroomi-root .vp-acts {
          display: flex;
          align-items: center;
          gap: 5px;
          flex-shrink: 0;
        }
        .vroomi-root .vp-ibtn {
          width: 30px;
          height: 30px;
          border-radius: 50%;
          border: 0;
          background: rgba(255, 255, 255, 0.16);
          color: #fff !important;
          display: grid;
          place-items: center;
          font-size: 14px;
          font-weight: 700;
          text-decoration: none !important;
          cursor: pointer;
          transition: background 0.15s;
        }
        .vroomi-root .vp-ibtn:hover {
          background: rgba(255, 255, 255, 0.28);
        }

        .vroomi-root .vp-ctx {
          padding: 6px 12px;
          background: #f3ecff;
          border-bottom: 1px solid #e2d6ff;
          display: flex;
          flex-wrap: wrap;
          gap: 6px 12px;
          font-size: 12px;
          color: #2d3d5a;
          flex-shrink: 0;
        }
        .vroomi-root .vp-ctag b {
          color: #5a00d6;
        }

        .vroomi-root .vp-stream {
          flex: 1;
          overflow-y: auto;
          padding: 12px;
          display: flex;
          flex-direction: column;
          gap: 9px;
          background: #fbfafe;
        }
        .vroomi-root .vp-row {
          display: flex;
          gap: 7px;
          align-items: flex-end;
          max-width: 100%;
        }
        .vroomi-root .vp-row.user {
          justify-content: flex-end;
        }
        .vroomi-root .vp-mav {
          width: 26px;
          height: 26px;
          border-radius: 50%;
          flex-shrink: 0;
        }
        .vroomi-root .vp-bubble {
          padding: 9px 12px;
          border-radius: 16px;
          max-width: 86%;
          font-size: 13.5px;
          line-height: 1.5;
          white-space: pre-wrap;
          word-break: break-word;
        }
        .vroomi-root .vp-row.bot .vp-bubble {
          background: #fff;
          border: 1px solid #e6e8ef;
          border-bottom-left-radius: 5px;
        }
        .vroomi-root .vp-row.user .vp-bubble {
          background: linear-gradient(110deg, #5a00d6, #8b3dff);
          color: #fff;
          border-bottom-right-radius: 5px;
        }

        .vroomi-root .vp-links {
          display: flex;
          flex-wrap: wrap;
          gap: 5px;
          margin-top: 7px;
        }
        .vroomi-root .vp-links a {
          font-size: 12px;
          padding: 4px 9px;
          border-radius: 999px;
          background: #f3ecff;
          color: #5a00d6 !important;
          text-decoration: none !important;
          font-weight: 600;
        }
        .vroomi-root .vp-links a:hover {
          background: #e7daff;
        }
        .vroomi-root .vp-gsrc {
          margin-top: 7px;
          font-size: 11.5px;
          color: #64748b;
        }
        .vroomi-root .vp-gsrc summary {
          cursor: pointer;
          font-weight: 600;
          color: #5a00d6;
        }
        .vroomi-root .vp-gsrc ol,
        .vroomi-root .vp-gsrc ul {
          margin: 5px 0 0;
          padding-left: 16px;
          display: grid;
          gap: 3px;
        }
        .vroomi-root .vp-gsrc a {
          color: #5a00d6;
        }
        .vroomi-root .vp-gk {
          display: inline-block;
          padding: 0 5px;
          border-radius: 5px;
          background: #f3ecff;
          font-size: 11px;
        }

        .vroomi-root .vp-typing {
          display: inline-flex;
          gap: 4px;
          padding: 10px 14px;
        }
        .vroomi-root .vp-typing span {
          width: 6px;
          height: 6px;
          border-radius: 50%;
          background: #b8a6e8;
          animation: vroomiBlink 1s infinite;
        }
        .vroomi-root .vp-typing span:nth-child(2) {
          animation-delay: 0.2s;
        }
        .vroomi-root .vp-typing span:nth-child(3) {
          animation-delay: 0.4s;
        }
        @keyframes vroomiBlink {
          50% {
            opacity: 0.3;
          }
        }

        .vroomi-root .vp-quick {
          display: flex;
          gap: 6px;
          overflow-x: auto;
          padding: 7px 10px 2px;
          border-top: 1px solid #eceef4;
          background: #fff;
          flex-shrink: 0;
        }
        .vroomi-root .vp-quick button {
          flex-shrink: 0;
          border: 1.25px solid #d9ccff;
          background: #fff;
          color: #5a00d6;
          border-radius: 999px;
          padding: 5px 10px;
          font: inherit;
          font-size: 12px;
          font-weight: 600;
          cursor: pointer;
          white-space: nowrap;
        }
        .vroomi-root .vp-quick button:hover {
          background: #f7f3ff;
          border-color: #8b3dff;
        }

        .vroomi-root .vp-ask {
          display: flex;
          gap: 6px;
          padding: 8px 10px 10px;
          background: #fff;
          border-top: 1px solid #f0f2f6;
          flex-shrink: 0;
        }
        .vroomi-root .vp-ask input {
          flex: 1;
          min-height: 40px;
          border: 1.5px solid #e6e8ef;
          border-radius: 999px;
          padding: 0 14px;
          font: inherit;
          font-size: 13.5px;
          color: #0b1b3b;
        }
        .vroomi-root .vp-ask input:focus {
          outline: 2px solid #8b3dff;
          border-color: transparent;
        }
        .vroomi-root .vp-ask button {
          border: 0;
          background: #5a00d6;
          color: #fff;
          border-radius: 999px;
          padding: 0 16px;
          min-height: 40px;
          font: inherit;
          font-size: 13.5px;
          font-weight: 700;
          cursor: pointer;
        }
        .vroomi-root .vp-ask button:disabled {
          opacity: 0.4;
          cursor: default;
        }
        .vroomi-root .vp-eng {
          font-size: 11px;
          color: #64748b;
          text-align: center;
          margin: 0 0 6px;
          background: #fff;
        }

        @media (max-width: 640px) {
          .vroomi-root {
            right: 14px;
            bottom: calc(16px + env(safe-area-inset-bottom));
          }
          .vroomi-root.raised {
            bottom: calc(88px + env(safe-area-inset-bottom));
          }
          .vroomi-root .vf-pill {
            display: none;
          }
          .vroomi-root .vf-circle {
            width: 56px;
            height: 56px;
          }
          .vroomi-root .vf-av {
            width: 44px;
            height: 44px;
          }
        }

        @media (max-width: 520px) {
          .vroomi-root.is-open {
            left: 8px;
            right: 8px;
            bottom: calc(8px + env(safe-area-inset-bottom));
            align-items: stretch;
          }
          .vroomi-root.is-open .vroomi-pop {
            width: 100%;
            height: min(78vh, 560px);
            border-radius: 20px;
          }
          .vroomi-root.is-open .vroomi-fab {
            display: none;
          }
        }

        @media print {
          .vroomi-root {
            display: none !important;
          }
        }
      `}</style>
    </div>
  );
}
