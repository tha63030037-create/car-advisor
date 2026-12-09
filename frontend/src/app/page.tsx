"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import React, { useEffect, useMemo, useState } from "react";
import { CarPhoto, useCatalogue } from "./components/Site";
import { baht, BODY_TH, CARDS, CRIT_COLOR, FUEL_TH, Key, postJSON, RecommendResponse, Result } from "./lib/api";
import { recommendationReason } from "./lib/recommendationReason";

/* Example buyers use the same scoring endpoint as the advisor. */
const PERSONAS: { key: string; label: string; brief: string; criteria: Record<string, unknown> }[] = [
  {
    key: "family", label: "ครอบครัวมีลูกเล็ก", brief: "งบ 1.3 ล้าน · มีลูกเล็กและพาผู้ใหญ่ไปด้วย · มองหา SUV",
    criteria: { budget: 1300000, lifestyles: ["kids", "people"], body_preferred: ["suv"], seats_min: 5, priorities: { budget: 2, lifestyle: 3, design: 1, powertrain: 2 }, fuel_preferred: ["hybrid", "ev"] },
  },
  {
    key: "city", label: "ขับในเมือง งบจำกัด", brief: "งบ 7 แสน · ขับไปทำงานทุกวัน · อยากประหยัด",
    criteria: { budget: 700000, lifestyles: ["city"], body_preferred: ["hatchback", "sedan"], priorities: { budget: 3, lifestyle: 2, design: 1, powertrain: 1 }, fuel_preferred: ["any"] },
  },
  {
    key: "trip", label: "สายเที่ยว แคมปิ้ง", brief: "งบ 1.6 ล้าน · ขับต่างจังหวัดบ่อย · ขนของเยอะ",
    criteria: { budget: 1600000, lifestyles: ["offroad", "long_trips", "bulky"], body_preferred: ["suv", "ppv"], priorities: { budget: 2, lifestyle: 3, design: 2, powertrain: 1 }, fuel_preferred: ["diesel", "hybrid"] },
  },
  {
    key: "sedan", label: "ซีดานไฟฟ้า หน้าตาดี", brief: "งบ 1.5 ล้าน · รถไฟฟ้าเท่านั้น · ดีไซน์สำคัญที่สุด",
    criteria: { budget: 1500000, lifestyles: ["city", "long_trips"], fuel_only: ["ev"], body_preferred: ["sedan"], priorities: { budget: 2, lifestyle: 2, design: 3, powertrain: 3 }, fuel_preferred: ["ev"] },
  },
  {
    key: "work", label: "ใช้ทำงาน ขนของ", brief: "งบ 1 ล้าน · บรรทุกของ วิ่งไกล · คุ้มค่าที่สุด",
    criteria: { budget: 1000000, lifestyles: ["cargo", "long_trips"], body_preferred: ["pickup"], priorities: { budget: 3, lifestyle: 3, design: 1, powertrain: 1 }, fuel_preferred: ["diesel"] },
  },
];

const QUICK_PILLS: { label: string; icon: string; href: string; highlight?: boolean }[] = [
  { label: "EV ไฟฟ้า", icon: "⚡", href: "/cars?fuel=ev", highlight: true },
  { label: "ไฮบริด", icon: "🔋", href: "/cars?fuel=hybrid" },
  { label: "SUV", icon: "🚙", href: "/cars?body=suv" },
  { label: "ซีดาน", icon: "🚗", href: "/cars?body=sedan" },
  { label: "แฮทช์แบ็ก", icon: "🚘", href: "/cars?body=hatchback" },
  { label: "กระบะ", icon: "🛻", href: "/cars?body=pickup" },
  { label: "7+ ที่นั่ง", icon: "👨‍👩‍👧‍👦", href: "/cars?seats=7" },
  { label: "ไม่เกิน 8 แสน", icon: "💰", href: "/cars?maxPrice=800000" },
  { label: "NCAP 5 ดาว", icon: "⭐", href: "/cars?ncap5=1" },
];

