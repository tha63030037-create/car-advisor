"use client";

import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import React, { useEffect, useState } from "react";
import { CarSummary, getJSON, parseCredit, Photo, useCompare } from "../lib/api";

const NAV = [
  { href: "/advisor", label: "หาคันที่ใช่" },
  { href: "/cars", label: "รถทั้งหมด" },
  { href: "/compare", label: "เทียบรถ" },
  { href: "/how-it-works", label: "ระบบคิดยังไง" },
];

export function SiteHeader() {
  const path = usePathname() || "/";
  const cmp = useCompare();
  const [open, setOpen] = useState(false);
  useEffect(() => setOpen(false), [path]);
  return (
    <header className="sh">
      <div className="sh-bar">
        <div className="wrap sh-bar-in">
          <span>ฟรี ไม่ต้องสมัครสมาชิก · ข้อมูลรถ 263 รุ่นที่ขายในไทย · เห็นที่มาของทุกคะแนน</span>
          <Link href="/how-it-works">ระบบคิดยังไง →</Link>
        </div>
      </div>
      <div className="sh-in">
        <Link href="/" className="sh-logo" aria-label="KUI CAR (คุยคาร์) หน้าแรก">
          {/* eslint-disable-next-line @next/next/no-img-element */}
          <img src="/brand/kui-car-on-dark.svg" alt="KUI CAR (คุยคาร์) — AI Car Advisor" className="sh-logo-img" width={126} height={55} />
        </Link>
        <nav id="site-navigation" className={`sh-nav ${open ? "open" : ""}`} aria-label="เมนูหลัก">
          {NAV.map((n) => (
            <Link key={n.href} href={n.href} aria-current={path === n.href ? "page" : undefined} className={path.startsWith(n.href) ? "on" : ""}>
              {n.label}
              {n.href === "/compare" && cmp.ids.length > 0 && (
                <span className="sh-cnt num" aria-label={`${cmp.ids.length} คัน`}>{cmp.ids.length}</span>
              )}
            </Link>
          ))}
        </nav>
        {!path.startsWith("/advisor") && (
          <Link href="/advisor" className="sh-cta">
            <span className="sh-cta-dot" aria-hidden />
            เริ่มหาคันที่ใช่
          </Link>
        )}
        <button type="button" className="sh-menu" aria-label={open ? "ปิดเมนู" : "เปิดเมนู"} aria-controls="site-navigation" aria-expanded={open} onClick={() => setOpen(!open)}>{open ? "✕" : "☰"}</button>
      </div>
    </header>
  );
}

export function SiteFooter() {
  return (
    <>
    <Link href="/advisor" className="sf-strip">ตอบ 5 ข้อ ให้น้องรูมหาคันที่ใช่ให้ — ฟรี ไม่ต้องสมัครสมาชิก →</Link>
    <footer className="sf">
      <div className="wrap sf-grid">
        <div className="sf-brand">
          <div className="sf-brand-head">
            <Link href="/" className="sf-logo-link" aria-label="KUI CAR (คุยคาร์) หน้าแรก">
              {/* eslint-disable-next-line @next/next/no-img-element */}
              <img src="/brand/kui-car-monochrome-white.svg" alt="KUI CAR (คุยคาร์) — AI Car Advisor" className="sf-logo-img" width={156} height={68} />
            </Link>
            <div className="sf-tagline">
              <span className="sf-vibe">Your Vibe. Your Ride.</span>
              <span className="sf-room-note">
                {/* eslint-disable-next-line @next/next/no-img-element */}
                <img src="/mascot/room-avatar.png" alt="" className="sf-mascot" width={24} height={24} />
                ขับเคลื่อนคำแนะนำโดย VROOMI (น้องรูม)
              </span>
            </div>
          </div>
          <p>
            เราไม่ได้แค่รู้เรื่องรถ แต่เราเข้าใจคุณ — แพลตฟอร์มที่ปรึกษาด้านรถยนต์อัจฉริยะ (งานค้นคว้าอิสระ หลักสูตร MADT สถาบันบัณฑิตพัฒนบริหารศาสตร์ NIDA) · ข้อมูลราคาขายปกติอัปเดตเดือนธันวาคม 2569
            ภาพรถ 3 มุมเป็นภาพประกอบสร้างด้วย AI อ้างอิงรุ่นที่ขายในประเทศไทย อาจไม่ตรงกับรถจริงทุกรายละเอียด
          </p>
        </div>
        <div className="sf-cols">
          <div>
            <h3>เริ่มใช้งาน</h3>
            <Link href="/advisor">ตอบ 5 ข้อ หาคันที่ใช่</Link>
            <Link href="/compare">เทียบรถ 3 มุมพร้อมกัน</Link>
            <Link href="/cars">รถทั้งหมด 263 รุ่น</Link>
            <Link href="/chat">💬 ถามน้องรูม AI (เต็มจอ)</Link>
          </div>
          <div>
            <h3>ความโปร่งใส</h3>
            <Link href="/how-it-works">ระบบคิดคะแนนยังไง</Link>
            <Link href="/feedback">ส่งความเห็นและข้อเสนอแนะ</Link>
          </div>
        </div>
      </div>
      <div className="wrap sf-disclaimer" role="note">
        ข้อมูลรถ ราคา และคะแนนบนเว็บนี้รวบรวมจากแหล่งสาธารณะและอาจคลาดเคลื่อนหรือไม่เป็นปัจจุบัน
        คำตอบจาก AI (น้องรูม) อาจผิดพลาดได้ ไม่ใช่คำแนะนำทางการเงินหรือการลงทุน
        กรุณาตรวจสอบราคาและเงื่อนไขกับผู้จำหน่ายก่อนตัดสินใจซื้อ
      </div>
    </footer>
    </>
  );
}

