import type { CaseRow } from "./api";

export function patientLine(p: CaseRow["patient"]): string {
  const age = p.age_years != null ? `${p.age_years} y` : p.age_months != null ? `${p.age_months} mo` : "age ?";
  const sex = p.sex === "M" ? "male" : p.sex === "F" ? "female" : null;
  return [age, sex, p.weight_kg ? `${p.weight_kg} kg` : null, p.pregnant ? "pregnant" : null].filter(Boolean).join(" · ");
}

export const pretty = (s: string) => s.replaceAll("_", " ");

// GSM-7: 160 chars in one SMS, 153 per part when split.
export const smsParts = (text: string) => (text.length <= 160 ? 1 : Math.ceil(text.length / 153));

export function ago(iso: string, now = Date.now()): string {
  const mins = Math.round((now - new Date(iso).getTime()) / 60000);
  if (mins < 1) return "just now";
  if (mins < 60) return `${mins} min ago`;
  const h = Math.round(mins / 60);
  return h < 48 ? `${h} h ago` : `${Math.round(h / 24)} d ago`;
}

/** "42 min", "3 h": how long a case has waited, for "Waiting 42 min". */
export const waited = (iso: string, now = Date.now()) => ago(iso, now).replace(/ ago$/, "").replace("just now", "<1 min");

export const CHECKIN_LABEL: Record<string, string> = {
  taken: "Took the medicine", fine: "Feeling fine", unwell: "Not feeling well", dizziness: "Dizzy (matha ghora)",
  chest_pain: "Chest pain", fever: "Fever", breathless: "Short of breath", other: "Something else",
};
