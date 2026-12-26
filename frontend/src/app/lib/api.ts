"use client";

import { useEffect, useState } from "react";

/* ------------------------------------------------------------------ types */
export type Key = "budget" | "lifestyle" | "design" | "powertrain" | "brand";
export type Zone = 3 | 2 | 1;

export interface PhotoAngles {
  rear: string;
  front34: string;
  side: string;
}
/** Real rear photo, for cars that have no AI 3-angle set. `note` says when it shows another trim of the same body. */
export interface RearPhoto { file: string; credit?: string | null; note?: string | null }
export interface Photo { file: string; credit?: string | null; angles?: PhotoAngles | null; rear?: RearPhoto | null }

export interface CrashTest {
  program: string;
  stars?: number | null;
  rating?: string | null;
  year: number | null;
  url: string;
  note?: string | null;
}

export interface LifestyleDetail {
  lifestyle: string;
  label: string;
  fit: number | null;
  has: string[];
  missing: string[];
  unknown: string[];
}

export interface Result {
  id: number;
  unverified?: string[];
  rank: number;
  name: string;
  brand: string;
  price: number;
  bodyType: string;
  fuelType: string;
  seats: number;
  photo: Photo;
  official_url?: string | null;
  official_url_scope?: "model" | "brand" | null;
  score: number;
  price_score?: number;
  fit_score?: number;
  points?: Partial<Record<Key, { got: number; max: number }>>;
  budget_diff?: number;
  match_label: string;
  criteria: Record<Key, number | null>;
  contribution: Partial<Record<Key, number>>;
  top_criteria: { key: Key; label: string }[];
  over_budget: { amount: number; pct: number; label: string } | null;
  safety_warning?: string | null;
  annual_cost: { energy: number | null; maintenance: number | null; total: number } | null;
  monthly?: { installment: number; pct_of_income: number; level: "comfortable" | "tight" | "over"; label: string; running_per_month: number | null; total_per_month: number; total_pct_of_income: number } | null;
  lifestyle_detail: LifestyleDetail[];
  estimated_fields: string[];
  consumption?: string | null;
  economy?: number | null;
  economy_unit?: string | null;
  ev_range_km?: number | null;
  warrantyYears?: number | null;
  warrantyKm?: number | null;
  horsepower?: number | null;
  airbags?: number | null;
  ground_clearance_mm?: number | null;
  length_mm?: number | null;
  cargo_l?: number | null;
  has_cargo_bed?: boolean | null;
  drivetrain?: string | null;
  aftersales_registrations?: number | null;
  crash_stars?: number | null;
  crash_test?: CrashTest | null;
  crash_tests?: CrashTest[];
}

export interface RecommendResponse {
  weights_pct: Record<Key, number>;
  /** cards answered "อะไรก็ได้" (or no use picked): weight 0, left out of the match % (14 Dec 2026) */
  inactive_criteria?: Key[];
  effective_weights_pct?: Record<Key, number>;
  total_cars: number;
  passed_filters: number;
  results: Result[];
  /** best cars of a body type the buyer did not pick, shown in their own box (14 Dec 2026) */
  other_body_results?: Result[];
  too_few_results: boolean;
  filter_impact: { filter: string; label: string; removed: number }[];
  near_misses?: { id: number; name: string; price: number; bodyType: string; reason: string }[];
  affordability?: { income: number; comfortable_price: number; max_price: number; budget_installment: number; budget_pct_of_income: number; budget_above_income?: boolean; assumptions: string } | null;
  preference_notes?: { kind: "brand" | "body"; key: string; car_id: number; text: string }[];
  /** id of the anonymous search-log row for this ranking (only on logged /advisor searches) */
  search_id?: number;
}

/** Spec values our data marks "Not yet verified": shown as this text, never as a number. */
export const NOT_VERIFIED = "ยังไม่ยืนยัน";
export const unv = (c: object | null | undefined, key: "horsepower" | "airbags" | "consumption" | "warranty") =>
  !!(c as { unverified?: string[] } | null | undefined)?.unverified?.includes(key);

