/**
 * "Track back" (advisor feedback 11 Dec 2026): put what the buyer told us next to each car's own facts,
 * so the recommendation and compare screens show WHY a car fits, answer by answer, and the specs buyers
 * actually look at (price, monthly, running cost, power, space, safety, warranty) instead of colour bars.
 * Shared by /advisor (match cards) and /compare.
 */
import { baht, BODY_TH, FUEL_TH, type CarDetail, type Result, type Zone, type Key } from "./api";

/* ---------------------------------------------------------------- answers */
export const BUDGET_RANGES: { key: string; label: string; min: number; max: number }[] = [
  { key: "u500", label: "ไม่เกิน 5 แสน", min: 0, max: 500000 },
  { key: "500-800", label: "5 – 8 แสน", min: 500000, max: 800000 },
  { key: "800-1200", label: "8 แสน – 1.2 ล้าน", min: 800000, max: 1200000 },
  { key: "1.2-2", label: "1.2 – 2 ล้าน", min: 1200000, max: 2000000 },
  { key: "2-3.5", label: "2 – 3.5 ล้าน", min: 2000000, max: 3500000 },
  { key: "3.5-6", label: "3.5 – 6 ล้าน", min: 3500000, max: 6000000 },
  { key: "6+", label: "6 ล้านขึ้นไป", min: 6000000, max: 10000000 },
];
export const QUICK_BUDGETS: { v: number; label: string }[] = [
  { v: 500000, label: "5 แสน" },
  { v: 800000, label: "8 แสน" },
  { v: 1000000, label: "1 ล้าน" },
  { v: 1500000, label: "1.5 ล้าน" },
  { v: 2000000, label: "2 ล้าน" },
  { v: 3000000, label: "3 ล้าน" },
  { v: 5000000, label: "5 ล้าน" },
  { v: 10000000, label: "10 ล้าน" },
];
/** sentinel budget representing unlimited (must exceed highest car price in catalog) */
export const NO_BUDGET = 100000000;

export const STRETCHES: { v: number; label: string }[] = [
  { v: 0, label: "ห้ามเกินงบ" },
  { v: 0.1, label: "เกินได้ 10%" },
  { v: 0.15, label: "เกินได้ 15%" },
];

// labels match what buyers say; "จอดในที่แคบ" (not "จอดบ่อย") is what the length measure is about
export const USES: { key: string; label: string; icon: string }[] = [
  { key: "city", label: "ขับในเมือง รถติด จอดในที่แคบ", icon: "🏙️" },
  { key: "long_trips", label: "ขับทางไกล ต่างจังหวัดบ่อย", icon: "🛣️" },
  { key: "offroad", label: "ทางลุย ขึ้นเขา น้ำท่วม", icon: "⛰️" },
  { key: "cargo", label: "บรรทุกของ ใช้ทำงาน", icon: "📦" },
  { key: "people", label: "พาคนเยอะ ผู้สูงอายุ", icon: "👨‍👩‍👧‍👦" },
  { key: "kids", label: "มีเด็กเล็ก", icon: "🧒" },
  { key: "bulky", label: "ขนของใหญ่ สัตว์เลี้ยง จักรยาน", icon: "🐕" },
];
/** backend LIFESTYLE_TH labels (CarDetail.lifestyle_fit is keyed by these) */
const BACKEND_USE_LABEL: Record<string, string> = {
  city: "ขับในเมือง รถติด จอดในที่แคบ",
  long_trips: "ขับทางไกล ต่างจังหวัดบ่อย",
  offroad: "ทางลุย ลูกรัง ขึ้นเขา น้ำท่วม",
  cargo: "บรรทุกของ ใช้ทำงาน",
  people: "พาคนเยอะ ครอบครัวใหญ่ ผู้สูงอายุ",
  kids: "มีเด็กเล็ก",
  bulky: "ขนของใหญ่ สัตว์เลี้ยง จักรยาน อุปกรณ์แคมป์",
};

export const FUEL_CHOICES: { key: string; label: string; icon: string }[] = [
  { key: "petrol", label: "น้ำมันเบนซิน", icon: "⛽" },
  { key: "diesel", label: "ดีเซล", icon: "🛢️" },
  { key: "hybrid", label: "ไฮบริด", icon: "🔋" },
  { key: "ev", label: "ไฟฟ้า EV", icon: "⚡" },
];
export const BODY_CHOICES: { key: string; label: string }[] = [
  { key: "sedan", label: "ซีดาน" },
  { key: "hatchback", label: "แฮทช์แบ็ก" },
  { key: "suv", label: "SUV" },
  { key: "ppv", label: "PPV" },
  { key: "mpv", label: "MPV / รถตู้" },
  { key: "pickup", label: "กระบะ" },
  { key: "coupe", label: "คูเป้ / สปอร์ต" },
];
export const POPULAR_BRANDS = ["Toyota", "Honda", "BYD", "Mazda", "Mitsubishi", "Isuzu", "MG", "Nissan", "Suzuki", "Ford", "GWM", "Mercedes-Benz", "BMW"];

