"use client";

import { electricOnly, ELECTRIC_ONLY_NOTE } from "../lib/trackback";
import React, { useEffect, useMemo, useState } from "react";
import { crashLabel, Stars } from "./Site";
import {
  ADAS_TH, NOT_VERIFIED, unv, baht, BODY_TH, CarDetail, CarSummary, CompareExplainResponse,
  formatMissingFeature, FUEL_TH, getJSON, Result,
} from "../lib/api";

export interface FlowCompareItem {
  id: number;
  base: CarSummary | Result | CarDetail;
  r: Result | null;
  d: CarDetail | null;
  ac: CompareExplainResponse["cars"][number] | null;
}

interface ReviewPayload {
  found: boolean;
  count?: number;
  last_year?: number;
  search_url: string;
  themes: { key: string; label: string; count: number }[];
  threads: { id: string; title: string; date?: string; when?: string; comments?: number; url: string }[];
}

type SpecRow = {
  key: string;
  label: string;
  render: (x: FlowCompareItem) => React.ReactNode;
  diffVal?: (x: FlowCompareItem) => string;
  best?: "min" | "max";
  numVal?: (x: FlowCompareItem) => number | null | undefined;
  est?: (x: FlowCompareItem) => boolean;
};

export function FlowCompareDetails({
  items,
  uses = [],
}: {
  items: FlowCompareItem[];
  uses?: string[];
}) {
  const [diffOnly, setDiffOnly] = useState(false);
  const [reviews, setReviews] = useState<Record<number, ReviewPayload>>({});

  const idsKey = items.map((x) => x.id).join(",");
  useEffect(() => {
    items.filter((x) => !reviews[x.id]).forEach((x) => {
      getJSON<ReviewPayload>(`/api/v2/cars/${x.id}/reviews`)
        .then((res) => setReviews((m) => ({ ...m, [x.id]: res })))
        .catch(() => setReviews((m) => ({ ...m, [x.id]: { found: false, search_url: `https://pantip.com/search?q=${encodeURIComponent(x.base.name)}`, themes: [], threads: [] } })));
    });
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [idsKey]);

  const anyEv = items.some((x) => x.base.fuelType === "ev");
  const isCityBuyer = uses.includes("city");

  const groups = useMemo<{ id: string; title: string; rows: SpecRow[] }[]>(() => {
    const estSet = (x: FlowCompareItem) => new Set(x.d?.estimated || x.r?.estimated_fields || []);
    const yearlyTotal = (x: FlowCompareItem) => x.ac?.annual_cost_total ?? x.d?.annual_cost?.total ?? x.r?.annual_cost?.total ?? null;
    const fuelTypeOf = (x: FlowCompareItem) => x.base.fuelType;

    const costRows: SpecRow[] = [
      {
        key: "price",
        label: "ราคาขายเริ่มต้น",
        best: "min",
        numVal: (x) => x.base.price,
        diffVal: (x) => String(x.base.price),
        render: (x) => <b className="num">{baht(x.base.price)} บ.</b>,
      },
      {
        key: "energy_yr",
        label: "ค่าพลังงาน (น้ำมัน/ไฟ) ต่อปี",
        best: "min",
        numVal: (x) => x.d?.annual_cost?.energy ?? x.r?.annual_cost?.energy,
        diffVal: (x) => String(x.d?.annual_cost?.energy ?? x.r?.annual_cost?.energy ?? ""),
        render: (x) => {
          const e = x.d?.annual_cost?.energy ?? x.r?.annual_cost?.energy;
          return <span className="num">{e != null ? `~${baht(e)} บ./ปี` : "ไม่มีข้อมูล"}</span>;
        },
      },
      {
        key: "maint_5y",
        label: "ค่าบำรุงรักษา 5 ปี (ประมาณ)",
        best: "min",
        numVal: (x) => x.d?.maintenance_5y_thb,
        diffVal: (x) => String(x.d?.maintenance_5y_thb ?? ""),
        est: (x) => estSet(x).has("maintenance_5y_thb"),
        render: (x) => {
          const m = x.d?.maintenance_5y_thb;
          return <span className="num">{m != null ? `${baht(m)} บ.` : "กำลังโหลด/ไม่มีข้อมูล"}</span>;
        },
      },
      {
        key: "total_yr",
        label: "รวมค่าใช้รถต่อปี (พลังงาน + ซ่อมบำรุง)",
        best: "min",
        numVal: yearlyTotal,
        diffVal: (x) => String(yearlyTotal(x) ?? ""),
        render: (x) => {
          const t = yearlyTotal(x);
          return (
            <>
              <b className="num">{t != null ? `~${baht(t)} บ./ปี` : "ไม่มีข้อมูล"}</b>
              {t != null && electricOnly(x.d?.fuelType, x.d?.economy_unit) && <small> ({ELECTRIC_ONLY_NOTE})</small>}
            </>
          );
        },
      },
      {
        key: "total_5y",
        label: "รวมค่าใช้รถ 5 ปี (พลังงาน + ซ่อมบำรุง)",
        best: "min",
        numVal: (x) => {
          const t = yearlyTotal(x);
          return t != null ? t * 5 : null;
        },
        diffVal: (x) => {
          const t = yearlyTotal(x);
          return t != null ? String(t * 5) : "";
        },
        render: (x) => {
          const t = yearlyTotal(x);
          return <b className="num">{t != null ? `~${baht(t * 5)} บ.` : "ไม่มีข้อมูล"}</b>;
        },
      },
      {
        key: "eco",
        label: "อัตราสิ้นเปลือง",
        est: (x) => estSet(x).has("economy"),
        diffVal: (x) => String(x.d?.economy ?? x.r?.economy ?? x.d?.consumption ?? x.r?.consumption ?? ""),
        render: (x) => {
          const eco = x.d?.economy ?? x.r?.economy;
          const unit = (x.d?.economy_unit ?? x.r?.economy_unit) === "km/kWh" ? "กม./kWh" : "กม./ลิตร";
          return eco ? `${eco} ${unit}` : (x.d?.consumption ?? x.r?.consumption ?? "ไม่มีข้อมูล");
        },
      },
    ];
    if (anyEv) {
      costRows.push({
        key: "ev_range",
        label: "ระยะวิ่ง EV ต่อการชาร์จ",
        diffVal: (x) => (fuelTypeOf(x) === "ev" ? String(x.r?.ev_range_km ?? "") : "oil"),
        render: (x) => {
          if (fuelTypeOf(x) !== "ev") return <span className="mut">เติมน้ำมันทุกปั๊ม</span>;
          const km = x.r?.ev_range_km;
          return km ? `${baht(km)} กม.` : (x.d?.consumption || "ดูในสเปก");
        },
      });
    }

    const bodyRows: SpecRow[] = [
      {
        key: "body_doors",
        label: "ตัวถัง · จำนวนประตู",
        diffVal: (x) => `${x.base.bodyType}|${x.d?.doors ?? ""}`,
        render: (x) => `${BODY_TH[x.base.bodyType] || x.base.bodyType}${x.d?.doors ? ` · ${x.d.doors} ประตู` : ""}`,
      },
      {
        key: "len",
        label: "ความยาวตัวรถ (เทียบซองจอด 5 ม.)",
        best: isCityBuyer ? "min" : undefined,
        numVal: (x) => x.d?.length_mm ?? x.r?.length_mm,
        est: (x) => estSet(x).has("length_mm"),
        diffVal: (x) => String(x.d?.length_mm ?? x.r?.length_mm ?? ""),
        render: (x) => {
          const len = x.d?.length_mm ?? x.r?.length_mm;
          if (!len) return "ไม่มีข้อมูล";
          const spare = ((5000 - len) / 1000).toFixed(2);
          return `${(len / 1000).toFixed(2)} ม. (${Number(spare) >= 0 ? `เหลือ ${spare} ม.` : "ยาวกว่าซอง 5 ม."})`;
        },
      },
      {
        key: "gc",
        label: "ความสูงใต้ท้องรถ",
        best: "max",
        numVal: (x) => x.d?.ground_clearance_mm ?? x.r?.ground_clearance_mm,
        est: (x) => estSet(x).has("ground_clearance_mm"),
        diffVal: (x) => String(x.d?.ground_clearance_mm ?? x.r?.ground_clearance_mm ?? ""),
        render: (x) => {
          const gc = x.d?.ground_clearance_mm ?? x.r?.ground_clearance_mm;
          return gc ? `${gc} มม.` : "ไม่มีข้อมูล";
        },
      },
      {
        key: "drivetrain",
        label: "ระบบขับเคลื่อน",
        est: (x) => estSet(x).has("drivetrain"),
        diffVal: (x) => x.d?.drivetrain ?? x.r?.drivetrain ?? "",
        render: (x) => x.d?.drivetrain ?? x.r?.drivetrain ?? "ไม่มีข้อมูล",
      },
      {
        key: "seats_boot",
        label: "ที่นั่ง · ความจุท้ายรถ",
        best: "max",
        numVal: (x) => ((x.d?.has_cargo_bed ?? x.r?.has_cargo_bed) ? null : (x.d?.cargo_l ?? x.r?.cargo_l)),
        est: (x) => estSet(x).has("cargo_l"),
        diffVal: (x) => `${x.base.seats}|${(x.d?.has_cargo_bed ?? x.r?.has_cargo_bed) ? "bed" : (x.d?.cargo_l ?? x.r?.cargo_l ?? "")}`,
        render: (x) => {
          const bed = x.d?.has_cargo_bed ?? x.r?.has_cargo_bed;
          const cargo = x.d?.cargo_l ?? x.r?.cargo_l;
          return `${x.base.seats} ที่นั่ง · ${bed ? "กระบะท้าย" : cargo ? `${cargo} ลิตร` : "–"}`;
        },
      },
      {
        key: "hp",
        label: "พละกำลัง · เกียร์",
        best: "max",
        numVal: (x) => (unv(x.base, "horsepower") ? null : x.base.horsepower),
        diffVal: (x) => `${unv(x.base, "horsepower") ? "?" : x.base.horsepower}|${x.d?.transmission ?? ""}`,
        render: (x) => `${unv(x.base, "horsepower") ? `แรงม้า${NOT_VERIFIED}` : `${x.base.horsepower} แรงม้า`}${x.d?.transmission ? ` · ${x.d.transmission}` : ""}`,
      },
    ];

    const safetyRows: SpecRow[] = [
      {
        key: "crash",
        label: "ผลทดสอบการชน (แยกตามสถาบัน)",
        diffVal: (x) => {
          const tests = x.d?.crash_tests || x.r?.crash_tests || (x.base.crash_test ? [x.base.crash_test] : []);
          return tests.map((t) => `${t.program}:${t.stars ?? t.rating ?? ""}`).join("|") || "none";
        },
        render: (x) => {
          const tests = x.d?.crash_tests?.length ? x.d.crash_tests : (x.r?.crash_tests?.length ? x.r.crash_tests : (x.base.crash_test ? [x.base.crash_test] : []));
          if (!tests.length) return <span className="mut">ยังไม่มีผลทดสอบสาธารณะ</span>;
          return (
            <div className="fcmp-crash">
              {tests.map((t) => (
                <div key={`${t.program}-${t.year}`} className="fcmp-ce">
                  {t.stars != null ? <Stars n={t.stars} program={t.program} /> : t.rating ? <span className="fcmp-aw">🏆 {t.rating}</span> : null}
                  <small>{crashLabel(t)}</small>
                </div>
              ))}
            </div>
          );
        },
      },
      {
        key: "airbags",
        label: "ถุงลมนิรภัย",
        best: "max",
        numVal: (x) => (unv(x.base, "airbags") ? null : x.base.airbags),
        diffVal: (x) => (unv(x.base, "airbags") ? "?" : String(x.base.airbags)),
        render: (x) => (unv(x.base, "airbags") ? NOT_VERIFIED : `${x.base.airbags} ใบ`),
      },
      ...Object.entries(ADAS_TH).map(([k, label]): SpecRow => ({
        key: `adas_${k}`,
        label,
        diffVal: (x) => {
          if (!x.d) return "loading";
          const v = x.d.adas?.[k];
          return v == null || (!v && x.d.estimated?.includes("adas")) ? "?" : v ? "1" : "0";
        },
        render: (x) => {
          if (!x.d) return <span className="mut">กำลังโหลด…</span>;
          const has = x.d.adas?.[k];
          const est = !!x.d.estimated?.includes("adas");
          // an unverified estimate is not proof the car lacks it
          if (has == null || (!has && est)) return <span className="mut">{NOT_VERIFIED}</span>;
          return has ? <span className="fcmp-yes">✓ มี{est ? " (ค่าประมาณ)" : ""}</span> : <span className="fcmp-no">– ไม่มี</span>;
        },
      })),
    ];

    const afterRows: SpecRow[] = [
      {
        key: "warranty",
        label: "รับประกันตัวรถ",
        best: "max",
        numVal: (x) => (unv(x.base, "warranty") ? null : x.base.warrantyYears),
        diffVal: (x) => (unv(x.base, "warranty") ? "?" : `${x.base.warrantyYears}|${x.base.warrantyKm ?? ""}`),
        render: (x) => unv(x.base, "warranty") ? NOT_VERIFIED : `${x.base.warrantyYears} ปี${x.base.warrantyKm && x.base.warrantyKm < 999999 ? ` / ${baht(x.base.warrantyKm)} กม.` : ""}`,
      },
      {
        key: "reg",
        label: "ยอดจดทะเบียนแบรนด์ในไทย (ปี 69)",
        best: "max",
        numVal: (x) => x.d?.aftersales?.registrations ?? x.r?.aftersales_registrations,
        diffVal: (x) => String(x.d?.aftersales?.registrations ?? x.r?.aftersales_registrations ?? ""),
        render: (x) => {
          const reg = x.d?.aftersales?.registrations ?? x.r?.aftersales_registrations;
          return <span className="num">{reg ? `${baht(reg)} คัน` : "ไม่มีข้อมูล"}</span>;
        },
      },
      {
        key: "pros",
        label: "จุดเด่นของรถรุ่นนี้",
        diffVal: (x) => (x.d?.features_has || []).join("|"),
        render: (x) => {
          const hs = x.d?.features_has || [];
          if (!x.d) return <span className="mut">กำลังโหลด…</span>;
          if (!hs.length) return <span className="mut">–</span>;
          return <ul className="fcmp-ul">{hs.slice(0, 4).map((f) => <li key={f}>✓ {f}</li>)}</ul>;
        },
      },
      {
        key: "cons",
        label: "ข้อจำกัด / จุดต้องเช็กก่อนซื้อ",
        diffVal: (x) => `${x.r?.safety_warning || ""}|${(x.d?.features_missing || []).join("|")}`,
        render: (x) => {
          const warn = x.r?.safety_warning || x.d?.safety_warning;
          const miss = x.d?.features_missing || [];
          if (!x.d) return <span className="mut">กำลังโหลด…</span>;
          if (!warn && !miss.length) return <span className="mut">ไม่มีข้อจำกัดเด่นชัด</span>;
          return (
            <ul className="fcmp-ul warn">
              {warn && <li>⚠ {warn}</li>}
              {miss.slice(0, 3).map((f) => <li key={f}>• {formatMissingFeature(f)}</li>)}
            </ul>
          );
        },
      },
    ];

    return [
      { id: "cost", title: "💰 ราคาและค่าใช้จ่ายจริงในการใช้รถ (ไม่รวมค่าผ่อน)", rows: costRows },
      { id: "body", title: "🚗 มิติตัวรถ พื้นที่ใช้งาน และสมรรถนะ", rows: bodyRows },
      { id: "safety", title: "🛡 ความปลอดภัยและระบบช่วยขับ (ADAS)", rows: safetyRows },
      { id: "after", title: "🔧 ความอุ่นใจหลังซื้อ จุดเด่น และข้อควรระวัง", rows: afterRows },
    ];
  }, [anyEv, isCityBuyer]);

  const isDiff = (row: SpecRow) => {
    if (!row.diffVal || items.length < 2) return true;
    return new Set(items.map((x) => row.diffVal!(x))).size > 1;
  };

  const diffCount = groups.reduce((acc, g) => acc + g.rows.filter(isDiff).length, 0);

  const bestIndices = (row: SpecRow) => {
    if (!row.best || !row.numVal || items.length < 2) return new Set<number>();
    const vals = items.map((x) => row.numVal!(x));
    const known = vals.filter((v): v is number => typeof v === "number");
    if (known.length < 2 || new Set(known).size === 1) return new Set<number>();
    const target = row.best === "min" ? Math.min(...known) : Math.max(...known);
    return new Set(vals.map((v, i) => (v === target ? i : -1)).filter((i) => i >= 0));
  };

  return (
    <div className="fcmp-details">
      <div className="fcmp-bar">
        <div>
          <h3>เปรียบเทียบรายละเอียดช่วยตัดสินใจ ({items.length} รุ่น)</h3>
          <p className="tiny">ค่าใช้จ่ายจริงรายปี, มิติพื้นที่, ความปลอดภัยครบทุกสถาบัน, ความอุ่นใจหลังซื้อ และเสียงผู้ใช้ Pantip</p>
        </div>
        <label className="fcmp-diff">
          <input type="checkbox" checked={diffOnly} onChange={(e) => setDiffOnly(e.target.checked)} />
          <span>แสดงเฉพาะจุดที่ต่างกัน ({diffCount})</span>
        </label>
      </div>

      {groups.map((g) => {
        const visibleRows = diffOnly ? g.rows.filter(isDiff) : g.rows;
        if (visibleRows.length === 0) return null;
        return (
          <div key={g.id} className="cmp3-panel">
            <h3>{g.title}</h3>
            <div className="cmp3-tscroll">
              <table className="fcmp-tbl">
                <thead>
                  <tr>
                    <th>รายการเปรียบเทียบ</th>
                    {items.map((x) => <th key={x.id}>{x.base.name}</th>)}
                  </tr>
                </thead>
                <tbody>
                  {visibleRows.map((row) => {
                    const winners = bestIndices(row);
                    return (
                      <tr key={row.key}>
                        <td className="fcmp-lbl">{row.label}</td>
                        {items.map((x, idx) => {
                          const win = winners.has(idx);
                          const isEst = row.est?.(x) ?? false;
                          return (
                            <td key={x.id} className={win ? "fcmp-best" : ""}>
                              <div className="fcmp-val">
                                {row.render(x)}
                                {win && <span className="fcmp-pill">เด่นสุด</span>}
                                {isEst && <span className="fcmp-est" title="ค่าประมาณจากข้อมูลที่มี">ประมาณ</span>}
                              </div>
                            </td>
                          );
                        })}
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </div>
          </div>
        );
      })}

      {/* 5. Real Owner Voices from Pantip Side-by-Side */}
      <div className="cmp3-panel">
        <h3>💬 เสียงผู้ใช้จริงจาก Pantip ข้างกัน</h3>
        <div className="fcmp-revgrid" style={{ ["--cn" as string]: items.length }}>
          {items.map(({ id, base }) => {
            const rv = reviews[id];
            return (
              <div key={id} className="fcmp-revcard">
                <div className="fcmp-revhead">
                  <b>{base.name}</b>
                  {rv?.found && <span className="fcmp-cnt">{rv.count} กระทู้</span>}
                </div>
                {!rv ? (
                  <p className="tiny">กำลังโหลดกระทู้ Pantip…</p>
                ) : !rv.found ? (
                  <p className="tiny">ยังไม่พบแท็กเฉพาะรุ่นในฐานข้อมูล Pantip · ลองค้นหาเพิ่มเติมด้านล่าง</p>
                ) : (
                  <>
                    {rv.themes.length > 0 && (
                      <div className="fcmp-themes">
                        {rv.themes.slice(0, 3).map((t) => (
                          <span key={t.key} className="fcmp-th">{t.label} ({t.count})</span>
                        ))}
                      </div>
                    )}
                    {rv.threads.length > 0 && (
                      <ul className="fcmp-ths">
                        {rv.threads.slice(0, 2).map((th) => (
                          <li key={th.id}>
                            <a href={th.url} target="_blank" rel="noopener noreferrer">{th.title} ↗</a>
                          </li>
                        ))}
                      </ul>
                    )}
                  </>
                )}
                <a
                  href={rv?.search_url || `https://pantip.com/search?q=${encodeURIComponent(base.name)}`}
                  target="_blank"
                  rel="noopener noreferrer"
                  className="fcmp-pall"
                >
                  ดูกระทู้ {base.name} บน Pantip ↗
                </a>
              </div>
            );
          })}
        </div>
      </div>

      <style jsx global>{`
        .fcmp-details { margin-top: 16px; display: grid; gap: 14px; }
        .fcmp-bar { background: #fff; border: 1px solid #E6E8EF; border-radius: 18px; padding: 14px 16px; display: flex; justify-content: space-between; align-items: center; gap: 10px; flex-wrap: wrap; }
        .fcmp-bar h3 { margin: 0; font-size: 16px; color: #171717; }
        .fcmp-diff { display: inline-flex; align-items: center; gap: 8px; font-size: 13.5px; font-weight: 700; color: #171717; background: #F0FAFB; padding: 7px 14px; border-radius: 999px; cursor: pointer; user-select: none; }
        .fcmp-diff input { accent-color: #171717; width: 16px; height: 16px; cursor: pointer; }
        .fcmp-tbl { width: 100%; border-collapse: collapse; font-size: 13.5px; min-width: 560px; }
        .fcmp-tbl th { text-align: left; font-size: 12.5px; color: #64748B; font-weight: 700; padding: 8px 10px; border-bottom: 1.5px solid #E6E8EF; }
        .fcmp-tbl td { padding: 9px 10px; border-top: 1px solid #F0F1F5; vertical-align: top; }
        .fcmp-lbl { font-weight: 600; color: #171717; width: 220px; }
        .fcmp-best { background: #F5FCFC; }
        .fcmp-val { display: flex; flex-wrap: wrap; align-items: center; gap: 6px; }
        .fcmp-pill { font-size: 10.5px; font-weight: 800; background: #171717; color: #fff; padding: 1px 7px; border-radius: 999px; }
        .fcmp-est { font-size: 10.5px; font-weight: 700; background: #FCEFD6; color: #8A5D00; padding: 1px 6px; border-radius: 6px; }
        .fcmp-yes { font-size: 12.5px; font-weight: 700; background: #DDF5EC; color: #0F9D74; padding: 2px 9px; border-radius: 999px; }
        .fcmp-no { font-size: 12.5px; color: #64748B; }
        .fcmp-mut, .fcmp-details .mut { color: #64748B; }
        .fcmp-crash { display: grid; gap: 4px; }
        .fcmp-ce { display: grid; gap: 1px; }
        .fcmp-aw { font-size: 11.5px; font-weight: 700; color: #171717; }
        .fcmp-ul { margin: 0; padding-left: 16px; display: grid; gap: 3px; font-size: 12.5px; }
        .fcmp-ul.warn { color: #7A5200; }
        .fcmp-revgrid { display: grid; grid-template-columns: repeat(var(--cn, 3), minmax(0, 1fr)); gap: 12px; }
        @media (max-width: 860px) { .fcmp-revgrid { grid-template-columns: 1fr; } }
        .fcmp-revcard { background: #FAFBFE; border: 1px solid #E6E8EF; border-radius: 14px; padding: 12px 14px; display: flex; flex-direction: column; gap: 8px; }
        .fcmp-revhead { display: flex; justify-content: space-between; align-items: center; gap: 6px; }
        .fcmp-cnt { font-size: 11.5px; font-weight: 700; background: #F0FAFB; color: #171717; padding: 2px 8px; border-radius: 999px; }
        .fcmp-themes { display: flex; flex-wrap: wrap; gap: 4px; }
        .fcmp-th { font-size: 11.5px; background: #fff; border: 1px solid #E6E8EF; border-radius: 999px; padding: 2px 8px; color: #171717; }
        .fcmp-ths { margin: 0; padding-left: 16px; display: grid; gap: 4px; font-size: 12.5px; }
        .fcmp-ths a { color: #171717; text-decoration: none; }
        .fcmp-ths a:hover { color: #171717; text-decoration: underline; }
        .fcmp-pall { margin-top: auto; font-size: 12.5px; font-weight: 700; color: #171717; text-decoration: none; }
      `}</style>
    </div>
  );
}