/** The price-source line for display: drops our internal English notes ("New model added ...", "Not yet verified ..."). */
export function priceSourceText(source?: string | null): string {
  let s = (source || "").split(" · ")[0];
  s = s.replace(/New model added[^.]*\.\s*/i, "");
  s = s.replace(/\s*Not yet verified:[^.]*\.?/i, "");
  s = s.replace(/^Price\s+[\d,]+\s*(\([^)]*\))?\s*(—[^:]*)?:\s*/, "ราคา: ");
  return s.trim();
}

export interface CarSummary {
  unverified?: string[];
  price_source_ok?: boolean;
  id: number;
  name: string;
  brand: string;
  model: string;
  brand_group: string;
  bodyType: string;
  fuelType: string;
  price: number;
  seats: number;
  horsepower: number;
  airbags: number;
  warrantyYears: number;
  warrantyKm: number;
  photo: Photo;
  asean_ncap_stars: number | null;
  crash_stars?: number | null;
  crash_test?: CrashTest | null;
  crash_tests?: CrashTest[];
  photo_is_ai_generated: boolean;
  official_url?: string | null;
  official_url_scope?: "model" | "brand" | null;
}

export interface CarDetail extends CarSummary {
  aftersales?: { score: number; registrations: number | null; source: string };
  consumption: string;
  economy: number | null;
  economy_unit: string | null;
  drivetrain: string | null;
  doors: number | null;
  length_mm?: number | null;
  ground_clearance_mm: number | null;
  cargo_l: number | null;
  has_cargo_bed: boolean | null;
  adas: Record<string, boolean | null> | null;
  maintenance_5y_thb: number | null;
  source: string | null;
  collected_on: string | null;
  estimated: string[] | null;
  transmission: string;
  serviceNetwork: string;
  annual_cost: { energy: number | null; maintenance: number | null; total: number } | null;
  km_per_year: number;
  features_has: string[];
  features_missing: string[];
  lifestyle_fit: Record<string, number | null>;
  safety_warning: string | null;
}

/* -------------------------------------------------------------- constants */
export const CARDS: { key: Key; label: string; short: string; icon: string; hint: string }[] = [
  { key: "budget", label: "งบประมาณ", short: "งบ", icon: "💰", hint: "ราคาอยู่ในงบแค่ไหน" },
  { key: "lifestyle", label: "การใช้งาน", short: "การใช้งาน", icon: "🧳", hint: "ตัวรถเหมาะกับการใช้งานจริงแค่ไหน" },
  { key: "design", label: "รูปทรงดีไซน์", short: "ดีไซน์", icon: "✨", hint: "ตรงทรงที่ชอบ" },
  { key: "powertrain", label: "ขุมพลัง", short: "ขุมพลัง", icon: "🔌", hint: "น้ำมัน ดีเซล ไฮบริด หรือไฟฟ้า ตามที่อยากได้" },
  { key: "brand", label: "แบรนด์รถ", short: "แบรนด์", icon: "🏷", hint: "ตรงแบรนด์ที่ชอบ (ไม่เลือกก็ได้ ทุกคันได้เท่ากัน)" },
];

export const CRIT_COLOR: Record<Key, string> = {
  budget: "#D8930F",
  lifestyle: "#0F9D74",
  design: "#D9467A",
  powertrain: "#5B6B7F",
  brand: "#2A7FD4",
};

export const FUEL_TH: Record<string, string> = { petrol: "เบนซิน", diesel: "ดีเซล", hybrid: "ไฮบริด", ev: "ไฟฟ้า" };
export const BODY_TH: Record<string, string> = {
  sedan: "ซีดาน", hatchback: "แฮทช์แบ็ก", suv: "SUV", ppv: "PPV", mpv: "MPV / รถตู้", pickup: "กระบะ", coupe: "คูเป้",
};
export const ADAS_TH: Record<string, string> = {
  aeb: "เบรกฉุกเฉินอัตโนมัติ",
  lane_assist: "ช่วยรักษาเลน",
  adaptive_cruise: "ครูซคอนโทรลแบบปรับระยะ",
  parking_sensors: "เซ็นเซอร์ช่วยจอด",
  camera_360: "กล้องรอบคัน 360 องศา",
};

