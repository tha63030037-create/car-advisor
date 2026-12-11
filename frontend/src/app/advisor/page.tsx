"use client";

import React, { useEffect, useMemo, useRef, useState } from "react";

import Link from "next/link";
import { CarPhoto, CompareButton, PhotoCredit, useCatalogue } from "../components/Site";
import { baht, BODY_TH, CARDS, clearLastCriteria, CRIT_COLOR, formatMissingFeature, FUEL_TH, Key, logResultClick, postJSON, RecommendResponse as Resp, ResultClickAction, saveLastCriteria, SearchSource, searchLogHeaders, Zone } from "../lib/api";
import { recommendationReason } from "../lib/recommendationReason";

/** Post-test SUS questionnaire (Google Form, owner: Thanaree) */
const SURVEY_URL = "https://docs.google.com/forms/d/e/1FAIpQLSeFlb8KdO_-gOIWddgO8DWi0PsbJsBVtLvRrRMWX6vopiq3kg/viewform";
const SURVEY_SEEN_KEY = "kuicar:survey-prompted";
/** seconds after the results appear before the questionnaire pops up (time to look at the cars first) */
const SURVEY_DELAY_MS = 15000;

const ZONES: { z: Zone; label: string }[] = [
  { z: 3, label: "สำคัญที่สุด" },
  { z: 2, label: "สำคัญ" },
  { z: 1, label: "ไม่ค่อยสำคัญ" },
];
const LIFESTYLES: { key: string; label: string; icon: string }[] = [
  { key: "city", label: "ขับในเมือง รถติด จอดในที่แคบ", icon: "🏙️" },
  { key: "long_trips", label: "ขับทางไกล ต่างจังหวัดบ่อย", icon: "🛣️" },
  { key: "offroad", label: "ทางลุย ลูกรัง ขึ้นเขา น้ำท่วม", icon: "⛰️" },
  { key: "cargo", label: "บรรทุกของ ใช้ทำงาน", icon: "📦" },
  { key: "people", label: "พาคนเยอะ ผู้สูงอายุ", icon: "👨‍👩‍👧‍👦" },
  { key: "kids", label: "มีเด็กเล็ก", icon: "🧒" },
  { key: "bulky", label: "ขนของใหญ่ สัตว์เลี้ยง จักรยาน", icon: "🐕" },
];
const LEGACY: Record<string, string[]> = { school_run: ["kids", "city"], camping: ["offroad", "bulky"], merit_family: ["people"], pets: ["bulky"], work_cargo: ["cargo"] };
const FUELS: { key: string; label: string }[] = [
  { key: "petrol", label: "น้ำมัน" }, { key: "diesel", label: "ดีเซล" }, { key: "hybrid", label: "ไฮบริด" }, { key: "ev", label: "ไฟฟ้า" }, { key: "any", label: "อะไรก็ได้ / ยังไม่แน่ใจ" },
];
const STRETCH = [
  { v: 0, label: "ไม่ยืดเลย" },
  { v: 0.1, label: "ยืดนิดหน่อย (10%)" },
  { v: 0.15, label: "ค่าตั้งต้น (15%)" },
  { v: 0.2, label: "ยืดได้ถ้าคุ้ม (20%)" },
];
const BUDGET_RANGES = [
  { v: 600000, label: "ไม่เกิน 6 แสน" },
  { v: 800000, label: "6 – 8 แสน" },
  { v: 1000000, label: "8 แสน – 1 ล้าน" },
  { v: 1500000, label: "1 – 1.5 ล้าน" },
  { v: 2000000, label: "1.5 – 2 ล้าน" },
  { v: 3000000, label: "2 – 3 ล้าน" },
  { v: 5000000, label: "3 – 5 ล้าน" },
];
const BODIES = [
  { key: "sedan", label: "ซีดาน" },
  { key: "hatchback", label: "แฮทช์แบ็ก" },
  { key: "suv", label: "SUV" },
  { key: "ppv", label: "PPV" },
  { key: "mpv", label: "MPV/รถตู้" },
  { key: "pickup", label: "กระบะ" },
  { key: "coupe", label: "คูเป้" },
];
const POPULAR_BRANDS = ["Toyota", "Honda", "BYD", "Mazda", "Mitsubishi", "Isuzu", "MG", "Nissan", "Suzuki", "Mercedes-Benz"];
const QUIZ_INTRO_MSG =
  "หวัดดีครับ! ผมรูม (VROOMI) เพื่อนซี้ด้านรถยนต์ของ KUI CAR เองครับ มาตอบ 5 ข้อสั้นๆ ในแชทนี้กัน เดี๋ยวรูมคัดรถที่ใช่จาก 263 รุ่นให้เลย — ข้อ 1/5 เริ่มจากงบซื้อรถก่อนนะครับ 👇";
const QUIZ_STEP_PROMPT: Record<number, string> = {
  1: "ข้อ 1/5 · เริ่มจากงบซื้อรถก่อนนะครับ ตั้งงบไว้ประมาณเท่าไร และยอมเกินงบได้แค่ไหนครับ?",
  2: "รับทราบครับ! ข้อ 2/5 · รถคันนี้จะอยู่ในชีวิตคุณแบบไหนครับ? แตะเลือกได้หลายข้อเลยครับ",
  3: "เข้าใจไลฟ์สไตล์คุณเลยครับ! ข้อ 3/5 · มีทรงรถหรือแบรนด์ที่ชอบในใจไหมครับ? (ไม่บังคับ กด \"อะไรก็ได้\" หรือข้ามได้เลย)",
  4: "โอเคครับ! ข้อ 4/5 · อยากได้รถขุมพลังแบบไหนครับ? เลือกได้หลายแบบ หรือกด \"อะไรก็ได้ / ยังไม่แน่ใจ\" ก็ได้ครับ",
  5: "ข้อสุดท้ายแล้วครับ! ข้อ 5/5 · ให้คะแนนความสำคัญ 1–3 แต่ละด้านได้เลย แล้วกดดูอันดับรถที่ใช่สำหรับคุณครับ!",
};
const WELCOME_MSG =
  "หวัดดีครับ! ผมรูม (VROOMI) เพื่อนซี้ด้านรถยนต์ของ KUI CAR เองครับ วันนี้ให้รูมช่วยเรื่องไหนดีครับ?";
