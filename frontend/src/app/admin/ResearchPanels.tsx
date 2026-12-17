"use client";

import React, { useEffect, useState } from "react";

// Research numbers for the IS report: SUS (in-app questionnaire), result clicks, flow preference.
// Reads the existing admin endpoints with the same API key as the rest of the admin page.

import { apiBase } from "../lib/api";

interface SusSummary {
  respondents: number;
  devices?: number;
  repeat_submissions?: number;
  sus_mean: number | null;
  sus_median: number | null;
  sus_sd: number | null;
  sus_min: number | null;
  sus_max: number | null;
  sus_band: string | null;
  pct_at_or_above_68: number | null;
  item_means: { item: number; text: string; positive: boolean; mean: number | null; counts?: Record<string, number> }[];
  trust_mean: number | null;
  understand_mean: number | null;
  trust_counts?: Record<string, number>;
  understand_counts?: Record<string, number>;
  respondents_table?: { no: number; created_at: string | null; flow_used: string; sus: number[]; sus_score: number; trust: number | null; understand: number | null; message: string }[];
  by_flow_used: Record<string, { n: number; sus_mean: number }>;
  comments: { created_at: string | null; sus: number; message: string }[];
}

interface ClickSummary {
  total_clicks: number;
  unique_sessions: number;
  rankings_with_a_click: number;
  pct_clicks_rank1: number | null;
  pct_clicks_top3: number | null;
  pct_clicks_top5: number | null;
  pct_first_click_rank1: number | null;
  pct_first_click_top3: number | null;
  clicks_by_rank: Record<string, number>;
  by_action: Record<string, number>;
  by_source: Record<string, number>;
  most_clicked_cars: Record<string, number>;
  all_rows?: number;
  browse?: { selects: number; clicks: number; unique_sessions: number; most_selected_cars: Record<string, number> };
  untagged_car_page_selects?: number;
}

interface SearchSummary {
  priority_importance: Record<string, { mean: number; n: number; zone_counts: Record<string, number> }>;
  searches_with_priorities: number;
}

const CARD_LABEL: Record<string, string> = { budget: "งบประมาณ", lifestyle: "การใช้งาน", design: "รูปทรงดีไซน์", powertrain: "ขุมพลัง", brand: "แบรนด์รถ" };

interface FlowPrefSummary {
  respondents: number;
  counts: Record<string, number>;
  pct: Record<string, number | null>;
  by_flow_used: Record<string, Record<string, number>>;
}

const FLOW_LABEL: Record<string, string> = {
  one_by_one: "ตอบทีละข้อ",
  three_main: "แค่ 3 เรื่องหลักแล้วคุยต่อ",
  chat_only: "คุยในแชทอย่างเดียว",
};
const USED_LABEL: Record<string, string> = { quick: "3 คำถามหลัก", steps: "ทีละข้อ", chat: "แชท", manual: "ตอบเอง", both: "ทั้งสองแบบ", compare: "หน้าเทียบรถ", unknown: "ไม่ระบุ" };
const ACTION_LABEL: Record<string, string> = {
  detail: "ดูรายละเอียด", official: "เว็บทางการ", score: "ที่มาคะแนน", showroom: "ใบโชว์รูม", compare: "เทียบ",
  chat_pick: "เลือกจากแชท", like: "ถูกใจ", pass: "ข้าม", ask: "ถามต่อ", select: "เลือกรถคันสุดท้าย",
};

const card: React.CSSProperties = { background: "#181b20", border: "1px solid rgba(255,255,255,0.08)", borderRadius: "12px", padding: "16px 20px" };
const label: React.CSSProperties = { fontSize: "12px", color: "#94A3B8" };
const big: React.CSSProperties = { fontSize: "28px", fontWeight: 800, color: "#f5f1e8", marginTop: "4px" };
const sub: React.CSSProperties = { fontSize: "11.5px", color: "#64748B", marginTop: "4px", lineHeight: 1.5 };
const pct = (v: number | null | undefined) => (v === null || v === undefined ? "—" : `${v}%`);
const num = (v: number | null | undefined, d = 1) => (v === null || v === undefined ? "—" : v.toFixed(d));
const susColor = (v: number | null) => (v === null ? "#64748B" : v >= 80.3 ? "#34D399" : v >= 68 ? "#1CDCE8" : "#F87171");