const MISSING_FEATURE_TH: Record<string, string> = {
  "ตัวรถไม่ยาว จอดง่าย": "ตัวรถค่อนข้างยาว (จอดในซอยแคบอาจต้องเผื่อระยะ)",
  "ตัวรถไม่ยาว จอดในที่แคบง่าย": "ตัวรถค่อนข้างยาว (จอดในที่แคบหรือซอยแคบอาจต้องเผื่อระยะ)",
  "ตัวรถสั้น เข้าช่องจอดแคบได้ง่าย": "ตัวรถค่อนข้างยาวเมื่อเทียบกับซองจอด 5 ม. (เข้าช่องแคบต้องเผื่อระยะ)",
  "ค่าน้ำมันหรือค่าไฟเดินทางไกลต่ำ": "ค่าพลังงานต่อ กม. ค่อนข้างสูงเมื่อขับทางไกล",
  "ค่าน้ำมันหรือค่าไฟต่อ กม. ต่ำ": "ค่าพลังงานต่อ กม. ค่อนข้างสูงเมื่อเทียบกับรถขับในเมือง",
  "วิ่งไกลต่อการชาร์จ": "ระยะวิ่งต่อการชาร์จยังไม่ไกลมาก (ควรวางแผนชาร์จเมื่อออกทางไกล)",
  "ท้ายรถพอสำหรับเดินทาง": "พื้นที่เก็บของท้ายรถค่อนข้างจำกัดสำหรับทริปเดินทาง",
  "ใต้ท้องสูง": "ความสูงใต้ท้องรถไม่มาก (ไม่เหมาะกับทางลุยหรือน้ำท่วม)",
  "ขับเคลื่อนสี่ล้อ": "ไม่ได้ขับเคลื่อน 4 ล้อ (2WD)",
  "กระบะหรือท้ายรถขนของได้": "ไม่เน้นการบรรทุกของหนัก",
  "เบาะหลังพับราบ": "เบาะหลังพับไม่ราบสนิท",
  "7 ที่นั่งขึ้นไป": "มีน้อยกว่า 7 ที่นั่ง",
  "ช่องแอร์หลัง": "ไม่มีช่องแอร์สำหรับผู้โดยสารตอนหลัง",
  "จุดยึดเบาะเด็ก ISOFIX": "ไม่มีจุดยึดเบาะเด็ก ISOFIX",
  "มีประตูหลัง": "ไม่มีประตูหลัง (รุ่น 2 ประตู)",
  "ท้ายรถจุเยอะ": "พื้นที่ท้ายรถไม่กว้างมากสำหรับขนของชิ้นใหญ่",
};

export const formatMissingFeature = (feature: string) =>
  MISSING_FEATURE_TH[feature] || `ข้อจำกัดด้าน${feature}`;

export const baht = (n: number) => n.toLocaleString("th-TH");

export function apiBase() {
  if (process.env.NEXT_PUBLIC_API_URL) return process.env.NEXT_PUBLIC_API_URL;
  const local = typeof window !== "undefined" && ["localhost", "127.0.0.1"].includes(window.location.hostname);
  return local ? "http://127.0.0.1:8000" : "/api/backend";
}

export async function getJSON<T>(path: string, init?: RequestInit): Promise<T> {
  let res: Response;
  try {
    res = await fetch(`${apiBase()}${path}`, init);
  } catch {
    throw new Error("เชื่อมต่อเซิร์ฟเวอร์ไม่ได้ ตรวจสอบอินเทอร์เน็ตแล้วลองใหม่อีกครั้ง");
  }
  if (res.status === 429) throw new Error("ส่งคำขอถี่เกินไป กรุณารอสักครู่แล้วลองใหม่");
  if (!res.ok) throw new Error(`HTTP ${res.status}`);
  return res.json();
}

export const postJSON = <T,>(path: string, body: unknown, extraHeaders?: Record<string, string>) =>
  getJSON<T>(path, { method: "POST", headers: { "Content-Type": "application/json", ...(extraHeaders || {}) }, body: JSON.stringify(body) });

