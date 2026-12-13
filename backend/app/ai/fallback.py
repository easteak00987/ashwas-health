"""Rule-based extractor used when no LLM key is set (and as a safety cross-check when one is).

Regex + keyword dictionary + fuzzy brand matching. Handles Banglish and Bangla script.
shortcut: keyword lists cover the demo vocabulary only; grow them from real village-doctor messages.
"""
import re
import unicodedata

from app.ai.schema import Extraction, Patient, PlannedDrug, Symptom, Vitals
from app.drugs import db

BN_DIGITS = str.maketrans("০১২৩৪৫৬৭৮৯", "0123456789")

# Bangla script -> Banglish tokens the rest of the parser understands.
BN_WORDS = {
    "বছর": " bochor ", "মাস": " mash ", "দিন": " din ", "কেজি": " kg ", "মিলি": " ml ", "বার": " bar ",
    "ছেলে": " chele ", "মেয়ে": " meye ", "মহিলা": " mohila ", "পুরুষ": " purush ",
    "জ্বর": " jor ", "কাশি": " kashi ", "শ্বাস": " nishshash ", "নিঃশ্বাস": " nishshash ", "বমি": " bomi ",
    "পাতলা পায়খানা": " patla paykhana ", "মাথা ব্যথা": " matha betha ", "মাথা ঘোরা": " matha ghora ",
    "বুকে ব্যথা": " buke betha ", "খিঁচুনি": " khichuni ", "খিচুনি": " khichuni ", "অজ্ঞান": " behush ",
    "খেতে পারছে না": " khete parche na ", "শ্বাসকষ্ট": " shash kosto ", "নিস্তেজ": " nisteja ",
    "গর্ভবতী": " pregnant ", "রক্তপাত": " roktopat ", "কমছে না": " komche na ", "নাই": " nai ", "না": " na ",
    "দিবো": " dibo ", "দিব": " dibo ", "দেব": " dibo ", "সিরাপ": " syp ", "ট্যাবলেট": " tab ", "এবং": " + ",
    "নাপা": " napa ", "এইস": " ace ", "জিম্যাক্স": " zimax ", "মক্সাসিল": " moxacil ", "সেকলো": " seclo ",
    "ক্যামলোডিন": " camlodin ", "কমেট": " comet ", "অ্যামলোডিপিন": " amlodipine ", "প্যারাসিটামল": " paracetamol ",
}

SEX = {"M": ["chele", "cheley", "purush", "lok", "baba", "boy", "male", "dada", "nana"],
       "F": ["meye", "mohila", "mahila", "nari", "girl", "female", "ma", "dadi", "nani", "bou"]}

SYMPTOMS = {
    "fever": ["jor", "jwor", "jwar", "fever"],
    "cough": ["kashi", "khashi", "kashe", "cough"],
    "fast_breathing": ["ghono ghono shash", "fast breathing", "druto shash"],
    "diarrhoea": ["patla paykhana", "patla paikhana", "dayria", "diarrhoea", "diarrhea", "loose motion"],
    "vomiting": ["bomi", "vomit"],
    "headache": ["matha betha", "matha batha", "headache"],
    "dizziness": ["matha ghora", "matha ghurano", "matha ghure", "dizzy", "dizziness"],
    "body_ache": ["gaye betha", "gaa betha", "body pain", "body ache"],
    "sore_throat": ["gola betha", "sore throat"],
    "runny_nose": ["sordi", "cold", "nak diye pani", "hachi"],
    "abdominal_pain": ["pet betha", "pet batha", "abdominal pain", "stomach pain"],
    "burning_urination": ["proshab e jala", "proshabe jala", "burning urine"],
    "bloody_stool": ["rokto paykhana", "paykhanay rokto", "blood in stool", "amasha"],
    "ear_discharge": ["kaan diye puj", "ear discharge"],
    "rash": ["rash", "fuskuri"],
    "weakness": ["durbol", "weakness", "weak"],
    "confusion": ["confused", "confusion", "elomelo"],
    "vision_change": ["chokhe jhapsa", "jhapsa dekhe", "blurred vision"],
    "not_improving": ["komche na", "kome nai", "bhalo hocche na", "valo hoy nai", "not improving"],
}

