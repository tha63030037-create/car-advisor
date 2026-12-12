"use client";

/**
 * /advisor — Main Guided Car Advisor Flow (ตัวหลัก):
 * Step 1: Answer 5 concise questions (Budget required: input + slider + shortcuts, 7 usages, body/brand, powertrain, 5-card weights)
 * Step 2: AI-explained ranked matches (POST /api/v2/recommend + POST /api/explain with GraphRAG [S#]),
 *         Track-Back table, 9 buyer specs, Compare selection tray -> Step 3 (/compare), or Final Select -> Step 4 (/car/[id]?selected=1).
 * Optional freeform AI chat lives cleanly in /chat ("ตัวเสริม").
 */
import React, { useEffect, useMemo, useRef, useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { CarPhoto, useCatalogue } from "../components/Site";
import { FlowStepper } from "../components/FlowStepper";
import {
  baht, CARDS, CarDetail, clearLastCriteria, COMPARE_MAX, CRIT_COLOR, ExplainResponse,
  formatMissingFeature, getJSON, Key, logResultClick, postJSON, RecommendResponse as Resp,
  Result, ResultClickAction, saveLastCriteria, SearchSource, searchLogHeaders,
  SOURCE_KIND_TH, useCompare, Zone,
} from "../lib/api";
import {
  Answers, BODY_CHOICES, budgetOf, buyerSpecs, DEFAULT_ZONES, FUEL_CHOICES, matchRows,
  POPULAR_BRANDS, QUICK_BUDGETS, STATUS_ICON, STATUS_TH, STRETCHES, USES,
} from "../lib/trackback";

/** Post-test SUS questionnaire */
const SURVEY_URL = "https://docs.google.com/forms/d/e/1FAIpQLSeFlb8KdO_-gOIWddgO8DWi0PsbJsBVtLvRrRMWX6vopiq3kg/viewform";
const SURVEY_SEEN_KEY = "kuicar:survey-prompted";
const SURVEY_DELAY_MS = 60000;

const ZONES: { z: Zone; label: string }[] = [
  { z: 3, label: "สำคัญที่สุด" },
  { z: 2, label: "สำคัญ" },
  { z: 1, label: "ไม่ค่อยสำคัญ" },
];

const EMPTY: Answers = { budgetKey: null, customBudget: null, stretch: 0.15, uses: [], fuels: [], bodies: [], brands: [] };

export default function Advisor() {
  const router = useRouter();
  const { cars } = useCatalogue();
  const allBrands = useMemo(() => Array.from(new Set((cars || []).map((c) => c.brand))).sort((a, b) => a.localeCompare(b)), [cars]);
  const maxCarPrice = useMemo(() => (cars || []).reduce((m, c) => Math.max(m, c.price || 0), 0), [cars]);
  const sliderMax = Math.max(13000000, Math.ceil(maxCarPrice / 500000) * 500000);
  const cmp = useCompare();

  const [a, setA] = useState<Answers>(EMPTY);
  const [zones, setZones] = useState<Record<Key, Zone>>(DEFAULT_ZONES);
  const [revealed, setRevealed] = useState(false);
  const [data, setData] = useState<Resp | null>(null);
  const [loading, setLoading] = useState(false);
  const [err, setErr] = useState<string | null>(null);
  const [explainData, setExplainData] = useState<ExplainResponse | null>(null);
  const [explainBusy, setExplainBusy] = useState(false);
  const [details, setDetails] = useState<Record<number, CarDetail>>({});
  const [drawer, setDrawer] = useState(false);
  const [brandQuery, setBrandQuery] = useState("");
  const [showAllBrands, setShowAllBrands] = useState(false);
  const [openWhy, setOpenWhy] = useState<number | null>(null);
  const [customBudgetText, setCustomBudgetText] = useState("");
  const [surveyOpen, setSurveyOpen] = useState(false);
  const srcRef = useRef<SearchSource>("steps");

  // Redirect legacy ?mode=chat links to the dedicated /chat companion page
  useEffect(() => {
    if (new URLSearchParams(window.location.search).get("mode") === "chat") {
      window.location.replace("/chat");
    }
  }, []);

  const budget = budgetOf(a.budgetKey);
  const customB = !budget && a.customBudget && a.customBudget >= 50000 ? a.customBudget : null;
  const hasBudget = !!budget || !!customB;

  const criteria = useMemo(() => ({
    budget: customB || (budget ? budget.max : null),
    budget_min: budget ? budget.min : null,
    budget_stretch: hasBudget ? a.stretch : 0,
    payment: null,
    monthly_income: null,
    brand_only: [],
    brand_exclude: [],
    brand_preferred: a.brands,
    seats_min: null,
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
    if (!revealed || !hasBudget) return;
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
        setErr("ตอนนี้จัดอันดับไม่ได้ (" + (e as Error).message + ") ลองเปลี่ยนเงื่อนไข หรือรีเฟรชหน้านี้");
        setExplainBusy(false);
      } finally {
        if (alive) setLoading(false);
      }
    }, 200);
    return () => { alive = false; clearTimeout(t); };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [criteria, revealed]);

  // Measured specs for the ranked cars
  useEffect(() => {
    (data?.results || []).filter((r) => !details[r.id]).forEach((r) =>
      getJSON<CarDetail>(`/api/v2/cars/${r.id}`).then((d) => setDetails((m) => ({ ...m, [r.id]: d }))).catch(() => {}),
    );
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [data]);

  const results = data?.results || [];
  const hasResults = revealed && results.length > 0;

  useEffect(() => {
    if (!hasResults) return;
    try { if (window.localStorage.getItem(SURVEY_SEEN_KEY)) return; } catch { /* still prompt */ }
    const t = setTimeout(() => {
      setSurveyOpen(true);
      try { window.localStorage.setItem(SURVEY_SEEN_KEY, new Date().toISOString()); } catch { /* ignore */ }
    }, SURVEY_DELAY_MS);
    return () => clearTimeout(t);
  }, [hasResults]);

  /* ---------------------------------------------------------- helpers */
  const budgetText = (): string =>
    budget
      ? `${budget.label}${a.stretch ? ` (เกินได้ ${Math.round(a.stretch * 100)}%)` : " (ห้ามเกินงบ)"}`
      : customB
        ? `${baht(customB)} บ.${a.stretch ? ` (เกินได้ ${Math.round(a.stretch * 100)}%)` : " (ห้ามเกินงบ)"}`
        : "ยังไม่ระบุงบ";

  const submitAllFive = (skipExtras = false) => {
    if (!hasBudget) return;
    srcRef.current = skipExtras ? "quick" : "steps";
    setRevealed(true);
    window.scrollTo({ top: 0, behavior: "smooth" });
  };

  const restart = () => {
    clearLastCriteria();
    setA(EMPTY);
    setZones(DEFAULT_ZONES);
    setRevealed(false);
    setData(null);
    setExplainData(null);
    setErr(null);
    setCustomBudgetText("");
    setDrawer(false);
    cmp.clear();
  };

  const clickResult = (r: Result, action: ResultClickAction) =>
    logResultClick({ car_id: r.id, rank: r.rank, action, source: srcRef.current, car_name: r.name, search_id: data?.search_id });

  const selectFinalCar = (r: Result) => {
    clickResult(r, "select");
    router.push(`/car/${r.id}?selected=1#prep`);
  };

  const toggleCompareCar = (r: Result) => {
    if (!cmp.has(r.id) && cmp.full) return;
    cmp.toggle(r.id);
    if (!cmp.has(r.id)) clickResult(r, "compare");
  };

  const toggle = (k: keyof Pick<Answers, "uses" | "fuels" | "bodies" | "brands">, v: string) =>
    setA((x) => ({ ...x, [k]: x[k].includes(v) ? x[k].filter((y) => y !== v) : [...x[k], v] }));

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
      <button type="button" className={`chip ${a.fuels.length === 0 ? "on" : ""}`} onClick={() => setA((x) => ({ ...x, fuels: [] }))}>อะไรก็ได้</button>
    </div>
  );

  const BodyChips = () => (
    <div className="chips">
      {BODY_CHOICES.map((b) => (
        <button key={b.key} type="button" className={`chip ${a.bodies.includes(b.key) ? "on" : ""}`} onClick={() => toggle("bodies", b.key)}>
          {b.label}
        </button>
      ))}
      <button type="button" className={`chip ${a.bodies.length === 0 ? "on" : ""}`} onClick={() => setA((x) => ({ ...x, bodies: [] }))}>ทรงไหนก็ได้</button>
    </div>
  );

  const BrandChips = () => (
    <>
      <div className="chips">
        {brandList.map((b) => (
          <button key={b} type="button" className={`chip ${a.brands.includes(b) ? "on" : ""}`} onClick={() => toggle("brands", b)}>{b}</button>
        ))}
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
              <button
                key={z}
                type="button"
                title={label}
                className={zones[c.key] === z ? "on" : ""}
                style={zones[c.key] === z ? { background: CRIT_COLOR[c.key], borderColor: CRIT_COLOR[c.key] } : undefined}
                onClick={() => setZones({ ...zones, [c.key]: z })}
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
  const pickedCompareCars = cmp.ids
    .map((id) => results.find((r) => r.id === id) || cars?.find((c) => c.id === id))
    .filter(Boolean) as { id: number; name: string }[];

  return (
    <div className="adv">
      <FlowStepper
        active={revealed ? 2 : 1}
        onStepClick={(s) => { if (s === 1) setRevealed(false); }}
      />

      {!revealed ? (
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
              <span>โจทย์ของคุณ (ข้อ 1 งบต้องเลือก ข้ออื่นข้ามได้)</span>
              <span className="dots">
                {[1, 2, 3, 4, 5].map((n) => (
                  <i
                    key={n}
                    className={
                      (n === 1 && hasBudget) ||
                      (n === 2 && a.uses.length > 0) ||
                      (n === 3 && (a.bodies.length > 0 || a.brands.length > 0)) ||
                      (n === 4 && a.fuels.length > 0) ||
                      n === 5
                        ? "done"
                        : ""
                    }
                  />
                ))}
              </span>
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
                {hasBudget ? "พร้อมจัดอันดับแล้ว · กดดูผลลัพธ์ได้เลย" : "กรุณาระบุงบในข้อ 1 ก่อนกดดูอันดับรถ"}
              </span>
              <div className="qacts-r">
                <button type="button" className="skip" disabled={!hasBudget} onClick={() => submitAllFive(true)}>ข้ามข้ออื่นไปดูรถ ⏭</button>
                <button type="button" className="go" disabled={!hasBudget} onClick={() => submitAllFive(false)}>
                  🎯 จัดอันดับรถให้เลย →
                </button>
              </div>
            </div>
          </div>
        </section>
      ) : (
        <section className="stage-2">
          {/* Criteria Summary & Controls */}
          <div className="res-bar">
            <div className="res-sum">
              <strong>ขั้นตอนที่ 2 · รถที่ผ่านเกณฑ์และการจัดอันดับ (AI)</strong>
              <div className="res-pills">
                <span className="rpill hi">💰 {budgetText()}</span>
                {a.uses.length > 0 && <span className="rpill">🧳 ใช้งาน {a.uses.length} ข้อ</span>}
                {a.fuels.length > 0 && <span className="rpill">🔌 {a.fuels.map((f) => FUEL_CHOICES.find((x) => x.key === f)?.label).join("/")}</span>}
                {a.bodies.length > 0 && <span className="rpill">🚗 {a.bodies.map((b) => BODY_CHOICES.find((x) => x.key === b)?.label).join("/")}</span>}
                {a.brands.length > 0 && <span className="rpill">🏷️ {a.brands.join(", ")}</span>}
              </div>
            </div>
            <div className="res-acts">
              <button type="button" className="sbtn" onClick={() => setRevealed(false)}>← กลับแก้ 5 ข้อ</button>
              <button type="button" className="sbtn pri" onClick={() => setDrawer(true)}>🎛️ ปรับเงื่อนไขสด</button>
              <button type="button" className="sbtn ghost" onClick={restart}>↺ เริ่มใหม่</button>
            </div>
          </div>

          {err && <div className="alert">{err}</div>}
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
                      {explainData?.engine && ` · ${explainData.engine.startsWith("llm") ? "AI + GraphRAG" : "สรุปจากสูตรคะแนน"}`}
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
                  <p className="aie-loading">น้องรูมกำลังอ่านสเปกและหลักฐาน GraphRAG สำหรับ Top 3…</p>
                ) : explainData ? (
                  <>
                    <div className="aie-text">{explainData.text}</div>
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
                        <summary>แหล่งข้อมูลอ้างอิง GraphRAG ({explainData.sources.length})</summary>
                        <ol>
                          {explainData.sources.map((s) => (
                            <li key={s.id}>
                              <b>[{s.id}]</b> <span className="gk">{SOURCE_KIND_TH[s.source_kind] || s.source_kind}</span> {s.text}
                              {s.estimated ? " (ค่าประมาณ)" : ""}
                              {s.url && <> · <a href={s.url} target="_blank" rel="noopener noreferrer">เปิดลิงก์ ↗</a></>}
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

              {results.length === 0 ? (
                <div className="alert">ยังไม่มีรถที่ผ่านเงื่อนไข ลองขยายงบหรือปรับเงื่อนไขที่ปุ่ม “ปรับเงื่อนไขสด” ด้านบน</div>
              ) : (
                <div className="rank-list" aria-label="ผลการจัดอันดับรถ">
                  <div className="rl-top">
                    <span>เลือกเทียบได้สูงสุด {COMPARE_MAX} คัน แล้วกด <b>“เทียบด้วย AI”</b> ด้านล่าง หรือกด <b>“✅ เลือกคันนี้”</b> ไปดูคู่มือโชว์รูมทันที</span>
                    <button type="button" className="survey-pill" onClick={() => setSurveyOpen(true)}>📝 ประเมินระบบ (SUS 2 นาที)</button>
                  </div>

                  {results.map((r) => {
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
                    const inCompare = cmp.has(r.id);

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

                            {(r.price_score != null || r.fit_score != null) && (
                              <div className="split">
                                {r.price_score != null && <span>💰 ด้านราคา <b>{Math.round(r.price_score)}</b>/100</span>}
                                {r.fit_score != null && <span>🧩 การใช้งานและสเปก <b>{Math.round(r.fit_score)}</b>/100</span>}
                                {r.over_budget && <span className="over-tag">{r.over_budget.label}</span>}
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

                            <div className="rc-foot">
                              <div className="rc-actions">
                                <button
                                  type="button"
                                  className={`act-btn ${inCompare ? "cmp-on" : "cmp"}`}
                                  disabled={!inCompare && cmp.full}
                                  onClick={() => toggleCompareCar(r)}
                                >
                                  {inCompare ? "✓ เลือกเทียบแล้ว" : "⚖️ เลือกเทียบ"}
                                </button>
                                <button
                                  type="button"
                                  className="act-btn pick"
                                  onClick={() => selectFinalCar(r)}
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
                                        <td>{weights[c.key]}%</td>
                                        <td><b>{p ? `${p.got}/${p.max}` : `+${r.contribution[c.key] ?? 0}`}</b></td>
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
            </>
          )}
        </section>
      )}

      {/* Sticky Bottom Compare Bar */}
      {revealed && cmp.ids.length > 0 && (
        <div className="cmp-tray" role="region" aria-label="รถที่เลือกไว้เทียบ">
          <div className="ct-in">
            <div className="ct-cars">
              <b>⚖️ เทียบ ({cmp.ids.length}/{COMPARE_MAX})</b>
              {pickedCompareCars.map((c) => (
                <span key={c.id} className="ct-pill">
                  {c.name}
                  <button type="button" aria-label={`เอา ${c.name} ออก`} onClick={() => cmp.remove(c.id)}>×</button>
                </span>
              ))}
              {cmp.ids.length < 2 && <span className="ct-hint">เลือกอีกอย่างน้อย 1 คันเพื่อเทียบด้วย AI</span>}
            </div>
            <div className="ct-acts">
              <button type="button" className="ct-clear" onClick={() => cmp.clear()}>ล้าง</button>
              <button
                type="button"
                className="go"
                disabled={cmp.ids.length < 2}
                onClick={() => router.push(`/compare?ids=${cmp.ids.join(",")}`)}
              >
                ⚖️ เทียบด้วย AI ({cmp.ids.length} คัน) →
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
            <details open={a.brands.length > 0}><summary>🏷️ แบรนด์ {a.brands.length ? `· ${a.brands.join(", ")}` : "· ไม่ยึดติด"}</summary>{BrandChips()}</details>
            <details><summary>⚖️ น้ำหนักความสำคัญ</summary>{WeightPicker()}</details>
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
              <div><b>รูมขอเวลา 2 นาทีนะครับ</b><span>ช่วยประเมินความง่ายในการใช้งาน KUI CAR (ไม่เก็บชื่อ)</span></div>
              <button type="button" className="sv-x" aria-label="ปิด" onClick={() => setSurveyOpen(false)}>✕</button>
            </div>
            <iframe className="sv-frame" src={`${SURVEY_URL}?embedded=true`} title="แบบสอบถาม KUI CAR">กำลังโหลด…</iframe>
            <div className="sv-foot">
              <Link href="/feedback">ทำแบบประเมิน SUS ในแอป ↗</Link>
              <button type="button" onClick={() => setSurveyOpen(false)}>ไว้ทีหลัง</button>
            </div>
          </div>
        </div>
      )}

      <style jsx global>{`
        .adv {
          --acc: #5A00D6; --acc2: #8B3DFF; --wash: #F3ECFF; --line: #E6E8EF;
          --ink: #0B1B3B; --mut: #64748B; --ok: #0F9D74; --mid: #D8930F; --no: #D9467A;
          background: linear-gradient(180deg, #F7F3FF 0%, #F6F8FB 35%);
          min-height: calc(100vh - 64px);
          padding: 18px 14px 96px;
          color: var(--ink);
        }
        .adv .stage-1, .adv .stage-2 { max-width: 1120px; margin: 0 auto; }
        .adv .s1-hero { max-width: 900px; margin: 0 auto 14px; padding: 6px 4px; }
        .adv .s1-kicker { display: inline-block; font-size: 12.5px; font-weight: 700; color: var(--acc); background: var(--wash); padding: 4px 12px; border-radius: 999px; margin-bottom: 8px; }
        .adv .s1-hero h1 { font-size: clamp(24px, 3vw, 32px); margin: 0 0 6px; color: var(--ink); }
        .adv .s1-hero p { margin: 0; font-size: 14.5px; color: var(--mut); }
        .adv .s1-hero a { color: var(--acc); font-weight: 700; text-decoration: none; }

        .adv .qcard.all5 { max-width: 900px; margin: 0 auto; background: #fff; border: 1.5px solid #E2D6FF; border-radius: 22px; padding: 20px; box-shadow: 0 10px 28px rgba(90,0,214,.08); display: grid; gap: 14px; }
        .adv .qsec { padding-top: 14px; border-top: 1px solid #EEF0F4; }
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
        .adv .search { width: 100%; margin-top: 8px; padding: 9px 12px; border: 1.5px solid var(--line); border-radius: 12px; font: inherit; }
        .adv .budget-box { display: flex; align-items: center; gap: 8px; margin-top: 2px; }
        .adv .budget-box .cb-input { margin-top: 0; max-width: 240px; font-weight: 700; font-size: 16px; color: var(--ink); }
        .adv .budget-unit { font-size: 14px; font-weight: 700; color: var(--mut); white-space: nowrap; }
        .adv .budget-slider-wrap { margin-top: 10px; max-width: 480px; }
        .adv .budget-slider { width: 100%; accent-color: var(--acc); cursor: pointer; height: 6px; }
        .adv .budget-scale { display: flex; justify-content: space-between; font-size: 11.5px; color: var(--mut); margin-top: 2px; }
        .adv .weights { display: grid; gap: 8px; max-width: 560px; }
        .adv .wrow { display: flex; justify-content: space-between; align-items: center; gap: 8px; font-size: 14px; }
        .adv .seg { display: inline-flex; gap: 4px; }
        .adv .seg button { width: 34px; height: 32px; border-radius: 9px; border: 1.5px solid var(--line); background: #fff; font: inherit; font-weight: 700; cursor: pointer; }
        .adv .seg button.on { color: #fff; }
        .adv .qacts { display: flex; justify-content: space-between; align-items: center; padding-top: 14px; border-top: 1px solid #EEF0F4; gap: 10px; flex-wrap: wrap; }
        .adv .qacts-r { display: flex; align-items: center; gap: 8px; flex-wrap: wrap; }
        .adv .skip { border: 1.5px solid var(--line); background: #fff; border-radius: 999px; padding: 10px 18px; font: inherit; cursor: pointer; color: var(--mut); font-weight: 600; }
        .adv .skip:disabled { opacity: .45; cursor: default; }
        .adv .go { border: 0; background: linear-gradient(110deg, #5A00D6, #8B3DFF); color: #fff; border-radius: 999px; padding: 10px 22px; font: inherit; font-weight: 700; cursor: pointer; }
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
        .adv .sbtn.pri { border-color: #D9CCFF; background: var(--wash); color: var(--acc); }
        .adv .sbtn.ghost { color: var(--mut); }

        .adv .ai-explain { background: #fff; border: 1.5px solid #D9CCFF; border-radius: 20px; padding: 16px 18px; box-shadow: 0 8px 24px rgba(90,0,214,.08); margin-bottom: 16px; }
        .adv .aie-head { display: flex; align-items: center; gap: 10px; flex-wrap: wrap; margin-bottom: 10px; }
        .adv .aie-av { width: 42px; height: 42px; border-radius: 50%; background: var(--wash); }
        .adv .aie-title { flex: 1; min-width: 220px; display: grid; line-height: 1.3; }
        .adv .aie-title b { font-size: 15.5px; color: var(--ink); }
        .adv .aie-title span { font-size: 12.5px; color: var(--mut); }
        .adv .aie-chat { border: 1.5px solid #D9CCFF; color: var(--acc); background: #fff; border-radius: 999px; padding: 6px 13px; font-size: 13px; font-weight: 700; text-decoration: none; white-space: nowrap; }
        .adv .aie-chat:hover { background: var(--wash); }
        .adv .aie-loading { margin: 0; font-size: 14px; color: var(--acc); font-weight: 600; }
        .adv .aie-text { font-size: 14.5px; line-height: 1.65; white-space: pre-wrap; color: var(--ink); }

        .adv .gsrc { margin-top: 8px; font-size: 12.5px; color: var(--mut); }
        .adv .gsrc summary { cursor: pointer; font-weight: 700; color: var(--acc); }
        .adv .gsrc ol, .adv .gsrc ul { margin: 6px 0 0; padding-left: 18px; display: grid; gap: 4px; }
        .adv .gsrc a { color: var(--acc); }
        .adv .gk { display: inline-block; padding: 0 6px; border-radius: 6px; background: var(--wash); font-size: 11.5px; }

        .adv .rl-top { display: flex; justify-content: space-between; align-items: center; gap: 10px; flex-wrap: wrap; margin-bottom: 10px; font-size: 13.5px; color: var(--mut); }
        .adv .survey-pill { border: 1.5px solid var(--line); background: #fff; color: var(--ink); border-radius: 999px; padding: 5px 12px; font: inherit; font-size: 12.5px; font-weight: 700; cursor: pointer; }
        .adv .rank-list { display: grid; gap: 14px; }
        .adv .rcard { background: #fff; border: 1.5px solid var(--line); border-radius: 20px; overflow: hidden; box-shadow: 0 6px 18px rgba(11,27,59,.05); }
        .adv .rcard.top3 { border-color: #D9CCFF; }
        .adv .rc-grid { display: grid; grid-template-columns: 320px 1fr; }
        @media (max-width: 860px) { .adv .rc-grid { grid-template-columns: 1fr; } }
        .adv .rc-photo { position: relative; display: block; background: linear-gradient(180deg, #EEF0F6, #F8FAFC); min-height: 220px; }
        .adv .rc-photo .mimg { width: 100%; height: 100%; object-fit: contain; padding: 8px; }
        .adv .mrank { position: absolute; left: 12px; top: 12px; background: var(--ink); color: #fff; border-radius: 999px; padding: 4px 11px; font-weight: 800; font-size: 13px; }
        .adv .mrank.gold { background: linear-gradient(110deg, #5A00D6, #8B3DFF); }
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
        .adv .ts span { display: inline-grid; place-items: center; width: 22px; height: 22px; border-radius: 50%; font-weight: 800; font-size: 12px; background: #EEF0F4; color: var(--mut); }
        .adv .track tr.ok .ts span { background: #DDF5EC; color: var(--ok); }
        .adv .track tr.mid .ts span { background: #FCEFD6; color: var(--mid); }
        .adv .track tr.no .ts span { background: #FCE3EC; color: var(--no); }
        .adv .track tr.na td { color: var(--mut); }

        .adv .specs { display: grid; grid-template-columns: repeat(auto-fill, minmax(128px, 1fr)); gap: 6px; }
        .adv .spec { background: #F7F8FB; border-radius: 12px; padding: 8px 10px; display: grid; gap: 1px; }
        .adv .spec small { font-size: 11.5px; color: var(--mut); } .adv .spec sup { color: var(--mid); }
        .adv .spec b { font-size: 14px; } .adv .spec span { font-size: 11.5px; color: var(--mut); }
        .adv .spec.loading { color: var(--mut); font-size: 13px; place-items: center; }

        .adv .cons { margin-top: 10px; font-size: 13px; background: #FFF8EB; border-radius: 12px; padding: 8px 10px; color: #7A5200; }
        .adv .rc-foot { display: flex; justify-content: space-between; align-items: center; gap: 10px; flex-wrap: wrap; margin-top: 12px; padding-top: 12px; border-top: 1px solid #F0F1F5; }
        .adv .rc-actions { display: flex; gap: 8px; flex-wrap: wrap; }
        .adv .act-btn { border-radius: 999px; padding: 8px 15px; font: inherit; font-size: 13.5px; font-weight: 700; cursor: pointer; }
        .adv .act-btn.cmp { border: 1.5px solid #D9CCFF; background: #fff; color: var(--acc); }
        .adv .act-btn.cmp-on { border: 1.5px solid var(--ink); background: var(--ink); color: #fff; }
        .adv .act-btn.pick { border: 0; background: linear-gradient(110deg, #0F9D74, #059669); color: #fff; }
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
        .adv .cmp-tray { position: fixed; left: 0; right: 0; bottom: 0; z-index: 900; background: rgba(11,27,59,.96); color: #fff; border-top: 1px solid rgba(255,255,255,.15); padding: 10px 16px; backdrop-filter: blur(8px); }
        .adv .ct-in { max-width: 1120px; margin: 0 auto; display: flex; justify-content: space-between; align-items: center; gap: 10px; flex-wrap: wrap; }
        .adv .ct-cars { display: flex; align-items: center; gap: 8px; flex-wrap: wrap; font-size: 13.5px; }
        .adv .ct-pill { display: inline-flex; align-items: center; gap: 6px; background: rgba(255,255,255,.14); border-radius: 999px; padding: 4px 10px; font-weight: 600; }
        .adv .ct-pill button { border: 0; background: none; color: #fff; font-size: 15px; cursor: pointer; padding: 0 2px; }
        .adv .ct-hint { font-size: 12.5px; opacity: .82; }
        .adv .ct-acts { display: flex; align-items: center; gap: 8px; }
        .adv .ct-clear { border: 1px solid rgba(255,255,255,.3); background: transparent; color: #fff; border-radius: 999px; padding: 8px 14px; font: inherit; font-size: 13px; cursor: pointer; }

        /* Drawer */
        .adv .side { display: none; position: fixed; inset: 0; z-index: 2000; background: rgba(11,27,59,.45); justify-content: flex-end; }
        .adv .side.open { display: flex; }
        .adv .side-in { width: min(410px, 100%); height: 100%; max-height: 100vh; border-radius: 22px 0 0 22px; overflow: auto; background: #fff; border-left: 1px solid var(--line); padding: 16px; position: relative; box-shadow: -12px 0 36px rgba(11,27,59,.24); }
        .adv .close { display: block; position: absolute; right: 12px; top: 10px; border: 0; background: none; font-size: 18px; cursor: pointer; }
        .adv .profile { display: grid; gap: 6px; }
        .adv .ph { display: grid; margin-bottom: 4px; } .adv .ph b { font-size: 16px; }
        .adv details { border-top: 1px solid #F0F1F5; padding: 8px 0 4px; }
        .adv summary { cursor: pointer; font-weight: 700; font-size: 14px; margin-bottom: 6px; }
        .adv .profile .chip { font-size: 13px; padding: 5px 10px; }

        /* Survey Modal */
        .adv .sv-back { position: fixed; inset: 0; z-index: 1000; background: rgba(15, 18, 30, .55); display: flex; align-items: center; justify-content: center; padding: 16px; }
        .adv .sv-box { background: #fff; border-radius: 20px; width: min(680px, 100%); height: min(86vh, 900px); display: flex; flex-direction: column; overflow: hidden; }
        .adv .sv-head { display: flex; gap: 12px; align-items: center; padding: 14px 16px; background: var(--wash); }
        .adv .sv-head img { border-radius: 50%; } .adv .sv-head div { flex: 1; display: grid; } .adv .sv-head span { font-size: 13px; color: var(--mut); }
        .adv .sv-x { border: 0; background: transparent; font-size: 18px; cursor: pointer; }
        .adv .sv-frame { flex: 1; width: 100%; border: 0; }
        .adv .sv-foot { display: flex; justify-content: space-between; align-items: center; padding: 10px 16px; border-top: 1px solid var(--line); font-size: 14px; }
        .adv .sv-foot button { border: 1px solid var(--line); background: transparent; border-radius: 999px; padding: 8px 16px; cursor: pointer; }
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