export type SearchSource = "form" | "chat" | "refine" | "quick" | "steps" | "compare";

export interface GraphSource {
  id: string;
  source_kind: string;
  text: string;
  url?: string | null;
  urls?: string[] | null;
  date?: string | null;
  estimated?: boolean;
}
export interface GraphPath {
  need_label: string;
  attribute_label: string;
  weight: number;
  car: string;
  value?: string | null;
  estimated?: boolean;
  source?: string | null;
}
export const SOURCE_KIND_TH: Record<string, string> = {
  spec_sheet: "สเปก",
  estimate: "ค่าประมาณ ไม่มีแหล่งยืนยัน",
  calculated: "คำนวณเอง",
  price: "ราคา",
  official_price: "ราคา",
  no_data: "ไม่มีข้อมูล",
  crash_test: "ผลทดสอบชน",
  pantip: "Pantip",
};

export interface ExplainResponse {
  text: string;
  engine: string;
  ids: number[];
  sources?: GraphSource[];
  graph_paths?: GraphPath[];
}

export interface CompareExplainCarSummary {
  id: number;
  name: string;
  price: number;
  fuelType: string;
  bodyType: string;
  score: number | null;
  price_score: number | null;
  fit_score: number | null;
  annual_cost_total: number | null;
  over_budget: { amount: number; pct: number; label: string } | null;
  safety_warning: string | null;
}

export interface CompareExplainResponse {
  text: string;
  engine: string;
  ids: number[];
  personalized: boolean;
  winner_id: number | null;
  winner_reason: string | null;
  /** cars too close to call; when set there is no winner */
  tie_ids?: number[];
  cars: CompareExplainCarSummary[];
  sources?: GraphSource[];
  graph_paths?: GraphPath[];
}

/** Same anonymous random browser id the feedback buttons use (no name, email or IP). */
export function anonSessionId(): string | null {
  try {
    const KEY = "car_advisor_session_id";
    let id = window.localStorage.getItem(KEY);
    if (!id) {
      id = typeof crypto !== "undefined" && typeof crypto.randomUUID === "function"
        ? crypto.randomUUID()
        : "sess-" + Math.random().toString(36).slice(2, 15) + "-" + Date.now();
      window.localStorage.setItem(KEY, id);
    }
    return id;
  } catch {
    return null;
  }
}

export type ResultClickAction = "detail" | "official" | "score" | "showroom" | "compare" | "chat_pick" | "like" | "pass" | "ask" | "select";

/**
 * Logs which ranked car the user opened after seeing the results (anonymous), so the report can say
 * what share of clicks go to rank 1 / the top 3. Sent as a text/plain beacon: no CORS preflight,
 * survives the page navigating to the car page, and never blocks or breaks the click.
 */
/** Where a result click came from: a ranking source, or "car_page" / "browse" for the button on /car/:id. */
export type ClickSource = SearchSource | "car_page" | "browse";

/**
 * The "เลือกคันนี้ไปโชว์รูม" click on /car/:id. With a rank (the visitor answered the questions this visit and the
 * car is in their ranking) it is a car-page pick from that ranking; without one the visitor came from the all-cars
 * list, so it is logged as "browse" (rank 0, not counted as a recommendation-result click).
 */
export function selectClickFromCarPage(car: { id: number; name: string }, rank?: number | null) {
  return rank && rank >= 1
    ? { car_id: car.id, rank, action: "select" as const, source: "car_page" as const, car_name: car.name }
    : { car_id: car.id, rank: 0, action: "select" as const, source: "browse" as const, car_name: car.name };
}

export function logResultClick(c: { car_id: number; rank: number; action: ResultClickAction; source: ClickSource; car_name?: string; search_id?: number }) {
  try {
    const body = JSON.stringify({ ...c, session_id: anonSessionId() });
    const url = `${apiBase()}/api/result-click`;
    const blob = new Blob([body], { type: "text/plain" });
    if (typeof navigator !== "undefined" && navigator.sendBeacon && navigator.sendBeacon(url, blob)) return;
    fetch(url, { method: "POST", body, headers: { "Content-Type": "text/plain" }, keepalive: true }).catch(() => {});
  } catch { /* logging must never break the page */ }
}

