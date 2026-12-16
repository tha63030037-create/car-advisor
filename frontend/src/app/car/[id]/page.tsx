"use client";

import { electricOnly, ELECTRIC_ONLY_NOTE } from "../../lib/trackback";
import Link from "next/link";
import React, { useEffect, useState } from "react";
import { OwnerVoices, ShowroomPrep } from "../../components/CarExtras";
import { CarGallery } from "../../components/CarGallery";
import { FlowStepper } from "../../components/FlowStepper";
import { CompareButton, crashLabel, Stars } from "../../components/Site";
import {
  ADAS_TH, NOT_VERIFIED, priceSourceText, unv, baht, BODY_TH, CarDetail, CARDS, clearLastCriteria, CRIT_COLOR, formatMissingFeature, FUEL_TH, getJSON, loadLastCriteria, logResultClick, parseCredit, postJSON,
  RecommendResponse, Result, useCompare,
} from "../../lib/api";
import { recommendationReason } from "../../lib/recommendationReason";

const EST_TH: Record<string, string> = {
  economy: "อัตราสิ้นเปลือง", adas: "ระบบช่วยขับ", cargo_l: "ความจุท้ายรถ", ground_clearance_mm: "ความสูงใต้ท้อง",
  maintenance_5y_thb: "ค่าบำรุงรักษา 5 ปี", drivetrain: "ระบบขับเคลื่อน", doors: "จำนวนประตู", isofix: "ISOFIX",
  rear_ac_vents: "แอร์ตอนหลัง", rear_seat_fold_flat: "เบาะหลังพับราบ", roof_rails: "ราวหลังคา", compact: "ขนาดตัวรถ",
  easy_entry: "ความสะดวกขึ้นลง", has_cargo_bed: "กระบะท้าย", year: "ปีรุ่น",
  length_mm: "ความยาวตัวรถ",
};

const SECTIONS = [
  ["overview", "ภาพรวม"], ["photos", "รูปรถ"], ["costs", "ค่าใช้จ่าย"],
  ["specs", "สเปก"], ["safety", "ความปลอดภัย"], ["owners", "เสียงจากผู้ใช้"],
] as const;

const TH_MONTH = ["ม.ค.", "ก.พ.", "มี.ค.", "เม.ย.", "พ.ค.", "มิ.ย.", "ก.ค.", "ส.ค.", "ก.ย.", "ต.ค.", "พ.ย.", "ธ.ค."];
function thDate(iso?: string | null) {
  const m = (iso || "").match(/^(\d{4})-(\d{2})/);
  return m && TH_MONTH[Number(m[2]) - 1] ? `${TH_MONTH[Number(m[2]) - 1]} ${Number(m[1]) + 543}` : "";
}

