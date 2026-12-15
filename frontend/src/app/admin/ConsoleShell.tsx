"use client";

import React, { useEffect, useState } from "react";
import { apiBase } from "../lib/api";

export type ConsoleTab = "status" | "feedback";

const TABS: { key: ConsoleTab; label: string; hint: string }[] = [
  { key: "status", label: "ภาพรวมระบบ", hint: "API · ฐานข้อมูล · AI" },
  { key: "feedback", label: "ฟีดแบ็กและวิจัย", hint: "คะแนน · SUS · การคลิก" },
];

export default function ConsoleShell({
  tab, setTab, apiKey, setApiKey, onRefresh, children,
}: {
  tab: ConsoleTab;
  setTab: (t: ConsoleTab) => void;
  apiKey: string;
  setApiKey: (k: string) => void;
  onRefresh: () => void;
  children: React.ReactNode;
}) {
  const [base, setBase] = useState("");
  useEffect(() => setBase(apiBase()), []);
  return (
    <div className="kc-con">
      <aside className="kc-side">
        <a href="/" className="kc-brand" aria-label="กลับเว็บหลัก">
          {/* eslint-disable-next-line @next/next/no-img-element */}
          <img src="/brand/kui-car-on-dark.svg" alt="KUI CAR" width={118} height={52} />
        </a>
        <span className="kc-badge">CONSOLE</span>
        <nav className="kc-nav" aria-label="เมนูคอนโซล">
          {TABS.map((t) => (
            <button key={t.key} type="button" className={tab === t.key ? "on" : ""} aria-current={tab === t.key ? "page" : undefined} onClick={() => setTab(t.key)}>
              <b>{t.label}</b>
              <small>{t.hint}</small>
            </button>
          ))}
        </nav>
        <div className="kc-links">
          <span>ทางลัด</span>
          <a href="/">เปิดเว็บหลัก ↗</a>
          <a href={`${base}/docs`} target="_blank" rel="noreferrer">API Docs (Swagger) ↗</a>
          <a href={`${base}/api/cars`} target="_blank" rel="noreferrer">ข้อมูลรถ (JSON) ↗</a>
          <a href={`${base}/api/health`} target="_blank" rel="noreferrer">Health check ↗</a>
        </div>
      </aside>
      <div className="kc-main">
        <header className="kc-top">
          <h1>{TABS.find((t) => t.key === tab)?.label}</h1>
          <div className="kc-tools">
            <input
              type="password"
              value={apiKey}
              onChange={(e) => setApiKey(e.target.value)}
              placeholder="Admin API Key"
              title="Admin API Key (จำไว้ในเบราว์เซอร์เครื่องนี้ ไม่ต้องกรอกซ้ำ)"
              autoComplete="off"
            />
            <button type="button" onClick={onRefresh}>↻ รีเฟรช</button>
          </div>
        </header>
        <div className="kc-body">{children}</div>
      </div>
      <style jsx global>{`
        .kc-con { min-height: 100vh; display: grid; grid-template-columns: 248px minmax(0, 1fr); background: #171717; color: #f5f5f5; font-family: var(--font, 'Inter', 'Kanit', sans-serif); }
        .kc-side { background: #0f0f0f; border-right: 1px solid rgba(255,255,255,.08); padding: 22px 16px; display: flex; flex-direction: column; gap: 14px; position: sticky; top: 0; height: 100vh; }
        .kc-brand { display: inline-block; }
        .kc-brand img { display: block; height: auto; }
        .kc-badge { align-self: flex-start; background: #1CDCE8; color: #171717; font-weight: 800; font-size: 11px; letter-spacing: .12em; padding: 3px 9px; border-radius: 6px; }
        .kc-nav { display: flex; flex-direction: column; gap: 6px; margin-top: 6px; }
        .kc-nav button { text-align: left; background: transparent; border: 1px solid transparent; color: #d4d4d4; border-radius: 12px; padding: 11px 13px; cursor: pointer; font: inherit; display: grid; gap: 2px; }
        .kc-nav button b { font-size: 14.5px; font-weight: 700; }
        .kc-nav button small { color: #8a8a8a; font-size: 11.5px; }
        .kc-nav button:hover { background: #1f1f1f; }
        .kc-nav button.on { background: #1CDCE8; color: #171717; }
        .kc-nav button.on small { color: #2c5f63; }
        .kc-links { margin-top: auto; display: grid; gap: 4px; }
        .kc-links span { color: #7a7a7a; font-size: 11px; letter-spacing: .08em; text-transform: uppercase; margin-bottom: 4px; }
        .kc-links a { color: #bdbdbd; font-size: 13px; text-decoration: none; padding: 6px 8px; border-radius: 8px; }
        .kc-links a:hover { background: #1f1f1f; color: #1CDCE8; }
        .kc-main { min-width: 0; display: flex; flex-direction: column; }
        .kc-top { display: flex; align-items: center; justify-content: space-between; gap: 14px; flex-wrap: wrap; padding: 18px 28px; border-bottom: 1px solid rgba(255,255,255,.08); background: #171717; position: sticky; top: 0; z-index: 5; }
        .kc-top h1 { margin: 0; font-size: 22px; font-weight: 800; }
        .kc-tools { display: flex; gap: 10px; flex-wrap: wrap; }
        .kc-tools input { background: #1f1f1f; border: 1px solid rgba(255,255,255,.16); color: #f5f5f5; border-radius: 10px; padding: 9px 13px; font: 12.5px monospace; width: 220px; }
        .kc-tools input:focus { outline: 2px solid #1CDCE8; outline-offset: 1px; }
        .kc-tools button { background: #1CDCE8; color: #171717; border: 0; border-radius: 10px; padding: 9px 16px; font: inherit; font-weight: 700; font-size: 13px; cursor: pointer; }
        .kc-tools button:hover { background: #33E9F2; }
        .kc-body { padding: 26px 28px 80px; }
        @media (max-width: 860px) {
          .kc-con { grid-template-columns: 1fr; }
          .kc-side { position: static; height: auto; flex-direction: row; flex-wrap: wrap; align-items: center; padding: 14px 16px; }
          .kc-nav { flex-direction: row; margin: 0; }
          .kc-links { display: none; }
          .kc-top, .kc-body { padding-left: 16px; padding-right: 16px; }
          .kc-top { position: static; }
          .kc-tools input { width: 100%; }
        }
      `}</style>
    </div>
  );
}
