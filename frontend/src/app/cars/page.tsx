"use client";

import Link from "next/link";
import React, { useEffect, useMemo, useState } from "react";
import { CarPhoto, CompareButton, Stars, useCatalogue } from "../components/Site";
import { baht, BODY_TH, FUEL_TH } from "../lib/api";

type Sort = "price_asc" | "price_desc" | "name";
const PRICE_LIMITS = [600000, 1000000, 1500000, 2500000];

export default function Cars() {
  const { cars, err } = useCatalogue();
  const [q, setQ] = useState("");
  const [body, setBody] = useState<string | null>(null);
  const [fuel, setFuel] = useState<string | null>(null);
  const [brand, setBrand] = useState<string | null>(null);
  const [maxPrice, setMaxPrice] = useState<number | null>(null);
  const [sort, setSort] = useState<Sort>("price_asc");

  useEffect(() => {
    const p = new URLSearchParams(window.location.search);
    if (p.get("body")) setBody(p.get("body"));
    if (p.get("brand")) setBrand(p.get("brand"));
  }, []);

  const brands = useMemo(() => Array.from(new Set((cars || []).map((c) => c.brand))).sort(), [cars]);
  const list = useMemo(() => {
    const t = q.trim().toLowerCase();
    const out = (cars || []).filter((c) =>
      (!t || t.split(/\s+/).every((term) => `${c.brand} ${c.name}`.toLowerCase().includes(term))) &&
      (!body || c.bodyType === body) &&
      (!fuel || c.fuelType === fuel) &&
      (!brand || c.brand === brand) &&
      (!maxPrice || c.price <= maxPrice));
    return out.sort((a, b) => sort === "name" ? a.name.localeCompare(b.name) : sort === "price_desc" ? b.price - a.price : a.price - b.price);
  }, [cars, q, body, fuel, brand, maxPrice, sort]);

  const reset = () => { setQ(""); setBody(null); setFuel(null); setBrand(null); setMaxPrice(null); };
  const filtered = Boolean(q || body || fuel || brand || maxPrice);

  return (
    <div className="wrap page cars">
      <h1 className="page-title">รถทั้งหมด</h1>
      <p className="page-lede">รถ {cars ? cars.length : "–"} รุ่นที่ยังขายในไทย ราคาขายปกติของรุ่นเริ่มต้น กดที่รถเพื่อดูค่าใช้จ่ายต่อปี ความปลอดภัย และที่มาของข้อมูล</p>

      <div className="filters panel" role="search" aria-label="ค้นหาในรายการรถ">
        <label className="field search-field">ค้นหารุ่นรถ
          <input className="search" type="search" placeholder="เช่น Civic หรือ Atto 3" value={q} onChange={(e) => setQ(e.target.value)} />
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
        {filtered && <button type="button" className="btn btn-s btn-ghost" onClick={reset}>ล้างตัวกรอง</button>}
        <label className="sort">เรียงตาม
          <select id="sort" value={sort} onChange={(e) => setSort(e.target.value as Sort)}>
            <option value="price_asc">ราคาต่ำไปสูง</option>
            <option value="price_desc">ราคาสูงไปต่ำ</option>
            <option value="name">ชื่อ ก–ฮ / A–Z</option>
          </select>
        </label>
      </div>

      {cars && list.length === 0 && (
        <div className="empty panel">
          <p>ไม่มีรถที่ตรงกับตัวกรองนี้</p>
        </div>
      )}

      <div className="grid">
        {!cars && !err && Array.from({ length: 8 }).map((_, i) => <div key={i} className="skeleton" style={{ aspectRatio: "4 / 3.4" }} />)}
        {list.map((c) => (
          <article key={c.id} className="tile">
            <Link href={`/car/${c.id}`} className="t-photo" aria-label={`ดูรายละเอียด ${c.name}`}><CarPhoto photo={c.photo} alt="" /></Link>
            <div className="t-body">
              <h2 className="t-name"><Link href={`/car/${c.id}`}>{c.name}</Link></h2>
              <div className="t-price num">{baht(c.price)} บาท</div>
              <div className="t-meta">
                <span>{BODY_TH[c.bodyType] || c.bodyType}</span>
                <span>{FUEL_TH[c.fuelType]}</span>
                <span>{c.seats} ที่นั่ง</span>
              </div>
              {c.crash_test && <div className="t-ncap small"><Stars n={c.crash_stars} program={c.crash_test.program} /> <span className="muted">{c.crash_test.program}</span></div>}
              <div className="t-act"><CompareButton id={c.id} compact /></div>
            </div>
          </article>
        ))}
      </div>

      <style jsx>{`
        .filters { display: grid; grid-template-columns: minmax(180px, 1.6fr) repeat(4, minmax(0, 1fr)); align-items: end; gap: 12px; margin-bottom: 16px; }
        .field { display: grid; gap: 5px; min-width: 0; font-size: 14px; font-weight: 600; }
        .search, select { width: 100%; min-width: 0; min-height: 46px; border-radius: 10px; border: 1px solid var(--line); padding: 0 10px; font: inherit; font-size: 16px; font-weight: 400; color: var(--ink); background: var(--surface); }
        .search:focus { outline: 2.5px solid var(--accent); border-color: transparent; }
        .results-head { display: flex; align-items: center; flex-wrap: wrap; gap: 8px 12px; margin: 0 0 12px; }
        .count { margin: 0; font-weight: 700; }
        .sort { margin-left: auto; display: flex; align-items: center; gap: 6px; white-space: nowrap; color: var(--ink-2); font-size: 14px; }
        .sort select { width: auto; min-height: 44px; font-size: 14px; }
        .empty { display: flex; align-items: center; justify-content: space-between; gap: 12px; flex-wrap: wrap; }
        .empty p { margin: 0; }
        .grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(250px, 1fr)); gap: 16px; }
        .cars :global(.tile) { display: flex; flex-direction: column; text-decoration: none; background: var(--surface); border: 1px solid var(--line); border-radius: 18px; overflow: hidden; transition: border-color .15s, box-shadow .15s; }
        .cars :global(.tile:hover) { border-color: #B8C2CD; box-shadow: var(--shadow); }
        .cars :global(.t-photo) { display: block; background: #E3E2DF; overflow: hidden; }
        .cars :global(.tile .car-img) { border-radius: 0; object-fit: cover; background: #E3E2DF; mix-blend-mode: normal; transition: transform .3s ease; }
        .cars :global(.tile:hover .car-img) { transform: scale(1.03); }
        .t-body { padding: 12px 14px 14px; display: flex; flex-direction: column; gap: 4px; flex: 1; }
        .t-name { margin: 0; font-weight: 700; font-size: 18px; line-height: 1.35; }
        .t-name :global(a) { color: inherit; text-decoration: none; }
        .t-name :global(a:hover) { text-decoration: underline; }
        .t-price { font-weight: 600; color: var(--ink-2); }
        .t-meta { display: flex; flex-wrap: wrap; gap: 4px 10px; font-size: 13px; color: var(--muted); }
        .t-act { margin-top: auto; padding-top: 8px; }
        .t-act :global(button) { min-height: 44px; }
        @media (max-width: 840px) {
          .filters { grid-template-columns: repeat(4, minmax(0, 1fr)); }
          .search-field { grid-column: 1 / -1; }
        }
        @media (max-width: 560px) { .filters { grid-template-columns: repeat(2, minmax(0, 1fr)); } }
      `}</style>
    </div>
  );
}