const WELCOME_CHIPS = [
  "🎯 ช่วยหารถที่ใช่ให้หน่อย (5 คำถามสั้นๆ)",
  "💬 ถาม-คุยเรื่องรถทั่วไป",
  "🔍 ถามราคา / เทียบรุ่นที่เล็งไว้",
];
const CONSULT_GENERAL_CHIPS = [
  "EV กับไฮบริดเลือกอะไรดี?",
  "รถคันแรกควรดูอะไรบ้าง?",
  "ค่างวดไม่ควรเกินกี่ % ของรายได้?",
  "🎯 ช่วยหารถที่ใช่ให้หน่อย (5 คำถามสั้นๆ)",
];
const CONSULT_LOOKUP_CHIPS = [
  "Corolla Cross กับ HR-V ต่างกันยังไง?",
  "Subaru WRX ราคาเท่าไร?",
  "EV ไม่เกิน 6 แสนมีรุ่นไหนบ้าง?",
  "🎯 ช่วยหารถที่ใช่ให้หน่อย (5 คำถามสั้นๆ)",
];
/** every chat topic, asked twice: tells the advisor the 5 questions are already answered (tap form) */
const ALL_TOPICS_ASKED = ["budget", "income", "stretch", "usage", "design", "fuel", "brand", "priorities"].flatMap((t) => [t, t]);
const REFINE_CHIPS = [
  "อันดับ 1 กับ 2 ต่างกันยังไง?",
  "ขอราคาถูกลงอีกหน่อย",
  "มีรุ่นอื่นแนะนำเพิ่มไหม",
  "เตรียมคำถามไปโชว์รูมให้หน่อย",
];
const START_RECOMMEND_CHIP_RE = /^(🎯|ช่วยหารถ|เข้าโหมดหารถ|เริ่มหารถ)|5\s*คำถาม/;
/* ------------------------------------------------------------------- page */
export default function Advisor() {
  const { cars } = useCatalogue();
  const BRANDS = useMemo(() => Array.from(new Set((cars || []).map((c) => c.brand))).sort((x, y) => x.localeCompare(y)), [cars]);
  const [zones, setZones] = useState<Record<Key, Zone>>({
    budget: 3, lifestyle: 3, design: 1, powertrain: 2, brand: 1,
  });
  const [showAllBrands, setShowAllBrands] = useState(false);
  const [brandQuery, setBrandQuery] = useState("");
  const [budgetK, setBudgetK] = useState(800);
  const [stretch, setStretch] = useState(0.15);
  const [lifestyles, setLifestyles] = useState<string[]>([]);
  const [budgetSet, setBudgetSet] = useState(false);
  const [budgetText, setBudgetText] = useState("");
  const digits = (t: string) => Number(t.replace(/[^\d]/g, "")) || 0;
  const setBudgetFrom = (t: string) => {
    const n = digits(t);
    setBudgetText(n ? baht(n) : "");
    if (n >= 50000) { setBudgetK(n / 1000); setBudgetSet(true); } else setBudgetSet(false);
  };
  // which answers came from the visitor (not defaults) — the chat must still ask about the rest
  const [stretchSet, setStretchSet] = useState(false);
  const [zonesSet, setZonesSet] = useState(false);
  // results stay hidden until the visitor has answered everything (chat done, or manual form submitted)
  const [revealed, setRevealed] = useState(false);
  const [bodies, setBodies] = useState<string[]>([]);
  const [brandOnly, setBrandOnly] = useState<string[]>([]);
  const [brandPref, setBrandPref] = useState<string[]>([]);
  const [seatsMin, setSeatsMin] = useState<number | null>(null);
  const [noEv, setNoEv] = useState(false);
  const [fuelPref, setFuelPref] = useState<string[]>([]);
  const toggleFuel = (k: string) => setFuelPref((cur) => k === "any" ? (cur.includes("any") ? [] : ["any"]) : (cur.includes(k) ? cur.filter((x) => x !== k) : [...cur.filter((x) => x !== "any"), k]));
  const [ncapMin, setNcapMin] = useState(false);
  const [brandExclude, setBrandExclude] = useState<string[]>([]);

  // Unified VROOMI Chat (5 tap questions live inline inside the chat stream; ?mode=chat opens welcome Q&A)
  const [quizStep, setQuizStep] = useState<number>(1);
  // which flow produced the ranking, for the anonymous logs: form = 5 tap questions inside chat,
  // refine = follow-up chat after the form's results, chat = consult auto-switch flow
  const [refining, setRefining] = useState(false);
  const srcRef = useRef<SearchSource | null>(null);
  type ChatLink = { label: string; url: string; kind?: "internal" | "external" };
  type ChatMsg = { role: "user" | "assistant"; content: string; links?: ChatLink[] };
  const [chatMsgs, setChatMsgs] = useState<ChatMsg[]>([{ role: "assistant", content: QUIZ_INTRO_MSG }]);
  const [chatIntent, setChatIntent] = useState<"welcome" | "consult" | "quiz" | "refine">("quiz");
  const logSource = (): SearchSource =>
    srcRef.current || (chatIntent === "refine" ? "refine" : chatIntent === "quiz" ? "form" : "chat");
  useEffect(() => {
    const m = new URLSearchParams(window.location.search).get("mode");
    if (m === "chat") {
      setChatIntent("welcome");
      setChatMsgs([{ role: "assistant", content: WELCOME_MSG }]);
      setQuick(WELCOME_CHIPS);
    }
  }, []);
  const [asked, setAsked] = useState<string[]>([]);
  const [quick, setQuick] = useState<string[]>([]);
  const [chatInput, setChatInput] = useState("");
  const [chatBusy, setChatBusy] = useState(false);
  const [chatEngine, setChatEngine] = useState<string>("");
  const [chatDone, setChatDone] = useState(false);
  const [picksAt, setPicksAt] = useState<number | null>(null);
  const [explainText, setExplainText] = useState<string>("");
  const [explainBusy, setExplainBusy] = useState(false);
  const chatEnd = useRef<HTMLDivElement | null>(null);
  const chatTop = useRef<HTMLDivElement | null>(null);
  const panelTop = useRef<HTMLElement | null>(null);
  const resultsTop = useRef<HTMLElement | null>(null);

  const [data, setData] = useState<Resp | null>(null);
  const [prevRank, setPrevRank] = useState<Record<number, number>>({});
  const [loading, setLoading] = useState(false);
  const [err, setErr] = useState<string | null>(null);
  const [open, setOpen] = useState<number | null>(null);
  const lastRanks = useRef<Record<number, number>>({});

  // live weights preview (same formula as the backend: points / total)
  // every card always counts (2 Dec 2026), same as the backend
  const weights = useMemo(() => {
    const total = CARDS.reduce((s, c) => s + zones[c.key], 0) || 1;
    return Object.fromEntries(CARDS.map((c) => [c.key, Math.round((100 * zones[c.key]) / total)])) as Record<Key, number>;
  }, [zones]);
  const wLabel = (k: Key) => `${weights[k]}%`;

  const criteria = useMemo(() => ({
    budget: Math.round(budgetK * 1000),
    payment: null,
    monthly_income: null,
    down_payment_pct: 0.25,
    loan_years: 5,
    budget_stretch: stretch,
    brand_only: brandOnly,
    brand_preferred: brandPref,
    brand_exclude: brandExclude,
    seats_min: seatsMin,
    fuel_only: null,
    fuel_exclude: noEv ? ["ev"] : [],
    fuel_preferred: fuelPref,
    min_ncap_stars: ncapMin ? 3 : null,
    body_preferred: bodies,
    lifestyles,
    km_per_year: 15000,
    priorities: zones,
    top_n: 10,
  }), [budgetK, stretch, brandOnly, brandPref, brandExclude, seatsMin, noEv, fuelPref, bodies, lifestyles, zones, ncapMin]);

  // ---------------------------------------------------------------- chat
  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  const applyChatCriteria = (c: any) => {
    if (c.budget) { setBudgetK(c.budget / 1000); setBudgetSet(true); setBudgetText(baht(c.budget)); }
    if (typeof c.budget_stretch === "number") { setStretch(c.budget_stretch); setStretchSet(true); }
    if (Array.isArray(c.lifestyles)) setLifestyles(Array.from(new Set((c.lifestyles as string[]).flatMap((x) => LEGACY[x] || [x]))));
    if (Array.isArray(c.fuel_preferred) && c.fuel_preferred.length) setFuelPref(c.fuel_preferred);
    if (Array.isArray(c.body_preferred)) setBodies(c.body_preferred);
    if (Array.isArray(c.brand_only)) setBrandOnly(c.brand_only);
    if (Array.isArray(c.brand_preferred)) setBrandPref(c.brand_preferred);
    if (Array.isArray(c.brand_exclude)) setBrandExclude(c.brand_exclude);
    if (c.seats_min !== undefined) setSeatsMin(c.seats_min ?? null);
    if (Array.isArray(c.fuel_exclude)) setNoEv(c.fuel_exclude.includes("ev"));
    if (c.min_ncap_stars !== undefined) setNcapMin(!!c.min_ncap_stars);
    if (c.priorities) { setZones({ powertrain: 2, brand: 1, ...c.priorities }); setZonesSet(true); }
  };

  const stepSummaryText = (step: number): string => {
    if (step === 1) {
      return `งบ ${baht(Math.round(budgetK * 1000))} บาท · ยืดงบได้ ${Math.round(stretch * 100)}%`;
    }
    if (step === 2) {
      return lifestyles.map((k) => LIFESTYLES.find((l) => l.key === k)?.label || k).join(", ");
    }
    if (step === 3) {
      const bTxt = bodies.length ? bodies.map((k) => BODIES.find((b) => b.key === k)?.label || k).join(", ") : "ทรงไหนก็ได้";
      const brTxt = brandPref.length ? brandPref.join(", ") : "แบรนด์ไหนก็ได้";
      return `ทรงรถ: ${bTxt} · แบรนด์: ${brTxt}`;
    }
    if (step === 4) {
      return fuelPref.includes("any")
        ? "ขุมพลังอะไรก็ได้ / ยังไม่แน่ใจ"
        : fuelPref.map((k) => FUEL_TH[k] || k).join(", ");
    }
    return ZONES.map(({ z, label }) => {
      const items = CARDS.filter((c) => zones[c.key] === z).map((c) => c.label);
      return items.length ? `${label}: ${items.join(", ")}` : "";
    })
      .filter(Boolean)
      .join(" · ");
  };

  const startInlineQuiz = (step = 1, userTriggerText?: string) => {
    setChatIntent("quiz");
    setQuizStep(step);
    setQuick([]);
    setChatMsgs((prev) => {
      const next = [...prev];
      if (userTriggerText) next.push({ role: "user", content: userTriggerText });
      const prompt = QUIZ_STEP_PROMPT[step];
      const lastMsg = next[next.length - 1];
      if (!lastMsg || (lastMsg.content !== prompt && !(step === 1 && lastMsg.content === QUIZ_INTRO_MSG))) {
        next.push({ role: "assistant", content: prompt });
      }
      return next;
    });
  };

  const finishInlineQuiz = () => {
    srcRef.current = "form";
    setStretchSet(true);
    setZonesSet(true);
    setRefining(true);
    setChatIntent("refine");
    setAsked(ALL_TOPICS_ASKED);
    setChatDone(true);
    setRevealed(true);
    setQuick(REFINE_CHIPS);
    setChatMsgs((prev) => {
      const doneMsg =
        "ได้คำตอบครบ 5 ข้อแล้วครับ 🎉 รูมจัดอันดับรถจากคำตอบของคุณให้แล้ว (คะแนนมาจากสูตรเดียวกันทุกคัน ไม่ใช่ AI เดา) อยากให้เทียบคันไหน ขอถูกกว่านี้ หรือถามอะไรเกี่ยวกับผลนี้ พิมพ์บอกรูมได้เลยครับ";
      const next: ChatMsg[] = [
        ...prev,
        { role: "user", content: stepSummaryText(5) },
        { role: "assistant", content: doneMsg },
      ];
      setPicksAt(next.length);
      return next;
    });
    setTimeout(() => scrollTo(resultsTop.current), 350);
  };

  const advanceQuizStep = (fromStep: number) => {
    if (fromStep < 5) {
      const nextStep = fromStep + 1;
      setChatMsgs((prev) => [
        ...prev,
        { role: "user", content: stepSummaryText(fromStep) },
        { role: "assistant", content: QUIZ_STEP_PROMPT[nextStep] },
      ]);
      setQuizStep(nextStep);
    } else {
      finishInlineQuiz();
    }
  };

  const sendChat = async (text: string | null, override: Record<string, unknown> = {}) => {
    const trimmed = text ? text.trim() : null;

    // Entering the 5 inline questions from Welcome or Consult opens Step 1 right inside the chat stream
    if (!refining && chatIntent !== "quiz" && trimmed && START_RECOMMEND_CHIP_RE.test(trimmed)) {
      startInlineQuiz(1, trimmed);
      return;
    }

    if (trimmed === "เตรียมคำถามไปโชว์รูมให้หน่อย" && data && data.results.length > 0) {
      const top1 = data.results[0];
      const top3 = data.results.slice(0, 3);
      const links: ChatLink[] = [
        { label: `📄 เปิดคู่มือไปโชว์รูม 1 แผ่น (${top1.name})`, url: `/car/${top1.id}#prep`, kind: "internal" },
      ];
      if (top3.length >= 2) {
        links.push({
          label: `⚖️ พิมพ์ใบเทียบไปโชว์รูม ${top3.length} คัน`,
          url: `/compare?ids=${top3.map((x) => x.id).join(",")}#showroom-guide`,
          kind: "internal",
        });
      }
      setChatMsgs((prev) => [
        ...prev,
        { role: "user", content: trimmed },
        {
          role: "assistant",
          content:
            `จัดให้เลยครับ! น้องรูมเตรียม "คู่มือไปโชว์รูม & ไฟแนนซ์ 1 แผ่น" สำหรับ ${top1.name} ไว้ให้ครบแล้ว ทั้งเรื่องรุ่นย่อยจริง ลุยน้ำท่วม ศูนย์บริการ-รออะไหล่ แบตเตอรี่ และเช็กลิสต์คุยไฟแนนซ์ (กดพิมพ์ PDF ถือไปโชว์รูมได้เลย) กดเปิดจากลิงก์ด้านล่างนี้ครับ 👇`,
          links,
        },
      ]);
      setChatInput("");
      setQuick(REFINE_CHIPS);
      return;
    }

    // Instant warm transitions for the welcome Q&A choices (no unnecessary API lag)
    if (trimmed === "💬 ถาม-คุยเรื่องรถทั่วไป") {
      setChatIntent("consult");
      setChatMsgs((prev) => [
        ...prev,
        { role: "user", content: trimmed },
        {
          role: "assistant",
          content:
            "ได้เลยครับ คุยกันสบายๆ เลย! พิมพ์ถามเรื่องรถที่อยากรู้ หรือเลือกหัวข้อด้านล่างได้เลยครับ ถ้าพร้อมให้รูมช่วยคัดรถที่ใช่จาก 263 รุ่นเมื่อไหร่บอกได้ตลอดเลยครับ",
        },
      ]);
      setChatInput("");
      setQuick(CONSULT_GENERAL_CHIPS);
      return;
    }
    if (trimmed === "🔍 ถามราคา / เทียบรุ่นที่เล็งไว้") {
      setChatIntent("consult");
      setChatMsgs((prev) => [
        ...prev,
        { role: "user", content: trimmed },
        {
          role: "assistant",
          content:
            "จัดไปครับ! รูมมีข้อมูลราคาและสเปกรถใหม่ในไทยครบ 263 รุ่น พิมพ์ชื่อรุ่นที่อยากเช็กราคาหรืออยากให้เทียบได้เลยครับ เช่น \"Corolla Cross กับ HR-V ต่างกันยังไง?\" หรือ \"Subaru WRX ราคาเท่าไร?\"",
        },
      ]);
      setChatInput("");
      setQuick(CONSULT_LOOKUP_CHIPS);
      return;
    }

    const wasWelcome = chatIntent === "welcome";
    if (wasWelcome && trimmed) setChatIntent("consult");

    // In "quiz" mode, typed text is a side-question answered gently via "consult" so the inline quiz card stays open;
    // in "refine" mode, typed text updates or discusses the ranked results via "refine".
    const effectiveIntent: "consult" | "refine" = refining || chatIntent === "refine" ? "refine" : "consult";

    const msgs = trimmed ? [...chatMsgs, { role: "user" as const, content: trimmed }] : chatMsgs;
    if (trimmed) setChatMsgs(msgs);
    setChatInput("");
    if (chatIntent !== "quiz") setQuick([]);
    setChatBusy(true);
    try {
      const sent = {
        ...criteria,
        payment: null,
        monthly_income: null,
        budget: budgetSet ? criteria.budget : null,
        budget_stretch: stretchSet ? stretch : null,
        priorities: zonesSet ? zones : null,
        ...override,
      };
      const apiMessages = msgs.map(({ role, content }) => ({ role, content }));
      const apiAsked = effectiveIntent === "refine" ? ALL_TOPICS_ASKED : asked;
      const r: any = await postJSON("/api/chat", { messages: apiMessages, criteria: sent, asked: apiAsked, intent: effectiveIntent });
      const links: ChatLink[] | undefined = Array.isArray(r.links) && r.links.length ? r.links : undefined;
      if (effectiveIntent === "refine") srcRef.current = "refine";
      applyChatCriteria(r.criteria);

      // If user in Welcome/Consult typed criteria directly (e.g. "มีงบ 8 แสน มีลูกเล็ก"), smoothly bring them into the inline quiz at the first missing step!
      if (chatIntent !== "quiz" && effectiveIntent === "consult" && (r.next_topic || r.done)) {
        const c = r.criteria || {};
        const hasBudget = !!(c.budget || budgetSet);
        const hasLife = (Array.isArray(c.lifestyles) && c.lifestyles.length > 0) || lifestyles.length > 0;
        const hasFuel = (Array.isArray(c.fuel_preferred) && c.fuel_preferred.length > 0) || fuelPref.length > 0;
        const nextStep = !hasBudget ? 1 : !hasLife ? 2 : !hasFuel ? 4 : 5;
        setChatIntent("quiz");
        setQuizStep(nextStep);
        setQuick([]);
        setChatMsgs([...msgs, { role: "assistant", content: r.reply || QUIZ_STEP_PROMPT[nextStep], links }]);
      } else {
        setChatMsgs([...msgs, { role: "assistant", content: r.reply, links }]);
        setAsked(r.asked);
        if (chatIntent !== "quiz") setQuick(r.quick_replies || []);
        setChatEngine(r.engine);
        if (r.done) {
          setChatDone(true);
          setRevealed(true);
          if (!chatDone) setPicksAt(msgs.length + 1);
        }
      }
    } catch {
      setChatMsgs([...msgs, { role: "assistant", content: "ขอโทษครับ ตอนนี้ที่ปรึกษาตอบไม่ได้ ลองพิมพ์คำถามใหม่ หรือตอบจากตัวเลือกในการ์ดด้านบนได้เลยครับ" }]);
    } finally {
      setChatBusy(false);
    }
  };

  const restartChat = () => {
    clearLastCriteria();
    setRefining(false);
    srcRef.current = null;
    setQuizStep(1);
    setChatIntent("quiz");
    setChatMsgs([{ role: "assistant", content: QUIZ_INTRO_MSG }]);
    setAsked([]);
    setQuick([]);
    setChatInput("");
    setChatDone(false);
    setPicksAt(null);
    setExplainText("");
    setExplainBusy(false);
    setRevealed(false);
    setData(null);
    setPrevRank({});
    lastRanks.current = {};
    setErr(null);
    setOpen(null);
    setBudgetK(800);
    setBudgetSet(false);
    setBudgetText("");
    setStretch(0.15);
    setStretchSet(false);
    setZones({ budget: 3, lifestyle: 3, design: 1, powertrain: 2, brand: 1 });
    setZonesSet(false);
    setLifestyles([]);
    setBodies([]);
    setBrandOnly([]);
    setBrandPref([]);
    setBrandExclude([]);
    setSeatsMin(null);
    setNoEv(false);
    setFuelPref([]);
    setNcapMin(false);
  };

  useEffect(() => { chatEnd.current?.scrollIntoView({ behavior: "smooth", block: "nearest" }); }, [chatMsgs, chatBusy, explainText, quizStep, chatIntent]);

  // once the chat has covered every topic, the chat lists the top 10 and the advisor explains the top 3 (spec 5.4)
  // and re-explains whenever the user changes something afterwards
  useEffect(() => {
    if (!chatDone || !data || data.results.length === 0) return;
    const t = setTimeout(async () => {
      setExplainBusy(true);
      try {
        const r = await postJSON<{ text: string }>("/api/explain", criteria);
        setExplainText(r.text);
      } catch {
        setExplainText("");
      } finally {
        setExplainBusy(false);
      }
    }, 400);
    return () => clearTimeout(t);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [chatDone, data]);

  // the phone "see results" button hides while the results are already on screen
  const [resultsInView, setResultsInView] = useState(false);
  useEffect(() => {
    const el = resultsTop.current;
    if (!el || typeof IntersectionObserver === "undefined") return;
    const io = new IntersectionObserver(([e]) => setResultsInView(e.isIntersecting), { threshold: 0.05 });
    io.observe(el);
    return () => io.disconnect();
  }, []);

  const scrollTo = (el: HTMLElement | null) => el?.scrollIntoView({ behavior: "smooth", block: "start" });

  // re-rank automatically whenever anything changes — the demo moment in spec 6
  useEffect(() => {
    if (!revealed) return;
    const t = setTimeout(async () => {
      setLoading(true);
      setErr(null);
      try {
        const json = await postJSON<Resp>("/api/v2/recommend", criteria, searchLogHeaders(logSource()));
        saveLastCriteria(criteria);
        setPrevRank(lastRanks.current);
        lastRanks.current = Object.fromEntries(json.results.map((r) => [r.id, r.rank]));
        setData(json);
      } catch (e) {
        setErr("ตอนนี้ดึงผลการจัดอันดับไม่ได้ (" + (e as Error).message + ") ลองเปลี่ยนเงื่อนไขอีกครั้ง หรือรีเฟรชหน้านี้");
      } finally {
        setLoading(false);
      }
    }, 250);
    return () => clearTimeout(t);
  }, [criteria, revealed]);

  const manualMissing = [
    !budgetSet && "กรอกงบซื้อรถ",
    lifestyles.length === 0 && "เลือกการใช้งานอย่างน้อย 1 ข้อ",
    fuelPref.length === 0 && "เลือกขุมพลังที่อยากได้ (หรือกด อะไรก็ได้ / ยังไม่แน่ใจ)",
  ].filter(Boolean) as string[];
  // which car the user opens after seeing the ranking (anonymous validation log)
  const clickResult = (r: { id: number; rank: number; name: string }, action: ResultClickAction) =>
    logResultClick({ car_id: r.id, rank: r.rank, action, source: logSource(), car_name: r.name, search_id: data?.search_id });

  const toggle = (arr: string[], v: string, set: (x: string[]) => void) =>
    set(arr.includes(v) ? arr.filter((x) => x !== v) : [...arr, v]);

  const popularInCatalog = useMemo(() => {
    const base = POPULAR_BRANDS.filter((b) => BRANDS.includes(b));
    const extras = brandPref.filter((b) => !base.includes(b));
    return [...base, ...extras];
  }, [BRANDS, brandPref]);

  const visibleBrands = useMemo(() => {
    if (!showAllBrands) return popularInCatalog.length ? popularInCatalog : BRANDS;
    const t = brandQuery.trim().toLowerCase();
    return t ? BRANDS.filter((b) => b.toLowerCase().includes(t)) : BRANDS;
  }, [showAllBrands, popularInCatalog, BRANDS, brandQuery]);

  const hiddenBrandCount = Math.max(0, BRANDS.length - popularInCatalog.length);

  const summaryPills = useMemo(() => {
    const out: string[] = [];
    if (budgetSet) out.push(`งบ ${baht(Math.round(budgetK * 1000))} บ.`);
    if (lifestyles.length) {
      const names = lifestyles.slice(0, 2).map((k) => LIFESTYLES.find((l) => l.key === k)?.label.split(" ")[0] || k);
      out.push(lifestyles.length > 2 ? `${names.join(", ")} +${lifestyles.length - 2}` : names.join(", "));
    }
    if (bodies.length) {
      const names = bodies.slice(0, 2).map((k) => BODIES.find((b) => b.key === k)?.label || k);
      out.push(bodies.length > 2 ? `${names.join(", ")} +${bodies.length - 2}` : names.join(", "));
    }
    if (fuelPref.length) {
      const names = fuelPref.map((k) => FUELS.find((f) => f.key === k)?.label || k);
      out.push(names.join("/"));
    }
    if (brandPref.length) out.push(brandPref.slice(0, 2).join(", ") + (brandPref.length > 2 ? ` +${brandPref.length - 2}` : ""));
    return out;
  }, [budgetSet, budgetK, lifestyles, bodies, fuelPref, brandPref]);


  // Post-test questionnaire: pops up once per browser, a short while after the first results appear
  const [surveyOpen, setSurveyOpen] = useState(false);
  const hasResults = revealed && !!data && data.results.length > 0;
  useEffect(() => {
    if (!hasResults) return;
    try { if (window.localStorage.getItem(SURVEY_SEEN_KEY)) return; } catch { /* storage blocked: still prompt */ }
    const t = setTimeout(() => {
      setSurveyOpen(true);
      try { window.localStorage.setItem(SURVEY_SEEN_KEY, new Date().toISOString()); } catch { /* ignore */ }
    }, SURVEY_DELAY_MS);
    return () => clearTimeout(t);
  }, [hasResults]);
  useEffect(() => {
    if (!surveyOpen) return;
    const onKey = (e: KeyboardEvent) => { if (e.key === "Escape") setSurveyOpen(false); };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [surveyOpen]);

  return (
    <div className="v2 wrap">
      <header className="hero">
        <div className="hero-row">
          {/* eslint-disable-next-line @next/next/no-img-element */}
          <img src="/mascot/room-34.png" alt="น้องรูม (VROOMI) เพื่อนซี้ AI ด้านรถยนต์ของ KUI CAR" className="hero-mascot" />
          <div>
            <h1>หาคันที่ใช่กับน้องรูม (VROOMI)</h1>
            <p>KUI CAR (คุยคาร์) เข้าใจคนก่อนแนะนำรถ: ตอบ 5 ข้อสั้นๆ ในแชทกับน้องรูม ดูอันดับรถที่เข้ากับงบและการใช้งานพร้อมที่มาทุกคะแนน แล้วพิมพ์คุยถาม-ปรับผลต่อได้ทันที</p>
          </div>
        </div>
      </header>

      <div className={`layout ${!revealed ? "chat-first" : ""}`}>
        {/* ------------------------------------------------ left: Unified VROOMI Chat + Inline 5 Questions */}
        <section className="panel" ref={panelTop}>
          {(() => {
            const QSTEPS = [
              { n: 1, short: "1 งบ", ok: budgetSet },
              { n: 2, short: "2 การใช้", ok: lifestyles.length > 0 },
              { n: 3, short: "3 ทรง/แบรนด์", ok: true },
              { n: 4, short: "4 ขุมพลัง", ok: fuelPref.length > 0 },
              { n: 5, short: "5 น้ำหนัก", ok: true },
            ];
            const stepMissing =
              quizStep === 1
                ? (!budgetSet ? ["กรอกงบซื้อรถ"] : [])
                : quizStep === 2
                  ? (!lifestyles.length ? ["เลือกการใช้งานอย่างน้อย 1 ข้อ"] : [])
                  : quizStep === 4
                    ? (!fuelPref.length ? ["เลือกขุมพลังที่อยากได้ (หรือกด อะไรก็ได้)"] : [])
                    : quizStep === 5
                      ? manualMissing
                      : [];
            return (
              <div className="chat" ref={chatTop}>
                <div className="chat-bar" aria-label={chatIntent === "quiz" ? "ความคืบหน้า 5 คำถาม" : "สถานะการสนทนากับน้องรูม"}>
                  {chatIntent === "quiz" ? (
                    <>
                      <div className="chat-bar-top">
                        <span className="chat-step-lbl">
                          คำถามที่ {quizStep} / 5 <small className="chat-step-sub">· ตอบสั้นๆ ในแชทนี้ได้เลย</small>
                        </span>
                        <div className="chat-bar-acts">
                          {revealed && (
                            <button
                              type="button"
                              className="start-rec-btn"
                              onClick={() => { setChatIntent("refine"); setQuick(REFINE_CHIPS); }}
                            >
                              ✓ กลับไปคุยเรื่องผลนี้
                            </button>
                          )}
                          <button
                            type="button"
                            className="restart"
                            disabled={chatBusy}
                            onClick={() => {
                              setChatIntent("consult");
                              setQuick(CONSULT_GENERAL_CHIPS);
                            }}
                          >
                            💬 คุยทั่วไป
                          </button>
                          <button type="button" className="restart" onClick={restartChat} disabled={chatBusy} title="เริ่มใหม่ตั้งแต่ต้น">
                            ↺ เริ่มใหม่
                          </button>
                        </div>
                      </div>
                      <div className="cprog" role="progressbar" aria-valuenow={quizStep * 20} aria-valuemin={0} aria-valuemax={100}>
                        <span style={{ width: `${quizStep * 20}%` }} />
                      </div>
                      <div className="csteps">
                        {QSTEPS.map((s) => (
                          <button
                            key={s.n}
                            type="button"
                            className={`cstep cstep-btn ${quizStep === s.n ? "now" : s.ok ? "ok" : ""}`}
                            onClick={() => setQuizStep(s.n)}
                          >
                            {s.ok && quizStep !== s.n ? "✓ " : ""}{s.short}
                          </button>
                        ))}
                      </div>
                    </>
                  ) : chatIntent === "refine" ? (
                    <>
                      <div className="chat-bar-top">
                        <span className="chat-step-lbl">
                          ✓ ครบ 5 ข้อแล้ว · คุยต่อเรื่องผลนี้
                        </span>
                        <div className="chat-bar-acts">
                          <button
                            type="button"
                            className="restart"
                            disabled={chatBusy}
                            onClick={() => { setChatIntent("quiz"); setQuizStep(1); }}
                          >
                            ✎ แก้คำตอบ 5 ข้อ
                          </button>
                          <button type="button" className="restart" onClick={restartChat} disabled={chatBusy} title="เริ่มใหม่ตั้งแต่ต้น">
                            ↺ เริ่มใหม่
                          </button>
                        </div>
                      </div>
                      {summaryPills.length > 0 && (
                        <div className="csum" aria-label="เงื่อนไขที่คุณเลือกไว้">
                          {summaryPills.map((p) => <span key={p} className="csum-pill">{p}</span>)}
                        </div>
                      )}
                    </>
                  ) : (
                    <div className="chat-bar-top">
                      <span className="chat-step-lbl">
                        💬 โหมดคุยปรึกษากับน้องรูม
                        <small className="chat-step-sub"> · ถามเรื่องรถ เช็กราคา หรือเริ่มหารถได้เลย</small>
                      </span>
                      <div className="chat-bar-acts">
                        <button
                          type="button"
                          className="start-rec-btn"
                          onClick={() => startInlineQuiz(1, "🎯 ช่วยหารถที่ใช่ให้หน่อย (5 คำถามสั้นๆ)")}
                          disabled={chatBusy}
                        >
                          🎯 เริ่มตอบ 5 ข้อในแชท
                        </button>
                        {chatMsgs.length > 1 && (
                          <button type="button" className="restart" onClick={restartChat} disabled={chatBusy} title="เริ่มบทสนทนาใหม่ตั้งแต่ต้น">
                            ↺ เริ่มใหม่
                          </button>
                        )}
                      </div>
                    </div>
                  )}
                </div>

                <div className="msgs" aria-live="polite">
                  {/* the top-10 list sits right after the message that finished the questions; follow-up
                      questions and answers come below it, so the newest reply is always at the bottom */}
                  {[...chatMsgs.slice(0, picksAt ?? chatMsgs.length), null, ...chatMsgs.slice(picksAt ?? chatMsgs.length)].map((m, i) =>
                    m === null ? (
                      <React.Fragment key="picks">
                        {chatDone && data && data.results.length > 0 && (
                          <div className="picks" aria-label="รถ 10 อันดับที่แนะนำ">
                            <div className="picks-head">รถ {Math.min(10, data.results.length)} คันที่แนะนำสำหรับคุณ</div>
                            {data.results.slice(0, 10).map((r) => (
                              <button key={r.id} className="pick" onClick={() => { clickResult(r, "chat_pick"); setOpen(r.id); scrollTo(resultsTop.current); }}>
                                <span className="pr">{r.rank}</span>
                                <span className="pn">
                                  {r.name}
                                  <small>
                                    {baht(r.price)} บาท
                                    {r.over_budget ? ` · ${r.over_budget.label}` : (r.budget_diff ?? 0) < 0 ? ` · อยู่ในงบ (ประหยัด ${baht(Math.abs(r.budget_diff!))} บ.)` : " · ตรงงบ"}
                                    {r.fuelType === "ev" && r.ev_range_km ? ` · วิ่ง ${baht(r.ev_range_km)} กม./ชาร์จ` : r.consumption ? ` · ${r.consumption}` : ""}
                                    {r.safety_warning ? ` · ⚠️ ${r.safety_warning}` : ""}
                                  </small>
                                  <span className="pick-reason">{recommendationReason(r)}</span>
                                </span>
                                <span className="ps">
                                  {Math.round(r.score)}%
                                  <small className="ps-fit">สเปก {Math.round(r.fit_score ?? r.score)}%</small>
                                </span>
                              </button>
                            ))}
                            {explainBusy && !explainText && <div className="bubble assistant typing"><span /><span /><span /></div>}
                            {explainText && <div className="bubble assistant explain">{explainText}</div>}
                            <div className="picks-acts">
                              <button type="button" className="see-all" onClick={() => scrollTo(resultsTop.current)}>ดูรายละเอียดและสเปกครบ ↓</button>
                              <Link href={`/compare?ids=${data.results.slice(0, 3).map((x) => x.id).join(",")}`} className="picks-act">
                                ⚖️ เทียบ Top {Math.min(3, data.results.length)} ข้างกัน
                              </Link>
                              <Link href={`/car/${data.results[0].id}#prep`} className="picks-act primary">
                                📄 ใบไปโชว์รูมอันดับ 1
                              </Link>
                            </div>
                          </div>
                        )}
                      </React.Fragment>
                    ) : m.role === "assistant" ? (
                      <div key={i} className="msg-row">
                        {/* eslint-disable-next-line @next/next/no-img-element */}
                        <img src="/mascot/room-avatar.png" alt="น้องรูม" className="msg-av" />
                        <div className="bubble assistant">
                          <div>{m.content}</div>
                          {m.links && m.links.length > 0 && (
                            <div className="chat-links" aria-label="ลิงก์รถที่เกี่ยวข้อง">
                              {m.links.map((lk, idx) =>
                                lk.kind === "external" || lk.url.startsWith("http") ? (
                                  <a key={idx} href={lk.url} target="_blank" rel="noopener noreferrer" className="chat-link ext">
                                    🌐 {lk.label}
                                  </a>
                                ) : (
                                  <Link key={idx} href={lk.url} className="chat-link int">
                                    📄 {lk.label}
                                  </Link>
                                )
                              )}
                            </div>
                          )}
                        </div>
                      </div>
                    ) : (
                      <div key={i} className="bubble user">{m.content}</div>
                    )
                  )}

                  {chatBusy && (
                    <div className="msg-row">
                      {/* eslint-disable-next-line @next/next/no-img-element */}
                      <img src="/mascot/room-avatar.png" alt="น้องรูมกำลังพิมพ์" className="msg-av bob" />
                      <div className="bubble assistant typing"><span /><span /><span /></div>
                    </div>
                  )}

                  {chatIntent === "quiz" && !chatBusy && (
                    <div className="chat-quiz-card" aria-label={`คำถามที่ ${quizStep} จาก 5`}>
                      {quizStep === 1 && (
                        <div className="qstep">
                          <h2>1. งบซื้อรถ</h2>
                          <label className="sub">เลือกช่วงงบที่ตั้งไว้ <b className="req">จำเป็น</b> <small>(แตะได้เลยไม่ต้องพิมพ์)</small></label>
                          <div className="chips">
                            {BUDGET_RANGES.map((b) => (
                              <button key={b.v} type="button" className={`chip ${budgetSet && budgetK * 1000 === b.v ? "on" : ""}`} onClick={() => setBudgetFrom(String(b.v))}>
                                {b.label}
                              </button>
                            ))}
                          </div>
                          <label className="sub" htmlFor="budget">หรือพิมพ์งบเฉพาะเอง (บาท)</label>
                          <div className="money">
                            <input id="budget" inputMode="numeric" autoComplete="off" placeholder="เช่น 900,000" value={budgetText} onChange={(e) => setBudgetFrom(e.target.value)} />
                            <span>บาท</span>
                          </div>
                          <label className="sub">ยอมเกินงบได้แค่ไหน</label>
                          <div className="chips">
                            {STRETCH.map((s) => (
                              <button key={s.v} type="button" className={`chip ${stretch === s.v ? "on" : ""}`} onClick={() => { setStretch(s.v); setStretchSet(true); }}>{s.label}</button>
                            ))}
                          </div>
                        </div>
                      )}

                      {quizStep === 2 && (
                        <div className="qstep">
                          <h2>2. รถคันนี้จะอยู่ในชีวิตคุณแบบไหน? <b className="req">จำเป็น</b></h2>
                          <p className="muted small" style={{ margin: "0 0 10px" }}>เลือกได้หลายข้อตามการใช้งานจริงของคุณ</p>
                          <div className="life-grid">
                            {LIFESTYLES.map((l) => (
                              <button key={l.key} type="button" className={`life-card ${lifestyles.includes(l.key) ? "on" : ""}`} onClick={() => toggle(lifestyles, l.key, setLifestyles)}>
                                <span className="life-ic" aria-hidden>{l.icon}</span>
                                <span>{l.label}</span>
                              </button>
                            ))}
                          </div>
                        </div>
                      )}

                      {quizStep === 3 && (
                        <div className="qstep">
                          <h2>3. ทรงรถและแบรนด์ที่ชอบ <small>(ไม่เลือกก็ได้)</small></h2>
                          <label className="sub">ทรงรถที่ชอบ <small>(เลือกได้หลายแบบ หรือกด ทรงไหนก็ได้)</small></label>
                          <div className="chips">
                            <button type="button" className={`chip ${bodies.length === 0 ? "on" : ""}`} onClick={() => setBodies([])}>ทรงไหนก็ได้ / ยังไม่แน่ใจ</button>
                            {BODIES.map((b) => (
                              <button key={b.key} type="button" className={`chip ${bodies.includes(b.key) ? "on" : ""}`} onClick={() => toggle(bodies, b.key, setBodies)}>{b.label}</button>
                            ))}
                          </div>
                          <label className="sub">แบรนด์ที่ชอบ <small>(เลือกได้หลายแบรนด์ หรือกด แบรนด์ไหนก็ได้ · ไม่ตัดแบรนด์อื่น)</small></label>
                          {showAllBrands && (
                            <input
                              type="search"
                              className="brand-search"
                              placeholder="ค้นหาแบรนด์ เช่น Volvo, Tesla, GWM…"
                              value={brandQuery}
                              onChange={(e) => setBrandQuery(e.target.value)}
                              aria-label="ค้นหาแบรนด์รถ"
                            />
                          )}
                          <div className="chips small">
                            <button type="button" className={`chip ${brandPref.length === 0 ? "on" : ""}`} onClick={() => setBrandPref([])}>แบรนด์ไหนก็ได้ / ยังไม่แน่ใจ</button>
                            {visibleBrands.map((b) => (
                              <button key={b} type="button" className={`chip ${brandPref.includes(b) ? "on" : ""}`} onClick={() => toggle(brandPref, b, setBrandPref)}>{b}</button>
                            ))}
                            {hiddenBrandCount > 0 && (
                              <button
                                type="button"
                                className="chip chip-more"
                                onClick={() => { setShowAllBrands((v) => !v); setBrandQuery(""); }}
                                aria-expanded={showAllBrands}
                              >
                                {showAllBrands ? "ย่อรายการแบรนด์" : `ดูแบรนด์อื่น (+${hiddenBrandCount})`}
                              </button>
                            )}
                          </div>
                          {brandExclude.length > 0 && (
                            <div className="excl">
                              ไม่เอาแบรนด์: {brandExclude.join(", ")}
                              <button type="button" className="chip" onClick={() => setBrandExclude([])}>ล้าง</button>
                            </div>
                          )}
                        </div>
                      )}

                      {quizStep === 4 && (
                        <div className="qstep">
                          <h2>4. ขุมพลังที่อยากได้ <b className="req">จำเป็น</b></h2>
                          <p className="muted small" style={{ margin: "0 0 10px" }}>เลือกได้หลายแบบ หรือกด &quot;อะไรก็ได้ / ยังไม่แน่ใจ&quot; เพื่อให้ทุกคันได้คะแนนเท่ากัน</p>
                          <div className="chips">
                            {FUELS.map((f) => (
                              <button key={f.key} type="button" className={`chip ${fuelPref.includes(f.key) ? "on" : ""}`} onClick={() => toggleFuel(f.key)}>{f.label}</button>
                            ))}
                          </div>
                          <p className="muted small" style={{ margin: "10px 0 0" }}>ตรงที่เลือกได้เต็ม · แบบใกล้เคียงได้ครึ่ง (ไฮบริดใกล้กับน้ำมันและไฟฟ้า, น้ำมันใกล้กับดีเซล) · อะไรก็ได้ / ยังไม่แน่ใจ = ทุกคันได้คะแนนขุมพลังเท่ากัน</p>
                        </div>
                      )}

                      {quizStep === 5 && (
                        <div className="qstep">
                          <h2>5. จัดน้ำหนักความสำคัญ 5 ด้าน <small>(แตะ 1–3 หรือใช้ค่าตั้งต้น)</small></h2>
                          <div className="mpicker" aria-label="กำหนดระดับความสำคัญ 5 ด้าน">
                            <div className="mpicker-legend">
                              <span><b>3</b> สำคัญที่สุด</span>
                              <span><b>2</b> สำคัญ</span>
                              <span><b>1</b> ไม่ค่อยสำคัญ</span>
                            </div>
                            {CARDS.map((c) => (
                              <div key={c.key} className="mprow">
                                <div className="mpl">
                                  <span className="mp-name"><span aria-hidden>{c.icon}</span> {c.label}</span>
                                  <span className="cw" style={{ color: CRIT_COLOR[c.key] }}>{wLabel(c.key)}</span>
                                </div>
                                <span className="seg" role="radiogroup" aria-label={c.label}>
                                  {ZONES.map(({ z, label }) => (
                                    <button
                                      key={z}
                                      type="button"
                                      role="radio"
                                      aria-checked={zones[c.key] === z}
                                      title={label}
                                      className={zones[c.key] === z ? "on" : ""}
                                      style={zones[c.key] === z ? { background: CRIT_COLOR[c.key], borderColor: CRIT_COLOR[c.key] } : undefined}
                                      onClick={() => { setZones({ ...zones, [c.key]: z }); setZonesSet(true); }}
                                    >
                                      {z}
                                    </button>
                                  ))}
                                </span>
                              </div>
                            ))}
                          </div>
                          <div className="wbar" aria-label="น้ำหนักแต่ละเกณฑ์">
                            {CARDS.map((c) => (
                              <div key={c.key} style={{ width: `${weights[c.key]}%`, background: CRIT_COLOR[c.key] }} title={`${c.label} ${weights[c.key]}%`} />
                            ))}
                          </div>
                        </div>
                      )}

                      <div className="quiz-nav">
                        {quizStep > 1 ? (
                          <button type="button" className="btn btn-s btn-ghost" onClick={() => setQuizStep((s) => Math.max(1, s - 1))}>← ย้อนกลับ</button>
                        ) : <span />}
                        <div className="nav-right">
                          {quizStep === 3 && (
                            <button type="button" className="btn btn-s btn-ghost" onClick={() => advanceQuizStep(3)}>
                              ข้ามข้อนี้ →
                            </button>
                          )}
                          {quizStep === 4 && fuelPref.length === 0 && (
                            <button
                              type="button"
                              className="btn btn-s btn-ghost"
                              onClick={() => {
                                setFuelPref(["any"]);
                                setChatMsgs((prev) => [
                                  ...prev,
                                  { role: "user", content: "ขุมพลังอะไรก็ได้ / ยังไม่แน่ใจ" },
                                  { role: "assistant", content: QUIZ_STEP_PROMPT[5] },
                                ]);
                                setQuizStep(5);
                              }}
                            >
                              ข้าม (อะไรก็ได้) →
                            </button>
                          )}
                          {quizStep < 5 ? (
                            <button
                              type="button"
                              className="btn btn-s btn-primary"
                              disabled={stepMissing.length > 0}
                              onClick={() => advanceQuizStep(quizStep)}
                            >
                              ถัดไป (ข้อ {quizStep}/5) →
                            </button>
                          ) : (
                            <button
                              type="button"
                              className="btn btn-s btn-primary"
                              disabled={manualMissing.length > 0}
                              onClick={finishInlineQuiz}
                            >
                              {revealed ? "อัปเดตผลและกลับไปคุยต่อ ↗" : zonesSet ? "🎯 ดูรถที่เหมาะกับคุณ ↗" : "ข้ามไปดูผลทันที ↗"}
                            </button>
                          )}
                        </div>
                      </div>
                      {stepMissing.length > 0 && (
                        <p className="hint" style={{ marginTop: 8 }}>ยังขาด: {stepMissing.join(" และ ")}</p>
                      )}
                    </div>
                  )}

                  <div ref={chatEnd} />
                </div>

                {quick.length > 0 && !chatBusy && chatIntent !== "quiz" && (
                  <div className="chips quick">
                    {quick.map((q) => <button key={q} className={`chip ${q.startsWith("🎯") ? "chip-rec" : ""}`} onClick={() => sendChat(q)}>{q}</button>)}
                  </div>
                )}

                <form className="ask" onSubmit={(e) => { e.preventDefault(); if (chatInput.trim() && !chatBusy) sendChat(chatInput.trim()); }}>
                  <input
                    value={chatInput}
                    onChange={(e) => setChatInput(e.target.value)}
                    placeholder={
                      chatIntent === "quiz"
                        ? "มีคำถามระหว่างตอบ พิมพ์ถามน้องรูมได้เลย เช่น ไฮบริดดีไหม?"
                        : chatIntent === "refine"
                          ? "พิมพ์ถามต่อ เช่น อันดับ 1 กับ 2 ต่างกันยังไง? หรือ ขอถูกกว่านี้"
                          : "พิมพ์ถามเรื่องรถ เช็กราคา หรือบอกงบให้รูมช่วยหารถได้เลย…"
                    }
                    maxLength={500}
                    aria-label="ข้อความถึงที่ปรึกษา"
                    enterKeyHint="send"
                    autoComplete="off"
                  />
                  <button type="submit" disabled={chatBusy || !chatInput.trim()}>ส่ง</button>
                </form>

                <p className="hint">
                  {revealed
                    ? "ถามเทียบ ขอถูกกว่านี้ หรือปรับงบ พิมพ์ได้เลย อันดับจะเปลี่ยนตาม · กด \"✎ แก้คำตอบ 5 ข้อ\" เพื่อปรับคำตอบได้ตลอด"
                    : chatIntent === "quiz"
                      ? "ตอบครบ 5 ข้อในการ์ดด้านบนได้เลย หรือพิมพ์ถามน้องรูมระหว่างทำก็ได้"
                      : "คุยปรึกษาเรื่องรถได้อิสระ หรือกด 🎯 เพื่อตอบ 5 ข้อในแชทให้น้องรูมจัดอันดับรถจาก 263 รุ่น"}
                  {chatEngine === "rules" && chatMsgs.some((m) => m.role === "user") && " · โหมดอ่านคำสำคัญ (ยังไม่ได้เชื่อม AI)"}
                </p>

                {(zonesSet || revealed) && (
                  <div className="mini">
                    <div className="wbar" aria-label="น้ำหนักแต่ละเกณฑ์">
                      {CARDS.map((c) => (
                        <div key={c.key} style={{ width: `${weights[c.key]}%`, background: CRIT_COLOR[c.key] }} title={`${c.label} ${weights[c.key]}%`} />
                      ))}
                    </div>
                    <div className="legend">{CARDS.map((c) => <span key={c.key}><i style={{ background: CRIT_COLOR[c.key] }} />{c.label} {wLabel(c.key)}</span>)}</div>
                  </div>
                )}
              </div>
            );
          })()}
        </section>

        {/* ------------------------------------------------ right: results / Your Vibe Profile */}
        <section className={`results ${revealed ? "" : "waiting"}`} ref={resultsTop}>
          {!revealed ? (
            <div className="wait">
              <div className="wait-head">
                {/* eslint-disable-next-line @next/next/no-img-element */}
                <img src="/mascot/room-34.png" alt="น้องรูม (VROOMI)" className="wait-mascot" />
                <div>
                  <span className="vibe-badge">✦ YOUR VIBE PROFILE</span>
                  <h2>โปรไฟล์รถในแบบของคุณ</h2>
                  <p className="muted small" style={{ margin: 0 }}>
                    น้องรูมจะอัปเดตโปรไฟล์นี้สดๆ ตามคำตอบของคุณ แล้วจับคู่จาก {cars?.length || 263} รุ่นในไทยให้ทันที
                  </p>
                </div>
              </div>

              <div className="vibe-list" aria-label="สรุปเงื่อนไขที่เก็บได้แล้ว">
                <div className={`vibe-row ${budgetSet ? "ok" : ""}`}>
                  <span className="vibe-ic" aria-hidden>💰</span>
                  <div className="vibe-body">
                    <b>งบซื้อรถ</b>
                    <span>
                      {budgetSet ? `${baht(Math.round(budgetK * 1000))} บาท · ยืดได้ ${Math.round(stretch * 100)}%` : "ยังไม่ได้ระบุงบ"}
                    </span>
                  </div>
                  <button type="button" className="vibe-edit" onClick={() => { setChatIntent("quiz"); setQuizStep(1); scrollTo(panelTop.current); }}>แก้ไข</button>
                </div>

                <div className={`vibe-row ${lifestyles.length > 0 ? "ok" : ""}`}>
                  <span className="vibe-ic" aria-hidden>🧳</span>
                  <div className="vibe-body">
                    <b>การใช้งานหลัก</b>
                    <span>
                      {lifestyles.length > 0
                        ? lifestyles.map((k) => LIFESTYLES.find((l) => l.key === k)?.label || k).join(", ")
                        : "ยังไม่ได้เลือกการใช้งาน"}
                    </span>
                  </div>
                  <button type="button" className="vibe-edit" onClick={() => { setChatIntent("quiz"); setQuizStep(2); scrollTo(panelTop.current); }}>แก้ไข</button>
                </div>

                <div className={`vibe-row ${bodies.length > 0 || chatIntent === "quiz" ? "ok" : ""}`}>
                  <span className="vibe-ic" aria-hidden>🚗</span>
                  <div className="vibe-body">
                    <b>ทรงรถที่ชอบ</b>
                    <span>
                      {bodies.length > 0
                        ? bodies.map((k) => BODIES.find((b) => b.key === k)?.label || k).join(", ")
                        : "ทรงไหนก็ได้ / ยังไม่แน่ใจ"}
                    </span>
                  </div>
                  <button type="button" className="vibe-edit" onClick={() => { setChatIntent("quiz"); setQuizStep(3); scrollTo(panelTop.current); }}>แก้ไข</button>
                </div>

                <div className={`vibe-row ${fuelPref.length > 0 ? "ok" : ""}`}>
                  <span className="vibe-ic" aria-hidden>⚡</span>
                  <div className="vibe-body">
                    <b>ขุมพลังที่อยากได้</b>
                    <span>
                      {fuelPref.length > 0
                        ? fuelPref.includes("any")
                          ? "อะไรก็ได้ / ยังไม่แน่ใจ"
                          : fuelPref.map((k) => FUEL_TH[k] || k).join(", ")
                        : "ยังไม่ได้เลือกขุมพลัง"}
                    </span>
                  </div>
                  <button type="button" className="vibe-edit" onClick={() => { setChatIntent("quiz"); setQuizStep(4); scrollTo(panelTop.current); }}>แก้ไข</button>
                </div>

                <div className={`vibe-row ${brandPref.length > 0 || chatIntent === "quiz" ? "ok" : ""}`}>
                  <span className="vibe-ic" aria-hidden>🏷️</span>
                  <div className="vibe-body">
                    <b>แบรนด์ที่ชอบ</b>
                    <span>{brandPref.length > 0 ? brandPref.join(", ") : "แบรนด์ไหนก็ได้ / ยังไม่แน่ใจ"}</span>
                  </div>
                  <button type="button" className="vibe-edit" onClick={() => { setChatIntent("quiz"); setQuizStep(3); scrollTo(panelTop.current); }}>แก้ไข</button>
                </div>

                <div className="vibe-row ok">
                  <span className="vibe-ic" aria-hidden>⚖️</span>
                  <div className="vibe-body">
                    <b>น้ำหนักความสำคัญ 5 ด้าน</b>
                    <div className="wbar" style={{ marginTop: 6 }}>
                      {CARDS.map((c) => (
                        <div key={c.key} style={{ width: `${weights[c.key]}%`, background: CRIT_COLOR[c.key] }} title={`${c.label} ${weights[c.key]}%`} />
                      ))}
                    </div>
                  </div>
                  <button type="button" className="vibe-edit" onClick={() => { setChatIntent("quiz"); setQuizStep(5); scrollTo(panelTop.current); }}>ปรับ</button>
                </div>
              </div>

              {!revealed && manualMissing.length === 0 && (
                <button type="button" className="go" style={{ marginTop: 16 }} onClick={finishInlineQuiz}>
                  พร้อมแล้ว · ดูรถที่เหมาะกับโปรไฟล์นี้ ↗
                </button>
              )}
            </div>
          ) : (<>
          <div className="rhead">
            <h2>ผลการจับคู่</h2>
            <button className="back-chat" onClick={() => scrollTo(chatTop.current)}>↑ กลับไปคุยต่อ</button>
            {data && <span className="count">ผ่านเงื่อนไข {data.passed_filters} จาก {data.total_cars} คัน {loading && "· กำลังจัดอันดับ…"}</span>}
          </div>

          {err && <div className="alert">{err}</div>}

          {data?.too_few_results && (
            <div className="alert warn">
              เหลือรถ {data.passed_filters} คัน เงื่อนไขที่ตัดรถออกมากที่สุดคือ <b>{data.filter_impact[0]?.label}</b> ({data.filter_impact[0]?.removed} คัน) ลองผ่อนเงื่อนไขนี้ไหม
              {data.near_misses && data.near_misses.length > 0 && (
                <ul className="nm">{data.near_misses.map((m) => <li key={m.id}><Link href={`/car/${m.id}`}>{m.name}</Link> {baht(m.price)} บาท · {m.reason}</li>)}</ul>
              )}
            </div>
          )}
          {data?.affordability?.budget_above_income && (
            <div className="alert warn">
              งบ {baht(Math.round(budgetK * 1000))} บาท ผ่อนราว {baht(data.affordability.budget_installment)} บาท/เดือน คิดเป็น {data.affordability.budget_pct_of_income}% ของรายได้ ซึ่งเกิน 30% ที่แนะนำ
              ลองเพิ่มเงินดาวน์ ผ่อนนานขึ้น หรือดูรถราคาไม่เกินราว {baht(data.affordability.comfortable_price)} บาท (คะแนนและอันดับไม่ได้เปลี่ยนตามรายได้)
            </div>
          )}
          {data?.affordability && (
            <p className="aff-note">รายได้ {baht(data.affordability.income)} บาท/เดือน: ผ่อนสบายถ้ารถไม่เกินราว {baht(data.affordability.comfortable_price)} บาท · {data.affordability.assumptions}</p>
          )}
          {data?.preference_notes && data.preference_notes.length > 0 && (
            <div className="prefs">
              {data.preference_notes.map((n) => <p key={n.kind + n.key}><Link href={`/car/${n.car_id}`}>{n.kind === "brand" ? "แบรนด์ที่คุณชอบ" : "ทรงที่คุณอยากได้"}</Link> · {n.text}</p>)}
            </div>
          )}

          {data?.results.map((r) => {
            const prev = prevRank[r.id];
            const delta = prev ? prev - r.rank : null;
            return (
              <article key={r.id} className={`res ${r.rank <= 3 ? "top" : ""} ${r.rank === 1 ? "lead" : ""}`}>
                <div className="rank">{r.rank}
                  {delta !== null && delta !== 0 && <span className={delta > 0 ? "up" : "down"}>{delta > 0 ? `▲${delta}` : `▼${-delta}`}</span>}
                  {delta === null && Object.keys(prevRank).length > 0 && <span className="new">ใหม่</span>}
                </div>
                <Link href={`/car/${r.id}`} className="res-img" aria-label={`ดูรายละเอียด ${r.name}`} onClick={() => clickResult(r, "detail")}>
                  <CarPhoto photo={r.photo} alt={r.name} className="res-photo" />
                  {r.rank === 1 && <span className="lead-crown">★ อันดับ 1 น้องรูมแนะนำ</span>}
                </Link>
                <div className="info">
                  <Link href={`/car/${r.id}`} className="name" onClick={() => clickResult(r, "detail")}>{r.name}</Link>
                  <div className="meta">{baht(r.price)} บาท · {BODY_TH[r.bodyType] || r.bodyType} · {FUEL_TH[r.fuelType] || r.fuelType} · {r.seats} ที่นั่ง</div>
                  <div className="res-track" aria-label="เทียบกับโจทย์ที่คุณเลือกไว้">
                    {r.over_budget ? (
                      <span className="rt-pill warn">⚠️ {r.over_budget.label}</span>
                    ) : (r.budget_diff ?? 0) < 0 ? (
                      <span className="rt-pill ok">✓ อยู่ในงบ (ประหยัด {baht(Math.abs(r.budget_diff!))} บ.)</span>
                    ) : (
                      <span className="rt-pill ok">✓ ตรงงบพอดี</span>
                    )}
                    {r.lifestyle_detail.map((l) =>
                      l.fit !== null ? (
                        <span key={l.lifestyle} className={`rt-pill ${l.fit >= 0.65 ? "ok" : "mid"}`}>
                          {l.fit >= 0.65 ? "✓" : "△"} {l.label.split(" ")[0]} {Math.round(l.fit * 100)}%
                        </span>
                      ) : null
                    )}
                    {fuelPref.length > 0 && !fuelPref.includes("any") && (
                      <span className={`rt-pill ${(r.criteria.powertrain ?? 0) >= 1 ? "ok" : (r.criteria.powertrain ?? 0) >= 0.5 ? "mid" : "off"}`}>
                        {(r.criteria.powertrain ?? 0) >= 1
                          ? `✓ ขุมพลัง ${FUEL_TH[r.fuelType] || r.fuelType}`
                          : (r.criteria.powertrain ?? 0) >= 0.5
                            ? `≈ ขุมพลังใกล้เคียง (${FUEL_TH[r.fuelType] || r.fuelType})`
                            : `✗ ขุมพลัง ${FUEL_TH[r.fuelType] || r.fuelType}`}
                      </span>
                    )}
                    {bodies.length > 0 && (r.criteria.design ?? 0) >= 0.5 && (
                      <span className={`rt-pill ${r.criteria.design === 1 ? "ok" : "mid"}`}>
                        {r.criteria.design === 1 ? "✓" : "≈"} ทรง {BODY_TH[r.bodyType] || r.bodyType}
                      </span>
                    )}
                    {brandPref.length > 0 && r.criteria.brand === 1 && (
                      <span className="rt-pill ok">✓ แบรนด์ {r.brand}</span>
                    )}
                  </div>
                  <div className="result-reason">
                    {/* eslint-disable-next-line @next/next/no-img-element */}
                    <img src="/mascot/room-avatar.png" alt="" className="rr-av" />
                    <div><strong>ทำไมรูมเลือกคันนี้ให้คุณ</strong> {recommendationReason(r)}</div>
                  </div>
                  {(() => {
                    const specs: { label: string; val: string }[] = [];
                    if (r.fuelType === "ev" && r.ev_range_km) specs.push({ label: "ระยะวิ่ง EV", val: `${baht(r.ev_range_km)} กม./ชาร์จ` });
                    else if (r.consumption) specs.push({ label: "อัตราสิ้นเปลือง", val: r.consumption });
                    if (r.annual_cost) specs.push({ label: "ค่าใช้จ่าย/ปี", val: `~${baht(r.annual_cost.total)} บ.` });
                    const tests = r.crash_tests && r.crash_tests.length > 0 ? r.crash_tests : r.crash_test ? [r.crash_test] : [];
                    const bestAward = tests.find((t) => t.rating);
                    const bestStar = tests.find((t) => t.stars !== null && t.stars !== undefined);
                    if (bestStar) specs.push({ label: "ผลทดสอบชน", val: `${bestStar.stars} ดาว (${bestStar.program})${bestAward ? " + IIHS" : ""}` });
                    else if (bestAward) specs.push({ label: "ผลทดสอบชน", val: `${bestAward.program} ${bestAward.rating}` });
                    else if (r.airbags) specs.push({ label: "ถุงลมนิรภัย", val: `${r.airbags} ใบ` });
                    if (r.warrantyYears) specs.push({ label: "รับประกัน", val: `${r.warrantyYears} ปี${r.warrantyKm && r.warrantyKm < 999999 ? `/${baht(r.warrantyKm)} กม.` : ""}` });
                    if (lifestyles.includes("city") && r.length_mm) specs.push({ label: "ความยาวรถ", val: `${(r.length_mm / 1000).toFixed(2)} ม.` });
                    else if (lifestyles.includes("offroad") && r.ground_clearance_mm) specs.push({ label: "ใต้ท้องรถ", val: `${r.ground_clearance_mm} มม.${r.drivetrain ? ` · ${r.drivetrain}` : ""}` });
                    else if ((lifestyles.includes("cargo") || lifestyles.includes("bulky")) && (r.has_cargo_bed || r.cargo_l)) specs.push({ label: "บรรทุก/ท้าย", val: r.has_cargo_bed ? "กระบะท้าย" : `${r.cargo_l} ลิตร` });
                    else if (r.aftersales_registrations) specs.push({ label: "รถจดใหม่ปี 69", val: `${baht(r.aftersales_registrations)} คัน` });
                    return specs.length > 0 ? (
                      <div className="res-specs" aria-label="สเปกสำคัญเพื่อการตัดสินใจ">
                        {specs.map((s) => (
                          <div key={s.label} className="rs-item">
                            <span>{s.label}</span>
                            <b>{s.val}</b>
                          </div>
                        ))}
                      </div>
                    ) : null;
                  })()}
                  {!r.photo.angles && <PhotoCredit credit={r.photo.credit} />}
                  {r.safety_warning && (
                    <div className="flags">
                      <span className="badge danger">{r.safety_warning}</span>
                    </div>
                  )}
                  <div className="score-pills" aria-label="คะแนนรายด้าน (เต็ม 100)">
                    {CARDS.map((c) => {
                      const val = r.criteria[c.key];
                      return (
                        <span key={c.key} className="sp-pill">
                          <i style={{ background: CRIT_COLOR[c.key] }} />
                          {c.short} <b>{val !== null && val !== undefined ? Math.round(val * 100) : "–"}</b>
                        </span>
                      );
                    })}
                  </div>
                  <div className="acts">
                    <button className="link" onClick={() => { if (open !== r.id) clickResult(r, "score"); setOpen(open === r.id ? null : r.id); }} aria-expanded={open === r.id}>{open === r.id ? "ซ่อนที่มาคะแนน" : "ดูที่มาคะแนน"}</button>
                    <Link href={`/car/${r.id}`} className="link" onClick={() => clickResult(r, "detail")}>รายละเอียดรถ</Link>
                    {r.official_url && (
                      <a href={r.official_url} target="_blank" rel="noopener noreferrer" className="link" onClick={() => clickResult(r, "official")}>เว็บทางการ ↗</a>
                    )}
                    <Link href={`/car/${r.id}#prep`} className="link" onClick={() => clickResult(r, "showroom")}>เตรียมตัวไปโชว์รูม</Link>
                    <span onClickCapture={() => clickResult(r, "compare")}><CompareButton id={r.id} compact /></span>
                  </div>
                  {open === r.id && (
                    <div className="detail">
                      <table>
                        <tbody>
                          {CARDS.map((c) => (
                            <tr key={c.key}>
                              <td>{c.icon} {c.label}</td>
                              <td>{`${Math.round((r.criteria[c.key] as number) * 100)}/100`}</td>
                              <td>น้ำหนัก {wLabel(c.key)}</td>
                              <td><b>+{r.contribution[c.key] ?? 0}</b></td>
                            </tr>
                          ))}
                        </tbody>
                      </table>
                      {r.annual_cost && (
                        <p>ค่าใช้จ่ายต่อปี ~{baht(r.annual_cost.total)} บาท (พลังงาน {baht(r.annual_cost.energy || 0)} + บำรุงรักษา {baht(r.annual_cost.maintenance || 0)})</p>
                      )}
                      {r.lifestyle_detail.map((l) => (
                        <p key={l.lifestyle}>
                          <b>{l.label}</b>: {l.has.length > 0 && <>จุดเด่น: {l.has.join(", ")}</>}
                          {l.missing.length > 0 && <> · ข้อจำกัด: {l.missing.map(formatMissingFeature).join(", ")}</>}
                        </p>
                      ))}
                      {r.estimated_fields.length > 0 && <p className="est">* ข้อมูลบางส่วนของรถคันนี้เป็นค่าประมาณ ยังไม่ได้ยืนยันกับสเปกผู้ผลิต</p>}
                    </div>
                  )}
                </div>
                <div className="score">
                  <div className="num">{Math.round(r.score)}%</div>
                  <div className="lbl">คะแนนรวม</div>
                  <div className="score-sub" aria-label="แยกคะแนนสเปกและงบประมาณ">
                    <span>สเปก <b>{Math.round(r.fit_score ?? r.score)}%</b></span>
                    <span>งบ <b>{Math.round((r.criteria.budget ?? 1) * 100)}%</b></span>
                  </div>
                </div>
              </article>
            );
          })}
          <p className="foot">คะแนนคำนวณจากสูตรเดียวกันทุกคัน AI ไม่ได้เลือกรถเอง <Link href="/how-it-works" className="link">ดูวิธีคิดคะแนน</Link></p>
          <div className="survey">
            <div>
              <b>ช่วยบอกน้องรูมหน่อยว่าเป็นยังไงบ้าง</b>
              <span>แบบสอบถามสั้น ๆ ใช้เวลา 2 นาที เพื่องานค้นคว้าอิสระ ไม่เก็บชื่อ</span>
            </div>
            <button type="button" className="survey-btn" onClick={() => setSurveyOpen(true)}>ตอบแบบสอบถาม 2 นาที</button>
          </div>
          </>)}
        </section>
      </div>

      {revealed && !resultsInView && data && data.results.length > 0 && (
        <button className="jump" onClick={() => scrollTo(resultsTop.current)}>
          ดูผล: อันดับ 1 {data.results[0].name} เข้ากัน {Math.round(data.results[0].score)}%
        </button>
      )}

      {surveyOpen && (
        <div className="sv-back" role="dialog" aria-modal="true" aria-label="แบบสอบถามหลังทดลองใช้" onClick={() => setSurveyOpen(false)}>
          <div className="sv-box" onClick={(e) => e.stopPropagation()}>
            <div className="sv-head">
              <img src="/mascot/room-avatar.png" alt="" width={40} height={40} />
              <div>
                <b>รูมขอเวลา 2 นาทีนะครับ</b>
                <span>ช่วยบอกหน่อยว่าใช้ KUI CAR แล้วเป็นยังไง ไม่เก็บชื่อ ตอบเสร็จกลับมาดูรถต่อได้เลย</span>
              </div>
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

      <style jsx>{`
        .sv-back { position: fixed; inset: 0; z-index: 1000; background: rgba(15, 18, 30, .55); display: flex; align-items: center; justify-content: center; padding: 16px; }
        .sv-box { background: var(--surface, #fff); border-radius: 20px; width: min(680px, 100%); height: min(86vh, 900px); display: flex; flex-direction: column; overflow: hidden; box-shadow: 0 24px 60px rgba(0,0,0,.3); }
        .sv-head { display: flex; gap: 12px; align-items: center; padding: 14px 16px; background: var(--accent-wash); }
        .sv-head img { border-radius: 50%; flex-shrink: 0; }
        .sv-head div { flex: 1; min-width: 0; }
        .sv-head b { display: block; font-size: 16px; }
        .sv-head span { font-size: 13px; color: var(--muted); }
        .sv-x { border: 0; background: transparent; font-size: 18px; cursor: pointer; padding: 6px; }
        .sv-frame { flex: 1; width: 100%; border: 0; }
        .sv-foot { display: flex; justify-content: space-between; align-items: center; padding: 10px 16px; border-top: 1px solid var(--line); font-size: 14px; }
        .sv-foot button { border: 1px solid var(--line); background: transparent; border-radius: 999px; padding: 8px 16px; cursor: pointer; }
        @media (max-width: 600px) { .sv-back { padding: 0; } .sv-box { height: 100%; border-radius: 0; } }
        .v2 { padding-top: 28px; padding-bottom: 96px; }
        .hero { margin-bottom: 20px; }
        .hero-row { display: flex; align-items: center; gap: 16px; }
        .hero-mascot { width: 68px; height: auto; flex-shrink: 0; filter: drop-shadow(0 8px 16px rgba(108, 43, 217, .24)); }
        h1 { font-size: clamp(26px, 3.2vw, 36px); margin: 0 0 6px; letter-spacing: -.5px; line-height: 1.25; }
        .hero p { color: var(--muted); margin: 0; max-width: 62ch; }
        .layout { display: grid; grid-template-columns: minmax(360px, 470px) 1fr; gap: 22px; align-items: start; }
        .layout.chat-first { grid-template-columns: minmax(0, 1.35fr) minmax(300px, 390px); }
        @media (max-width: 960px) { .layout, .layout.chat-first { grid-template-columns: 1fr; } }
        .panel, .results { background: var(--surface); border: 1px solid var(--line); border-radius: 22px; padding: 18px; }
        .panel { position: sticky; top: 80px; max-height: calc(100vh - 96px); overflow: auto; }
        @media (max-width: 960px) { .panel { position: static; max-height: none; } }
        h2 { font-size: 16px; margin: 22px 0 10px; font-weight: 700; }
        h2:first-child { margin-top: 0; }
        h2 small { color: var(--muted); font-weight: 400; font-size: 13px; }
        .mpicker { display: grid; gap: 10px; padding: 12px; border: 1px solid var(--line); border-radius: 16px; background: #FAFBFC; }
        .mpicker-legend { display: flex; flex-wrap: wrap; gap: 6px 12px; font-size: 12px; color: var(--muted); padding-bottom: 6px; border-bottom: 1px solid var(--line-soft); }
        .mpicker-legend b { color: var(--ink); }
        .mprow { display: flex; align-items: center; justify-content: space-between; gap: 8px; }
        .mpl { display: flex; align-items: baseline; gap: 8px; min-width: 0; flex-wrap: wrap; }
        .mp-name { font-size: 14.5px; font-weight: 600; color: var(--ink); }
        .cw { font-weight: 700; font-size: 12.5px; font-variant-numeric: tabular-nums; }
        .brand-search { width: 100%; min-height: 40px; margin-top: 8px; padding: 0 12px; border-radius: 10px; border: 1px solid var(--line); background: var(--surface); color: var(--ink); font: inherit; font-size: 14.5px; }
        .brand-search:focus { outline: 2px solid var(--accent); border-color: transparent; }
        .chip-more { border-style: dashed; color: var(--accent); border-color: var(--accent); font-weight: 600; }
        .chat-bar { display: grid; gap: 8px; padding: 10px 12px; border-radius: 14px; background: #F7F9FB; border: 1px solid var(--line-soft); }
        .chat-bar-top { display: flex; align-items: center; justify-content: space-between; gap: 8px; flex-wrap: wrap; }
        .chat-bar-acts { display: flex; align-items: center; gap: 6px; flex-wrap: wrap; }
        .start-rec-btn { border: 0; background: var(--kc-gradient-brand, linear-gradient(135deg, #5A00D6 0%, #8B3DFF 100%)); color: #fff; border-radius: 999px; padding: 5px 12px; min-height: 32px; font: inherit; font-size: 12.5px; font-weight: 700; cursor: pointer; box-shadow: 0 4px 12px rgba(90, 0, 214, .22); }
        .start-rec-btn:hover { filter: brightness(1.06); }
        .start-rec-btn:disabled { opacity: .5; cursor: default; }
        .chip-rec { border-color: var(--accent); background: var(--accent-wash); color: var(--accent-ink); font-weight: 700; }
        .chip-rec:hover { background: var(--accent); border-color: var(--accent); color: #fff; }
        .chat-links { display: flex; flex-wrap: wrap; gap: 6px; margin-top: 10px; padding-top: 8px; border-top: 1px solid rgba(90, 0, 214, .14); }
        .v2 :global(.chat-link) { display: inline-flex; align-items: center; gap: 4px; padding: 5px 11px; border-radius: 999px; font-size: 12.5px; font-weight: 600; text-decoration: none; transition: .15s; }
        .v2 :global(.chat-link.int) { background: var(--kc-gradient-brand, linear-gradient(135deg, #5A00D6 0%, #8B3DFF 100%)); color: #fff; }
        .v2 :global(.chat-link.int:hover) { filter: brightness(1.08); }
        .v2 :global(.chat-link.ext) { background: #fff; color: var(--accent-ink); border: 1px solid rgba(90, 0, 214, .28); }
        .v2 :global(.chat-link.ext:hover) { border-color: var(--accent); background: var(--accent-wash); }
        .chat-step-lbl { font-size: 13px; font-weight: 700; color: var(--ink); }
        .chat-step-sub { font-weight: 500; color: var(--muted); font-size: 12px; }
        .cstep-btn { cursor: pointer; font: inherit; }
        .quiz-wrap { display: grid; gap: 14px; }
        .qstep { padding-top: 2px; }
        .skip-chat { margin: 14px 0 0; padding-top: 12px; border-top: 1px dashed var(--line-soft); font-size: 13px; color: var(--muted); }
        .skip-chat button { display: inline-flex; align-items: center; gap: 6px; font: inherit; font-weight: 700; color: var(--accent); background: none; border: 0; padding: 0; cursor: pointer; }
        .skip-chat button:hover { text-decoration: underline; }
        .skip-chat img { width: 20px; height: 20px; border-radius: 50%; }
        .life-grid { display: grid; grid-template-columns: 1fr; gap: 8px; }
        .life-card { display: flex; align-items: center; gap: 10px; width: 100%; text-align: left; padding: 11px 14px; border-radius: 14px; border: 1.5px solid var(--line); background: var(--surface); color: var(--ink); font: inherit; font-size: 14.5px; font-weight: 500; cursor: pointer; transition: .14s; }
        .life-card:hover { border-color: var(--accent); background: #FAF7FF; }
        .life-card.on { border-color: var(--accent); background: var(--accent-wash); color: var(--accent-ink); font-weight: 700; }
        .life-ic { font-size: 18px; flex-shrink: 0; }
        .quiz-nav { display: flex; align-items: center; justify-content: space-between; gap: 10px; padding-top: 12px; border-top: 1px solid var(--line-soft); }
        .vibe-badge { display: inline-block; margin-bottom: 4px; padding: 2px 9px; border-radius: 999px; background: var(--accent-wash); color: var(--accent-ink); font-size: 11px; font-weight: 800; letter-spacing: .04em; }
        .vibe-list { display: grid; gap: 8px; margin-top: 14px; }
        .vibe-row { display: grid; grid-template-columns: 34px 1fr auto; align-items: center; gap: 10px; padding: 11px 13px; border-radius: 14px; border: 1px solid var(--line); background: var(--surface); transition: border-color .15s; }
        .vibe-row.ok { border-color: rgba(90, 0, 214, .22); background: #FCF9FF; }
        .vibe-ic { width: 34px; height: 34px; border-radius: 10px; background: var(--line-soft); display: grid; place-items: center; font-size: 16px; }
        .vibe-row.ok .vibe-ic { background: var(--accent-wash); }
        .vibe-body { min-width: 0; display: grid; gap: 2px; }
        .vibe-body b { font-size: 13px; color: var(--ink); }
        .vibe-body span { font-size: 13px; color: var(--muted); overflow-wrap: anywhere; }
        .vibe-row.ok .vibe-body span { color: var(--ink-2); font-weight: 500; }
        .vibe-edit { border: 1px solid var(--line); background: var(--surface); color: var(--accent); border-radius: 999px; padding: 4px 10px; font: inherit; font-size: 12px; font-weight: 600; cursor: pointer; }
        .vibe-edit:hover { border-color: var(--accent); background: var(--accent-wash); }
        .restart { border: 1px solid var(--line); background: var(--surface); color: var(--ink-2); border-radius: 999px; padding: 4px 11px; min-height: 32px; font: inherit; font-size: 12.5px; font-weight: 600; cursor: pointer; }
        .restart:hover { border-color: var(--accent); color: var(--accent); }
        .restart:disabled { opacity: .45; cursor: default; }
        .cprog { height: 5px; border-radius: 999px; background: var(--line-soft); overflow: hidden; }
        .cprog span { display: block; height: 100%; background: var(--accent); border-radius: 999px; transition: width .3s ease; }
        .csteps { display: flex; gap: 6px; overflow-x: auto; padding-bottom: 2px; scrollbar-width: none; }
        .csteps::-webkit-scrollbar { display: none; }
        .cstep { flex: none; font-size: 11.5px; padding: 3px 8px; border-radius: 999px; background: var(--surface); border: 1px solid var(--line-soft); color: var(--muted); white-space: nowrap; }
        .cstep.ok { background: var(--accent-wash); border-color: transparent; color: var(--accent-ink); font-weight: 600; }
        .cstep.now { border-color: var(--accent); color: var(--accent); font-weight: 700; }
        .csum { display: flex; flex-wrap: wrap; gap: 5px; padding-top: 4px; border-top: 1px solid var(--line-soft); }
        .csum-pill { font-size: 11.5px; padding: 2px 8px; border-radius: 999px; background: var(--accent-wash); color: var(--accent-ink); font-weight: 600; }
        .wbar { display: flex; height: 10px; border-radius: 999px; overflow: hidden; margin-top: 12px; gap: 2px; }
        .wbar div { transition: width .3s; }
        .budget { display: flex; align-items: center; gap: 12px; }
        .budget input { flex: 1; accent-color: var(--accent); }
        .bval { font-weight: 700; min-width: 130px; text-align: right; font-variant-numeric: tabular-nums; }
        .chips { display: flex; flex-wrap: wrap; gap: 6px; margin-top: 8px; }
        .chip { min-height: 36px; padding: 0 12px; border-radius: 999px; border: 1px solid var(--line); background: var(--surface); color: var(--ink-2); font: inherit; font-size: 13.5px; cursor: pointer; }
        .chip:hover { border-color: var(--ink-2); }
        .chip.on { background: var(--ink); border-color: var(--ink); color: #fff; }
        .chips.small .chip { min-height: 32px; padding: 0 10px; font-size: 12.5px; }
        .sub { display: block; font-size: 13px; color: var(--muted); margin-top: 12px; }
        .rhead { display: flex; justify-content: space-between; align-items: baseline; flex-wrap: wrap; gap: 8px; margin-bottom: 4px; }
        .rhead h2 { margin: 0; font-size: 18px; }
        .count { font-size: 13.5px; color: var(--muted); }
        .alert { margin-top: 12px; padding: 12px 14px; border-radius: 12px; background: var(--danger-wash); color: var(--danger); font-size: 14px; }
        .alert.warn { background: var(--signal-wash); color: #7A5200; }
        .res { display: grid; grid-template-columns: 34px 200px 1fr minmax(92px, 108px); gap: 16px; align-items: start; padding: 18px 0; border-bottom: 1px solid var(--line-soft); animation: fade .35s ease; }
        .res:last-of-type { border-bottom: 0; }
        @keyframes fade { from { opacity: 0; transform: translateY(6px); } to { opacity: 1; transform: none; } }
        .rank { font-weight: 700; font-size: 22px; display: flex; flex-direction: column; gap: 2px; font-variant-numeric: tabular-nums; color: var(--ink); }
        .res:not(.top) .rank { color: var(--muted); font-size: 18px; }
        .rank span { font-size: 11.5px; font-weight: 600; }
        .up { color: var(--accent); } .down { color: var(--danger); } .new { color: #2A7FD4; }
        .v2 :global(.res-img) { position: relative; display: block; border-radius: 14px; overflow: hidden; background: #E3E2DF; }
        .lead-crown { position: absolute; left: 12px; top: 12px; padding: 5px 12px; border-radius: 999px; background: var(--kc-gradient-dark, linear-gradient(135deg, #24104D 0%, #0B1B3B 100%)); color: #fff; border: 1px solid rgba(0, 229, 255, .55); font-size: 12.5px; font-weight: 700; box-shadow: 0 6px 18px rgba(11, 27, 59, .32); }
        .v2 :global(.res-photo) { display: block; width: 100%; aspect-ratio: 16 / 9; object-fit: contain; background: #E3E2DF; transition: transform .3s ease; }
        .v2 :global(.res-img:hover .res-photo) { transform: scale(1.04); }
        .info { min-width: 0; }
        .v2 :global(.name) { font-weight: 700; font-size: 17.5px; text-decoration: none; color: var(--ink); display: inline-block; }
        .v2 :global(.name:hover) { text-decoration: underline; }
        .meta { font-size: 14px; color: var(--ink-2); margin-bottom: 4px; }
        .res-track { display: flex; flex-wrap: wrap; gap: 5px; margin: 4px 0 8px; }
        .rt-pill { font-size: 12px; font-weight: 600; padding: 2px 9px; border-radius: 999px; border: 1px solid var(--line); background: #F7F9FB; color: var(--ink-2); }
        .rt-pill.ok { background: #ECFDF5; border-color: rgba(15, 157, 116, .28); color: #065F46; }
        .rt-pill.mid { background: #F5F3FF; border-color: rgba(90, 0, 214, .22); color: var(--accent-ink); }
        .rt-pill.warn { background: #FFFBEB; border-color: rgba(216, 147, 15, .38); color: #92400E; }
        .rt-pill.off { background: #F3F4F6; border-color: var(--line); color: var(--muted); }
        .res-specs { display: flex; flex-wrap: wrap; gap: 6px 14px; margin: 8px 0; padding: 8px 12px; border-radius: 12px; background: #F7F9FB; border: 1px solid var(--line-soft); }
        .rs-item { display: grid; gap: 1px; }
        .rs-item span { font-size: 11px; color: var(--muted); }
        .rs-item b { font-size: 13px; color: var(--ink); font-weight: 700; font-variant-numeric: tabular-nums; }
        .flags { display: flex; flex-wrap: wrap; gap: 6px; margin-top: 6px; }
        .score-pills { display: flex; flex-wrap: wrap; gap: 5px; margin: 8px 0 4px; }
        .sp-pill { display: inline-flex; align-items: center; gap: 5px; font-size: 12px; padding: 2px 8px; border-radius: 999px; background: var(--surface); border: 1px solid var(--line); color: var(--ink-2); font-variant-numeric: tabular-nums; }
        .sp-pill i { display: inline-block; width: 7px; height: 7px; border-radius: 50%; flex-shrink: 0; }
        .sp-pill b { color: var(--ink); font-weight: 700; }
        .result-reason { display: flex; align-items: flex-start; gap: 8px; background: var(--accent-wash); color: var(--ink); border-left: 3px solid var(--accent); border-radius: 0 10px 10px 0; padding: 8px 10px; margin: 7px 0; font-size: 13px; }
        .result-reason strong { display: block; color: var(--accent-ink); }
        .rr-av { width: 26px; height: 26px; border-radius: 50%; background: radial-gradient(circle, #5A00D6, #24104D); border: 1.5px solid var(--kc-cyan, #00E5FF); padding: 1.5px; flex-shrink: 0; object-fit: contain; }
        .acts { display: flex; flex-wrap: wrap; align-items: center; gap: 6px 16px; margin-top: 10px; font-size: 14px; }
        .detail { font-size: 13.5px; color: var(--ink-2); background: #F7F9FB; border: 1px solid var(--line-soft); border-radius: 12px; padding: 10px 12px; margin-top: 10px; }
        .detail table { width: 100%; border-collapse: collapse; }
        .detail td { padding: 4px; border-bottom: 1px solid var(--line-soft); }
        .detail p { margin: 6px 0 0; }
        .est { color: #8A5D00; font-size: 12.5px; }
        .score { text-align: right; }
        .num { font-size: 28px; font-weight: 700; font-variant-numeric: tabular-nums; letter-spacing: -.5px; }
        .res.top .num { color: var(--accent); }
        .lbl { font-size: 12px; color: var(--muted); }
        .score-sub { margin-top: 6px; padding-top: 6px; border-top: 1px dashed var(--line); display: grid; gap: 2px; font-size: 12px; color: var(--muted); font-variant-numeric: tabular-nums; }
        .score-sub b { color: var(--ink); font-weight: 700; }
        /* the #1 car gets the showroom treatment: full-width photo on the studio backdrop */
        .res.lead { grid-template-columns: 34px 1fr minmax(100px, 116px); padding: 16px; margin-bottom: 8px; border: 1.5px solid rgba(90, 0, 214, .28); border-radius: 20px; background: linear-gradient(180deg, #FAF7FF 0%, #FFFFFF 45%); box-shadow: 0 12px 30px rgba(11, 27, 59, .08); }
        .res.lead :global(.res-img) { order: -1; grid-column: 1 / -1; border-radius: 20px; background: #E3E2DF; border: 1px solid var(--line-soft); overflow: hidden; }
        .res.lead :global(.res-photo) { aspect-ratio: 16 / 9; object-fit: contain; background: #E3E2DF; mix-blend-mode: normal; -webkit-mask-image: none; mask-image: none; }
        .res.lead :global(.res-img:hover .res-photo) { transform: scale(1.02); }
        .res.lead .rank { font-size: 28px; }
        .res.lead :global(.name) { font-size: clamp(22px, 2.4vw, 28px); letter-spacing: -0.02em; }
        .res.lead .meta { font-size: 15.5px; }
        .res.lead .stack { height: 12px; }
        .res.lead .num { font-size: 44px; letter-spacing: -1px; }
        @media (max-width: 640px) {
          .res { grid-template-columns: 30px 1fr 84px; gap: 10px 12px; }
          .res.lead { grid-template-columns: 30px 1fr 92px; }
          .res.lead .num { font-size: 32px; }
          .v2 :global(.res-img) { order: -1; grid-column: 1 / -1; }
          .num { font-size: 24px; }
        }
        .foot { font-size: 13px; color: var(--muted); margin: 16px 0 0; }
        .survey { display: flex; align-items: center; justify-content: space-between; gap: 12px; flex-wrap: wrap; margin-top: 16px; padding: 14px 16px; border-radius: 16px; background: var(--accent-wash); border: 1px solid rgba(90, 0, 214, .18); }
        .survey b { display: block; font-size: 15px; }
        .survey span { font-size: 13px; color: var(--muted); }
        .survey-btn { border: 0; cursor: pointer; font-size: 15px; background: linear-gradient(110deg, var(--kc-royal-purple, #5A00D6), var(--kc-electric-violet, #8B3DFF)); color: #fff; padding: 10px 18px; border-radius: 999px; font-weight: 700; text-decoration: none; white-space: nowrap; }
        .survey-btn:hover { opacity: .9; }
        .tabs { display: grid; grid-template-columns: 1fr 1fr; gap: 4px; background: var(--line-soft); padding: 4px; border-radius: 13px; margin-bottom: 14px; }
        .tabs button { display: inline-flex; align-items: center; justify-content: center; gap: 6px; min-height: 42px; border: 0; border-radius: 10px; background: transparent; color: var(--ink-2); font: inherit; font-size: 14.5px; cursor: pointer; }
        .tabs button.on { background: var(--surface); color: var(--ink); font-weight: 600; box-shadow: 0 1px 3px rgba(20,33,61,.12); }
        .tab-av { width: 22px; height: 22px; border-radius: 50%; background: #3B2372; padding: 1px; object-fit: contain; }
        .chat { display: flex; flex-direction: column; gap: 10px; }
        .msgs { display: flex; flex-direction: column; gap: 10px; max-height: 60vh; min-height: 240px; overflow-y: auto; padding-right: 4px; }
        .chat-quiz-card { background: var(--surface, #fff); border: 1.5px solid rgba(90, 0, 214, .22); border-radius: 16px; padding: 14px; box-shadow: 0 6px 20px rgba(11, 27, 59, .06); animation: msgIn .22s ease; }
        .chat-quiz-card h2 { font-size: 15px; margin: 0 0 8px; }
        .chat-quiz-card .quiz-nav { margin-top: 12px; }
        .msg-row { display: flex; align-items: flex-end; gap: 8px; align-self: flex-start; max-width: 94%; animation: msgIn .24s cubic-bezier(.22, 1, .36, 1); }
        @keyframes msgIn { from { opacity: 0; transform: translateY(6px); } to { opacity: 1; transform: none; } }
        .msg-av { width: 34px; height: 34px; border-radius: 50%; background: radial-gradient(circle at 50% 40%, #5A00D6, #24104D); border: 1.5px solid var(--kc-cyan, #00E5FF); padding: 2px; flex-shrink: 0; object-fit: contain; box-shadow: 0 3px 10px rgba(90, 0, 214, .24); }
        .msg-av.bob { animation: bob 1s ease-in-out infinite; }
        @keyframes bob { 0%, 100% { transform: translateY(0); } 50% { transform: translateY(-3px); } }
        .bubble { max-width: 88%; padding: 10px 14px; border-radius: 16px; font-size: 14.5px; line-height: 1.6; white-space: pre-wrap; }
        .msg-row .bubble { max-width: 100%; }
        .bubble.assistant { align-self: flex-start; background: var(--accent-wash); color: var(--ink); border-bottom-left-radius: 5px; }
        .bubble.user { align-self: flex-end; background: var(--ink); color: #fff; border-bottom-right-radius: 5px; animation: msgIn .2s ease; }
        .typing { display: flex; gap: 4px; }
        .typing span { width: 6px; height: 6px; border-radius: 50%; background: var(--muted); animation: blink 1.2s infinite; }
        .typing span:nth-child(2) { animation-delay: .2s; } .typing span:nth-child(3) { animation-delay: .4s; }
        @keyframes blink { 0%, 80%, 100% { opacity: .25; } 40% { opacity: 1; } }
        .quick { margin-top: 0; }
        .picker { display: grid; gap: 8px; margin: 4px 0 10px; padding: 12px; border: 1px solid var(--line, #e2e5ea); border-radius: 14px; }
        .prow { display: flex; align-items: center; justify-content: space-between; gap: 8px; }
        .pl { font-size: 15px; }
        .seg { display: inline-flex; gap: 6px; flex: none; }
        .seg button { min-width: 44px; min-height: 40px; border-radius: 10px; border: 1px solid var(--line, #d5d9e0); background: var(--surface); font-weight: 600; cursor: pointer; color: inherit; transition: .12s; }
        .seg button.on { color: #fff; }
        .picker .confirm { margin-top: 4px; padding: 10px; border-radius: 12px; border: 0; background: var(--ink, #16213a); color: #fff; font-weight: 600; cursor: pointer; }
        .ask { display: flex; gap: 8px; }
        .ask input { flex: 1; min-width: 0; font-size: 16px; min-height: 46px; border-radius: 13px; border: 1px solid var(--line); background: var(--surface); color: var(--ink); font-family: inherit; padding: 0 14px; }
        .ask input:focus { outline: 2.5px solid var(--accent); outline-offset: 0; border-color: transparent; }
        .ask button { min-height: 46px; padding: 0 20px; border-radius: 13px; border: 0; background: var(--accent); color: #fff; font: inherit; font-weight: 600; cursor: pointer; }
        .ask button:disabled { opacity: .4; cursor: default; }
        .hint { font-size: 12.5px; color: var(--muted); margin: 0; }
        .legend { display: flex; flex-wrap: wrap; gap: 4px 12px; font-size: 12px; color: var(--muted); margin-top: 6px; }
        .legend i { display: inline-block; width: 8px; height: 8px; border-radius: 2px; margin-right: 4px; }
        .picks { display: flex; flex-direction: column; gap: 6px; margin-top: 4px; padding: 12px; border-radius: 16px; border: 1px solid rgba(90, 0, 214, .18); background: var(--accent-wash); }
        .picks-head { font-size: 13.5px; color: var(--accent-ink); font-weight: 700; }
        .pick { display: grid; grid-template-columns: 26px 1fr auto; gap: 8px; align-items: center; min-height: 50px; padding: 6px 12px; border-radius: 12px; border: 1px solid var(--line); background: var(--surface); color: var(--ink); font: inherit; text-align: left; cursor: pointer; }
        .pick:hover { border-color: var(--accent); }
        .pr { font-weight: 700; color: var(--accent); }
        .pn { font-size: 14.5px; font-weight: 600; display: flex; flex-direction: column; }
        .pn small { font-weight: 400; font-size: 12.5px; color: var(--muted); }
        .pick-reason { font-weight: 500; font-size: 12.5px; color: var(--accent-ink); }
        .ps { font-weight: 700; font-size: 18px; font-variant-numeric: tabular-nums; text-align: right; display: flex; flex-direction: column; align-items: flex-end; }
        .ps-fit { font-size: 11px; font-weight: 600; color: var(--accent-ink); }
        .explain { max-width: 100%; background: var(--surface) !important; }
        .see-all { align-self: flex-start; background: none; border: 0; color: var(--accent); font: inherit; font-weight: 600; font-size: 13.5px; padding: 6px 0; cursor: pointer; min-height: 36px; }
        .picks-acts { display: flex; flex-wrap: wrap; align-items: center; gap: 8px; margin-top: 4px; }
        .v2 :global(.picks-act) { display: inline-flex; align-items: center; gap: 4px; min-height: 34px; padding: 0 12px; border-radius: 999px; border: 1px solid rgba(90, 0, 214, .28); background: #fff; color: var(--accent-ink); font-size: 12.5px; font-weight: 700; text-decoration: none; }
        .v2 :global(.picks-act:hover) { border-color: var(--accent); background: var(--accent-wash); }
        .v2 :global(.picks-act.primary) { background: var(--kc-gradient-brand, linear-gradient(135deg, #5A00D6 0%, #8B3DFF 100%)); border-color: transparent; color: #fff; }
        .nav-right { display: flex; align-items: center; gap: 8px; flex-wrap: wrap; }
        .back-chat, .jump { display: none; }
        @media (max-width: 960px) {
          .msgs { max-height: 66dvh; }
          .back-chat { display: inline-block; background: var(--surface); border: 1px solid var(--line); color: var(--ink-2); border-radius: 999px; padding: 6px 12px; font: inherit; font-size: 13px; min-height: 36px; }
          .jump { display: block; position: fixed; left: 12px; right: 12px; bottom: calc(12px + env(safe-area-inset-bottom)); z-index: 45; min-height: 50px; border: 0; border-radius: 16px; background: var(--accent); color: #fff; font: inherit; font-size: 15px; font-weight: 600; box-shadow: 0 10px 28px rgba(15,110,90,.35); white-space: nowrap; overflow: hidden; text-overflow: ellipsis; padding: 0 16px; }
        }
        .nm { margin: 8px 0 0; padding-left: 18px; }
        .nm li { margin: 2px 0; }
        .v2 :global(.nm a), .v2 :global(.prefs a) { color: inherit; font-weight: 600; }
        .prefs { margin-top: 12px; padding: 10px 14px; border-radius: 12px; background: var(--accent-wash); color: var(--accent-ink); font-size: 14px; }
        .prefs p { margin: 2px 0; }
        .req { color: var(--danger); font-weight: 600; font-size: 12px; margin-left: 4px; }
        .money { display: flex; align-items: center; gap: 8px; margin-top: 6px; }
        .money input { flex: 1; min-width: 0; min-height: 46px; border-radius: 12px; border: 1px solid var(--line); padding: 0 14px; font: inherit; font-size: 18px; font-weight: 600; color: var(--ink); background: var(--surface); font-variant-numeric: tabular-nums; }
        .money input:focus { outline: 2.5px solid var(--accent); border-color: transparent; }
        .money span { color: var(--muted); font-size: 14px; white-space: nowrap; }
        .pay { margin-top: 6px; margin-bottom: 4px; }
        .loan { display: grid; grid-template-columns: 1fr 1fr; gap: 10px; }
        .loan select { width: 100%; margin-top: 6px; min-height: 42px; border-radius: 11px; border: 1px solid var(--line); padding: 0 10px; font: inherit; font-size: 15px; color: var(--ink); background: var(--surface); }
        .afford { margin: 10px 0 0; font-size: 13.5px; padding: 8px 12px; border-radius: 10px; }
        .afford.ok { background: var(--accent-wash); color: var(--accent-ink); }
        .afford.tight { background: var(--signal-wash); color: #7A5200; }
        .afford.over { background: var(--danger-wash); color: var(--danger); }
        .mo { font-size: 13px; margin-top: 2px; font-weight: 600; }
        .mo.comfortable { color: var(--accent-ink); }
        .mo.tight { color: #8A5D00; }
        .mo.over { color: var(--danger); }
        .aff-note { font-size: 13px; color: var(--muted); margin: 8px 0 0; }
        .unset { color: var(--muted); font-weight: 500; font-size: 14px; }
        .submit { position: sticky; bottom: -18px; margin: 20px -18px -18px; padding: 14px 18px 18px; background: linear-gradient(rgba(255,255,255,0), var(--surface) 30%); }
        .go { width: 100%; min-height: 50px; border: 0; border-radius: 14px; background: linear-gradient(110deg, var(--kc-royal-purple, #5A00D6), var(--kc-electric-violet, #8B3DFF)); color: #fff; font: inherit; font-size: 16px; font-weight: 700; cursor: pointer; }
        .go:disabled { background: #B9C6CF; cursor: default; }
        .submit .hint { margin-top: 6px; text-align: center; }
        .results.waiting { border-style: dashed; background: #FAFBFC; }
        .wait { padding: 20px 8px; max-width: 560px; }
        .wait-head { display: flex; align-items: center; gap: 14px; margin-bottom: 10px; }
        .wait-mascot { width: 88px; height: auto; flex-shrink: 0; filter: drop-shadow(0 10px 18px rgba(108, 43, 217, .22)); }
        .wait h2 { font-size: 18px; margin: 0 0 4px; }
        .todo { list-style: none; padding: 0; margin: 14px 0 0; display: grid; gap: 8px; }
        .todo li { display: flex; align-items: center; gap: 10px; font-size: 14.5px; color: var(--muted); }
        .todo li span { width: 22px; height: 22px; border-radius: 50%; border: 1.5px solid var(--line); display: grid; place-items: center; font-size: 12px; font-weight: 700; flex: none; }
        .todo li.ok { color: var(--ink); }
        .todo li.ok span { background: var(--accent); border-color: var(--accent); color: #fff; }
        .todo li.now { color: var(--ink); font-weight: 600; }
        .todo li.now span { border-color: var(--accent); }
        @media (max-width: 960px) { .results.waiting { display: none; } }
        .excl { margin-top: 12px; font-size: 13px; color: var(--muted); display: flex; align-items: center; gap: 8px; flex-wrap: wrap; }
      `}</style>
    </div>
  );
}