/** Marks a ranking call as a real user search so the backend logs it anonymously (random browser id only). */
export function searchLogHeaders(source: SearchSource): Record<string, string> {
  const id = anonSessionId();
  return id ? { "X-Session-Id": id, "X-Source": source } : { "X-Source": source };
}

/* ------------------------------------------------- per-viewer browser state */
function readStore<T>(k: string, fallback: T): T {
  try {
    const raw = window.localStorage.getItem(k);
    return raw ? (JSON.parse(raw) as T) : fallback;
  } catch {
    return fallback;
  }
}
function writeStore(k: string, v: unknown) {
  try { window.localStorage.setItem(k, JSON.stringify(v)); } catch { /* storage unavailable */ }
}

const COMPARE_KEY = "car-advisor:compare";
const COMPARE_EVENT = "car-advisor:compare-changed";
export const COMPARE_MAX = 3;

/** Up to 3 cars picked for side-by-side comparison, shared across pages. */
export function useCompare() {
  const [ids, setIds] = useState<number[]>([]);
  useEffect(() => {
    const sync = () => setIds(readStore<number[]>(COMPARE_KEY, []));
    sync();
    window.addEventListener(COMPARE_EVENT, sync);
    window.addEventListener("storage", sync);
    return () => {
      window.removeEventListener(COMPARE_EVENT, sync);
      window.removeEventListener("storage", sync);
    };
  }, []);
  const save = (next: number[]) => {
    writeStore(COMPARE_KEY, next);
    setIds(next);
    window.dispatchEvent(new Event(COMPARE_EVENT));
  };
  return {
    ids,
    has: (id: number) => ids.includes(id),
    toggle: (id: number) => save(ids.includes(id) ? ids.filter((x) => x !== id) : ids.length >= COMPARE_MAX ? ids : [...ids, id]),
    remove: (id: number) => save(ids.filter((x) => x !== id)),
    clear: () => save([]),
    setAll: (next: number[]) => save(Array.from(new Set(next)).slice(0, COMPARE_MAX)),
    full: ids.length >= COMPARE_MAX,
  };
}

const CRITERIA_KEY = "car-advisor:last-criteria";
export const saveLastCriteria = (c: unknown) => {
  try {
    window.sessionStorage.setItem(CRITERIA_KEY, JSON.stringify(c));
    window.localStorage.removeItem(CRITERIA_KEY);
  } catch { /* storage unavailable */ }
};
export const clearLastCriteria = () => {
  try {
    window.sessionStorage.removeItem(CRITERIA_KEY);
    window.localStorage.removeItem(CRITERIA_KEY);
  } catch { /* storage unavailable */ }
};
// eslint-disable-next-line @typescript-eslint/no-explicit-any
export const loadLastCriteria = (): any | null => {
  if (typeof window === "undefined") return null;
  try {
    // remove stale cross-session criteria left in localStorage by older builds
    window.localStorage.removeItem(CRITERIA_KEY);
    const raw = window.sessionStorage.getItem(CRITERIA_KEY);
    return raw ? JSON.parse(raw) : null;
  } catch {
    return null;
  }
};

/** Short, one-line photo credit from the stored "ภาพ: <author> / Wikimedia Commons (<licence>) · …|<url>" string. */
export function parseCredit(credit?: string | null): { text: string; full: string; url?: string; ai: boolean } {
  if (credit && credit.includes("Wikimedia")) {
    const [full, url] = credit.split("|");
    const m = full.match(/^ภาพ: (.*?) \/ Wikimedia Commons \(([^)]+)\)/);
    return { text: m ? `ภาพ ${m[1]} · ${m[2]}` : full, full, url, ai: false };
  }
  return { text: "ภาพประกอบจาก AI", full: "ภาพประกอบที่สร้างด้วย AI เพราะยังไม่มีภาพถ่ายโฉมที่ขายในไทยที่ใช้ได้ฟรี", ai: true };
}
