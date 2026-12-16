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
  sections: { key: string; title: string; share?: number | null; applies?: boolean; must?: string[]; must_src?: string[]; must_url?: (string | null)[] }[];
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

/** Questions to take to the showroom: a tick list on screen, questions only on paper.
 *  Print shows only this list (body.print-prep). Ticks stay on this device. */
export function ShowroomPrep({ id }: { id: number; budget?: number | null }) {
  const [d, setD] = useState<Checklist | null>(null);
  const [err, setErr] = useState(false);
  const [asked, setAsked] = useState<Record<string, boolean>>({});
  const key = `car-advisor:prep-asked:${id}`;
  useEffect(() => {
    getJSON<Checklist>(`/api/v2/cars/${id}/checklist`).then(setD).catch(() => setErr(true));
    try { setAsked(JSON.parse(localStorage.getItem(key) || "{}")); } catch { /* storage unavailable */ }
  }, [id, key]);
  useEffect(() => {
    const off = () => document.body.classList.remove("print-prep");
    window.addEventListener("afterprint", off);
    return () => { window.removeEventListener("afterprint", off); off(); };
  }, []);
  const toggle = (q: string) => {
    const n = { ...asked, [q]: !asked[q] };
    setAsked(n);
    try { localStorage.setItem(key, JSON.stringify(n)); } catch { /* storage unavailable */ }
  };
  const print = () => { document.body.classList.add("print-prep"); window.print(); };
  if (err) return null;
  const parts = (d?.sections || []).filter((s) => s.must && s.must.length);
  const all = parts.flatMap((s) => s.must || []);
  const done = all.filter((q) => asked[q]).length;
  let n = 0;
  return (
    <section className="panel prep" id="prep">
      <div className="prep-bar no-print">
        <div>
          <h2 className="h2">คำถามพกไปโชว์รูม</h2>
          <p className="muted small">ถามแล้วข้อไหนก็ติ๊กไว้ (เก็บในเครื่องนี้เท่านั้น) หรือบันทึกเป็น PDF ไปใช้</p>
        </div>
        {d && <button id="prep-print" type="button" className="btn btn-primary btn-s" onClick={print}>ดาวน์โหลด PDF</button>}
      </div>
      {!d && <div className="skeleton" style={{ height: 160 }} />}
      {d && d.summary && (
        <>
          <div className="pf-top">
            <div className="pf-title">คำถามก่อนตัดสินใจซื้อ {d.summary.name}</div>
            <div className="pf-meta">KUI CAR · ราคาป้ายรุ่นเริ่มต้น {d.summary.price.toLocaleString("th-TH")} บาท · ข้อมูล ณ {new Date().toLocaleDateString("th-TH", { day: "numeric", month: "long", year: "numeric" })}</div>
          </div>
          <div className="pf-progress no-print" role="status">
            <span>ถามแล้ว {done} จาก {all.length} ข้อ</span>
            <div className="pf-track"><div style={{ width: `${all.length ? (done / all.length) * 100 : 0}%` }} /></div>
          </div>
          {parts.map((s) => (
            <div className="pf-part" key={s.key}>
              <h3 className="pf-sec">{s.title.replace(/^\d+\.\s*/, "")}</h3>
              <ul className="pf-list">
                {(s.must || []).map((q, i) => {
                  n += 1;
                  return (
                    <li key={q} className={asked[q] ? "done" : ""}>
                      <label>
                        <input type="checkbox" checked={!!asked[q]} onChange={() => toggle(q)} />
                        <span className="pf-box" aria-hidden="true" />
                        <span className="pf-text">{n}. {q}<span className="pf-src no-print">{s.must_url?.[i]
                          ? <>ที่มา: <a href={s.must_url[i]!} target="_blank" rel="noopener noreferrer" onClick={(e) => e.stopPropagation()}>{s.must_src?.[i]} (อ่านกระทู้)</a></>
                          : s.must_src?.[i]}</span></span>
                      </label>
                    </li>
                  );
                })}
              </ul>
            </div>
          ))}
          <p className="pf-foot">ราคาและโปรโมชันอาจเปลี่ยนแปลง โปรดยืนยันกับโชว์รูมก่อนชำระเงินจอง</p>
        </>
      )}
      <style jsx>{`
        .prep-bar { display: flex; justify-content: space-between; align-items: flex-start; gap: 12px; flex-wrap: wrap; margin-bottom: 12px; }
        .pf-top { margin-bottom: 10px; }
        .pf-title { font-size: 17px; font-weight: 700; }
        .pf-meta { font-size: 13px; color: var(--muted); }
        .pf-progress { font-size: 14px; margin-bottom: 6px; }
        .pf-track { height: 8px; border-radius: 4px; background: var(--line-soft); margin-top: 4px; overflow: hidden; }
        .pf-track > div { height: 100%; background: #16a34a; transition: width .2s; }
        .pf-sec { font-size: 15px; margin: 16px 0 6px; }
        .pf-list { list-style: none; margin: 0; padding: 0; }
        .pf-list li { border: 1px solid var(--line-soft); border-radius: 12px; margin-bottom: 8px; }
        .pf-list label { display: flex; gap: 12px; align-items: flex-start; padding: 12px; cursor: pointer; }
        .pf-list input { width: 22px; height: 22px; margin: 0; flex: none; accent-color: #16a34a; }
        .pf-box { display: none; }
        .pf-text { line-height: 1.55; }
        .pf-src { display: block; font-size: 12px; color: var(--muted); }
        .pf-src a { color: inherit; text-decoration: underline; }
        .pf-list li.done { background: rgba(22, 163, 74, .07); }
        .pf-list li.done .pf-text { text-decoration: line-through; color: var(--muted); }
        .pf-foot { font-size: 12px; color: var(--muted); margin: 10px 0 0; }
      `}</style>
      <style jsx global>{`
        @media print {
          @page { size: A4; margin: 12mm 14mm; }
          body.print-prep *:not(#prep):not(#prep *):not(:has(#prep)) { display: none !important; }
          body.print-prep, body.print-prep :has(#prep) { margin: 0 !important; padding: 0 !important; min-height: 0 !important; border: 0 !important; box-shadow: none !important; background: #fff !important; }
          body.print-prep .prep-bar, body.print-prep #prep .no-print { display: none !important; }
          body.print-prep .prep { border: 0 !important; padding: 0 !important; box-shadow: none !important; margin: 0 !important; background: #fff !important; }
          body.print-prep #prep, body.print-prep #prep * { color: #111 !important; }
          body.print-prep #prep { font-size: 10.5pt; }
          body.print-prep #prep .pf-top { border-bottom: 2px solid #111; padding-bottom: 6px; }
          body.print-prep #prep .pf-sec { font-size: 11pt; margin: 9px 0 3px; break-after: avoid; }
          body.print-prep #prep li { border: 0; margin: 0; background: none !important; break-inside: avoid; }
          body.print-prep #prep label { padding: 3px 0; gap: 8px; }
          body.print-prep #prep input { display: none; }
          body.print-prep #prep .pf-box { display: block; width: 11px; height: 11px; border: 1px solid #111; flex: none; margin-top: 3px; }
          body.print-prep #prep .pf-text { text-decoration: none !important; line-height: 1.35; }
        }
      `}</style>
    </section>
  );
}
