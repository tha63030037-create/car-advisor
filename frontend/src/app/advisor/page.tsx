"use client";

/**
 * /advisor — chat-first "จับคู่คนกับรถ" (advisor feedback 11 Dec 2026).
 * Like a dating app: a few taps about the buyer's lifestyle happen INSIDE the chat (chips, price ranges,
 * a Skip on every question, no typed numbers), then matches arrive as cards in the same chat. Each card
 * tracks the buyer's own answers back against the car's facts and shows the specs buyers actually look at.
 * After the matches the chat has a clear job: explain, compare, cost, change conditions, showroom questions.
 * A sidebar (drawer on phones) keeps every answer as tick boxes so the buyer can change them any time.
 */
import React, { useEffect, useMemo, useRef, useState } from "react";
import Link from "next/link";
import { CarPhoto, useCatalogue } from "../components/Site";
import {
  anonSessionId, baht, CARDS, CarDetail, clearLastCriteria, CRIT_COLOR, formatMissingFeature, getJSON, Key, logResultClick,
  postJSON, RecommendResponse as Resp, Result, ResultClickAction, saveLastCriteria, SearchSource, searchLogHeaders, useCompare, Zone,
} from "../lib/api";
import {
  Answers, BODY_CHOICES, budgetOf, buyerSpecs, DEFAULT_ZONES, FUEL_CHOICES, matchRows,
  POPULAR_BRANDS, QUICK_BUDGETS, STATUS_ICON, STATUS_TH, STRETCHES, USES,
} from "../lib/trackback";

/** Post-test SUS questionnaire (Google Form, owner: Thanaree) */
const SURVEY_URL = "https://docs.google.com/forms/d/e/1FAIpQLSeFlb8KdO_-gOIWddgO8DWi0PsbJsBVtLvRrRMWX6vopiq3kg/viewform";
const SURVEY_SEEN_KEY = "kuicar:survey-prompted";
const SURVEY_DELAY_MS = 60000;
const FLOWPREF_KEY = "kuicar:flow-pref-asked";

type Flow = "steps" | "chat";
const ZONES: { z: Zone; label: string }[] = [{ z: 3, label: "สำคัญที่สุด" }, { z: 2, label: "สำคัญ" }, { z: 1, label: "ไม่ค่อยสำคัญ" }];

// what the chat is for once the matches are shown (the advisor asked for a clear scope)
const SCOPE_CHIPS = [
  "ทำไมอันดับ 1 ถึงเข้ากับฉัน?",
  "อันดับ 1 กับ 2 ต่างกันยังไง?",
  "ค่าใช้จ่ายต่อเดือนจริงๆ ประมาณเท่าไร?",
  "ขอถูกกว่านี้หน่อย",
  "ไปโชว์รูมควรถามอะไรบ้าง?",
];
const CHAT_START_CHIPS = ["EV กับไฮบริดเลือกอะไรดี?", "รถคันแรกควรดูอะไรบ้าง?", "Corolla Cross กับ HR-V ต่างกันยังไง?"];

// GraphRAG evidence returned by /api/chat (backend/app/graphrag.py): the reply cites these as [S1], [S2]...
type GraphSource = { id: string; source_kind: string; text: string; url?: string | null; date?: string | null; estimated?: boolean };
type GraphPath = { need_label: string; attribute_label: string; weight: number; car: string; value?: string | null; estimated?: boolean; source?: string | null };
const SOURCE_KIND_TH: Record<string, string> = { spec_sheet: "สเปก", official_price: "ราคา", crash_test: "ผลทดสอบชน", pantip: "Pantip" };

type Msg =
  | { kind: "bot"; text: string; links?: { label: string; url: string; kind?: string }[]; sources?: GraphSource[]; paths?: GraphPath[] }
  | { kind: "user"; text: string }
  | { kind: "matches" }
  | { kind: "scope" }
  | { kind: "flowpref" };

const EMPTY: Answers = { budgetKey: null, customBudget: null, stretch: 0.15, uses: [], fuels: [], bodies: [], brands: [] };