export const DEFAULT_ZONES: Record<Key, Zone> = { budget: 3, lifestyle: 3, design: 1, powertrain: 2, brand: 1 };

/** what the buyer answered, as the UI keeps it (null = skipped / no preference) */
export interface Answers {
  budgetKey: string | null;
  customBudget?: number | null;
  stretch: number;
  uses: string[];
  fuels: string[];
  bodies: string[];
  brands: string[];
  /** can the buyer charge at home or at work? unanswered counts as "not sure" */
  charger?: "yes" | "no" | null;
  /** true when 6 or more people ride regularly, so only 7-seaters fit */
  seats7?: boolean;
}

/** Warning for a car that needs a plug when the buyer has not said they have one. */
export const chargerNote = (charger: Answers["charger"], fuelType?: string) =>
  charger === "yes" ? null
    : fuelType === "ev" ? "🔌 รถไฟฟ้าต้องมีที่ชาร์จประจำ"
      : fuelType === "phev" ? "🔌 PHEV ถ้าไม่ได้ชาร์จจะกินน้ำมันมากกว่าที่ระบุ"
        : null;

export const budgetOf = (key: string | null) => BUDGET_RANGES.find((b) => b.key === key) || null;

/* ------------------------------------------------------------ car facts */
const FUEL_PRICE: Record<string, number> = { petrol: 38, hybrid: 38, diesel: 32 };
const EV_KWH = 6;
export const costPerKm = (c: Pick<CarDetail, "economy" | "economy_unit" | "fuelType">) => {
  if (!c.economy) return null;
  if (c.fuelType === "ev" || c.economy_unit === "km/kWh") return EV_KWH / c.economy;
  return (FUEL_PRICE[c.fuelType] ?? 38) / c.economy;
};
/** rough monthly instalment shown as information only: 25% down, 5 years, 3% flat (same as the backend) */
export const estMonthly = (price: number) => Math.round((price * 0.75 * (1 + 0.03 * 5)) / 60);

export type Status = "ok" | "mid" | "no" | "na";
export interface MatchRow { key: string; icon: string; dim: string; you: string; car: string; status: Status }

const FUEL_NEIGHBOURS: Record<string, string[]> = { petrol: ["diesel", "hybrid"], diesel: ["petrol"], hybrid: ["petrol", "ev"], ev: ["hybrid"] };
const BODY_SIMILAR: Record<string, string[]> = { sedan: ["hatchback", "coupe"], hatchback: ["sedan"], coupe: ["sedan"], suv: ["ppv", "mpv"], ppv: ["suv", "pickup"], mpv: ["suv", "ppv"], pickup: ["ppv"] };
const fitStatus = (f: number | null | undefined): Status => (f == null ? "na" : f >= 0.7 ? "ok" : f >= 0.4 ? "mid" : "no");
const short = (n: number) => (n >= 1000000 ? `${(n / 1000000).toFixed(n % 1000000 ? 2 : 0).replace(/\.?0+$/, "")} ล้าน` : `${Math.round(n / 1000)}K`);

type CarLike = Pick<Result, "price" | "fuelType" | "bodyType" | "brand" | "seats">;

/** one car's facts for one usage, in buyer words (length for tight parking, ground clearance for floods...) */
function useFact(use: string, car: CarLike, d?: CarDetail | null): string {
  if (!d) return "";
  const cargo = d.has_cargo_bed ? "มีกระบะท้าย" : d.cargo_l ? `ท้ายรถ ${d.cargo_l} ลิตร` : "ไม่มีข้อมูลท้ายรถ";
  const cpk = costPerKm(d);
  switch (use) {
    case "city":
      return [d.length_mm ? `ยาว ${(d.length_mm / 1000).toFixed(2)} ม.` : null, cpk ? `ค่า${car.fuelType === "ev" ? "ไฟ" : "น้ำมัน"} ~${cpk.toFixed(1)} บ./กม.` : null].filter(Boolean).join(" · ") || "ไม่มีข้อมูล";
    case "long_trips":
      return [cargo, car.fuelType === "ev" ? "EV ต้องวางแผนชาร์จ" : "เติมน้ำมันได้ทุกปั๊ม"].join(" · ");
    case "offroad":
      return [d.ground_clearance_mm ? `ใต้ท้อง ${d.ground_clearance_mm} มม.` : null, d.drivetrain ? (d.drivetrain === "2WD" ? "ขับ 2 ล้อ" : `ขับ ${d.drivetrain}`) : null].filter(Boolean).join(" · ") || "ไม่มีข้อมูล";
    case "cargo":
    case "bulky":
      return cargo;
    case "people":
      return `${car.seats} ที่นั่ง`;
    case "kids":
      return d.doors ? `${d.doors} ประตู` : `${car.seats} ที่นั่ง`;
    default:
      return "";
  }
}