const BROWSE_CARDS: { label: string; tag: string; href: string; img: string; alt: string; rear?: boolean }[] = [
  { label: "ไฮบริดยอดนิยม", tag: "ประหยัดน้ำมัน", href: "/cars?fuel=hybrid", img: "/cars/home/card-1.png", alt: "Honda HR-V e:HEV" },
  { label: "ไม่เกิน 6 แสน", tag: "รถคันแรกคุ้มสุด", href: "/cars?maxPrice=600000", img: "/cars/home/card-2.png", alt: "BYD Dolphin" },
  { label: "ไม่เกิน 1 ล้าน", tag: "ช่วงราคาฮิต", href: "/cars?maxPrice=1000000", img: "/cars/home/card-3.png", alt: "Mitsubishi Xforce HEV" },
  { label: "ไม่เกิน 1.5 ล้าน", tag: "รุ่นพรีเมียม", href: "/cars?maxPrice=1500000", img: "/cars/home/card-4.png", alt: "Tesla Model 3" },
  { label: "EV ไฟฟ้าล้วน", tag: "97 รุ่นครบระยะ", href: "/cars?fuel=ev", img: "/cars/home/card-5.png", alt: "Kia EV5" },
  { label: "ดูครบ 263 รุ่น", tag: "ภาพสตูดิโอ 3 มุม", href: "/cars", img: "/cars/home/card-6.png", alt: "MINI Cooper SE ด้านท้าย", rear: true },
];

const COMPARE_SHORTCUTS: { label: string; href: string }[] = [
  { label: "⚡ EV 5–8 แสน (Dolphin · Atto 3 · Aion Y)", href: "/compare?ids=82,83,96" },
  { label: "🔋 SUV ไฮบริด (Cross · HR-V · Jolion)", href: "/compare?ids=6,29,89" },
  { label: "🚗 อีโคคาร์ (Yaris Ativ · City · Almera)", href: "/compare?ids=1,22,46" },
];

// a representative real photo per body type for the browse tiles
const BODY_PICK: Record<string, number> = { suv: 71, sedan: 130, hatchback: 82, ppv: 12, mpv: 21, pickup: 54, coupe: 105 };

const KEYS: Key[] = CARDS.map((card) => card.key);

function ScoreBar({ r }: { r: Result }) {
  const total = KEYS.reduce((s, k) => s + (r.contribution[k] || 0), 0) || 1;
  return (
    <div className="sbar" role="img" aria-label={KEYS.map((k) => `${CARDS.find((c) => c.key === k)!.short} ${Math.round(r.contribution[k] || 0)}`).join(" · ")}>
      {KEYS.map((k) => (
        <span key={k} style={{ flexGrow: (r.contribution[k] || 0) / total, background: CRIT_COLOR[k] }} />
      ))}
    </div>
  );
}

