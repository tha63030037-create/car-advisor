"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import React, { useEffect, useMemo, useRef, useState } from "react";
import { CarPhoto, crashLabel, Stars, useCatalogue } from "../components/Site";
import { FlowStepper } from "../components/FlowStepper";
import {
  ADAS_TH, baht, BODY_TH, CarDetail, COMPARE_MAX, CompareExplainResponse, FUEL_TH,
  getJSON, loadLastCriteria, logResultClick, postJSON, SOURCE_KIND_TH, useCompare,
} from "../lib/api";
import { Answers, answersFromCriteria, matchRows, STATUS_ICON, STATUS_TH } from "../lib/trackback";

type Row = {
  label: string;
  get: (c: CarDetail) => number | string | null | undefined | React.ReactNode;
  best?: "min" | "max";
  value?: (c: CarDetail) => number | null | undefined;
  bar?: boolean;
  differenceKey?: (c: CarDetail) => string;
  est?: string;
};

type GroupDef = {
  id: string;
  icon: string;
  group: string;
  rows: Row[];
};

const estMonthly = (price: number) => Math.round((price * 0.75 * 1.15) / 60);

const ROWS: GroupDef[] = [
  {
    id: "grp-price",
    icon: "💰",
    group: "ราคา ค่างวด และขุมพลัง",
    rows: [
      { label: "ราคาเริ่มต้น", get: (c) => `${baht(c.price)} บาท`, best: "min", value: (c) => c.price, bar: true },
      {
        label: "ผ่อนประมาณ (ดาวน์ 25% · 5 ปี)",
        get: (c) => `~${baht(estMonthly(c.price))} บ./เดือน`,
        best: "min",
        value: (c) => estMonthly(c.price),
        bar: true,
      },
      { label: "ขุมพลัง", get: (c) => FUEL_TH[c.fuelType] || c.fuelType },
      { label: "ประเภทตัวถัง", get: (c) => BODY_TH[c.bodyType] || c.bodyType },
      { label: "จำนวนที่นั่ง", get: (c) => `${c.seats} ที่นั่ง`, best: "max", value: (c) => c.seats },
    ],
  },
  {
    id: "grp-cost",
    icon: "⚡",
    group: "ค่าใช้จ่ายและการรับประกัน",
    rows: [
      {
        label: "ค่าพลังงาน + บำรุงรักษาต่อปี",
        get: (c) => (c.annual_cost ? `~${baht(c.annual_cost.total)} บ./ปี` : null),
        best: "min",
        value: (c) => c.annual_cost?.total,
        bar: true,
      },
      {
        label: "รวมภาระต่อเดือน (ผ่อน + ใช้รถ)",
        get: (c) => (c.annual_cost ? `~${baht(estMonthly(c.price) + Math.round(c.annual_cost.total / 12))} บ./เดือน` : null),
        best: "min",
        value: (c) => (c.annual_cost ? estMonthly(c.price) + Math.round(c.annual_cost.total / 12) : null),
        bar: true,
      },
      {
        label: "ค่าบำรุงรักษา 5 ปี",
        get: (c) => (c.maintenance_5y_thb ? `${baht(c.maintenance_5y_thb)} บาท` : null),
        best: "min",
        value: (c) => c.maintenance_5y_thb,
        bar: true,
        est: "maintenance_5y_thb",
      },
      {
        label: "อัตราสิ้นเปลือง",
        get: (c) => (c.economy ? `${c.economy} ${c.economy_unit === "km/kWh" ? "กม./kWh" : "กม./ลิตร"}` : c.consumption),
        est: "economy",
      },
      { label: "รับประกันตัวรถ", get: (c) => `${c.warrantyYears} ปี`, best: "max", value: (c) => c.warrantyYears },
      {
        label: "ยอดจดทะเบียนแบรนด์ในไทย (ปี 69)",
        get: (c) => (c.aftersales?.registrations ? `${baht(c.aftersales.registrations)} คัน` : null),
        best: "max",
        value: (c) => c.aftersales?.registrations,
        bar: true,
      },
    ],
  },
  {
    id: "grp-specs",
    icon: "🏎️",
    group: "สมรรถนะและขนาดตัวรถ",
    rows: [
      { label: "พละกำลังสูงสุด", get: (c) => `${c.horsepower} แรงม้า`, best: "max", value: (c) => c.horsepower, bar: true },
      { label: "ความยาวตัวรถ", get: (c) => (c.length_mm ? `${baht(c.length_mm)} มม.` : null), value: (c) => c.length_mm, bar: true, est: "length_mm" },
      {
        label: "ความจุท้ายรถ",
        get: (c) => (c.has_cargo_bed ? "กระบะท้าย" : c.cargo_l ? `${c.cargo_l} ลิตร` : null),
        best: "max",
        value: (c) => (c.has_cargo_bed ? null : c.cargo_l),
        bar: true,
        est: "cargo_l",
      },
      {
        label: "ความสูงใต้ท้องรถ",
        get: (c) => (c.ground_clearance_mm ? `${c.ground_clearance_mm} มม.` : null),
        best: "max",
        value: (c) => c.ground_clearance_mm,
        bar: true,
        est: "ground_clearance_mm",
      },
      { label: "ระบบขับเคลื่อน", get: (c) => c.drivetrain, est: "drivetrain" },
    ],
  },
  {
    id: "grp-safety",
    icon: "🛡️",
    group: "ความปลอดภัยและระบบช่วยขับ (ADAS)",
    rows: [
      {
        label: "ผลทดสอบชน NCAP / IIHS",
        get: (c) => {
          const list = c.crash_tests && c.crash_tests.length > 0 ? c.crash_tests : c.crash_test ? [c.crash_test] : [];
          if (list.length === 0) return <Stars n={null} />;
          return (
            <div className="ncap-cell">
              {list.map((t, idx) => (
                <div key={`${t.program}-${t.year ?? idx}`} className="ncap-entry">
                  {t.stars !== null && t.stars !== undefined ? (
                    <Stars n={t.stars} program={t.program} />
                  ) : t.rating ? (
                    <span className="award-pill">🏆 {t.rating}</span>
                  ) : null}
                  <span className="muted small">{crashLabel(t)}</span>
                </div>
              ))}
            </div>
          );
        },
        differenceKey: (c) => {
          const list = c.crash_tests && c.crash_tests.length > 0 ? c.crash_tests : c.crash_test ? [c.crash_test] : [];
          return list.map((t) => `${t.program}:${t.stars ?? t.rating ?? ""}:${t.year ?? ""}`).join("|");
        },
      },
      { label: "ถุงลมนิรภัย", get: (c) => `${c.airbags} ใบ`, best: "max", value: (c) => c.airbags },
      ...Object.entries(ADAS_TH).map(([k, label]): Row => ({
        label,
        get: (c) => {
          const v = c.adas?.[k];
          if (v === true) return <span className="adas-yes">✓ มี</span>;
          if (v === false) return <span className="adas-no">– ไม่มี</span>;
          return null;
        },
        differenceKey: (c) => String(c.adas?.[k] ?? "unknown"),
        est: "adas",
      })),
    ],
  },
];

type AngleKey = "front34" | "side" | "rear";
const ANGLE_ITEMS: { key: AngleKey; label: string }[] = [
  { key: "front34", label: "มุมหน้า 3/4" },
  { key: "side", label: "มุมด้านข้าง" },
  { key: "rear", label: "มุมด้านท้าย" },
];

const PRESET_PAIRS: { title: string; tag: string; subtitle: string; ids: number[] }[] = [
  { title: "EV ยอดฮิตงบ 5–8 แสน", tag: "⚡ EV ไฟฟ้า", subtitle: "BYD Dolphin · BYD Atto 3 · GAC Aion Y", ids: [82, 83, 96] },
  { title: "SUV ไฮบริดยอดนิยม", tag: "🔋 ไฮบริด", subtitle: "Corolla Cross · HR-V e:HEV · Haval Jolion", ids: [6, 29, 89] },
  { title: "อีโคคาร์คันแรก 5–6 แสน", tag: "🚗 ประหยัดคุ้ม", subtitle: "Yaris Ativ · Honda City · Nissan Almera", ids: [1, 22, 46] },
  { title: "PPV 7 ที่นั่งสายลุย", tag: "🏔️ 7 ที่นั่ง", subtitle: "Toyota Fortuner · Isuzu MU-X · Pajero", ids: [12, 55, 193] },
];

