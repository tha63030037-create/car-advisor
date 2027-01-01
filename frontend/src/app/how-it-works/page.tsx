"use client";

import Link from "next/link";
import React, { useMemo } from "react";
import { useCatalogue } from "../components/Site";
import { CARDS, CRIT_COLOR } from "../lib/api";

const STEPS = [
  { t: "คุณบอกความต้องการ", d: "ตอบแบบสอบถาม 5 ข้อ (งบ การใช้งาน ทรงรถและแบรนด์ ขุมพลัง และความสำคัญของแต่ละด้าน) หรือเล่าให้น้องรูมฟังเป็นภาษาพูดในแชทก็ได้" },
  { t: "AI แปลงเป็นเงื่อนไข", d: "โมเดลภาษาอ่านข้อความแล้วกรอกเป็นข้อมูลโครงสร้าง เช่น งบ 900,000 บาท ใช้ในเมือง ต้องการ 7 ที่นั่ง และลำดับความสำคัญของการ์ด" },
  { t: "กรองรถที่ไม่เข้าเงื่อนไข", d: "ตัดรถที่เกินเพดานงบ ที่นั่งไม่พอ แบรนด์หรือพลังงานที่คุณไม่เอา ออกก่อน ไม่มีการให้คะแนน" },
  { t: "ให้คะแนน 5 ด้าน", d: "รถทุกคันที่เหลือได้คะแนน 0–1 ในแต่ละด้านด้วยสูตรเดียวกัน สูตรอยู่ด้านล่าง" },
  { t: "ถ่วงน้ำหนักตามที่คุณให้คะแนน", d: "ในข้อ 5 คุณกดเลขให้แต่ละด้าน สำคัญที่สุด 3 แต้ม สำคัญ 2 แต้ม ไม่ค่อยสำคัญ 1 แต้ม หารด้วยแต้มรวมเป็นน้ำหนัก แล้วรวมเป็นคะแนนเข้ากัน 0–100% ด้านที่คุณตอบว่าอะไรก็ได้ (ทรงรถ แบรนด์ ขุมพลัง หรือไม่ได้เลือกการใช้งาน) ได้น้ำหนัก 0 แล้วด้านที่เหลือปรับให้รวมเป็น 100% ส่วนงบประมาณนับเสมอ" },
  { t: "AI อธิบายผล", d: "ส่งรถ 3 อันดับแรกพร้อมตัวเลขให้ AI เขียนคำอธิบายภาษาไทย ระบบตรวจว่าชื่อรถที่ AI พูดถึงอยู่ในรายการจริงเท่านั้น" },
];

