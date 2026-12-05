"use client";

import Link from "next/link";
import React, { useEffect, useMemo, useState } from "react";
import { CarPhoto, crashLabel, PhotoCredit, Stars, useCatalogue } from "../components/Site";
import { ADAS_TH, baht, BODY_TH, CarDetail, COMPARE_MAX, FUEL_TH, getJSON, useCompare } from "../lib/api";

type Row = {
  label: string;
  get: (c: CarDetail) => number | string | null | undefined | React.ReactNode;
  best?: "min" | "max";
  value?: (c: CarDetail) => number | null | undefined;
  differenceKey?: (c: CarDetail) => string;
  est?: string;
};

const ROWS: { group: string; rows: Row[] }[] = [
  {
    group: "ราคา ขนาด และขุมพลัง",
    rows: [
      { label: "ราคาเริ่มต้น", get: (c) => `${baht(c.price)} บาท`, best: "min", value: (c) => c.price },
      { label: "ขุมพลัง", get: (c) => FUEL_TH[c.fuelType] || c.fuelType },
      { label: "ความยาวตัวรถ", get: (c) => c.length_mm ? `${baht(c.length_mm)} มม.` : null, est: "length_mm" },
      { label: "ที่นั่ง", get: (c) => `${c.seats}`, best: "max", value: (c) => c.seats },
      { label: "ประเภทตัวถัง", get: (c) => BODY_TH[c.bodyType] || c.bodyType },
    ],
  },
  {
    group: "ค่าใช้จ่ายและการรับประกัน",
    rows: [
      { label: "ค่าใช้จ่ายต่อปี", get: (c) => (c.annual_cost ? `~${baht(c.annual_cost.total)} บาท` : null), best: "min", value: (c) => c.annual_cost?.total },
      { label: "ค่าบำรุงรักษา 5 ปี", get: (c) => (c.maintenance_5y_thb ? `${baht(c.maintenance_5y_thb)} บาท` : null), best: "min", value: (c) => c.maintenance_5y_thb, est: "maintenance_5y_thb" },
      { label: "อัตราสิ้นเปลือง", get: (c) => (c.economy ? `${c.economy} ${c.economy_unit === "km/kWh" ? "กม./kWh" : "กม./ลิตร"}` : c.consumption), est: "economy" },
      { label: "รับประกัน", get: (c) => `${c.warrantyYears} ปี`, best: "max", value: (c) => c.warrantyYears },
      { label: "รถแบรนด์นี้ที่จดทะเบียนในไทย (ม.ค.–ต.ค. 69)", get: (c) => (c.aftersales?.registrations ? `${baht(c.aftersales.registrations)} คัน` : null), best: "max", value: (c) => c.aftersales?.registrations },
    ],
  },
  {
    group: "ตัวรถ",
    rows: [
      { label: "กำลัง", get: (c) => `${c.horsepower} แรงม้า`, best: "max", value: (c) => c.horsepower },
      { label: "ความจุท้ายรถ", get: (c) => (c.has_cargo_bed ? "กระบะท้าย" : c.cargo_l ? `${c.cargo_l} ลิตร` : null), best: "max", value: (c) => (c.has_cargo_bed ? null : c.cargo_l), est: "cargo_l" },
      { label: "ความสูงใต้ท้อง", get: (c) => (c.ground_clearance_mm ? `${c.ground_clearance_mm} มม.` : null), best: "max", value: (c) => c.ground_clearance_mm, est: "ground_clearance_mm" },
      { label: "ระบบขับเคลื่อน", get: (c) => c.drivetrain, est: "drivetrain" },
    ],
  },
  {
    group: "ความปลอดภัย",
    rows: [
      { label: "ผลทดสอบชน", get: (c) => <><Stars n={c.crash_stars} program={c.crash_test?.program} />{c.crash_test && <span className="muted small"> {crashLabel(c.crash_test)}</span>}</>, best: "max", value: (c) => c.crash_stars, differenceKey: (c) => `${c.crash_stars ?? ""} ${crashLabel(c.crash_test)}` },
      { label: "ถุงลมนิรภัย", get: (c) => `${c.airbags} ใบ`, best: "max", value: (c) => c.airbags },
      ...Object.entries(ADAS_TH).map(([k, label]): Row => ({
        label,
        get: (c) => { const v = c.adas?.[k]; return v ? "✓ มี" : v === false ? "– ไม่มี" : null; },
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

const PRESET_PAIRS: { title: string; subtitle: string; ids: number[] }[] = [
  { title: "⚡ EV ยอดฮิตงบ 5–8 แสน", subtitle: "BYD Dolphin · BYD Atto 3 · GAC Aion Y", ids: [82, 83, 96] },
  { title: "🔋 SUV ไฮบริดยอดนิยม", subtitle: "Corolla Cross Hybrid · HR-V e:HEV · Haval Jolion", ids: [6, 29, 89] },
  { title: "🚗 อีโคคาร์คันแรก 5–6 แสน", subtitle: "Toyota Yaris Ativ · Honda City · Nissan Almera", ids: [1, 22, 46] },
  { title: "🏔️ PPV 7 ที่นั่งสายลุย", subtitle: "Toyota Fortuner · Isuzu MU-X · Mitsubishi Pajero", ids: [12, 55, 193] },
];

export default function Compare() {
  const cmp = useCompare();
  const { cars: catalogue, err: catalogueError } = useCatalogue();
  const [ids, setIds] = useState<number[] | null>(null);
  const [cars, setCars] = useState<Record<number, CarDetail>>({});
  const [query, setQuery] = useState("");
  const [searchOpen, setSearchOpen] = useState(false);
  const [angle, setAngle] = useState<AngleKey>("front34");
  const [differencesOnly, setDifferencesOnly] = useState(false);
  const [failed, setFailed] = useState<Record<number, boolean>>({});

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
        .catch(() => setFailed((m) => ({ ...m, [id]: true }))));
    if (ids) window.history.replaceState(null, "", ids.length ? `/compare?ids=${ids.join(",")}` : "/compare");
  }, [ids]); // eslint-disable-line react-hooks/exhaustive-deps

  const list = (ids || []).map((id) => cars[id]).filter(Boolean);
  const hasStudioAngles = list.some((c) => Boolean(c.photo.angles));
  const options = useMemo(() => {
    const term = query.trim().toLowerCase();
    const terms = term ? term.split(/\s+/) : [];
    return (catalogue || []).filter((c) =>
      !(ids || []).includes(c.id) &&
      (terms.length === 0 || terms.every((t) => `${c.brand} ${c.name}`.toLowerCase().includes(t))));
  }, [catalogue, ids, query]);
  const dropdownOptions = options.slice(0, 8);
  const remainingSlots = COMPARE_MAX - (ids || []).length;
  const visibleGroups = differencesOnly && list.length > 1
    ? ROWS.map((group) => ({
      ...group,
      rows: group.rows.filter((row) => new Set(list.map((car) => row.differenceKey ? row.differenceKey(car) : row.get(car) ?? null)).size > 1),
    })).filter((group) => group.rows.length > 0)
    : ROWS;

  const bestIdx = (r: Row) => {
    if (!r.best || !r.value || list.length < 2) return new Set<number>();
    const vals = list.map((c) => r.value!(c));
    const known = vals.filter((v): v is number => typeof v === "number");
    if (known.length < 2 || new Set(known).size === 1) return new Set<number>();
    const target = r.best === "min" ? Math.min(...known) : Math.max(...known);
    return new Set(vals.map((v, i) => (v === target ? i : -1)).filter((i) => i >= 0));
  };

  return (
    <div className="wrap page cmp">
      <h1 className="page-title">เทียบรถ</h1>
      <p className="page-lede">ดูราคา ขนาด ขุมพลัง และค่าใช้จ่ายของรถได้สูงสุด {COMPARE_MAX} คันในตารางเดียว</p>

      {ids !== null && ids.length === 0 && (
        <div className="panel empty">
          <p className="h3">ยังไม่ได้เลือกรถมาเทียบ</p>
          <p className="muted">พิมพ์ค้นหารถด้านล่าง หรือลองกดคู่เทียบยอดนิยมในไทยเพื่อดูตารางทันที</p>
          <div className="preset-grid">
            {PRESET_PAIRS.map((p) => (
              <button key={p.title} type="button" className="preset-card" onClick={() => cmp.setAll(p.ids)}>
                <strong>{p.title}</strong>
                <span>{p.subtitle}</span>
              </button>
            ))}
          </div>
        </div>
      )}

      {(ids || []).length < COMPARE_MAX && catalogue && (
        <div className="add-wrap panel">
          <label className="add-lbl" htmlFor="compare-search">
            เพิ่มรถเข้าตารางเทียบ <span className="muted small">(เลือกได้อีก {remainingSlots} คัน)</span>
          </label>
          <div className="ac-box">
            <input
              id="compare-search"
              type="search"
              placeholder="พิมพ์ชื่อรุ่นหรือแบรนด์ เช่น Corolla Cross, Atto 3, Civic…"
              value={query}
              onFocus={() => setSearchOpen(true)}
              onBlur={() => setTimeout(() => setSearchOpen(false), 160)}
              onKeyDown={(e) => { if (e.key === "Escape") setSearchOpen(false); }}
              onChange={(e) => { setQuery(e.target.value); setSearchOpen(true); }}
              autoComplete="off"
              aria-expanded={searchOpen}
              aria-controls="compare-suggestions"
            />
            {searchOpen && (
              <div id="compare-suggestions" className="ac-list" role="listbox" aria-label="รายการรถที่ค้นพบ">
                {dropdownOptions.length > 0 ? dropdownOptions.map((c) => (
                  <button
                    key={c.id}
                    type="button"
                    role="option"
                    aria-selected={false}
                    className="ac-item"
                    onMouseDown={(e) => {
                      e.preventDefault();
                      cmp.toggle(c.id);
                      setQuery("");
                      setSearchOpen(false);
                    }}
                  >
                    <CarPhoto photo={c.photo} alt="" className="ac-thumb" />
                    <span className="ac-info">
                      <strong>{c.name}</strong>
                      <small>{BODY_TH[c.bodyType] || c.bodyType} · {FUEL_TH[c.fuelType] || c.fuelType} · {c.seats} ที่นั่ง</small>
                    </span>
                    <span className="ac-price num">{baht(c.price)} บ.</span>
                  </button>
                )) : (
                  <p className="ac-empty muted small">ไม่พบรุ่นรถที่ตรงกับ &quot;{query}&quot;</p>
                )}
              </div>
            )}
          </div>
        </div>
      )}
      {catalogueError && <p className="alert">{catalogueError}</p>}
      {ids?.filter((id) => failed[id] && !cars[id]).map((id) => (
        <div className="alert error-row" key={id}>
          <span>โหลดข้อมูล {catalogue?.find((c) => c.id === id)?.name || `รถรหัส ${id}`} ไม่สำเร็จ</span>
          <button type="button" className="btn btn-s btn-ghost" onClick={() => cmp.remove(id)}>นำรถคันนี้ออก</button>
        </div>
      ))}

      {(list.length > 1 || hasStudioAngles) && (
        <div className="compare-tools">
          {hasStudioAngles && (
            <div className="angle-sync" role="group" aria-label="สลับมุมมองรถทุกคันพร้อมกัน">
              <span className="angle-sync-lbl">มุมมองพร้อมกัน:</span>
              <div className="angle-pills">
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
          {list.length > 1 && (
            <label className="diff-toggle"><input type="checkbox" checked={differencesOnly} onChange={(e) => setDifferencesOnly(e.target.checked)} /> แสดงเฉพาะข้อมูลที่ต่างกัน</label>
          )}
        </div>
      )}
      {list.length > 1 && <p className="hint-best muted small">ช่องสีฟ้าเน้นค่าที่เด่นกว่า (เช่น ราคา/ค่าใช้จ่ายต่ำกว่า หรือแรงม้า/ดาวสูงกว่า)</p>}
      {list.length > 2 && <p className="swipe muted small">เลื่อนตารางไปทางขวาเพื่อดูคันอื่น</p>}
      {list.length > 0 && (
        <div className="scroller" role="region" aria-label="ตารางเปรียบเทียบรถ" tabIndex={0}>
          <table className="ct" style={{ ["--n" as string]: list.length }}>
            <thead>
              <tr>
                <th className="corner" />
                {list.map((c) => {
                  const anglePhoto = c.photo.angles ? { file: c.photo.angles[angle], credit: c.photo.credit } : c.photo;
                  return (
                    <th key={c.id} className="head" scope="col">
                      <Link href={`/car/${c.id}`} className="head-photo"><CarPhoto photo={anglePhoto} alt={`${c.name} ${ANGLE_ITEMS.find((a) => a.key === angle)?.label || ""}`} /></Link>
                      {!c.photo.angles && <PhotoCredit credit={c.photo.credit} />}
                      <Link href={`/car/${c.id}`} className="cname">{c.name}</Link>
                      <div className="cprice num">{baht(c.price)} บาท</div>
                      <div className="head-acts">
                        {c.official_url && (
                          <a href={c.official_url} target="_blank" rel="noopener noreferrer" className="link small">เว็บทางการ ↗</a>
                        )}
                        <button type="button" className="link small rm-btn" aria-label={`เอา ${c.name} ออก`} onClick={() => cmp.remove(c.id)}>เอาออก</button>
                      </div>
                    </th>
                  );
                })}
              </tr>
            </thead>
            {!visibleGroups.length && <tbody><tr><td colSpan={list.length + 1}>ข้อมูลที่แสดงตรงกันทุกหัวข้อ</td></tr></tbody>}
            {visibleGroups.map((g) => (
              <tbody key={g.group}>
                <tr className="grp"><th colSpan={list.length + 1}>{g.group}</th></tr>
                {g.rows.map((r) => {
                  const best = bestIdx(r);
                  return (
                    <tr key={r.label}>
                      <th scope="row">{r.label}</th>
                      {list.map((c, i) => {
                        const v = r.get(c);
                        const isEst = r.est && (c.estimated || []).includes(r.est);
                        return (
                          <td key={c.id} className={best.has(i) ? "best" : ""}>
                            {v === null || v === undefined || v === "" ? <span className="muted">ไม่มีข้อมูล</span> : v}
                            {isEst && v !== null && v !== undefined && <span className="est-mark">ประมาณ</span>}
                          </td>
                        );
                      })}
                    </tr>
                  );
                })}
              </tbody>
            ))}
          </table>
        </div>
      )}

      <style jsx>{`
        .empty { margin-bottom: 16px; }
        .empty p { margin: 0 0 6px; }
        .preset-grid { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 10px; margin-top: 12px; }
        .preset-card { display: grid; gap: 3px; text-align: left; padding: 12px 14px; border-radius: 14px; border: 1px solid var(--line); background: #F7F9FB; color: var(--ink); font: inherit; cursor: pointer; transition: .15s; }
        .preset-card:hover { border-color: var(--accent); background: var(--accent-wash); }
        .preset-card strong { font-size: 14.5px; color: var(--ink); }
        .preset-card span { font-size: 12.5px; color: var(--muted); }
        .swipe { display: none; margin: 0 0 8px; }
        .add-wrap { margin-bottom: 16px; }
        .add-lbl { display: block; font-size: 14px; font-weight: 600; margin-bottom: 6px; }
        .ac-box { position: relative; }
        .ac-box input { width: 100%; min-width: 0; min-height: 46px; border-radius: 12px; border: 1px solid var(--line); padding: 0 14px; font: inherit; font-size: 16px; color: var(--ink); background: var(--surface); }
        .ac-box input:focus { outline: 2.5px solid var(--accent); border-color: transparent; }
        .ac-list { position: absolute; left: 0; right: 0; top: calc(100% + 6px); z-index: 25; background: var(--surface); border: 1px solid var(--line); border-radius: 14px; box-shadow: 0 16px 36px rgba(20, 33, 61, .16); overflow: hidden; max-height: 360px; overflow-y: auto; }
        .ac-item { width: 100%; display: grid; grid-template-columns: 74px 1fr auto; align-items: center; gap: 10px; padding: 8px 12px; border: 0; border-bottom: 1px solid var(--line-soft); background: var(--surface); color: var(--ink); font: inherit; text-align: left; cursor: pointer; }
        .ac-item:last-child { border-bottom: 0; }
        .ac-item:hover { background: var(--accent-wash); }
        .cmp :global(.ac-thumb) { width: 74px; aspect-ratio: 16 / 9; object-fit: contain; border-radius: 8px; background: #E3E2DF; }
        .ac-info { display: grid; min-width: 0; }
        .ac-info strong { font-size: 14.5px; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
        .ac-info small { font-size: 12px; color: var(--muted); }
        .ac-price { font-size: 13.5px; font-weight: 700; color: var(--accent-ink); white-space: nowrap; }
        .ac-empty { padding: 12px 14px; margin: 0; }
        .error-row, .compare-tools { display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between; gap: 10px 14px; margin-bottom: 8px; }
        .angle-sync { display: flex; flex-wrap: wrap; align-items: center; gap: 8px; }
        .angle-sync-lbl { font-size: 13.5px; font-weight: 600; color: var(--ink-2); }
        .angle-pills { display: inline-flex; gap: 4px; padding: 3px; border-radius: 12px; background: var(--line-soft); }
        .angle-pills button { min-height: 36px; padding: 0 12px; border: 0; border-radius: 9px; background: transparent; color: var(--ink-2); font: inherit; font-size: 13.5px; font-weight: 600; cursor: pointer; transition: .12s; }
        .angle-pills button.on { background: var(--ink); color: #fff; box-shadow: 0 1px 3px rgba(20, 33, 61, .2); }
        .diff-toggle { display: flex; align-items: center; min-height: 44px; gap: 6px; font-size: 14px; font-weight: 600; cursor: pointer; }
        .diff-toggle input { width: 18px; height: 18px; accent-color: var(--accent); }
        .hint-best { margin: 0 0 10px; }
        .scroller { overflow-x: clip; background: var(--surface); border: 1px solid var(--line); border-radius: 22px; }
        .ct { width: 100%; border-collapse: separate; border-spacing: 0; font-size: 14.5px; }
        .ct th, .ct td { padding: 11px 14px; text-align: left; vertical-align: middle; border-bottom: 1px solid var(--line-soft); }
        .ct thead th { position: sticky; top: 68px; z-index: 4; background: var(--surface); border-bottom: 2px solid var(--line); }
        .ct tbody th[scope="row"] { color: var(--muted); font-weight: 500; width: 165px; position: sticky; left: 0; background: var(--surface); z-index: 1; }
        .corner { position: sticky; left: 0; background: var(--surface); z-index: 5 !important; width: 165px; }
        .ct .head { vertical-align: top; font-weight: 400; }
        .head .link { min-height: 36px; }
        .cmp :global(.head-photo) { display: block; border-radius: 12px; overflow: hidden; background: #E3E2DF; margin-bottom: 6px; }
        .head :global(.car-img) { border-radius: 0; background: #E3E2DF; object-fit: contain; }
        .cmp :global(.cname) { display: block; font-weight: 700; font-size: 16px; color: var(--ink); text-decoration: none; margin: 2px 0 1px; }
        .cprice { font-size: 14px; font-weight: 600; color: var(--accent-ink); margin-bottom: 4px; }
        .head-acts { display: flex; flex-wrap: wrap; align-items: center; gap: 4px 12px; }
        .head-acts .rm-btn { color: var(--muted); font-weight: 500; }
        .head-acts .rm-btn:hover { color: var(--danger); }
        .grp th { background: #F7F9FB; font-size: 13px; font-weight: 700; color: var(--ink-2); padding: 8px 14px; position: sticky; left: 0; }
        td.best { background: var(--accent-wash); font-weight: 600; color: var(--accent-ink); }
        .est-mark { font-size: 11px; font-weight: 600; color: #8A5D00; background: var(--signal-wash); border-radius: 6px; padding: 1px 6px; margin-left: 6px; }
        @media (max-width: 760px) {
          .preset-grid { grid-template-columns: 1fr; }
          .swipe { display: block; }
          .scroller { overflow: auto; max-height: 76dvh; }
          .ct { min-width: calc(92px + var(--n) * 140px); table-layout: fixed; font-size: 13px; }
          .ct thead th { top: 0; }
          .ct th, .ct td { padding: 9px 7px; overflow-wrap: anywhere; }
          .ct .corner, .ct tbody th[scope="row"] { width: 92px; }
          .cmp :global(.cname) { font-size: 13.5px; }
          .cprice { font-size: 12.5px; }
        }
      `}</style>
    </div>
  );
}