async function getJSON<T>(path: string, apiKey: string): Promise<T> {
  const res = await fetch(`${apiBase()}${path}`, { headers: { "X-API-Key": apiKey } });
  if (!res.ok) throw new Error(`${path} → ${res.status}`);
  return res.json();
}

function Section({ title, note, children, actions }: { title: string; note?: string; children: React.ReactNode; actions?: React.ReactNode }) {
  return (
    <div style={{ background: "#14171c", border: "1px solid rgba(28,220,232,0.3)", borderRadius: "14px", padding: "20px 22px", marginBottom: "22px" }}>
      <div style={{ display: "flex", justifyContent: "space-between", alignItems: "baseline", flexWrap: "wrap", gap: "8px", marginBottom: "14px" }}>
        <div>
          <h3 style={{ margin: 0, fontSize: "17px", color: "#f5f1e8" }}>{title}</h3>
          {note && <div style={{ ...sub, marginTop: "2px" }}>{note}</div>}
        </div>
        {actions}
      </div>
      {children}
    </div>
  );
}

function Bars({ rows }: { rows: { k: string; v: number; total: number }[] }) {
  return (
    <div style={{ display: "grid", gap: "8px" }}>
      {rows.map((r) => {
        const p = r.total ? Math.round((r.v / r.total) * 100) : 0;
        return (
          <div key={r.k} style={{ display: "grid", gridTemplateColumns: "minmax(120px, 220px) 1fr 70px", alignItems: "center", gap: "10px", fontSize: "13px" }}>
            <span style={{ color: "#e2e8f0" }}>{r.k}</span>
            <div style={{ height: "8px", background: "rgba(255,255,255,0.08)", borderRadius: "4px", overflow: "hidden" }}>
              <div style={{ width: `${p}%`, height: "100%", background: "#1CDCE8" }} />
            </div>
            <span style={{ color: "#94A3B8", textAlign: "right" }}>{r.v} ({p}%)</span>
          </div>
        );
      })}
    </div>
  );
}

const Q11_TEXT = "ฉันเชื่อว่ารถที่ KUI CAR แนะนำ เหมาะกับงบและการใช้งานของฉันจริง";
const Q12_TEXT = "ฉันเข้าใจว่าทำไมรถแต่ละคันได้คะแนนเท่านั้น";

const th: React.CSSProperties = { padding: "8px 8px", background: "#1f2a44", color: "#f5f1e8", fontWeight: 700, fontSize: "12px", textAlign: "center", borderBottom: "1px solid rgba(255,255,255,0.1)", whiteSpace: "nowrap", position: "sticky", top: 0 };
const td: React.CSSProperties = { padding: "7px 8px", fontSize: "12.5px", color: "#e2e8f0", textAlign: "center", borderBottom: "1px solid rgba(255,255,255,0.06)" };

// 1-5 answer cell: green = good answer, red = bad (flipped for the negative SUS items)
function answerBg(v: number | null | undefined, positive: boolean) {
  if (v === null || v === undefined) return "transparent";
  const good = positive ? v : 6 - v;
  return good >= 4 ? "rgba(52,211,153,0.22)" : good >= 3 ? "rgba(250,204,21,0.16)" : "rgba(248,113,113,0.22)";
}

function verdict(mean: number | null, positive: boolean) {
  if (mean === null) return { t: "—", c: "#64748B" };
  const good = positive ? mean : 6 - mean;
  return good >= 4 ? { t: "ดี", c: "#34D399" } : good >= 3 ? { t: "กลาง ๆ", c: "#FACC15" } : { t: "ควรปรับปรุง", c: "#F87171" };
}

