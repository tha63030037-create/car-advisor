import { baht, BODY_TH, type Result } from "./api";

export function recommendationReason(result: Result): string {
  const budgetReason = result.over_budget
    ? `ราคาเกินงบที่ตั้งไว้ ${baht(result.over_budget.amount)} บาท อยู่ในช่วงที่คุณยอมเพิ่ม`
    : "ราคาอยู่ในงบที่คุณตั้งไว้";

  for (const { key } of result.top_criteria) {
    if (key === "lifestyle") {
      const usage = result.lifestyle_detail.find(({ fit, has }) => fit !== null && fit >= 0.7 && has.length > 0);
      if (usage) return `${usage.has[0]} · เหมาะกับโจทย์${usage.label}`;
    }
    if (key === "budget") return budgetReason;
    if (key === "design" && result.criteria.design === 1 && BODY_TH[result.bodyType]) {
      return `ตัวถัง ${BODY_TH[result.bodyType]} ตรงกับแบบที่คุณเลือก`;
    }
  }

  return budgetReason;
}
