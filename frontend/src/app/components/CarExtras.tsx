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
  sections: { key: string; title: string; items: string[]; sources?: string[] }[];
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

/** What to ask, what to try and what not to pay before visiting a showroom. Ticks stay on this device. */
export function ShowroomPrep({ id, budget }: { id: number; budget?: number | null }) {
  const [d, setD] = useState<Checklist | null>(null);
  const [err, setErr] = useState(false);
  const [done, setDone] = useState<Record<string, boolean>>({});
  const key = `car-advisor:prep:${id}`;
  useEffect(() => {
    getJSON<Checklist>(`/api/v2/cars/${id}/checklist${budget ? `?budget=${budget}` : ""}`).then(setD).catch(() => setErr(true));
    try { setDone(JSON.parse(localStorage.getItem(key) || "{}")); } catch { /* storage unavailable */ }
  }, [id, budget, key]);
  const toggle = (k: string) => {
    const n = { ...done, [k]: !done[k] };
    setDone(n);
    try { localStorage.setItem(key, JSON.stringify(n)); } catch { /* storage unavailable */ }
  };
  if (err) return null;
  const total = d ? d.sections.reduce((s, x) => s + x.items.length, 0) : 0;
  const ticked = Object.values(done).filter(Boolean).length;
  return (
    <section className="panel prep" id="prep">
      <div className="prep-head">
        <div>
          <span className="sheet-kicker">KUI CAR · 1-PAGE SHOWROOM BATTLE SHEET</span>
          <h2 className="h2">คู่มือเตรียมตัวไปโชว์รูม &amp; ไฟแนนซ์ (ใบสรุป 1 แผ่น)</h2>
        </div>
        <div className="prep-head-acts">
          {d && <span className="prep-pct num">เช็กแล้ว {Math.min(ticked, total)}/{total}</span>}
          {d && (
            <button type="button" className="btn btn-primary btn-s no-print" onClick={() => window.print()}>
              🖨️ พิมพ์ / บันทึก PDF 1 แผ่น
            </button>
          )}
        </div>
      </div>
      {d && total > 0 && (
        <div className="prep-bar no-print" role="progressbar" aria-valuenow={Math.round((Math.min(ticked, total) / total) * 100)} aria-valuemin={0} aria-valuemax={100}>
          <span style={{ width: `${Math.round((Math.min(ticked, total) / total) * 100)}%` }} />
        </div>
      )}
      <p className="muted small no-print" style={{ margin: "0 0 12px" }}>
        ถือใบนี้เข้าโชว์รูมและคุยไฟแนนซ์ได้เลย — ทุกข้อระบุแหล่งที่มาจริง ไม่หลุดงบและไม่ลืมถามจุดสำคัญ (ติ๊กเก็บไว้ในเครื่องนี้ได้)
      </p>
      {d?.summary && (
        <div className="sheet-summary" aria-label="สรุปสเปกอ้างอิงบนใบโชว์รูม">
          <div><span>รุ่นรถ</span><b>{d.summary.name}</b></div>
          <div>
            <span>ราคาทางการ</span>
            <b className="num">
              {d.summary.price.toLocaleString("th-TH")} บ.
              {budget ? (d.summary.price > budget ? ` (เกินงบ +${(d.summary.price - budget).toLocaleString("th-TH")})` : ` (อยู่ในงบ)`) : ""}
            </b>
          </div>
          {d.summary.warrantyYears && (
            <div><span>รับประกัน</span><b>{d.summary.warrantyYears} ปี{d.summary.warrantyKm && d.summary.warrantyKm < 999999 ? ` / ${d.summary.warrantyKm.toLocaleString("th-TH")} กม.` : ""}</b></div>
          )}
          {d.summary.ground_clearance_mm && (
            <div><span>ใต้ท้องรถ</span><b className="num">{d.summary.ground_clearance_mm} มม.</b></div>
          )}
          {d.summary.registrations && (
            <div><span>รถจดใหม่ปี 69</span><b className="num">{d.summary.registrations.toLocaleString("th-TH")} คัน</b></div>
          )}
          {typeof d.summary.pantip_count === "number" && (
            <div><span>กระทู้ผู้ใช้ Pantip</span><b className="num">{d.summary.pantip_count} กระทู้</b></div>
          )}
        </div>
      )}
      {!d && <div className="skeleton" style={{ height: 160 }} />}
      {d && (
        <div className="prep-grid">
          {d.sections.map((s) => (
            <div key={s.key} className={`prep-sec ${s.key}`}>
              <h3 className="h3">{s.title}</h3>
              <ul>
                {s.items.map((it, i) => {
                  const k = `${s.key}:${i}`;
                  const src = s.sources?.[i];
                  return (
                    <li key={k}>
                      <label>
                        <input type="checkbox" checked={!!done[k]} onChange={() => toggle(k)} />
                        <span className={done[k] ? "done" : ""}>
                          {it}
                          {src && <em className="src-tag">ที่มา: {src}</em>}
                        </span>
                      </label>
                    </li>
                  );
                })}
              </ul>
            </div>
          ))}
        </div>
      )}
      {d && (
        <div className="sheet-sources">
          <b>แหล่งข้อมูลอ้างอิงในใบสรุปนี้:</b> สเปกและราคาทางการผู้ผลิตไทย · สถาบันทดสอบชนสากล (ASEAN NCAP / Euro NCAP / ANCAP / IIHS / JNCAP / C-NCAP / NHTSA) · {d.summary?.registrations_source || "ยอดจดทะเบียนกรมการขนส่งทางบก 2569"} · หัวข้อผู้ใช้จริงจาก Pantip · เช็กลิสต์แยกส่วนโชว์รูมและไฟแนนซ์
        </div>
      )}
      <style jsx>{`
        .prep-head { display: flex; justify-content: space-between; align-items: flex-start; gap: 12px; flex-wrap: wrap; margin-bottom: 10px; }
        .sheet-kicker { display: inline-block; font-size: 11px; font-weight: 800; letter-spacing: .05em; color: var(--accent-ink); background: var(--accent-wash); padding: 2px 8px; border-radius: 999px; margin-bottom: 4px; }
        .prep-head-acts { display: flex; align-items: center; gap: 10px; flex-wrap: wrap; }
        .prep-pct { font-size: 13px; font-weight: 700; color: var(--accent-ink); background: var(--accent-wash); padding: 4px 10px; border-radius: 999px; }
        .prep-bar { height: 6px; border-radius: 999px; background: var(--line-soft); overflow: hidden; margin: 0 0 10px; }
        .prep-bar span { display: block; height: 100%; background: var(--kc-gradient-brand, linear-gradient(110deg, #5A00D6 0%, #8B3DFF 58%, #00E5FF 100%)); border-radius: 999px; transition: width .25s ease; }
        .sheet-summary { display: flex; flex-wrap: wrap; gap: 10px 20px; padding: 10px 14px; border-radius: 14px; background: #0B1B3B; color: #fff; margin-bottom: 14px; }
        .sheet-summary div { display: grid; gap: 1px; }
        .sheet-summary span { font-size: 11px; color: #B4C2DC; }
        .sheet-summary b { font-size: 13.5px; font-weight: 700; }
        .prep-grid { display: grid; grid-template-columns: 1fr 1fr; gap: 16px 28px; margin-bottom: 14px; }
        @media (max-width: 800px) { .prep-grid { grid-template-columns: 1fr; } }
        .prep-sec.tips { grid-column: 1 / -1; background: var(--accent-wash); border-radius: 14px; padding: 12px 14px; }
        .prep-sec.money { grid-column: 1 / -1; background: #F7F9FB; border: 1px solid var(--line); border-radius: 14px; padding: 12px 14px; }
        .prep-sec ul { list-style: none; padding: 0; margin: 0; display: grid; gap: 8px; }
        .prep-sec label { display: flex; gap: 10px; align-items: flex-start; cursor: pointer; font-size: 14px; line-height: 1.55; }
        .prep-sec input { margin-top: 4px; width: 17px; height: 17px; accent-color: var(--accent); flex: none; }
        .src-tag { display: inline-block; font-style: normal; font-size: 11px; font-weight: 600; color: var(--accent-ink); background: var(--accent-wash); padding: 0 7px; border-radius: 999px; margin-left: 6px; vertical-align: middle; }
        .done { color: var(--muted); text-decoration: line-through; }
        .sheet-sources { font-size: 12px; color: var(--muted); border-top: 1px dashed var(--line); padding-top: 10px; line-height: 1.5; }
        @media print {
          .no-print { display: none !important; }
          .prep { border: 0 !important; padding: 0 !important; box-shadow: none !important; }
          .sheet-summary { background: #F3F5F7 !important; color: #0B1B3B !important; border: 1px solid #CBD5E1; -webkit-print-color-adjust: exact; print-color-adjust: exact; }
          .sheet-summary span { color: #475569 !important; }
          .prep-grid { gap: 10px 18px; }
          .prep-sec label { font-size: 11.5pt; line-height: 1.4; }
          .src-tag { border: 1px solid #CBD5E1; background: #fff !important; color: #334155 !important; font-size: 9pt; }
        }
      `}</style>
    </section>
  );
}