DANGER = {
    "convulsions": ["khichuni", "khichuny", "convulsion", "fits", "khichuni hocche"],
    "unable_to_drink": ["khete parche na", "khete pare na", "kichu khay na", "khay na", "pan korte parche na",
                        "dudh khete parche na", "buker dudh khay na", "cannot drink", "can't drink", "unable to drink"],
    "vomits_everything": ["sob bomi", "shob bomi", "ja khay bomi", "sob kichu bomi", "vomits everything"],
    "lethargic": ["nisteja", "nisteje", "nijhum", "lethargic", "ghum ghum", "jagano jacche na", "jagte parche na"],
    "unconscious": ["behush", "gyan nai", "hush nai", "unconscious", "oggan", "ogyan", "oggyan", "gyan haria", "gyan hariye"],
    "chest_indrawing": ["buk debe jay", "buk dabe", "buk vitore dhuke", "buk bhitore dhuke", "pajor dhuke", "chest indrawing"],
    "chest_pain": ["buke betha", "buk betha", "buke batha", "buke tibro betha", "buke onek betha", "buk chepe dhore",
                   "buke chap", "chest pain"],
    "stroke_signs": ["mukh bakiye", "mukh beka", "hat abosh", "kotha jorie", "kotha jorano", "stroke"],
    "severe_breathlessness": ["shash nite kosto", "shash kosto", "shwas kosto", "breathless", "breathlessness"],
    "bleeding": ["roktopat", "rokto jacche", "rokto jay", "bleeding"],
}

PREGNANT = ["pregnant", "gorbhoboti", "gorvoboti", "pet e baccha", "pregnancy"]
PLAN_MARKERS = r"\b(?:dibo|debo|dichhi|dichi|dite chai|plan|rx|treatment)\b"
NEGATION = r"\s+(?:nai|nei|na|no)\b"
STOPWORDS = {"syp", "syrup", "sirap", "tab", "tablet", "cap", "capsule", "bar", "din", "ml", "mg", "dibo", "debo",
             "and", "ar", "o", "er", "ta", "ti", "ekta", "duita", "khabe", "khabar", "por", "age", "rate", "rat",
             "sokal", "dupur", "ghonta", "times", "daily", "day", "days", "half", "adha", "with", "plus"}


def normalize(text: str) -> str:
    t = unicodedata.normalize("NFC", text).translate(BN_DIGITS)  # NFC: precomposed য় ড় ঢ় become the dictionary's form
    for bn, en in sorted(BN_WORDS.items(), key=lambda kv: -len(kv[0])):
        t = t.replace(bn, en)
    t = t.lower().replace("°", " ")
    t = re.sub(r"[,;।]", " , ", t)
    return re.sub(r"\s+", " ", t).strip()


def has(text: str, phrase: str) -> bool:
    return re.search(rf"(?<![a-z]){re.escape(phrase)}(?![a-z])", text) is not None


def found(text: str, phrase: str, allow_negation: bool) -> bool:
    if not has(text, phrase):
        return False
    if allow_negation:
        return True
    # "kashi nai" / "no cough" means the symptom is absent.
    negated = re.search(rf"(?<![a-z]){re.escape(phrase)}{NEGATION}", text) or re.search(rf"\bno {re.escape(phrase)}\b", text)
    return not negated


def num(s: str) -> float:
    return float(s)


