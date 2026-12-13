"use client";

import React, { useEffect, useState } from "react";
import { getJSON } from "../lib/api";

interface Thread { id: string; title: string; date: string | null; when: string | null; comments: number | null; url: string; themes: string[] }
interface Reviews {
  found: boolean; fetched?: string; tag?: string; tag_url?: string; exact_tag?: boolean; search_url: string;
  count?: number; last_year?: number; themes: { key: string; label: string; count: number }[]; threads: Thread[];
}
interface ChecklistSummary {
  name: string;
  brand: string;
  price: number;
  fuelType: string;
  bodyType: string;
  seats: number;
  warrantyYears?: number | null;
  warrantyKm?: number | null;
  ground_clearance_mm?: number | null;
  crash_tests?: { program: string; stars?: number | null; rating?: string | null; year?: number | null }[];
  registrations?: number | null;
  registrations_source?: string | null;
  official_url?: string | null;
  pantip_count?: number;
}
interface Checklist {
  name: string;
  engine: string;
  sections: { key: string; title: string; share?: number | null; applies?: boolean; must?: string[]; must_src?: string[] }[];
  summary?: ChecklistSummary;
}

const thDate = (iso: string | null, raw: string | null) => {
  if (!iso) return raw || "";
  return new Date(iso).toLocaleDateString("th-TH", { day: "numeric", month: "short", year: "2-digit" });
};

/** Recent Pantip threads about this model: titles and links only, refreshed weekly. */
export function OwnerVoices({ id, name }: { id: number; name: string }) {
  const [d, setD] = useState<Reviews | null>(null);
  const [theme, setTheme] = useState<string | null>(null);
  const [all, setAll] = useState(false);
  useEffect(() => { getJSON<Reviews>(`/api/v2/cars/${id}/reviews`).then(setD).catch(() => setD(null)); }, [id]);
  if (!d) return null;
  const list = d.threads.filter((t) => !theme || t.themes.includes(theme));
  const shown = all ? list : list.slice(0, 6);
  return (
    <section className="panel ov" id="voices">
      <div className="ov-head">
        <h2 className="h2">เสียงจากผู้ใช้จริงใน Pantip</h2>
        {d.fetched && <span className="muted small">อัปเดตทุกสัปดาห์ · ล่าสุด {thDate(d.fetched, null)}</span>}
      </div>
      {!d.found ? (
        <p className="muted">
          ยังไม่พบกระทู้ที่ติดแท็กรุ่นนี้ในหน้าแท็กของ Pantip{" "}
          <a href={d.search_url} target="_blank" rel="noreferrer" className="link">ค้นหา {name} ใน Pantip</a>
        </p>
      ) : (
        <>
          <p className="muted small ov-sub">
            {d.count} กระทู้ล่าสุด{d.exact_tag ? ` จากแท็ก "${d.tag}"` : ` ที่ชื่อกระทู้พูดถึง ${name} (จากแท็ก "${d.tag}")`} · {d.last_year} กระทู้ในปีที่ผ่านมา ·
            เราเก็บเฉพาะชื่อกระทู้และลิงก์ จัดหมวดจากคำในชื่อกระทู้ กดอ่านเนื้อหาเต็มที่ Pantip
          </p>
          {d.themes.length > 0 && (
            <div className="chips ov-themes" role="group" aria-label="กรองตามหัวข้อ">
              <button className={`chip ${!theme ? "on" : ""}`} onClick={() => setTheme(null)}>ทั้งหมด {d.count}</button>
              {d.themes.map((t) => (
                <button key={t.key} className={`chip ${theme === t.key ? "on" : ""}`} onClick={() => setTheme(theme === t.key ? null : t.key)}>
                  {t.label} {t.count}
                </button>
              ))}
            </div>
          )}
          <ul className="threads">
            {shown.map((t) => (
              <li key={t.id}>
                <a href={t.url} target="_blank" rel="noreferrer">{t.title}</a>
                <span className="muted small num">{thDate(t.date, t.when)}{t.comments !== null ? ` · ${t.comments} ความเห็น` : ""}</span>
              </li>
            ))}
          </ul>
          <div className="ov-foot">
            {list.length > 6 && <button className="link" onClick={() => setAll(!all)}>{all ? "แสดงน้อยลง" : `ดูทั้งหมด ${list.length} กระทู้`}</button>}
            {d.tag_url && <a href={d.tag_url} target="_blank" rel="noreferrer" className="link">เปิดแท็กนี้ใน Pantip</a>}
          </div>
        </>
      )}
      <style jsx>{`
        .ov-head { display: flex; justify-content: space-between; align-items: baseline; gap: 10px; flex-wrap: wrap; }
        .ov-sub { margin: 0 0 12px; }
        .ov-themes { margin-bottom: 10px; }
        .threads { list-style: none; padding: 0; margin: 0; }
        .threads li { display: flex; justify-content: space-between; gap: 16px; padding: 10px 0; border-bottom: 1px solid var(--line-soft); align-items: baseline; }
        .threads li:last-child { border-bottom: 0; }
        .threads a { color: var(--ink); text-decoration: none; font-weight: 500; }
        .threads a:hover { text-decoration: underline; }
        .threads .small { white-space: nowrap; }
        @media (max-width: 600px) { .threads li { flex-direction: column; gap: 2px; } }
        .ov-foot { display: flex; gap: 18px; margin-top: 10px; font-size: 14.5px; }
      `}</style>
    </section>
  );
}

