import React from "react";

/** Cars whose match score is within this many points are called a tie. */
export const CLOSE_GAP = 2;
const SHOWN = 3;

export interface CloseCar {
  id: number;
  name: string;
  score: number | null;
  price: number;
  yearly: number | null;
  /** the yearly figure counts electricity only */
  electricOnly?: boolean;
  /** undefined while the car's specs are still loading */
  spec?: { length: number | null; stars: number | null; program?: string | null };
}

const num = (n: number) => n.toLocaleString("th-TH");

/** The id holding the single best value, or null when a value is missing or two cars share it. */
function bestId(cars: CloseCar[], value: (c: CloseCar) => number | null, better: "low" | "high"): number | null {
  const vals = cars.map(value);
  if (vals.some((v) => v == null)) return null;
  const best = better === "low" ? Math.min(...(vals as number[])) : Math.max(...(vals as number[]));
  const winners = cars.filter((_, i) => vals[i] === best);
  return winners.length === 1 ? winners[0].id : null;
}

export function CloseCall({ cars }: { cars: CloseCar[] }) {
  const scored = cars.filter((c) => c.score != null);
  const top = Math.max(...scored.map((c) => c.score as number));
  const close = scored.filter((c) => top - (c.score as number) <= CLOSE_GAP).sort((a, b) => (b.score as number) - (a.score as number));
  if (close.length < 2) return null;
  const shown = close.slice(0, SHOWN);
  if (shown.some((c) => !c.spec)) return null;

  const cheapest = bestId(shown, (c) => c.price, "low");
  const thrifty = bestId(shown, (c) => c.yearly, "low");
  const shortest = bestId(shown, (c) => c.spec!.length, "low");
  const safest = bestId(shown, (c) => c.spec!.stars, "high");
  const mark = (on: boolean, text: string) => (on ? <b>{text}</b> : <span>{text}</span>);

  return (
    <div className="close-call" role="note">
      <b className="cc-title">🤝 สูสีกัน: {close.length} คันคะแนนห่างกันไม่เกิน {CLOSE_GAP}%</b>
      <p>ลำดับในกลุ่มนี้แทบไม่ต่างกัน ลองเลือกจากเรื่องที่คุณให้ความสำคัญ (ตัวหนา = ดีที่สุดในกลุ่มที่แสดง)</p>
      <ul>
        {shown.map((c) => (
          <li key={c.id}>
            <strong>{c.name}</strong>
            {mark(c.id === cheapest, `ราคา ${num(c.price)} บาท`)}
            {c.yearly != null && mark(c.id === thrifty, `ค่าใช้จ่ายราว ${num(c.yearly)} บาท/ปี${c.electricOnly ? " (เฉพาะตอนใช้ไฟ)" : ""}`)}
            {c.spec!.length != null && mark(c.id === shortest, `ยาว ${num(c.spec!.length)} มม.`)}
            {mark(c.id === safest, c.spec!.stars != null && c.spec!.program ? `ผลทดสอบชน ${c.spec!.program} ${c.spec!.stars} ดาว` : "ยังไม่มีผลดาวทดสอบชน")}
          </li>
        ))}
      </ul>
      <p className="cc-note">
        {close.length > shown.length && `และอีก ${close.length - shown.length} คันที่คะแนนใกล้กัน · `}
        คะแนนเท่ากันเรียงคันที่ราคาใกล้งบกว่าก่อน · คะแนนเข้ากันยังไม่รวมผลทดสอบชน
      </p>
    </div>
  );
}
