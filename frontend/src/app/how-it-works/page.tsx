"use client";

import Link from "next/link";
import React, { useMemo } from "react";
import { useCatalogue } from "../components/Site";
import { CARDS, CRIT_COLOR } from "../lib/api";

const STEPS = [
  { t: "คุณบอกความต้องการ", d: "เล่าให้ที่ปรึกษาฟังเป็นภาษาพูด หรือเรียงการ์ด 5 ใบเองก็ได้ ทั้งสองทางได้ผลเป็นเงื่อนไขชุดเดียวกัน" },
  { t: "AI แปลงเป็นเงื่อนไข", d: "โมเดลภาษาอ่านข้อความแล้วกรอกเป็นข้อมูลโครงสร้าง เช่น งบ 900,000 บาท ใช้ในเมือง ต้องการ 7 ที่นั่ง และลำดับความสำคัญของการ์ด" },
  { t: "กรองรถที่ไม่เข้าเงื่อนไข", d: "ตัดรถที่เกินเพดานงบ ที่นั่งไม่พอ แบรนด์หรือพลังงานที่คุณไม่เอา ออกก่อน ไม่มีการให้คะแนน" },
  { t: "ให้คะแนน 5 ด้าน", d: "รถทุกคันที่เหลือได้คะแนน 0–1 ในแต่ละด้านด้วยสูตรเดียวกัน สูตรอยู่ด้านล่าง" },
  { t: "ถ่วงน้ำหนักตามที่คุณจัด", d: "การ์ดในโซนสำคัญที่สุดได้ 3 แต้ม สำคัญ 2 แต้ม ไม่ค่อยสำคัญ 1 แต้ม หารด้วยแต้มรวมเป็นน้ำหนัก แล้วรวมเป็นคะแนนเข้ากัน 0–100% ทุกการ์ดถูกนับเสมอ เพราะระบบถามครบทุกเรื่องก่อนแสดงผล" },
  { t: "AI อธิบายผล", d: "ส่งรถ 3 อันดับแรกพร้อมตัวเลขให้ AI เขียนคำอธิบายภาษาไทย ระบบตรวจว่าชื่อรถที่ AI พูดถึงอยู่ในรายการจริงเท่านั้น" },
];