function ItemTable({ sus }: { sus: SusSummary }) {
  const rows = [
    ...sus.item_means.map((it) => ({ no: it.item, text: it.text, positive: it.positive, counts: it.counts || {}, mean: it.mean, extra: false })),
    { no: 11, text: Q11_TEXT, positive: true, counts: sus.trust_counts || {}, mean: sus.trust_mean, extra: true },
    { no: 12, text: Q12_TEXT, positive: true, counts: sus.understand_counts || {}, mean: sus.understand_mean, extra: true },
  ];
  const maxCount = Math.max(1, ...rows.flatMap((r) => [1, 2, 3, 4, 5].map((k) => r.counts[String(k)] || 0)));
  return (
    <div style={{ overflowX: "auto", border: "1px solid rgba(255,255,255,0.08)", borderRadius: "10px", marginBottom: "16px" }}>
      <table style={{ width: "100%", borderCollapse: "collapse", minWidth: "760px" }}>
        <thead>
          <tr>
            <th style={th}>ข้อ</th>
            <th style={{ ...th, textAlign: "left" }}>คำถาม</th>
            {[1, 2, 3, 4, 5].map((k) => <th key={k} style={th}>ตอบ {k}</th>)}
            <th style={th}>ค่าเฉลี่ย</th>
            <th style={th}>ผล</th>
          </tr>
        </thead>
        <tbody>
          {rows.map((r) => {
            const v = verdict(r.mean, r.positive);
            return (
              <tr key={r.no} style={r.extra ? { background: "rgba(28,220,232,0.04)" } : undefined}>
                <td style={{ ...td, fontWeight: 700, color: r.positive ? "#34D399" : "#F87171" }}>{r.no}</td>
                <td style={{ ...td, textAlign: "left", lineHeight: 1.5 }}>
                  {r.text}
                  <span style={{ marginLeft: "6px", fontSize: "11px", color: "#64748B" }}>{r.extra ? "(นอก SUS)" : r.positive ? "(เชิงบวก)" : "(เชิงลบ ยิ่งต่ำยิ่งดี)"}</span>
                </td>
                {[1, 2, 3, 4, 5].map((k) => {
                  const c = r.counts[String(k)] || 0;
                  return <td key={k} style={{ ...td, background: c ? `rgba(28,220,232,${0.08 + 0.4 * (c / maxCount)})` : "transparent", color: c ? "#f5f1e8" : "#475569" }}>{c}</td>;
                })}
                <td style={{ ...td, fontWeight: 800, background: answerBg(r.mean === null ? null : Math.round(r.mean), r.positive) }}>{num(r.mean, 2)}</td>
                <td style={{ ...td, color: v.c, fontWeight: 700, whiteSpace: "nowrap" }}>{v.t}</td>
              </tr>
            );
          })}
        </tbody>
      </table>
    </div>
  );
}

function RespondentTable({ sus }: { sus: SusSummary }) {
  const rows = sus.respondents_table || [];
  if (!rows.length) return null;
  return (
    <div style={{ overflow: "auto", maxHeight: "460px", border: "1px solid rgba(255,255,255,0.08)", borderRadius: "10px", marginBottom: "14px" }}>
      <table style={{ width: "100%", borderCollapse: "collapse", minWidth: "980px" }}>
        <thead>
          <tr>
            <th style={th}>#</th>
            <th style={th}>วันที่ส่ง</th>
            <th style={th}>วิธีที่ใช้</th>
            {Array.from({ length: 10 }, (_, i) => (
              <th key={i} style={{ ...th, background: i % 2 === 0 ? "#1d4d3a" : "#5a2328" }}>ข้อ {i + 1}</th>
            ))}
            <th style={th}>SUS</th>
            <th style={th}>ข้อ 11</th>
            <th style={th}>ข้อ 12</th>
            <th style={{ ...th, textAlign: "left" }}>ความเห็น</th>
          </tr>
        </thead>
        <tbody>
          {rows.map((r) => (
            <tr key={r.no}>
              <td style={{ ...td, color: "#94A3B8" }}>{r.no}</td>
              <td style={{ ...td, whiteSpace: "nowrap", color: "#94A3B8" }}>{r.created_at || "—"}</td>
              <td style={{ ...td, whiteSpace: "nowrap" }}>{USED_LABEL[r.flow_used] || r.flow_used}</td>
              {r.sus.map((v, i) => <td key={i} style={{ ...td, background: answerBg(v, i % 2 === 0), fontWeight: 600 }}>{v}</td>)}
              <td style={{ ...td, fontWeight: 800, color: susColor(r.sus_score) }}>{num(r.sus_score)}</td>
              <td style={{ ...td, background: answerBg(r.trust, true) }}>{r.trust ?? "—"}</td>
              <td style={{ ...td, background: answerBg(r.understand, true) }}>{r.understand ?? "—"}</td>
              <td style={{ ...td, textAlign: "left", minWidth: "200px", color: "#cbd5e1" }}>{r.message || ""}</td>
            </tr>
          ))}
        </tbody>
        <tfoot>
          <tr>
            <td colSpan={3} style={{ ...td, fontWeight: 700, color: "#1CDCE8" }}>ค่าเฉลี่ย</td>
            {sus.item_means.map((it) => <td key={it.item} style={{ ...td, fontWeight: 700 }}>{num(it.mean, 2)}</td>)}
            <td style={{ ...td, fontWeight: 800, color: susColor(sus.sus_mean) }}>{num(sus.sus_mean)}</td>
            <td style={{ ...td, fontWeight: 700 }}>{num(sus.trust_mean, 2)}</td>
            <td style={{ ...td, fontWeight: 700 }}>{num(sus.understand_mean, 2)}</td>
            <td style={td} />
          </tr>
        </tfoot>
      </table>
    </div>
  );
}