export default function CarPage({ params }: { params: { id: string } }) {
  const id = Number(params.id);
  const [car, setCar] = useState<CarDetail | null>(null);
  const [err, setErr] = useState<string | null>(null);
  const [fit, setFit] = useState<{ r: Result; total: number; weights: RecommendResponse["weights_pct"]; inactive: string[] } | null>(null);
  const [fitState, setFitState] = useState<"none" | "loading" | "filtered" | "ok">("none");
  const [lastBudget, setLastBudget] = useState<number | null>(null);
  const [selected, setSelected] = useState(false);
  const [top10, setTop10] = useState<Result[]>([]);
  const cmp = useCompare();

  useEffect(() => {
    if (new URLSearchParams(window.location.search).get("selected") === "1") setSelected(true);
  }, []);

  useEffect(() => {
    getJSON<CarDetail>(`/api/v2/cars/${id}`)
      .then(setCar)
      .catch((e) => setErr(String(e).includes("404") ? "ไม่พบรถคันนี้ อาจเป็นรุ่นที่เลิกขายแล้ว" : "โหลดข้อมูลรถไม่สำเร็จ ลองรีเฟรชหน้านี้อีกครั้ง"));
    // if the visitor came from the advisor, show how this car scores for their criteria
    const c = loadLastCriteria();
    if (!c) return;
    if (c.budget) setLastBudget(c.budget);
    setFitState("loading");
    postJSON<RecommendResponse>("/api/v2/recommend", { ...c, top_n: 200 })
      .then((resp) => {
        setTop10(resp.results.filter((x) => x.rank <= 10).sort((x, y) => x.rank - y.rank));
        const r = resp.results.find((x) => x.id === id);
        if (r) { setFit({ r, total: resp.passed_filters, weights: resp.effective_weights_pct || resp.weights_pct, inactive: resp.inactive_criteria || [] }); setFitState("ok"); }
        else setFitState("filtered");
      })
      .catch(() => setFitState("none"));
  }, [id]);

  const clearFit = () => {
    clearLastCriteria();
    setFit(null);
    setFitState("none");
    setLastBudget(null);
  };

  if (err) return (
    <div className="wrap page">
      <p className="alert">{err}</p>
      <p style={{ marginTop: 16 }}><Link href="/cars" className="link">ดูรถทั้งหมด</Link></p>
    </div>
  );
  if (!car) return (
    <div className="wrap page">
      <div className="skeleton" style={{ height: 40, width: 320, marginBottom: 20 }} />
      <div className="skeleton" style={{ aspectRatio: "16 / 9", maxWidth: 760 }} />
    </div>
  );

  const est = new Set(car.estimated || []);
  const E = ({ k }: { k: string }) => (est.has(k) ? <span className="est-mark" title="ค่าประมาณ ยังไม่ได้ยืนยันกับสเปกผู้ผลิต">ประมาณ</span> : null);
  const credit = parseCredit(car.photo.credit);
  const priceSrc = priceSourceText(car.source);
  const econ = unv(car, "consumption") ? NOT_VERIFIED : car.economy ? `${car.economy} ${car.economy_unit === "km/kWh" ? "กม./kWh" : "กม./ลิตร"}` : car.consumption;
  const adas = Object.entries(car.adas || {});
  const priceDate = thDate(car.collected_on);
  const bodyLabel = BODY_TH[car.bodyType] || car.bodyType;
  const fuelLabel = FUEL_TH[car.fuelType] || car.fuelType;

  const selectThisCar = () => {
    if (!car) return;
    logResultClick({ car_id: car.id, rank: fit?.r?.rank || 1, action: "select", source: "form", car_name: car.name });
    setSelected(true);
    document.getElementById("prep")?.scrollIntoView({ behavior: "smooth" });
  };

  return (
    <div className="wrap page cp">
      {selected && <FlowStepper active={4} chatHref={`/chat?q=${encodeURIComponent(`เลือก ${car.name} แล้ว ไปโชว์รูมควรถามหรือเช็กอะไรเป็นพิเศษ?`)}`} />}
      {selected && (
        <section className="selected-banner no-print" aria-label="คันที่คุณเลือก">
          <div className="sb-copy">
            <span className="sb-kicker">🎉 ขั้นตอนที่ 4 · คันที่คุณเลือก</span>
            <strong>คุณเลือก {car.name} ({baht(car.price)} บาท) — พร้อมถือคู่มือไปโชว์รูมแล้ว!</strong>
            <p>ด้านล่างนี้รวมคำถามให้ติ๊กตอนถามเซลส์ การทดลองขับ คำถามคุยไฟแนนซ์ และเสียงผู้ใช้ Pantip ครบในหน้าเดียว</p>
          </div>
          <div className="sb-acts">
            <button type="button" className="btn btn-primary btn-s" onClick={() => { document.getElementById("prep")?.scrollIntoView({ behavior: "smooth" }); document.getElementById("prep-print")?.click(); }}>
              ⬇ ดาวน์โหลดคำถาม (PDF)
            </button>
            <Link href={`/chat?q=${encodeURIComponent(`เลือก ${car.name} แล้ว ช่วยเตรียมคำถามไปคุยกับโชว์รูมและไฟแนนซ์ให้หน่อย`)}`} className="btn btn-ghost btn-s">
              💬 ถามน้องรูมเรื่องคันนี้
            </Link>
            <Link href="/feedback" className="btn btn-ghost btn-s">
              📝 ทำแบบประเมิน 2 นาที
            </Link>
          </div>
        </section>
      )}
      <nav className="crumbs small" aria-label="ตำแหน่งหน้า">
        <Link href="/cars">รถทั้งหมด</Link> <span aria-hidden>/</span> <Link href={`/cars?brand=${encodeURIComponent(car.brand)}`}>{car.brand}</Link>
      </nav>

      <header className="intro">
        <p className="model-type">{bodyLabel} <span aria-hidden>·</span> {fuelLabel}</p>
        <h1>{car.name}</h1>
      </header>
      <div className="top">
        <CarGallery key={car.id} car={car} />
        <div className="top-info">
          <p className="price-label">ราคาเริ่มต้น</p>
          <p className="price num">{baht(car.price)} <span>บาท</span></p>
          {priceDate && <p className="price-date small">ข้อมูลราคา ณ {priceDate}</p>}
          <div className="tags">
            <span className="badge">{car.seats} ที่นั่ง</span>
            {car.drivetrain && <span className="badge">{car.drivetrain}</span>}
            {car.safety_warning && <span className="badge danger">{car.safety_warning}</span>}
          </div>
          {fit?.r ? (
            <div className="price-fit">
              <div className="pf-head">
                {/* eslint-disable-next-line @next/next/no-img-element */}
                <img src="/mascot/room-avatar.png" alt="น้องรูม" className="pf-av" />
                <div>
                  <strong>เข้ากัน {Math.round(fit.r.score)}%</strong>
                  <span>จากเงื่อนไขที่คุณเพิ่งตอบไว้{lastBudget ? ` · งบ ${baht(lastBudget)} บ.` : ""}</span>
                </div>
              </div>
              <p>{recommendationReason(fit.r)}</p>
              <div className="pf-acts">
                <Link href="/advisor" className="pf-link">ปรับเงื่อนไขใหม่ ↗</Link>
                <button type="button" className="pf-clear" onClick={clearFit}>ล้างเงื่อนไข</button>
              </div>
            </div>
          ) : fitState === "none" ? (
            <div className="price-fit-cta">
              <span>อยากรู้ว่าคันนี้เข้ากับไลฟ์สไตล์และงบคุณแค่ไหน?</span>
              <Link href="/advisor" className="pf-link">เช็กกับน้องรูม (ตอบสั้นๆ 1 นาที) ↗</Link>
            </div>
          ) : null}
          <div className="top-acts">
            {!selected && (
              <button type="button" className="btn btn-s btn-pick" onClick={selectThisCar}>
                ✅ เลือกคันนี้ไปโชว์รูม
              </button>
            )}
            {car.official_url && (
              <a
                href={car.official_url}
                target="_blank"
                rel="noopener noreferrer"
                className="btn btn-s btn-official"
              >
                {car.official_url_scope === "model"
                  ? `ดูรุ่นนี้ที่เว็บทางการ ${car.brand} ↗`
                  : `ดูเว็บทางการ ${car.brand} ประเทศไทย ↗`}
              </a>
            )}
            <CompareButton id={car.id} />
            <Link href={`/cars?body=${encodeURIComponent(car.bodyType)}`} className="btn btn-s btn-ghost">ดูรถประเภทเดียวกัน</Link>
          </div>
        </div>
      </div>

      <nav className="detail-nav" aria-label="หัวข้อรายละเอียดรถ">
        {SECTIONS.map(([id, label]) => <a key={id} href={`#${id}`}>{label}</a>)}
        <a href="#prep">เตรียมไปโชว์รูม</a>
      </nav>

      <section className="block overview" id="overview" aria-labelledby="overview-heading">
          <h2 className="h2" id="overview-heading">ข้อมูลสำคัญก่อนเลือก</h2>
          <dl className="keys">
            <div><dt>อัตราสิ้นเปลือง</dt><dd className="num">{econ} <E k="economy" /></dd></div>
            <div><dt>กำลัง</dt><dd className="num">{unv(car, "horsepower") ? NOT_VERIFIED : `${car.horsepower} แรงม้า`}</dd></div>
            <div><dt>ค่าใช้จ่ายต่อปี</dt><dd className="num">{car.annual_cost ? `~${baht(car.annual_cost.total)} บาท` : "ไม่มีข้อมูล"}{car.annual_cost && electricOnly(car.fuelType, car.economy_unit) && <small> ({ELECTRIC_ONLY_NOTE})</small>}</dd></div>
            <div><dt>ผลทดสอบชน{car.crash_test ? ` (${car.crash_test.program})` : ""}</dt><dd><Stars n={car.crash_stars} program={car.crash_test?.program} /></dd></div>
          </dl>
          <div className="overview-notes">
            {car.features_has.length > 0 && (
              <div className="panel">
                <h3 className="h3">อุปกรณ์และจุดเด่น</h3>
                <ul>{car.features_has.slice(0, 4).map((feature) => <li key={feature}>{feature}</li>)}</ul>
              </div>
            )}
            {(car.features_missing.length > 0 || est.size > 0 || !car.crash_test) && (
              <div className="panel">
                <h3 className="h3">เรื่องที่ควรเช็กก่อนซื้อ</h3>
                <ul>
                  {car.features_missing.slice(0, 2).map((feature) => <li key={feature}>{formatMissingFeature(feature)}</li>)}
                  {!car.crash_test && <li>ยังไม่มีผลทดสอบชนสำหรับรุ่นนี้ในฐานข้อมูล</li>}
                  {est.size > 0 && <li><a className="link" href="#sources">ดูรายการสเปกที่ควรยืนยันกับผู้จำหน่าย</a></li>}
                </ul>
              </div>
            )}
          </div>
      </section>

      {top10.length > 1 && (
        <section className="block panel top10-cmp" aria-label="เทียบกับรถ 10 อันดับของคุณ">
          <h2 className="h2">เทียบกับรถ 10 อันดับที่แนะนำให้คุณ</h2>
          <p className="muted small">กดเลือกคันที่อยากเทียบ (สูงสุด 3 คัน) รายการนี้ใช้ร่วมกับหน้าผลแนะนำและหน้าเทียบรถ</p>
          <div className="t10-list">
            {top10.map((r) => {
              const on = cmp.has(r.id);
              const disabled = !on && cmp.full;
              return (
                <button key={r.id} type="button" className={`t10-chip ${on ? "on" : ""} ${r.id === id ? "self" : ""}`} aria-pressed={on} disabled={disabled}
                  onClick={() => cmp.toggle(r.id)} title={disabled ? "เทียบได้สูงสุด 3 คัน" : undefined}>
                  <b>#{r.rank}</b> {r.name}{r.id === id ? " (คันนี้)" : ""}{on ? " ✓" : ""}
                </button>
              );
            })}
          </div>
          <div className="t10-acts">
            <span className="muted small">เลือกไว้ {cmp.ids.length}/3 คัน</span>
            {cmp.ids.length >= 2 && <Link href="/advisor?step=3" className="btn btn-s btn-dark">เทียบด้วย AI ตามโจทย์ของคุณ →</Link>}
            {cmp.ids.length >= 2 && <Link href="/compare" className="btn btn-s btn-ghost">เทียบสเปก 3 มุม</Link>}
            {cmp.ids.length > 0 && <button type="button" className="btn btn-s btn-ghost" onClick={cmp.clear}>ล้าง</button>}
          </div>
        </section>
      )}

      {/* ---------------------------------------------------- personal fit */}
      {fitState !== "none" && (
        <section className="block panel fit">
          <div className="fit-top">
            <div>
              <h2 className="h2" style={{ marginBottom: 2 }}>เข้ากับเงื่อนไขที่คุณเพิ่งตอบไว้แค่ไหน</h2>
              {lastBudget && <p className="muted small" style={{ margin: 0 }}>คำนวณจากรอบที่คุณเพิ่งตอบไว้ (งบ {baht(lastBudget)} บาท)</p>}
            </div>
            <div className="fit-top-acts">
              <Link href="/advisor" className="btn btn-s btn-ghost">ตอบใหม่</Link>
              <button type="button" className="btn btn-s btn-ghost" onClick={clearFit}>ล้างเงื่อนไข</button>
            </div>
          </div>
          {fitState === "loading" && <div className="skeleton" style={{ height: 80 }} />}
          {fitState === "filtered" && (
            <p className="muted">รถคันนี้ไม่ผ่านเงื่อนไขที่คุณตั้งไว้ล่าสุด เช่น เกินเพดานงบ แบรนด์ หรือจำนวนที่นั่ง จึงไม่ถูกนำมาจัดอันดับ</p>
          )}
          {fitState === "ok" && fit && (
            <>
              <div className="fit-head">
                <div><b className="big num">{Math.round(fit.r.score)}%</b><span className="muted"> เข้ากัน</span></div>
                <div className="muted">อันดับ <b className="num">{fit.r.rank}</b> จาก {fit.total} คันที่ผ่านเงื่อนไข</div>
              </div>
              <table className="fit-table">
                <thead><tr><th>เรื่อง</th><th>คะแนนรถคันนี้</th><th>น้ำหนักที่คุณให้</th><th>ได้</th></tr></thead>
                <tbody>
                  {CARDS.map((c) => {
                    const v = fit.r.criteria[c.key];
                    return (
                      <tr key={c.key}>
                        <td><i style={{ background: CRIT_COLOR[c.key] }} />{c.label}</td>
                        <td>
                          {v === null ? <span className="muted">ไม่มีข้อมูล</span> : (
                            <span className="bar"><span style={{ width: `${Math.round(v * 100)}%`, background: CRIT_COLOR[c.key] }} /></span>
                          )}
                        </td>
                        <td className="num">{fit.weights[c.key]}%</td>
                        <td className="num"><b>+{fit.r.contribution[c.key] ?? 0}</b></td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
              {fit.r.over_budget && <p className="note warn">{fit.r.over_budget.label}</p>}
              {fit.r.lifestyle_detail.map((l) => (
                <p key={l.lifestyle} className="small"><b>{l.label}</b>{l.has.length > 0 && <> · จุดเด่น: {l.has.join(", ")}</>}{l.missing.length > 0 && <><span className="muted"> · ข้อจำกัด: {l.missing.map(formatMissingFeature).join(", ")}</span></>}</p>
              ))}
            </>
          )}
        </section>
      )}

      <div className="grid2 block">
        {/* -------------------------------------------------------- cost */}
        <section className="panel" id="costs">
          <h2 className="h2">ค่าใช้จ่ายหลังซื้อ</h2>
          {car.annual_cost ? (
            <>
              <div className="cost-row"><span>{car.fuelType === "ev" ? "ค่าไฟ" : car.economy_unit === "km/kWh" ? "ค่าไฟ (โหมด EV)" : "ค่าน้ำมัน"} ต่อปี</span><b className="num">{car.annual_cost.energy !== null ? `${baht(car.annual_cost.energy)} บาท` : "ไม่มีข้อมูล"}</b></div>
              <div className="cost-row"><span>ค่าบำรุงรักษาต่อปี <E k="maintenance_5y_thb" /></span><b className="num">{car.annual_cost.maintenance !== null ? `${baht(car.annual_cost.maintenance)} บาท` : "ไม่มีข้อมูล"}</b></div>
              <div className="cost-row total"><span>รวมต่อปี</span><b className="num">{baht(car.annual_cost.total)} บาท</b></div>
              <div className="cost-row"><span>รวม 5 ปี</span><b className="num">{baht(car.annual_cost.total * 5)} บาท</b></div>
              <p className="muted small">คิดที่ {baht(car.km_per_year)} กม. ต่อปี จากอัตราสิ้นเปลืองทางการของผู้ผลิต (NEDC/WLTP/CLTC ตามที่ประกาศในไทย) · น้ำมัน 38 บาท/ลิตร ดีเซล 32 บาท/ลิตร ไฟฟ้า 6 บาท/kWh ไม่รวมประกันและค่าผ่อน</p>
            </>
          ) : <p className="muted">ยังไม่มีข้อมูลพอจะคำนวณ</p>}
          {car.aftersales && (
            <div className="after">
              <div className="cost-row">
                <span>ความแพร่หลายของแบรนด์ในไทย</span>
                <b className="num">{car.aftersales.registrations ? `${baht(car.aftersales.registrations)} คัน` : "ไม่มีข้อมูล"}</b>
              </div>
              <div className="bar" aria-hidden><span style={{ width: `${Math.round(car.aftersales.score * 100)}%` }} /></div>
              <p className="muted small">
                ยิ่งมีรถแบรนด์นี้บนถนนมาก ยิ่งหาศูนย์บริการ อะไหล่ และคนซื้อต่อได้ง่าย (แสดงเป็นข้อมูล ไม่นำมาคิดคะแนน) ·
                ที่มา: {car.aftersales.source}
              </p>
            </div>
          )}
        </section>

        {/* ------------------------------------------------------ safety */}
        <section className="panel" id="safety">
          <h2 className="h2">ความปลอดภัย</h2>
          {(() => {
            const crashTests = car.crash_tests && car.crash_tests.length > 0 ? car.crash_tests : car.crash_test ? [car.crash_test] : [];
            if (crashTests.length === 0) {
              return (
                <>
                  <div className="cost-row"><span>ผลทดสอบชน</span><span><Stars n={null} /></span></div>
                  <p className="muted small" style={{ margin: "4px 0 8px" }}>รุ่นนี้ยังไม่เคยมีผลทดสอบการชนแบบให้ดาวเผยแพร่จากสถาบัน NCAP / IIHS สาธารณะ (ASEAN NCAP, ANCAP, Euro NCAP, IIHS, JNCAP, C-NCAP, NHTSA)</p>
                </>
              );
            }
            return (
              <div className="crash-list" aria-label="ผลทดสอบการชนจากสถาบันสากล">
                {crashTests.map((t, idx) => (
                  <div key={`${t.program}-${t.year ?? idx}`} className="crash-item">
                    <div className="crash-row">
                      <a href={t.url} target="_blank" rel="noreferrer" className="crash-prog">
                        {crashLabel(t)} ↗
                      </a>
                      <span>
                        {t.stars !== null && t.stars !== undefined ? (
                          <Stars n={t.stars} program={t.program} />
                        ) : t.rating ? (
                          <span className="award-badge">🏆 {t.rating}</span>
                        ) : null}
                      </span>
                    </div>
                    {t.note && <p className="muted small crash-note">{t.note}</p>}
                  </div>
                ))}
              </div>
            );
          })()}
          <div className="cost-row"><span>ถุงลมนิรภัย</span><b className="num">{unv(car, "airbags") ? NOT_VERIFIED : `${car.airbags} ใบ`}</b></div>
          <ul className="checks">
            {adas.map(([k, v]) => (
              <li key={k} className={v ? "yes" : v === false && !est.has("adas") ? "no" : "unk"}>
                <span aria-hidden>{v ? "✓" : v === false && !est.has("adas") ? "–" : "?"}</span>{ADAS_TH[k] || k}
                <span className="sr-only">{v ? "มี" : v === false && !est.has("adas") ? "ไม่มี" : NOT_VERIFIED}</span>
                {v === false && est.has("adas") && <span className="muted small"> {NOT_VERIFIED}</span>}
              </li>
            ))}
          </ul>
          {est.has("adas") && <p className="muted small">รายการระบบช่วยขับเป็นค่าประมาณ ยังไม่ได้ยืนยันกับสเปกผู้ผลิต</p>}
        </section>

        {/* --------------------------------------------------- lifestyle */}
        <section className="panel">
          <h2 className="h2">เหมาะกับการใช้งานแบบไหน</h2>
          {Object.entries(car.lifestyle_fit).map(([label, v]) => (
            <div key={label} className="ls-row">
              <span>{label}</span>
              {v === null ? <span className="muted small">ไม่มีข้อมูล</span> : (
                <span className="ls-meter">
                  <span className="bar"><span style={{ width: `${Math.round(v * 100)}%` }} /></span>
                  <b className="num ls-pct">{Math.round(v * 100)}%</b>
                </span>
              )}
            </div>
          ))}
          <p className="muted small">ตัวเลข % คือความเข้ากันกับการใช้งานนั้น คิดจากสัดส่วนอุปกรณ์ที่การใช้งานนั้นต้องการซึ่งรถคันนี้มี (100% = มีครบทุกอย่างที่ต้องการ, 0% = ไม่มีเลย) เป็นข้อมูลเทียบเบื้องต้น ไม่ใช่คะแนนรวมของรถ</p>
        </section>

        {/* ------------------------------------------------------- specs */}
        <section className="panel" id="specs">
          <h2 className="h2">ตัวรถและสเปก</h2>
          <dl className="specs">
            <div><dt>ความยาวตัวรถ</dt><dd className="num">{car.length_mm ? `${baht(car.length_mm)} มม.` : "ไม่มีข้อมูล"} <E k="length_mm" /></dd></div>
            <div><dt>ที่นั่ง</dt><dd className="num">{car.seats} ที่นั่ง</dd></div>
            <div><dt>ความจุท้ายรถ</dt><dd className="num">{car.has_cargo_bed ? "กระบะท้าย" : car.cargo_l ? `${car.cargo_l} ลิตร` : "ไม่มีข้อมูล"} <E k="cargo_l" /></dd></div>
            <div><dt>ความสูงใต้ท้องรถ</dt><dd className="num">{car.ground_clearance_mm ? `${car.ground_clearance_mm} มม.` : "ไม่มีข้อมูล"} <E k="ground_clearance_mm" /></dd></div>
            <div><dt>ระบบขับเคลื่อน</dt><dd>{car.drivetrain || "ไม่มีข้อมูล"} <E k="drivetrain" /></dd></div>
            <div><dt>เกียร์</dt><dd>{car.transmission === "auto" ? "อัตโนมัติ" : car.transmission === "manual" ? "ธรรมดา" : car.transmission || "ไม่มีข้อมูล"}</dd></div>
            <div><dt>รับประกัน</dt><dd className="num">{unv(car, "warranty") ? NOT_VERIFIED : <>{car.warrantyYears} ปี{car.warrantyKm && car.warrantyKm < 999999 ? ` / ${baht(car.warrantyKm)} กม.` : " ไม่จำกัดระยะทาง"}</>}</dd></div>
          </dl>
          {car.features_has.length > 0 && <p className="small"><b>จุดเด่นที่มี</b> {car.features_has.join(" · ")}</p>}
          {car.features_missing.length > 0 && <p className="small muted"><b>ข้อจำกัดที่ควรรู้</b> {car.features_missing.map(formatMissingFeature).join(" · ")}</p>}
        </section>
      </div>

      <div className="block extras">
        <ShowroomPrep id={id} budget={lastBudget} />
        <div id="owners"><OwnerVoices id={id} name={car.name} /></div>
      </div>

      {/* --------------------------------------------------------- sources */}
      <section className="block src" id="sources">
        <h2 className="h2">ที่มาของข้อมูล</h2>
        {car.official_url && (
          <p className="small">
            หน้าเว็บทางการของผู้ผลิต:{" "}
            <a href={car.official_url} target="_blank" rel="noopener noreferrer" className="link">
              {car.official_url.replace(/^https?:\/\/(www\.)?/, "").replace(/\/$/, "")} ↗
            </a>
            {car.official_url_scope === "brand" && <span className="muted"> (หน้ารวมรุ่นของแบรนด์ในไทย)</span>}
          </p>
        )}
        <p className="small">{priceSrc}</p>
        {car.price_source_ok === false && (
          <p className="small muted">⚠️ แหล่งอ้างอิงที่เรามีไม่ได้ระบุราคานี้ตรงตัว กรุณาตรวจสอบราคาปัจจุบันกับผู้จำหน่ายก่อนตัดสินใจ</p>
        )}
        {est.size > 0 && (
          <p className="small muted">
            ค่าที่ยังเป็นการประมาณ ยังไม่ได้ยืนยันกับผู้ผลิต: {Array.from(est).map((k) => EST_TH[k] || k).join(", ")}
          </p>
        )}
        <p className="small muted">
          {car.photo.angles ? (
            <>รูป: ภาพประกอบ 3 มุมสร้างด้วย AI โดยอ้างอิงรุ่นที่ขายจริง รายละเอียดบางจุดอาจไม่ตรงกับตัวรถ โปรดดูรถจริงที่โชว์รูมหรือเว็บทางการ</>
          ) : (
            <>รูป: {credit.ai ? credit.full : <>{credit.full.split(" · ")[0]} {credit.url && <a href={credit.url} target="_blank" rel="noreferrer">ดูต้นฉบับ</a>} · ดัดแปลงโดยตัดพื้นหลัง</>}</>
          )}
        </p>
      </section>

      <style jsx>{`
        .crumbs { color: var(--muted); margin-bottom: 14px; }
        .crumbs :global(a) { color: var(--ink-2); text-decoration: none; }
        .crumbs :global(a:hover) { text-decoration: underline; }
        .intro { margin: 0 0 18px; }
        .model-type { margin: 0 0 5px; font-size: 14px; font-weight: 600; color: var(--accent-ink); }
        .top { display: grid; grid-template-columns: minmax(0, 1.8fr) minmax(0, 1fr); gap: clamp(14px, 2vw, 24px); align-items: start; }
        .top-info { padding: clamp(18px, 3vw, 28px); border-radius: 20px; background: radial-gradient(circle at 90% 10%, rgba(28,220,232, .28), transparent 46%), var(--kc-gradient-dark, linear-gradient(135deg, #222222 0%, #171717 100%)); color: #fff; box-shadow: 0 18px 40px rgba(23,23,23, .22); }
        h1 { font-size: clamp(30px, 4.4vw, 54px); line-height: 1.12; letter-spacing: -.6px; margin: 0; }
        .price-label { margin: 0 0 3px; font-size: 14px; color: #B4C2DC; }
        .price { font-size: clamp(30px, 3.8vw, 45px); line-height: 1.15; font-weight: 700; margin: 0; letter-spacing: -.4px; }
        .price span { font-size: 16px; font-weight: 500; color: #B4C2DC; }
        .price-mo { margin: 6px 0 0; color: #53DDEA; }
        .mo-jump { color: #fff; font-weight: 600; text-decoration: underline; }
        .price-date { margin: 4px 0 0; color: #B4C2DC; }
        .t10-list { display: flex; flex-wrap: wrap; gap: 8px; margin: 12px 0; }
        .t10-chip { border: 1px solid #cfd6d8; background: #fff; border-radius: 999px; padding: 6px 12px; font-size: 13px; cursor: pointer; }
        .t10-chip.on { background: #171717; color: #fff; border-color: #171717; }
        .t10-chip.self { border-style: dashed; }
        .t10-chip:disabled { opacity: .45; cursor: not-allowed; }
        .t10-acts { display: flex; flex-wrap: wrap; gap: 8px; align-items: center; }
        .price-fit { display: grid; gap: 6px; padding: 12px 0 14px; border-top: 1px solid rgba(255, 255, 255, .18); font-size: 14px; }
        .pf-head { display: flex; align-items: center; gap: 10px; }
        .pf-head div { display: grid; }
        .pf-av { width: 34px; height: 34px; border-radius: 50%; background: radial-gradient(circle, #171717, #222222); border: 1.5px solid var(--kc-cyan, #1CDCE8); padding: 2px; object-fit: contain; flex-shrink: 0; }
        .price-fit strong { font-size: 19px; color: #E3F6F8; }
        .price-fit span { font-weight: 600; }
        .price-fit p { margin: 0; color: #E4EAF7; }
        .pf-acts { display: flex; flex-wrap: wrap; align-items: center; gap: 12px; margin-top: 2px; }
        .pf-link { color: #53DDEA; font-size: 13px; font-weight: 600; text-decoration: none; }
        .pf-link:hover { color: #fff; text-decoration: underline; }
        .pf-clear { border: 0; background: none; padding: 0; color: rgba(255, 255, 255, .68); font: inherit; font-size: 12.5px; cursor: pointer; text-decoration: underline; }
        .pf-clear:hover { color: #fff; }
        .price-fit-cta { display: grid; gap: 4px; padding: 12px 0 14px; border-top: 1px solid rgba(255, 255, 255, .16); font-size: 13.5px; color: #D5E0F2; }
        .fit-top { display: flex; align-items: flex-start; justify-content: space-between; flex-wrap: wrap; gap: 10px; margin-bottom: 12px; }
        .fit-top-acts { display: flex; gap: 6px; }
        .tags { display: flex; flex-wrap: wrap; gap: 6px; margin: 14px 0; }
        .top-acts :global(.btn) { min-height: 44px; }
        .btn-official { width: 100%; background: linear-gradient(110deg, var(--kc-royal-purple, #171717) 0%, var(--kc-electric-violet, #333333) 100%); color: #fff !important; border-color: transparent; font-weight: 700; box-shadow: 0 6px 18px rgba(23,23,23, .32); }
        .btn-official:hover { filter: brightness(1.08); }
        .top-info :global(:focus-visible) { outline-color: var(--kc-cyan, #1CDCE8); }
        .detail-nav { position: sticky; top: 74px; z-index: 5; overflow-x: auto; display: flex; border-block: 1px solid var(--line); background: var(--bg); margin-top: 16px; }
        .detail-nav a { display: inline-flex; align-items: center; min-height: 49px; padding-inline: 12px; white-space: nowrap; text-decoration: none; color: var(--ink-2); font-weight: 600; font-size: 14px; }
        .detail-nav a { border-bottom: 3px solid transparent; }
        .detail-nav a:hover { color: var(--accent); border-bottom-color: var(--accent); }
        .cp :global([id]) { scroll-margin-top: 128px; }
        .keys { display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); gap: 10px; margin: 0 0 14px; }
        .keys div { background: var(--surface); border: 1px solid var(--line); border-radius: 12px; padding: 12px 14px; }
        .overview-notes { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 14px; }
        .overview-notes ul { margin: 0; padding-inline-start: 20px; }
        @media (max-width: 760px) {
          .top { grid-template-columns: minmax(0, 1fr); }
          .keys { grid-template-columns: repeat(2, minmax(0, 1fr)); }
        }
        @media (max-width: 480px) { .overview-notes { grid-template-columns: minmax(0, 1fr); } }
        dt { font-size: 13px; color: var(--muted); }
        dd { margin: 2px 0 0; font-weight: 600; }
        .top-acts { display: flex; flex-wrap: wrap; gap: 8px; }
        .btn-pick { background: #38C498; color: #171717; border: 0; font-weight: 700; cursor: pointer; }
        .selected-banner { margin-bottom: 18px; padding: 16px 20px; border-radius: 20px; background: linear-gradient(135deg, #E8FBF3 0%, #F0FAFB 100%); border: 1.5px solid #0F9D74; display: grid; gap: 12px; }
        .sb-kicker { display: inline-block; font-size: 12px; font-weight: 800; color: #0F9D74; background: #fff; padding: 2px 10px; border-radius: 999px; margin-bottom: 4px; }
        .sb-copy strong { display: block; font-size: 17px; color: #171717; }
        .sb-copy p { margin: 4px 0 0; font-size: 13.5px; color: var(--muted); }
        .sb-acts { display: flex; flex-wrap: wrap; gap: 8px; }
        .block { margin-top: 28px; }
        .fit-head { display: flex; justify-content: space-between; align-items: baseline; flex-wrap: wrap; gap: 8px; margin-bottom: 10px; }
        .big { font-size: 34px; color: var(--accent); letter-spacing: -.5px; }
        .fit-table { width: 100%; border-collapse: collapse; font-size: 14.5px; }
        .fit-table th { text-align: left; font-weight: 500; color: var(--muted); font-size: 13px; padding: 6px 4px; border-bottom: 1px solid var(--line); }
        .fit-table td { padding: 9px 4px; border-bottom: 1px solid var(--line-soft); }
        .fit-table td:first-child { white-space: nowrap; }
        .fit-table i { display: inline-block; width: 9px; height: 9px; border-radius: 3px; margin-right: 8px; }
        .ls-meter { display: inline-flex; align-items: center; gap: 10px; flex: 1; justify-content: flex-end; min-width: 0; }
        .ls-meter .bar { flex: 1; }
        .ls-pct { min-width: 3.2em; text-align: right; font-size: 14px; }
        .bar { display: inline-block; width: 100%; max-width: 220px; height: 8px; border-radius: 99px; background: var(--line-soft); overflow: hidden; vertical-align: middle; }
        .bar span { display: block; height: 100%; background: var(--accent); border-radius: 99px; }
        .note { margin: 10px 0 0; font-size: 14px; }
        .note.warn { color: #7A5200; }
        .grid2 { display: grid; grid-template-columns: 1fr 1fr; gap: 16px; }
        @media (max-width: 800px) { .grid2 { grid-template-columns: 1fr; } }
        .cost-row { display: flex; justify-content: space-between; gap: 12px; padding: 9px 0; border-bottom: 1px solid var(--line-soft); }
        .crash-list { display: grid; gap: 6px; padding-bottom: 8px; border-bottom: 1px solid var(--line-soft); }
        .crash-item { display: grid; gap: 2px; padding: 6px 0; border-bottom: 1px dashed var(--line-soft); }
        .crash-item:last-child { border-bottom: 0; padding-bottom: 2px; }
        .crash-row { display: flex; justify-content: space-between; align-items: center; flex-wrap: wrap; gap: 8px; }
        .crash-prog { font-size: 14px; font-weight: 600; color: var(--accent-ink); text-decoration: none; }
        .crash-prog:hover { text-decoration: underline; }
        .crash-note { margin: 0; }
        .award-badge { display: inline-flex; align-items: center; gap: 4px; padding: 3px 10px; border-radius: 999px; background: #F1FBFC; color: #171717; border: 1px solid rgba(23,23,23, .22); font-size: 12.5px; font-weight: 700; }
        .cost-row.total { font-size: 17px; }
        .cost-row.total b { color: var(--accent); }
        .checks { list-style: none; padding: 0; margin: 10px 0 0; display: grid; gap: 6px; }
        .checks li { display: flex; gap: 10px; align-items: center; font-size: 14.5px; }
        .checks li span:first-child { width: 22px; height: 22px; border-radius: 50%; display: grid; place-items: center; font-size: 12px; font-weight: 700; }
        .checks .yes span:first-child { background: var(--accent-wash); color: var(--accent-ink); }
        .checks .no span:first-child { background: var(--line-soft); color: var(--muted); }
        .checks .no { color: var(--muted); }
        .checks .unk span:first-child { background: var(--signal-wash); color: #8A5D00; }
        .ls-row { display: grid; grid-template-columns: 1fr 210px; gap: 12px; align-items: center; padding: 7px 0; font-size: 14.5px; }
        .specs { display: grid; grid-template-columns: 1fr 1fr; gap: 12px; margin: 0 0 12px; }
        .est-mark { font-size: 11px; font-weight: 600; color: #8A5D00; background: var(--signal-wash); border-radius: 6px; padding: 1px 6px; margin-left: 4px; vertical-align: 1px; }
        .extras { display: grid; gap: 16px; }
        .after { margin-top: 14px; }
        .after .bar { max-width: none; margin: 4px 0 6px; }
        .src p { margin: 4px 0; max-width: 90ch; overflow-wrap: anywhere; }
      `}</style>
    </div>
  );
}
