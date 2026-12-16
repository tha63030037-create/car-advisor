"use client";

/**
 * Floating VROOMI AI Chat Widget (bottom-right corner across the site).
 * Pure casual/conversational AI car companion ("ตัวเสริม"), strictly separated
 * from the 5-step /advisor flow and its stored criteria.
 */
import Link from "next/link";
import { usePathname } from "next/navigation";
import React, { useCallback, useEffect, useRef, useState } from "react";
import { chatText } from "../lib/chatText";
import {
  GraphPath,
  GraphSource,
  postJSON,
  SOURCE_KIND_TH,
  useCompare,
} from "../lib/api";

type Msg = {
  kind: "bot" | "user";
  text: string;
  links?: { label: string; url: string }[];
  sources?: GraphSource[];
  paths?: GraphPath[];
};

const STORAGE_KEY = "kuicar:floating-chat";
const MAX_STORED_MSGS = 30;

const STARTER_CHIPS = [
  "EV กับไฮบริดเลือกอะไรดี?",
  "รถคันแรกควรดูอะไรบ้าง?",
  "Corolla Cross กับ HR-V ต่างกันยังไง?",
  "ไปโชว์รูมควรถามเซลส์เรื่องอะไรดี?",
];

// asked on a car page (/car/12): Roomi gets the car's id, so "คันนี้" means this car
const CAR_PAGE_CHIPS = ["คันนี้เหมาะกับใคร?", "คันนี้มีเรื่องที่คนใช้บ่นไหม?", "ไปโชว์รูมควรถามอะไรเรื่องคันนี้?"];

