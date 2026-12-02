"use client";

import { useRef, useState } from "react";
import { MODEL_SPECIFIC_COLORS } from "../carColors";
import type { CarSummary } from "../lib/api";
import { CarPhoto, PhotoCredit } from "./Site";

const modelViews: Record<number, { url: string; label: string; illustration?: string }> = {
  60: { url: "https://www.mitsubishi-motors.co.th/th/cars/xpandercrosshev/design", label: "ดูดีไซน์ของรุ่น HEV จาก Mitsubishi", illustration: "ภาพประกอบ Mitsubishi Xpander Cross" },
  130: { url: "https://www.mazda.co.th/en/mazda6e-virtual-showroom", label: "ดูรถ 360° ที่ Mazda Thailand" },
};

export function CarGallery({ car }: { car: CarSummary }) {
  const [selectedColor, setSelectedColor] = useState<string | null>(null);
  const dialog = useRef<HTMLDialogElement>(null);
  const colors = (MODEL_SPECIFIC_COLORS[car.name] ?? []).flatMap((color) =>
    color.imageFile ? [{ ...color, file: color.imageFile }] : [],
  );
  const active = colors.find((color) => color.file === selectedColor);
  const photo = active ? { file: active.file } : car.photo;
  const view = modelViews[car.id];
  const label = active ? `${car.name} · ตัวอย่างสี${active.thaiName}` : view?.illustration || car.name;

  return (
    <figure className="gallery" id="photos">
      <button className="stage" type="button" onClick={() => dialog.current?.showModal()} aria-label="ขยายรูปรถ">
        <CarPhoto key={photo.file} photo={photo} alt={label} priority />
        <span className="zoom">ขยายรูป <span aria-hidden>↗</span></span>
      </button>
      <figcaption>
        {colors.length > 0 && (
          <div className="swatches" role="group" aria-label="ภาพตัวอย่างสีรถ">
            <button type="button" className="original" aria-pressed={!active} onClick={() => setSelectedColor(null)}>ภาพหลัก</button>
            {colors.map((color) => (
              <button type="button" key={color.file} className="swatch" aria-label={color.thaiName} aria-pressed={active?.file === color.file} title={color.thaiName} onClick={() => setSelectedColor(color.file)}>
                <span style={{ backgroundColor: color.hex }} />
              </button>
            ))}
          </div>
        )}
        <div className="caption-row">
          {!active && view?.illustration && <span className="muted small">{view.illustration}</span>}
          {active ? <span className="muted small">ภาพตัวอย่างสี{active.thaiName}</span> : <PhotoCredit credit={car.photo.credit} />}
          {view && <a href={view.url} target="_blank" rel="noreferrer" className="link">{view.label} <span aria-hidden>↗</span></a>}
        </div>
      </figcaption>
      <dialog ref={dialog} className="lightbox" aria-label={label} onClick={(event) => {
        if (event.target === event.currentTarget) dialog.current?.close();
      }}>
        <div className="lightbox-inner">
          <div className="lightbox-head"><strong>{label}</strong><button type="button" className="btn btn-s btn-ghost" autoFocus onClick={() => dialog.current?.close()}>ปิดรูป</button></div>
          <CarPhoto key={photo.file} photo={photo} alt={label} />
        </div>
      </dialog>
      <style jsx>{`
        .gallery { min-width: 0; margin: 0; }
        .stage { position: relative; display: block; width: 100%; padding: 0; border: 0; overflow: hidden; border-radius: 18px; background: radial-gradient(ellipse at 52% 45%, #fff, #d8e4f2); color: var(--ink); cursor: zoom-in; font: inherit; }
        .stage :global(.car-img) { aspect-ratio: 16 / 9; border-radius: 0; object-fit: contain; background: transparent; mix-blend-mode: multiply; }
        .zoom { position: absolute; right: 12px; bottom: 12px; display: inline-flex; gap: 8px; align-items: center; min-height: 44px; padding: 0 13px; border-radius: 999px; background: var(--surface); font-size: 13px; font-weight: 600; }
        .stage:hover .zoom { background: var(--accent-wash); }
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
        .lightbox-head { display: flex; align-items: center; justify-content: space-between; gap: 12px; margin-bottom: 8px; }
        .lightbox :global(.car-img) { max-height: 76dvh; aspect-ratio: auto; object-fit: contain; }
      `}</style>
    </figure>
  );
}