def extract(text: str) -> Extraction:
    t = normalize(text)
    bangla = bool(re.search(r"[ঀ-৿]", text))
    plan_split = re.split(PLAN_MARKERS, t, maxsplit=1)
    case_part, plan_part = (plan_split[0], plan_split[1]) if len(plan_split) == 2 else (t, None)

    # ---- patient
    p = Patient()
    for sex, words in SEX.items():
        if any(has(t, w) for w in words):
            p.sex = sex
            break
    pregnant = any(has(t, w) for w in PREGNANT)
    if m := re.search(r"(\d+(?:\.\d+)?)\s*(?:bochor|bocor|bachar|bosor|years?|yrs?|y)\b", case_part):
        p.age_years = num(m.group(1))
    elif not pregnant and (m := re.search(r"(\d+(?:\.\d+)?)\s*(?:mash|mas|months?|mo)\b", case_part)):
        p.age_months = num(m.group(1))
    elif m := re.search(r"\b(?:" + "|".join(SEX["M"] + SEX["F"]) + r")\s+(\d{1,3})\b(?!\s*(?:kg|ml|mg|din|/))", case_part):
        p.age_years = num(m.group(1))
    elif m := re.search(r"\b(?:age|boyosh|bayosh|boyos)\s*(\d{1,3})", case_part):
        p.age_years = num(m.group(1))
    if m := re.search(r"(\d+(?:\.\d+)?)\s*(?:kg|kgs|keji|kilo)\b", t):
        p.weight_kg = num(m.group(1))
    if pregnant:
        p.pregnant = True
        p.sex = "F"

    # ---- vitals
    v = Vitals()
    if m := re.search(r"(?:bp\s*)?\b(\d{2,3})\s*/\s*(\d{2,3})\b", case_part):
        s, d = num(m.group(1)), num(m.group(2))
        if s > d:
            v.bp_sys, v.bp_dia = s, d
    if m := re.search(r"(?:nishshash|nisshash|nishash|shash|breath\w*|rr|resp\w*)\D{0,12}?(\d{2})\b", case_part) \
            or re.search(r"\b(\d{2})\s*/\s*min", case_part):
        v.resp_rate = num(m.group(1))
    if m := re.search(r"(?:spo2|oxygen|o2)\D{0,5}(\d{2,3})", case_part):
        v.spo2 = num(m.group(1))
    if m := re.search(r"(?:sugar|glucose|rbs)\D{0,5}(\d+(?:\.\d+)?)", case_part):
        v.glucose_mmol = num(m.group(1))
    no_bp = re.sub(r"\d{2,3}\s*/\s*\d{2,3}", " ", case_part)
    for m in re.finditer(r"\b(9[5-9]|10[0-7])(?:\.\d)?\b(?!\s*(?:kg|ml|mg|/|bochor|din))", no_bp):
        v.temp_f = num(m.group(0))
        break

    # ---- symptoms and danger signs
    danger = [d for d, words in DANGER.items() if any(found(case_part, w, True) for w in words)]
    used = " ".join(w for d in danger for w in DANGER[d] if has(case_part, w))
    symptoms = []
    for name, words in SYMPTOMS.items():
        hits = [w for w in words if found(case_part, w, False) and not has(used, w)]
        if hits:
            dur = re.search(rf"{re.escape(hits[0])}\s+(\d+)\s*(?:din|days?)", case_part)
            symptoms.append(Symptom(name=name, duration_days=num(dur.group(1)) if dur else None))
    age = p.age_years if p.age_years is not None else (p.age_months / 12 if p.age_months is not None else None)
    if age is not None and age < 12 and "severe_breathlessness" in danger:
        # In a child "shash kosto" is a breathing complaint to count, not an adult emergency sign.
        danger.remove("severe_breathlessness")
        symptoms.append(Symptom(name="fast_breathing"))

    # ---- planned drugs
    drugs = parse_drugs(plan_part if plan_part is not None else t, strict=plan_part is not None)

    x = Extraction(patient=p, symptoms=symptoms, vitals=v, danger_signs_reported=danger, planned_drugs=drugs,
                   language="bangla" if bangla and not re.search(r"[a-z]{3}", text.lower()) else "mixed" if bangla else "banglish")
    recognised = bool(symptoms or danger or drugs)
    x.confidence = 0.85 if (age is not None and recognised) else 0.75 if recognised else 0.4
    from app.rules.engine import required_missing  # local import: engine imports schema, not this module
    x.missing_fields = required_missing(x)
    return x


def parse_drugs(text: str, strict: bool) -> list[PlannedDrug]:
    """Split the plan into chunks ("napa syp 7ml 3 bar + zimax") and match each to the drug database."""
    out = []
    for chunk in re.split(r"\s*(?:\+|,|&|\band\b|\bar\b|\bebong\b|\bsathe\b)\s*", text):
        words = re.findall(r"[a-z][a-z\-]*", chunk)
        hit, raw = None, None
        for i, w in enumerate(words):
            pair = [f"{w} {words[i + 1]}"] if i + 1 < len(words) and words[i + 1] not in STOPWORDS else []
            for cand in pair + [w]:
                if cand in STOPWORDS or len(cand) < 3:
                    continue
                if h := db.match(cand):
                    hit, raw = h, cand
                    break
            if hit:
                break
        if not hit:
            unknown = [w for w in words if w not in STOPWORDS and len(w) >= 4]
            if strict and unknown and re.search(r"\d|syp|tab|cap|syrup", chunk + " " + unknown[0]):
                out.append(PlannedDrug(raw=unknown[0]))
            continue
        brand = raw.title() if raw != hit[1] else None
        form = "syrup" if re.search(r"\b(?:syp|syrup|sirap|susp|suspension|drop)\b", chunk) else \
            "capsule" if re.search(r"\bcap", chunk) else "tablet" if re.search(r"\btab", chunk) else None
        mg = None
        if m := re.search(r"(\d+(?:\.\d+)?)\s*mg\b", chunk):
            mg = float(m.group(1))
        elif (m := re.search(rf"{re.escape(raw)}\s+(\d+(?:\.\d+)?)\b(?!\s*(?:ml|bar|din|x|times))", chunk)):
            strength = float(m.group(1))  # "napa 500" = one 500 mg tablet
            if any(d.mg_per_unit == strength for d in db.all_drugs() if d.generic == hit[1] and not d.liquid):
                mg, form = strength, form or "tablet"
        days = re.search(r"(\d+)\s*(?:din|days?)", chunk)
        dose_bits = re.sub(rf"\b{re.escape(raw)}\b", "", chunk).strip()
        out.append(PlannedDrug(raw=chunk.strip(), brand=brand, generic=hit[1], form=form,
                               dose_text=dose_bits or None, mg_per_dose=mg,
                               days=float(days.group(1)) if days else None))
    return out