export function CarPhoto({ photo, alt, className = "car-img", priority = false }: { photo: Photo; alt: string; className?: string; priority?: boolean }) {
  return (
    // eslint-disable-next-line @next/next/no-img-element
    <img
      src={`/cars/${photo.file}`}
      alt={alt}
      className={className}
      loading={priority ? "eager" : "lazy"}
      onError={(e) => ((e.target as HTMLImageElement).style.visibility = "hidden")}
    />
  );
}

export function PhotoCredit({ credit }: { credit?: string | null }) {
  const c = parseCredit(credit);
  return c.url
    ? <a className="credit" href={c.url} target="_blank" rel="noreferrer" title={c.full}>{c.text}</a>
    : <span className="credit" title={c.full}>{c.text}</span>;
}

/** Crash-test stars. Pass `showProgram` where no label sits next to them, so the institution is always visible. */
export function Stars({ n, program, showProgram = false }: { n: number | null | undefined; program?: string; showProgram?: boolean }) {
  if (n === null || n === undefined) return <span className="muted small">ยังไม่มีผลทดสอบ</span>;
  const stars = (
    <span className="stars" aria-label={`${program || "ผลทดสอบชน"} ${n} ดาว จาก 5`}>
      {"★".repeat(n)}<span className="off">{"★".repeat(5 - n)}</span>
    </span>
  );
  if (!showProgram) return stars;
  // never show stars alone: without a known institution, show nothing
  if (!program) return <span className="muted small">ยังไม่มีผลทดสอบ</span>;
  return <span className="stars-src">{stars} <small className="muted">{program}</small></span>;
}

/** "ASEAN NCAP" / "ANCAP 2024" / "Euro NCAP 2025" */
export const crashLabel = (t?: { program: string; year: number | null } | null) => (t ? `${t.program}${t.year ? " " + t.year : ""}` : "");

export function CompareButton({ id, compact = false }: { id: number; compact?: boolean }) {
  const cmp = useCompare();
  const on = cmp.has(id);
  const disabled = !on && cmp.full;
  return (
    <button
      className={`btn btn-s ${on ? "btn-dark" : "btn-ghost"}`}
      onClick={(e) => { e.preventDefault(); e.stopPropagation(); cmp.toggle(id); }}
      disabled={disabled}
      aria-pressed={on}
      title={disabled ? "เทียบได้สูงสุด 3 คัน" : undefined}
    >
      {on ? "✓ อยู่ในรายการเทียบ" : compact ? "+ เทียบ" : "+ เพิ่มเข้าเทียบ"}
    </button>
  );
}

let catalogueCache: CarSummary[] | null = null;
export function useCatalogue() {
  const [cars, setCars] = useState<CarSummary[] | null>(catalogueCache);
  const [err, setErr] = useState<string | null>(null);
  useEffect(() => {
    if (catalogueCache) return;
    getJSON<CarSummary[]>("/api/v2/cars")
      .then((c) => { catalogueCache = c; setCars(c); })
      .catch(() => setErr("โหลดรายการรถไม่สำเร็จ ลองรีเฟรชหน้านี้อีกครั้ง"));
  }, []);
  return { cars, err };
}

export function CompareTray() {
  const cmp = useCompare();
  const { cars } = useCatalogue();
  const router = useRouter();
  const path = usePathname() || "";
  if (cmp.ids.length === 0 || path.startsWith("/compare") || path.startsWith("/advisor") || path.startsWith("/feedback")) return null;
  const picked = cmp.ids.map((id) => cars?.find((c) => c.id === id)).filter(Boolean) as CarSummary[];
  return (
    <div className="tray" role="region" aria-label="รถที่เลือกไว้เทียบ">
      <div className="tray-cars">
        {picked.map((c) => (
          <span key={c.id} className="tray-car">
            <CarPhoto photo={c.photo} alt="" className="" />
            {c.name}
            <button aria-label={`เอา ${c.name} ออก`} onClick={() => cmp.remove(c.id)}>×</button>
          </span>
        ))}
        {cmp.ids.length < 2 && <span className="tray-empty">เลือกอีกอย่างน้อย 1 คันเพื่อเทียบ</span>}
      </div>
      <button className="btn btn-primary" disabled={cmp.ids.length < 2} onClick={() => router.push(`/compare?ids=${cmp.ids.join(",")}`)}>
        เทียบ {cmp.ids.length} คัน
      </button>
    </div>
  );
}