const FORMULAS: { key: string; how: string; detail: string }[] = [
  { key: "budget", how: "ช่วงงบที่เลือก [งบต่ำสุด, งบสูงสุด] (หรือค่าเริ่มต้น 70%–100% ของงบ) ได้คะแนนเต็ม 100 ไม่หักคะแนนรถถูกกว่างบ · เกินงบลดเป็นเส้นตรงถึง 0 ที่เพดาน (งบ + ยืดงบ) · ต่ำกว่าช่วงงบมากๆ ค่อยลดตามสัดส่วน เพื่อไม่ให้รถราคาห่างช่วงงบเกินไปมาแย่งอันดับ · แยกแสดง 'คะแนนราคา' กับ 'คะแนนสเปกตรงโจทย์' ชัดเจน", detail: "ช่วงงบ [งบต่ำสุด, งบสูงสุด] → 100 คะแนน · เกินงบ → ลดเส้นตรงถึง 0 ที่เพดาน · ต่ำกว่าช่วง → ราคา ÷ งบต่ำสุด" },
  { key: "lifestyle", how: "ผู้ใช้เลือกการใช้งาน 7 แบบ (ขับในเมือง รถติด จอดในที่แคบ, ขับทางไกล, ทางลุย/น้ำท่วม, บรรทุกของ, พาคนเยอะ, มีเด็กเล็ก, ขนของใหญ่) แต่ละแบบวัดจากสเปกตัวรถเท่านั้น สเปกในแต่ละแบบน้ำหนักเท่ากันทุกข้อ ถ้าเลือกหลายแบบ ใช้ค่าเฉลี่ยของทุกแบบเท่ากัน ระบบช่วยขับแสดงบนการ์ดเพื่อตัดสินใจแต่ไม่นำมาคิดคะแนน ผลทดสอบชนนับเฉพาะในแบบมีเด็กเล็ก", detail: "ขับในเมือง (จอดในที่แคบ) = ค่าพลังงาน/กม. (50%) + ความยาวเทียบซอง 5 ม. (50%) · ขับทางไกล = EV ระยะวิ่ง + ท้ายรถ + ค่าพลังงานเดินทางไกล (1:1:1, รถที่ไม่ใช่ EV ไม่นับระยะวิ่ง) · มีเด็กเล็ก = ISOFIX + ประตูหลัง + ผลทดสอบชน (1:1:1) · ดูตารางการใช้งาน 7 แบบด้านล่าง" },
  { key: "design", how: "ทรงรถที่ชอบ: ตรงทรงที่เลือกได้เต็ม ทรงใกล้เคียงเช่น SUV กับ PPV ได้ครึ่ง นอกนั้นได้ 0 ไม่ตัดรถทรงอื่นออก ถ้าเลือกทรงไหนก็ได้ ทุกคันได้เต็มเท่ากัน", detail: "ซีดาน↔แฮทช์แบ็ก/คูเป้ · SUV↔PPV/MPV · PPV↔MPV/กระบะ" },
  { key: "powertrain", how: "ผู้ใช้เลือกแบบรถที่อยากได้: น้ำมัน ดีเซล ไฮบริด ไฟฟ้า หรือไม่สนใจ ตรงที่เลือกได้เต็ม แบบใกล้เคียงได้ครึ่ง (ไฮบริดใกล้กับทั้งน้ำมันและไฟฟ้า น้ำมันใกล้กับดีเซล) นอกนั้นได้ 0 ถ้าไม่สนใจ ทุกคันได้เท่ากัน", detail: "\"เอาเฉพาะรถไฟฟ้า\" หรือ \"ไม่เอารถไฟฟ้า\" ยังเป็นตัวกรองแยกต่างหาก" },
  { key: "brand", how: "แบรนด์ที่ชอบ (ไม่เลือกก็ได้): รถแบรนด์ที่ชอบได้เต็ม แบรนด์อื่นได้ 0 ถ้าไม่เลือกแบรนด์ การ์ดนี้จะไม่ถูกนำมาคิด (น้ำหนักเป็น 0% และน้ำหนักที่เหลือถูกปรับให้รวมเป็น 100%) แบรนด์ที่ชอบไม่ตัดแบรนด์อื่นออก", detail: "\"เอาเฉพาะแบรนด์\" หรือ \"ไม่เอาแบรนด์\" เป็นตัวกรองแยกต่างหาก" },
];