export default function FloatingRoomChat() {
  const path = usePathname() || "";
  const pageCarMatch = path.match(/^\/car\/(\d+)/);
  const pageCarId = pageCarMatch ? Number(pageCarMatch[1]) : null;
  const cmp = useCompare();

  const [open, setOpen] = useState(false);
  const [msgs, setMsgs] = useState<Msg[]>([]);
  const [hydrated, setHydrated] = useState(false);
  const [input, setInput] = useState("");
  const [busy, setBusy] = useState(false);
  const [quickChips, setQuickChips] = useState<string[]>(STARTER_CHIPS);
  const [hasAdvisorTray, setHasAdvisorTray] = useState(false);

  const streamRef = useRef<HTMLDivElement | null>(null);
  const inputRef = useRef<HTMLInputElement | null>(null);

  const hidden = path.startsWith("/chat") || path.startsWith("/admin") || path.startsWith("/feedback");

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

  const askQuestion = useCallback(
    async (text: string) => {
      const t = text.trim();
      if (!t || busy) return;
      const history = [
        ...msgs.map((m) => ({ role: m.kind === "user" ? "user" : "assistant", content: m.text })),
        { role: "user", content: t },
      ];
      setMsgs((cur) => [...cur, { kind: "user", text: t }]);
      setInput("");
      setQuickChips([]);
      setBusy(true);
      try {
        // Strictly standalone consult chat — never inject /advisor criteria
        // eslint-disable-next-line @typescript-eslint/no-explicit-any
        const r: any = await postJSON("/api/chat", {
          messages: history.slice(-12),
          criteria: {},
          asked: [],
          intent: "consult",
          page_car_id: pageCarId,
        });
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
        setQuickChips(
          Array.isArray(r.quick_replies) && r.quick_replies.length
            ? r.quick_replies.slice(0, 3)
            : [],
        );
      } catch {
        setMsgs((cur) => [
          ...cur,
          { kind: "bot", text: "ขอโทษครับ ตอนนี้รูมตอบไม่ได้ ลองพิมพ์ใหม่อีกครั้งนะครับ" },
        ]);
        setQuickChips(STARTER_CHIPS);
      } finally {
        setBusy(false);
      }
    },
    [busy, msgs, pageCarId],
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
    setQuickChips(STARTER_CHIPS);
    try {
      window.sessionStorage.removeItem(STORAGE_KEY);
    } catch {
      /* ignore */
    }
  };

  if (hidden) return null;

  const hasGlobalTray = cmp.ids.length > 0 && !path.startsWith("/compare") && !path.startsWith("/advisor");
  const raised = hasGlobalTray || hasAdvisorTray;
  const starter = pageCarId !== null ? CAR_PAGE_CHIPS : STARTER_CHIPS;
  const shownChips =
    msgs.length === 0 ? starter : quickChips.length > 0 ? quickChips : [];

  return (
    <div className={`vroomi-root${raised ? " raised" : ""}${open ? " is-open" : ""}`}>
      {open && (
        <section className="vroomi-pop" role="dialog" aria-label="คุยกับน้องรูม (VROOMI) ผู้ช่วย AI">
          <header className="vp-head">
            {/* eslint-disable-next-line @next/next/no-img-element */}
            <img src="/mascot/room-avatar.png" alt="น้องรูม" className="vp-av" width={36} height={36} />
            <div className="vp-title">
              <b>น้องรูม (VROOMI) · เพื่อนซี้คุยเรื่องรถ</b>
              <span>{busy ? "กำลังค้นข้อมูลจาก 263 รุ่น…" : "เพื่อนซี้ปรึกษาเรื่องรถใหม่ในไทย 263 รุ่น"}</span>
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

          <div className="vp-stream" ref={streamRef} aria-live="polite">
            <div className="vp-row bot">
              {/* eslint-disable-next-line @next/next/no-img-element */}
              <img src="/mascot/room-avatar.png" alt="" className="vp-mav" width={26} height={26} />
              <div className="vp-bubble">
                หวัดดีครับ ผมรูม (VROOMI) เพื่อนซี้คุยเรื่องรถ 👋 คุยเล่น ปรึกษาเรื่องรถ เช็กราคา เทียบรุ่น หรือถามปัญหาจากคนใช้จริง ทักมาคุยกันได้เต็มที่เลยครับ
              </div>
            </div>

            {msgs.map((m, i) => (
              <div key={i} className={`vp-row ${m.kind}`}>
                {m.kind === "bot" && (
                  // eslint-disable-next-line @next/next/no-img-element
                  <img src="/mascot/room-avatar.png" alt="" className="vp-mav" width={26} height={26} />
                )}
                <div className="vp-bubble">
                  {m.kind === "bot" ? chatText(m.text) : m.text}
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
                            {s.url && (
                              <>
                                {" "}
                                ·{" "}
                                <a href={s.url} target="_blank" rel="noopener noreferrer">
                                  เปิดลิงก์ ↗
                                </a>
                              </>
                            )}
                            {s.urls && s.urls.slice(1).map((u, k) => <span key={u}> · <a href={u} target="_blank" rel="noopener noreferrer">กระทู้ {k + 2} ↗</a></span>)}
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

          {shownChips.length > 0 && !busy && (
            <div className="vp-quick">
              {shownChips.map((q) => (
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
              aria-label="พิมพ์คุยกับน้องรูม AI"
              placeholder="ทักมาคุยหรือถามเรื่องรถได้เลย..."
            />
            <button type="submit" disabled={busy || !input.trim()}>
              ส่ง
            </button>
          </form>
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
          background: #171717;
          color: #fff;
          font-size: 13px;
          font-weight: 700;
          padding: 7px 14px;
          border-radius: 999px;
          border: 1px solid rgba(28,220,232, 0.45);
          box-shadow: 0 8px 22px rgba(23,23,23, 0.24);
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
          background: linear-gradient(135deg, #171717 0%, #333333 100%);
          border: 2.5px solid #ffffff;
          box-shadow: 0 10px 28px rgba(23,23,23, 0.36);
          display: grid;
          place-items: center;
          transition: transform 0.18s ease, box-shadow 0.18s ease;
        }
        .vroomi-root .vroomi-fab:hover .vf-circle {
          transform: translateY(-2px) scale(1.04);
          box-shadow: 0 14px 34px rgba(23,23,23, 0.44);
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
          background: #1CDCE8;
          border: 2px solid #171717;
          box-shadow: 0 0 8px rgba(28,220,232, 0.9);
        }

        .vroomi-root .vroomi-pop {
          width: min(384px, calc(100vw - 24px));
          height: min(540px, calc(100vh - 116px));
          background: #fff;
          border: 1.5px solid #53DDEA;
          border-radius: 22px;
          box-shadow: 0 22px 54px rgba(23,23,23, 0.24);
          display: flex;
          flex-direction: column;
          overflow: hidden;
          color: #171717;
        }
        .vroomi-root .vp-head {
          display: flex;
          align-items: center;
          gap: 10px;
          padding: 11px 12px;
          background: linear-gradient(110deg, #171717 0%, #171717 75%, #333333 100%);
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

        .vroomi-root .vp-stream {
          flex: 1;
          overflow-y: auto;
          padding: 12px;
          display: flex;
          flex-direction: column;
          gap: 9px;
          background: #FAFEFE;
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
          background: linear-gradient(110deg, #171717, #333333);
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
          background: #F0FAFB;
          color: #171717 !important;
          text-decoration: none !important;
          font-weight: 600;
        }
        .vroomi-root .vp-links a:hover {
          background: #E1F6F8;
        }
        .vroomi-root .vp-gsrc {
          margin-top: 7px;
          font-size: 11.5px;
          color: #64748b;
        }
        .vroomi-root .vp-gsrc summary {
          cursor: pointer;
          font-weight: 600;
          color: #171717;
        }
        .vroomi-root .vp-gsrc ol,
        .vroomi-root .vp-gsrc ul {
          margin: 5px 0 0;
          padding-left: 16px;
          display: grid;
          gap: 3px;
        }
        .vroomi-root .vp-gsrc a {
          color: #171717;
        }
        .vroomi-root .vp-gk {
          display: inline-block;
          padding: 0 5px;
          border-radius: 5px;
          background: #F0FAFB;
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
          background: #53DDEA;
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
          border: 1.25px solid #53DDEA;
          background: #fff;
          color: #171717;
          border-radius: 999px;
          padding: 5px 10px;
          font: inherit;
          font-size: 12px;
          font-weight: 600;
          cursor: pointer;
          white-space: nowrap;
        }
        .vroomi-root .vp-quick button:hover {
          background: #F5FCFD;
          border-color: #333333;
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
          color: #171717;
        }
        .vroomi-root .vp-ask input:focus {
          outline: 2px solid #333333;
          border-color: transparent;
        }
        .vroomi-root .vp-ask button {
          border: 0;
          background: #171717;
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

        @media (max-width: 640px) {
          .vroomi-root {
            right: 14px;
            bottom: calc(16px + env(safe-area-inset-bottom));
          }
          .vroomi-root.raised {
            bottom: calc(150px + env(safe-area-inset-bottom));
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