/**
 * Rows of "คุณบอกว่า … / คันนี้ … / ✓ ~ ✗". Works from a ranked Result (advisor) or only from a CarDetail
 * (compare page, using the saved criteria); detail adds the measured facts.
 */
export function matchRows(a: Answers, car: CarLike, d?: CarDetail | null, r?: Result | null): MatchRow[] {
  const rows: MatchRow[] = [];
  const b = budgetOf(a.budgetKey);
  const maxB = b ? b.max : a.customBudget ?? null;
  if (maxB) {
    const ceiling = maxB * (1 + a.stretch);
    const under = maxB - car.price;
    const label = b ? b.label : `ไม่เกิน ${baht(maxB)} บ.`;
    rows.push({
      key: "budget", icon: "💰", dim: "งบ",
      you: `${label}${a.stretch ? ` (เกินได้ ${Math.round(a.stretch * 100)}%)` : ""}`,
      car: car.price <= maxB
        ? `${baht(car.price)} บ.${under > 0 ? ` · ต่ำกว่างบ ${short(under)}` : " · พอดีงบ"}`
        : `${baht(car.price)} บ. · เกินงบ ${Math.round((100 * -under) / maxB)}%`,
      status: car.price <= maxB ? "ok" : car.price <= ceiling ? "mid" : "no",
    });
  } else {
    rows.push({ key: "budget", icon: "💰", dim: "งบ", you: "ไม่ได้ระบุ", car: `${baht(car.price)} บ.`, status: "na" });
  }

  if (a.uses.length) {
    for (const u of a.uses) {
      const label = USES.find((x) => x.key === u);
      const fit = r
        ? r.lifestyle_detail.find((x) => x.lifestyle === u)?.fit
        : (d?.lifestyle_fit?.[BACKEND_USE_LABEL[u]] ?? (u === "city" ? d?.lifestyle_fit?.["ขับในเมือง รถติด จอดบ่อย"] : undefined));
      rows.push({ key: "use-" + u, icon: label?.icon || "🧳", dim: "การใช้งาน", you: label?.label || u, car: useFact(u, car, d) || (fit != null ? `เหมาะ ${Math.round(fit * 100)}%` : "–"), status: fitStatus(fit) });
    }
  } else {
    rows.push({ key: "use", icon: "🧳", dim: "การใช้งาน", you: "ไม่ได้ระบุ", car: "–", status: "na" });
  }

  const fuels = a.fuels.filter((f) => f !== "any");
  rows.push({
    key: "fuel", icon: "🔌", dim: "ขุมพลัง",
    you: fuels.length ? fuels.map((f) => FUEL_TH[f] || f).join(" / ") : "อะไรก็ได้",
    car: FUEL_TH[car.fuelType] || car.fuelType,
    status: !fuels.length ? "na" : fuels.includes(car.fuelType) ? "ok" : fuels.some((f) => FUEL_NEIGHBOURS[f]?.includes(car.fuelType)) ? "mid" : "no",
  });

  rows.push({
    key: "body", icon: "🚗", dim: "ทรงรถ",
    you: a.bodies.length ? a.bodies.map((x) => BODY_TH[x] || x).join(" / ") : "ทรงไหนก็ได้",
    car: BODY_TH[car.bodyType] || car.bodyType,
    status: !a.bodies.length ? "na" : a.bodies.includes(car.bodyType) ? "ok" : a.bodies.some((x) => BODY_SIMILAR[x]?.includes(car.bodyType)) ? "mid" : "no",
  });

  rows.push({
    key: "brand", icon: "🏷️", dim: "แบรนด์",
    you: a.brands.length ? a.brands.join(", ") : "ไม่ยึดติด",
    car: car.brand,
    status: !a.brands.length ? "na" : a.brands.some((x) => x.toLowerCase() === car.brand.toLowerCase()) ? "ok" : "no",
  });
  return rows;
}