const DOMAIN_MAPPING = [
  {
    domain: "1. ขับในเมือง รถติด จอดในที่แคบ",
    attrs: "① ค่าน้ำมัน/ค่าไฟต่อ กม. · ② ความยาวตัวรถ (มม.)",
    scale: "① ≤ 0.80 บ./กม. ได้ 1.0 ถึง ≥ 4.00 บ./กม. ได้ 0 · ② ≤ 4.00 ม. ได้ 1.0 ถึง ≥ 5.00 ม. ได้ 0 (PHEV ใช้ค่าไฟฟ้า)",
    weight: "1 : 1 (50% / 50%)",
    why: "รถติดกินพลังงานมากกว่าปกติ และกฎหมายกำหนดขนาดซองจอดรถไทยขั้นต่ำ 2.40 × 5.00 ม. รถ ~4 ม. เหลือระยะถอยในซองแคบ ~1 ม.",
  },
  {
    domain: "2. ขับทางไกล ต่างจังหวัดบ่อย",
    attrs: "① ระยะวิ่ง EV · ② ความจุท้ายรถ (ลิตร) · ③ ค่าพลังงานต่อ กม.",
    scale: "① เฉพาะ EV: 300 → 500 กม. (รถที่ไม่ใช่ EV ไม่นับข้อนี้ คิดจาก ② กับ ③ อย่างละ 50%) · ② 250 → 400 ลิตร (กระบะ = 1.0) · ③ 0.80 → 4.00 บ./กม.",
    weight: "1 : 1 : 1 (33% เท่ากัน 3 ด้าน · ไม่ใช่ EV 50% / 50%)",
    why: "วิ่งข้ามจังหวัดต่อเนื่องไม่ต้องแวะชาร์จบ่อย มีพื้นที่วางกระเป๋าเดินทาง และคุมค่าน้ำมัน/ไฟระยะทางไกล",
  },
  {
    domain: "3. ทางลุย ลูกรัง ขึ้นเขา น้ำท่วม",
    attrs: "① ความสูงใต้ท้องรถ (มม.) · ② ระบบขับเคลื่อน (AWD/4WD)",
    scale: "① 150 → 210 มม. (ต่ำกว่า 150 = 0, สูงกว่า 210 = 1.0) · ② ขับสี่ AWD/4WD ได้ 1.0, 2WD ได้ 0",
    weight: "1 : 1 (50% / 50%)",
    why: "ใต้ท้องสูงลดความเสี่ยงท้องครูดและลุยน้ำรอระบาย ขับสี่ช่วยการยึดเกาะบนทางลื่น/ทางชัน",
  },
  {
    domain: "4. บรรทุกของ ใช้ทำงาน",
    attrs: "① กระบะท้าย/ความจุท้ายรถ · ② เบาะหลังพับราบได้",
    scale: "① มีกระบะท้าย ได้ 1.0 หรือท้ายรถ 300 → 900 ลิตร · ② พับราบได้ 1.0, ไม่ได้ 0",
    weight: "1 : 1 (50% / 50%)",
    why: "รองรับการขนสินค้า กล่องงาน หรืออุปกรณ์ช่างได้จริงในชีวิตประจำวัน",
  },
  {
    domain: "5. พาคนเยอะ ครอบครัวใหญ่ ผู้สูงอายุ",
    attrs: "① จำนวนที่นั่ง · ② ช่องแอร์ผู้โดยสารตอนหลัง",
    scale: "① ≥ 7 ที่นั่ง ได้ 1.0, น้อยกว่า ได้ 0 · ② มีช่องแอร์หลัง ได้ 1.0, ไม่มี ได้ 0",
    weight: "1 : 1 (50% / 50%)",
    why: "เดินทางพร้อมหน้าได้ครบคน และผู้สูงอายุ/คนนั่งหลังไม่อึดอัดในอากาศร้อนของไทย",
  },
  {
    domain: "6. มีเด็กเล็ก",
    attrs: "① จุดยึดเบาะเด็ก ISOFIX · ② ประตูหลังแยก (≥ 4 ประตู) · ③ ผลทดสอบการชน (ดาว)",
    scale: "① มี ISOFIX ได้ 1.0, ไม่มี ได้ 0 · ② ≥ 4 ประตู ได้ 1.0, 2 ประตู ได้ 0 · ③ ดาว ÷ 5 (รถที่ยังไม่มีผลทดสอบนับเป็น 3 ดาว)",
    weight: "1 : 1 (50% / 50%)",
    why: "ติดตั้งคาร์ซีทได้แน่นหนาตามมาตรฐาน อุ้มเด็กขึ้น-ลงเบาะหลังได้สะดวก และผลทดสอบชนบอกว่าตัวรถปกป้องผู้โดยสารได้ดีแค่ไหน",
  },
  {
    domain: "7. ขนของใหญ่ สัตว์เลี้ยง จักรยาน แคมป์",
    attrs: "① ความจุท้ายรถ (ลิตร) / กระบะ · ② เบาะหลังพับราบได้",
    scale: "① มีกระบะ ได้ 1.0 หรือท้ายรถ 250 → 500 ลิตร · ② พับราบได้ 1.0, ไม่ได้ 0",
    weight: "1 : 1 (50% / 50%)",
    why: "ใส่กรงสัตว์เลี้ยง จักรยาน หรือชุดแคมป์ปิ้งขนาดยาวได้โดยไม่ติดซุ้มเบาะ",
  },
];

