"use client";

import Link from "next/link";
import React, { useEffect, useMemo, useState } from "react";
import { CarPhoto, useCatalogue } from "./components/Site";
import { baht, BODY_TH, CARDS, CRIT_COLOR, Key, postJSON, RecommendResponse, Result } from "./lib/api";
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
  const { cars } = useCatalogue();
  const [results, setResults] = useState<Record<string, Result[]>>({});
  const [failed, setFailed] = useState<Record<string, boolean>>({});
  const [p, setP] = useState(0);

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

  return (
    <div className="home">
      <section className="home-hero" aria-labelledby="home-title">
        <div className="wrap home-hero-grid">
          <div className="home-intro">
            <p className="home-kicker">น้องรูม · ที่ปรึกษาเลือกรถด้วย AI</p>
            <h1 id="home-title">ค้นหารถที่ใช่ <span>ในแบบของคุณ</span></h1>
            <p className="home-lede">
              บอกงบและวิธีใช้รถของคุณ แล้วดูว่ารถรุ่นไหนในไทยตอบโจทย์ พร้อมเหตุผลของทุกคะแนน
            </p>
            <div className="home-actions">
              <Link href="/advisor?mode=chat" className="btn home-primary">คุยกับน้องรูม <span aria-hidden>↗</span></Link>
              <Link href="/advisor?mode=manual" className="btn home-secondary">กรอกเงื่อนไขเอง</Link>
            </div>
            <p className="home-note">ใช้เวลาประมาณ 2 นาที · ไม่ต้องสมัครสมาชิก</p>
          </div>
          <figure className="home-cover">
            <CarPhoto photo={{ file: "angles/130-angle2.jpg" }} alt="Mazda 6e ภาพสตูดิโอมุมหน้า 3/4" className="home-cover-photo" priority />
            <figcaption>
              <Link href="/car/130"><span>Mazda 6e</span> ดูรายละเอียดรถ <span aria-hidden>↗</span></Link>
            </figcaption>
          </figure>
        </div>
      </section>

      <section className="wrap block" aria-labelledby="demo-title">
          <h2 className="h2 big" id="demo-title">ลองดูว่าระบบแนะนำรถยังไง</h2>
          <p className="muted sub" id="try-q">เลือกโจทย์ตัวอย่างเพื่อดู 3 อันดับที่ระบบแนะนำ</p>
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
                <p className="v-brief">{persona.brief}</p>
                <p className="v-rank">อันดับ 1</p>
                <h2 className="v-name">{lead.name}</h2>
                <p className="v-meta">
                  <span className="num">{baht(lead.price)} บาท</span>
                  <span className="v-match num">เข้ากัน {Math.round(lead.score)}%</span>
                  {lead.over_budget && <span className="badge warn">{lead.over_budget.label}</span>}
                </p>
                <p className="home-result-reason"><strong>ทำไมรูมเลือกคันนี้ให้คุณ</strong>{recommendationReason(lead)}</p>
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
                <Link href={`/car/${lead.id}`} className="link v-more">ดูรายละเอียด {lead.name}</Link>
              </div>
            )}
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
          <Link href="/cars" className="link">ดูรถทั้งหมด</Link>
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
            <b>เล่าความต้องการ</b>
            <span>พิมพ์คุยแบบเล่าให้พนักงานขายฟัง เช่น &quot;มีลูก 2 คน งบ 9 แสน ขับในเมือง&quot; หรือกรอกเงื่อนไขเองก็ได้</span>
          </li>
          <li>
            <b>เรียงการ์ดความสำคัญ</b>
            <span>เลือกว่าอยากให้งบ การใช้งาน หรือเรื่องอื่นมีผลกับอันดับรถมากแค่ไหน</span>
          </li>
          <li>
            <b>ได้ 3 คันพร้อมเหตุผล</b>
            <span>ดูว่าแต่ละคันได้คะแนนจากเรื่องไหน ค่าใช้จ่ายต่อปีเท่าไร แล้วเลือกมาเทียบกันได้สูงสุด 3 คัน</span>
          </li>
        </ol>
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
