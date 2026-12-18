// Browser -> /api/* -> FastAPI backend (see next.config.ts rewrite).
// Pin the mode to this document. A second tab changing modes must never reroute a pending form.
export const carrierMode = typeof document !== "undefined" && document.documentElement.dataset.mode === "carrier";
export async function api<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(`/api${path}`, {
    ...init,
    headers: { "Content-Type": "application/json", ...init?.headers, "X-Ashwas-View": carrierMode ? "carrier" : "demo" },
    cache: "no-store",
  });
  if (!res.ok) {
    let detail = res.statusText;
    try {
      detail = (await res.json()).detail ?? detail;
    } catch {}
    throw new Error(`${res.status}: ${detail}`);
  }
  return res.json() as Promise<T>;
}

export const post = <T>(path: string, body?: unknown) =>
  api<T>(path, { method: "POST", body: body === undefined ? undefined : JSON.stringify(body) });

export type Verdict = "GREEN" | "AMBER" | "RED";

export type OutMsg = { id: number; to: string; text: string; channel: "sms" | "flash" | "ussd" | "otp"; session_id: string | null; ussd_op: string | null; at: string };

export type Status = { restricted_testing: boolean; registration_paused: boolean; callbacks_paused: boolean; ai: "live" | "fallback"; ai_provider: string; ai_model: string; applink: string; env: "production" | "sandbox"; rules_version: string; rules_signed_off: boolean; now: string; time_acceleration: boolean };

export type Step = { who?: "vd" | "patient" | "family"; sms?: string; ussd?: string; action?: "approve" | "advance" | "summary"; hours?: number; note: string };
export type Scenario = { id: string; title: string; steps: Step[] };
export type Phone = { number: string; label: string; name: string };
export type ScenarioFile = { phones: Record<"vd" | "patient" | "family", Phone>; scenarios: Scenario[] };

export type CaseRow = {
  id: number; code: string; status: string; verdict: Verdict | null; raw_text: string;
  village_doctor: string; union: string;
  patient: { age_years?: number | null; age_months?: number | null; sex?: string | null; weight_kg?: number | null; pregnant?: boolean | null };
  symptoms: string[]; danger_signs: string[]; created_at: string; updated_at: string;
};

export type PlanItem = { generic: string; brand: string | null; form: string; mg_per_dose: number | null; times_per_day: number; days: number; ml_per_dose: number | null; tabs_per_dose: number | null };

export type CaseDetail = CaseRow & {
  extraction: {
    vitals: Record<string, number | null>;
    planned_drugs: { raw: string; brand: string | null; generic: string | null; form: string | null; dose_text: string | null }[];
    confidence: number; language: string;
  } | null;
  plan: PlanItem[] | null; plan_text: string[]; notes: string[] | null; trace?: import("@/components/Decision").Trace; ai_summary: string; draft_reply: string; final_reply: string;
  rule_hits: { id: string; verdict: Verdict; description: string; source: string }[];
  messages: { direction: "in" | "out"; text: string; at: string }[];
  review: { action: string; doctor: string; bmdc: string; text: string; at: string }[];
  facility: { name: string; phone: string; type: string } | null;
};

export type Me = { id: number; role: "admin" | "doctor" | "family" | "village" | "patient"; name: string; phone: string; bmdc: string; status: "pending" | "approved" | "rejected" | "closed" };
export type VdNeeds = "answer" | "doctor_question" | "pay" | "dispense" | "kemon_achen" | null;
export type VdCase = {
  id: number; code: string; status: string; verdict: Verdict | null; needs: VdNeeds; fee: string | null; sandbox_otp: string | null;
  patient: { age_years?: number | null; age_months?: number | null; sex?: "M" | "F" | null; weight_kg?: number | null };
  symptoms: string[]; kemon_achen: "waiting" | "running" | null; medicines: { name: string; label: string }[]; created_at: string; updated_at: string;
  messages: { id: number; direction: "in" | "out"; text: string; at: string }[];
};
export type VdMe = {
  name: string; code: string; union: string; upazila: string; subscription: string; cases: Partial<Record<Verdict, number>>;
  learning: { topic: string; title: string; mistakes: number; right_since_last: number; repeated_after_lesson: number }[];
};
export type AuditRow = { id: number; kind: string; actor: string; summary: string; case_id: number | null; at: string };

export type KaPatientRow = {
  id: number; name: string; phone: string; enrolled: boolean; age_years: number | null; village_doctor: string | null; family: string[];
  taken: number; due: number; last_checkin: { category: string; at: string } | null; last_alert: { level: Verdict; text: string; at: string } | null;
};
export type DoseStatus = "failed" | "taken" | "missed" | "sent" | "skipped" | "upcoming" | "pending";
export type KaPatient = {
  patient: { id: number; name: string; phone: string; age_years: number | null; enrolled: boolean };
  family: { name: string; phone: string }[]; medicines: string[]; adherence: { taken: number; due: number };
  week: { date: string; doses: { id: number; at: string; status: DoseStatus }[] }[]; now: string;
  checkins: { answer: string; category: string; at: string }[];
  readings: { kind: "bp" | "sugar" | "spo2" | "temp"; value1: number; value2: number | null; verdict: Verdict; at: string }[];
  alerts: { level: Verdict; text: string; to: string; at: string }[];
  summary: { text: string; at: string } | null;
};