function Empty({ text }: { text: string }) {
  return <div style={{ ...sub, fontSize: "13px", padding: "6px 0" }}>{text}</div>;
}

export default function ResearchPanels({ apiKey, tick }: { apiKey: string; tick: number }) {
  const [sus, setSus] = useState<SusSummary | null>(null);
  const [clicks, setClicks] = useState<ClickSummary | null>(null);
  const [flow, setFlow] = useState<FlowPrefSummary | null>(null);
  const [search, setSearch] = useState<SearchSummary | null>(null);
  const [errors, setErrors] = useState<string[]>([]);

  useEffect(() => {
    if (!apiKey) return;
    let alive = true;
    const errs: string[] = [];
    Promise.all([
      getJSON<SusSummary>("/api/feedback/sus/summary", apiKey).then(setSus).catch((e) => errs.push(e.message)),
      getJSON<ClickSummary>("/api/result-click/summary", apiKey).then(setClicks).catch((e) => errs.push(e.message)),
      getJSON<SearchSummary>("/api/search-log/summary", apiKey).then(setSearch).catch((e) => errs.push(e.message)),
      getJSON<FlowPrefSummary>("/api/feedback/flow-pref/summary", apiKey).then(setFlow).catch((e) => errs.push(e.message)),
    ]).then(() => alive && setErrors(errs));
    return () => { alive = false; };
  }, [apiKey, tick]);

  const csv = (path: string) => async () => {
    // the key goes in the X-API-Key header only (a key in the URL lands in logs and history)
    try {
      const res = await fetch(`${apiBase()}${path}`, { headers: { "X-API-Key": apiKey } });
      if (!res.ok) throw new Error(`HTTP ${res.status}`);
      const name = /filename="?([^";]+)"?/.exec(res.headers.get("content-disposition") || "")?.[1]
        || path.split("?")[0].split("/").filter(Boolean).join("_");
      const url = URL.createObjectURL(await res.blob());
      const a = document.createElement("a");
      a.href = url;
      a.download = name;
      a.click();
      setTimeout(() => URL.revokeObjectURL(url), 1000);
    } catch (e) {
      setErrors((cur) => [...cur, `ดาวน์โหลดไม่สำเร็จ: ${(e as Error).message}`]);
    }
  };
  const dlBtn = (path: string) => (
    <button type="button" onClick={csv(path)} style={{ padding: "6px 12px", background: "transparent", color: "#1CDCE8", border: "1px solid rgba(28,220,232,0.5)", borderRadius: "6px", fontSize: "12px", cursor: "pointer" }}>
      ⬇ CSV
    </button>
  );

  const xlsBtn = (path: string) => (
    <div style={{ display: "flex", gap: "8px" }}>
      <button type="button" onClick={csv(path)} style={{ padding: "6px 14px", background: "#1CDCE8", color: "#0b0d10", border: "none", borderRadius: "6px", fontSize: "12px", fontWeight: 700, cursor: "pointer" }}>
        ⬇ รายงาน Excel
      </button>
    </div>
  );

  if (!apiKey) return null;

  return (
    <div style={{ marginBottom: "8px" }}>
      {errors.length > 0 && (
        <div style={{ ...sub, color: "#f87171", marginBottom: "12px" }}>โหลดบางส่วนไม่สำเร็จ: {errors.join(" · ")}</div>
      )}

      {/* 5 ranking cards: which one users care about most */}
      <Section title="ผู้ใช้ให้ความสำคัญกับเรื่องไหนมากที่สุด (การ์ด 5 ใบ)"
        note="เรียงตามค่าเฉลี่ยระดับความสำคัญที่ผู้ใช้ตั้ง (3 = สำคัญมาก, 2 = กลาง, 1 = น้อย) จากการจัดอันดับที่บันทึกไว้">
        {!search ? <Empty text="ยังโหลดไม่ได้" /> : Object.keys(search.priority_importance || {}).length === 0 ? <Empty text="ยังไม่มีข้อมูลการจัดอันดับ" /> : (
          <div style={{ display: "grid", gap: "10px" }}>
            <div style={label}>จากการจัดอันดับ {search.searches_with_priorities} ครั้ง</div>
            {Object.entries(search.priority_importance).map(([k, v], i) => (
              <div key={k} style={{ display: "grid", gridTemplateColumns: "28px minmax(110px, 180px) 1fr 200px", alignItems: "center", gap: "10px", fontSize: "13px" }}>
                <b style={{ color: i === 0 ? "#1CDCE8" : "#94A3B8" }}>#{i + 1}</b>
                <span style={{ color: "#e2e8f0" }}>{CARD_LABEL[k] || k}</span>
                <div style={{ height: "8px", background: "rgba(255,255,255,0.08)", borderRadius: "4px", overflow: "hidden" }}>
                  <div style={{ width: `${Math.round((v.mean / 3) * 100)}%`, height: "100%", background: "#1CDCE8" }} />
                </div>
                <span style={{ color: "#94A3B8", textAlign: "right" }}>เฉลี่ย {v.mean.toFixed(2)}/3 · มาก {v.zone_counts["3"] ?? 0} · กลาง {v.zone_counts["2"] ?? 0} · น้อย {v.zone_counts["1"] ?? 0}</span>
              </div>
            ))}
          </div>
        )}
      </Section>

      {/* SUS */}
      <Section title="แบบสอบถาม SUS ในแอป (/feedback)"
        note="คะแนน SUS 0–100 (Brooke 1996) · เกณฑ์อ่านผล: 68 = ค่าเฉลี่ยทั่วไป, 80.3+ = เกรด A, ต่ำกว่า 51 = เกรด F (Sauro 2011) · นับทุกคำตอบที่ส่ง (เครื่องเดียวส่งได้หลายคน)"
        actions={<div style={{ display: "flex", gap: "8px" }}>{xlsBtn("/api/feedback/sus/xlsx")}{dlBtn("/api/feedback/sus")}</div>}>
        {!sus ? <Empty text="ยังโหลดไม่ได้" /> : sus.respondents === 0 ? <Empty text="ยังไม่มีผู้ตอบ" /> : (
          <>
            <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(190px, 1fr))", gap: "12px", marginBottom: "16px" }}>
              <div style={card}>
                <div style={label}>SUS เฉลี่ย</div>
                <div style={{ ...big, color: susColor(sus.sus_mean) }}>{num(sus.sus_mean)}<span style={{ fontSize: "13px", color: "#64748B", fontWeight: 400 }}> / 100</span></div>
                <div style={sub}>{sus.sus_band}</div>
              </div>
              <div style={card}>
                <div style={label}>ผู้ตอบ</div>
                <div style={big}>{sus.respondents}</div>
                {sus.devices != null && <div style={sub}>จาก {sus.devices} เครื่อง{sus.repeat_submissions ? ` · ${sus.repeat_submissions} คำตอบมาจากเครื่องที่เคยส่งแล้ว` : ""}</div>}
                <div style={sub}>มัธยฐาน {num(sus.sus_median)} · SD {num(sus.sus_sd)} · ต่ำสุด {num(sus.sus_min)} · สูงสุด {num(sus.sus_max)}{sus.respondents < 5 ? " · ผู้ตอบยังน้อย อย่าเพิ่งสรุป" : ""}</div>
              </div>
              <div style={card}>
                <div style={label}>ได้ 68 ขึ้นไป</div>
                <div style={big}>{pct(sus.pct_at_or_above_68)}</div>
                <div style={sub}>สัดส่วนผู้ตอบที่ให้คะแนนเท่าค่าเฉลี่ยทั่วไปหรือสูงกว่า</div>
              </div>
              <div style={card}>
                <div style={label}>ข้อ 11 เชื่อผลแนะนำ · ข้อ 12 เข้าใจเหตุผล</div>
                <div style={{ ...big, fontSize: "24px" }}>{num(sus.trust_mean, 2)} · {num(sus.understand_mean, 2)}</div>
                <div style={sub}>ค่าเฉลี่ยสเกล 1–5</div>
              </div>
            </div>
            <div style={{ ...label, marginBottom: "6px" }}>ตารางคะแนนรายข้อ: มีกี่คนตอบแต่ละระดับ (1 = ไม่เห็นด้วยอย่างยิ่ง … 5 = เห็นด้วยอย่างยิ่ง)</div>
            <ItemTable sus={sus} />
            {(sus.respondents_table || []).length > 0 && (
              <>
                <div style={{ ...label, marginBottom: "6px" }}>คะแนนรายคน (หัวเขียว = ข้อเชิงบวก ยิ่งสูงยิ่งดี · หัวแดง = ข้อเชิงลบ ยิ่งต่ำยิ่งดี · ช่องเขียว = คำตอบดี, แดง = คำตอบไม่ดี)</div>
                <RespondentTable sus={sus} />
              </>
            )}
            {Object.keys(sus.by_flow_used).length > 0 && (
              <div style={{ ...sub, fontSize: "12.5px", marginBottom: "10px" }}>
                SUS แยกตามวิธีที่ใช้: {Object.entries(sus.by_flow_used).map(([k, v]) => `${USED_LABEL[k] || k} ${v.sus_mean} (n=${v.n})`).join(" · ")}
              </div>
            )}
            {sus.comments.length > 0 && (
              <details>
                <summary style={{ cursor: "pointer", fontSize: "13px", color: "#1CDCE8" }}>ความเห็นเพิ่มเติม ({sus.comments.length})</summary>
                <ul style={{ margin: "8px 0 0", paddingLeft: "18px", fontSize: "13px", color: "#e2e8f0", lineHeight: 1.6 }}>
                  {sus.comments.map((c, i) => <li key={i}>{c.message} <span style={{ color: "#64748B" }}>(SUS {c.sus} · {c.created_at})</span></li>)}
                </ul>
              </details>
            )}
          </>
        )}
      </Section>

      {/* RESULT CLICKS */}
      <Section title="ผู้ใช้เปิดดูรถอันดับไหน (result click)"
        note="ตรวจว่าระบบจัดอันดับตรงใจไหม: ยิ่งคลิกแรกไปที่อันดับ 1 / Top 3 มาก ยิ่งแปลว่าอันดับที่ระบบให้ตรงกับที่ผู้ใช้สนใจ"
        actions={dlBtn("/api/result-click?format=csv")}>
        {!clicks ? <Empty text="ยังโหลดไม่ได้" /> : clicks.total_clicks === 0 ? <Empty text="ยังไม่มีการคลิก" /> : (
          <>
            <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(170px, 1fr))", gap: "12px", marginBottom: "16px" }}>
              <div style={card}><div style={label}>คลิกแรกที่อันดับ 1</div><div style={{ ...big, color: "#1CDCE8" }}>{pct(clicks.pct_first_click_rank1)}</div><div style={sub}>จาก {clicks.rankings_with_a_click} ผลจัดอันดับที่มีคลิก</div></div>
              <div style={card}><div style={label}>คลิกแรกใน Top 3</div><div style={{ ...big, color: "#1CDCE8" }}>{pct(clicks.pct_first_click_top3)}</div><div style={sub}>ตัวเลขหลักสำหรับรายงาน</div></div>
              <div style={card}><div style={label}>ทุกคลิก: อันดับ 1 / Top 3</div><div style={{ ...big, fontSize: "24px" }}>{pct(clicks.pct_clicks_rank1)} / {pct(clicks.pct_clicks_top3)}</div><div style={sub}>Top 5 {pct(clicks.pct_clicks_top5)}</div></div>
              <div style={card}><div style={label}>คลิกทั้งหมด</div><div style={big}>{clicks.total_clicks}</div><div style={sub}>{clicks.unique_sessions} เครื่อง</div></div>
            </div>
            <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(280px, 1fr))", gap: "18px" }}>
              <div>
                <div style={{ ...label, marginBottom: "8px" }}>จำนวนคลิกตามอันดับ</div>
                <Bars rows={Object.entries(clicks.clicks_by_rank).map(([k, v]) => ({ k: `อันดับ ${k}`, v, total: clicks.total_clicks }))} />
              </div>
              <div>
                <div style={{ ...label, marginBottom: "8px" }}>คลิกปุ่มอะไร</div>
                <Bars rows={Object.entries(clicks.by_action).map(([k, v]) => ({ k: ACTION_LABEL[k] || k, v, total: clicks.total_clicks }))} />
              </div>
            </div>
            {clicks.browse && clicks.browse.clicks > 0 && (
              <div style={{ ...sub, fontSize: "12.5px", marginTop: "12px" }}>
                แยกต่างหาก (ไม่นับในตัวเลขอันดับข้างบน): เลือกรถจากหน้ารถทั้งหมดโดยไม่ได้ตอบคำถาม {clicks.browse.selects} ครั้ง จาก {clicks.browse.unique_sessions} เครื่อง
                {Object.keys(clicks.browse.most_selected_cars).length > 0 && ` · ${Object.entries(clicks.browse.most_selected_cars).map(([k, v]) => `${k} (${v})`).join(" · ")}`}
              </div>
            )}
            {!!clicks.untagged_car_page_selects && (
              <div style={{ ...sub, fontSize: "12.5px", marginTop: "8px", color: "#FBBF24" }}>
                มี {clicks.untagged_car_page_selects} แถวเก่าที่กดเลือกรถจากหน้ารายละเอียด ซึ่งแยกไม่ได้ว่ามาจากผลแนะนำหรือหน้ารถทั้งหมด จึงไม่นับในตัวเลขอันดับ (ดู docs/sql/tag_browse_selects.sql)
              </div>
            )}
            {Object.keys(clicks.most_clicked_cars).length > 0 && (
              <div style={{ ...sub, fontSize: "12.5px", marginTop: "12px" }}>
                รถที่ถูกเปิดบ่อย: {Object.entries(clicks.most_clicked_cars).map(([k, v]) => `${k} (${v})`).join(" · ")}
              </div>
            )}
          </>
        )}
      </Section>

      {/* FLOW PREFERENCE */}
      <Section title="ผู้ใช้ชอบถามแบบไหน (flow preference)"
        note="คำถามในแชทหลังเห็นผลแรก: ตอบทีละข้อ หรือแค่ 3 เรื่องหลักแล้วคุยต่อ · นับคำตอบล่าสุดต่อเครื่อง">
        {!flow ? <Empty text="ยังโหลดไม่ได้" /> : flow.respondents === 0 ? <Empty text="ยังไม่มีผู้ตอบ" /> : (
          <>
            <div style={{ ...label, marginBottom: "8px" }}>ผู้ตอบ {flow.respondents} คน</div>
            <Bars rows={Object.entries(flow.counts).map(([k, v]) => ({ k: FLOW_LABEL[k] || k, v, total: flow.respondents }))} />
            {Object.keys(flow.by_flow_used).length > 0 && (
              <div style={{ ...sub, fontSize: "12.5px", marginTop: "12px" }}>
                แยกตามเส้นทางที่ผู้ใช้ผ่านจริง: {Object.entries(flow.by_flow_used).map(([used, c]) =>
                  `${USED_LABEL[used] || used} → ${Object.entries(c).filter(([, n]) => n > 0).map(([k, n]) => `${FLOW_LABEL[k] || k} ${n}`).join(", ") || "-"}`).join(" · ")}
              </div>
            )}
          </>
        )}
      </Section>
    </div>
  );
}