/** Formal question form for the showroom visit: the must-ask questions in 5 topic parts, answers written on the sheet.
 *  Print shows only this form (body.print-prep). Typed answers stay on this device. */
export function ShowroomPrep({ id }: { id: number; budget?: number | null }) {
  const [d, setD] = useState<Checklist | null>(null);
  const [err, setErr] = useState(false);
  const [vals, setVals] = useState<Record<string, string>>({});
  const key = `car-advisor:prep-form:${id}`;
  useEffect(() => {
    getJSON<Checklist>(`/api/v2/cars/${id}/checklist`).then(setD).catch(() => setErr(true));
    try { setVals(JSON.parse(localStorage.getItem(key) || "{}")); } catch { /* storage unavailable */ }
  }, [id, key]);
  useEffect(() => {
    const off = () => document.body.classList.remove("print-prep");
    window.addEventListener("afterprint", off);
    return () => { window.removeEventListener("afterprint", off); off(); };
  }, []);
  const set = (k: string, v: string) => {
    const n = { ...vals, [k]: v };
    setVals(n);
    try { localStorage.setItem(key, JSON.stringify(n)); } catch { /* storage unavailable */ }
  };
  const print = () => { document.body.classList.add("print-prep"); window.print(); };
  if (err) return null;
  let n = 0;
  const parts = (d?.sections || []).filter((s) => s.must && s.must.length);
  const today = new Date().toLocaleDateString("th-TH", { day: "numeric", month: "long", year: "numeric" });
  return (
    <section className="panel prep" id="prep">
      <div className="prep-bar no-print">
        <div>
          <h2 className="h2">แบบบันทึกคำถามก่อนตัดสินใจซื้อรถยนต์</h2>
          <p className="muted small">เตรียมคำถามไปถามที่โชว์รูม พิมพ์ออกมาเขียนคำตอบ หรือกรอกในหน้านี้ก็ได้ (เก็บไว้ในเครื่องนี้เท่านั้น)</p>
        </div>
        {d && <button type="button" className="btn btn-primary btn-s" onClick={print}>พิมพ์ / บันทึก PDF</button>}
      </div>
      {!d && <div className="skeleton" style={{ height: 160 }} />}
      {d && d.summary && (
        <div className="pf" aria-label="แบบบันทึกคำถามก่อนตัดสินใจซื้อรถยนต์">
          <div className="pf-top">
            <div><div className="pf-org">KUI CAR</div><div className="pf-title">แบบบันทึกคำถามก่อนตัดสินใจซื้อรถยนต์</div></div>
            <div className="pf-date">ข้อมูล ณ วันที่ {today}<br />สำหรับนำไปใช้ที่โชว์รูม</div>
          </div>
          <table className="pf-info">
            <tbody>
              <tr><th>รุ่นรถ</th><td>{d.summary.name}</td><th>ราคาป้าย (รุ่นเริ่มต้น)</th><td>{d.summary.price.toLocaleString("th-TH")} บาท</td></tr>
              <tr><th>โชว์รูม / สาขา</th><td><input aria-label="โชว์รูม / สาขา" value={vals.showroom || ""} onChange={(e) => set("showroom", e.target.value)} /></td><th>วันที่เข้าพบ</th><td><input aria-label="วันที่เข้าพบ" value={vals.visit || ""} onChange={(e) => set("visit", e.target.value)} /></td></tr>
              <tr><th>ชื่อพนักงานขาย</th><td><input aria-label="ชื่อพนักงานขาย" value={vals.sales || ""} onChange={(e) => set("sales", e.target.value)} /></td><th>เบอร์ติดต่อ</th><td><input aria-label="เบอร์ติดต่อ" value={vals.tel || ""} onChange={(e) => set("tel", e.target.value)} /></td></tr>
            </tbody>
          </table>
          <p className="pf-note">คำถามจัดเป็น 6 ส่วน: ส่วนแรกเป็นคำถามเฉพาะรุ่นจากข้อมูลของรุ่นนี้ ที่เหลือตามประเด็นที่ผู้ซื้อรถสอบถามจริงบน Pantip (วิเคราะห์จากกระทู้ 1,358 กระทู้ของรถ 120 รุ่น) โปรดบันทึกคำตอบไว้เพื่อเปรียบเทียบระหว่างโชว์รูม</p>
          <table className="pf-q">
            <thead><tr><th className="c-no">ข้อ</th><th className="c-q">คำถาม</th><th>คำตอบที่ได้รับ</th></tr></thead>
            <tbody>
              {parts.map((s) => (
                <React.Fragment key={s.key}>
                  <tr className="pf-sec"><td colSpan={3}>ส่วนที่ {s.title.replace(/\.\s*/, "  ")}{s.share ? <span> (ผู้ซื้อถามถึง {s.share}% ของกระทู้)</span> : null}</td></tr>
                  {(s.must || []).map((q, i) => {
                    n += 1;
                    const k = `${s.key}:${i}`;
                    return (
                      <tr key={k}>
                        <td className="c-no">{n}</td>
                        <td className="c-q">{q}<div className="pf-src">ที่มา: {s.must_src?.[i]}</div></td>
                        <td><textarea aria-label={`คำตอบข้อ ${n}`} rows={2} value={vals[k] || ""} onChange={(e) => set(k, e.target.value)} /></td>
                      </tr>
                    );
                  })}
                </React.Fragment>
              ))}
            </tbody>
          </table>
          <div className="pf-sign"><div><div className="pf-line" />ผู้ซื้อ</div><div><div className="pf-line" />พนักงานขาย (ถ้ายินดีลงชื่อ)</div></div>
          <p className="pf-foot">ที่มาของคำถาม: Pantip = กระทู้ของผู้ซื้อจริง · Motor Expo = คู่มือผู้จัดงาน · สคบ. / ธปท. = ประกาศเกี่ยวกับสัญญาเช่าซื้อ · ราคาและโปรโมชันอาจเปลี่ยนแปลง โปรดยืนยันกับโชว์รูมก่อนชำระเงินจอง</p>
        </div>
      )}
      <style jsx>{`
        .prep-bar { display: flex; justify-content: space-between; align-items: flex-start; gap: 12px; flex-wrap: wrap; margin-bottom: 12px; }
        .pf { background: #fff; color: #111; border: 1px solid #444; padding: 18px 20px; font-size: 14.5px; line-height: 1.5; }
        .pf-top { display: flex; justify-content: space-between; gap: 12px; border-bottom: 2px solid #111; padding-bottom: 8px; margin-bottom: 10px; flex-wrap: wrap; }
        .pf-org { font-size: 12px; font-weight: 700; letter-spacing: .06em; }
        .pf-title { font-size: 20px; font-weight: 700; }
        .pf-date { font-size: 12px; text-align: right; color: #333; }
        .pf-info { width: 100%; border-collapse: collapse; margin-bottom: 8px; }
        .pf-info th { text-align: left; font-weight: 600; white-space: nowrap; padding: 4px 8px 4px 0; width: 1%; }
        .pf-info td { border-bottom: 1px dotted #555; padding: 4px 14px 4px 0; }
        .pf-info td:last-child { padding-right: 0; }
        .pf-info input { width: 100%; border: 0; background: transparent; font: inherit; color: inherit; padding: 0; outline: none; }
        .pf-note { font-size: 13px; color: #333; margin: 0 0 8px; }
        .pf-q { width: 100%; border-collapse: collapse; }
        .pf-q th, .pf-q td { border: 1px solid #444; padding: 5px 8px; vertical-align: top; text-align: left; }
        .pf-q th { background: #e5e5e5; font-weight: 700; }
        .pf-q .c-no { width: 38px; text-align: center; }
        .pf-q .c-q { width: 52%; }
        .pf-sec td { background: #f2f2f2; font-weight: 700; }
        .pf-sec span { font-weight: 400; font-size: 12.5px; color: #444; }
        .pf-src { font-size: 12px; color: #555; }
        .pf-q textarea { width: 100%; border: 0; background: transparent; font: inherit; color: inherit; resize: vertical; outline: none; padding: 0; }
        .pf-sign { display: flex; justify-content: space-between; margin-top: 18px; }
        .pf-sign > div { width: 44%; text-align: center; }
        .pf-line { border-bottom: 1px dotted #555; height: 26px; margin-bottom: 4px; }
        .pf-foot { font-size: 12px; color: #444; border-top: 1px solid #999; padding-top: 6px; margin: 12px 0 0; }
        @media (max-width: 640px) { .pf { padding: 12px; } .pf-q .c-q { width: auto; } }
      `}</style>
      <style jsx global>{`
        @media print {
          @page { size: A4; margin: 11mm 13mm; }
          body.print-prep *:not(#prep):not(#prep *):not(:has(#prep)) { display: none !important; }
          body.print-prep, body.print-prep :has(#prep) { margin: 0 !important; padding: 0 !important; min-height: 0 !important; border: 0 !important; box-shadow: none !important; background: #fff !important; }
          body.print-prep .prep-bar { display: none !important; }
          body.print-prep .prep { border: 0 !important; padding: 0 !important; box-shadow: none !important; margin: 0 !important; }
          body.print-prep .pf { border: 0; padding: 0; font-size: 9.6pt; line-height: 1.28; }
          body.print-prep .prep { background: #fff !important; }
          body.print-prep .pf-sign { margin-top: 10px; }
          body.print-prep .pf-foot { margin-top: 8px; }
          body.print-prep .pf-q th, body.print-prep .pf-q td { padding: 2px 6px; }
          body.print-prep .pf-q th, body.print-prep .pf-sec td { -webkit-print-color-adjust: exact; print-color-adjust: exact; }
          body.print-prep .pf-q tr { break-inside: avoid; }
          body.print-prep .pf-q textarea { min-height: 2em; height: 2em; resize: none; }
        }
      `}</style>
    </section>
  );
}
