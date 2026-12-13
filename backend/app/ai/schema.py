"""The structured case the AI (or the fallback extractor) produces from a village doctor's SMS."""
from typing import Literal

from pydantic import BaseModel, Field


class Patient(BaseModel):
    age_years: float | None = None
    age_months: float | None = None
    sex: Literal["M", "F"] | None = None
    weight_kg: float | None = None
    pregnant: bool | None = None


class Symptom(BaseModel):
    name: str
    duration_days: float | None = None
    severity: Literal["mild", "moderate", "severe"] | None = None


class Vitals(BaseModel):
    temp_f: float | None = None
    resp_rate: float | None = None
    bp_sys: float | None = None
    bp_dia: float | None = None
    pulse: float | None = None
    spo2: float | None = None
    glucose_mmol: float | None = None


class PlannedDrug(BaseModel):
    raw: str
    brand: str | None = None
    generic: str | None = None
    form: str | None = None
    dose_text: str | None = None
    mg_per_dose: float | None = None
    times_per_day: float | None = None
    days: float | None = None


class Extraction(BaseModel):
    patient: Patient = Field(default_factory=Patient)
    symptoms: list[Symptom] = Field(default_factory=list)
    vitals: Vitals = Field(default_factory=Vitals)
    danger_signs_reported: list[str] = Field(default_factory=list)
    planned_drugs: list[PlannedDrug] = Field(default_factory=list)
    missing_fields: list[str] = Field(default_factory=list)
    language: Literal["banglish", "bangla", "english", "mixed"] = "banglish"
    confidence: float = 0.0
    other_problems: list[str] = Field(default_factory=list)  # complaints outside SYMPTOMS, so they are not lost
    concern: str | None = None  # AI's reason to want a doctor; can only raise a verdict, never lower it

    def age_in_years(self) -> float | None:
        p = self.patient
        if p.age_years is not None:
            return p.age_years
        return p.age_months / 12 if p.age_months is not None else None


# Controlled vocabularies the rules understand. The LLM is told to use these names.
DANGER_SIGNS = [
    "convulsions", "unconscious", "lethargic", "unable_to_drink", "vomits_everything",
    "chest_indrawing", "chest_pain", "stroke_signs", "severe_breathlessness", "bleeding",
]
SYMPTOMS = [
    "fever", "cough", "fast_breathing", "diarrhoea", "vomiting", "headache", "dizziness",
    "body_ache", "sore_throat", "runny_nose", "abdominal_pain", "burning_urination",
    "bloody_stool", "ear_discharge", "rash", "weakness", "confusion", "vision_change",
    "not_improving",
]