export default function Advisor() {
  const { cars } = useCatalogue();
  const allBrands = useMemo(() => Array.from(new Set((cars || []).map((c) => c.brand))).sort((a, b) => a.localeCompare(b)), [cars]);
  const maxCarPrice = useMemo(() => (cars || []).reduce((m, c) => Math.max(m, c.price || 0), 0), [cars]);
  const sliderMax = Math.max(13000000, Math.ceil(maxCarPrice / 500000) * 500000);
  const cmp = useCompare();

  const [flow, setFlow] = useState<Flow>("steps");
  const [a, setA] = useState<Answers>(EMPTY);
  const [zones, setZones] = useState<Record<Key, Zone>>(DEFAULT_ZONES);
  const [msgs, setMsgs] = useState<Msg[]>([]);
  const [revealed, setRevealed] = useState(false);
  const [data, setData] = useState<Resp | null>(null);
  const [loading, setLoading] = useState(false);
  const [err, setErr] = useState<string | null>(null);
  const [details, setDetails] = useState<Record<number, CarDetail>>({});
  const [liked, setLiked] = useState<number[]>([]);
  const [passed, setPassed] = useState<number[]>([]);
  const [deckIdx, setDeckIdx] = useState(0);
  const [listView, setListView] = useState(false);
  const [input, setInput] = useState("");
  const [busy, setBusy] = useState(false);
  const [engine, setEngine] = useState("");
  const [quick, setQuick] = useState<string[]>([]);
  const [drawer, setDrawer] = useState(false);
  const [brandQuery, setBrandQuery] = useState("");
  const [showAllBrands, setShowAllBrands] = useState(false);
  const [flowPrefDone, setFlowPrefDone] = useState(false);
  const [openWhy, setOpenWhy] = useState<number | null>(null);
  const [customBudgetText, setCustomBudgetText] = useState("");
  const srcRef = useRef<SearchSource>("steps");
  const endRef = useRef<HTMLDivElement | null>(null);
  const streamRef = useRef<HTMLDivElement | null>(null);

  // ?mode=chat opens straight into free chat
  useEffect(() => {
    if (new URLSearchParams(window.location.search).get("mode") === "chat") startFlow("chat");
    try { if (window.localStorage.getItem(FLOWPREF_KEY)) setFlowPrefDone(true); } catch { /* ignore */ }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const budget = budgetOf(a.budgetKey);
  const customB = !budget && a.customBudget && a.customBudget >= 50000 ? a.customBudget : null;
  const hasBudget = !!budget || !!customB;
  const criteria = useMemo(() => ({
    // budget is required: null only until the buyer picks one, and nothing is ranked before that
    budget: customB || (budget ? budget.max : null),
    // null lets backend score_budget apply its [70%, 100%] band without arbitrary range cuts
    budget_min: budget ? budget.min : null,
    budget_stretch: hasBudget ? a.stretch : 0,
    payment: null, monthly_income: null,
    brand_only: [], brand_exclude: [], brand_preferred: a.brands,
    seats_min: null, fuel_only: null, fuel_exclude: [],
    fuel_preferred: a.fuels.length ? a.fuels : ["any"],
    min_ncap_stars: null,
    body_preferred: a.bodies,
    lifestyles: a.uses,
    km_per_year: 15000,
    priorities: zones,
    top_n: 10,
  }), [budget, customB, hasBudget, a, zones]);

  const weights = useMemo(() => {
    const t = CARDS.reduce((s, c) => s + zones[c.key], 0) || 1;
    return Object.fromEntries(CARDS.map((c) => [c.key, Math.round((100 * zones[c.key]) / t)])) as Record<Key, number>;
  }, [zones]);

  /* ---------------------------------------------------------- ranking */
  useEffect(() => {
    if (!revealed || !hasBudget) return;
    const t = setTimeout(async () => {
      setLoading(true); setErr(null);
      try {
        const json = await postJSON<Resp>("/api/v2/recommend", criteria, searchLogHeaders(srcRef.current));
        saveLastCriteria({ ...criteria, _ui: { answers: a, flow } });
        setData((old) => {
          const changed = !old || old.results.map((r) => r.id).join() !== json.results.map((r) => r.id).join();
          if (changed) { setDeckIdx(0); setPassed([]); }
          return json;
        });
      } catch (e) {
        setErr("ตอนนี้จัดอันดับไม่ได้ (" + (e as Error).message + ") ลองเปลี่ยนเงื่อนไข หรือรีเฟรชหน้านี้");
      } finally { setLoading(false); }
    }, 250);
    return () => clearTimeout(t);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [criteria, revealed]);

  // measured specs for the shown cars (length, ground clearance, boot, economy, crash test...)
  useEffect(() => {
    (data?.results || []).filter((r) => !details[r.id]).forEach((r) =>
      getJSON<CarDetail>(`/api/v2/cars/${r.id}`).then((d) => setDetails((m) => ({ ...m, [r.id]: d }))).catch(() => {}));
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [data]);

  // scroll inside the chat only when messages arrive (never scroll past Question 1 on initial load)
  useEffect(() => {
    if (msgs.length === 0 && !busy) return;
    const st = streamRef.current;
    if (!st) return;
    const last = msgs[msgs.length - 1];
    const deck = st.querySelector(".deck") as HTMLElement | null;
    const top = last?.kind === "scope" && deck ? deck.offsetTop - 70 : st.scrollHeight;
    st.scrollTo({ top, behavior: "smooth" });
  }, [msgs, revealed, busy]);

  /* ---------------------------------------------------------- flow */
  const say = (...m: Msg[]) => setMsgs((cur) => [...cur, ...m]);

  function startFlow(f: Flow) {
    setFlow(f);
    srcRef.current = f === "chat" ? "chat" : "steps";
    if (f === "chat") {
      say({ kind: "user", text: "💬 ขอคุยทั่วไป" }, { kind: "bot", text: "ได้เลยครับ ถามเรื่องรถได้ทุกอย่าง เช็กราคา เทียบรุ่น หรือเล่าสไตล์ชีวิตให้ฟังก็ได้ พร้อมให้จับคู่ 5 ข้อเมื่อไหร่กด 🎯 ด้านบนได้ตลอดครับ" });
      setQuick([...CHAT_START_CHIPS, "🎯 ตอบ 5 ข้อจับคู่รถ"]);
    } else {
      setQuick([]);
      say({ kind: "user", text: "🎯 เริ่มตอบ 5 ข้อจับคู่รถ" });
    }
  }

  const budgetText = (): string =>
    budget
      ? `${budget.label}${a.stretch ? ` (เกินได้ ${Math.round(a.stretch * 100)}%)` : " (ห้ามเกินงบ)"}`
      : customB
        ? `ไม่เกิน ${baht(customB)} บ.${a.stretch ? ` (เกินได้ ${Math.round(a.stretch * 100)}%)` : ""}`
        : "ยังไม่ระบุงบ";

  const allFiveSummary = (): string => {
    const join = (xs: string[]) => xs.join(", ");
    const bTxt = budgetText();
    const uTxt = a.uses.length ? join(a.uses.map((u) => USES.find((x) => x.key === u)?.label || u)) : "ทั่วไป";
    const bdTxt = a.bodies.length ? join(a.bodies.map((b) => BODY_CHOICES.find((x) => x.key === b)?.label || b)) : "ทรงไหนก็ได้";
    const fTxt = a.fuels.length ? join(a.fuels.map((f) => FUEL_CHOICES.find((x) => x.key === f)?.label || f)) : "ขุมพลังไหนก็ได้";
    const brTxt = a.brands.length ? join(a.brands) : "ไม่ยึดติดแบรนด์";
    return `งบ: ${bTxt} · ใช้งาน: ${uTxt} · ทรง: ${bdTxt} · ขุมพลัง: ${fTxt} · แบรนด์: ${brTxt}`;
  };

  const reveal = () => {
    if (!hasBudget) return; // budget is required before any ranking
    setRevealed(true);
    say({ kind: "bot", text: "ได้เลยครับ! รูมจับคู่จาก 263 รุ่นให้แล้ว คะแนนมาจากสูตรเดียวกันทุกคัน (AI ไม่ได้เดา) ปัดดูทีละคัน ❤️ ถ้าถูกใจ ✕ ถ้าไม่ใช่ หรือ 💬 ถามรูมเรื่องคันนั้นได้เลย" },
      { kind: "matches" }, { kind: "scope" });
    setQuick(SCOPE_CHIPS);
  };

  const submitAllFive = (skipAll = false) => {
    if (!hasBudget) return;
    srcRef.current = "steps";
    say({ kind: "user", text: skipAll ? `งบ: ${budgetText()} · ข้ามข้ออื่น ขอดูรถแนะนำเลย ⏭` : allFiveSummary() });
    reveal();
  };

  const restart = () => {
    clearLastCriteria();
    setFlow("steps"); setA(EMPTY); setZones(DEFAULT_ZONES); setMsgs([]); setRevealed(false);
    srcRef.current = "steps";
    setData(null); setLiked([]); setPassed([]); setDeckIdx(0); setQuick([]); setInput(""); setErr(null);
    setCustomBudgetText(""); flowPrefShown.current = false;
  };

  /* ---------------------------------------------------------- chat */
  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  const applyChatCriteria = (c: any) => {
    if (!c) return;
    if (c.budget && c.budget !== criteria.budget) {
      setCustomBudgetText(baht(Number(c.budget)));
    }
    setA((x) => {
      const n = { ...x };
      if (c.budget && c.budget !== criteria.budget) {
        n.budgetKey = null;
        n.customBudget = Number(c.budget);
      }
      if (typeof c.budget_stretch === "number" && (n.customBudget || n.budgetKey)) n.stretch = Math.min(0.2, c.budget_stretch);
      if (Array.isArray(c.lifestyles)) n.uses = c.lifestyles.filter((u: string) => USES.some((x) => x.key === u));
      if (Array.isArray(c.fuel_preferred)) n.fuels = c.fuel_preferred.filter((f: string) => f !== "any");
      if (Array.isArray(c.body_preferred)) n.bodies = c.body_preferred;
      if (Array.isArray(c.brand_preferred)) n.brands = c.brand_preferred;
      return n;
    });
    if (c.priorities) setZones({ ...DEFAULT_ZONES, ...c.priorities });
  };

  const send = async (text: string) => {
    const t = text.trim();
    if (!t || busy) return;
    if (t.startsWith("🎯")) { setQuick([]); setFlow("steps"); srcRef.current = "steps"; say({ kind: "user", text: t }); return; }
    if (t === "ไปโชว์รูมควรถามอะไรบ้าง?" && data?.results && data.results.length > 0) {
      const topCar = data.results[Math.min(deckIdx, data.results.length - 1)] || data.results[0];
      const cmpIds = liked.length >= 2 ? liked.slice(0, 3) : data.results.slice(0, 3).map((x) => x.id);
      const links: { label: string; url: string; kind?: string }[] = [
        { label: `คู่มือไปโชว์รูม & ไฟแนนซ์ 1 แผ่น (${topCar.name})`, url: `/car/${topCar.id}#prep` },
      ];
      if (cmpIds.length >= 2) {
        links.push({ label: `พิมพ์ใบเทียบไปโชว์รูม (${cmpIds.length} คัน)`, url: `/compare?ids=${cmpIds.join(",")}#showroom-guide` });
      }
      say(
        { kind: "user", text: t },
        {
          kind: "bot",
          text: `จัดให้ครับ! น้องรูมเตรียม "คู่มือไปโชว์รูม & ไฟแนนซ์ 1 แผ่น" สำหรับ ${topCar.name} ไว้ครบแล้ว ทั้งรุ่นย่อยจริง ลุยน้ำท่วม ศูนย์บริการ-รออะไหล่ แบตเตอรี่ และเช็กลิสต์คุยไฟแนนซ์ (พิมพ์ PDF ถือไปโชว์รูมได้เลย) กดเปิดด้านล่างครับ 👇`,
          links,
        },
      );
      setInput("");
      setQuick(SCOPE_CHIPS);
      return;
    }
    const history = [...msgs.filter((m) => m.kind === "user" || m.kind === "bot").map((m) => ({ role: m.kind === "user" ? "user" : "assistant", content: (m as { text: string }).text })), { role: "user", content: t }];
    say({ kind: "user", text: t });
    setInput(""); setQuick([]); setBusy(true);
    try {
      const refine = revealed;
      if (refine) srcRef.current = "refine";
      const asked = refine ? ["budget", "income", "stretch", "usage", "design", "fuel", "brand", "priorities"].flatMap((x) => [x, x]) : [];
      // eslint-disable-next-line @typescript-eslint/no-explicit-any
      const r: any = await postJSON("/api/chat", { messages: history.slice(-12), criteria, asked, intent: refine ? "refine" : "consult" });
      say({
        kind: "bot", text: r.reply,
        links: Array.isArray(r.links) && r.links.length ? r.links : undefined,
        sources: Array.isArray(r.sources) && r.sources.length ? r.sources : undefined,
        paths: Array.isArray(r.graph_paths) && r.graph_paths.length ? r.graph_paths : undefined,
      });
      setEngine(r.engine || "");
      if (refine) { applyChatCriteria(r.criteria); setQuick(r.quick_replies?.length ? r.quick_replies : SCOPE_CHIPS); }
      else setQuick(r.quick_replies?.length ? [...r.quick_replies.slice(0, 3), "🎯 ตอบ 5 ข้อจับคู่รถ"] : ["🎯 ตอบ 5 ข้อจับคู่รถ"]);
    } catch {
      say({ kind: "bot", text: "ขอโทษครับ ตอนนี้รูมตอบไม่ได้ ลองพิมพ์ใหม่อีกครั้งนะครับ" });
    } finally { setBusy(false); }
  };

  /* ---------------------------------------------------------- match actions */
  const clickResult = (r: Result, action: ResultClickAction) =>
    logResultClick({ car_id: r.id, rank: r.rank, action, source: srcRef.current, car_name: r.name, search_id: data?.search_id });
  const flowPrefShown = useRef(false);
  const askFlowPref = () => {
    if (flowPrefDone || flowPrefShown.current) return;
    flowPrefShown.current = true;
    setTimeout(() => say({ kind: "flowpref" }), 600);
  };
  const like = (r: Result) => {
    clickResult(r, "like");
    setLiked((l) => (l.includes(r.id) ? l : [...l, r.id]));
    setDeckIdx((i) => i + 1);
    askFlowPref();
  };
  const pass = (r: Result) => { clickResult(r, "pass"); setPassed((p) => [...p, r.id]); setDeckIdx((i) => i + 1); askFlowPref(); };
  const ask = (r: Result) => { clickResult(r, "ask"); send(`เล่าเรื่อง ${r.name} ให้ฟังหน่อย ทำไมถึงเข้ากับฉัน และมีข้อควรระวังอะไรบ้าง`); askFlowPref(); };
  const compareLiked = () => {
    const ids = liked.slice(0, 3);
    cmp.setAll(ids);
    ids.forEach((id) => { const r = data?.results.find((x) => x.id === id); if (r) clickResult(r, "compare"); });
    window.location.href = `/compare?ids=${ids.join(",")}`;
  };
  // also ask after a while if the buyer only looks
  useEffect(() => {
    if (!revealed || flowPrefDone) return;
    const t = setTimeout(askFlowPref, 25000);
    return () => clearTimeout(t);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [revealed, flowPrefDone]);

  const sendFlowPref = (choice: "one_by_one" | "three_main" | "chat_only" | null) => {
    setFlowPrefDone(true);
    try { window.localStorage.setItem(FLOWPREF_KEY, new Date().toISOString()); } catch { /* ignore */ }
    const answered = (hasBudget ? 1 : 0) + (a.uses.length ? 1 : 0) + (a.bodies.length || a.brands.length ? 1 : 0) + (a.fuels.length ? 1 : 0) + 1;
    const skippedCount = Math.max(0, 5 - answered);
    if (choice) {
      postJSON("/api/feedback", {
        kind: "flow_pref", session_id: anonSessionId() || "anon", choice, flow_used: flow === "chat" ? "chat" : "steps",
        answered, skipped: skippedCount, source: "advisor",
      }).catch(() => {});
    }
    say({ kind: "bot", text: choice ? "ขอบคุณมากครับ 🙏 รูมจะเอาไปปรับให้ใช้ง่ายขึ้น" : "ไม่เป็นไรครับ ดูรถต่อได้เลย" });
  };

  /* ---------------------------------------------------------- survey */
  const [surveyOpen, setSurveyOpen] = useState(false);
  const hasResults = revealed && !!data && data.results.length > 0;
  useEffect(() => {
    if (!hasResults) return;
    try { if (window.localStorage.getItem(SURVEY_SEEN_KEY)) return; } catch { /* still prompt */ }
    const t = setTimeout(() => {
      setSurveyOpen(true);
      try { window.localStorage.setItem(SURVEY_SEEN_KEY, new Date().toISOString()); } catch { /* ignore */ }
    }, SURVEY_DELAY_MS);
    return () => clearTimeout(t);
  }, [hasResults]);

  /* ---------------------------------------------------------- pieces */
  const toggle = (k: keyof Pick<Answers, "uses" | "fuels" | "bodies" | "brands">, v: string) =>
    setA((x) => ({ ...x, [k]: x[k].includes(v) ? x[k].filter((y) => y !== v) : [...x[k], v] }));

  const brandList = useMemo(() => {
    if (!showAllBrands) return [...POPULAR_BRANDS.filter((b) => !allBrands.length || allBrands.includes(b)), ...a.brands.filter((b) => !POPULAR_BRANDS.includes(b))];
    const q = brandQuery.trim().toLowerCase();
    return q ? allBrands.filter((b) => b.toLowerCase().includes(q)) : allBrands;
  }, [showAllBrands, allBrands, brandQuery, a.brands]);

  const setDirectBudget = (amount: number) => {
    setCustomBudgetText(amount ? baht(amount) : "");
    setA((x) => ({ ...x, budgetKey: null, customBudget: amount >= 50000 ? amount : null }));
  };

  const setCustomBudgetFrom = (raw: string) => {
    const n = Number(raw.replace(/[^\d]/g, "")) || 0;
    setDirectBudget(n);
  };

  const BudgetChips = () => (
    <>
      <div className="budget-box">
        <input
          type="text"
          inputMode="numeric"
          className="search cb-input"
          placeholder="พิมพ์งบ เช่น 900,000"
          value={customBudgetText}
          onChange={(e) => setCustomBudgetFrom(e.target.value)}
          aria-label="งบซื้อรถ (บาท)"
        />
        <span className="budget-unit">บาท</span>
      </div>
      <div className="budget-slider-wrap">
        <input
          type="range"
          className="budget-slider"
          min={300000}
          max={sliderMax}
          step={50000}
          value={Math.min(sliderMax, Math.max(300000, customB || 900000))}
          onChange={(e) => setDirectBudget(Number(e.target.value))}
          aria-label="เลื่อนเลือกงบซื้อรถ"
        />
        <div className="budget-scale">
          <span>3 แสน</span><span>3 ล้าน</span><span>6 ล้าน</span><span>10 ล้าน</span><span>{Math.round(sliderMax / 1000000)} ล้าน</span>
        </div>
      </div>
      <div className="sub">หรือแตะตัวเลขยอดนิยม</div>
      <div className="chips">
        {QUICK_BUDGETS.map((q) => (
          <button
            key={q.v}
            type="button"
            className={`chip ${customB === q.v ? "on" : ""}`}
            onClick={() => setDirectBudget(q.v)}
          >
            {q.label}
          </button>
        ))}
      </div>
      <div className="sub">ยอมเกินงบได้แค่ไหน</div>
      <div className="chips">
        {STRETCHES.map((s) => (
          <button key={s.v} type="button" className={`chip sm ${a.stretch === s.v ? "on" : ""}`} onClick={() => setA((x) => ({ ...x, stretch: s.v }))}>{s.label}</button>
        ))}
      </div>
    </>
  );
  const UseChips = () => (
    <div className="chips">
      {USES.map((u) => <button key={u.key} type="button" className={`chip ${a.uses.includes(u.key) ? "on" : ""}`} onClick={() => toggle("uses", u.key)}>{u.icon} {u.label}</button>)}
    </div>
  );
  const FuelChips = () => (
    <div className="chips">
      {FUEL_CHOICES.map((f) => <button key={f.key} type="button" className={`chip ${a.fuels.includes(f.key) ? "on" : ""}`} onClick={() => toggle("fuels", f.key)}>{f.icon} {f.label}</button>)}
      <button type="button" className={`chip ${a.fuels.length === 0 ? "on" : ""}`} onClick={() => setA((x) => ({ ...x, fuels: [] }))}>อะไรก็ได้</button>
    </div>
  );
  const BodyChips = () => (
    <div className="chips">
      {BODY_CHOICES.map((b) => <button key={b.key} type="button" className={`chip ${a.bodies.includes(b.key) ? "on" : ""}`} onClick={() => toggle("bodies", b.key)}>{b.label}</button>)}
      <button type="button" className={`chip ${a.bodies.length === 0 ? "on" : ""}`} onClick={() => setA((x) => ({ ...x, bodies: [] }))}>ทรงไหนก็ได้</button>
    </div>
  );
  const BrandChips = () => (
    <>
      <div className="chips">
        {brandList.map((b) => <button key={b} type="button" className={`chip ${a.brands.includes(b) ? "on" : ""}`} onClick={() => toggle("brands", b)}>{b}</button>)}
        <button type="button" className={`chip ${a.brands.length === 0 ? "on" : ""}`} onClick={() => setA((x) => ({ ...x, brands: [] }))}>ไม่ยึดติดแบรนด์</button>
        {!showAllBrands && allBrands.length > POPULAR_BRANDS.length && (
          <button type="button" className="chip more" onClick={() => setShowAllBrands(true)}>+ ดูทั้งหมด {allBrands.length} แบรนด์</button>
        )}
      </div>
      {showAllBrands && <input className="search" placeholder="ค้นหาแบรนด์ เช่น Subaru" value={brandQuery} onChange={(e) => setBrandQuery(e.target.value)} />}
    </>
  );
  const WeightPicker = () => (
    <div className="weights">
      {CARDS.map((c) => (
        <div key={c.key} className="wrow">
          <span>{c.icon} {c.label} <b style={{ color: CRIT_COLOR[c.key] }}>{weights[c.key]}%</b></span>
          <span className="seg">
            {ZONES.map(({ z, label }) => (
              <button key={z} type="button" title={label} className={zones[c.key] === z ? "on" : ""}
                style={zones[c.key] === z ? { background: CRIT_COLOR[c.key], borderColor: CRIT_COLOR[c.key] } : undefined}
                onClick={() => setZones({ ...zones, [c.key]: z })}>{z}</button>
            ))}
          </span>
        </div>
      ))}
      <p className="tiny">3 = สำคัญที่สุด · 2 = สำคัญ · 1 = ไม่ค่อยสำคัญ</p>
    </div>
  );

  const AllFiveCard = () => (
    <div className="qcard all5" aria-label="คำถาม 5 ข้อในแชท">
      <div className="qhead">
        <span>ตอบรวดเดียว 5 ข้อ (ข้อ 1 งบต้องเลือก ข้ออื่นไม่แน่ใจข้ามได้)</span>
        <span className="dots">{[1, 2, 3, 4, 5].map((n) => <i key={n} className={
          (n === 1 && hasBudget) || (n === 2 && a.uses.length > 0) || (n === 3 && (a.bodies.length > 0 || a.brands.length > 0)) || (n === 4 && a.fuels.length > 0) || n === 5
            ? "done" : ""
        } />)}</span>
      </div>

      <div className="qsec">
        <div className="qsec-h"><span>1. งบซื้อรถ</span><small>จำเป็น · พิมพ์งบ เลื่อนแถบ หรือแตะเลขเร็ว</small></div>
        {BudgetChips()}
      </div>

      <div className="qsec">
        <div className="qsec-h"><span>2. การใช้งานหลัก (7 โดเมน)</span><small>เลือกได้หลายข้อ</small></div>
        {UseChips()}
      </div>

      <div className="qsec">
        <div className="qsec-h"><span>3. ทรงรถและแบรนด์ที่ชอบ</span><small>ไม่บังคับ · ไม่ตัดรุ่นอื่น</small></div>
        <div className="sub" style={{ marginTop: 2 }}>ทรงรถ</div>
        {BodyChips()}
        <div className="sub">แบรนด์</div>
        {BrandChips()}
      </div>

      <div className="qsec">
        <div className="qsec-h"><span>4. ขุมพลังที่อยากได้</span><small>เลือกได้หลายแบบ หรืออะไรก็ได้</small></div>
        {FuelChips()}
      </div>

      <div className="qsec">
        <div className="qsec-h"><span>5. น้ำหนักความสำคัญ 5 ด้าน</span><small>แตะ 1–3 หรือใช้ค่าตั้งต้น</small></div>
        {WeightPicker()}
      </div>

      <div className="qacts all5-acts">
        <span className="tiny">
          {hasBudget ? "พร้อมจับคู่แล้ว · กดดูรถได้เลย" : "เลือกงบก่อน (ข้อ 1) แล้วค่อยกดดูรถ"}
        </span>
        <div className="qacts-r">
          <button type="button" className="skip" disabled={!hasBudget} onClick={() => submitAllFive(true)}>ข้ามข้ออื่นไปดูรถ ⏭</button>
          <button type="button" className="go" disabled={!hasBudget} onClick={() => submitAllFive(false)}>
            🎯 จับคู่รถให้เลย ❤️
          </button>
        </div>
      </div>
    </div>
  );

  /* ---------------------------------------------------------- match card */
  const results = data?.results || [];
  const MatchCard = ({ r }: { r: Result }) => {
    const d = details[r.id];
    const rows = matchRows(a, r, d, r);
    const specs = buyerSpecs(r, d, r.annual_cost);
    const okCount = rows.filter((x) => x.status === "ok").length;
    const asked = rows.filter((x) => x.status !== "na").length;
    const cons = [
      ...r.lifestyle_detail.flatMap((l) => l.missing.map(formatMissingFeature)),
      ...(r.safety_warning ? [`⚠️ ${r.safety_warning}`] : []),
    ];
    const why = openWhy === r.id;
    const setWhy = (v: boolean) => setOpenWhy(v ? r.id : null);
    return (
      <article className="mcard">
        <Link href={`/car/${r.id}`} className="mphoto" onClick={() => clickResult(r, "detail")}>
          <CarPhoto photo={r.photo} alt={r.name} className="mimg" />
          <span className="mrank">#{r.rank}</span>
          <span className="mscore"><b>{Math.round(r.score)}%</b><small>เข้ากัน</small></span>
          {liked.includes(r.id) && <span className="mliked">❤️ ถูกใจแล้ว</span>}
        </Link>
        <div className="mbody">
          <div className="mname">
            <Link href={`/car/${r.id}`} onClick={() => clickResult(r, "detail")}>{r.name}</Link>
            <span className="mprice">{baht(r.price)} บาท</span>
          </div>
          {(r.price_score != null || r.fit_score != null) && (
            <div className="split">
              {r.price_score != null && <span>💰 ด้านราคา <b>{Math.round(r.price_score)}</b>/100</span>}
              {r.fit_score != null && <span>🧩 ด้านการใช้งานและสเปก <b>{Math.round(r.fit_score)}</b>/100</span>}
            </div>
          )}

          <h4>ตรงกับที่คุณบอก {asked > 0 && <small>{okCount}/{asked} ข้อ</small>}</h4>
          <table className="track">
            <thead><tr><th></th><th>คุณบอกว่า</th><th>คันนี้</th><th></th></tr></thead>
            <tbody>
              {rows.map((x) => (
                <tr key={x.key} className={x.status}>
                  <td className="ti" aria-hidden>{x.icon}</td>
                  <td>{x.you}</td>
                  <td>{x.car}</td>
                  <td className="ts" title={STATUS_TH[x.status]}><span>{STATUS_ICON[x.status]}</span></td>
                </tr>
              ))}
            </tbody>
          </table>

          <h4>สเปกที่คนซื้อดูก่อนตัดสินใจ</h4>
          <div className="specs">
            {specs.map((s) => (
              <div key={s.key} className="spec">
                <small>{s.label}{s.est && <sup title="ค่าประมาณ">*</sup>}</small>
                <b>{s.value}</b>
                {s.sub && <span>{s.sub}</span>}
              </div>
            ))}
            {!d && <div className="spec loading">กำลังโหลดสเปก…</div>}
          </div>

          {cons.length > 0 && (
            <div className="cons"><b>ควรรู้ก่อนไปโชว์รูม:</b> {cons.slice(0, 3).join(" · ")}</div>
          )}

          <button type="button" className="why" onClick={() => { if (!why) clickResult(r, "score"); setWhy(!why); }} aria-expanded={why}>
            {why ? "ซ่อนที่มาคะแนน" : `ที่มาของ ${Math.round(r.score)}% ↓`}
          </button>
          {why && (
            <table className="score-tbl">
              <thead><tr><th>เกณฑ์</th><th>ได้</th><th>น้ำหนัก</th><th>คะแนน</th></tr></thead>
              <tbody>
                {CARDS.map((c) => {
                  const p = r.points?.[c.key];
                  return (
                    <tr key={c.key}>
                      <td>{c.icon} {c.label}</td>
                      <td>{Math.round(((r.criteria[c.key] as number) ?? 0) * 100)}/100</td>
                      <td>{weights[c.key]}%</td>
                      <td><b>{p ? `${p.got}/${p.max}` : `+${r.contribution[c.key] ?? 0}`}</b></td>
                    </tr>
                  );
                })}
                <tr className="sum"><td colSpan={3}>รวม</td><td><b>{Math.round(r.score)}%</b></td></tr>
              </tbody>
            </table>
          )}
          {r.estimated_fields.length > 0 && <p className="tiny">* บางค่าเป็นค่าประมาณ ยังไม่ยืนยันกับสเปกผู้ผลิต</p>}
          <div className="mlinks">
            <Link href={`/car/${r.id}`} onClick={() => clickResult(r, "detail")}>รายละเอียด</Link>
            <Link href={`/car/${r.id}#prep`} onClick={() => clickResult(r, "showroom")}>เตรียมไปโชว์รูม</Link>
            {r.official_url && <a href={r.official_url} target="_blank" rel="noopener noreferrer" onClick={() => clickResult(r, "official")}>เว็บทางการ ↗</a>}
          </div>
        </div>
      </article>
    );
  };

  const Deck = () => {
    if (err) return <div className="alert">{err}</div>;
    if (!data) return <div className="matching"><span className="heart">❤️</span> กำลังจับคู่…</div>;
    if (results.length === 0) return <div className="alert">ยังไม่มีรถที่ผ่านเงื่อนไข ลองขยายงบหรือเอาเงื่อนไขบางข้อออกที่แถบ “โปรไฟล์ของคุณ”</div>;
    const r = results[deckIdx];
    return (
      <div className="deck">
        <div className="deck-top">
          <span>เจอรถที่เข้ากับคุณ <b>{results.length}</b> คัน {loading && "· กำลังอัปเดต…"}</span>
          <button type="button" className="linkbtn" onClick={() => setListView(!listView)}>{listView ? "ดูทีละคัน" : "ดูเป็นรายการ"}</button>
        </div>
        {data.too_few_results && data.filter_impact[0] && (
          <p className="tiny warn">เหลือน้อยเพราะเงื่อนไข “{data.filter_impact[0].label}” ตัดออก {data.filter_impact[0].removed} คัน</p>
        )}
        {listView ? (
          <div className="mlist">
            {results.map((x) => (
              <button key={x.id} type="button" className={`mrow ${x.id === r?.id ? "on" : ""}`} onClick={() => { setDeckIdx(results.indexOf(x)); setListView(false); clickResult(x, "chat_pick"); }}>
                <span className="mr">{x.rank}</span>
                <span className="mn">{x.name}<small>{baht(x.price)} บ.</small></span>
                <span className="mp">{liked.includes(x.id) ? "❤️ " : passed.includes(x.id) ? "✕ " : ""}{Math.round(x.score)}%</span>
              </button>
            ))}
          </div>
        ) : r ? (
          <>
            <div className="pager">{results.map((x, i) => <i key={x.id} className={i === deckIdx ? "now" : liked.includes(x.id) ? "like" : passed.includes(x.id) ? "pass" : ""} />)}</div>
            {MatchCard({ r })}
            <div className="swipe">
              <button type="button" className="sw pass" onClick={() => pass(r)} aria-label="ไม่ใช่">✕<small>ไม่ใช่</small></button>
              <button type="button" className="sw ask" onClick={() => ask(r)} aria-label="ถามรูม">💬<small>ถามรูม</small></button>
              <button type="button" className="sw like" onClick={() => like(r)} aria-label="ถูกใจ">❤️<small>ถูกใจ</small></button>
            </div>
            {deckIdx > 0 && <button type="button" className="linkbtn back" onClick={() => setDeckIdx(deckIdx - 1)}>← คันก่อนหน้า</button>}
          </>
        ) : (
          <div className="done">
            <b>ดูครบ {results.length} คันแล้ว</b>
            <span>ถูกใจ {liked.length} คัน</span>
            <div className="done-acts">
              {liked.length >= 2 && <button type="button" className="go" onClick={compareLiked}>เทียบคันที่ถูกใจ ({Math.min(3, liked.length)})</button>}
              <button type="button" className="skip" onClick={() => { setDeckIdx(0); setPassed([]); }}>ดูอีกรอบ</button>
            </div>
          </div>
        )}
      </div>
    );
  };

  /* ---------------------------------------------------------- profile sidebar */
  const Profile = () => (
    <div className="profile">
      <div className="ph">
        <b>โปรไฟล์ของคุณ</b>
        <span className="tiny">แก้ได้ตลอด {revealed ? "อันดับเปลี่ยนตามทันที" : ""}</span>
      </div>
      {liked.length > 0 && (
        <div className="liked">
          <b>❤️ คันที่ถูกใจ ({liked.length})</b>
          {liked.map((id) => {
            const r = results.find((x) => x.id === id);
            return r ? <div key={id} className="lk"><Link href={`/car/${id}`}>{r.name}</Link><button type="button" aria-label="เอาออก" onClick={() => setLiked(liked.filter((x) => x !== id))}>×</button></div> : null;
          })}
          {liked.length >= 2 && <button type="button" className="go wide" onClick={compareLiked}>เทียบคันที่ถูกใจ</button>}
        </div>
      )}
      <details open><summary>💰 งบ {budget ? `· ${budget.label}` : customB ? `· ${baht(customB)} บ.` : "· ยังไม่เลือก (จำเป็น)"}</summary>{BudgetChips()}</details>
      <details open={a.uses.length > 0}><summary>🧳 การใช้งาน {a.uses.length ? `· ${a.uses.length} ข้อ` : ""}</summary>{UseChips()}</details>
      <details open={a.fuels.length > 0}><summary>🔌 ขุมพลัง {a.fuels.length ? `· ${a.fuels.map((f) => FUEL_CHOICES.find((x) => x.key === f)?.label).join("/")}` : "· อะไรก็ได้"}</summary>{FuelChips()}</details>
      <details open={a.bodies.length > 0}><summary>🚗 ทรงรถ {a.bodies.length ? `· ${a.bodies.length} แบบ` : "· ไหนก็ได้"}</summary>{BodyChips()}</details>
      <details open={a.brands.length > 0}><summary>🏷️ แบรนด์ {a.brands.length ? `· ${a.brands.join(", ")}` : "· ไม่ยึดติด"}</summary>{BrandChips()}</details>
      <details><summary>⚖️ ความสำคัญแต่ละเรื่อง</summary>{WeightPicker()}</details>
      {!revealed && flow && flow !== "chat" && (
        <button type="button" className="go wide" disabled={!hasBudget} onClick={() => { say({ kind: "user", text: "จับคู่จากโปรไฟล์นี้เลย" }); reveal(); }}>จับคู่จากโปรไฟล์นี้เลย ❤️</button>
      )}
      {hasResults && <button type="button" className="survey-btn" onClick={() => setSurveyOpen(true)}>📝 แบบสอบถาม 2 นาที</button>}
      <button type="button" className="linkbtn" onClick={restart}>↺ เริ่มใหม่ทั้งหมด</button>
    </div>
  );

  /* ---------------------------------------------------------- render */
  return (
    <div className="adv">
      <div className="app">
        <section className="chatcol">
          <header className="chead">
            {/* eslint-disable-next-line @next/next/no-img-element */}
            <img src="/mascot/room-avatar.png" alt="" className="cav" />
            <div className="ct"><b>น้องรูม · จับคู่คนกับรถ</b><span>{busy ? "กำลังพิมพ์…" : "ออนไลน์ · ตอบ 5 ข้อสั้นๆ จาก 263 รุ่นในไทย"}</span></div>
            <div className="chead-acts">
              {!revealed && flow !== "chat" && (
                <button type="button" className="pbtn ghost" onClick={() => startFlow("chat")}>💬 คุยทั่วไป</button>
              )}
              {!revealed && flow === "chat" && (
                <button type="button" className="pbtn ghost" onClick={() => startFlow("steps")}>🎯 ตอบ 5 ข้อ</button>
              )}
              <button type="button" className="pbtn" onClick={() => setDrawer(true)}>🎯 โปรไฟล์{liked.length > 0 ? ` · ❤️ ${liked.length}` : ""}</button>
            </div>
          </header>

          <div className="stream" ref={streamRef} aria-live="polite">
            <div className="row bot">
              {/* eslint-disable-next-line @next/next/no-img-element */}
              <img src="/mascot/room-avatar.png" alt="" className="av" />
              <div className="bubble">
                หวัดดีครับ ผมรูม (VROOMI) 👋 ติ๊กเลือกโจทย์ทั้ง 5 ข้อด้านล่างนี้ได้เลย (งบต้องเลือก ข้ออื่นไม่แน่ใจปล่อยว่างหรือกดข้ามได้) แล้วกด “จับคู่รถให้เลย” เดี๋ยวรูมคัดรถที่ใช่จาก 263 รุ่นมาให้ปัดดูในแชทนี้เลยครับ
              </div>
            </div>

            {msgs.map((m, i) => {
              if (m.kind === "user") return <div key={i} className="row user"><div className="bubble">{m.text}</div></div>;
              if (m.kind === "bot") return (
                <div key={i} className="row bot">
                  {/* eslint-disable-next-line @next/next/no-img-element */}
                  <img src="/mascot/room-avatar.png" alt="" className="av" />
                  <div className="bubble">
                    {m.text}
                    {m.links && <div className="blinks">{m.links.map((l, j) => l.url.startsWith("http")
                      ? <a key={j} href={l.url} target="_blank" rel="noopener noreferrer">🌐 {l.label}</a>
                      : <Link key={j} href={l.url}>📄 {l.label}</Link>)}</div>}
                    {m.paths && (
                      <details className="gsrc">
                        <summary>ทำไมรูมตอบแบบนี้ (เส้นทางในกราฟ)</summary>
                        <ul>{m.paths.slice(0, 6).map((p, j) => (
                          <li key={j}>{p.need_label} → {p.attribute_label} ({Math.round(p.weight * 100)}%) → {p.car}: {p.value || "ไม่มีข้อมูล"}{p.estimated ? " (ค่าประมาณ)" : ""}{p.source ? ` [${p.source}]` : ""}</li>
                        ))}</ul>
                      </details>
                    )}
                    {m.sources && (
                      <details className="gsrc">
                        <summary>ที่มา ({m.sources.length})</summary>
                        <ol>{m.sources.map((s) => (
                          <li key={s.id}>
                            <b>[{s.id}]</b> <span className="gk">{SOURCE_KIND_TH[s.source_kind] || s.source_kind}</span> {s.text}{s.estimated ? " (ค่าประมาณ)" : ""}
                            {s.url && <> · <a href={s.url} target="_blank" rel="noopener noreferrer">เปิดลิงก์ ↗</a></>}
                          </li>
                        ))}</ol>
                      </details>
                    )}
                  </div>
                </div>
              );
              if (m.kind === "matches") return <React.Fragment key={i}>{Deck()}</React.Fragment>;
              if (m.kind === "scope") return (
                <div key={i} className="row bot">
                  {/* eslint-disable-next-line @next/next/no-img-element */}
                  <img src="/mascot/room-avatar.png" alt="" className="av" />
                  <div className="bubble scope">
                    <b>หลังจากนี้คุยกับรูมได้ 5 เรื่องครับ</b>
                    <ol>
                      <li>ทำไมคันนี้เข้ากับคุณ (ที่มาคะแนนทีละข้อ)</li>
                      <li>เทียบคันที่ถูกใจ ข้อดีข้อเสียต่างกันยังไง</li>
                      <li>ค่าใช้จ่ายจริง ผ่อนต่อเดือน ค่าน้ำมัน/ไฟ</li>
                      <li>ปรับเงื่อนไข เช่น ขอถูกลง เปลี่ยนเป็น EV แล้วอันดับจะเปลี่ยนให้</li>
                      <li>ไปโชว์รูมควรถามอะไร (รุ่นย่อย ประกัน แบตเตอรี่ ไฟแนนซ์)</li>
                    </ol>
                  </div>
                </div>
              );
              if (m.kind === "flowpref") return flowPrefDone && i !== msgs.length - 1 ? null : (
                <div key={i} className="row bot">
                  {/* eslint-disable-next-line @next/next/no-img-element */}
                  <img src="/mascot/room-avatar.png" alt="" className="av" />
                  <div className="bubble fp">
                    <b>ขอถามสั้นๆ 1 ข้อครับ 🙏</b>
                    <span>ถ้าใช้ครั้งหน้า อยากให้รูมถามแบบไหน?</span>
                    {flowPrefDone ? <em className="tiny">ตอบแล้ว ขอบคุณครับ</em> : (
                      <div className="fpopts">
                        <button type="button" onClick={() => sendFlowPref("one_by_one")}>📝 ตอบทีละข้อแบบละเอียด</button>
                        <button type="button" onClick={() => sendFlowPref("three_main")}>⚡ ตอบแค่ 3 เรื่องหลัก (งบ · การใช้งาน/ขุมพลัง · แบรนด์) แล้วคุยต่อในแชท</button>
                        <button type="button" onClick={() => sendFlowPref("chat_only")}>💬 ไม่ต้องถาม ขอพิมพ์เล่าเองเลย</button>
                        <button type="button" className="fpskip" onClick={() => sendFlowPref(null)}>ข้าม</button>
                      </div>
                    )}
                  </div>
                </div>
              );
              return null;
            })}

            {flow !== "chat" && !revealed && AllFiveCard()}
            {busy && <div className="row bot"><div className="bubble typing"><span /><span /><span /></div></div>}
            <div ref={endRef} />
          </div>

          {quick.length > 0 && !busy && (flow === "chat" || revealed) && (
            <div className="quick">{quick.map((q) => <button key={q} type="button" className={q.startsWith("🎯") ? "hot" : ""} onClick={() => send(q)}>{q}</button>)}</div>
          )}
          <form className="ask" onSubmit={(e) => { e.preventDefault(); send(input); }}>
            <input value={input} onChange={(e) => setInput(e.target.value)} maxLength={500} enterKeyHint="send" autoComplete="off"
              aria-label="ข้อความถึงน้องรูม"
              placeholder={revealed ? "ถามเรื่องรถที่จับคู่ได้ เช่น ขอถูกกว่านี้ / เทียบอันดับ 1 กับ 3" : flow !== "chat" ? "หรือพิมพ์ถามรูมระหว่างเลือก 5 ข้อได้เลย…" : "พิมพ์ถามเรื่องรถได้เลย…"} />
            <button type="submit" disabled={busy || !input.trim()}>ส่ง</button>
          </form>
          {engine === "rules" && <p className="tiny center">โหมดอ่านคำสำคัญ (ยังไม่ได้เชื่อม AI)</p>}
        </section>

        <aside className={`side ${drawer ? "open" : ""}`} onClick={(e) => { if (e.target === e.currentTarget) setDrawer(false); }}>
          <div className="side-in">
            <button type="button" className="close" aria-label="ปิด" onClick={() => setDrawer(false)}>✕</button>
            {Profile()}
          </div>
        </aside>
      </div>

      {surveyOpen && (
        <div className="sv-back" role="dialog" aria-modal="true" aria-label="แบบสอบถามหลังทดลองใช้" onClick={() => setSurveyOpen(false)}>
          <div className="sv-box" onClick={(e) => e.stopPropagation()}>
            <div className="sv-head">
              {/* eslint-disable-next-line @next/next/no-img-element */}
              <img src="/mascot/room-avatar.png" alt="" width={40} height={40} />
              <div><b>รูมขอเวลา 2 นาทีนะครับ</b><span>ช่วยบอกหน่อยว่าใช้ KUI CAR แล้วเป็นยังไง ไม่เก็บชื่อ</span></div>
              <button type="button" className="sv-x" aria-label="ปิด" onClick={() => setSurveyOpen(false)}>✕</button>
            </div>
            <iframe className="sv-frame" src={`${SURVEY_URL}?embedded=true`} title="แบบสอบถาม KUI CAR">กำลังโหลด…</iframe>
            <div className="sv-foot">
              <a href={SURVEY_URL} target="_blank" rel="noopener noreferrer">เปิดในแท็บใหม่ ↗</a>
              <button type="button" onClick={() => setSurveyOpen(false)}>ไว้ทีหลัง</button>
            </div>
          </div>
        </div>
      )}

      <style jsx global>{`
        .adv { --acc: #5A00D6; --acc2: #8B3DFF; --wash: #F3ECFF; --line: #E6E8EF; --ink: #0B1B3B; --mut: #64748B; --ok: #0F9D74; --mid: #D8930F; --no: #D9467A;
          background: linear-gradient(180deg, #F7F3FF 0%, #F6F8FB 40%); min-height: calc(100vh - 64px); padding: 18px 12px 40px; color: var(--ink); }
        .adv .app { max-width: 860px; margin: 0 auto; display: grid; grid-template-columns: 1fr; }
        @media (max-width: 980px) { .adv { padding: 8px 6px 24px; } .adv .chatcol { height: calc(100vh - 84px); border-radius: 18px; } }
        .adv .chatcol { background: #fff; border: 1px solid var(--line); border-radius: 24px; box-shadow: 0 12px 32px rgba(11,27,59,.08);
          display: flex; flex-direction: column; height: calc(100vh - 96px); min-height: 580px; overflow: hidden; }
        .adv .chead { display: flex; align-items: center; gap: 10px; padding: 12px 16px; border-bottom: 1px solid var(--line); background: linear-gradient(110deg, #5A00D6, #8B3DFF 70%, #6d5cff); color: #fff; }
        .adv .cav { width: 40px; height: 40px; border-radius: 50%; background: #fff; }
        .adv .ct { flex: 1; display: grid; line-height: 1.25; } .adv .ct b { font-size: 16px; } .adv .ct span { font-size: 12px; opacity: .85; }
        .adv .chead-acts { display: flex; align-items: center; gap: 6px; flex-wrap: wrap; }
        .adv .pbtn { display: inline-flex; align-items: center; gap: 4px; border: 0; border-radius: 999px; padding: 8px 14px; background: rgba(255,255,255,.22); color: #fff; font: inherit; font-size: 13.5px; font-weight: 700; cursor: pointer; }
        .adv .pbtn.ghost { background: rgba(255,255,255,.12); font-weight: 600; }
        .adv .pbtn:hover { background: rgba(255,255,255,.32); }
        .adv .stream { position: relative; flex: 1; overflow-y: auto; padding: 18px 16px 8px; display: flex; flex-direction: column; gap: 10px; background: #FBFAFE; }
        .adv .row { display: flex; gap: 8px; align-items: flex-end; max-width: 100%; }
        .adv .row.user { justify-content: flex-end; }
        .adv .av { width: 30px; height: 30px; border-radius: 50%; flex-shrink: 0; }
        .adv .bubble { padding: 10px 14px; border-radius: 18px; max-width: min(560px, 85%); font-size: 15px; line-height: 1.55; white-space: pre-wrap; }
        .adv .bot .bubble { background: #fff; border: 1px solid var(--line); border-bottom-left-radius: 6px; }
        .adv .user .bubble { background: linear-gradient(110deg, #5A00D6, #8B3DFF); color: #fff; border-bottom-right-radius: 6px; }
        .adv .gsrc { margin-top: 8px; font-size: 12.5px; color: var(--muted, #667); }
        .adv .gsrc summary { cursor: pointer; font-weight: 600; color: var(--acc); }
        .adv .gsrc ol, .adv .gsrc ul { margin: 6px 0 0; padding-left: 18px; display: grid; gap: 4px; }
        .adv .gsrc a { color: var(--acc); }
        .adv .gsrc .gk { display: inline-block; padding: 0 6px; border-radius: 6px; background: var(--wash); font-size: 11.5px; }
        .adv .blinks { display: flex; flex-wrap: wrap; gap: 6px; margin-top: 8px; }
        .adv .blinks a { font-size: 13px; padding: 4px 10px; border-radius: 999px; background: var(--wash); color: var(--acc); text-decoration: none; font-weight: 600; }
        .adv .start { display: grid; gap: 8px; margin-left: 38px; max-width: 520px; }
        .adv .startcard { text-align: left; border: 1.5px solid var(--line); background: #fff; border-radius: 16px; padding: 12px 14px; cursor: pointer; font: inherit; display: grid; gap: 2px; transition: .15s; }
        .adv .startcard b { font-size: 15.5px; } .adv .startcard span { font-size: 13px; color: var(--mut); }
        .adv .startcard:hover { border-color: var(--acc); transform: translateY(-1px); }
        .adv .startcard.hot { border-color: var(--acc); background: var(--wash); }
        .adv .startcard.ghost { background: transparent; }
        .adv .qcard, .adv .deck { margin-left: 38px; max-width: 600px; background: #fff; border: 1.5px solid #E2D6FF; border-radius: 20px; padding: 14px; box-shadow: 0 8px 22px rgba(90,0,214,.08); }
        .adv .qcard.all5 { max-width: min(740px, calc(100% - 38px)); display: grid; gap: 12px; }
        .adv .qsec { padding-top: 12px; border-top: 1px solid #EEF0F4; }
        .adv .qsec:first-of-type { padding-top: 0; border-top: 0; }
        .adv .qsec-h { display: flex; align-items: baseline; justify-content: space-between; gap: 8px; flex-wrap: wrap; margin-bottom: 6px; font-size: 14.5px; font-weight: 700; color: var(--ink); }
        .adv .qsec-h small { font-weight: 500; font-size: 12px; color: var(--mut); }
        .adv .all5-acts { padding: 12px 0 0; margin-top: 4px; border-top: 1px solid #EEF0F4; }
        @media (max-width: 600px) { .adv .qcard, .adv .qcard.all5, .adv .deck, .adv .start { margin-left: 0; max-width: 100%; } }
        .adv .qhead { display: flex; justify-content: space-between; align-items: center; font-size: 12.5px; color: var(--mut); font-weight: 700; margin-bottom: 8px; }
        .adv .dots { display: flex; gap: 4px; } .adv .dots i { width: 18px; height: 5px; border-radius: 3px; background: var(--line); } .adv .dots i.done { background: var(--acc2); } .adv .dots i.now { background: var(--acc); }
        .adv .sub { font-size: 12.5px; font-weight: 700; color: var(--mut); margin: 10px 0 6px; }
        .adv .chips { display: flex; flex-wrap: wrap; gap: 6px; }
        .adv .chip { border: 1.5px solid var(--line); background: #fff; border-radius: 999px; padding: 7px 13px; font: inherit; font-size: 14px; cursor: pointer; color: var(--ink); }
        .adv .chip:hover { border-color: var(--acc2); }
        .adv .chip.on { background: var(--acc); border-color: var(--acc); color: #fff; font-weight: 600; }
        .adv .chip.sm { font-size: 13px; padding: 5px 11px; }
        .adv .chip.more { border-style: dashed; color: var(--acc); }
        .adv .search { width: 100%; margin-top: 8px; padding: 8px 12px; border: 1px solid var(--line); border-radius: 10px; font: inherit; }
        .adv .qacts { display: flex; justify-content: space-between; align-items: center; margin-top: 14px; gap: 8px; }
        .adv .qacts-r { display: flex; align-items: center; gap: 8px; }
        .adv .skip { border: 1px solid var(--line); background: #fff; border-radius: 999px; padding: 9px 16px; font: inherit; cursor: pointer; color: var(--mut); font-weight: 600; }
        .adv .go { border: 0; background: linear-gradient(110deg, #5A00D6, #8B3DFF); color: #fff; border-radius: 999px; padding: 10px 20px; font: inherit; font-weight: 700; cursor: pointer; }
        .adv .go:disabled { opacity: .45; cursor: default; }
        .adv .go.wide { width: 100%; margin-top: 10px; }
        .adv .weights { display: grid; gap: 8px; }
        .adv .wrow { display: flex; justify-content: space-between; align-items: center; gap: 8px; font-size: 14px; }
        .adv .seg { display: inline-flex; gap: 4px; }
        .adv .seg button { width: 34px; height: 32px; border-radius: 9px; border: 1.5px solid var(--line); background: #fff; font: inherit; font-weight: 700; cursor: pointer; }
        .adv .seg button.on { color: #fff; }
        .adv .tiny { font-size: 12px; color: var(--mut); margin: 4px 0 0; } .adv .tiny.warn { color: var(--mid); } .adv .center { text-align: center; margin: 0 0 6px; }
        .adv .deck-top { display: flex; justify-content: space-between; align-items: center; font-size: 14px; margin-bottom: 8px; }
        .adv .linkbtn { border: 0; background: none; color: var(--acc); font: inherit; font-weight: 700; cursor: pointer; padding: 4px 0; font-size: 13.5px; }
        .adv .linkbtn.back { display: block; margin: 6px auto 0; }
        .adv .pager { display: flex; gap: 4px; margin-bottom: 10px; } .adv .pager i { flex: 1; height: 4px; border-radius: 2px; background: var(--line); }
        .adv .pager i.now { background: var(--acc); } .adv .pager i.like { background: #F43F5E; } .adv .pager i.pass { background: #CBD5E1; }
        .adv .matching { margin-left: 38px; padding: 18px; font-weight: 700; color: var(--acc); } .adv .heart { display: inline-block; animation: beat 0.8s infinite; }
        @keyframes beat { 50% { transform: scale(1.3); } }
        .adv .mcard { border-radius: 16px; overflow: hidden; border: 1px solid var(--line); background: #fff; }
        .adv .mphoto { position: relative; display: block; background: linear-gradient(180deg, #EEF0F6, #fff); aspect-ratio: 16 / 8; }
        .adv .mphoto .mimg { width: 100%; height: 100%; object-fit: contain; }
        .adv .mrank { position: absolute; left: 10px; top: 10px; background: var(--ink); color: #fff; border-radius: 999px; padding: 3px 10px; font-weight: 800; font-size: 13px; }
        .adv .mscore { position: absolute; right: 10px; top: 10px; background: #fff; border: 2px solid var(--acc); border-radius: 14px; padding: 4px 10px; display: grid; text-align: center; line-height: 1.1; color: var(--acc); }
        .adv .mscore b { font-size: 20px; } .adv .mscore small { font-size: 11px; }
        .adv .mliked { position: absolute; left: 10px; bottom: 10px; background: #FFE4EA; color: #BE123C; font-size: 12.5px; font-weight: 700; padding: 3px 10px; border-radius: 999px; }
        .adv .mbody { padding: 12px 14px 14px; }
        .adv .mname { display: flex; flex-wrap: wrap; justify-content: space-between; align-items: baseline; gap: 4px 10px; }
        .adv .mname a { font-size: 19px; font-weight: 800; color: var(--ink); text-decoration: none; }
        .adv .mprice { font-size: 16px; font-weight: 700; color: var(--acc); }
        .adv .split { display: flex; flex-wrap: wrap; gap: 6px 14px; font-size: 13px; color: var(--mut); margin-top: 6px; } .adv .split b { color: var(--ink); }
        .adv h4 { font-size: 13.5px; margin: 14px 0 6px; color: var(--ink); } .adv h4 small { color: var(--ok); font-weight: 700; margin-left: 6px; }
        .adv .track { width: 100%; border-collapse: collapse; font-size: 13.5px; }
        .adv .track th { text-align: left; font-size: 11.5px; color: var(--mut); font-weight: 600; padding: 0 6px 4px; }
        .adv .track td { padding: 6px; border-top: 1px solid #F0F1F5; vertical-align: top; }
        .adv .track .ti { width: 22px; padding-right: 0; } .adv .track .ts { width: 28px; text-align: center; }
        .adv .ts span { display: inline-grid; place-items: center; width: 22px; height: 22px; border-radius: 50%; font-weight: 800; font-size: 12px; background: #EEF0F4; color: var(--mut); }
        .adv .track tr.ok .ts span { background: #DDF5EC; color: var(--ok); }
        .adv .track tr.mid .ts span { background: #FCEFD6; color: var(--mid); }
        .adv .track tr.no .ts span { background: #FCE3EC; color: var(--no); }
        .adv .track tr.na td { color: var(--mut); }
        .adv .specs { display: grid; grid-template-columns: repeat(auto-fill, minmax(128px, 1fr)); gap: 6px; }
        .adv .spec { background: #F7F8FB; border-radius: 12px; padding: 8px 10px; display: grid; gap: 1px; }
        .adv .spec small { font-size: 11.5px; color: var(--mut); } .adv .spec sup { color: var(--mid); }
        .adv .spec b { font-size: 14.5px; } .adv .spec span { font-size: 11.5px; color: var(--mut); }
        .adv .spec.loading { color: var(--mut); font-size: 13px; place-items: center; }
        .adv .cons { margin-top: 10px; font-size: 13px; background: #FFF8EB; border-radius: 12px; padding: 8px 10px; color: #7A5200; }
        .adv .why { margin-top: 10px; border: 0; background: none; color: var(--acc); font: inherit; font-weight: 700; cursor: pointer; padding: 0; font-size: 13.5px; }
        .adv .score-tbl { width: 100%; border-collapse: collapse; font-size: 13px; margin-top: 6px; }
        .adv .score-tbl th, .adv .score-tbl td { padding: 5px 6px; border-top: 1px solid #F0F1F5; text-align: left; } .adv .score-tbl th { color: var(--mut); font-weight: 600; font-size: 11.5px; }
        .adv .score-tbl tr.sum td { border-top: 2px solid var(--line); }
        .adv .mlinks { display: flex; flex-wrap: wrap; gap: 12px; margin-top: 12px; font-size: 13.5px; }
        .adv .mlinks a { color: var(--acc); font-weight: 600; }
        .adv .swipe { display: flex; justify-content: center; gap: 18px; margin-top: 12px; }
        .adv .sw { width: 66px; height: 66px; border-radius: 50%; border: 0; background: #fff; box-shadow: 0 6px 18px rgba(11,27,59,.14); font-size: 22px; cursor: pointer; display: flex; flex-direction: column; align-items: center; justify-content: center; gap: 2px; line-height: 1; transition: transform .12s; }
        .adv .sw small { font-size: 11px; font-weight: 700; color: var(--mut); white-space: nowrap; }
        .adv .sw:hover { transform: scale(1.08); } .adv .sw.pass { color: #64748B; } .adv .sw.like { box-shadow: 0 6px 18px rgba(244,63,94,.3); } .adv .sw.ask { width: 58px; height: 58px; align-self: center; font-size: 18px; }
        .adv .mlist { display: grid; gap: 4px; }
        .adv .mrow { display: grid; grid-template-columns: 28px 1fr auto; align-items: center; gap: 8px; text-align: left; border: 1px solid var(--line); background: #fff; border-radius: 12px; padding: 8px 10px; cursor: pointer; font: inherit; }
        .adv .mrow.on { border-color: var(--acc); } .adv .mr { font-weight: 800; color: var(--acc); } .adv .mn { display: grid; font-weight: 600; font-size: 14px; } .adv .mn small { color: var(--mut); font-weight: 400; } .adv .mp { font-weight: 800; }
        .adv .deck .done { display: grid; gap: 6px; text-align: center; padding: 18px 6px; } .adv .done-acts { display: flex; justify-content: center; gap: 8px; flex-wrap: wrap; margin-top: 6px; }
        .adv .scope ol { margin: 6px 0 0; padding-left: 20px; } .adv .scope li { margin: 2px 0; }
        .adv .fp { display: grid; gap: 6px; } .adv .fpopts { display: grid; gap: 6px; margin-top: 4px; }
        .adv .fpopts button { text-align: left; border: 1.5px solid var(--line); background: #fff; border-radius: 12px; padding: 8px 12px; font: inherit; font-size: 14px; cursor: pointer; }
        .adv .fpopts button:hover { border-color: var(--acc); background: var(--wash); } .adv .fpopts .fpskip { border: 0; color: var(--mut); padding: 4px 12px; }
        .adv .typing { display: inline-flex; gap: 4px; } .adv .typing span { width: 7px; height: 7px; border-radius: 50%; background: #B8A6E8; animation: blink 1s infinite; }
        .adv .typing span:nth-child(2) { animation-delay: .2s; } .adv .typing span:nth-child(3) { animation-delay: .4s; }
        @keyframes blink { 50% { opacity: .3; } }
        .adv .quick { display: flex; gap: 6px; overflow-x: auto; padding: 8px 12px 0; border-top: 1px solid var(--line); }
        .adv .quick button { flex-shrink: 0; border: 1.5px solid #D9CCFF; background: #fff; color: var(--acc); border-radius: 999px; padding: 7px 12px; font: inherit; font-size: 13.5px; font-weight: 600; cursor: pointer; }
        .adv .quick button.hot { background: var(--acc); color: #fff; border-color: var(--acc); }
        .adv .ask { display: flex; gap: 8px; padding: 10px 12px 12px; }
        .adv .ask input { flex: 1; min-height: 44px; border: 1.5px solid var(--line); border-radius: 999px; padding: 0 16px; font: inherit; font-size: 15px; }
        .adv .ask input:focus { outline: 2px solid var(--acc2); border-color: transparent; }
        .adv .ask button { border: 0; background: var(--acc); color: #fff; border-radius: 999px; padding: 0 20px; font: inherit; font-weight: 700; cursor: pointer; }
        .adv .ask button:disabled { opacity: .4; }
        .adv .budget-box { display: flex; align-items: center; gap: 8px; margin-top: 2px; }
        .adv .budget-box .cb-input { margin-top: 0; max-width: 240px; font-weight: 700; font-size: 16px; color: var(--ink); }
        .adv .budget-unit { font-size: 14px; font-weight: 700; color: var(--mut); white-space: nowrap; }
        .adv .budget-slider-wrap { margin-top: 10px; max-width: 440px; }
        .adv .budget-slider { width: 100%; accent-color: var(--acc); cursor: pointer; height: 6px; }
        .adv .budget-scale { display: flex; justify-content: space-between; font-size: 11.5px; color: var(--mut); margin-top: 2px; }
        .adv .side { display: none; position: fixed; inset: 0; z-index: 2000; background: rgba(11,27,59,.45); justify-content: flex-end; }
        .adv .side.open { display: flex; }
        .adv .side-in { width: min(390px, 100%); height: 100%; max-height: 100vh; border-radius: 22px 0 0 22px; overflow: auto; background: #fff; border-left: 1px solid var(--line); padding: 16px; position: relative; box-shadow: -12px 0 36px rgba(11,27,59,.24); }
        .adv .close { display: block; position: absolute; right: 12px; top: 10px; border: 0; background: none; font-size: 18px; cursor: pointer; }
        @media (max-width: 700px) {
          .adv .side.open { align-items: flex-end; }
          .adv .side-in { width: 100%; height: auto; max-height: 85vh; border-radius: 22px 22px 0 0; border-left: 0; }
        }
        .adv .profile { display: grid; gap: 6px; }
        .adv .ph { display: grid; margin-bottom: 4px; } .adv .ph b { font-size: 16px; }
        .adv details { border-top: 1px solid #F0F1F5; padding: 8px 0 4px; }
        .adv summary { cursor: pointer; font-weight: 700; font-size: 14px; margin-bottom: 6px; }
        .adv .profile .chip { font-size: 13px; padding: 5px 10px; }
        .adv .liked { background: #FFF1F4; border-radius: 14px; padding: 10px 12px; margin-bottom: 4px; display: grid; gap: 4px; font-size: 14px; }
        .adv .lk { display: flex; justify-content: space-between; } .adv .lk a { color: var(--ink); } .adv .lk button { border: 0; background: none; cursor: pointer; color: var(--mut); }
        .adv .survey-btn { margin-top: 8px; border: 1.5px solid var(--acc); color: var(--acc); background: #fff; border-radius: 999px; padding: 8px 12px; font: inherit; font-weight: 700; cursor: pointer; }
        .adv .alert { margin-left: 38px; background: #FFF4E5; border-radius: 12px; padding: 10px 12px; font-size: 14px; }
        .adv .sv-back { position: fixed; inset: 0; z-index: 1000; background: rgba(15, 18, 30, .55); display: flex; align-items: center; justify-content: center; padding: 16px; }
        .adv .sv-box { background: #fff; border-radius: 20px; width: min(680px, 100%); height: min(86vh, 900px); display: flex; flex-direction: column; overflow: hidden; }
        .adv .sv-head { display: flex; gap: 12px; align-items: center; padding: 14px 16px; background: var(--wash); }
        .adv .sv-head img { border-radius: 50%; } .adv .sv-head div { flex: 1; display: grid; } .adv .sv-head span { font-size: 13px; color: var(--mut); }
        .adv .sv-x { border: 0; background: transparent; font-size: 18px; cursor: pointer; }
        .adv .sv-frame { flex: 1; width: 100%; border: 0; }
        .adv .sv-foot { display: flex; justify-content: space-between; align-items: center; padding: 10px 16px; border-top: 1px solid var(--line); font-size: 14px; }
        .adv .sv-foot button { border: 1px solid var(--line); background: transparent; border-radius: 999px; padding: 8px 16px; cursor: pointer; }
      `}</style>
    </div>
  );
}
