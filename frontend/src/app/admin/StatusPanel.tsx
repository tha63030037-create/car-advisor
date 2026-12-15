"use client";

import React, { useCallback, useEffect, useState } from "react";
import { apiBase } from "../lib/api";

type Level = "ok" | "warn" | "bad" | "idle";
interface Check { key: string; name: string; level: Level; detail: string; ms?: number }

const COLOR: Record<Level, string> = { ok: "#38C498", warn: "#F5B942", bad: "#F87171", idle: "#6b6b6b" };
const card: React.CSSProperties = { background: "#1f1f1f", border: "1px solid rgba(255,255,255,.08)", borderRadius: 14, padding: "16px 18px" };

async function timed(url: string, init?: RequestInit) {
  const t0 = performance.now();
  const res = await fetch(url, { cache: "no-store", ...init });
  const text = await res.text();
  return { res, text, ms: Math.round(performance.now() - t0) };
}

export default function StatusPanel({ apiKey, refreshSignal }: { apiKey: string; refreshSignal: number }) {
  const [checks, setChecks] = useState<Check[]>([]);
  const [health, setHealth] = useState<Record<string, string> | null>(null);
  const [at, setAt] = useState<string>("");
  const [busy, setBusy] = useState(false);
  const [shownBase, setShownBase] = useState("");
  useEffect(() => setShownBase(apiBase()), []);

  const run = useCallback(async () => {
    setBusy(true);
    const base = apiBase();
    const out: Check[] = [];
    let h: Record<string, string> | null = null;

    try {
      const { res, text, ms } = await timed(`${base}/api/health`);
      if (res.ok) {
        h = JSON.parse(text);
        out.push({ key: "api", name: "API (FastAPI)", level: ms > 3000 ? "warn" : "ok", detail: ms > 3000 ? "ตอบช้า" : "ทำงานปกติ", ms });
        out.push({ key: "db", name: "ฐานข้อมูลฟีดแบ็ก", level: h?.feedback_db ? "ok" : "warn", detail: h?.feedback_db ? `ใช้ ${h.feedback_db}` : "ไม่ระบุ" });
        const llmOff = !h?.llm || h.llm.startsWith("none");
        out.push({ key: "llm", name: "AI (LLM)", level: llmOff ? "warn" : "ok", detail: llmOff ? "ไม่มี key — ใช้โหมดกฎ (rules)" : `ผู้ให้บริการ: ${h?.llm}` });
      } else {
        out.push({ key: "api", name: "API (FastAPI)", level: "bad", detail: `HTTP ${res.status}`, ms });
      }
    } catch (e) {
      out.push({ key: "api", name: "API (FastAPI)", level: "bad", detail: "เชื่อมต่อไม่ได้" });
    }

    try {
      const { res, text, ms } = await timed(`${base}/api/cars`);
      if (res.ok) {
        const n = (JSON.parse(text) as unknown[]).length;
        out.push({ key: "cars", name: "ข้อมูลรถ", level: n > 0 ? "ok" : "warn", detail: `${n} รุ่น · ${(text.length / 1024).toFixed(0)} KB · แหล่ง ${h?.cars_source ?? "-"}`, ms });
      } else out.push({ key: "cars", name: "ข้อมูลรถ", level: "bad", detail: `HTTP ${res.status}`, ms });
    } catch {
      out.push({ key: "cars", name: "ข้อมูลรถ", level: "bad", detail: "ดึงข้อมูลไม่ได้" });
    }

    try {
      const { res, ms } = await timed(`${base}/api/v2/options`);
      out.push({ key: "opts", name: "ตัวเลือกแบบสอบถาม (v2)", level: res.ok ? "ok" : "bad", detail: res.ok ? "พร้อมใช้งาน" : `HTTP ${res.status}`, ms });
    } catch {
      out.push({ key: "opts", name: "ตัวเลือกแบบสอบถาม (v2)", level: "bad", detail: "เชื่อมต่อไม่ได้" });
    }

    if (!apiKey) {
      out.push({ key: "admin", name: "สิทธิ์แอดมิน", level: "idle", detail: "ยังไม่ได้ใส่ Admin API Key" });
    } else {
      try {
        const { res, ms } = await timed(`${base}/api/feedback/summary`, { headers: { "X-API-Key": apiKey } });
        out.push({
          key: "admin", name: "สิทธิ์แอดมิน",
          level: res.ok ? "ok" : "bad",
          detail: res.ok ? "key ถูกต้อง" : res.status === 401 || res.status === 403 ? "key ไม่ถูกต้อง หรือเซิร์ฟเวอร์ยังไม่ได้ตั้ง FEEDBACK_ADMIN_KEY" : `HTTP ${res.status}`,
          ms,
        });
      } catch {
        out.push({ key: "admin", name: "สิทธิ์แอดมิน", level: "bad", detail: "เชื่อมต่อไม่ได้" });
      }
    }

    setHealth(h);
    setChecks(out);
    setAt(new Date().toLocaleTimeString("th-TH"));
    setBusy(false);
  }, [apiKey]);

  useEffect(() => {
    run();
    const id = setInterval(run, 30000);
    return () => clearInterval(id);
  }, [run, refreshSignal]);

  const bad = checks.filter((c) => c.level === "bad").length;
  const warn = checks.filter((c) => c.level === "warn").length;
  const overall: Level = !checks.length ? "idle" : bad ? "bad" : warn ? "warn" : "ok";
  const headline = !checks.length ? "กำลังตรวจ…" : bad ? `มี ${bad} จุดที่มีปัญหา` : warn ? `ทำงานอยู่ แต่มี ${warn} จุดที่ควรดู` : "ทุกระบบทำงานปกติ";

  return (
    <div style={{ maxWidth: 1000 }}>
      <div style={{ ...card, display: "flex", alignItems: "center", gap: 14, borderColor: COLOR[overall], marginBottom: 20 }}>
        <span style={{ width: 14, height: 14, borderRadius: 99, background: COLOR[overall], boxShadow: `0 0 12px ${COLOR[overall]}` }} aria-hidden />
        <div style={{ flex: 1 }}>
          <div style={{ fontSize: 18, fontWeight: 800 }}>{headline}</div>
          <div style={{ fontSize: 12.5, color: "#9a9a9a", marginTop: 2 }}>
            ตรวจล่าสุด {at || "—"} {busy ? "· กำลังตรวจ…" : "· อัปเดตอัตโนมัติทุก 30 วินาที"}
          </div>
        </div>
      </div>

      <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(280px, 1fr))", gap: 14 }}>
        {checks.map((c) => (
          <div key={c.key} style={card}>
            <div style={{ display: "flex", alignItems: "center", gap: 9 }}>
              <span style={{ width: 10, height: 10, borderRadius: 99, background: COLOR[c.level] }} aria-hidden />
              <b style={{ fontSize: 15 }}>{c.name}</b>
              {c.ms !== undefined && <span style={{ marginLeft: "auto", fontSize: 12, color: "#8a8a8a" }}>{c.ms} ms</span>}
            </div>
            <div style={{ fontSize: 13.5, color: "#c9c9c9", marginTop: 8, lineHeight: 1.5 }}>{c.detail}</div>
          </div>
        ))}
      </div>

      <div style={{ ...card, marginTop: 20 }}>
        <div style={{ fontSize: 12, color: "#8a8a8a", letterSpacing: ".06em", textTransform: "uppercase", marginBottom: 8 }}>การตั้งค่าที่เซิร์ฟเวอร์รายงาน</div>
        <div style={{ display: "grid", gridTemplateColumns: "auto 1fr", gap: "6px 18px", fontSize: 13.5 }}>
          <span style={{ color: "#8a8a8a" }}>ที่อยู่ API</span><code style={{ color: "#1CDCE8" }}>{shownBase}</code>
          <span style={{ color: "#8a8a8a" }}>ผู้ให้บริการ AI</span><span>{health?.llm ?? "—"}</span>
          <span style={{ color: "#8a8a8a" }}>ฐานข้อมูลฟีดแบ็ก</span><span>{health?.feedback_db ?? "—"}</span>
          <span style={{ color: "#8a8a8a" }}>แหล่งข้อมูลรถ</span><span>{health?.cars_source ?? "—"}</span>
          <span style={{ color: "#8a8a8a" }}>ข้อความจาก API</span><span>{health?.message ?? "—"}</span>
        </div>
        <div style={{ fontSize: 12, color: "#7a7a7a", marginTop: 12 }}>ไม่แสดงค่า key หรือ secret ใดๆ — หน้านี้เห็นเพียงสถานะ</div>
      </div>
    </div>
  );
}
