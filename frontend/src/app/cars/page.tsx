"use client";

import Link from "next/link";
import React, { useEffect, useMemo, useState } from "react";
import Icon from "../components/Icons";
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
      <p className="page-lede">รถ {cars ? cars.length : "–"} รุ่นที่ยังขายในไทย ราคาขายปกติของรุ่นเริ่มต้น กดที่รถเพื่อดูภาพ 3 มุม ค่าใช้จ่ายต่อปี ความปลอดภัย และคำถามที่ควรถามโชว์รูม (ภาพ 3 มุมเป็นภาพประกอบสร้างด้วย AI)</p>

      <div className="presets" role="group" aria-label="ตัวกรองด่วนยอดนิยม">
        <button type="button" className={`preset ${fuel === "ev" ? "on" : ""}`} aria-pressed={fuel === "ev"} onClick={() => setFuel(fuel === "ev" ? null : "ev")}><Icon name="bolt" size={18} /> EV ไฟฟ้าล้วน</button>
        <button type="button" className={`preset ${fuel === "hybrid" ? "on" : ""}`} aria-pressed={fuel === "hybrid"} onClick={() => setFuel(fuel === "hybrid" ? null : "hybrid")}><Icon name="battery" size={18} /> ไฮบริดประหยัด</button>
        <button type="button" className={`preset ${seatsMin === 7 ? "on" : ""}`} aria-pressed={seatsMin === 7} onClick={() => setSeatsMin(seatsMin === 7 ? null : 7)}><Icon name="seats" size={18} /> 7+ ที่นั่ง</button>
        <button type="button" className={`preset ${maxPrice === 800000 ? "on" : ""}`} aria-pressed={maxPrice === 800000} onClick={() => setMaxPrice(maxPrice === 800000 ? null : 800000)}><Icon name="tag" size={18} /> งบไม่เกิน 8 แสน</button>
        <button type="button" className={`preset ${ncap5 ? "on" : ""}`} aria-pressed={ncap5} onClick={() => setNcap5((v) => !v)}><Icon name="shield" size={18} /> NCAP 5 ดาว</button>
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
              <div className="t-head">
                <h2 className="t-name"><Link href={`/car/${c.id}`}>{c.name}</Link></h2>
                <p className="t-tag">{BODY_TH[c.bodyType] || c.bodyType} · {FUEL_TH[c.fuelType] || c.fuelType} · {c.seats} ที่นั่ง</p>
                <div className="t-badges">
                  {c.crash_stars === 5 && c.crash_test?.program && <span className="t-score">★ {c.crash_test.program} 5 ดาว</span>}
                  {c.fuelType === "ev" && <span className="t-chip ev"><Icon name="bolt" size={13} /> EV</span>}
                  {c.fuelType === "hybrid" && <span className="t-chip hy">ไฮบริด</span>}
                  {c.crash_stars != null && c.crash_stars < 5 && c.crash_test?.program && <span className="t-chip"><Stars n={c.crash_stars} program={c.crash_test.program} showProgram /></span>}
                </div>
              </div>
              <Link href={`/car/${c.id}`} className="t-photo" aria-label={`ดูรายละเอียด ${c.name}`} tabIndex={-1}>
                <CarPhoto photo={c.photo} alt="" />
                {c.photo.angles && <span className="t-pill-r">3 มุม</span>}
              </Link>
              <div className="t-rows">
                <Link href={`/car/${c.id}`} className="t-row t-row-main">
                  <span className="t-row-txt"><span className="t-from">ราคาเริ่มต้น · {c.brand}</span><span className="t-price num">{baht(c.price)} บาท</span></span>
                  <span className="t-arrow" aria-hidden>→</span>
                </Link>
                <div className="t-row t-row-cmp"><span className="t-from">เทียบกับคันอื่น</span><CompareButton id={c.id} compact /></div>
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
        .preset { display: inline-flex; align-items: center; gap: 8px; flex: none; white-space: nowrap; min-height: 42px; padding: 0 14px; border-radius: 999px; border: 1px solid var(--line); background: var(--surface); color: var(--ink); font: inherit; font-size: 14px; font-weight: 600; cursor: pointer; transition: .12s; }
        .preset:hover { border-color: var(--accent); color: var(--accent); }
        .preset.on { background: var(--accent); border-color: var(--accent); color: #fff; }
        .filters { display: flex; flex-wrap: wrap; align-items: center; gap: 10px; margin-bottom: 14px; background: transparent !important; border: 0 !important; padding: 0 !important; box-shadow: none !important; }
        .field { display: block; min-width: 0; font-size: 0; line-height: 0; flex: 0 0 auto; }
        .search-field { flex: 1 1 240px; }
        .search, select { width: 100%; min-width: 0; min-height: 46px; border-radius: 999px; border: 0; padding: 0 18px; font: inherit; font-size: 15px; font-weight: 700; line-height: 1.4; color: var(--ink); background: #E8E8E8; }
        .search { background: #fff; border: 1px solid var(--line); font-weight: 400; }
        select:hover { background: #DEDCD9; }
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
        .grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(270px, 1fr)); gap: 18px; }
        .cars :global(.tile) { position: relative; display: flex; flex-direction: column; background: #DEDCD9; border: 1px solid transparent; border-radius: 20px; padding: 18px 16px 16px; gap: 6px; transition: box-shadow .2s, transform .2s cubic-bezier(.22, 1, .36, 1), background .2s; }
        .cars :global(.tile:hover) { background: #D6D4D0; box-shadow: var(--shadow-lg); transform: translateY(-3px); }
        .t-head { display: grid; gap: 4px; padding: 0 4px; }
        .t-name { margin: 0; font-weight: 800; font-size: 21px; line-height: 1.25; letter-spacing: -.02em; }
        .t-name :global(a) { color: inherit; text-decoration: none; }
        .t-name :global(a)::after { content: ""; position: absolute; inset: 0; z-index: 1; border-radius: 20px; }
        .t-tag { margin: 0; font-size: 14px; color: var(--ink-2); }
        .t-badges { display: flex; flex-wrap: wrap; gap: 6px; min-height: 26px; margin-top: 2px; }
        .t-score { font-size: 12.5px; font-weight: 800; padding: 3px 9px; border-radius: 6px; background: #85FFE5; color: #171717; }
        .t-chip { font-size: 12.5px; font-weight: 700; padding: 3px 9px; border-radius: 6px; background: #fff; color: var(--ink-2); }
        .t-chip.ev { background: var(--navy); color: var(--kc-cyan, #1CDCE8); }
        .t-chip.hy { background: #38C498; color: #171717; }
        .cars :global(.t-photo) { position: relative; display: block; padding: 4px 0 8px; overflow: hidden; border-radius: 14px; }
        .cars :global(.tile .car-img) { border-radius: 14px; object-fit: contain; background: transparent; mix-blend-mode: multiply; transition: transform .3s ease; }
        .cars :global(.tile:hover .car-img) { transform: scale(1.04); }
        .t-pill-r { position: absolute; right: 8px; bottom: 12px; padding: 2px 8px; border-radius: 6px; font-size: 11.5px; font-weight: 700; background: rgba(23,23,23, .78); color: #fff; }
        .t-rows { display: grid; gap: 8px; margin-top: auto; position: relative; z-index: 2; }
        .t-rows :global(.t-row) { display: flex; align-items: center; justify-content: space-between; gap: 10px; background: #fff; border-radius: 14px; padding: 10px 12px 10px 16px; text-decoration: none; color: var(--ink); min-height: 62px; }
        .t-rows :global(.t-row-main) { transition: box-shadow .15s; }
        .t-rows :global(.t-row-main:hover) { box-shadow: inset 0 0 0 2px var(--ink); }
        .t-row-txt { display: grid; line-height: 1.2; gap: 2px; }
        .t-from { font-size: 12.5px; color: var(--muted); font-weight: 500; }
        .t-price { font-weight: 800; font-size: 19px; letter-spacing: -.01em; }
        .t-arrow { flex: none; display: grid; place-items: center; width: 40px; height: 40px; border-radius: 50%; background: var(--ink); color: #fff; font-size: 18px; }
        .t-rows :global(.t-row-main:hover .t-arrow) { background: #1CDCE8; color: #171717; }
        .t-row-cmp { min-height: 52px; padding-block: 6px; }
        .t-row-cmp :global(button) { min-height: 38px; }
        .load-more { display: grid; place-items: center; gap: 8px; margin-top: 24px; }
        .load-more p { margin: 0; }
        @media (max-width: 560px) { .filters { gap: 8px; } .field:not(.search-field) { flex: 1 1 calc(50% - 8px); } }
      `}</style>
    </div>
  );
}