/** Plug-in and range-extender cars rated in km/kWh: their running cost counts no fuel at all. */
export const electricOnly = (fuelType?: string, unit?: string | null) => unit === "km/kWh" && fuelType !== "ev";
export const ELECTRIC_ONLY_NOTE = "คิดเฉพาะตอนวิ่งด้วยไฟ ไม่รวมน้ำมัน";

export interface SpecTile { key: string; label: string; value: string; sub?: string; est?: boolean }

/** the specs buyers compare at a showroom, each marked when the value is an estimate */
export function buyerSpecs(car: CarLike, d?: CarDetail | null, annual?: { total: number } | null): SpecTile[] {
  const est = new Set(d?.estimated || []);
  const tiles: SpecTile[] = [
    { key: "price", label: "ราคาเริ่มต้น", value: `${baht(car.price)} บ.` },
  ];
  const yearly = annual?.total ?? d?.annual_cost?.total;
  if (yearly) tiles.push({ key: "run", label: "ค่าใช้รถต่อปี", value: `~${baht(yearly)} บ.`, sub: electricOnly(car.fuelType, d?.economy_unit) ? ELECTRIC_ONLY_NOTE : "พลังงาน + บำรุงรักษา", est: true });
  if (d) {
    if (d.economy) tiles.push({ key: "eco", label: car.fuelType === "ev" ? "ใช้ไฟ" : "อัตราสิ้นเปลือง", value: `${d.economy} ${d.economy_unit === "km/kWh" ? "กม./kWh" : "กม./ลิตร"}`, est: est.has("economy") });
    tiles.push({ key: "hp", label: "กำลัง", value: `${d.horsepower} แรงม้า`, sub: d.transmission || undefined });
    tiles.push({ key: "space", label: "ที่นั่ง · ท้ายรถ", value: `${car.seats} ที่ · ${d.has_cargo_bed ? "กระบะ" : d.cargo_l ? `${d.cargo_l} ล.` : "–"}`, est: est.has("cargo_l") });
    if (d.ground_clearance_mm) tiles.push({ key: "gc", label: "ใต้ท้องรถ", value: `${d.ground_clearance_mm} มม.`, sub: d.drivetrain || undefined, est: est.has("ground_clearance_mm") });
    const stars = d.crash_stars;
    const iihs = d.crash_tests?.find((t) => t.rating);
    tiles.push({
      key: "safe",
      label: "ความปลอดภัย",
      value: stars != null ? `${"★".repeat(stars)}${"☆".repeat(5 - stars)}` : (iihs?.rating ? `🏆 ${iihs.rating}` : "ยังไม่มีผลชน"),
      sub: `${d.crash_test?.program ? d.crash_test.program + " · " : iihs ? iihs.program + " · " : ""}ถุงลม ${d.airbags} ใบ`,
    });
    tiles.push({ key: "warranty", label: "รับประกัน", value: `${d.warrantyYears} ปี`, sub: d.warrantyKm ? `${baht(d.warrantyKm)} กม.` : undefined });
  }
  return tiles;
}

/** A family with a young child should hear that a car has no published crash test (low stars have their own warning). */
export function kidsCrashNote(uses: string[], d?: CarDetail | null): string | null {
  if (!uses.includes("kids") || !d) return null;
  if (d.crash_stars != null || d.crash_tests?.length) return null;
  return "⚠️ ยังไม่มีผลทดสอบชน (มีเด็กเล็ก ควรตรวจสอบก่อนซื้อ)";
}

export const STATUS_ICON: Record<Status, string> = { ok: "✓", mid: "~", no: "✗", na: "–" };
export const STATUS_TH: Record<Status, string> = { ok: "ตรง", mid: "ใกล้เคียง", no: "ไม่ตรง", na: "ไม่ได้ระบุ" };

/** criteria object the advisor saves for the compare / car pages, plus the UI-only answers */
// eslint-disable-next-line @typescript-eslint/no-explicit-any
export function answersFromCriteria(c: any): Answers | null {
  if (!c) return null;
  if (c._ui?.answers) return c._ui.answers as Answers;
  const useRange = c.budget_min != null;
  const b = useRange ? BUDGET_RANGES.find((x) => x.max === c.budget) : null;
  const hasCustom = c.budget && c.budget < NO_BUDGET && !b;
  return {
    budgetKey: b ? b.key : null,
    customBudget: hasCustom ? Number(c.budget) : null,
    stretch: c.budget_stretch ?? 0.15,
    uses: c.lifestyles || [],
    fuels: c.fuel_preferred || [],
    bodies: c.body_preferred || [],
    brands: c.brand_preferred || [],
  };
}