const FORMULAS: { key: string; how: string; detail: string }[] = [
  { key: "budget", how: "ราคาอยู่ในช่วงงบที่เลือกได้เต็ม 100 รถถูกกว่างบไม่โดนหัก เช่น งบ 5,000,000 รถ 4,900,000 ได้เต็ม ถ้าแพงกว่างบ คะแนนลดลงเป็นเส้นตรงจนเหลือ 0 ที่เพดาน (งบ + ส่วนที่ยอมยืด ค่าเริ่มต้น 15%) เช่น เกิน 5% ได้ 67 เกิน 10% ได้ 33 แพงกว่าเพดานถูกตัดออกก่อน รถที่ถูกกว่าช่วงงบมากๆ (ไม่ได้เลือกช่วงไว้ = ถูกกว่างบเกิน 30%) คะแนนลดตามสัดส่วน เพราะไม่ใช่รถระดับที่ตั้งใจหา", detail: "ในช่วงงบ = 1 · เกินงบ = 1 − (% ที่เกิน ÷ % ที่ยอมยืด) · ต่ำกว่าช่วง = ราคา ÷ ราคาต่ำสุดของช่วง" },
  { key: "lifestyle", how: "ผู้ใช้เลือกการใช้งาน 7 แบบ (ขับในเมือง, ขับทางไกล, ทางลุย, บรรทุกของ, พาคนเยอะ, มีเด็กเล็ก, ขนของใหญ่) แต่ละแบบวัดจากสเปกตัวรถเท่านั้น 1–2 ข้อ น้ำหนักเท่ากันทุกข้อ ยกเว้นขับในเมืองที่ให้ค่าพลังงาน 2 ส่วน ต่อความยาว 1 ส่วน (ความยาวใช้วัดการจอดในที่แคบ เพราะช่องจอดขั้นต่ำตามกฎหมายยาว 5.00 ม.) ระบบช่วยขับและผลทดสอบชนแสดงในหน้ารถแต่ไม่นำมาคิดคะแนน", detail: "ขับในเมือง = ค่าน้ำมันหรือค่าไฟต่อ กม. (≤ 0.8 บาท ได้เต็ม, ≥ 4.0 บาท ได้ 0; PHEV คิดจากค่าไฟฟ้า) นับ 2 ส่วน + ความยาวรถ (≤ 4.00 ม. ได้เต็ม, ≥ 5.00 ม. ได้ 0) นับ 1 ส่วน · ขับทางไกล = ระยะวิ่งรถไฟฟ้า (300 → 500 กม., รถที่ไม่ใช่ไฟฟ้าได้เต็ม) + ท้ายรถ (250 → 400 ลิตร) + ค่าพลังงานต่อ กม. (สเกลเดียวกับในเมือง) · ทางลุย = ใต้ท้อง (150 → 210 มม.) + 4WD/AWD · บรรทุกของ = กระบะหรือท้ายรถ + เบาะพับราบ · พาคนเยอะ = 7 ที่นั่ง + แอร์หลัง · มีเด็กเล็ก = ISOFIX + ประตูหลัง · ขนของใหญ่ = ท้ายรถ + เบาะพับราบ" },
  { key: "design", how: "ทรงรถที่ชอบ: ตรงทรงที่เลือกได้เต็ม ทรงใกล้เคียงเช่น SUV กับ PPV ได้ครึ่ง นอกนั้นได้ 0 ไม่ตัดรถทรงอื่นออก", detail: "ซีดาน↔แฮทช์แบ็ก/คูเป้ · SUV↔PPV/MPV · PPV↔กระบะ" },
  { key: "powertrain", how: "ผู้ใช้เลือกแบบรถที่อยากได้: น้ำมัน ดีเซล ไฮบริด ไฟฟ้า หรือไม่สนใจ ตรงที่เลือกได้เต็ม แบบใกล้เคียงได้ครึ่ง (ไฮบริดใกล้กับทั้งน้ำมันและไฟฟ้า น้ำมันใกล้กับดีเซล) นอกนั้นได้ 0 ถ้าไม่สนใจ ทุกคันได้เท่ากัน", detail: "\"เอาเฉพาะรถไฟฟ้า\" หรือ \"ไม่เอารถไฟฟ้า\" ยังเป็นตัวกรองแยกต่างหาก" },
  { key: "brand", how: "แบรนด์ที่ชอบ (ไม่เลือกก็ได้): รถแบรนด์ที่ชอบได้เต็ม แบรนด์อื่นได้ 0 ถ้าไม่เลือกแบรนด์ ทุกคันได้คะแนนการ์ดนี้เท่ากัน การ์ดยังถูกนับน้ำหนักเสมอ แบรนด์ที่ชอบไม่ตัดแบรนด์อื่นออก", detail: "\"เอาเฉพาะแบรนด์\" หรือ \"ไม่เอาแบรนด์\" เป็นตัวกรองแยกต่างหาก" },
];