export default function HowItWorks() {
  const { cars } = useCatalogue();
  const stats = useMemo(() => {
    const total = cars?.length || 303;
    const tested = cars?.filter((c) => Boolean(c.crash_test || (c.crash_tests && c.crash_tests.length > 0))) || [];
    const byProg = (name: string) => tested.filter((c) => c.crash_test?.program === name || c.crash_tests?.some((t) => t.program === name)).length;
    const evCount = cars?.filter((c) => c.fuelType === "ev").length || 97;
    return {
      total,
      testedTotal: cars ? tested.length : 208,
      asean: cars ? byProg("ASEAN NCAP") : null,
      ancap: cars ? byProg("ANCAP") : null,
      euro: cars ? byProg("Euro NCAP") : null,
      iihs: cars ? byProg("IIHS") : null,
      evCount,
    };
  }, [cars]);

  return (
    <div className="wrap page hiw">
      <h1 className="page-title">KUI CAR (คุยคาร์) คิดคะแนนยังไง</h1>
      <p className="page-lede">ยึดหลัก &quot;เข้าใจคนก่อนแนะนำรถ&quot; — KUI CAR ใช้ AI ช่วยสองจุด คือแปลงคำพูดเป็นเงื่อนไข และเขียนคำอธิบายผลโดยน้องรูม (VROOMI) ส่วนการเลือกและจัดอันดับรถใช้สูตรคำนวณที่ตรวจสอบได้ทุกขั้น รถคันเดียวกันกับเงื่อนไขเดียวกันจะได้คะแนนเท่ากันทุกครั้ง</p>

      <section className="flow" aria-label="ขั้นตอนการทำงาน">
        <ol>
          {STEPS.map((s, i) => (
            <li key={s.t} className={i === 1 || i === 5 ? "ai" : ""}>
              <span className="n">{i + 1}</span>
              <div>
                <h3>{s.t} {(i === 1 || i === 5) && <span className="badge ai-b">AI</span>}</h3>
                <p>{s.d}</p>
              </div>
            </li>
          ))}
        </ol>
      </section>

      <section className="block">
        <h2 className="h2">ตัวอย่างน้ำหนัก</h2>
        <p className="muted">ถ้าให้งบประมาณกับการใช้งาน 3 แต้ม รูปทรง 2 แต้ม ขุมพลังกับแบรนด์ 1 แต้ม แต้มรวมคือ 3+3+2+1+1 = 10</p>
        <div className="wex">
          {[["budget", 3], ["lifestyle", 3], ["design", 2], ["powertrain", 1], ["brand", 1]].map(([k, p]) => {
            const c = CARDS.find((x) => x.key === k)!;
            return (
              <div key={k as string} style={{ flex: p as number, background: CRIT_COLOR[c.key], ["--w" as string]: `${Math.round(((p as number) * 100) / 10)}%` }}>
                <b>{Math.round(((p as number) * 100) / 10)}%</b><span>{c.label}</span>
              </div>
            );
          })}
        </div>
      </section>

      <section className="block">
        <h2 className="h2">สูตรคะแนนแต่ละด้าน</h2>
        <div className="formulas">
          {FORMULAS.map((f) => {
            const c = CARDS.find((x) => x.key === f.key)!;
            return (
              <article key={f.key} className="panel f" style={{ borderTopColor: CRIT_COLOR[c.key] }}>
                <h3>{c.label}</h3>
                <p>{f.how}</p>
                <p className="code small">{f.detail}</p>
              </article>
            );
          })}
        </div>
        <p className="muted">ถ้าคะแนนเท่ากัน ดูคะแนนการใช้งานก่อน แล้วผลทดสอบชน แล้วค่าใช้จ่ายต่อปีที่ต่ำกว่า แล้วราคาที่ใกล้งบที่ตั้งไว้กว่า ถ้าคุณเลือกทรงรถไว้ รถทรงที่เลือกจะขึ้นก่อนทรงใกล้เคียง รถหลายคันได้คะแนนเท่ากันได้เมื่อตรงเงื่อนไขที่ตอบครบเหมือนกัน</p>
      </section>

      <section className="block" id="mapping">
        <h2 className="h2">ตารางจับคู่การใช้งาน 7 แบบ × คุณสมบัติรถ (Rubric &amp; Mapping)</h2>
        <p className="muted">แสดงให้เห็นชัดๆ ว่าคำตอบทั้ง 7 ด้านถูกจับคู่กับสเปกจริงข้อไหนของรถ และให้น้ำหนักอย่างไร (เฉลี่ยเฉพาะสเปกที่มีข้อมูลจริง ช่องที่ไม่มีข้อมูลจะถูกข้าม ไม่ตีเป็น 0)</p>
        <div className="map-table-wrap">
          <table className="map-table">
            <thead>
              <tr>
                <th>การใช้งาน (7 แบบ)</th>
                <th>คุณสมบัติรถที่ใช้จับคู่ (Attributes)</th>
                <th>เกณฑ์ให้คะแนน (0 → 1)</th>
                <th>น้ำหนักในแต่ละแบบ</th>
                <th>เหตุผลเชิงผู้ซื้อ</th>
              </tr>
            </thead>
            <tbody>
              {DOMAIN_MAPPING.map((row) => (
                <tr key={row.domain}>
                  <td><b>{row.domain}</b></td>
                  <td>{row.attrs}</td>
                  <td>{row.scale}</td>
                  <td className="wcol">{row.weight}</td>
                  <td>{row.why}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>

      <section className="block grid2">
        <div className="panel">
          <h2 className="h2">สิ่งที่ AI ทำ</h2>
          <ul>
            <li>อ่านข้อความแล้วกรอกงบ การใช้งาน และลำดับความสำคัญ</li>
            <li>ถามต่อเมื่อข้อมูลยังไม่พอ เช่น ยังไม่ได้บอกงบ</li>
            <li>เขียนคำอธิบายว่าทำไมรถ 3 อันดับแรกถึงเหมาะ โดยอ้างตัวเลขจริง</li>
          </ul>
        </div>
        <div className="panel">
          <h2 className="h2">สิ่งที่ AI ไม่ได้ทำ</h2>
          <ul>
            <li>ไม่ได้เลือกหรือจัดอันดับรถ อันดับมาจากสูตรด้านบนเท่านั้น</li>
            <li>ไม่แต่งชื่อรถหรือสเปกขึ้นมาเอง ชื่อรถทุกคันถูกตรวจกับฐานข้อมูล</li>
            <li>ไม่ได้รับค่าตอบแทนจากแบรนด์ใด ทุกแบรนด์ใช้สูตรเดียวกัน</li>
          </ul>
        </div>
      </section>

      <section className="block panel">
        <h2 className="h2">ข้อมูลและข้อจำกัด</h2>
        <ul>
          <li>รถ {stats.total} รุ่นที่ขายในไทย (รวมรถไฟฟ้าล้วน {stats.evCount} รุ่น พร้อมระยะทางวิ่งครบทุกรุ่น) ราคาขายปกติของรุ่นเริ่มต้นจากเว็บไซต์ผู้ผลิตและสื่อยานยนต์ เก็บข้อมูลเดือนธันวาคม 2569 ไม่ใช่ราคาโปรโมชัน</li>
          <li>ผลทดสอบชนรวม {stats.testedTotal} รุ่น จากสถาบันสากล{stats.asean !== null ? ` (เช่น ASEAN NCAP ${stats.asean} รุ่น, ANCAP ${stats.ancap} รุ่น, Euro NCAP ${stats.euro} รุ่น, IIHS ${stats.iihs} รุ่น รวมถึง JNCAP, C-NCAP, NHTSA, Bharat NCAP)` : " (ASEAN NCAP, Euro NCAP, ANCAP, IIHS, JNCAP, C-NCAP, NHTSA, Bharat NCAP)"} รถที่ยังไม่พบผลแสดงว่ายังไม่มีผลทดสอบสาธารณะ และไม่นำมาตัดคะแนนหรือให้ 0 ดาว ผลจากต่างประเทศทดสอบรถสเปกของตลาดนั้น อุปกรณ์อาจต่างจากรุ่นไทยได้</li>
          <li>บางช่อง เช่น ความจุท้ายรถ หรือระบบช่วยขับ ยังเป็นค่าประมาณ หน้ารถแต่ละคันบอกไว้ว่าช่องไหนเป็นการประมาณ</li>
          <li>ค่าใช้จ่ายต่อปีไม่รวมประกัน ค่าผ่อน และค่าเสื่อมราคา ราคาน้ำมันและไฟใช้ค่าคงที่</li>
          <li>กระทู้ Pantip ดึงจากหน้าแท็กสาธารณะสัปดาห์ละครั้ง เก็บเฉพาะชื่อกระทู้และลิงก์ จัดหมวดด้วยคำในชื่อกระทู้ ไม่ได้อ่านเนื้อหาและไม่ใช้ในคะแนน บางรุ่นยังไม่มีแท็กใน Pantip</li>
          <li>งบประมาณเป็นของผู้ใช้เอง (ตัดคำถามซื้อสด/ผ่อนออกจากระบบเพราะไม่มีผลกับการเลือกรุ่น และผลจัดอันดับไม่คิดค่างวด) ถ้าอยากรู้ค่างวดคร่าว ๆ ถามน้องรูมในแชทได้ ระบบคำนวณแบบประมาณการที่ดาวน์ 25% ผ่อน 5 ปี ดอกเบี้ยคงที่สมมติ 3% ต่อปี (ปรับดาวน์และจำนวนปีได้) ค่างวดจริงให้สอบถามไฟแนนซ์</li>
          <li>ภาษีสรรพสามิตรถไฟฟ้าจะปรับขึ้นในปี 2570 ราคารถ EV อาจเปลี่ยน</li>
        </ul>
      </section>

      <section className="block panel">
        <h2 className="h2">ทดสอบยังไง</h2>
        <p>มีชุดทดสอบอัตโนมัติ 90+ กรณี ครอบคลุมสูตรคะแนนทุกด้าน ตัวกรอง การตรวจชื่อรถที่ AI พูดถึง และกรณีที่เคยผิด เช่น รถที่ราคาถูกกว่างบต้องได้คะแนนงบเต็ม 100 รถที่ไม่เคยทดสอบชนต้องไม่ชนะรถ 5 ดาว ใช้ทำงานขนของต้องได้กระบะขึ้นก่อน และสลับการ์ดแล้วอันดับต้องเปลี่ยน รวมถึงผู้ใช้สมมติ 8 แบบ เช่น ครอบครัวมีลูกเล็ก นักศึกษางบจำกัด สายเดินทางต่างจังหวัด เพื่อดูว่าอันดับที่ได้สมเหตุสมผล</p>
      </section>

      <div className="cta">
        <Link href="/advisor" className="btn btn-primary">ลองหาคันที่ใช่</Link>
        <Link href="/cars" className="btn btn-ghost">ดูรถทั้งหมด</Link>
      </div>

      <style jsx>{`
        .flow ol { list-style: none; padding: 0; margin: 8px 0 0; display: grid; grid-template-columns: repeat(3, 1fr); gap: 12px; counter-reset: s; }
        @media (max-width: 900px) { .flow ol { grid-template-columns: 1fr 1fr; } }
        @media (max-width: 560px) { .flow ol { grid-template-columns: 1fr; } }
        .flow li { display: flex; gap: 12px; background: var(--surface); border: 1px solid var(--line); border-radius: 18px; padding: 16px; }
        .flow li.ai { border-color: rgba(23,23,23, .22); background: var(--accent-wash); }
        .n { flex: none; width: 30px; height: 30px; border-radius: 50%; background: var(--ink); color: #fff; display: grid; place-items: center; font-weight: 700; font-size: 14px; }
        .flow li.ai .n { background: var(--accent); }
        h3 { margin: 2px 0 4px; font-size: 16px; }
        .flow p { margin: 0; font-size: 14px; color: var(--ink-2); }
        .ai-b { background: var(--accent); color: #fff; border-color: var(--accent); margin-left: 4px; }
        .block { margin-top: 32px; }
        .wex { display: flex; gap: 3px; border-radius: 14px; overflow: hidden; margin-top: 10px; }
        .wex div { color: #fff; padding: 12px 10px; display: flex; flex-direction: column; min-width: 0; }
        .wex b { font-size: 20px; }
        @media (max-width: 560px) {
          .wex { flex-direction: column; border-radius: 0; gap: 6px; }
          .wex div { flex: none !important; width: max(var(--w) * 3, 46%); flex-direction: row; align-items: baseline; gap: 8px; border-radius: 10px; padding: 8px 12px; }
          .wex b { font-size: 16px; }
        }
        .wex span { font-size: 12.5px; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
        .formulas { display: grid; grid-template-columns: repeat(auto-fill, minmax(280px, 1fr)); gap: 12px; }
        .f { border-top: 5px solid; }
        .f p { margin: 0 0 8px; font-size: 14.5px; }
        .code { background: #F3F5F7; border-radius: 8px; padding: 8px 10px; color: var(--ink-2); margin: 0 !important; }
        .map-table-wrap { overflow-x: auto; margin-top: 12px; border: 1px solid var(--line); border-radius: 18px; background: var(--surface); box-shadow: 0 4px 16px rgba(23,23,23, .04); }
        .map-table { width: 100%; border-collapse: collapse; font-size: 13.5px; line-height: 1.55; min-width: 760px; }
        .map-table th { text-align: left; padding: 12px 14px; background: #171717; color: #fff; font-weight: 600; font-size: 13px; white-space: nowrap; }
        .map-table td { padding: 11px 14px; border-bottom: 1px solid var(--line-soft); vertical-align: top; color: var(--ink-2); }
        .map-table tr:last-child td { border-bottom: 0; }
        .map-table td b { color: var(--ink); }
        .map-table td.wcol { font-weight: 700; color: var(--accent-ink); white-space: nowrap; }
        .grid2 { display: grid; grid-template-columns: 1fr 1fr; gap: 12px; }
        @media (max-width: 760px) { .grid2 { grid-template-columns: 1fr; } }
        ul { margin: 0; padding-left: 20px; }
        li { margin: 4px 0; }
        .cta { display: flex; gap: 10px; flex-wrap: wrap; margin-top: 32px; }
      `}</style>
    </div>
  );
}
