"use client";

import Link from "next/link";
import React, { useEffect, useMemo, useState } from "react";
import { CarPhoto, CompareButton, Stars, useCatalogue } from "../components/Site";
import { baht, BODY_TH, FUEL_TH } from "../lib/api";

type Sort = "price_asc" | "price_desc" | "name";
const PRICE_LIMITS = [600000, 800000, 1000000, 1500000, 2500000];
const PAGE_SIZE = 24;

export default function Cars() {
  const { cars, err } = useCatalogue();
  const [q, setQ] = useState("");
  const [body, setBody] = useState<string | null>(null);
  const [fuel, setFuel] = useState<string | null>(null);
  const [brand, setBrand] = useState<string | null>(null);
  const [maxPrice, setMaxPrice] = useState<number | null>(null);
  const [seatsMin, setSeatsMin] = useState<number | null>(null);
  const [ncap5, setNcap5] = useState(false);
  const [sort, setSort] = useState<Sort>("price_asc");
  const [shown, setShown] = useState(PAGE_SIZE);

  useEffect(() => {
    const p = new URLSearchParams(window.location.search);
    if (p.get("q")) setQ(p.get("q") || "");
    if (p.get("body")) setBody(p.get("body"));
    if (p.get("brand")) setBrand(p.get("brand"));
    if (p.get("fuel")) setFuel(p.get("fuel"));
    if (p.get("maxPrice")) setMaxPrice(Number(p.get("maxPrice")) || null);
    if (p.get("seats")) setSeatsMin(Number(p.get("seats")) || null);
    if (p.get("ncap5") === "1") setNcap5(true);
  }, []);

  useEffect(() => {
    setShown(PAGE_SIZE);
  }, [q, body, fuel, brand, maxPrice, seatsMin, ncap5, sort]);

  const brands = useMemo(() => Array.from(new Set((cars || []).map((c) => c.brand))).sort(), [cars]);
  const list = useMemo(() => {
    const t = q.trim().toLowerCase();
    const out = (cars || []).filter((c) =>
      (!t || t.split(/\s+/).every((term) => `${c.brand} ${c.name}`.toLowerCase().includes(term))) &&
      (!body || c.bodyType === body) &&
      (!fuel || c.fuelType === fuel) &&
      (!brand || c.brand === brand) &&
      (!maxPrice || c.price <= maxPrice) &&
      (!seatsMin || (seatsMin === 5 ? c.seats <= 5 : c.seats >= seatsMin)) &&
      (!ncap5 || c.crash_stars === 5));
    return out.sort((a, b) => sort === "name" ? a.name.localeCompare(b.name) : sort === "price_desc" ? b.price - a.price : a.price - b.price);
  }, [cars, q, body, fuel, brand, maxPrice, seatsMin, ncap5, sort]);

  const reset = () => { setQ(""); setBody(null); setFuel(null); setBrand(null); setMaxPrice(null); setSeatsMin(null); setNcap5(false); };
  const activeTags: { key: string; label: string; clear: () => void }[] = [
    ...(q.trim() ? [{ key: "q", label: `ค้นหา: "${q.trim()}"`, clear: () => setQ("") }] : []),
    ...(body ? [{ key: "body", label: `ประเภท: ${BODY_TH[body] || body}`, clear: () => setBody(null) }] : []),
    ...(fuel ? [{ key: "fuel", label: `ขุมพลัง: ${FUEL_TH[fuel] || fuel}`, clear: () => setFuel(null) }] : []),
    ...(maxPrice ? [{ key: "price", label: `ไม่เกิน ${baht(maxPrice)} บ.`, clear: () => setMaxPrice(null) }] : []),
    ...(seatsMin ? [{ key: "seats", label: seatsMin === 5 ? "ไม่เกิน 5 ที่นั่ง" : `${seatsMin}+ ที่นั่ง`, clear: () => setSeatsMin(null) }] : []),
    ...(brand ? [{ key: "brand", label: `แบรนด์: ${brand}`, clear: () => setBrand(null) }] : []),
    ...(ncap5 ? [{ key: "ncap5", label: "NCAP 5 ดาว", clear: () => setNcap5(false) }] : []),
  ];
  const filtered = activeTags.length > 0;
  const visible = list.slice(0, shown);

  return (
    <div className="wrap page cars">
      <h1 className="page-title">รถทั้งหมด</h1>
      <p className="page-lede">รถ {cars ? cars.length : "–"} รุ่นที่ยังขายในไทย ราคาขายปกติของรุ่นเริ่มต้น กดที่รถเพื่อดูภาพ 3 มุม ค่าใช้จ่ายต่อปี ความปลอดภัย และคำถามที่ควรถามโชว์รูม (ภาพรถเป็นภาพประกอบสร้างด้วย AI)</p>

      <div className="presets" role="group" aria-label="ตัวกรองด่วนยอดนิยม">
        <button type="button" className={`preset ${fuel === "ev" ? "on" : ""}`} aria-pressed={fuel === "ev"} onClick={() => setFuel(fuel === "ev" ? null : "ev")}>⚡ EV ไฟฟ้าล้วน</button>
        <button type="button" className={`preset ${fuel === "hybrid" ? "on" : ""}`} aria-pressed={fuel === "hybrid"} onClick={() => setFuel(fuel === "hybrid" ? null : "hybrid")}>🔋 ไฮบริดประหยัด</button>
        <button type="button" className={`preset ${seatsMin === 7 ? "on" : ""}`} aria-pressed={seatsMin === 7} onClick={() => setSeatsMin(seatsMin === 7 ? null : 7)}>👨‍👩‍👧‍👦 7+ ที่นั่ง</button>
        <button type="button" className={`preset ${maxPrice === 800000 ? "on" : ""}`} aria-pressed={maxPrice === 800000} onClick={() => setMaxPrice(maxPrice === 800000 ? null : 800000)}>💰 งบไม่เกิน 8 แสน</button>
        <button type="button" className={`preset ${ncap5 ? "on" : ""}`} aria-pressed={ncap5} onClick={() => setNcap5((v) => !v)}>⭐ NCAP 5 ดาว</button>
      </div>

      <div className="filters panel" role="search" aria-label="ค้นหาในรายการรถ">
        <label className="field search-field">ค้นหารุ่นรถ
          <input className="search" type="search" placeholder="เช่น Civic, Atto 3 หรือ BYD" value={q} onChange={(e) => setQ(e.target.value)} />
        </label>
        <label className="field">ประเภทรถ
          <select value={body || ""} onChange={(e) => setBody(e.target.value || null)}>
            <option value="">ทุกประเภท</option>
            {Object.entries(BODY_TH).map(([k, v]) => <option key={k} value={k}>{v}</option>)}
          </select>
        </label>
        <label className="field">ขุมพลัง
          <select value={fuel || ""} onChange={(e) => setFuel(e.target.value || null)}>
            <option value="">ทุกขุมพลัง</option>
            {Object.entries(FUEL_TH).map(([k, v]) => <option key={k} value={k}>{v}</option>)}
          </select>
        </label>
        <label className="field">ราคาไม่เกิน
          <select value={maxPrice || ""} onChange={(e) => setMaxPrice(Number(e.target.value) || null)}>
            <option value="">ทุกช่วงราคา</option>
            {PRICE_LIMITS.map((price) => <option key={price} value={price}>{baht(price)} บาท</option>)}
          </select>
        </label>
        <label className="field">ที่นั่ง
          <select value={seatsMin || ""} onChange={(e) => setSeatsMin(Number(e.target.value) || null)}>
            <option value="">ทุกจำนวนที่นั่ง</option>
            <option value="5">ไม่เกิน 5 ที่นั่ง</option>
            <option value="7">7 ที่นั่งขึ้นไป</option>
          </select>
        </label>
        <label className="field">แบรนด์
          <select id="brand" value={brand || ""} onChange={(e) => setBrand(e.target.value || null)}>
            <option value="">ทุกแบรนด์</option>
            {brands.map((b) => <option key={b} value={b}>{b}</option>)}
          </select>
        </label>
      </div>

      {err && <p className="alert">{err}</p>}
      <div className="results-head">
        <p className="count" role="status">{cars ? `พบ ${list.length} รุ่น` : err ? "ไม่มีข้อมูลรถ" : "กำลังโหลด…"}</p>
        <label className="sort">เรียงตาม
          <select id="sort" value={sort} onChange={(e) => setSort(e.target.value as Sort)}>
            <option value="price_asc">ราคาต่ำไปสูง</option>
            <option value="price_desc">ราคาสูงไปต่ำ</option>
            <option value="name">ชื่อ ก–ฮ / A–Z</option>
          </select>
        </label>
      </div>

      {filtered && (
        <div className="active-tags" aria-label="ตัวกรองที่เลือกอยู่">
          {activeTags.map((tag) => (
            <button key={tag.key} type="button" className="atag" onClick={tag.clear} aria-label={`ล้างตัวกรอง ${tag.label}`}>
              {tag.label} <span aria-hidden>×</span>
            </button>
          ))}
          <button type="button" className="link small clear-all" onClick={reset}>ล้างทั้งหมด</button>
        </div>
      )}

      {cars && list.length === 0 && (
        <div className="empty panel">
          <p>ไม่มีรถที่ตรงกับตัวกรองนี้</p>
          <button type="button" className="btn btn-s btn-ghost" onClick={reset}>ล้างตัวกรองทั้งหมด</button>
        </div>
      )}

      <div className="grid">
        {!cars && !err && Array.from({ length: 8 }).map((_, i) => <div key={i} className="skeleton" style={{ aspectRatio: "4 / 3.4" }} />)}
        {visible.map((c) => (
            <article key={c.id} className="tile">
              <Link href={`/car/${c.id}`} className="t-photo" aria-label={`ดูรายละเอียด ${c.name}`} tabIndex={-1}>
                <CarPhoto photo={c.photo} alt="" />
                <span className={`t-fuel ${c.fuelType}`}>
                  {c.fuelType === "ev" ? "⚡ EV" : c.fuelType === "hybrid" ? "🔋 ไฮบริด" : FUEL_TH[c.fuelType] || c.fuelType}
                </span>
                {c.crash_stars === 5 ? (
                  <span className="t-pill-r star">★ NCAP 5 ดาว</span>
                ) : c.photo.angles ? (
                  <span className="t-pill-r">3 มุม</span>
                ) : null}
              </Link>
              <div className="t-body">
                <p className="t-brand">{c.brand}</p>
                <h2 className="t-name"><Link href={`/car/${c.id}`}>{c.name}</Link></h2>
                <div className="t-meta">
                  <span>{BODY_TH[c.bodyType] || c.bodyType}</span>
                  <span>{c.seats} ที่นั่ง</span>
                  {c.crash_test && c.crash_stars !== 5 && <span><Stars n={c.crash_stars} program={c.crash_test.program} /></span>}
                </div>
                <div className="t-foot">
                  <div className="t-price-box">
                    <span className="t-from">ราคาเริ่มต้น</span>
                    <span className="t-price num">{baht(c.price)} <small>บาท</small></span>
                  </div>
                  <div className="t-act">
                    <Link href={`/car/${c.id}`} className="btn btn-s btn-primary t-go">ดูรายละเอียด</Link>
                    <CompareButton id={c.id} compact />
                  </div>
                </div>
              </div>
            </article>
        ))}
      </div>

      {list.length > shown && (
        <div className="load-more">
          <p className="muted small">แสดงแล้ว {visible.length} จาก {list.length} รุ่น</p>
          <button type="button" className="btn btn-ghost" onClick={() => setShown((n) => n + PAGE_SIZE)}>
            แสดงเพิ่มอีก {Math.min(PAGE_SIZE, list.length - shown)} รุ่น
          </button>
        </div>
      )}

      <style jsx>{`
        .presets { display: flex; gap: 8px; margin: 0 0 14px; overflow-x: auto; padding: 2px 0 6px; scrollbar-width: none; }
        .presets::-webkit-scrollbar { display: none; }
        .preset { flex: none; white-space: nowrap; min-height: 42px; padding: 0 14px; border-radius: 999px; border: 1px solid var(--line); background: var(--surface); color: var(--ink); font: inherit; font-size: 14px; font-weight: 600; cursor: pointer; transition: .12s; }
        .preset:hover { border-color: var(--accent); color: var(--accent); }
        .preset.on { background: var(--accent); border-color: var(--accent); color: #fff; }
        .filters { display: grid; grid-template-columns: minmax(180px, 1.5fr) repeat(5, minmax(0, 1fr)); align-items: end; gap: 10px; margin-bottom: 14px; }
        .field { display: grid; gap: 5px; min-width: 0; font-size: 14px; font-weight: 600; }
        .search, select { width: 100%; min-width: 0; min-height: 46px; border-radius: 10px; border: 1px solid var(--line); padding: 0 10px; font: inherit; font-size: 16px; font-weight: 400; color: var(--ink); background: var(--surface); }
        .search:focus { outline: 2.5px solid var(--accent); border-color: transparent; }
        .results-head { display: flex; align-items: center; flex-wrap: wrap; gap: 8px 12px; margin: 0 0 10px; }
        .count { margin: 0; font-weight: 700; }
        .sort { margin-left: auto; display: flex; align-items: center; gap: 6px; white-space: nowrap; color: var(--ink-2); font-size: 14px; }
        .sort select { width: auto; min-height: 44px; font-size: 14px; }
        .active-tags { display: flex; flex-wrap: wrap; align-items: center; gap: 6px; margin: 0 0 14px; }
        .atag { display: inline-flex; align-items: center; gap: 6px; min-height: 34px; padding: 0 11px; border-radius: 999px; border: 1px solid var(--accent); background: var(--accent-wash); color: var(--accent-ink); font: inherit; font-size: 13px; font-weight: 600; cursor: pointer; }
        .atag:hover { background: var(--accent); color: #fff; }
        .clear-all { margin-left: 4px; min-height: 34px; }
        .empty { display: flex; align-items: center; justify-content: space-between; gap: 12px; flex-wrap: wrap; }
        .empty p { margin: 0; }
        .grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(250px, 1fr)); gap: 16px; }
        .cars :global(.tile) { position: relative; display: flex; flex-direction: column; text-decoration: none; background: var(--surface); border: 1px solid var(--line); border-radius: 18px; overflow: hidden; transition: border-color .18s, box-shadow .2s, transform .2s cubic-bezier(.22, 1, .36, 1); }
        .cars :global(.tile:hover) { border-color: #B8C2CD; box-shadow: var(--shadow-lg); transform: translateY(-4px); }
        .cars :global(.t-photo) { position: relative; display: block; background: #E3E2DF; overflow: hidden; }
        .cars :global(.tile .car-img) { border-radius: 0; object-fit: contain; background: #E3E2DF; mix-blend-mode: normal; transition: transform .3s ease; }
        .cars :global(.tile:hover .car-img) { transform: scale(1.04); }
        .t-fuel { position: absolute; left: 10px; top: 10px; padding: 3px 9px; border-radius: 999px; font-size: 11.5px; font-weight: 700; background: rgba(11, 27, 59, .80); color: #fff; backdrop-filter: blur(4px); }
        .t-fuel.ev { background: var(--accent); color: #fff; }
        .t-fuel.hybrid { background: #1B7F5C; color: #fff; }
        .t-pill-r { position: absolute; right: 10px; top: 10px; padding: 3px 9px; border-radius: 999px; font-size: 11.5px; font-weight: 700; background: rgba(255, 255, 255, .86); color: #1E2430; backdrop-filter: blur(4px); }
        .t-pill-r.star { background: #FFF5D6; color: #8A5D00; border: 1px solid #F2D27C; }
        .t-body { padding: 14px 16px 16px; display: flex; flex-direction: column; gap: 4px; flex: 1; }
        .t-brand { margin: 0; font-size: 12px; font-weight: 700; letter-spacing: .06em; text-transform: uppercase; color: var(--muted); }
        .t-name { margin: 0; font-weight: 700; font-size: 19px; line-height: 1.3; letter-spacing: -.01em; }
        .t-name :global(a) { color: inherit; text-decoration: none; }
        .t-name :global(a)::after { content: ""; position: absolute; inset: 0; z-index: 1; }
        .t-meta { display: flex; flex-wrap: wrap; align-items: center; gap: 2px 12px; font-size: 13px; color: var(--muted); }
        .t-meta span + span { position: relative; }
        .t-meta span + span::before { content: ""; position: absolute; left: -7px; top: 50%; width: 3px; height: 3px; margin-top: -1.5px; border-radius: 50%; background: #B8C2CD; }
        .t-foot { margin-top: auto; padding-top: 14px; display: grid; gap: 10px; border-top: 1px solid var(--line-soft); margin-top: 12px; }
        .t-price-box { display: grid; line-height: 1.15; }
        .t-from { font-size: 12px; color: var(--muted); font-weight: 500; }
        .t-price { font-weight: 800; color: var(--ink); font-size: 24px; letter-spacing: -.02em; }
        .t-price small { font-size: 13px; font-weight: 600; color: var(--ink-2); letter-spacing: 0; }
        .t-act { display: flex; gap: 8px; position: relative; z-index: 2; }
        .t-act :global(.t-go) { flex: 1; min-height: 44px; }
        .t-act :global(button) { min-height: 44px; }
        .load-more { display: grid; place-items: center; gap: 8px; margin-top: 24px; }
        .load-more p { margin: 0; }
        @media (max-width: 960px) {
          .filters { grid-template-columns: repeat(3, minmax(0, 1fr)); }
          .search-field { grid-column: 1 / -1; }
        }
        @media (max-width: 560px) { .filters { grid-template-columns: repeat(2, minmax(0, 1fr)); } }
      `}</style>
    </div>
  );
}