export default function Compare() {
  const router = useRouter();
  const cmp = useCompare();
  const { cars: catalogue, err: catalogueError } = useCatalogue();
  const [ids, setIds] = useState<number[] | null>(null);
  const [cars, setCars] = useState<Record<number, CarDetail>>({});
  const [pickerOpen, setPickerOpen] = useState(false);
  const [query, setQuery] = useState("");
  const [angle, setAngle] = useState<AngleKey>("front34");
  const [differencesOnly, setDifferencesOnly] = useState(false);
  const [copied, setCopied] = useState(false);
  const [failed, setFailed] = useState<Record<number, boolean>>({});
  // cars the API no longer has (discontinued, e.g. an old shared link or a saved compare list)
  const [gone, setGone] = useState<number[]>([]);
  const [showMini, setShowMini] = useState(false);
  // the buyer's own answers from /advisor (track back: every car is checked against them)
  const [answers, setAnswers] = useState<Answers | null>(null);
  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  const [savedCrit, setSavedCrit] = useState<any | null>(null);
  const [aiCompare, setAiCompare] = useState<CompareExplainResponse | null>(null);
  const [aiCompareBusy, setAiCompareBusy] = useState(false);
  useEffect(() => {
    const lc = loadLastCriteria();
    setSavedCrit(lc);
    setAnswers(answersFromCriteria(lc));
  }, []);
  const stageRef = useRef<HTMLDivElement | null>(null);
  const searchInputRef = useRef<HTMLInputElement | null>(null);

  // ?ids= wins on first load (shareable link); afterwards the shared compare list drives the page
  const [ready, setReady] = useState(false);
  useEffect(() => {
    const q = new URLSearchParams(window.location.search).get("ids");
    if (q) cmp.setAll(q.split(",").map(Number).filter((n) => n > 0));
    setReady(true);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);
  useEffect(() => { if (ready) setIds(cmp.ids); }, [ready, cmp.ids]);

  useEffect(() => {
    (ids || []).filter((id) => !cars[id]).forEach((id) =>
      getJSON<CarDetail>(`/api/v2/cars/${id}`)
        .then((c) => {
          setCars((m) => ({ ...m, [id]: c }));
          setFailed((m) => ({ ...m, [id]: false }));
        })
        .catch((e: Error) => {
          if (e.message === "HTTP 404") setGone((g) => (g.includes(id) ? g : [...g, id]));
          else setFailed((m) => ({ ...m, [id]: true }));
        }));
    if (ids) window.history.replaceState(null, "", ids.length ? `/compare?ids=${ids.join(",")}` : "/compare");
  }, [ids]); // eslint-disable-line react-hooks/exhaustive-deps

  // Drop discontinued cars from the shared compare list instead of showing a load error
  useEffect(() => {
    if (gone.length && cmp.ids.some((id) => gone.includes(id))) cmp.setAll(cmp.ids.filter((id) => !gone.includes(id)));
  }, [gone, cmp.ids]); // eslint-disable-line react-hooks/exhaustive-deps

  // Show compact sticky mini-header once the big 3-slot showroom stage scrolls out of view
  useEffect(() => {
    const el = stageRef.current;
    if (!el || typeof IntersectionObserver === "undefined") return;
    const io = new IntersectionObserver(([e]) => setShowMini(!e.isIntersecting), { threshold: 0.08, rootMargin: "-72px 0px 0px 0px" });
    io.observe(el);
    return () => io.disconnect();
  }, [ids?.length]);

  useEffect(() => {
    if (pickerOpen) setTimeout(() => searchInputRef.current?.focus(), 40);
  }, [pickerOpen]);

  useEffect(() => {
    if (!pickerOpen) return;
    const onKey = (e: KeyboardEvent) => { if (e.key === "Escape") setPickerOpen(false); };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [pickerOpen]);

  const list = (ids || []).map((id) => cars[id]).filter(Boolean);
  const listIdsKey = list.map((c) => c.id).join(",");
  const hasStudioAngles = list.some((c) => Boolean(c.photo.angles));
  const emptySlots = Math.max(0, COMPARE_MAX - (ids || []).length);

  // Call Step A /api/compare/explain automatically once 2+ active cars are loaded
  useEffect(() => {
    if (list.length < 2) {
      setAiCompare(null);
      setAiCompareBusy(false);
      return;
    }
    let alive = true;
    setAiCompareBusy(true);
    let critForApi: Record<string, unknown> | null = null;
    if (savedCrit && typeof savedCrit.budget === "number" && savedCrit.budget > 0) {
      const { _ui: _ignored, ...rest } = savedCrit;
      void _ignored;
      critForApi = rest;
    }
    postJSON<CompareExplainResponse>("/api/compare/explain", {
      car_ids: list.map((c) => c.id),
      criteria: critForApi,
    })
      .then((res) => { if (alive) setAiCompare(res); })
      .catch(() => { if (alive) setAiCompare(null); })
      .finally(() => { if (alive) setAiCompareBusy(false); });
    return () => { alive = false; };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [listIdsKey, savedCrit]);

  const selectFinalCar = (c: CarDetail, idx: number) => {
    logResultClick({ car_id: c.id, rank: idx + 1, action: "select", source: "compare", car_name: c.name });
    router.push(`/car/${c.id}?selected=1#prep`);
  };

  const options = useMemo(() => {
    const term = query.trim().toLowerCase();
    const terms = term ? term.split(/\s+/) : [];
    return (catalogue || []).filter((c) =>
      !(ids || []).includes(c.id) &&
      (terms.length === 0 || terms.every((t) => `${c.brand} ${c.name} ${BODY_TH[c.bodyType] || ""} ${FUEL_TH[c.fuelType] || ""}`.toLowerCase().includes(t))));
  }, [catalogue, ids, query]);

  const diffRowCount = useMemo(() => {
    if (list.length < 2) return 0;
    return ROWS.reduce((sum, g) => sum + g.rows.filter((row) =>
      new Set(list.map((car) => row.differenceKey ? row.differenceKey(car) : row.get(car) ?? null)).size > 1,
    ).length, 0);
  }, [list]);

  const visibleGroups = differencesOnly && list.length > 1
    ? ROWS.map((group) => ({
      ...group,
      rows: group.rows.filter((row) => new Set(list.map((car) => row.differenceKey ? row.differenceKey(car) : row.get(car) ?? null)).size > 1),
    })).filter((group) => group.rows.length > 0)
    : ROWS;

  const bestIdx = (r: Row) => {
    if (!r.best || !r.value || list.length < 2) return new Set<number>();
    // Never award a "best" badge across different NCAP standards or when some cars are untested
    if (r.label === "ผลทดสอบชน NCAP") {
      const progs = new Set(list.map((c) => c.crash_test?.program).filter(Boolean));
      if (progs.size !== 1 || list.some((c) => c.crash_stars == null)) return new Set<number>();
    }
    const vals = list.map((c) => r.value!(c));
    const known = vals.filter((v): v is number => typeof v === "number");
    if (known.length < 2 || new Set(known).size === 1) return new Set<number>();
    const target = r.best === "min" ? Math.min(...known) : Math.max(...known);
    return new Set(vals.map((v, i) => (v === target ? i : -1)).filter((i) => i >= 0));
  };

  // Executive Quick Verdict highlights (Nong Room compares the selected cars instantly)
  const highlights = useMemo(() => {
    if (list.length < 2) return [];
    const out: { icon: string; label: string; winner: string; detail: string }[] = [];
    const byPrice = [...list].sort((a, b) => a.price - b.price);
    if (byPrice[0].price < byPrice[byPrice.length - 1].price) {
      const save = byPrice[byPrice.length - 1].price - byPrice[0].price;
      out.push({
        icon: "💰",
        label: "ราคาคุ้มสุด",
        winner: byPrice[0].name,
        detail: `${baht(byPrice[0].price)} บ. (ถูกกว่าสูงสุด ${baht(save)} บ.)`,
      });
    }
    const withCost = list.filter((c) => c.annual_cost?.total);
    if (withCost.length >= 2) {
      const sorted = [...withCost].sort((a, b) => (a.annual_cost!.total) - (b.annual_cost!.total));
      if (sorted[0].annual_cost!.total < sorted[sorted.length - 1].annual_cost!.total) {
        out.push({
          icon: "⚡",
          label: "ค่าใช้จ่ายต่อปีต่ำสุด",
          winner: sorted[0].name,
          detail: `~${baht(sorted[0].annual_cost!.total)} บ./ปี`,
        });
      }
    }
    const byHp = [...list].sort((a, b) => b.horsepower - a.horsepower);
    if (byHp[0].horsepower > byHp[byHp.length - 1].horsepower) {
      out.push({
        icon: "🏎️",
        label: "พละกำลังแรงสุด",
        winner: byHp[0].name,
        detail: `${byHp[0].horsepower} แรงม้า`,
      });
    }
    const tested = list.filter((c) => c.crash_stars != null && c.crash_test?.program);
    const sameNcapProgram = tested.length === list.length && new Set(tested.map((c) => c.crash_test!.program)).size === 1;
    const byStars = [...tested].sort((a, b) => (b.crash_stars || 0) - (a.crash_stars || 0));
    const byWarr = [...list].sort((a, b) => b.warrantyYears - a.warrantyYears);
    if (sameNcapProgram && (byStars[0].crash_stars || 0) > (byStars[byStars.length - 1].crash_stars || 0)) {
      out.push({
        icon: "🛡️",
        label: "ผลทดสอบชนเด่นสุด",
        winner: byStars[0].name,
        detail: `${byStars[0].crash_stars} ดาว (${crashLabel(byStars[0].crash_test)})`,
      });
    } else if (byWarr[0].warrantyYears > byWarr[byWarr.length - 1].warrantyYears) {
      out.push({
        icon: "🛡️",
        label: "รับประกันยาวสุด",
        winner: byWarr[0].name,
        detail: `${byWarr[0].warrantyYears} ปี`,
      });
    } else if (tested.length > 0) {
      out.push({
        icon: "🛡️",
        label: "ผลทดสอบชน (แยกตามมาตรฐาน)",
        winner: tested.map((c) => `${c.name.split(" ").slice(-1)[0]} ${c.crash_stars}★`).join(" · "),
        detail: "ระบุหน่วยงานและปีแยกแต่ละคัน ไม่เทียบดาวข้ามมาตรฐาน NCAP",
      });
    }
    return out;
  }, [list]);

  const shareLink = async () => {
    try {
      await navigator.clipboard.writeText(window.location.href);
      setCopied(true);
      setTimeout(() => setCopied(false), 2000);
    } catch { /* ignore clipboard denied */ }
  };

  const addCar = (id: number) => {
    cmp.toggle(id);
    setQuery("");
    if ((ids || []).length + 1 >= COMPARE_MAX) setPickerOpen(false);
  };

  return (
    <div className="cmp-page">
      {/* -------------------------------------------------- Dark Studio Hero Bar */}
      <section className="cmp-hero">
        <div className="wrap cmp-hero-in">
          <div>
            <p className="cmp-kicker"><span className="cmp-dot" aria-hidden /> เปรียบเทียบรถแบบเจาะลึกสูงสุด {COMPARE_MAX} คัน</p>
            <h1>เทียบรถข้างกัน 3 มุม</h1>
            <p className="cmp-sub">หมุนดูสัดส่วนหน้า–ข้าง–ท้ายพร้อมกัน เทียบราคา ค่างวด ค่าใช้จ่ายต่อปี และระบบความปลอดภัยครบทุกจุด</p>
          </div>
          <div className="cmp-hero-acts">
            {list.length > 0 && (
              <>
                <button type="button" className="hero-btn no-print" onClick={() => window.print()}>
                  🖨️ พิมพ์คู่มือไปโชว์รูม ({list.length} คัน)
                </button>
                <button type="button" className="hero-btn no-print" onClick={shareLink}>
                  {copied ? "✓ คัดลอกลิงก์แล้ว!" : "🔗 แชร์หน้านี้"}
                </button>
                <button type="button" className="hero-btn ghost no-print" onClick={() => cmp.setAll([])}>
                  ล้างทั้งหมด
                </button>
              </>
            )}
            {emptySlots > 0 && (
              <button type="button" className="hero-btn mint" onClick={() => setPickerOpen(true)}>
                + เพิ่มรถเข้าเทียบ ({(ids || []).length}/{COMPARE_MAX})
              </button>
            )}
          </div>
        </div>
      </section>

      {/* -------------------------------------------- Compact Sticky Mini-Header */}
      {showMini && list.length > 0 && (
        <div className="mini-sticky" role="region" aria-label="แถบสรุปรถที่กำลังเทียบ">
          <div className="wrap mini-grid" style={{ ["--n" as string]: list.length }}>
            <div className="mini-corner">
              {hasStudioAngles && (
                <div className="mini-angles" role="group" aria-label="สลับมุมมอง">
                  {ANGLE_ITEMS.map((item) => (
                    <button key={item.key} type="button" className={angle === item.key ? "on" : ""} onClick={() => setAngle(item.key)}>
                      {item.key === "front34" ? "หน้า" : item.key === "side" ? "ข้าง" : "ท้าย"}
                    </button>
                  ))}
                </div>
              )}
            </div>
            {list.map((c) => {
              const anglePhoto = c.photo.angles ? { file: c.photo.angles[angle], credit: c.photo.credit } : c.photo;
              return (
                <div key={c.id} className="mini-car">
                  <CarPhoto photo={anglePhoto} alt="" className="mini-img" />
                  <div className="mini-info">
                    <Link href={`/car/${c.id}`}>{c.name}</Link>
                    <span className="num">{baht(c.price)} บ.</span>
                  </div>
                  <button type="button" className="mini-x" aria-label={`เอา ${c.name} ออก`} onClick={() => cmp.remove(c.id)}>×</button>
                </div>
              );
            })}
          </div>
        </div>
      )}

      <div className="wrap cmp-body">
        <FlowStepper active={3} />
        {catalogueError && <p className="alert">{catalogueError}</p>}
        {gone.length > 0 && (
          <p className="alert">รถ {gone.length} รุ่นที่เคยเลือกไว้เลิกขายในไทยแล้ว จึงนำออกจากรายการเทียบให้อัตโนมัติ</p>
        )}
        {ids?.filter((id) => failed[id] && !cars[id]).map((id) => (
          <div className="alert error-row" key={id}>
            <span>โหลดข้อมูล {catalogue?.find((c) => c.id === id)?.name || `รถรหัส ${id}`} ไม่สำเร็จ</span>
            <button type="button" className="btn btn-s btn-ghost" onClick={() => cmp.remove(id)}>นำรถคันนี้ออก</button>
          </div>
        ))}

        {/* -------------------------------------------- Empty State Battle Cards */}
        {ids !== null && ids.length === 0 && (
          <section className="empty-stage">
            <div className="empty-head">
              <h2>เลือกคู่เทียบยอดฮิตในไทย หรือกดเพิ่มรถเอง</h2>
              <p className="muted">กด 1 ครั้งเพื่อเทียบ 3 รุ่นพร้อมภาพสตูดิโอ 3 มุมและสรุปข้อดี-ข้อต่างทันที</p>
            </div>
            <div className="battle-grid">
              {PRESET_PAIRS.map((p) => (
                <button key={p.title} type="button" className="battle-card" onClick={() => cmp.setAll(p.ids)}>
                  <div className="battle-top">
                    <span className="battle-tag">{p.tag}</span>
                    <span className="battle-go">เทียบเลย →</span>
                  </div>
                  <div className="battle-thumbs">
                    {p.ids.map((cid, idx) => (
                      <React.Fragment key={cid}>
                        {/* eslint-disable-next-line @next/next/no-img-element */}
                        <img src={`/cars/angles/${cid}-angle2.jpg`} alt="" loading="lazy" />
                        {idx < p.ids.length - 1 && <span className="vs-dot" aria-hidden>VS</span>}
                      </React.Fragment>
                    ))}
                  </div>
                  <strong>{p.title}</strong>
                  <span className="battle-sub">{p.subtitle}</span>
                </button>
              ))}
            </div>
            <div className="empty-custom">
              <button type="button" className="btn btn-primary" onClick={() => setPickerOpen(true)}>
                + ค้นหาและเลือกรุ่นรถเองจาก 263 รุ่น
              </button>
            </div>
          </section>
        )}

        {/* ----------------------------------------- 3-Slot Interactive Showroom */}
        {ids !== null && ids.length > 0 && (
          <>
            <div className="stage-shell" ref={stageRef}>
              {hasStudioAngles && (
                <div className="turntable-bar">
                  <span className="tt-lbl">🎥 หมุนดูพร้อมกันทั้ง {list.length} คัน:</span>
                  <div className="tt-pills" role="group" aria-label="สลับมุมมองรถทุกคันพร้อมกัน">
                    {ANGLE_ITEMS.map((item) => (
                      <button
                        key={item.key}
                        type="button"
                        className={angle === item.key ? "on" : ""}
                        aria-pressed={angle === item.key}
                        onClick={() => setAngle(item.key)}
                      >
                        {item.label}
                      </button>
                    ))}
                  </div>
                </div>
              )}

              <div className="slots-grid">
                {list.map((c, idx) => {
                  const anglePhoto = c.photo.angles ? { file: c.photo.angles[angle], credit: c.photo.credit } : c.photo;
                  const isAiWinner = !!(aiCompare?.personalized && aiCompare.winner_id === c.id);
                  return (
                    <article key={c.id} className={`slot-card ${isAiWinner ? "ai-win" : ""}`}>
                      <button type="button" className="slot-rm" aria-label={`เอา ${c.name} ออก`} onClick={() => cmp.remove(c.id)}>✕</button>
                      <Link href={`/car/${c.id}`} className="slot-photo">
                        <CarPhoto photo={anglePhoto} alt={`${c.name} ${ANGLE_ITEMS.find((a) => a.key === angle)?.label || ""}`} />
                        <span className={`slot-fuel ${c.fuelType}`}>
                          {c.fuelType === "ev" ? "⚡ EV" : c.fuelType === "hybrid" ? "🔋 ไฮบริด" : FUEL_TH[c.fuelType] || c.fuelType}
                        </span>
                      </Link>
                      <div className="slot-body">
                        {isAiWinner && <span className="slot-win">🏆 AI แนะนำเหมาะสุด</span>}
                        <Link href={`/car/${c.id}`} className="slot-name">{c.name}</Link>
                        <div className="slot-price-row">
                          <b className="slot-price num">{baht(c.price)} บาท</b>
                          <span className="slot-mo num">ผ่อน ~{baht(estMonthly(c.price))}/ด.</span>
                        </div>
                        <div className="slot-meta">
                          <span>{BODY_TH[c.bodyType] || c.bodyType}</span>
                          <span>·</span>
                          <span>{c.seats} ที่นั่ง</span>
                          <span>·</span>
                          <span>{c.horsepower} แรงม้า</span>
                        </div>
                        <div className="slot-acts">
                          <Link href={`/car/${c.id}`} className="slot-btn">รายละเอียด</Link>
                          {c.official_url && (
                            <a href={c.official_url} target="_blank" rel="noopener noreferrer" className="slot-btn official">เว็บทางการ ↗</a>
                          )}
                        </div>
                        <button type="button" className="slot-select no-print" onClick={() => selectFinalCar(c, idx)}>
                          ✅ เลือกคันนี้ (ไปคู่มือโชว์รูม)
                        </button>
                      </div>
                    </article>
                  );
                })}

                {Array.from({ length: emptySlots }).map((_, i) => (
                  <button key={`empty-${i}`} type="button" className="slot-add" onClick={() => setPickerOpen(true)}>
                    <span className="slot-plus" aria-hidden>+</span>
                    <strong>เพิ่มรถคันที่ {list.length + i + 1}</strong>
                    <span>เลือกจาก 263 รุ่นในไทย</span>
                  </button>
                ))}
              </div>
            </div>

            {/* ------------------------------- Track back: what the buyer told us vs each car */}
            {answers && list.length > 0 && (() => {
              const perCar = list.map((c) => matchRows(answers, c, c));
              return (
                <section className="you-strip" aria-label="เทียบกับสิ่งที่คุณบอกไว้">
                  <div className="you-head">
                    <strong>เทียบกับสิ่งที่คุณบอกน้องรูมไว้</strong>
                    <span>✓ ตรง · ~ ใกล้เคียง · ✗ ไม่ตรง · – ไม่ได้ระบุ (แก้คำตอบได้ที่ <Link href="/advisor">หน้าหาคันที่ใช่</Link>)</span>
                  </div>
                  <div className="you-table" style={{ ["--n" as string]: list.length }}>
                    <div className="yt-row yt-head">
                      <div>คุณบอกว่า</div>
                      {list.map((c, i) => (
                        <div key={c.id}>{c.name}<small>ตรง {perCar[i].filter((x) => x.status === "ok").length}/{perCar[i].filter((x) => x.status !== "na").length} ข้อ</small></div>
                      ))}
                    </div>
                    {perCar[0].map((row, ri) => (
                      <div key={row.key} className="yt-row">
                        <div className="yt-you"><span aria-hidden>{row.icon}</span> <small>{row.dim}</small> {row.you}</div>
                        {perCar.map((rows, ci) => (
                          <div key={list[ci].id} className={`yt-cell ${rows[ri].status}`} title={STATUS_TH[rows[ri].status]}>
                            <b>{STATUS_ICON[rows[ri].status]}</b> {rows[ri].car}
                          </div>
                        ))}
                      </div>
                    ))}
                  </div>
                </section>
              );
            })()}

            {/* -------------------------------------- AI Deep Comparison Box */}
            {list.length >= 2 && (aiCompareBusy || aiCompare) && (
              <section className="ai-cmp-box" aria-label="AI ช่วยเปรียบเทียบและฟันธง">
                <div className="acb-head">
                  {/* eslint-disable-next-line @next/next/no-img-element */}
                  <img src="/mascot/room-avatar.png" alt="น้องรูม" className="vs-av" />
                  <div className="acb-title">
                    <strong>🤖 น้องรูม AI ช่วยเทียบและฟันธง</strong>
                    <span>
                      {aiCompare?.personalized ? "วิเคราะห์อิงโจทย์ 5 ข้อของคุณ" : "วิเคราะห์กลางๆ จากสเปกและค่าใช้จ่ายจริง"}
                      {aiCompare?.engine && ` · ${aiCompare.engine.startsWith("llm") ? "AI + GraphRAG" : "สรุปจากสูตรระบบ"}`}
                    </span>
                  </div>
                  <Link
                    href={`/chat?q=${encodeURIComponent(`ช่วยเทียบ ${list.map((c) => c.name).join(" กับ ")} หน่อย คันไหนคุ้มสุด?`)}`}
                    className="acb-chat no-print"
                  >
                    💬 ถามน้องรูมเพิ่มเรื่องคู่นี้
                  </Link>
                </div>
                {aiCompareBusy && !aiCompare ? (
                  <p className="acb-load">กำลังวิเคราะห์จุดเด่น ข้อแลก และหลักฐาน GraphRAG…</p>
                ) : aiCompare ? (
                  <>
                    {aiCompare.personalized && aiCompare.winner_reason && (
                      <div className="acb-win">🏆 <b>เหมาะกับคุณที่สุด:</b> {aiCompare.winner_reason}</div>
                    )}
                    <div className="acb-text">{aiCompare.text}</div>
                    {aiCompare.graph_paths && aiCompare.graph_paths.length > 0 && (
                      <details className="acb-src">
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
                      <details className="acb-src">
                        <summary>แหล่งข้อมูลอ้างอิง GraphRAG ({aiCompare.sources.length})</summary>
                        <ol>
                          {aiCompare.sources.map((s) => (
                            <li key={s.id}>
                              <b>[{s.id}]</b> <span className="acb-kind">{SOURCE_KIND_TH[s.source_kind] || s.source_kind}</span> {s.text}
                              {s.estimated ? " (ค่าประมาณ)" : ""}
                              {s.url && <> · <a href={s.url} target="_blank" rel="noopener noreferrer">เปิดลิงก์ ↗</a></>}
                            </li>
                          ))}
                        </ol>
                      </details>
                    )}
                  </>
                ) : null}
              </section>
            )}

            {/* -------------------------------------- Nong Room Quick Verdict */}
            {highlights.length > 0 && (
              <section className="verdict-strip" aria-label="สรุปจุดเด่นแต่ละคันโดยน้องรูม">
                <div className="vs-head">
                  {/* eslint-disable-next-line @next/next/no-img-element */}
                  <img src="/mascot/room-avatar.png" alt="น้องรูม" className="vs-av" />
                  <div>
                    <strong>น้องรูมสรุปจุดเด่นให้ใน 3 วินาที</strong>
                    <span>เทียบจากข้อมูลจริงของ {list.length} รุ่นที่เลือก</span>
                  </div>
                </div>
                <div className="vs-cards">
                  {highlights.map((h) => (
                    <div key={h.label} className="vs-card">
                      <span className="vs-k">{h.icon} {h.label}</span>
                      <b>{h.winner}</b>
                      <small className="num">{h.detail}</small>
                    </div>
                  ))}
                </div>
              </section>
            )}

            {/* ------------------------------------- Sticky Category & Filter Bar */}
            {list.length > 0 && (
              <div className="spec-controls">
                <div className="cat-jumps" role="navigation" aria-label="ข้ามไปยังหมวดสเปก">
                  {visibleGroups.map((g) => (
                    <a key={g.id} href={`#${g.id}`} className="cat-pill">
                      <span aria-hidden>{g.icon}</span> {g.group.split("และ")[0]}
                    </a>
                  ))}
                </div>
                {list.length > 1 && (
                  <label className="diff-switch">
                    <input type="checkbox" checked={differencesOnly} onChange={(e) => setDifferencesOnly(e.target.checked)} />
                    <span className="sw-track" aria-hidden><span /></span>
                    <span>เฉพาะจุดที่ต่างกัน <b>({diffRowCount})</b></span>
                  </label>
                )}
              </div>
            )}

            {/* --------------------------------------- Apple-Style Spec Sections */}
            {visibleGroups.length === 0 ? (
              <div className="panel empty-diff">
                <p>ข้อมูลทุกหัวข้อของรถที่เลือกตรงกันทั้งหมด</p>
                <button type="button" className="btn btn-s btn-ghost" onClick={() => setDifferencesOnly(false)}>แสดงทุกหัวข้อ</button>
              </div>
            ) : (
              <div className="spec-groups">
                {visibleGroups.map((g) => (
                  <section key={g.id} id={g.id} className="spec-group">
                    <h2 className="sg-title"><span aria-hidden>{g.icon}</span> {g.group}</h2>
                    <div className="sg-rows">
                      {g.rows.map((r) => {
                        const best = bestIdx(r);
                        const numVals = r.bar && r.value ? list.map((c) => r.value!(c)).filter((v): v is number => typeof v === "number" && v > 0) : [];
                        const maxVal = numVals.length >= 2 ? Math.max(...numVals) : 0;
                        return (
                          <div key={r.label} className="spec-row" style={{ ["--n" as string]: list.length }}>
                            <div className="sr-label">{r.label}</div>
                            <div className="sr-vals">
                              {list.map((c, i) => {
                                const v = r.get(c);
                                const isEst = r.est && (c.estimated || []).includes(r.est);
                                const isBest = best.has(i);
                                const rawNum = r.bar && r.value ? r.value(c) : null;
                                const pct = maxVal > 0 && typeof rawNum === "number" && rawNum > 0
                                  ? Math.max(12, Math.round((rawNum / maxVal) * 100))
                                  : 0;
                                return (
                                  <div key={c.id} className={`sr-cell ${isBest ? "best" : ""}`}>
                                    <span className="sr-car-mob">{c.name}</span>
                                    <div className="sr-val-line">
                                      <span className="sr-val num">
                                        {v === null || v === undefined || v === "" ? <span className="muted">–</span> : v}
                                      </span>
                                      {isBest && <span className="best-pill">เด่นสุด</span>}
                                      {isEst && v !== null && v !== undefined && <span className="est-mark">ประมาณ</span>}
                                    </div>
                                    {pct > 0 && (
                                      <div className="sr-bar" aria-hidden>
                                        <span className={isBest ? "best" : ""} style={{ width: `${pct}%` }} />
                                      </div>
                                    )}
                                  </div>
                                );
                              })}
                            </div>
                          </div>
                        );
                      })}
                    </div>
                  </section>
                ))}
              </div>
            )}

            {/* Multi-car Printable Showroom & Finance Battle Guide */}
            {list.length >= 2 && (
              <section className="cmp-showroom" id="showroom-guide" aria-label="คู่มือไปโชว์รูมและคุยไฟแนนซ์สำหรับรถที่เทียบ">
                <div className="cs-head">
                  <div>
                    <span className="cs-kicker">KUI CAR · MULTI-CAR SHOWROOM SHEET</span>
                    <h2>คู่มือไปโชว์รูม &amp; ไฟแนนซ์สำหรับ {list.length} รุ่นที่เทียบ</h2>
                    <p className="muted small">เปรียบเทียบคำถามสำคัญจากสเปกจริงก่อนเดินเข้าโชว์รูม แยกส่วนคุยกับพนักงานขายและไฟแนนซ์ชัดเจน</p>
                  </div>
                  <button type="button" className="btn btn-primary btn-s no-print" onClick={() => window.print()}>
                    🖨️ พิมพ์ใบเทียบไปโชว์รูม
                  </button>
                </div>
                <div className="cs-grid">
                  <div className="cs-box">
                    <h3>1. เช็กกับพนักงานขายที่โชว์รูม</h3>
                    <ul>
                      <li>
                        <b>รุ่นย่อยและราคาจริง:</b>{" "}
                        {list.map((c) => `${c.name} (${baht(c.price)} บ.)`).join(" · ")} — ขอใบเสนอราคาเป็นลายลักษณ์อักษรแยกของแถมกับส่วนลดเงินสด
                        <em className="cs-src">ที่มา: สเปกทางการผู้ผลิต</em>
                      </li>
                      <li>
                        <b>ลุยน้ำท่วม / ใต้ท้องรถ:</b>{" "}
                        {list.map((c) => `${c.name.split(" ").slice(-2).join(" ")} ${c.ground_clearance_mm ? `${c.ground_clearance_mm} มม.` : "ไม่ระบุ"}`).join(" vs ")} — ถามระดับน้ำสูงสุดที่ลุยได้และเงื่อนไขเคลมประกัน
                        <em className="cs-src">ที่มา: สเปกผู้ผลิต · เช็กโชว์รูม</em>
                      </li>
                      <li>
                        <b>ศูนย์บริการและระยะรออะไหล่:</b>{" "}
                        ยอดจดทะเบียนปี 69 ({list.map((c) => `${c.brand} ${c.aftersales?.registrations ? `${baht(c.aftersales.registrations)} คัน` : "ไม่มีข้อมูล"}`).join(" vs ")}) — ถามระยะรออะไหล่ตัวถังและรถสำรองระหว่างซ่อม
                        <em className="cs-src">ที่มา: กรมการขนส่งทางบก 2569</em>
                      </li>
                      {list.some((c) => c.fuelType === "ev" || c.fuelType === "hybrid") && (
                        <li>
                          <b>การดูแลแบตเตอรี่ 7–8 ปี:</b>{" "}
                          {list.filter((c) => c.fuelType === "ev" || c.fuelType === "hybrid").map((c) => c.name).join(", ")} — เช็กเงื่อนไขเคลม SOH ของแบตเตอรี่ ค่าเปลี่ยนหลังหมดประกัน และการแถม Wallbox
                          <em className="cs-src">ที่มา: มาตรฐานโชว์รูม EV/HEV · Motor Show</em>
                        </li>
                      )}
                    </ul>
                    <div className="cs-links no-print">
                      {list.map((c) => (
                        <Link key={c.id} href={`/car/${c.id}#prep`} className="cs-link">
                          📄 เช็กลิสต์เฉพาะ {c.name} →
                        </Link>
                      ))}
                    </div>
                  </div>
                  <div className="cs-box finance">
                    <h3>2. แยกส่วนคุยกับไฟแนนซ์ (เทียบเงื่อนไขเดียวกันทุกคัน)</h3>
                    <ul>
                      <li>
                        <b>เทียบดอกเบี้ยสุทธิ (Effective Rate):</b> ให้ไฟแนนซ์คำนวณเงินดาวน์ {Math.round(0.25 * 100)}% ผ่อน 5 ปี เหมือนกันทั้ง {list.length} คัน (ค่างวดประมาณ {list.map((c) => `${c.name.split(" ").slice(-1)[0]} ~${baht(estMonthly(c.price))} บ.`).join(" vs ")})
                        <em className="cs-src">ที่มา: สูตรประมาณการ KUI CAR</em>
                      </li>
                      <li>
                        <b>ถามส่วนลดปิดบัญชีก่อนกำหนด &amp; ประกันสินเชื่อ:</b> เช็กว่าหากโปะปิดก่อน 5 ปีได้ลดดอกเบี้ยกี่ % และยืนยันไม่รับประกันสินเชื่อที่ไม่บังคับ
                        <em className="cs-src">ที่มา: คุยกับไฟแนนซ์ (แยกจากเซลส์)</em>
                      </li>
                      <li>
                        <b>รวมค่าใช้จ่ายต่อเดือนจริง:</b> รวมค่างวด + ค่าพลังงานและบำรุงรักษา ({list.map((c) => c.annual_cost ? `${c.name.split(" ").slice(-1)[0]} ~${baht(estMonthly(c.price) + Math.round(c.annual_cost.total / 12))} บ./ด.` : "").filter(Boolean).join(" vs ") || "ดูในตาราง"}) เพื่อเทียบภาระจริงรายเดือน
                        <em className="cs-src">ที่มา: สเปกผู้ผลิต + ค่าไฟ/น้ำมันคงที่</em>
                      </li>
                    </ul>
                  </div>
                </div>
              </section>
            )}

            {/* Quick switch presets at the bottom */}
            <section className="more-presets no-print">
              <p className="muted small">ลองเทียบคู่อื่นยอดนิยม:</p>
              <div className="mp-row">
                {PRESET_PAIRS.map((p) => (
                  <button key={p.title} type="button" className="mp-chip" onClick={() => cmp.setAll(p.ids)}>
                    {p.tag} · {p.title}
                  </button>
                ))}
              </div>
            </section>
          </>
        )}
      </div>

      {/* --------------------------------------------- 1-Click Car Picker Modal */}
      {pickerOpen && (
        <div className="picker-backdrop" role="dialog" aria-modal="true" aria-label="ค้นหาและเพิ่มรถเข้าเทียบ" onClick={(e) => { if (e.target === e.currentTarget) setPickerOpen(false); }}>
          <div className="picker-modal">
            <div className="pm-head">
              <div>
                <h3>เพิ่มรถเข้าตารางเทียบ</h3>
                <p className="muted small">เลือกได้อีก {emptySlots} คัน · แตะ 1 ครั้งเพิ่มทันที</p>
              </div>
              <button type="button" className="pm-close" aria-label="ปิดหน้าต่าง" onClick={() => setPickerOpen(false)}>✕</button>
            </div>
            <input
              ref={searchInputRef}
              type="search"
              className="pm-search"
              placeholder="พิมพ์ชื่อรุ่น แบรนด์ หรือประเภท เช่น Atto 3, Civic, SUV, EV…"
              value={query}
              onChange={(e) => setQuery(e.target.value)}
            />
            <div className="pm-list" role="listbox">
              {options.slice(0, 20).map((c) => (
                <button key={c.id} type="button" role="option" aria-selected={false} className="pm-item" onClick={() => addCar(c.id)}>
                  <CarPhoto photo={c.photo} alt="" className="pm-thumb" />
                  <span className="pm-info">
                    <strong>{c.name}</strong>
                    <small>{BODY_TH[c.bodyType] || c.bodyType} · {FUEL_TH[c.fuelType] || c.fuelType} · {c.seats} ที่นั่ง</small>
                  </span>
                  <span className="pm-right">
                    <b className="num">{baht(c.price)} บ.</b>
                    <span className="pm-add">+ เพิ่ม</span>
                  </span>
                </button>
              ))}
              {options.length === 0 && <p className="pm-empty muted">ไม่พบรุ่นรถที่ตรงกับ &quot;{query}&quot;</p>}
            </div>
          </div>
        </div>
      )}

      <style jsx>{`
        .cmp-page { padding-bottom: 96px; }
        /* Hero */
        .cmp-hero {
          background:
            radial-gradient(ellipse 52% 65% at 85% 20%, rgba(139, 61, 255, .24), transparent 60%),
            radial-gradient(ellipse 45% 60% at 12% 80%, rgba(0, 229, 255, .10), transparent 60%),
            var(--kc-gradient-dark, linear-gradient(135deg, #24104D 0%, #0B1B3B 100%));
          color: #fff;
          padding: clamp(26px, 3.6vw, 42px) 0;
        }
        .cmp-hero-in { display: flex; align-items: flex-end; justify-content: space-between; flex-wrap: wrap; gap: 18px 24px; }
        .cmp-kicker { display: inline-flex; align-items: center; gap: 8px; margin: 0 0 8px; font-size: 13px; font-weight: 600; color: #E7DCFF; }
        .cmp-dot { width: 7px; height: 7px; border-radius: 50%; background: var(--kc-cyan, #00E5FF); box-shadow: 0 0 8px rgba(0, 229, 255, .9); }
        .cmp-hero h1 { margin: 0 0 6px; font-size: clamp(28px, 3.6vw, 42px); font-weight: 800; letter-spacing: -.03em; line-height: 1.15; }
        .cmp-sub { margin: 0; color: rgba(255, 255, 255, .78); max-width: 58ch; font-size: 15px; }
        .cmp-hero-acts { display: flex; flex-wrap: wrap; gap: 8px; }
        .hero-btn { min-height: 42px; padding: 0 15px; border-radius: 999px; border: 1px solid rgba(255, 255, 255, .24); background: rgba(255, 255, 255, .08); color: #fff; font: inherit; font-size: 13.5px; font-weight: 600; cursor: pointer; transition: .15s; }
        .hero-btn:hover { background: rgba(255, 255, 255, .16); }
        .hero-btn.ghost { border-color: rgba(255, 255, 255, .14); color: rgba(255, 255, 255, .75); }
        .hero-btn.mint { background: linear-gradient(110deg, var(--kc-royal-purple, #5A00D6), var(--kc-electric-violet, #8B3DFF)); border-color: transparent; color: #fff; font-weight: 700; box-shadow: 0 6px 18px rgba(90, 0, 214, .30); }
        .hero-btn.mint:hover { filter: brightness(1.08); }

        /* Compact Sticky Mini-Header */
        .mini-sticky { position: fixed; top: 74px; left: 0; right: 0; z-index: 30; background: rgba(255, 255, 255, .96); backdrop-filter: blur(12px); border-bottom: 1px solid var(--line); box-shadow: 0 8px 24px rgba(11, 27, 59, .09); padding: 8px 0; animation: slideDown .18s ease; }
        @keyframes slideDown { from { opacity: 0; transform: translateY(-8px); } to { opacity: 1; transform: none; } }
        .mini-grid { display: grid; grid-template-columns: 200px repeat(var(--n), minmax(0, 1fr)); gap: 10px; align-items: center; }
        .mini-angles { display: inline-flex; gap: 3px; padding: 3px; border-radius: 10px; background: var(--line-soft); }
        .mini-angles button { border: 0; background: transparent; color: var(--ink-2); font: inherit; font-size: 12px; font-weight: 700; padding: 5px 9px; border-radius: 7px; cursor: pointer; }
        .mini-angles button.on { background: var(--ink); color: #fff; }
        .mini-car { display: flex; align-items: center; gap: 8px; min-width: 0; background: #F7F8FA; border: 1px solid var(--line-soft); border-radius: 12px; padding: 4px 6px 4px 4px; }
        .cmp-page :global(.mini-img) { width: 56px; aspect-ratio: 16 / 9; object-fit: contain; border-radius: 8px; background: #E3E2DF; flex-shrink: 0; }
        .mini-info { display: grid; min-width: 0; flex: 1; line-height: 1.25; }
        .mini-info :global(a) { font-size: 13px; font-weight: 700; color: var(--ink); text-decoration: none; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
        .mini-info span { font-size: 12px; font-weight: 600; color: var(--accent-ink); }
        .mini-x { border: 0; background: transparent; color: var(--muted); font-size: 18px; width: 26px; height: 26px; cursor: pointer; flex-shrink: 0; }
        .mini-x:hover { color: var(--danger); }

        .cmp-body { padding-top: 24px; }
        .error-row { display: flex; justify-content: space-between; align-items: center; gap: 12px; margin-bottom: 14px; }

        /* Empty Battle Cards */
        .empty-stage { display: grid; gap: 18px; }
        .empty-head h2 { margin: 0 0 4px; font-size: 22px; }
        .empty-head p { margin: 0; }
        .battle-grid { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 14px; }
        .battle-card { display: grid; gap: 10px; text-align: left; padding: 16px; border-radius: 20px; border: 1px solid var(--line); background: var(--surface); color: var(--ink); font: inherit; cursor: pointer; transition: .18s cubic-bezier(.22, 1, .36, 1); }
        .battle-card:hover { transform: translateY(-3px); border-color: var(--accent); box-shadow: var(--shadow-lg); }
        .battle-top { display: flex; align-items: center; justify-content: space-between; }
        .battle-tag { font-size: 12px; font-weight: 700; padding: 3px 10px; border-radius: 999px; background: var(--accent-wash); color: var(--accent-ink); }
        .battle-go { font-size: 13px; font-weight: 700; color: var(--accent); }
        .battle-thumbs { display: grid; grid-template-columns: 1fr auto 1fr auto 1fr; align-items: center; gap: 6px; }
        .battle-thumbs img { width: 100%; aspect-ratio: 16 / 9; object-fit: contain; border-radius: 10px; background: #E3E2DF; display: block; }
        .vs-dot { font-size: 10.5px; font-weight: 800; color: #fff; background: var(--ink); width: 24px; height: 24px; border-radius: 50%; display: grid; place-items: center; }
        .battle-card strong { font-size: 16.5px; }
        .battle-sub { font-size: 13px; color: var(--muted); }
        .empty-custom { display: flex; justify-content: center; padding-top: 4px; }

        /* 3-Slot Interactive Showroom Stage */
        .stage-shell { background: var(--surface); border: 1px solid var(--line); border-radius: 24px; padding: clamp(14px, 2vw, 20px); box-shadow: var(--shadow); }
        .turntable-bar { display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between; gap: 10px; padding-bottom: 14px; margin-bottom: 14px; border-bottom: 1px solid var(--line-soft); }
        .tt-lbl { font-size: 14px; font-weight: 700; color: var(--ink); }
        .tt-pills { display: inline-flex; gap: 4px; padding: 4px; border-radius: 14px; background: var(--ink); }
        .tt-pills button { min-height: 36px; padding: 0 14px; border: 0; border-radius: 10px; background: transparent; color: rgba(255, 255, 255, .74); font: inherit; font-size: 13.5px; font-weight: 600; cursor: pointer; transition: .15s; }
        .tt-pills button:hover { color: #fff; }
        .tt-pills button.on { background: linear-gradient(110deg, var(--kc-royal-purple, #5A00D6), var(--kc-electric-violet, #8B3DFF)); color: #fff; font-weight: 700; }

        .slots-grid { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 14px; }
        .slot-card { position: relative; display: flex; flex-direction: column; border-radius: 18px; border: 1px solid var(--line); background: #fff; overflow: hidden; transition: border-color .15s, box-shadow .15s; }
        .slot-card:hover { border-color: #B8C2CD; box-shadow: 0 10px 24px rgba(17, 22, 34, .07); }
        .slot-rm { position: absolute; right: 10px; top: 10px; z-index: 3; width: 32px; height: 32px; border-radius: 50%; border: 1px solid rgba(17, 18, 20, .12); background: rgba(255, 255, 255, .92); color: var(--ink); font-size: 14px; font-weight: 700; display: grid; place-items: center; cursor: pointer; }
        .slot-rm:hover { background: var(--danger); border-color: var(--danger); color: #fff; }
        .cmp-page :global(.slot-photo) { position: relative; display: block; background: #E3E2DF; overflow: hidden; }
        .cmp-page :global(.slot-photo .car-img) { border-radius: 0; background: #E3E2DF; object-fit: contain; transition: transform .25s ease; }
        .slot-card:hover :global(.slot-photo .car-img) { transform: scale(1.03); }
        .slot-fuel { position: absolute; left: 10px; top: 10px; padding: 3px 9px; border-radius: 999px; font-size: 11.5px; font-weight: 700; background: rgba(11, 27, 59, .82); color: #fff; }
        .slot-fuel.ev { background: var(--accent); }
        .slot-fuel.hybrid { background: #1B7F5C; }
        .slot-body { padding: 13px 14px 14px; display: flex; flex-direction: column; gap: 5px; flex: 1; }
        .cmp-page :global(.slot-name) { font-size: 17px; font-weight: 700; color: var(--ink); text-decoration: none; line-height: 1.3; }
        .cmp-page :global(.slot-name:hover) { text-decoration: underline; }
        .slot-price-row { display: flex; align-items: baseline; justify-content: space-between; flex-wrap: wrap; gap: 4px 8px; }
        .slot-price { font-size: 16px; color: var(--ink); }
        .slot-mo { font-size: 12px; font-weight: 600; color: var(--accent-ink); background: var(--accent-wash); padding: 1px 7px; border-radius: 6px; }
        .slot-meta { display: flex; flex-wrap: wrap; gap: 5px; font-size: 12.5px; color: var(--muted); }
        .slot-acts { margin-top: auto; padding-top: 8px; display: grid; grid-template-columns: 1fr 1fr; gap: 6px; }
        .cmp-page :global(.slot-btn) { display: inline-flex; align-items: center; justify-content: center; min-height: 36px; padding: 0 10px; border-radius: 10px; border: 1px solid var(--line); background: var(--surface); color: var(--ink); text-decoration: none; font-size: 13px; font-weight: 600; transition: .12s; }
        .cmp-page :global(.slot-btn:hover) { border-color: var(--ink); }
        .cmp-page :global(.slot-btn.official) { background: var(--ink); border-color: var(--ink); color: #fff; }
        .cmp-page :global(.slot-btn.official:hover) { background: var(--accent); border-color: var(--accent); }
        .slot-card.ai-win { border-color: #5A00D6; box-shadow: 0 10px 26px rgba(90, 0, 214, .14); }
        .slot-win { display: inline-flex; align-self: flex-start; font-size: 11.5px; font-weight: 800; color: #5A00D6; background: #F3ECFF; border: 1px solid #D9CCFF; padding: 2px 9px; border-radius: 999px; margin-bottom: 2px; }
        .slot-select { margin-top: 6px; width: 100%; min-height: 38px; border: 0; border-radius: 10px; background: linear-gradient(110deg, #0F9D74, #059669); color: #fff; font: inherit; font-size: 13px; font-weight: 700; cursor: pointer; transition: .15s; }
        .slot-select:hover { filter: brightness(1.06); }
        .ai-cmp-box { margin-top: 18px; padding: 18px 20px; border-radius: 22px; background: #fff; border: 1.5px solid #D9CCFF; box-shadow: 0 8px 24px rgba(90, 0, 214, .08); display: grid; gap: 10px; }
        .acb-head { display: flex; align-items: center; gap: 12px; flex-wrap: wrap; }
        .acb-title { flex: 1; min-width: 220px; display: grid; line-height: 1.3; }
        .acb-title strong { font-size: 16px; color: var(--ink); }
        .acb-title span { font-size: 12.5px; color: var(--muted); }
        .cmp-page :global(.acb-chat) { border: 1.5px solid #D9CCFF; color: var(--accent); background: #fff; border-radius: 999px; padding: 6px 13px; font-size: 13px; font-weight: 700; text-decoration: none; white-space: nowrap; }
        .cmp-page :global(.acb-chat:hover) { background: var(--accent-wash); }
        .acb-load { margin: 0; font-size: 14px; color: var(--accent); font-weight: 600; }
        .acb-win { background: #F3ECFF; border: 1px solid #D9CCFF; color: var(--ink); padding: 9px 13px; border-radius: 12px; font-size: 14px; }
        .acb-win b { color: var(--accent); }
        .acb-text { font-size: 14.5px; line-height: 1.65; white-space: pre-wrap; color: var(--ink); }
        .acb-src { font-size: 12.5px; color: var(--muted); }
        .acb-src summary { cursor: pointer; font-weight: 700; color: var(--accent); }
        .acb-src ol, .acb-src ul { margin: 6px 0 0; padding-left: 18px; display: grid; gap: 4px; }
        .acb-src a { color: var(--accent); }
        .acb-kind { display: inline-block; padding: 0 6px; border-radius: 6px; background: var(--accent-wash); color: var(--accent); font-size: 11.5px; }

        .slot-add { display: flex; flex-direction: column; align-items: center; justify-content: center; gap: 6px; min-height: 240px; padding: 20px; border-radius: 18px; border: 2px dashed #C7D0DC; background: #F8FAFC; color: var(--ink); font: inherit; cursor: pointer; transition: .18s; }
        .slot-add:hover { border-color: var(--accent); background: var(--accent-wash); }
        .slot-plus { width: 48px; height: 48px; border-radius: 50%; background: var(--ink); color: var(--kc-cyan, #00E5FF); font-size: 26px; font-weight: 600; display: grid; place-items: center; }
        .slot-add strong { font-size: 15.5px; }
        .slot-add span { font-size: 13px; color: var(--muted); }

        /* Nong Room Verdict Strip */
        .you-strip { margin-top: 18px; padding: 16px 18px; border-radius: 22px; background: #fff; border: 1.5px solid rgba(90, 0, 214, .22); display: grid; gap: 12px; }
        .you-head { display: grid; gap: 2px; } .you-head strong { font-size: 17px; } .you-head span { font-size: 13px; color: var(--muted); }
        .you-table { display: grid; gap: 0; overflow-x: auto; }
        .yt-row { display: grid; grid-template-columns: minmax(170px, 1.1fr) repeat(var(--n), minmax(150px, 1fr)); border-top: 1px solid #EEF0F4; }
        .yt-row > div { padding: 8px 10px; font-size: 14px; }
        .yt-head > div { font-weight: 700; font-size: 13.5px; display: grid; } .yt-head small { color: #0F9D74; font-weight: 700; font-size: 12px; }
        .yt-you small { color: var(--muted); font-size: 11.5px; margin-right: 2px; }
        .yt-cell b { display: inline-grid; place-items: center; width: 20px; height: 20px; border-radius: 50%; font-size: 11px; background: #EEF0F4; color: #64748B; margin-right: 4px; }
        .yt-cell.ok b { background: #DDF5EC; color: #0F9D74; } .yt-cell.mid b { background: #FCEFD6; color: #D8930F; } .yt-cell.no b { background: #FCE3EC; color: #D9467A; }
        .yt-cell.na { color: var(--muted); }
        .verdict-strip { margin-top: 18px; padding: 16px 18px; border-radius: 22px; background: linear-gradient(135deg, #F5F0FF 0%, #F4F7FB 100%); border: 1px solid rgba(90, 0, 214, .18); display: grid; gap: 14px; }
        .vs-head { display: flex; align-items: center; gap: 12px; }
        .vs-av { width: 40px; height: 40px; border-radius: 50%; background: radial-gradient(circle, #5A00D6, #24104D); border: 1.5px solid var(--kc-cyan, #00E5FF); padding: 2px; object-fit: contain; flex-shrink: 0; }
        .vs-head strong { display: block; font-size: 15.5px; color: var(--ink); }
        .vs-head span { font-size: 12.5px; color: var(--muted); }
        .vs-cards { display: grid; grid-template-columns: repeat(auto-fit, minmax(210px, 1fr)); gap: 10px; }
        .vs-card { background: rgba(255, 255, 255, .94); border: 1px solid rgba(90, 0, 214, .14); border-radius: 14px; padding: 11px 13px; display: grid; gap: 2px; }
        .vs-k { font-size: 12px; font-weight: 700; color: var(--accent); }
        .vs-card b { font-size: 15px; color: var(--ink); }
        .vs-card small { font-size: 12.5px; color: var(--ink-2); }

        /* Category & Diff Controls */
        .spec-controls { display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between; gap: 12px; margin: 22px 0 14px; }
        .cat-jumps { display: flex; flex-wrap: wrap; gap: 6px; }
        .cat-pill { display: inline-flex; align-items: center; gap: 5px; min-height: 36px; padding: 0 12px; border-radius: 999px; background: var(--surface); border: 1px solid var(--line); color: var(--ink); text-decoration: none; font-size: 13.5px; font-weight: 600; transition: .12s; }
        .cat-pill:hover { border-color: var(--ink); background: var(--ink); color: #fff; }
        .diff-switch { display: inline-flex; align-items: center; gap: 9px; font-size: 14px; font-weight: 600; cursor: pointer; user-select: none; }
        .diff-switch input { position: absolute; opacity: 0; width: 0; height: 0; }
        .sw-track { width: 42px; height: 24px; border-radius: 999px; background: #CBD5E1; padding: 3px; display: flex; align-items: center; transition: background .18s; }
        .sw-track span { width: 18px; height: 18px; border-radius: 50%; background: #fff; box-shadow: 0 1px 3px rgba(0, 0, 0, .2); transition: transform .18s; }
        .diff-switch input:checked + .sw-track { background: var(--accent); }
        .diff-switch input:checked + .sw-track span { transform: translateX(18px); }
        .diff-switch b { color: var(--accent); }

        /* Apple-Style Spec Sections */
        .spec-groups { display: grid; gap: 18px; }
        .spec-group { background: var(--surface); border: 1px solid var(--line); border-radius: 22px; overflow: hidden; scroll-margin-top: 136px; }
        .sg-title { margin: 0; padding: 14px 18px; font-size: 16px; font-weight: 700; background: #F7F9FB; border-bottom: 1px solid var(--line); display: flex; align-items: center; gap: 8px; }
        .sg-rows { display: grid; }
        .spec-row { display: grid; grid-template-columns: 210px 1fr; border-bottom: 1px solid var(--line-soft); }
        .spec-row:last-child { border-bottom: 0; }
        .sr-label { padding: 13px 18px; font-size: 14px; font-weight: 600; color: var(--ink-2); background: #FCFDFE; border-right: 1px solid var(--line-soft); display: flex; align-items: center; }
        .sr-vals { display: grid; grid-template-columns: repeat(var(--n), minmax(0, 1fr)); }
        .sr-cell { padding: 12px 16px; border-right: 1px solid var(--line-soft); display: flex; flex-direction: column; justify-content: center; gap: 5px; }
        .sr-cell:last-child { border-right: 0; }
        .sr-cell.best { background: #F7F2FF; }
        .sr-car-mob { display: none; font-size: 11.5px; font-weight: 600; color: var(--muted); }
        .sr-val-line { display: flex; align-items: center; flex-wrap: wrap; gap: 6px; }
        .sr-val { font-size: 14.5px; font-weight: 600; color: var(--ink); }
        .sr-cell.best .sr-val { color: var(--accent-ink); font-weight: 700; }
        .best-pill { font-size: 10.5px; font-weight: 700; padding: 1px 7px; border-radius: 999px; background: var(--accent); color: #fff; }
        .est-mark { font-size: 10.5px; font-weight: 600; color: #8A5D00; background: var(--signal-wash); border-radius: 6px; padding: 1px 6px; }
        .sr-bar { height: 5px; border-radius: 999px; background: var(--line-soft); overflow: hidden; max-width: 180px; }
        .sr-bar span { display: block; height: 100%; border-radius: 999px; background: #94A3B8; transition: width .3s ease; }
        .sr-bar span.best { background: linear-gradient(90deg, var(--kc-royal-purple, #5A00D6), var(--kc-electric-violet, #8B3DFF)); }
        .ncap-cell { display: flex; flex-direction: column; gap: 6px; }
        .ncap-entry { display: flex; flex-direction: column; gap: 1px; }
        .award-pill { display: inline-flex; align-items: center; align-self: flex-start; gap: 4px; padding: 2px 9px; border-radius: 999px; background: #F4EEFF; color: #5A00D6; border: 1px solid rgba(90, 0, 214, .22); font-size: 12px; font-weight: 700; }
        .adas-yes { display: inline-flex; align-items: center; padding: 2px 9px; border-radius: 999px; background: #E3F7ED; color: #116A43; font-size: 13px; font-weight: 700; }
        .adas-no { color: var(--muted); font-size: 13.5px; font-weight: 500; }
        .empty-diff { display: flex; align-items: center; justify-content: space-between; gap: 12px; flex-wrap: wrap; }
        .empty-diff p { margin: 0; }

        .more-presets { margin-top: 24px; }
        .more-presets p { margin: 0 0 8px; }
        .cmp-showroom { margin-top: 26px; padding: 20px; border-radius: 22px; background: var(--surface); border: 1.5px solid rgba(90, 0, 214, .22); }
        .cs-head { display: flex; justify-content: space-between; align-items: flex-start; gap: 12px; flex-wrap: wrap; margin-bottom: 14px; }
        .cs-kicker { display: inline-block; font-size: 11px; font-weight: 800; letter-spacing: .05em; color: var(--accent-ink); background: var(--accent-wash); padding: 2px 8px; border-radius: 999px; margin-bottom: 4px; }
        .cs-head h2 { margin: 0 0 2px; font-size: 18px; }
        .cs-head p { margin: 0; }
        .cs-grid { display: grid; grid-template-columns: 1.25fr 1fr; gap: 16px; }
        @media (max-width: 820px) { .cs-grid { grid-template-columns: 1fr; } }
        .cs-box { padding: 14px 16px; border-radius: 16px; background: #FAFBFC; border: 1px solid var(--line); }
        .cs-box.finance { background: #F7F5FF; border-color: rgba(90, 0, 214, .18); }
        .cs-box h3 { margin: 0 0 10px; font-size: 15px; color: var(--ink); }
        .cs-box ul { margin: 0; padding-left: 18px; display: grid; gap: 8px; font-size: 13.5px; line-height: 1.55; color: var(--ink-2); }
        .cs-src { display: inline-block; font-style: normal; font-size: 11px; font-weight: 600; color: var(--accent-ink); background: var(--accent-wash); padding: 0 7px; border-radius: 999px; margin-left: 6px; }
        .cs-links { display: flex; flex-wrap: wrap; gap: 8px; margin-top: 12px; }
        .cmp-page :global(.cs-link) { font-size: 12.5px; font-weight: 600; color: var(--accent); text-decoration: none; background: #fff; border: 1px solid rgba(90, 0, 214, .25); padding: 4px 10px; border-radius: 999px; }
        .cmp-page :global(.cs-link:hover) { background: var(--accent-wash); }
        @media print {
          .no-print, .mini-sticky, .turntable-bar, .spec-controls { display: none !important; }
          .cmp-hero { background: #fff !important; color: #0B1B3B !important; padding: 12px 0 !important; border-bottom: 2px solid #0B1B3B; }
          .cmp-hero h1, .cmp-sub { color: #0B1B3B !important; }
          .spec-group, .cmp-showroom { break-inside: avoid; box-shadow: none !important; }
        }
        .mp-row { display: flex; flex-wrap: wrap; gap: 8px; }
        .mp-chip { min-height: 36px; padding: 0 13px; border-radius: 999px; border: 1px solid var(--line); background: var(--surface); color: var(--ink); font: inherit; font-size: 13px; font-weight: 600; cursor: pointer; }
        .mp-chip:hover { border-color: var(--ink); background: var(--ink); color: #fff; }

        /* Picker Modal */
        .picker-backdrop { position: fixed; inset: 0; z-index: 60; background: rgba(11, 27, 59, .62); backdrop-filter: blur(4px); display: grid; place-items: center; padding: 16px; }
        .picker-modal { width: min(560px, 100%); max-height: 82dvh; display: flex; flex-direction: column; gap: 12px; background: var(--surface); border-radius: 22px; padding: 18px; box-shadow: 0 28px 64px rgba(11, 27, 59, .38); }
        .pm-head { display: flex; align-items: flex-start; justify-content: space-between; gap: 12px; }
        .pm-head h3 { margin: 0 0 2px; font-size: 18px; }
        .pm-head p { margin: 0; }
        .pm-close { width: 38px; height: 38px; border-radius: 50%; border: 1px solid var(--line); background: var(--surface); font-size: 16px; cursor: pointer; }
        .pm-search { width: 100%; min-height: 46px; border-radius: 12px; border: 1.5px solid var(--line); padding: 0 14px; font: inherit; font-size: 16px; color: var(--ink); background: var(--surface); }
        .pm-search:focus { outline: none; border-color: var(--accent); box-shadow: 0 0 0 3px rgba(90, 0, 214, .16); }
        .pm-list { overflow-y: auto; display: grid; gap: 6px; padding-right: 2px; }
        .pm-item { width: 100%; display: grid; grid-template-columns: 78px 1fr auto; align-items: center; gap: 10px; padding: 8px 10px; border-radius: 14px; border: 1px solid var(--line-soft); background: #fff; color: var(--ink); font: inherit; text-align: left; cursor: pointer; transition: .12s; }
        .pm-item:hover { border-color: var(--accent); background: var(--accent-wash); }
        .cmp-page :global(.pm-thumb) { width: 78px; aspect-ratio: 16 / 9; object-fit: contain; border-radius: 8px; background: #E3E2DF; }
        .pm-info { display: grid; min-width: 0; }
        .pm-info strong { font-size: 14.5px; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
        .pm-info small { font-size: 12px; color: var(--muted); }
        .pm-right { display: grid; justify-items: end; gap: 2px; white-space: nowrap; }
        .pm-right b { font-size: 13.5px; color: var(--ink); }
        .pm-add { font-size: 12px; font-weight: 700; color: var(--accent-ink); background: var(--accent-wash); padding: 1px 8px; border-radius: 999px; }
        .pm-empty { text-align: center; padding: 20px; margin: 0; }

        /* Responsive Mobile (Apple Compare Stacked Pattern — ZERO Horizontal Scroll!) */
        @media (max-width: 900px) {
          .slots-grid { grid-template-columns: repeat(2, minmax(0, 1fr)); }
          .mini-grid { grid-template-columns: 1fr; }
          .mini-corner { display: none; }
          .mini-sticky .mini-grid { display: grid; grid-template-columns: repeat(var(--n), minmax(0, 1fr)); gap: 6px; }
          .cmp-page :global(.mini-img) { display: none; }
        }
        @media (max-width: 760px) {
          .battle-grid { grid-template-columns: 1fr; }
          .slots-grid {
            grid-template-columns: none;
            grid-auto-flow: column;
            grid-auto-columns: minmax(250px, 80%);
            overflow-x: auto;
            scroll-snap-type: x mandatory;
            padding-bottom: 6px;
            scrollbar-width: none;
          }
          .slots-grid::-webkit-scrollbar { display: none; }
          .slot-card, .slot-add { scroll-snap-align: start; }
          .slot-add { min-height: 210px; }
          .spec-row { grid-template-columns: 1fr; }
          .sr-label { border-right: 0; border-bottom: 1px solid var(--line-soft); padding: 10px 14px 6px; background: #F8FAFC; font-size: 13px; color: var(--muted); }
          .sr-cell { padding: 10px 10px 12px; }
          .sr-car-mob { display: block; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
          .sr-val { font-size: 13.5px; }
          .sr-bar { max-width: none; }
        }
      `}</style>
    </div>
  );
}