export default function HowItWorks() {
  const { cars } = useCatalogue();
  const stats = useMemo(() => {
    const total = cars?.length || 263;
    const tested = cars?.filter((c) => Boolean(c.crash_test)) || [];
    const byProg = (name: string) => tested.filter((c) => c.crash_test?.program === name).length;
    const evCount = cars?.filter((c) => c.fuelType === "ev").length || 97;
    return {
      total,
      testedTotal: cars ? tested.length : 141,
      asean: cars ? byProg("ASEAN NCAP") : null,
      ancap: cars ? byProg("ANCAP") : null,
      euro: cars ? byProg("Euro NCAP") : null,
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
        <p className="muted">ถ้าวางงบประมาณกับการใช้งานไว้ในโซนสำคัญที่สุด ขุมพลังในโซนสำคัญ ดีไซน์กับแบรนด์ในโซนไม่ค่อยสำคัญ แต้มรวมคือ 3+3+2+1+1 = 10</p>
        <div className="wex">
          {[["budget", 3], ["lifestyle", 3], ["powertrain", 2], ["design", 1], ["brand", 1]].map(([k, p]) => {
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
          <li>รถ {stats.total} รุ่นที่ขายในไทย (รวมรถไฟฟ้าล้วน {stats.evCount} รุ่น พร้อมระยะทางวิ่งครบทุกรุ่น) ราคาขายปกติของรุ่นเริ่มต้นจากเว็บไซต์ผู้ผลิต เก็บข้อมูลเดือนธันวาคม 2569 ไม่ใช่ราคาโปรโมชัน</li>
          <li>ผลทดสอบชนรวม {stats.testedTotal} รุ่นจาก 3 แหล่ง{stats.asean !== null ? `: ASEAN NCAP ${stats.asean} รุ่น, ANCAP ${stats.ancap} รุ่น, Euro NCAP ${stats.euro} รุ่น` : " (ASEAN NCAP, ANCAP และ Euro NCAP)"} ไม่ใช้ผล ANCAP หรือ Euro NCAP ที่เก่ากว่าปี 2020 เพราะทั้งสองโปรแกรมถือว่าผลหมดอายุหลัง 6 ปี รถที่ยังไม่พบผลแสดงว่ายังไม่มีผลทดสอบ และคิดเป็นกลาง ๆ เท่า 3 ดาว ไม่ได้ถือว่าได้ 0 ดาว ผลจากต่างประเทศทดสอบรถสเปกของตลาดนั้น อุปกรณ์อาจต่างจากรุ่นไทยได้</li>
          <li>บางช่อง เช่น ความจุท้ายรถ หรือระบบช่วยขับ ยังเป็นค่าประมาณ หน้ารถแต่ละคันบอกไว้ว่าช่องไหนเป็นการประมาณ</li>
          <li>ค่าใช้จ่ายต่อปีไม่รวมประกัน ค่าผ่อน และค่าเสื่อมราคา ราคาน้ำมันและไฟใช้ค่าคงที่</li>
          <li>กระทู้ Pantip ดึงจากหน้าแท็กสาธารณะสัปดาห์ละครั้ง เก็บเฉพาะชื่อกระทู้และลิงก์ จัดหมวดด้วยคำในชื่อกระทู้ ไม่ได้อ่านเนื้อหาและไม่ใช้ในคะแนน บางรุ่นยังไม่มีแท็กใน Pantip</li>
          <li>งบเป็นของผู้ใช้เอง ระบบถามว่าจะซื้อเงินสดหรือผ่อน ถ้าผ่อนจึงถามรายได้เพื่อบอกค่างวดโดยประมาณ (ดาวน์และระยะผ่อนปรับได้ ดอกเบี้ยสมมติ 3% ต่อปีแบบคงที่) และเตือนเมื่อค่างวดเกิน 30% ของรายได้ตามคำแนะนำของคู่มือซื้อรถในไทย รายได้ไม่มีผลกับคะแนน อันดับ หรือการตัดรถ ไม่ใช่ข้อเสนอสินเชื่อจริง</li>
          <li>ภาษีสรรพสามิตรถไฟฟ้าจะปรับขึ้นในปี 2570 ราคารถ EV อาจเปลี่ยน</li>
        </ul>
      </section>

      <section className="block panel">
        <h2 className="h2">ทดสอบยังไง</h2>
        <p>มีชุดทดสอบอัตโนมัติ 72+ กรณี ครอบคลุมสูตรคะแนนทุกด้าน ตัวกรอง การตรวจชื่อรถที่ AI พูดถึง และกรณีที่เคยผิด เช่น รถที่ไม่เคยทดสอบชนต้องไม่ชนะรถ 5 ดาว ใช้ทำงานขนของต้องได้กระบะขึ้นก่อน และสลับการ์ดแล้วอันดับต้องเปลี่ยน รวมถึงผู้ใช้สมมติ 8 แบบ เช่น ครอบครัวมีลูกเล็ก นักศึกษางบจำกัด สายเดินทางต่างจังหวัด เพื่อดูว่าอันดับที่ได้สมเหตุสมผล</p>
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
        .flow li.ai { border-color: rgba(90, 0, 214, .22); background: var(--accent-wash); }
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
        .grid2 { display: grid; grid-template-columns: 1fr 1fr; gap: 12px; }
        @media (max-width: 760px) { .grid2 { grid-template-columns: 1fr; } }
        ul { margin: 0; padding-left: 20px; }
        li { margin: 4px 0; }
        .cta { display: flex; gap: 10px; flex-wrap: wrap; margin-top: 32px; }
      `}</style>
    </div>
  );
}