export default function Home() {
  const router = useRouter();
  const { cars } = useCatalogue();
  const [results, setResults] = useState<Record<string, Result[]>>({});
  const [failed, setFailed] = useState<Record<string, boolean>>({});
  const [p, setP] = useState(0);
  const [heroTab, setHeroTab] = useState<"find" | "ai" | "compare">("find");
  const [heroQuery, setHeroQuery] = useState("");
  const [heroFocus, setHeroFocus] = useState(false);

  useEffect(() => {
    let live = true;
    PERSONAS.forEach((ps) => {
      postJSON<RecommendResponse>("/api/v2/recommend", { ...ps.criteria, payment: "cash", top_n: 3 })
        .then((d) => live && setResults((m) => ({ ...m, [ps.key]: d.results })))
        .catch(() => live && setFailed((m) => ({ ...m, [ps.key]: true })));
    });
    return () => { live = false; };
  }, []);

  const persona = PERSONAS[p];
  const top = results[persona.key];
  const lead = top?.[0];

  const brands = useMemo(() => new Set(cars?.map((c) => c.brand)).size, [cars]);
  const studioCount = useMemo(() => cars?.filter((c) => Boolean(c.photo?.angles)).length ?? 0, [cars]);
  const bodyCounts = useMemo(() => {
    const m: Record<string, number> = {};
    cars?.forEach((c) => (m[c.bodyType] = (m[c.bodyType] || 0) + 1));
    return m;
  }, [cars]);
  const bodyPhoto = (k: string) => cars?.find((c) => c.id === BODY_PICK[k]) || cars?.find((c) => c.bodyType === k && !c.photo_is_ai_generated);

  const heroMatches = useMemo(() => {
    const t = heroQuery.trim().toLowerCase();
    if (!t || !cars) return [];
    const terms = t.split(/\s+/);
    return cars.filter((c) => terms.every((term) => `${c.brand} ${c.name}`.toLowerCase().includes(term))).slice(0, 5);
  }, [cars, heroQuery]);

  const submitHeroSearch = (e: React.FormEvent) => {
    e.preventDefault();
    const q = heroQuery.trim();
    router.push(q ? `/cars?q=${encodeURIComponent(q)}` : "/cars");
  };

  return (
    <div className="home">
      {/* -------------------------------------------------- KUI CAR Premium Midnight Navy Hero */}
      <section className="cw-hero" aria-labelledby="home-title">
        <div className="cw-hero-bg" aria-hidden>
          <span className="cw-k-beam cw-k-beam-1" />
          <span className="cw-k-beam cw-k-beam-2" />
        </div>

        <div className="wrap cw-hero-grid">
          <div className="cw-head">
            <p className="cw-eyebrow">
              <span className="cw-dot" aria-hidden />
              KUI CAR (คุยคาร์) · Your Vibe. Your Ride. · รถใหม่ {cars ? cars.length : 263} รุ่นในไทย
            </p>
            <h1 id="home-title">รถที่ใช่ การตัดสินใจที่มั่นใจ</h1>
            <p className="cw-lead">ไม่ต้องเก่งเรื่องรถ ก็เลือกรถเก่งได้</p>
            <p className="cw-sub">
              เราไม่ได้แค่รู้เรื่องรถ แต่เราเข้าใจคุณ — ให้น้องรูม (VROOMI) ช่วยจับคู่รถที่เข้ากับไลฟ์สไตล์และงบจาก {cars ? cars.length : 263} รุ่นในไทย พร้อมเหตุผลและค่างวดใน 2 นาที
            </p>
            <div className="cw-hero-acts">
              <Link href="/advisor?mode=chat" className="cw-hero-primary">
                <span className="cw-dot" aria-hidden />
                ให้รูมช่วยเลือกรถ ↗
              </Link>
              <Link href="/cars" className="cw-hero-secondary">
                สำรวจรถทั้งหมด {cars ? cars.length : 263} รุ่น
              </Link>
            </div>
          </div>

          <div className="cw-hero-visual" aria-hidden>
            <div className="cw-visual-card">
              <span className="cw-visual-slash" />
              {/* eslint-disable-next-line @next/next/no-img-element */}
              <img src="/cars/home/hero-mini.png" alt="" className="cw-visual-car" />
              <div className="cw-visual-room">
                {/* eslint-disable-next-line @next/next/no-img-element */}
                <img src="/mascot/room-34.png" alt="" className="cw-visual-mascot" />
                <div>
                  <strong>น้องรูม (VROOMI)</strong>
                  <span>AI Car Bestie · จับคู่ให้ตรงไลฟ์สไตล์คุณ</span>
                </div>
              </div>
            </div>
          </div>
        </div>
      </section>

      {/* ------------------------------------------- Floating Command Search Card */}
      <div className="wrap cw-dock-wrap">
        <div className="cw-dock">
          <div className="cw-tabs" role="tablist" aria-label="เลือกวิธีเริ่มค้นหารถ">
            <button type="button" role="tab" aria-selected={heroTab === "find"} className={heroTab === "find" ? "on" : ""} onClick={() => setHeroTab("find")}>
              ค้นหารถในไทย
            </button>
            <button type="button" role="tab" aria-selected={heroTab === "ai"} className={heroTab === "ai" ? "on" : ""} onClick={() => setHeroTab("ai")}>
              คุยกับน้องรูม AI
            </button>
            <button type="button" role="tab" aria-selected={heroTab === "compare"} className={heroTab === "compare" ? "on" : ""} onClick={() => setHeroTab("compare")}>
              เทียบรถ 3 มุม
            </button>
          </div>

          {heroTab === "find" && (
            <div className="cw-panel">
              <form className="cw-search" onSubmit={submitHeroSearch} role="search" aria-label="ค้นหารุ่นรถ">
                <input
                  type="search"
                  placeholder="พิมพ์รุ่นรถหรือแบรนด์ เช่น Corolla Cross, BYD, Civic…"
                  value={heroQuery}
                  onFocus={() => setHeroFocus(true)}
                  onBlur={() => setTimeout(() => setHeroFocus(false), 160)}
                  onChange={(e) => { setHeroQuery(e.target.value); setHeroFocus(true); }}
                  autoComplete="off"
                />
                <button type="submit" className="cw-search-btn" aria-label="ค้นหารถ">
                  <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.5" strokeLinecap="round" strokeLinejoin="round" aria-hidden>
                    <circle cx="11" cy="11" r="7" />
                    <path d="m20 20-3.5-3.5" />
                  </svg>
                </button>
                {heroFocus && heroMatches.length > 0 && (
                  <div className="cw-suggest" role="listbox">
                    {heroMatches.map((c) => (
                      <button
                        key={c.id}
                        type="button"
                        className="cw-sug-item"
                        onMouseDown={(e) => { e.preventDefault(); router.push(`/car/${c.id}`); }}
                      >
                        <CarPhoto photo={c.photo} alt="" className="cw-sug-img" />
                        <span className="cw-sug-info">
                          <strong>{c.name}</strong>
                          <small>{BODY_TH[c.bodyType] || c.bodyType} · {FUEL_TH[c.fuelType] || c.fuelType}</small>
                        </span>
                        <span className="cw-sug-price num">{baht(c.price)} บ.</span>
                      </button>
                    ))}
                  </div>
                )}
              </form>
              <div className="cw-helper">
                <span>หรือให้ AI ช่วยจัดอันดับให้ทันที</span>
                <Link href="/advisor?mode=chat" className="cw-outline-btn cw-room-btn">
                  {/* eslint-disable-next-line @next/next/no-img-element */}
                  <img src="/mascot/room-avatar.png" alt="" className="cw-room-mini" />
                  คุยกับน้องรูม ↗
                </Link>
                <Link href="/advisor?mode=manual" className="cw-ghost-link">ตอบคำถามสั้นๆ</Link>
              </div>
            </div>
          )}

          {heroTab === "ai" && (
            <div className="cw-panel cw-panel-ai">
              <div className="cw-ai-intro">
                {/* eslint-disable-next-line @next/next/no-img-element */}
                <img src="/mascot/room-34.png" alt="น้องรูม (VROOMI) เพื่อนซี้ AI ด้านรถยนต์ของ KUI CAR" className="cw-ai-mascot" />
                <div className="cw-ai-text">
                  <p className="cw-ai-copy">เล่าให้ &quot;น้องรูม (VROOMI)&quot; เพื่อนซี้ด้านรถของ KUI CAR ฟังเป็นภาษาพูดได้เลย เช่น มีลูก 2 คน งบ 9 แสน ขับในเมือง เราเข้าใจคุณก่อนจับคู่รถจาก {cars ? cars.length : 263} รุ่นให้ทันที</p>
                  <div className="cw-ai-actions">
                    <Link href="/advisor?mode=chat" className="cw-cta-mint">เริ่มคุยกับน้องรูม (VROOMI) ↗</Link>
                    <Link href="/advisor?mode=manual" className="cw-outline-btn">ตอบคำถามสั้นๆ</Link>
                  </div>
                </div>
              </div>
            </div>
          )}

          {heroTab === "compare" && (
            <div className="cw-panel cw-panel-cmp">
              <p className="cw-ai-copy">เลือกคู่เทียบยอดฮิตในไทย หรือกดเลือกเองสูงสุด 3 คัน พร้อมปุ่มสลับมุมมอง 3 มุมพร้อมกัน</p>
              <div className="cw-cmp-chips">
                {COMPARE_SHORTCUTS.map((s) => (
                  <Link key={s.href} href={s.href} className="cw-cmp-chip">{s.label}</Link>
                ))}
                <Link href="/compare" className="cw-outline-btn">เปิดหน้าเทียบรถ →</Link>
              </div>
            </div>
          )}
        </div>
      </div>

      {/* ----------------------------------------------- Quick Category Pill Strip */}
      <section className="wrap cw-pills-sec" aria-label="หมวดหมู่ยอดนิยม">
        <div className="cw-pills">
          {QUICK_PILLS.map((pill) => (
            <Link key={pill.label} href={pill.href} className={`cw-pill ${pill.highlight ? "hi" : ""}`}>
              <span aria-hidden>{pill.icon}</span> {pill.label}
            </Link>
          ))}
        </div>
      </section>

      {/* --------------------------------------- 6 Tall Editorial Cards (Carwow) */}
      <section className="wrap cw-browse" aria-labelledby="browse-deals-title">
        <h2 id="browse-deals-title" className="cw-section-title">เลือกดูตามงบและสไตล์</h2>
        <div className="cw-cards6">
          {BROWSE_CARDS.map((card) => (
            <Link key={card.label} href={card.href} className={`cw-card ${card.rear ? "is-rear" : ""}`}>
              <span className="cw-card-tag">{card.tag}</span>
              <span className="cw-card-stage">
                {/* eslint-disable-next-line @next/next/no-img-element */}
                <img src={card.img} alt={card.alt} loading="eager" />
              </span>
              <span className="cw-card-label">
                {card.label === "ดูครบ 263 รุ่น" && cars ? `ดูครบ ${cars.length} รุ่น` : card.label}
                <span className="cw-card-arr" aria-hidden> →</span>
              </span>
            </Link>
          ))}
        </div>
      </section>

      {/* -------------------------------------------------- Live AI Persona Demo */}
      <section className="wrap block" aria-labelledby="demo-title">
        <h2 className="h2 big" id="demo-title">ลองดูว่าระบบ AI แนะนำรถยังไง</h2>
        <p className="muted sub" id="try-q">เลือกโจทย์ตัวอย่างเพื่อดู 3 อันดับที่ระบบคำนวณจริงจากฐานข้อมูล {cars ? cars.length : 263} รุ่น</p>
        <div className="personas" role="group" aria-labelledby="try-q">
          {PERSONAS.map((ps, k) => (
            <button
              key={ps.key}
              type="button"
              aria-pressed={k === p}
              className={k === p ? "on" : ""}
              onClick={() => setP(k)}
            >
              {ps.label}
            </button>
          ))}
        </div>

        <div className="showroom" aria-live="polite">
          <div className="floor">
            {lead && <CarPhoto key={lead.id} photo={lead.photo} alt={lead.name} className="car-photo" />}
            {!top && !failed[persona.key] && <p className="floor-message">กำลังจัดอันดับรถ…</p>}
            {failed[persona.key] && <p className="floor-message">โหลดผลตัวอย่างไม่สำเร็จ</p>}
            {top?.length === 0 && <p className="floor-message">ไม่พบรถที่ตรงกับโจทย์นี้</p>}
          </div>

          {lead && (
            <div className="verdict" key={persona.key}>
              <p className="v-brief">โจทย์ตัวอย่าง: {persona.brief}</p>
              <p className="v-rank">ตัวอย่างผลลัพธ์ · อันดับ 1</p>
              <h3 className="v-name">{lead.name}</h3>
              <p className="v-meta">
                <span className="num">{baht(lead.price)} บาท</span>
                <span className="v-match num">เข้ากับโจทย์นี้ {Math.round(lead.score)}%</span>
                {lead.over_budget && <span className="badge warn">{lead.over_budget.label}</span>}
              </p>
              <div className="home-result-reason">
                {/* eslint-disable-next-line @next/next/no-img-element */}
                <img src="/mascot/room-avatar.png" alt="" className="reason-av" />
                <div><strong>ทำไมรูมเลือกคันนี้ให้โจทย์ตัวอย่างนี้</strong>{recommendationReason(lead)}</div>
              </div>
              <ScoreBar r={lead} />
              <ul className="legend">
                {KEYS.map((k) => (
                  <li key={k}><i style={{ background: CRIT_COLOR[k] }} />{CARDS.find((c) => c.key === k)!.short}</li>
                ))}
              </ul>
              <ol className="runners" start={2} role="list">
                {top!.slice(1, 3).map((r) => (
                  <li key={r.id}>
                    <Link href={`/car/${r.id}`}>
                      <span className="r-rank"><span className="sr-only">อันดับ </span>{r.rank}</span>
                      <CarPhoto photo={r.photo} alt="" className="r-img" />
                      <span className="r-copy">
                        <strong>{r.name}</strong>
                        <span className="r-reason">{baht(r.price)} บาท{r.over_budget && <span className="r-budget"> · {r.over_budget.label}</span>}</span>
                        <span className="r-reason">{recommendationReason(r)}</span>
                      </span>
                      <span className="r-score num">{Math.round(r.score)}%</span>
                    </Link>
                  </li>
                ))}
              </ol>
              <Link href={`/car/${lead.id}`} className="link v-more">ดูรายละเอียด {lead.name} ↗</Link>
            </div>
          )}
        </div>
        <div className="demo-cta">
          <span>อยากรู้ว่าคันไหนเหมาะกับชีวิตและงบของคุณจริงๆ?</span>
          <div className="demo-cta-acts">
            <Link href="/advisor?mode=chat" className="btn btn-primary btn-s">ให้รูมช่วยเลือกรถของคุณ ↗</Link>
            <Link href="/advisor?mode=manual" className="btn btn-ghost btn-s">📝 ตอบคำถามสั้นๆ</Link>
          </div>
        </div>
      </section>

      {/* ----------------------------------------------------- the 5 cards */}
      <section className="wrap block">
        <h2 className="h2 big">{CARDS.length} เรื่องที่ใช้จัดอันดับรถ</h2>
        <p className="muted sub">เลือกว่าเรื่องไหนสำคัญกับคุณมากที่สุด ระบบจะให้น้ำหนักเรื่องนั้นเพิ่มเมื่อจัดอันดับรถ</p>
        <div className="cards5">
          {CARDS.map((c) => (
            <div key={c.key} className="c5" style={{ ["--c" as string]: CRIT_COLOR[c.key] }}>
              <span className="c5-ic" aria-hidden>{c.icon}</span>
              <span className="c5-l">{c.label}</span>
              <span className="c5-h">{c.hint}</span>
            </div>
          ))}
        </div>
      </section>

      {/* -------------------------------------------------- browse by body */}
      <section className="wrap block">
        <div className="row-head">
          <h2 className="h2 big">ดูตามประเภทรถ</h2>
          <Link href="/cars" className="link">ดูรถทั้งหมด →</Link>
        </div>
        <div className="bodies">
          {Object.entries(BODY_TH).filter(([k]) => bodyCounts[k]).map(([k, label]) => {
            const c = bodyPhoto(k);
            return (
              <Link key={k} href={`/cars?body=${k}`} className="body-tile">
                {c && <CarPhoto photo={c.photo} alt="" className="bt-img" />}
                <span className="bt-l">{label}</span>
                <span className="bt-n num">{bodyCounts[k]} รุ่น</span>
              </Link>
            );
          })}
        </div>
      </section>

      {/* ------------------------------------------------------- steps */}
      <section className="wrap block">
        <h2 className="h2 big">ใช้งานยังไง</h2>
        <ol className="steps">
          <li>
            <b>เข้าใจไลฟ์สไตล์คุณ · Know Your Vibe</b>
            <span>พิมพ์คุยกับน้องรูมแบบเล่าให้เพื่อนฟัง เช่น &quot;มีลูก 2 คน งบ 9 แสน ขับในเมือง&quot; ไม่ต้องมีความรู้เรื่องรถมาก่อน หรือตอบคำถามสั้นๆ ก็ได้</span>
          </li>
          <li>
            <b>จับคู่รถในแบบคุณ · Find Your Match</b>
            <span>เลือกน้ำหนัก 1–3 ว่าอยากให้งบ การใช้งาน ขุมพลัง ดีไซน์ หรือแบรนด์สำคัญแค่ไหน ระบบจะจัดอันดับให้เฉพาะตัว ไม่ใช่แค่แนะนำรถขายดี</span>
          </li>
          <li>
            <b>ตัดสินใจอย่างมั่นใจ · No More Overthinking</b>
            <span>ดูเหตุผลประกอบทุกคะแนน ค่าใช้จ่ายต่อปี เครื่องคิดเลขค่างวด และเทียบรถ 3 มุมพร้อมกันได้สูงสุด 3 คัน</span>
          </li>
        </ol>
      </section>

      {/* ----------------------------------------------- Nong Room CTA Banner */}
      <section className="wrap block cw-banner-sec">
        <div className="cw-room-banner">
          <div className="cw-rb-copy">
            <span className="cw-rb-kicker">✦ KUI CAR (คุยคาร์) · YOUR VIBE. YOUR RIDE. · ฟรี ไม่ต้องสมัครสมาชิก</span>
            <h2>เราไม่ได้แค่รู้เรื่องรถ แต่เราเข้าใจคุณ</h2>
            <p>
              เพราะรถที่ดีที่สุดไม่จำเป็นต้องแพงที่สุด แต่คือรถที่เหมาะกับชีวิตคุณที่สุด — ลองคุยกับน้องรูม (VROOMI) เพื่อนซี้ AI ของ KUI CAR เพื่อจับคู่จากรถ {cars ? cars.length : 263} รุ่นในไทยพร้อมเหตุผลชัดเจนได้เลยครับ
            </p>
            <div className="cw-rb-acts">
              <Link href="/advisor?mode=chat" className="cw-cta-mint">เริ่มคุยกับน้องรูม (VROOMI) ↗</Link>
              <Link href="/compare?ids=82,83,96" className="cw-outline-btn">ลองเทียบรถ 3 มุม</Link>
            </div>
          </div>
          <div className="cw-rb-art" aria-hidden>
            {/* eslint-disable-next-line @next/next/no-img-element */}
            <img src="/mascot/room-front.png" alt="" />
          </div>
        </div>
      </section>

      {/* -------------------------------------------------- trust */}
      <section className="wrap block">
        <div className="trust">
          <div><b className="num">{cars ? cars.length : "–"}</b><span>รุ่นที่ยังขายในไทย จาก {brands || "–"} แบรนด์</span></div>
          <div><b>ธ.ค. 2569</b><span>ราคาขายปกติจากรายการราคาทางการ</span></div>
          <div><b className="num">{cars?.filter((c) => c.crash_test).length ?? "–"}</b><span>รุ่นมีผลทดสอบชนจริงจาก ASEAN NCAP, ANCAP และ Euro NCAP</span></div>
          <div><b className="num">{studioCount || cars?.length || "–"}</b><span>รุ่นครบภาพสตูดิโอ 3 มุม (หน้า 3/4 · ข้าง · ท้าย) อ้างอิงจากรุ่นขายจริง</span></div>
        </div>
        <p className="muted small" style={{ marginTop: 14 }}>
          อยากรู้ว่าคะแนนคิดยังไง AI ทำอะไรและไม่ทำอะไร <Link href="/how-it-works" className="link">อ่านวิธีคิดของระบบ</Link>
        </p>
      </section>
    </div>
  );
}
