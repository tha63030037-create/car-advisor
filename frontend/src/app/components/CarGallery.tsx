"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import type { CarSummary } from "../lib/api";
import { CarPhoto, PhotoCredit } from "./Site";

const modelViews: Record<number, { url: string; label: string; illustration?: string }> = {
  60: { url: "https://www.mitsubishi-motors.co.th/th/cars/xpandercrosshev/design", label: "ดูดีไซน์ของรุ่น HEV จาก Mitsubishi", illustration: "ภาพประกอบ Mitsubishi Xpander Cross" },
  130: { url: "https://www.mazda.co.th/en/mazda6e-virtual-showroom", label: "ดูรถ 360° ที่ Mazda Thailand" },
};

type AngleKey = "front34" | "side" | "rear";
const ANGLE_ITEMS: { key: AngleKey; label: string }[] = [
  { key: "front34", label: "มุมหน้า 3/4" },
  { key: "side", label: "มุมด้านข้าง" },
  { key: "rear", label: "มุมด้านท้าย" },
];

// Cars without the AI set can still have two real photos, each with its own credit.
const REAL_ITEMS: { key: AngleKey; label: string }[] = [
  { key: "front34", label: "ด้านหน้า" },
  { key: "rear", label: "ด้านท้าย" },
];

export function CarGallery({ car }: { car: CarSummary }) {
  const [selectedAngle, setSelectedAngle] = useState<AngleKey>("front34");
  const dialog = useRef<HTMLDialogElement>(null);
  const touchStart = useRef<{ x: number; y: number } | null>(null);
  const swiped = useRef(false);
  // colour-swatch picker removed (16 Dec 2026, owner request): the photo is always the main image or an angle
  const angles = car.photo.angles;
  const hasAngles = Boolean(angles?.front34 && angles?.side && angles?.rear);
  const rear = hasAngles ? null : car.photo.rear;
  const multi = hasAngles || Boolean(rear);
  const items = hasAngles ? ANGLE_ITEMS : REAL_ITEMS;
  const activeAngleLabel = items.find((a) => a.key === selectedAngle)?.label ?? "";
  const photo = hasAngles && angles
      ? { file: angles[selectedAngle], credit: car.photo.credit }
      : rear && selectedAngle === "rear" ? rear : car.photo;
  const isStudioAngle = hasAngles;
  const view = modelViews[car.id];
  const label = multi
      ? `${car.name} · ${activeAngleLabel}`
      : view?.illustration || car.name;

  const activeAngleIndex = Math.max(0, items.findIndex((a) => a.key === selectedAngle));
  const stepAngle = useCallback((dir: -1 | 1) => {
    setSelectedAngle((cur) => {
      const idx = items.findIndex((a) => a.key === cur);
      const next = (idx + dir + items.length) % items.length;
      return items[next].key;
    });
  }, [items]);

  useEffect(() => {
    if (!multi) return;
    const onKey = (e: KeyboardEvent) => {
      const tag = (e.target as HTMLElement | null)?.tagName;
      if (tag === "INPUT" || tag === "TEXTAREA" || tag === "SELECT") return;
      if (e.key === "ArrowLeft") { e.preventDefault(); stepAngle(-1); }
      else if (e.key === "ArrowRight") { e.preventDefault(); stepAngle(1); }
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [multi, stepAngle]);

  return (
    <figure className="gallery" id="photos">
      <div
        className={`stage-wrap${isStudioAngle ? " studio" : ""}`}
        onTouchStart={(e) => {
          if (!multi || e.touches.length !== 1) return;
          touchStart.current = { x: e.touches[0].clientX, y: e.touches[0].clientY };
          swiped.current = false;
        }}
        onTouchEnd={(e) => {
          if (!multi || !touchStart.current || e.changedTouches.length !== 1) return;
          const dx = e.changedTouches[0].clientX - touchStart.current.x;
          const dy = e.changedTouches[0].clientY - touchStart.current.y;
          touchStart.current = null;
          if (Math.abs(dx) > 40 && Math.abs(dx) > Math.abs(dy)) {
            swiped.current = true;
            stepAngle(dx < 0 ? 1 : -1);
          }
        }}
      >
        <button
          className={`stage${isStudioAngle ? " studio" : ""}`}
          type="button"
          onClick={() => {
            if (swiped.current) { swiped.current = false; return; }
            dialog.current?.showModal();
          }}
          aria-label="ขยายรูปรถ"
        >
          <CarPhoto key={photo.file} photo={photo} alt={label} priority />
          {multi && (
            <span className="angle-badge num">{activeAngleIndex + 1}/{items.length} · {activeAngleLabel}</span>
          )}
          <span className="zoom">ขยายรูป <span aria-hidden>↗</span></span>
        </button>
        {multi && (
          <>
            <button type="button" className="nav-arrow prev" aria-label="มุมก่อนหน้า" onClick={() => stepAngle(-1)}>‹</button>
            <button type="button" className="nav-arrow next" aria-label="มุมถัดไป" onClick={() => stepAngle(1)}>›</button>
          </>
        )}
      </div>
      <figcaption>
        {multi && (
          <div className={`angle-strip${hasAngles ? "" : " two"}`} role="group" aria-label={`เลือกมุมมองรถ ${items.length} มุม`}>
            {items.map((item) => {
              const pressed = selectedAngle === item.key;
              return (
                <button
                  key={item.key}
                  type="button"
                  className="angle-thumb"
                  aria-pressed={pressed}
                  onClick={() => setSelectedAngle(item.key)}
                >
                  {/* eslint-disable-next-line @next/next/no-img-element */}
                  <img src={`/cars/${angles ? angles[item.key] : item.key === "rear" && rear ? rear.file : car.photo.file}`} alt={`${car.name} ${item.label}`} loading="lazy" />
                  <span>{item.label}</span>
                </button>
              );
            })}
          </div>
        )}
        <div className="caption-row">
          {view?.illustration && <span className="muted small">{view.illustration}</span>}
          {isStudioAngle
              ? <span className="muted small">ภาพประกอบสร้างด้วย AI · {activeAngleLabel}</span>
              : <PhotoCredit credit={photo.credit} />}
          {rear?.note && selectedAngle === "rear" && <span className="muted small">{rear.note}</span>}
          {view && <a href={view.url} target="_blank" rel="noreferrer" className="link">{view.label} <span aria-hidden>↗</span></a>}
        </div>
      </figcaption>
      <dialog ref={dialog} className="lightbox" aria-label={label} onClick={(event) => {
        if (event.target === event.currentTarget) dialog.current?.close();
      }}>
        <div className="lightbox-inner">
          <div className="lightbox-head">
            <strong>{label}</strong>
            <div className="lightbox-acts">
              {multi && (
                <>
                  <button type="button" className="btn btn-s btn-ghost" onClick={() => stepAngle(-1)}>‹ มุมก่อนหน้า</button>
                  <button type="button" className="btn btn-s btn-ghost" onClick={() => stepAngle(1)}>มุมถัดไป ›</button>
                </>
              )}
              <button type="button" className="btn btn-s btn-ghost" autoFocus onClick={() => dialog.current?.close()}>ปิดรูป</button>
            </div>
          </div>
          <CarPhoto key={photo.file} photo={photo} alt={label} />
        </div>
      </dialog>
      <style jsx>{`
        .gallery { min-width: 0; margin: 0; }
        .stage-wrap { position: relative; }
        .stage { position: relative; display: block; width: 100%; padding: 0; border: 0; overflow: hidden; border-radius: 18px; background: radial-gradient(ellipse at 52% 45%, #fff, #d8e4f2); color: var(--ink); cursor: zoom-in; font: inherit; }
        .stage.studio { background: #E3E2DF; }
        .stage :global(.car-img) { aspect-ratio: 16 / 9; border-radius: 0; object-fit: contain; background: transparent; mix-blend-mode: multiply; }
        .stage.studio :global(.car-img) { mix-blend-mode: normal; object-fit: contain; background: #E3E2DF; }
        .angle-badge { position: absolute; left: 12px; top: 12px; padding: 5px 11px; border-radius: 999px; background: rgb(20 33 61 / .78); color: #fff; font-size: 12.5px; font-weight: 600; backdrop-filter: blur(4px); }
        .zoom { position: absolute; right: 12px; bottom: 12px; display: inline-flex; gap: 8px; align-items: center; min-height: 44px; padding: 0 13px; border-radius: 999px; background: var(--surface); font-size: 13px; font-weight: 600; }
        .stage:hover .zoom { background: var(--accent-wash); }
        .nav-arrow { position: absolute; top: 50%; transform: translateY(-50%); width: 44px; height: 44px; border-radius: 999px; border: 1px solid var(--line); background: rgb(255 255 255 / .9); color: var(--ink); font-size: 24px; line-height: 1; display: grid; place-items: center; cursor: pointer; }
        .nav-arrow:hover { background: var(--accent-wash); border-color: var(--accent); }
        .nav-arrow.prev { left: 10px; }
        .nav-arrow.next { right: 10px; }
        .angle-strip { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 8px; margin-top: 10px; }
        .angle-strip.two { grid-template-columns: repeat(2, minmax(0, 1fr)); max-width: 420px; }
        .angle-thumb { display: grid; gap: 4px; padding: 6px; border-radius: 12px; border: 1.5px solid var(--line); background: var(--surface); color: var(--ink-2); font: inherit; font-size: 12px; font-weight: 600; text-align: center; cursor: pointer; }
        .angle-thumb img { width: 100%; aspect-ratio: 16 / 9; object-fit: contain; border-radius: 8px; background: #E3E2DF; display: block; }
        .angle-thumb:hover { border-color: var(--accent); }
        .angle-thumb[aria-pressed="true"] { border-color: var(--accent); background: var(--accent-wash); color: var(--accent-ink); }
        .caption-row { display: flex; align-items: center; justify-content: space-between; flex-wrap: wrap; gap: 4px 12px; margin-top: 8px; }
        .caption-row :global(.credit) { flex: 1 1 180px; }
        .caption-row .link { display: inline-flex; align-items: center; gap: 5px; min-height: 44px; font-size: 13px; font-weight: 600; }
        .swatches { display: flex; align-items: center; flex-wrap: wrap; gap: 4px; margin-top: 8px; }
        .swatches button { display: grid; place-items: center; min-height: 44px; min-width: 44px; border-radius: 999px; border: 1px solid transparent; font: inherit; color: var(--ink); background: transparent; cursor: pointer; }
        .swatches button[aria-pressed="true"] { border-color: var(--accent); background: var(--accent-wash); }
        .swatches .original { padding-inline: 12px; font-size: 13px; }
        .swatch span { width: 28px; height: 28px; border-radius: 50%; border: 1px solid #708095; }
        .lightbox { width: min(960px, calc(100% - 24px)); max-height: calc(100% - 24px); padding: 0; border: 0; border-radius: 18px; background: var(--surface); color: var(--ink); }
        .lightbox::backdrop { background: rgb(9 18 34 / .82); }
        .lightbox-inner { padding: 12px; }
        .lightbox-head { display: flex; align-items: center; justify-content: space-between; flex-wrap: wrap; gap: 8px 12px; margin-bottom: 8px; }
        .lightbox-acts { display: flex; align-items: center; gap: 6px; }
        .lightbox :global(.car-img) { max-height: 76dvh; aspect-ratio: auto; object-fit: contain; }
      `}</style>
    </figure>
  );
}
