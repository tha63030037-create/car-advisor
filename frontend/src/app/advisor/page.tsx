"use client";

/**
 * /advisor — Main Guided Car Advisor Flow (ตัวหลัก):
 * Step 1: Answer 5 concise questions (Budget required: input + shortcuts, 7 usages, body/brand, powertrain, 5-card weights)
 * Step 2: AI-explained ranked matches (POST /api/v2/recommend + POST /api/explain with GraphRAG [S#]) + select 2-3 to compare
 * Step 3: In-flow AI Comparison (3-angle turntable + POST /api/compare/explain + Track-Back + Key Specs — separate from /compare)
 * Step 4: Final Selection -> /car/[id]?selected=1#prep
 * Optional freeform AI chat lives cleanly in /chat ("ตัวเสริม").
 */
import React, { useEffect, useMemo, useRef, useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { CarPhoto, useCatalogue } from "../components/Site";
import { CloseCall } from "../components/CloseCall";
import { FlowCompareDetails } from "../components/FlowCompareDetails";
import { FlowStepper } from "../components/FlowStepper";
import {
  baht, BODY_TH, CARDS, CarDetail, clearLastCriteria, COMPARE_MAX, CompareExplainResponse,
  CRIT_COLOR, ExplainResponse, formatMissingFeature, FUEL_TH, getJSON, Key, loadLastCriteria,
  logResultClick, postJSON, RecommendResponse as Resp, Result, ResultClickAction,
  saveLastCriteria, SearchSource, searchLogHeaders, SOURCE_KIND_TH, Zone,
} from "../lib/api";
import { Answers, answersFromCriteria, BODY_CHOICES, budgetOf, buyerSpecs, DEFAULT_ZONES, FUEL_CHOICES, kidsCrashNote, matchRows, POPULAR_BRANDS, QUICK_BUDGETS, STATUS_ICON, STATUS_TH, STRETCHES, USES, electricOnly } from "../lib/trackback";

/** Post-test SUS questionnaire */
const SURVEY_SEEN_KEY = "kuicar:survey-prompted";
const SURVEY_DELAY_MS = 60000;
const ADVISOR_STATE_KEY = "kuicar:advisor-state";

/** [S1]-style evidence markers are for tracing, not for reading. */
const readable = (text: string) => text.replace(/[ \t]*\[S\d+(?:\s*,\s*S?\d+)*\]/g, "");

const ZONES: { z: Zone; label: string }[] = [
  { z: 3, label: "สำคัญที่สุด" },
  { z: 2, label: "สำคัญ" },
  { z: 1, label: "ไม่ค่อยสำคัญ" },
];

const EMPTY: Answers = { budgetKey: null, customBudget: null, stretch: 0.15, uses: [], fuels: [], bodies: [], brands: [] };
type AnyKey = "bodies" | "brands" | "fuels";
const ANY_KEYS: AnyKey[] = ["bodies", "brands", "fuels"];
type AngleKey = "front34" | "side" | "rear";
const ANGLE_ITEMS: { key: AngleKey; label: string }[] = [
  { key: "front34", label: "มุมหน้า 3/4" },
  { key: "side", label: "มุมด้านข้าง" },
  { key: "rear", label: "มุมด้านท้าย" },
];

export default function Advisor() {
  const router = useRouter();
  const { cars } = useCatalogue();
  const allBrands = useMemo(() => Array.from(new Set((cars || []).map((c) => c.brand))).sort((a, b) => a.localeCompare(b)), [cars]);

  const [a, setA] = useState<Answers>(EMPTY);
  const [zones, setZones] = useState<Record<Key, Zone>>(DEFAULT_ZONES);
  const [picked, setPicked] = useState<Key[]>([]); // weights the buyer has chosen; all five are required
  const [anyPicked, setAnyPicked] = useState<AnyKey[]>([]); // "anything is fine" tapped by the buyer
  const [stretchPicked, setStretchPicked] = useState(false);
  const [step, setStep] = useState<1 | 2 | 3>(1);
  const [flowCompareIds, setFlowCompareIds] = useState<number[]>([]);
  const [compareAngle, setCompareAngle] = useState<AngleKey>("front34");
  const [aiCompare, setAiCompare] = useState<CompareExplainResponse | null>(null);
  const [aiCompareBusy, setAiCompareBusy] = useState(false);
  const [data, setData] = useState<Resp | null>(null);
  const [loading, setLoading] = useState(false);
  const [err, setErr] = useState<string | null>(null);
  const [retryN, setRetryN] = useState(0);
  const [explainData, setExplainData] = useState<ExplainResponse | null>(null);
  const [explainBusy, setExplainBusy] = useState(false);
  const [details, setDetails] = useState<Record<number, CarDetail>>({});
  const [drawer, setDrawer] = useState(false);
  const [brandQuery, setBrandQuery] = useState("");
  const [showAllBrands, setShowAllBrands] = useState(false);
  const [openWhy, setOpenWhy] = useState<number | null>(null);
  const [openCards, setOpenCards] = useState<number[]>([]); // ranks 4+ start folded
  const [customBudgetText, setCustomBudgetText] = useState("");
  const [surveyOpen, setSurveyOpen] = useState(false);
  const [hydrated, setHydrated] = useState(false);
  const srcRef = useRef<SearchSource>("steps");
  const hasBudgetRef = useRef(false);
  const flowCompareRef = useRef<number[]>([]);

  const budget = budgetOf(a.budgetKey);
  const customB = !budget && a.customBudget && a.customBudget >= 50000 ? a.customBudget : null;
  const hasBudget = !!budget || !!customB;
  hasBudgetRef.current = hasBudget;
  flowCompareRef.current = flowCompareIds;

  // Restore saved 5-step state from sessionStorage & sync with URL/Browser Back button
  useEffect(() => {
    const params = new URLSearchParams(window.location.search);
    if (params.get("mode") === "chat") {
      window.location.replace("/chat");
      return;
    }

    let restoredA = EMPTY;
    let restoredZones = DEFAULT_ZONES;
    let restoredCompare: number[] = [];
    let restoredPicked: Key[] = [];
    let restoredAny: AnyKey[] = [];
    let restoredStretch = false;
    let savedStep = 1;

    try {
      const raw = window.sessionStorage.getItem(ADVISOR_STATE_KEY);
      if (raw) {
        const parsed = JSON.parse(raw);
        if (parsed?.a) restoredA = { ...EMPTY, ...parsed.a };
        if (parsed?.zones) restoredZones = { ...DEFAULT_ZONES, ...parsed.zones };
        if (Array.isArray(parsed?.flowCompareIds)) {
          restoredCompare = parsed.flowCompareIds.filter((n: unknown) => typeof n === "number" && n > 0).slice(0, COMPARE_MAX);
        }
        if (parsed?.step === 2 || parsed?.step === 3) savedStep = parsed.step;
        if (Array.isArray(parsed?.anyPicked)) restoredAny = ANY_KEYS.filter((k) => parsed.anyPicked.includes(k));
        restoredStretch = parsed?.stretchPicked === true;
        if (Array.isArray(parsed?.picked)) restoredPicked = CARDS.map((c) => c.key).filter((k) => parsed.picked.includes(k));
      } else {
        const lc = loadLastCriteria();
        const ans = answersFromCriteria(lc);
        if (ans) restoredA = { ...EMPTY, ...ans };
        if (lc?.priorities) {
          restoredZones = { ...DEFAULT_ZONES, ...lc.priorities };
          // only weights that already produced a ranking count as answered
          const flow = (lc as { _ui?: { flow?: string } })._ui?.flow;
          if (flow === "steps" || Number(params.get("step")) >= 2) {
            restoredPicked = CARDS.map((c) => c.key);
            restoredAny = ANY_KEYS;
            restoredStretch = true;
          }
        }
      }
    } catch { /* ignore storage errors */ }

    const validBudget = !!(budgetOf(restoredA.budgetKey) || (restoredA.customBudget && restoredA.customBudget >= 50000));
    const urlStepParam = Number(params.get("step"));
    const requestedStep = urlStepParam === 1 || urlStepParam === 2 || urlStepParam === 3 ? urlStepParam : savedStep;
    const ready = validBudget && restoredStretch && (restoredA.uses?.length || 0) > 0
      && ANY_KEYS.every((k) => (restoredA[k]?.length || 0) > 0 || restoredAny.includes(k))
      && restoredPicked.length === CARDS.length;
    const targetStep: 1 | 2 | 3 =
      requestedStep === 3 && ready && restoredCompare.length >= 2
        ? 3
        : requestedStep >= 2 && ready
          ? 2
          : 1;

    setA(restoredA);
    if (!restoredA.budgetKey && restoredA.customBudget && restoredA.customBudget >= 50000) {
      setCustomBudgetText(baht(restoredA.customBudget));
    }
    setZones(restoredZones);
    setPicked(restoredPicked);
    setAnyPicked(restoredAny);
    setStretchPicked(restoredStretch);
    setFlowCompareIds(restoredCompare);
    setStep(targetStep);
    hasBudgetRef.current = validBudget;
    flowCompareRef.current = restoredCompare;
    window.history.replaceState({ step: targetStep }, "", targetStep === 1 ? "/advisor" : `/advisor?step=${targetStep}`);
    setHydrated(true);

    const onPopState = () => {
      const sp = Number(new URLSearchParams(window.location.search).get("step"));
      const next: 1 | 2 | 3 =
        sp === 3 && hasBudgetRef.current && flowCompareRef.current.length >= 2
          ? 3
          : sp >= 2 && hasBudgetRef.current
            ? 2
            : 1;
      setStep(next);
    };
    window.addEventListener("popstate", onPopState);
    return () => window.removeEventListener("popstate", onPopState);
  }, []);

  // Persist 5-step progress so Back / reload / car detail round-trip keeps everything intact
  useEffect(() => {
    if (!hydrated) return;
    try {
      window.sessionStorage.setItem(ADVISOR_STATE_KEY, JSON.stringify({ a, zones, step, flowCompareIds, picked, anyPicked, stretchPicked }));
    } catch { /* ignore storage errors */ }
  }, [hydrated, a, zones, step, flowCompareIds, picked, anyPicked, stretchPicked]);

  const goToStep = (next: 1 | 2 | 3) => {
    const valid: 1 | 2 | 3 =
      next === 3 && (!hasBudget || flowCompareIds.length < 2)
        ? (hasBudget ? 2 : 1)
        : next === 2 && !hasBudget
          ? 1
          : next;
    setStep(valid);
    const targetUrl = valid === 1 ? "/advisor" : `/advisor?step=${valid}`;
    if (window.location.pathname + window.location.search !== targetUrl) {
      window.history.pushState({ step: valid }, "", targetUrl);
    }
    window.scrollTo({ top: 0, behavior: "smooth" });
  };

  const criteria = useMemo(() => ({
    budget: customB || (budget ? budget.max : null),
    budget_min: budget ? budget.min : null,
    budget_stretch: hasBudget ? a.stretch : 0,
    payment: null,
    monthly_income: null,
    brand_only: [],
    brand_exclude: [],
    brand_preferred: a.brands,
    seats_min: a.seats7 ? 7 : null,
    fuel_only: null,
    fuel_exclude: [],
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

  /* ---------------------------------------------------------- ranking + AI explain */
  useEffect(() => {
    if (step < 2 || !hasBudget) return;
    let alive = true;
    const t = setTimeout(async () => {
      setLoading(true);
      setExplainBusy(true);
      setErr(null);
      try {
        const json = await postJSON<Resp>("/api/v2/recommend", criteria, searchLogHeaders(srcRef.current));
        if (!alive) return;
        saveLastCriteria({ ...criteria, _ui: { answers: a, flow: "steps" } });
        setData(json);
        postJSON<ExplainResponse>("/api/explain", criteria)
          .then((ex) => { if (alive) setExplainData(ex); })
          .catch(() => { if (alive) setExplainData(null); })
          .finally(() => { if (alive) setExplainBusy(false); });
      } catch (e) {
        if (!alive) return;
        setErr("ตอนนี้จัดอันดับไม่ได้ — " + ((e as Error).message.startsWith("HTTP") ? "ระบบขัดข้องชั่วคราว" : (e as Error).message));
        setExplainBusy(false);
      } finally {
        if (alive) setLoading(false);
      }
    }, 200);
    return () => { alive = false; clearTimeout(t); };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [criteria, step]);

  // Measured specs for the ranked + compared cars
  useEffect(() => {
    const idsToLoad = Array.from(new Set([
      ...(data?.results || []).map((r) => r.id),
      ...flowCompareIds,
    ]));
    idsToLoad.filter((id) => !details[id]).forEach((id) =>
      getJSON<CarDetail>(`/api/v2/cars/${id}`).then((d) => setDetails((m) => ({ ...m, [id]: d }))).catch(() => {}),
    );
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [data, flowCompareIds]);

  const flowCompareKey = flowCompareIds.join(",");
  // In-flow Step 3 AI comparison (uses saved 5 answers directly)
  useEffect(() => {
    if (step !== 3 || flowCompareIds.length < 2 || !hasBudget) {
      if (step !== 3) setAiCompareBusy(false);
      return;
    }
    let alive = true;
    setAiCompareBusy(true);
    postJSON<CompareExplainResponse>("/api/compare/explain", {
      car_ids: flowCompareIds,
      criteria,
    })
      .then((res) => { if (alive) setAiCompare(res); })
      .catch(() => { if (alive) setAiCompare(null); })
      .finally(() => { if (alive) setAiCompareBusy(false); });
    return () => { alive = false; };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [step, flowCompareKey, criteria, hasBudget, retryN]);

  const results = data?.results || [];
  const hasResults = step >= 2 && results.length > 0;

  useEffect(() => {
    if (!hasResults) return;
    try { if (window.localStorage.getItem(SURVEY_SEEN_KEY)) return; } catch { /* still prompt */ }
    let t: ReturnType<typeof setTimeout>;
    const fire = () => {
      // don't interrupt someone who is picking cars to compare: try again a bit later
      if (document.querySelector(".cmp-tray")) { t = setTimeout(fire, 20000); return; }
      setSurveyOpen(true);
      try { window.localStorage.setItem(SURVEY_SEEN_KEY, new Date().toISOString()); } catch { /* ignore */ }
    };
    t = setTimeout(fire, SURVEY_DELAY_MS);
    return () => clearTimeout(t);
  }, [hasResults]);

  /* ---------------------------------------------------------- helpers */
  const budgetText = (): string =>
    budget
      ? `${budget.label}${a.stretch ? ` (เกินได้ ${Math.round(a.stretch * 100)}%)` : " (ห้ามเกินงบ)"}`
      : customB
        ? `${baht(customB)} บ.${a.stretch ? ` (เกินได้ ${Math.round(a.stretch * 100)}%)` : " (ห้ามเกินงบ)"}`
        : "ยังไม่ระบุงบ";

  const allPicked = picked.length === CARDS.length;

  const hasUse = a.uses.length > 0;
  const answered = (k: AnyKey) => a[k].length > 0 || anyPicked.includes(k);
  const missing: { n: number; what: string }[] = [
    !hasBudget && { n: 1, what: "ข้อ 1 งบ" },
    !stretchPicked && { n: 1, what: "ข้อ 1 ยอมเกินงบได้แค่ไหน" },
    !hasUse && { n: 2, what: "ข้อ 2 การใช้งาน" },
    !answered("bodies") && { n: 3, what: "ข้อ 3 ทรงรถ" },
    !answered("brands") && { n: 3, what: "ข้อ 3 แบรนด์" },
    !answered("fuels") && { n: 4, what: "ข้อ 4 ขุมพลัง" },
    !allPicked && { n: 5, what: `ข้อ 5 ความสำคัญอีก ${CARDS.length - picked.length} ด้าน` },
  ].filter(Boolean) as { n: number; what: string }[];
  const canRank = missing.length === 0;
  const pickAny = (k: AnyKey) => {
    setA((x) => ({ ...x, [k]: [] }));
    setAnyPicked((x) => (x.includes(k) ? x : [...x, k]));
  };

  const submitAllFive = () => {
    if (!canRank) return;
    srcRef.current = "steps";
    goToStep(2);
  };

  const restart = () => {
    clearLastCriteria();
    try { window.sessionStorage.removeItem(ADVISOR_STATE_KEY); } catch { /* ignore */ }
    setA(EMPTY);
    setZones(DEFAULT_ZONES);
    setPicked([]);
    setAnyPicked([]);
    setStretchPicked(false);
    setStep(1);
    setFlowCompareIds([]);
    setAiCompare(null);
    setData(null);
    setExplainData(null);
    setErr(null);
    setCustomBudgetText("");
    setDrawer(false);
    window.history.replaceState({ step: 1 }, "", "/advisor");
  };

  const clickResult = (r: Result, action: ResultClickAction) =>
    logResultClick({ car_id: r.id, rank: r.rank, action, source: srcRef.current, car_name: r.name, search_id: data?.search_id });

  const selectFinalCar = (carId: number, carName: string, rank: number) => {
    logResultClick({ car_id: carId, rank, action: "select", source: srcRef.current, car_name: carName, search_id: data?.search_id });
    router.push(`/car/${carId}?selected=1#prep`);
  };

  const toggleCompareCar = (r: Result) => {
    const exists = flowCompareIds.includes(r.id);
    if (!exists && flowCompareIds.length >= COMPARE_MAX) return;
    setFlowCompareIds((prev) => (prev.includes(r.id) ? prev.filter((id) => id !== r.id) : [...prev, r.id]));
    if (!exists) clickResult(r, "compare");
  };

  const removeCompareCar = (id: number) => {
    const next = flowCompareIds.filter((x) => x !== id);
    setFlowCompareIds(next);
    if (step === 3 && next.length < 2) goToStep(2);
  };

  const toggle = (k: keyof Pick<Answers, "uses" | "fuels" | "bodies" | "brands">, v: string) => {
    if (k !== "uses") setAnyPicked((x) => x.filter((y) => y !== k));
    setA((x) => ({ ...x, [k]: x[k].includes(v) ? x[k].filter((y) => y !== v) : [...x[k], v] }));
  };

  const brandList = useMemo(() => {
    if (!showAllBrands) {
      return [...POPULAR_BRANDS.filter((b) => !allBrands.length || allBrands.includes(b)), ...a.brands.filter((b) => !POPULAR_BRANDS.includes(b))];
    }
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

  /* ---------------------------------------------------------- inputs */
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
          <button key={s.v} type="button" className={`chip sm ${stretchPicked && a.stretch === s.v ? "on" : ""}`} onClick={() => { setStretchPicked(true); setA((x) => ({ ...x, stretch: s.v })); }}>{s.label}</button>
        ))}
      </div>
    </>
  );

  const UseChips = () => (
    <div className="chips">
      {USES.map((u) => (
        <button key={u.key} type="button" className={`chip ${a.uses.includes(u.key) ? "on" : ""}`} onClick={() => toggle("uses", u.key)}>
          {u.icon} {u.label}
        </button>
      ))}
    </div>
  );

  const FuelChips = () => (
    <div className="chips">
      {FUEL_CHOICES.map((f) => (
        <button key={f.key} type="button" className={`chip ${a.fuels.includes(f.key) ? "on" : ""}`} onClick={() => toggle("fuels", f.key)}>
          {f.icon} {f.label}
        </button>
      ))}
      <button type="button" className={`chip ${a.fuels.length === 0 && anyPicked.includes("fuels") ? "on" : ""}`} onClick={() => pickAny("fuels")}>อะไรก็ได้</button>
    </div>
  );

  const BodyChips = () => (
    <div className="chips">
      {BODY_CHOICES.map((b) => (
        <button key={b.key} type="button" className={`chip ${a.bodies.includes(b.key) ? "on" : ""}`} onClick={() => toggle("bodies", b.key)}>
          {b.label}
        </button>
      ))}
      <button type="button" className={`chip ${a.bodies.length === 0 && anyPicked.includes("bodies") ? "on" : ""}`} onClick={() => pickAny("bodies")}>ทรงไหนก็ได้</button>
    </div>
  );

  const BrandChips = () => (
    <>
      {showAllBrands && <input className="search" placeholder="ค้นหาแบรนด์ เช่น Subaru" value={brandQuery} onChange={(e) => setBrandQuery(e.target.value)} />}
      <div className="chips">
        {brandList.map((b) => (
          <button key={b} type="button" className={`chip ${a.brands.includes(b) ? "on" : ""}`} onClick={() => toggle("brands", b)}>{b}</button>
        ))}
        <button type="button" className={`chip ${a.brands.length === 0 && anyPicked.includes("brands") ? "on" : ""}`} onClick={() => pickAny("brands")}>ไม่ยึดติดแบรนด์</button>
        {!showAllBrands && allBrands.length > POPULAR_BRANDS.length && (
          <button type="button" className="chip more" onClick={() => setShowAllBrands(true)}>+ ดูทั้งหมด {allBrands.length} แบรนด์</button>
        )}
      </div>
    </>
  );

  const WeightPicker = () => (
    <div className="weights">
      {CARDS.map((c) => (
        <div key={c.key} className="wrow">
          <span>{c.icon} {c.label} {allPicked && <b style={{ color: CRIT_COLOR[c.key] }}>{weights[c.key]}%</b>}</span>
          <span className="seg">
            {ZONES.map(({ z, label }) => (
              <button
                key={z}
                type="button"
                title={label}
                aria-pressed={picked.includes(c.key) && zones[c.key] === z}
                aria-label={`${c.label}: ${label}`}
                className={picked.includes(c.key) && zones[c.key] === z ? "on" : ""}
                style={picked.includes(c.key) && zones[c.key] === z ? { background: CRIT_COLOR[c.key], borderColor: CRIT_COLOR[c.key] } : undefined}
                onClick={() => {
                  setZones({ ...zones, [c.key]: z });
                  setPicked((x) => (x.includes(c.key) ? x : [...x, c.key]));
                }}
              >
                {z}
              </button>
            ))}
          </span>
        </div>
      ))}
      <p className="tiny">3 = สำคัญที่สุด · 2 = สำคัญ · 1 = ไม่ค่อยสำคัญ</p>
    </div>
  );

  /* ---------------------------------------------------------- render */
  const pickedCompareCars = flowCompareIds
    .map((id) => {
      const r = results.find((x) => x.id === id) || null;
      const d = details[id] || null;
      const ac = aiCompare?.cars.find((x) => x.id === id) || null;
      const base = r || d || cars?.find((x) => x.id === id);
      if (!base) return null;
      return { id, base, r, d, ac };
    })
    .filter(Boolean) as {
      id: number;
      base: NonNullable<typeof cars>[number];
      r: Result | null;
      d: CarDetail | null;
      ac: CompareExplainResponse["cars"][number] | null;
    }[];

  return (
    <div className="adv">
      <FlowStepper
        active={step}
        onStepClick={(s) => { if (s === 1 || s === 2) goToStep(s); }}
      />

      {step === 1 && (
        <section className="stage-1">
          <header className="s1-hero">
            <span className="s1-kicker">🎯 KUI CAR · ขั้นตอนที่ 1 จาก 4</span>
            <h1>ตอบ 5 ข้อสั้นๆ เพื่อหารถที่ใช่จาก {cars ? cars.length : 263} รุ่น</h1>
            <p>
              ระบบคำนวณคะแนนแบบโปร่งใสจากสเปกและงบจริง แล้วให้ AI อธิบายอันดับให้ — หากอยากคุยปรึกษาอิสระก่อน กด{" "}
              <Link href="/chat">💬 ถามน้องรูม AI (ตัวเสริม)</Link>
            </p>
          </header>

          <div className="qcard all5" aria-label="แบบสอบถาม 5 ข้อหลัก">
            <div className="qhead">
              <span>โจทย์ของคุณ (ตอบครบทุกข้อ)</span>
              <span className="dots">
                {[1, 2, 3, 4, 5].map((n) => (
                  <i key={n} className={missing.some((m) => m.n === n) ? "" : "done"} />
                ))}
              </span>
            </div>

            <div className="qsec">
              <div className="qsec-h"><span>1. งบซื้อรถ</span><small>จำเป็น · พิมพ์งบ หรือแตะเลขเร็ว</small></div>
              {BudgetChips()}
            </div>

            <div className="qsec">
              <div className="qsec-h"><span>2. การใช้งานหลัก (7 แบบ)</span><small>จำเป็น · เลือกอย่างน้อย 1 ข้อ เลือกได้หลายข้อ</small></div>
              {UseChips()}
              <div className="sub">คนนั่งประจำกี่คน</div>
              <div className="chips">
                <button type="button" className={`chip ${a.seats7 === false ? "on" : ""}`} onClick={() => setA((x) => ({ ...x, seats7: false }))}>ไม่เกิน 5 คน</button>
                <button type="button" className={`chip ${a.seats7 ? "on" : ""}`} onClick={() => setA((x) => ({ ...x, seats7: true }))}>6 คนขึ้นไป</button>
              </div>
            </div>

            <div className="qsec">
              <div className="qsec-h"><span>3. ทรงรถและแบรนด์ที่ชอบ</span><small>จำเป็น · เลือกทั้งสองอย่าง · ไม่ตัดรุ่นอื่น</small></div>
              <div className="sub" style={{ marginTop: 2 }}>ทรงรถ</div>
              {BodyChips()}
              <div className="sub">แบรนด์</div>
              {BrandChips()}
            </div>

            <div className="qsec">
              <div className="qsec-h"><span>4. ขุมพลังที่อยากได้</span><small>จำเป็น · เลือกได้หลายแบบ หรืออะไรก็ได้</small></div>
              {FuelChips()}
            </div>

            <div className="qsec">
              <div className="qsec-h"><span>5. แต่ละด้านสำคัญกับคุณแค่ไหน</span><small>จำเป็น · เลือกให้ครบ 5 ด้าน ({picked.length}/{CARDS.length})</small></div>
              {WeightPicker()}
            </div>

            <div className="qacts all5-acts">
              <span className="tiny">
                {canRank ? "พร้อมจัดอันดับแล้ว · กดดูผลลัพธ์ได้เลย" : `ยังไม่ได้ตอบ: ${missing.map((m) => m.what).join(" · ")}`}
              </span>
              <div className="qacts-r">
                <button type="button" className="go" disabled={!canRank} onClick={submitAllFive}>
                  🎯 จัดอันดับรถให้เลย →
                </button>
              </div>
            </div>
          </div>
        </section>
      )}
      {step === 2 && (
        <section className="stage-2">
          {/* Criteria Summary & Controls */}
          <div className="res-bar">
            <div className="res-sum">
              <strong>ขั้นตอนที่ 2 · รถที่ผ่านเกณฑ์และการจัดอันดับ (AI)</strong>
              <div className="res-pills">
                <span className="rpill hi">💰 {budgetText()}</span>
                {a.uses.length > 0 && <span className="rpill">🧳 ใช้งาน {a.uses.length} ข้อ</span>}{a.seats7 && <span className="rpill">👥 7 ที่นั่ง</span>}
                {a.fuels.length > 0 && <span className="rpill">🔌 {a.fuels.map((f) => FUEL_CHOICES.find((x) => x.key === f)?.label).join("/")}</span>}
                {a.bodies.length > 0 && <span className="rpill">🚗 {a.bodies.map((b) => BODY_CHOICES.find((x) => x.key === b)?.label).join("/")}</span>}
                {a.brands.length > 0 && <span className="rpill">🏷 {a.brands.join(", ")}</span>}
              </div>
            </div>
            <div className="res-acts">
              <button type="button" className="sbtn" onClick={() => goToStep(1)}>← กลับแก้ 5 ข้อ</button>
              <button type="button" className="sbtn pri" onClick={() => setDrawer(true)}>🎛 ปรับเงื่อนไขสด</button>
              <button type="button" className="sbtn ghost" onClick={restart}>↺ เริ่มใหม่</button>
            </div>
          </div>

          {err && <div className="alert">{err} <button type="button" className="btn" onClick={() => setRetryN((n) => n + 1)}>ลองอีกครั้ง</button></div>}
          {!data && !err && <div className="matching">กำลังคัดกรองและจัดอันดับจาก 263 รุ่นในไทย…</div>}

          {data && (
            <>
              {/* AI Top 3 Explanation Card */}
              <div className="ai-explain">
                <div className="aie-head">
                  {/* eslint-disable-next-line @next/next/no-img-element */}
                  <img src="/mascot/room-avatar.png" alt="น้องรูม" className="aie-av" />
                  <div className="aie-title">
                    <b>🤖 น้องรูม AI วิเคราะห์อันดับ Top 3 จากโจทย์ของคุณ</b>
                    <span>
                      เจอรถที่เข้าเกณฑ์ <b>{data.passed_filters}</b> คัน (แสดง Top {results.length})
                      {explainData?.engine && ` · ${explainData.engine.startsWith("llm") ? "เขียนโดย AI" : "สรุปจากสูตรคะแนน"}`}
                      {loading && " · กำลังอัปเดต…"}
                    </span>
                  </div>
                  <Link
                    href={`/chat?q=${encodeURIComponent(results[0] ? `ทำไมอันดับ 1 (${results[0].name}) ถึงเข้ากับฉัน และเทียบกับอันดับ 2 ยังไง?` : "ช่วยแนะนำรถตามงบนี้ให้หน่อย")}`}
                    className="aie-chat"
                  >
                    💬 ถามต่อในแชท
                  </Link>
                </div>

                {explainBusy && !explainData ? (
                  <p className="aie-loading">น้องรูมกำลังอ่านสเปกและข้อมูลอ้างอิง สำหรับ Top 3…</p>
                ) : explainData ? (
                  <>
                    <div className="aie-text">{readable(explainData.text)}</div>
                    {explainData.graph_paths && explainData.graph_paths.length > 0 && (
                      <details className="gsrc">
                        <summary>ดูเส้นทางเหตุผลในกราฟความรู้ ({explainData.graph_paths.length} จุด)</summary>
                        <ul>
                          {explainData.graph_paths.slice(0, 6).map((p, j) => (
                            <li key={j}>
                              {p.need_label} → {p.attribute_label} ({Math.round(p.weight * 100)}%) → {p.car}: {p.value || "ไม่มีข้อมูล"}
                              {p.estimated ? " (ค่าประมาณ)" : ""}
                              {p.source ? ` [${p.source}]` : ""}
                            </li>
                          ))}
                        </ul>
                      </details>
                    )}
                    {explainData.sources && explainData.sources.length > 0 && (
                      <details className="gsrc">
                        <summary>แหล่งข้อมูลอ้างอิง ({explainData.sources.length})</summary>
                        <ol>
                          {explainData.sources.map((s) => (
                            <li key={s.id}>
                              <b>[{s.id}]</b> <span className="gk">{SOURCE_KIND_TH[s.source_kind] || s.source_kind}</span> {s.text}
                              {s.url && <> · <a href={s.url} target="_blank" rel="noopener noreferrer">เปิดลิงก์ ↗</a></>}
                              {s.urls && s.urls.slice(1).map((u, k) => <span key={u}> · <a href={u} target="_blank" rel="noopener noreferrer">กระทู้ {k + 2} ↗</a></span>)}
                            </li>
                          ))}
                        </ol>
                      </details>
                    )}
                  </>
                ) : null}
              </div>

              {data.too_few_results && data.filter_impact?.[0] && (
                <div className="alert warn-box">
                  <b>เหลือน้อยเพราะเงื่อนไข “{data.filter_impact[0].label}”</b> ตัดออก {data.filter_impact[0].removed} คัน
                  {data.near_misses && data.near_misses.length > 0 && (
                    <div className="nm-line">
                      รุ่นที่เกือบผ่าน: {data.near_misses.slice(0, 3).map((m) => `${m.name} (${baht(m.price)} บ. · ${m.reason})`).join(" · ")}
                    </div>
                  )}
                </div>
              )}

              {results.length > 0 && (
                <div className="survey-banner">
                  <span>ช่วยตอบแบบประเมิน 2 นาที บอกว่าผลแนะนำนี้ใช้ง่ายและตรงใจแค่ไหน (ไม่เก็บชื่อ ทำได้เลยโดยไม่ต้องเลือกรถก่อน)</span>
                  <button type="button" className="sbtn pri" onClick={() => setSurveyOpen(true)}>📝 ทำแบบประเมิน 2 นาที</button>
                </div>
              )}

              {results.length === 0 ? (
                <div className="alert">ยังไม่มีรถที่ผ่านเงื่อนไข ลองขยายงบหรือปรับเงื่อนไขที่ปุ่ม “ปรับเงื่อนไขสด” ด้านบน</div>
              ) : (
                <div className="rank-list" aria-label="ผลการจัดอันดับรถ">
                  {a.uses.length === 0 && results.length > 2 && Math.round(results[0].score) === Math.round(results[2].score) && (
                    <div className="more-info">
                      <b>คะแนนยังเท่ากัน เพราะยังไม่รู้ว่าคุณใช้รถแบบไหน</b>
                      <span>ตอบข้อ 2 (การใช้งานหลัก) เพิ่ม แล้วอันดับจะแยกกันชัดขึ้น</span>
                      <button type="button" className="sbtn pri" onClick={() => goToStep(1)}>ตอบข้อ 2 เพิ่ม →</button>
                    </div>
                  )}
                  <CloseCall
                    cars={results.map((r) => {
                      const d = details[r.id];
                      return {
                        id: r.id, name: r.name, score: r.score, price: r.price,
                        yearly: r.annual_cost?.total ?? d?.annual_cost?.total ?? null,
                        electricOnly: electricOnly(d?.fuelType, d?.economy_unit),
                        spec: d && { length: d.length_mm ?? null, stars: d.crash_stars ?? null, program: d.crash_test?.program ?? null },
                      };
                    })}
                  />
                  <div className="rl-top">
                    <span>เลือกเทียบได้สูงสุด {COMPARE_MAX} คัน แล้วกด <b>“เทียบด้วย AI”</b> ด้านล่าง หรือกด <b>“✅ เลือกคันนี้”</b> ไปดูคู่มือโชว์รูมทันที</span>
                    <button type="button" className="survey-pill" onClick={() => setSurveyOpen(true)}>📝 ทำแบบประเมิน 2 นาที</button>
                  </div>

                  {results.map((r) => {
                    const d = details[r.id];
                    const rows = matchRows(a, r, d, r);
                    const specs = buyerSpecs(r, d, r.annual_cost);
                    const okCount = rows.filter((x) => x.status === "ok").length;
                    const asked = rows.filter((x) => x.status !== "na").length;
                    const kidsNote = kidsCrashNote(a.uses, d);
                    const cons = [
                      ...(kidsNote ? [kidsNote] : []),
                      ...r.lifestyle_detail.flatMap((l) => l.missing.map(formatMissingFeature)),
                      ...(r.safety_warning ? [`⚠ ${r.safety_warning}`] : []),
                    ];
                    const why = openWhy === r.id;
                    const inCompare = flowCompareIds.includes(r.id);
                    const compareFull = flowCompareIds.length >= COMPARE_MAX;
                    const full = r.rank <= 3 || openCards.includes(r.id);

                    return (
                      <article key={r.id} className={`rcard ${r.rank <= 3 ? "top3" : ""}`}>
                        <div className="rc-grid">
                          <Link href={`/car/${r.id}`} className="rc-photo" onClick={() => clickResult(r, "detail")}>
                            <CarPhoto photo={r.photo} alt={r.name} className="mimg" />
                            <span className={`mrank ${r.rank === 1 ? "gold" : ""}`}>อันดับ #{r.rank}</span>
                            <span className="mscore"><b>{Math.round(r.score)}%</b><small>เข้ากัน</small></span>
                          </Link>

                          <div className="rc-body">
                            <div className="mname">
                              <Link href={`/car/${r.id}`} onClick={() => clickResult(r, "detail")}>{r.name}</Link>
                              <span className="mprice num">{baht(r.price)} บาท</span>
                            </div>

                            {full && (
                              <>
                            {(r.price_score != null || r.fit_score != null) && (
                              <div className="split">
                                {r.price_score != null && <span>💰 ด้านราคา <b>{Math.round(r.price_score)}</b>/100</span>}
                                {r.fit_score != null && <span>🧩 เข้ากัน (ไม่รวมราคา) <b>{Math.round(r.fit_score)}</b>/100</span>}
                                {r.over_budget ? <span className="over-tag">{r.over_budget.label}</span> : <span>✅ อยู่ในงบ</span>}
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

                              </>
                            )}

                            {cons.length > 0 && (
                              <div className="cons"><b>ควรรู้ก่อนไปโชว์รูม:</b> {cons.slice(0, 3).join(" · ")}</div>
                            )}

                            {r.rank > 3 && (
                              <button
                                type="button"
                                className="more-btn"
                                aria-expanded={full}
                                onClick={() => setOpenCards((ids) => (full ? ids.filter((x) => x !== r.id) : [...ids, r.id]))}
                              >
                                {full ? "ย่อ ↑" : "ดูสเปกและเทียบกับที่คุณบอก ↓"}
                              </button>
                            )}

                            <div className="rc-foot">
                              <div className="rc-actions">
                                <button
                                  type="button"
                                  className={`act-btn ${inCompare ? "cmp-on" : "cmp"}`}
                                  disabled={!inCompare && compareFull}
                                  onClick={() => toggleCompareCar(r)}
                                >
                                  {inCompare ? "✓ เลือกเทียบแล้ว" : "⚖ เลือกเทียบ"}
                                </button>
                                <button
                                  type="button"
                                  className="act-btn pick"
                                  onClick={() => selectFinalCar(r.id, r.name, r.rank)}
                                >
                                  ✅ เลือกคันนี้ (ไปโชว์รูม)
                                </button>
                              </div>
                              <div className="mlinks">
                                <button
                                  type="button"
                                  className="why"
                                  onClick={() => { if (!why) clickResult(r, "score"); setOpenWhy(why ? null : r.id); }}
                                  aria-expanded={why}
                                >
                                  {why ? "ซ่อนที่มาคะแนน" : `ที่มาของ ${Math.round(r.score)}% ↓`}
                                </button>
                                <Link href={`/car/${r.id}`} onClick={() => clickResult(r, "detail")}>รายละเอียด</Link>
                                <Link
                                  href={`/chat?q=${encodeURIComponent(`เล่าเรื่อง ${r.name} ให้ฟังหน่อย ทำไมถึงเข้ากับฉัน และมีข้อควรระวังอะไรบ้าง?`)}`}
                                  onClick={() => clickResult(r, "ask")}
                                >
                                  💬 ถามน้องรูม
                                </Link>
                                {r.official_url && (
                                  <a href={r.official_url} target="_blank" rel="noopener noreferrer" onClick={() => clickResult(r, "official")}>
                                    เว็บทางการ ↗
                                  </a>
                                )}
                              </div>
                            </div>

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
                                        <td>{data.inactive_criteria?.includes(c.key) ? <span className="muted">ไม่นับ (อะไรก็ได้)</span> : `${data.effective_weights_pct?.[c.key] ?? weights[c.key]}%`}</td>
                                        <td><b>{data.inactive_criteria?.includes(c.key) ? "–" : p ? `${p.got}/${p.max}` : `+${r.contribution[c.key] ?? 0}`}</b></td>
                                      </tr>
                                    );
                                  })}
                                  <tr className="sum"><td colSpan={3}>รวม</td><td><b>{Math.round(r.score)}%</b></td></tr>
                                </tbody>
                              </table>
                            )}
                          </div>
                        </div>
                      </article>
                    );
                  })}
                </div>
              )}

              {data.other_body_results && data.other_body_results.length > 0 && (
                <div className="more-info" aria-label="ทรงอื่นที่น่าสนใจ">
                  <b>ทรงอื่นที่น่าสนใจ</b>
                  <span>ไม่ใช่ทรงที่คุณเลือก แต่เข้ากับการใช้งานและงบ: {data.other_body_results.map((o, i) => (
                    <span key={o.id}>{i > 0 && " · "}<Link href={`/car/${o.id}`}>{o.name}</Link> ({BODY_CHOICES.find((x) => x.key === o.bodyType)?.label || o.bodyType}, {baht(o.price)} บ., เข้ากัน {Math.round(o.score)}%)</span>
                  ))}</span>
                </div>
              )}
            </>
          )}
        </section>
      )}

      {/* Step 3: In-flow AI Comparison (stays inside /advisor, never leaves the 5-step flow) */}
      {step === 3 && (
        <section className="stage-3" aria-label="เทียบรถที่เลือกด้วย AI">
          <div className="res-bar">
            <div className="res-sum">
              <strong>ขั้นตอนที่ 3 · เทียบรถที่เลือกด้วย AI ({pickedCompareCars.length} คัน)</strong>
              <div className="res-pills">
                <span className="rpill hi">💰 {budgetText()}</span>
                {a.uses.length > 0 && <span className="rpill">🧳 ใช้งาน {a.uses.length} ข้อ</span>}{a.seats7 && <span className="rpill">👥 7 ที่นั่ง</span>}
                {a.fuels.length > 0 && <span className="rpill">🔌 {a.fuels.map((f) => FUEL_CHOICES.find((x) => x.key === f)?.label).join("/")}</span>}
              </div>
            </div>
            <div className="res-acts">
              <button type="button" className="sbtn" onClick={() => goToStep(2)}>← กลับไปดูอันดับรถ</button>
              <button type="button" className="sbtn pri" onClick={() => setDrawer(true)}>🎛 ปรับเงื่อนไขสด</button>
              <button type="button" className="sbtn ghost" onClick={restart}>↺ เริ่มใหม่</button>
            </div>
          </div>

          {pickedCompareCars.length < 2 ? (
            <div className="alert">
              กรุณาเลือกอย่างน้อย 2 คันจากผลการจัดอันดับเพื่อเทียบด้วย AI{" "}
              <button type="button" className="sbtn" onClick={() => goToStep(2)}>กลับไปเลือกเพิ่ม</button>
            </div>
          ) : (
            <>
              {/* 3-Angle Synchronized Showcase */}
              <div className="cmp3-shell">
                {pickedCompareCars.some((x) => Boolean(x.base.photo.angles)) && (
                  <div className="cmp3-bar">
                    <span className="cmp3-lbl">🎥 หมุนดูมุมรถพร้อมกันทั้ง {pickedCompareCars.length} คัน:</span>
                    <div className="cmp3-pills" role="group" aria-label="สลับมุมมองรถพร้อมกัน">
                      {ANGLE_ITEMS.map((item) => (
                        <button
                          key={item.key}
                          type="button"
                          className={compareAngle === item.key ? "on" : ""}
                          onClick={() => setCompareAngle(item.key)}
                        >
                          {item.label}
                        </button>
                      ))}
                    </div>
                  </div>
                )}

                <div className="cmp3-grid" style={{ ["--cn" as string]: pickedCompareCars.length }}>
                  {pickedCompareCars.map(({ id, base, r, d, ac }, idx) => {
                    const photo = base.photo.angles
                      ? { file: base.photo.angles[compareAngle], credit: base.photo.credit }
                      : base.photo;
                    const isWinner = !!(aiCompare?.personalized && aiCompare.winner_id === id);
                    const isTied = !!aiCompare?.tie_ids?.includes(id);
                    const score = ac?.score ?? r?.score ?? null;
                    const priceScore = ac?.price_score ?? r?.price_score ?? null;
                    const fitScore = ac?.fit_score ?? r?.fit_score ?? null;
                    const overBudget = ac?.over_budget ?? r?.over_budget ?? null;
                    const hp = r?.horsepower ?? d?.horsepower ?? base.horsepower;
                    return (
                      <article key={id} className={`cmp3-card ${isWinner ? "win" : ""}`}>
                        <button type="button" className="cmp3-rm" aria-label={`เอา ${base.name} ออก`} onClick={() => removeCompareCar(id)}>✕</button>
                        <Link href={`/car/${id}`} className="cmp3-photo">
                          <CarPhoto photo={photo} alt={`${base.name} ${ANGLE_ITEMS.find((x) => x.key === compareAngle)?.label || ""}`} className="mimg" />
                          {score != null && (
                            <span className="mscore"><b>{Math.round(score)}%</b><small>เข้ากัน</small></span>
                          )}
                        </Link>
                        <div className="cmp3-body">
                          {isWinner && <span className="cmp3-win">🏆 AI แนะนำเหมาะสุด</span>}
                          {isTied && <span className="cmp3-win">🤝 สูสีกัน</span>}
                          <Link href={`/car/${id}`} className="cmp3-name">{base.name}</Link>
                          <div className="cmp3-price num">{baht(base.price)} บาท</div>
                          {(priceScore != null || fitScore != null) && (
                            <div className="split" style={{ marginTop: 2 }}>
                              {priceScore != null && <span>💰 ราคา <b>{Math.round(priceScore)}</b>/100</span>}
                              {fitScore != null && <span>🧩 สเปก <b>{Math.round(fitScore)}</b>/100</span>}
                            </div>
                          )}
                          {overBudget && <span className="over-tag" style={{ alignSelf: "start" }}>{overBudget.label}</span>}
                          {kidsCrashNote(a.uses, d) && <span className="over-tag" style={{ alignSelf: "start" }}>{kidsCrashNote(a.uses, d)}</span>}
                          <div className="cmp3-meta">
                            <span>{BODY_TH[base.bodyType] || base.bodyType}</span>
                            <span>·</span>
                            <span>{FUEL_TH[base.fuelType] || base.fuelType}</span>
                            <span>·</span>
                            <span>{base.seats} ที่นั่ง</span>
                            {hp ? <><span>·</span><span>{hp} แรงม้า</span></> : null}
                          </div>
                          <div className="cmp3-acts">
                            <button
                              type="button"
                              className="act-btn pick"
                              style={{ width: "100%" }}
                              onClick={() => selectFinalCar(id, base.name, r?.rank || idx + 1)}
                            >
                              ✅ เลือกคันนี้ (ไปโชว์รูม)
                            </button>
                            <Link href={`/car/${id}`} className="cmp3-det">ดูรายละเอียดเต็ม →</Link>
                          </div>
                        </div>
                      </article>
                    );
                  })}
                </div>
              </div>

              <CloseCall
                cars={pickedCompareCars.map(({ id, base, r, d, ac }) => ({
                  id, name: base.name, price: base.price,
                  score: ac?.score ?? r?.score ?? null,
                  yearly: r?.annual_cost?.total ?? d?.annual_cost?.total ?? null,
                  spec: d ? { length: d.length_mm ?? null, stars: d.crash_stars ?? null, program: d.crash_test?.program ?? null } : undefined,
                }))}
              />

              {/* AI Compare Verdict Card */}
              <div className="ai-explain" style={{ marginTop: 16 }}>
                <div className="aie-head">
                  {/* eslint-disable-next-line @next/next/no-img-element */}
                  <img src="/mascot/room-avatar.png" alt="น้องรูม" className="aie-av" />
                  <div className="aie-title">
                    <b>🤖 น้องรูม AI ช่วยเทียบจากโจทย์ 5 ข้อของคุณ</b>
                    <span>
                      เทียบจากสเปกจริง + คะแนนตรงโจทย์รายคัน
                      {aiCompare?.engine && ` · ${aiCompare.engine.startsWith("llm") ? "เขียนโดย AI" : "สรุปจากสูตรระบบ"}`}
                    </span>
                  </div>
                  <Link
                    href={`/chat?q=${encodeURIComponent(`ช่วยเทียบ ${pickedCompareCars.map((x) => x.base.name).join(" กับ ")} ตามงบ ${budgetText()} ให้หน่อย`)}`}
                    className="aie-chat"
                  >
                    💬 ถามน้องรูมเพิ่มเรื่องคู่นี้
                  </Link>
                </div>
                {aiCompareBusy && !aiCompare ? (
                  <p className="aie-loading">น้องรูมกำลังวิเคราะห์จุดเด่น ข้อแลก และหลักฐานอ้างอิง…</p>
                ) : aiCompare ? (
                  <>
                    {aiCompare.winner_reason && (
                      <div className="cmp3-wbox">{aiCompare.tie_ids?.length ? <>🤝 <b>สูสีกัน เลือกตามที่คุณให้ความสำคัญ:</b></> : <>🏆 <b>เหมาะกับคุณที่สุด:</b></>} {aiCompare.winner_reason}</div>
                    )}
                    <div className="aie-text">{readable(aiCompare.text)}</div>
                    {aiCompare.graph_paths && aiCompare.graph_paths.length > 0 && (
                      <details className="gsrc">
                        <summary>ดูเส้นทางเหตุผลในกราฟความรู้ ({aiCompare.graph_paths.length} จุด)</summary>
                        <ul>
                          {aiCompare.graph_paths.slice(0, 6).map((p, j) => (
                            <li key={j}>
                              {p.need_label} → {p.attribute_label} ({Math.round(p.weight * 100)}%) → {p.car}: {p.value || "ไม่มีข้อมูล"}
                              {p.estimated ? " (ค่าประมาณ)" : ""}
                              {p.source ? ` [${p.source}]` : ""}
                            </li>
                          ))}
                        </ul>
                      </details>
                    )}
                    {aiCompare.sources && aiCompare.sources.length > 0 && (
                      <details className="gsrc">
                        <summary>แหล่งข้อมูลอ้างอิง ({aiCompare.sources.length})</summary>
                        <ol>
                          {aiCompare.sources.map((s) => (
                            <li key={s.id}>
                              <b>[{s.id}]</b> <span className="gk">{SOURCE_KIND_TH[s.source_kind] || s.source_kind}</span> {s.text}
                              {s.url && <> · <a href={s.url} target="_blank" rel="noopener noreferrer">เปิดลิงก์ ↗</a></>}
                              {s.urls && s.urls.slice(1).map((u, k) => <span key={u}> · <a href={u} target="_blank" rel="noopener noreferrer">กระทู้ {k + 2} ↗</a></span>)}
                            </li>
                          ))}
                        </ol>
                      </details>
                    )}
                  </>
                ) : null}
              </div>

              {/* Side-by-side Track-Back */}
              {(() => {
                const perCar = pickedCompareCars.map(({ base, r, d }) => matchRows(a, base, d, r));
                return (
                  <div className="cmp3-panel">
                    <h3>เทียบกับโจทย์ 5 ข้อที่คุณบอกไว้</h3>
                    <div className="cmp3-tscroll">
                      <table className="track">
                        <thead>
                          <tr>
                            <th>โจทย์ของคุณ</th>
                            {pickedCompareCars.map((x, i) => (
                              <th key={x.id}>
                                {x.base.name}{" "}
                                <small style={{ color: "#0F9D74", fontWeight: 700 }}>
                                  (ตรง {perCar[i].filter((r) => r.status === "ok").length}/{perCar[i].filter((r) => r.status !== "na").length})
                                </small>
                              </th>
                            ))}
                          </tr>
                        </thead>
                        <tbody>
                          {perCar[0].map((row, ri) => (
                            <tr key={row.key}>
                              <td><span aria-hidden>{row.icon}</span> <b>{row.dim}:</b> {row.you}</td>
                              {perCar.map((rows, ci) => (
                                <td key={pickedCompareCars[ci].id} className={rows[ri].status} title={STATUS_TH[rows[ri].status]}>
                                  <b className="cmp3-st">{STATUS_ICON[rows[ri].status]}</b> {rows[ri].car}
                                </td>
                              ))}
                            </tr>
                          ))}
                        </tbody>
                      </table>
                    </div>
                  </div>
                );
              })()}

              {/* Rich 5-Group Decision Comparison + Pantip Owner Voices (NO installment prices) */}
              <FlowCompareDetails items={pickedCompareCars} uses={a.uses} />
            </>
          )}
        </section>
      )}

      {/* Sticky Bottom Compare Bar (Step 2 only) */}
      {step === 2 && flowCompareIds.length > 0 && (
        <div className="cmp-tray" role="region" aria-label="รถที่เลือกไว้เทียบในขั้นตอนที่ 3">
          <div className="ct-in">
            <div className="ct-cars">
              <b>⚖ เลือกเทียบในขั้นถัดไป ({flowCompareIds.length}/{COMPARE_MAX})</b>
              {pickedCompareCars.map(({ id, base }) => (
                <span key={id} className="ct-pill">
                  {base.name}
                  <button type="button" aria-label={`เอา ${base.name} ออก`} onClick={() => removeCompareCar(id)}>×</button>
                </span>
              ))}
              {flowCompareIds.length < 2 && <span className="ct-hint">เลือกอีกอย่างน้อย 1 คันเพื่อเทียบด้วย AI</span>}
            </div>
            <div className="ct-acts">
              <button type="button" className="ct-clear" onClick={() => setFlowCompareIds([])}>ล้าง</button>
              <button
                type="button"
                className="go"
                disabled={flowCompareIds.length < 2}
                onClick={() => goToStep(3)}
              >
                ⚖ เทียบด้วย AI ({flowCompareIds.length} คัน) →
              </button>
            </div>
          </div>
        </div>
      )}

      {/* Slide-over Live Profile Drawer */}
      <aside className={`side ${drawer ? "open" : ""}`} onClick={(e) => { if (e.target === e.currentTarget) setDrawer(false); }}>
        <div className="side-in">
          <button type="button" className="close" aria-label="ปิด" onClick={() => setDrawer(false)}>✕</button>
          <div className="profile">
            <div className="ph">
              <b>ปรับเงื่อนไขของคุณ</b>
              <span className="tiny">เปลี่ยนแล้วอันดับและคำอธิบาย AI อัปเดตทันที</span>
            </div>
            <details open><summary>💰 งบ · {budgetText()}</summary>{BudgetChips()}</details>
            <details open={a.uses.length > 0}><summary>🧳 การใช้งาน {a.uses.length ? `· ${a.uses.length} ข้อ` : ""}</summary>{UseChips()}</details>
            <details open={a.fuels.length > 0}><summary>🔌 ขุมพลัง {a.fuels.length ? `· ${a.fuels.map((f) => FUEL_CHOICES.find((x) => x.key === f)?.label).join("/")}` : "· อะไรก็ได้"}</summary>{FuelChips()}</details>
            <details open={a.bodies.length > 0}><summary>🚗 ทรงรถ {a.bodies.length ? `· ${a.bodies.length} แบบ` : "· ไหนก็ได้"}</summary>{BodyChips()}</details>
            <details open={a.brands.length > 0}><summary>🏷 แบรนด์ {a.brands.length ? `· ${a.brands.join(", ")}` : "· ไม่ยึดติด"}</summary>{BrandChips()}</details>
            <details><summary>⚖ น้ำหนักความสำคัญ</summary>{WeightPicker()}</details>
            <button type="button" className="go wide" onClick={() => setDrawer(false)}>ดูผลลัพธ์</button>
          </div>
        </div>
      </aside>

      {surveyOpen && (
        <div className="sv-back" role="dialog" aria-modal="true" aria-label="แบบสอบถามหลังทดลองใช้" onClick={() => setSurveyOpen(false)}>
          <div className="sv-box" onClick={(e) => e.stopPropagation()}>
            <div className="sv-head">
              {/* eslint-disable-next-line @next/next/no-img-element */}
              <img src="/mascot/room-avatar.png" alt="" width={40} height={40} />
              <div><b>รูมขอเวลา 2 นาทีนะครับ</b><span>บอกหน่อยว่าเว็บนี้ใช้ง่ายแค่ไหน (ไม่เก็บชื่อ)</span></div>
              <button type="button" className="sv-x" aria-label="ปิด" onClick={() => setSurveyOpen(false)}>✕</button>
            </div>
            <div className="sv-body">
              <p>12 ข้อสั้น ๆ ส่วนใหญ่แค่กด 1–5 คำตอบของคุณช่วยให้รูมรู้ว่าต้องปรับตรงไหน และเป็นข้อมูลจริงในงานวิจัยของนักศึกษา NIDA</p>
              <p className="sv-note">เปิดในแท็บใหม่ ผลแนะนำรถในหน้านี้ยังอยู่ครบ</p>
            </div>
            <div className="sv-foot">
              <Link className="sv-go" href="/feedback" target="_blank" rel="noopener" onClick={() => setSurveyOpen(false)}>เริ่มทำแบบประเมิน ↗</Link>
              <button type="button" onClick={() => setSurveyOpen(false)}>ไว้ทีหลัง</button>
            </div>
          </div>
        </div>
      )}

      <style jsx global>{`
        .adv {
          --acc: #171717; --acc2: #333333; --wash: #F0FAFB; --line: #E6E8EF;
          --ink: #171717; --mut: #64748B; --ok: #0F9D74; --mid: #D8930F; --no: #D9467A;
          background: linear-gradient(180deg, #F5FCFD 0%, #F6F8FB 35%);
          min-height: calc(100vh - 64px);
          padding: 18px 14px 96px;
          color: var(--ink);
        }
        .adv .stage-1, .adv .stage-2, .adv .stage-3 { max-width: 1120px; margin: 0 auto; }
        .adv .s1-hero { max-width: 900px; margin: 0 auto 14px; padding: 6px 4px; }
        .adv .s1-kicker { display: inline-block; font-size: 12.5px; font-weight: 700; color: var(--acc); background: var(--wash); padding: 4px 12px; border-radius: 999px; margin-bottom: 8px; }
        .adv .s1-hero h1 { font-size: clamp(24px, 3vw, 32px); margin: 0 0 6px; color: var(--ink); }
        .adv .s1-hero p { margin: 0; font-size: 14.5px; color: var(--mut); }
        .adv .s1-hero a { color: var(--acc); font-weight: 700; text-decoration: none; }

        .adv .qcard.all5 { max-width: 900px; margin: 0 auto; background: #fff; border: 1.5px solid #DEF5F7; border-radius: 22px; padding: 20px; box-shadow: 0 10px 28px rgba(23,23,23,.08); display: grid; gap: 14px; }
        .adv .qsec { padding-top: 14px; border-top: 1px solid #DEDCD9; }
        .adv .qsec:first-of-type { padding-top: 0; border-top: 0; }
        .adv .qsec-h { display: flex; align-items: baseline; justify-content: space-between; gap: 8px; flex-wrap: wrap; margin-bottom: 8px; font-size: 15.5px; font-weight: 700; color: var(--ink); }
        .adv .qsec-h small { font-weight: 500; font-size: 12.5px; color: var(--mut); }
        .adv .qhead { display: flex; justify-content: space-between; align-items: center; font-size: 13px; color: var(--mut); font-weight: 700; }
        .adv .dots { display: flex; gap: 4px; } .adv .dots i { width: 20px; height: 5px; border-radius: 3px; background: var(--line); } .adv .dots i.done { background: var(--acc2); }
        .adv .sub { font-size: 12.5px; font-weight: 700; color: var(--mut); margin: 10px 0 6px; }
        .adv .chips { display: flex; flex-wrap: wrap; gap: 7px; }
        .adv .chip { border: 1.5px solid var(--line); background: #fff; border-radius: 999px; padding: 7px 14px; font: inherit; font-size: 14px; cursor: pointer; color: var(--ink); transition: .12s; }
        .adv .chip:hover { border-color: var(--acc2); }
        .adv .chip.on { background: var(--acc); border-color: var(--acc); color: #fff; font-weight: 600; }
        .adv .chip.sm { font-size: 13px; padding: 5px 12px; }
        .adv .chip.more { border-style: dashed; color: var(--acc); }
        .adv .search { width: 100%; margin: 0 0 10px; padding: 9px 12px; border: 1.5px solid var(--line); border-radius: 12px; font: inherit; }
        .adv .budget-box { display: flex; align-items: center; gap: 8px; margin-top: 2px; }
        .adv .budget-box .cb-input { margin-top: 0; max-width: 240px; font-weight: 700; font-size: 16px; color: var(--ink); }
        .adv .budget-unit { font-size: 14px; font-weight: 700; color: var(--mut); white-space: nowrap; }
        .adv .weights { display: grid; gap: 8px; max-width: 560px; }
        .adv .wrow { display: flex; justify-content: space-between; align-items: center; gap: 8px; font-size: 14px; }
        .adv .seg { display: inline-flex; gap: 4px; }
        .adv .seg button { width: 34px; height: 32px; border-radius: 9px; border: 1.5px solid var(--line); background: #fff; font: inherit; font-weight: 700; cursor: pointer; }
        .adv .seg button.on { color: #fff; }
        .adv .qacts { display: flex; justify-content: space-between; align-items: center; padding-top: 14px; border-top: 1px solid #DEDCD9; gap: 10px; flex-wrap: wrap; }
        .adv .qacts-r { display: flex; align-items: center; gap: 8px; flex-wrap: wrap; margin-left: auto; justify-content: flex-end; }
        .adv .go { border: 0; background: linear-gradient(110deg, #171717, #333333); color: #fff; border-radius: 999px; padding: 10px 22px; font: inherit; font-weight: 700; cursor: pointer; }
        .adv .go:disabled { opacity: .45; cursor: default; }
        .adv .go.wide { width: 100%; margin-top: 10px; }
        .adv .tiny { font-size: 12.5px; color: var(--mut); margin: 4px 0 0; }

        /* Stage 2 */
        .adv .res-bar { background: #fff; border: 1px solid var(--line); border-radius: 18px; padding: 14px 16px; display: flex; justify-content: space-between; align-items: center; gap: 12px; flex-wrap: wrap; margin-bottom: 14px; }
        .adv .res-sum { display: grid; gap: 6px; }
        .adv .res-sum strong { font-size: 16px; }
        .adv .res-pills { display: flex; flex-wrap: wrap; gap: 6px; }
        .adv .rpill { font-size: 12.5px; padding: 3px 10px; border-radius: 999px; background: #F1F5F9; color: var(--ink); font-weight: 600; }
        .adv .rpill.hi { background: var(--wash); color: var(--acc); }
        .adv .res-acts { display: flex; gap: 6px; flex-wrap: wrap; }
        .adv .sbtn { border: 1.5px solid var(--line); background: #fff; border-radius: 999px; padding: 7px 14px; font: inherit; font-size: 13px; font-weight: 700; cursor: pointer; color: var(--ink); }
        .adv .sbtn.pri { border-color: #53DDEA; background: var(--wash); color: var(--acc); }
        .adv .sbtn.ghost { color: var(--mut); }

        .adv .more-info { display: flex; flex-direction: column; align-items: flex-start; gap: 6px; background: #F0FAFB; border: 1.5px solid #53DDEA; border-radius: 16px; padding: 12px 16px; margin: 14px 0; font-size: 13.5px; color: var(--ink); }
        .adv .more-btn { align-self: flex-start; background: none; border: 0; padding: 6px 0; font: inherit; font-size: 13.5px; font-weight: 600; color: #18B1BF; cursor: pointer; }
        .adv .close-call { background: #FFF8E6; border: 1.5px solid #F2D58A; border-radius: 16px; padding: 12px 16px; margin: 14px 0; font-size: 13.5px; color: var(--ink); }
        .adv .close-call .cc-title { font-size: 15px; }
        .adv .close-call p { margin: 4px 0 0; color: var(--mut); }
        .adv .close-call ul { list-style: none; margin: 8px 0 0; padding: 0; display: grid; gap: 6px; }
        .adv .close-call li { display: flex; flex-wrap: wrap; gap: 2px 14px; }
        .adv .close-call li strong { min-width: 170px; }
        @media (max-width: 640px) { .adv .close-call li strong { flex-basis: 100%; } }
        .adv .close-call .cc-note { font-size: 12px; margin-top: 8px; }
        .adv .ai-explain { background: #fff; border: 1.5px solid #53DDEA; border-radius: 20px; padding: 16px 18px; box-shadow: 0 8px 24px rgba(23,23,23,.08); margin-bottom: 16px; }
        .adv .aie-head { display: flex; align-items: center; gap: 10px; flex-wrap: wrap; margin-bottom: 10px; }
        .adv .aie-av { width: 42px; height: 42px; border-radius: 50%; background: var(--wash); }
        .adv .aie-title { flex: 1; min-width: 220px; display: grid; line-height: 1.3; }
        .adv .aie-title b { font-size: 15.5px; color: var(--ink); }
        .adv .aie-title span { font-size: 12.5px; color: var(--mut); }
        .adv .aie-chat { border: 1.5px solid #53DDEA; color: var(--acc); background: #fff; border-radius: 999px; padding: 6px 13px; font-size: 13px; font-weight: 700; text-decoration: none; white-space: nowrap; }
        .adv .aie-chat:hover { background: var(--wash); }
        .adv .aie-loading { margin: 0; font-size: 14px; color: var(--acc); font-weight: 600; }
        .adv .aie-text { font-size: 14.5px; line-height: 1.65; white-space: pre-wrap; color: var(--ink); }

        .adv .gsrc { margin-top: 8px; font-size: 12.5px; color: var(--mut); }
        .adv .gsrc summary { cursor: pointer; font-weight: 700; color: var(--acc); }
        .adv .gsrc ol, .adv .gsrc ul { margin: 6px 0 0; padding-left: 18px; display: grid; gap: 4px; }
        .adv .gsrc a { color: var(--acc); }
        .adv .gk { display: inline-block; padding: 0 6px; border-radius: 6px; background: var(--wash); font-size: 11.5px; }

        .adv .rl-top { display: flex; justify-content: space-between; align-items: center; gap: 10px; flex-wrap: wrap; margin-bottom: 10px; font-size: 13.5px; color: var(--mut); }
        .adv .survey-banner { display: flex; justify-content: space-between; align-items: center; gap: 10px 14px; flex-wrap: wrap; background: #F0FAFB; border: 1.5px solid #53DDEA; border-radius: 14px; padding: 10px 14px; margin: 0 0 12px; font-size: 13.5px; color: var(--ink); }
        .adv .survey-pill { border: 1.5px solid var(--line); background: #fff; color: var(--ink); border-radius: 999px; padding: 5px 12px; font: inherit; font-size: 12.5px; font-weight: 700; cursor: pointer; }
        .adv .rank-list { display: grid; gap: 14px; }
        .adv .rcard { background: #fff; border: 1.5px solid var(--line); border-radius: 20px; overflow: hidden; box-shadow: 0 6px 18px rgba(23,23,23,.05); }
        .adv .rcard.top3 { border-color: #53DDEA; }
        .adv .rc-grid { display: grid; grid-template-columns: 320px 1fr; }
        @media (max-width: 860px) { .adv .rc-grid { grid-template-columns: 1fr; } }
        .adv .rc-photo { position: relative; display: block; background: linear-gradient(180deg, #EEF0F6, #F8FAFC); min-height: 220px; }
        .adv .rc-photo .mimg { width: 100%; height: 100%; object-fit: contain; padding: 8px; }
        .adv .mrank { position: absolute; left: 12px; top: 12px; background: var(--ink); color: #fff; border-radius: 999px; padding: 4px 11px; font-weight: 800; font-size: 13px; }
        .adv .mrank.gold { background: linear-gradient(110deg, #171717, #333333); }
        .adv .mscore { position: absolute; right: 12px; top: 12px; background: #fff; border: 2px solid var(--acc); border-radius: 14px; padding: 4px 10px; display: grid; text-align: center; line-height: 1.1; color: var(--acc); }
        .adv .mscore b { font-size: 19px; } .adv .mscore small { font-size: 11px; }

        .adv .rc-body { padding: 14px 18px 16px; }
        .adv .mname { display: flex; flex-wrap: wrap; justify-content: space-between; align-items: baseline; gap: 6px 12px; }
        .adv .mname a { font-size: 20px; font-weight: 800; color: var(--ink); text-decoration: none; }
        .adv .mprice { font-size: 17px; font-weight: 800; color: var(--acc); }
        .adv .split { display: flex; flex-wrap: wrap; gap: 6px 14px; font-size: 13px; color: var(--mut); margin-top: 6px; align-items: center; }
        .adv .split b { color: var(--ink); }
        .adv .over-tag { background: #FCEFD6; color: #9A5B00; font-size: 12px; font-weight: 700; padding: 2px 9px; border-radius: 999px; }

        .adv h4 { font-size: 13.5px; margin: 14px 0 6px; color: var(--ink); }
        .adv h4 small { color: var(--ok); font-weight: 700; margin-left: 6px; }
        .adv .track { width: 100%; border-collapse: collapse; font-size: 13.5px; }
        .adv .track th { text-align: left; font-size: 11.5px; color: var(--mut); font-weight: 600; padding: 0 6px 4px; }
        .adv .track td { padding: 5px 6px; border-top: 1px solid #F0F1F5; vertical-align: top; }
        .adv .track .ti { width: 22px; padding-right: 0; } .adv .track .ts { width: 28px; text-align: center; }
        .adv .ts span { display: inline-grid; place-items: center; width: 22px; height: 22px; border-radius: 50%; font-weight: 800; font-size: 12px; background: #DEDCD9; color: var(--mut); }
        .adv .track tr.ok .ts span { background: #DDF5EC; color: var(--ok); }
        .adv .track tr.mid .ts span { background: #FCEFD6; color: var(--mid); }
        .adv .track tr.no .ts span { background: #FCE3EC; color: var(--no); }
        .adv .track tr.na td { color: var(--mut); }

        .adv .specs { display: grid; grid-template-columns: repeat(auto-fill, minmax(128px, 1fr)); gap: 6px; }
        .adv .spec { background: #F5F2F8; border-radius: 12px; padding: 8px 10px; display: grid; gap: 1px; }
        .adv .spec small { font-size: 11.5px; color: var(--mut); } .adv .spec sup { color: var(--mid); }
        .adv .spec b { font-size: 14px; } .adv .spec span { font-size: 11.5px; color: var(--mut); }
        .adv .spec.loading { color: var(--mut); font-size: 13px; place-items: center; }

        .adv .cons { margin-top: 10px; font-size: 13px; background: #FFF8EB; border-radius: 12px; padding: 8px 10px; color: #7A5200; }
        .adv .rc-foot { display: flex; justify-content: space-between; align-items: center; gap: 10px; flex-wrap: wrap; margin-top: 12px; padding-top: 12px; border-top: 1px solid #F0F1F5; }
        .adv .rc-actions { display: flex; gap: 8px; flex-wrap: wrap; }
        .adv .act-btn { border-radius: 999px; padding: 8px 15px; font: inherit; font-size: 13.5px; font-weight: 700; cursor: pointer; }
        .adv .act-btn.cmp { border: 1.5px solid #53DDEA; background: #fff; color: var(--acc); }
        .adv .act-btn.cmp-on { border: 1.5px solid var(--ink); background: var(--ink); color: #fff; }
        .adv .act-btn.pick { border: 0; background: #38C498; color: #171717; }
        .adv .act-btn:disabled { opacity: .45; cursor: default; }

        .adv .mlinks { display: flex; flex-wrap: wrap; gap: 12px; font-size: 13px; align-items: center; }
        .adv .mlinks a { color: var(--acc); font-weight: 600; text-decoration: none; }
        .adv .why { border: 0; background: none; color: var(--acc); font: inherit; font-weight: 700; cursor: pointer; padding: 0; font-size: 13px; }
        .adv .score-tbl { width: 100%; border-collapse: collapse; font-size: 13px; margin-top: 8px; }
        .adv .score-tbl th, .adv .score-tbl td { padding: 5px 6px; border-top: 1px solid #F0F1F5; text-align: left; }
        .adv .score-tbl th { color: var(--mut); font-weight: 600; font-size: 11.5px; }
        .adv .score-tbl tr.sum td { border-top: 2px solid var(--line); }

        .adv .matching { padding: 24px; text-align: center; font-weight: 700; color: var(--acc); }
        .adv .alert { background: #FFF4E5; border-radius: 14px; padding: 12px 14px; font-size: 14px; margin-bottom: 14px; }
        .adv .warn-box .nm-line { font-size: 13px; color: #7A5200; margin-top: 4px; }

        /* Sticky Compare Tray */
        .adv .cmp-tray { position: fixed; left: 0; right: 0; bottom: 0; z-index: 900; background: rgba(23,23,23,.96); color: #fff; border-top: 1px solid rgba(255,255,255,.15); padding: 10px 16px; backdrop-filter: blur(8px); }
        .adv .ct-in { max-width: 1120px; margin: 0 auto; display: flex; justify-content: space-between; align-items: center; gap: 10px; flex-wrap: wrap; }
        .adv .ct-cars { display: flex; align-items: center; gap: 8px; flex-wrap: wrap; font-size: 13.5px; }
        .adv .ct-pill { display: inline-flex; align-items: center; gap: 6px; background: rgba(255,255,255,.14); border-radius: 999px; padding: 4px 10px; font-weight: 600; }
        .adv .ct-pill button { border: 0; background: none; color: #fff; font-size: 15px; cursor: pointer; padding: 0 2px; }
        .adv .ct-hint { font-size: 12.5px; opacity: .82; }
        .adv .ct-acts { display: flex; align-items: center; gap: 8px; }
        .adv .ct-clear { border: 1px solid rgba(255,255,255,.3); background: transparent; color: #fff; border-radius: 999px; padding: 8px 14px; font: inherit; font-size: 13px; cursor: pointer; }

        /* Drawer */
        .adv .side { display: none; position: fixed; inset: 0; z-index: 2000; background: rgba(23,23,23,.45); justify-content: flex-end; }
        .adv .side.open { display: flex; }
        .adv .side-in { width: min(410px, 100%); height: 100%; max-height: 100vh; border-radius: 22px 0 0 22px; overflow: auto; background: #fff; border-left: 1px solid var(--line); padding: 16px; position: relative; box-shadow: -12px 0 36px rgba(23,23,23,.24); }
        .adv .close { display: block; position: absolute; right: 12px; top: 10px; border: 0; background: none; font-size: 18px; cursor: pointer; }
        .adv .profile { display: grid; gap: 6px; }
        .adv .ph { display: grid; margin-bottom: 4px; } .adv .ph b { font-size: 16px; }
        .adv details { border-top: 1px solid #F0F1F5; padding: 8px 0 4px; }
        .adv summary { cursor: pointer; font-weight: 700; font-size: 14px; margin-bottom: 6px; }
        .adv .profile .chip { font-size: 13px; padding: 5px 10px; }

        /* Survey Modal */
        .adv .sv-back { position: fixed; inset: 0; z-index: 1000; background: rgba(15, 18, 30, .55); display: flex; align-items: center; justify-content: center; padding: 16px; }
        .adv .sv-box { background: #fff; border-radius: 20px; width: min(520px, 100%); display: flex; flex-direction: column; overflow: hidden; }
        .adv .sv-head { display: flex; gap: 12px; align-items: center; padding: 14px 16px; background: var(--wash); }
        .adv .sv-head img { border-radius: 50%; } .adv .sv-head div { flex: 1; display: grid; } .adv .sv-head span { font-size: 13px; color: var(--mut); }
        .adv .sv-x { border: 0; background: transparent; font-size: 18px; cursor: pointer; }
        .adv .sv-body { padding: 16px; font-size: 15px; display: grid; gap: 6px; } .adv .sv-body p { margin: 0; }
        .adv .sv-note { font-size: 13px; color: var(--mut); }
        .adv .sv-foot .sv-go { background: var(--ink); color: #fff; border-radius: 999px; padding: 8px 16px; font-weight: 700; text-decoration: none; }
        .adv .sv-foot { display: flex; justify-content: space-between; align-items: center; padding: 10px 16px; border-top: 1px solid var(--line); font-size: 14px; }
        .adv .sv-foot button { border: 1px solid var(--line); background: transparent; border-radius: 999px; padding: 8px 16px; cursor: pointer; }

        /* Stage 3: In-flow AI Comparison */
        .adv .cmp3-shell { background: #fff; border: 1.5px solid var(--line); border-radius: 22px; padding: 16px; box-shadow: 0 8px 24px rgba(23,23,23,.06); }
        .adv .cmp3-bar { display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between; gap: 10px; padding-bottom: 12px; margin-bottom: 14px; border-bottom: 1px solid #DEDCD9; }
        .adv .cmp3-lbl { font-size: 14px; font-weight: 700; color: var(--ink); }
        .adv .cmp3-pills { display: inline-flex; gap: 4px; padding: 4px; border-radius: 12px; background: var(--ink); }
        .adv .cmp3-pills button { min-height: 34px; padding: 0 12px; border: 0; border-radius: 9px; background: transparent; color: rgba(255,255,255,.76); font: inherit; font-size: 13px; font-weight: 600; cursor: pointer; }
        .adv .cmp3-pills button.on { background: linear-gradient(110deg, var(--acc), var(--acc2)); color: #fff; font-weight: 700; }
        .adv .cmp3-grid { display: grid; grid-template-columns: repeat(var(--cn, 3), minmax(0, 1fr)); gap: 14px; }
        @media (max-width: 860px) { .adv .cmp3-grid { grid-template-columns: 1fr; } }
        .adv .cmp3-card { position: relative; border: 1.5px solid var(--line); border-radius: 18px; background: #fff; overflow: hidden; display: flex; flex-direction: column; }
        .adv .cmp3-card.win { border-color: var(--acc); box-shadow: 0 10px 26px rgba(23,23,23,.14); }
        .adv .cmp3-rm { position: absolute; right: 10px; top: 10px; z-index: 3; width: 30px; height: 30px; border-radius: 50%; border: 1px solid rgba(23,23,23,.15); background: rgba(255,255,255,.92); font-weight: 700; cursor: pointer; display: grid; place-items: center; }
        .adv .cmp3-photo { position: relative; display: block; aspect-ratio: 16 / 9; background: #E3E2DF; }
        .adv .cmp3-photo .mimg { width: 100%; height: 100%; object-fit: contain; }
        .adv .cmp3-photo .mscore { left: 10px; right: auto; top: 10px; }
        .adv .cmp3-body { padding: 12px 14px 14px; display: flex; flex-direction: column; gap: 6px; flex: 1; }
        .adv .cmp3-win { align-self: flex-start; font-size: 11.5px; font-weight: 800; color: var(--acc); background: var(--wash); border: 1px solid #53DDEA; padding: 2px 9px; border-radius: 999px; }
        .adv .cmp3-name { font-size: 17px; font-weight: 800; color: var(--ink); text-decoration: none; }
        .adv .cmp3-price { font-size: 16px; font-weight: 800; color: var(--acc); }
        .adv .cmp3-meta { display: flex; flex-wrap: wrap; gap: 5px; font-size: 12.5px; color: var(--mut); }
        .adv .cmp3-acts { margin-top: auto; padding-top: 8px; display: grid; gap: 6px; justify-items: center; }
        .adv .cmp3-det { font-size: 13px; color: var(--acc); font-weight: 700; text-decoration: none; }
        .adv .cmp3-wbox { background: var(--wash); border: 1px solid #53DDEA; color: var(--ink); padding: 9px 13px; border-radius: 12px; font-size: 14px; margin-bottom: 10px; }
        .adv .cmp3-wbox b { color: var(--acc); }
        .adv .cmp3-panel { margin-top: 16px; background: #fff; border: 1px solid var(--line); border-radius: 20px; padding: 16px 18px; }
        .adv .cmp3-panel h3 { margin: 0 0 10px; font-size: 16px; color: var(--ink); }
        .adv .cmp3-tscroll { overflow-x: auto; }
        .adv .cmp3-st { display: inline-grid; place-items: center; width: 20px; height: 20px; border-radius: 50%; font-size: 11px; background: #DEDCD9; color: var(--mut); margin-right: 4px; }
        .adv td.ok .cmp3-st { background: #DDF5EC; color: var(--ok); }
        .adv td.mid .cmp3-st { background: #FCEFD6; color: var(--mid); }
        .adv td.no .cmp3-st { background: #FCE3EC; color: var(--no); }

        @media (max-width: 700px) {
          .adv { padding: 10px 8px 110px; }
          .adv .qcard.all5 { padding: 14px; }
          .adv .side.open { align-items: flex-end; }
          .adv .side-in { width: 100%; height: auto; max-height: 85vh; border-radius: 22px 22px 0 0; border-left: 0; }
        }
      `}</style>
    </div>
  );
}
