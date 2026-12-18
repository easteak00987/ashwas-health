"""Kemon Achen: medicine reminders and check-ins for a patient, with alerts to family and village doctor.

The prescription comes only from a final plan (GREEN, or AMBER approved by a doctor) and what the village
doctor confirms was dispensed. Rules decide every alert; the AI only reads free-text replies and writes
the weekly family summary.
"""
import hashlib
import hmac
import re
import secrets
from datetime import datetime, time, timedelta

from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app import audit, clock, config
from app.applink.subscriptions import enroll, usable
from app.ai import writer
from app.kemon_achen import followup
from app.kemon_achen import messages as M
from app.applink.client import client
from app.db.models import (ReviewAction, Alert, Case, Checkin, Consent, FamilyContact, Patient, Prescription, PrescriptionItem,
                           Schedule, UssdSession, Vital, VillageDoctor)
from app.referral.directory import label as facility_label, nearest
from app.rules import engine
from app.rules.engine import PlanItem

PHONE = r"01[3-9][0-9]{8}"
DOSE_TIMES = {1: [9], 2: [9, 21], 3: [8, 14, 21], 4: [8, 12, 16, 21]}
MISSED_AFTER = timedelta(hours=6)
# NOT YET CLINICALLY VERIFIED: the questions and which answers count as danger must be checked by a doctor before real use.
# Each menu: (question, [(words shown, category)]). Categories in DANGER send the RED referral at once.
MENUS = {
    "unwell": ("Ki kharap lagche?", [("matha ghora", "dizziness"), ("buke betha", "chest_pain"), ("jor", "fever"),
                                     ("shash kosto", "breathless"), ("onno", "other")]),
    "bp": ("Aj kemon achen?", [("bhalo", "fine"), ("matha betha/ghora", "dizziness"), ("buke betha", "chest_pain"),
                               ("shash kosto", "breathless"), ("hat-pa obosh/kotha jorano", "stroke_sign")]),
    "sugar": ("Aj kemon achen?", [("bhalo", "fine"), ("khub pipasa/proshrab", "thirst"), ("ghame/kapuni", "shaky"),
                                  ("oggan bhab", "confused")]),
    "fever": ("Aj kemon achen?", [("jor komeche", "fine"), ("jor ache", "fever"), ("shash kosto", "breathless"),
                                  ("khete/pan korte parche na", "cant_drink"), ("khichuni", "convulsion")]),
}
DANGER = {"chest_pain", "breathless", "stroke_sign", "confused", "cant_drink", "convulsion"}
SYMPTOM_WORDS = {"dizziness": "matha ghora", "chest_pain": "buke betha", "fever": "jor", "breathless": "shash kosto",
                 "unwell": "kharap lagche", "other": "onno somossa", "stroke_sign": "hat-pa obosh/kotha jorano",
                 "thirst": "khub pipasa/proshrab", "shaky": "ghame/kapuni", "confused": "oggan bhab",
                 "cant_drink": "khete/pan korte parche na", "convulsion": "khichuni"}
# Which daily question a medicine leads to; the first condition found in this order wins.
CONDITION_DRUGS = {"bp": {"amlodipine", "losartan", "atenolol", "bisoprolol", "hydrochlorothiazide", "enalapril"},
                   "sugar": {"metformin", "gliclazide", "glimepiride", "insulin"},
                   "fever": {"paracetamol", "amoxicillin", "azithromycin", "cefixime", "ciprofloxacin", "metronidazole"}}
READING_PATTERNS = [  # (kind, pattern); a reading sent by SMS is checked by the vitals rules
    ("bp", r"(?:bp\s*)?(\d{2,3})\s*/\s*(\d{2,3})"),
    ("sugar", r"(?:sugar|suger|glucose|sug)\s*(\d{1,2}(?:\.\d)?)"),
    ("spo2", r"(?:oxy|oxygen|spo2|o2)\s*(\d{2,3})%?"),
    ("temp", r"(?:jor|temp|tap)\s*(\d{2,3}(?:\.\d)?)\s*f?"),
]


# ---------- enrolment (village doctor + patient OTP) ----------

def start_enrolment(s: Session, vd: VillageDoctor, text: str, case: Case | None = None) -> bool | None:
    """KA <patient no> <family no> [patient name]. By SMS it is for the latest final case; the web app names the case."""
    api = client(s)
    m = re.match(rf"KA\s+({PHONE})\s+({PHONE})\s*(.*)$", M.ascii_digits(text.strip()), re.I)
    if not m:
        api.send_sms(vd.phone, "Kemon Achen: pathan KA <rogir number> <poribar number> <rogir nam>")
        return
    patient_phone, family_phone, name = m.group(1), m.group(2), m.group(3).strip().title()
    case = case or s.scalar(select(Case).where(Case.village_doctor_id == vd.id, Case.status.in_(["green", "approved"]))
                            .order_by(Case.id.desc()))
    if not case or not case.plan:
        api.send_sms(vd.phone, "Kemon Achen: kono final plan nei. Age case pathan, plan final hole KA pathan.")
        return
    if s.scalar(select(ReviewAction.id).where(ReviewAction.case_id == case.id, ReviewAction.action == "edit")):
        # The doctor rewrote the reply, so the stored rule plan may not match what was prescribed.
        # Reminders must never follow a plan the doctor changed; refuse instead of guessing.
        api.send_sms(vd.phone, "Kemon Achen: doctor plan bodlechen, tai ei case e reminder chalu kora jabe na. "
                               "Doctor er plan onujayi notun case pathan.")
        audit.log(s, "system", "Kemon Achen refused: doctor edited the plan", {}, case.id, actor=vd.name)
        return

    otp_ref = api.request_otp(patient_phone)
    if not otp_ref and config.APPLINK_MODE == "live" and usable(api.subscription_status(patient_phone)):
        # Applink's OTP registers new numbers. This one is registered already, so ask for consent with our own code.
        code = f"{secrets.randbelow(10**6):06d}"
        if api.send_sms(patient_phone, f"Ashwas: Kemon Achen e oshudher reminder chalu korte raji hole ei code reply korun: {code}"):
            otp_ref = _own_ref(code)
    if not otp_ref:
        api.send_sms(vd.phone, "Ashwas: patient OTP request failed. Enrolment has not started.", case_id=case.id)
        return False
    p = s.scalar(select(Patient).where(Patient.phone == patient_phone))
    if not p:
        p = Patient(phone=patient_phone)
        s.add(p)
    x = case.extraction or {}
    pt = x.get("patient") or {}
    p.name = name or p.name or "Rogi"
    p.age_years, p.sex, p.village_doctor_id = pt.get("age_years"), pt.get("sex"), vd.id
    s.flush()
    case.patient_id = p.id
    if not s.scalar(select(FamilyContact).where(FamilyContact.patient_id == p.id, FamilyContact.phone == family_phone)):
        s.add(FamilyContact(patient_id=p.id, phone=family_phone))

    rx = Prescription(patient_id=p.id, case_id=case.id)
    s.add(rx)
    s.flush()
    for i in [PlanItem(**d) for d in case.plan]:
        s.add(PrescriptionItem(prescription_id=rx.id, generic=i.generic, brand=i.brand, dose_text=dose_text(i),
                               times_per_day=i.times_per_day or 1, days=i.days or 1))
    s.add(Consent(patient_id=p.id, otp_ref=otp_ref))
    audit.log(s, "system", f"Kemon Achen enrolment started for {p.name} ({patient_phone})",
              {"family": family_phone, "prescription": rx.id}, case.id, actor=vd.name)
    api.send_sms(vd.phone, f"Kemon Achen: {p.name} er phone e OTP gese. Rogi code reply korle chalu hobe. "
                           f"Oshudh dewar por pathan: DISP OK", case_id=case.id)


def _own_ref(code: str) -> str:
    """Consent.otp_ref for a consent code we sent ourselves: its hash, cut to fit the 64-character column."""
    return "own:" + hashlib.sha256(code.strip().encode()).hexdigest()[:60]


def confirm_dispense(s: Session, vd: VillageDoctor, text: str, rx: Prescription | None = None) -> None:
    """DISP OK, or DISP <names> to keep only the medicines actually given.
    By SMS it is the latest waiting prescription; the web app names it."""
    api = client(s)
    rx = rx or s.scalar(select(Prescription).join(Patient).where(Patient.village_doctor_id == vd.id,
                                                                 Prescription.status == "pending_dispense")
                        .order_by(Prescription.id.desc()))
    if not rx:
        api.send_sms(vd.phone, "Kemon Achen: dispense korar moto kono prescription nei. Age KA pathan.")
        return
    items = items_of(s, rx)
    words = text.split()[1:]
    if words and words[0].upper() != "OK":
        given = {w.lower().strip(",") for w in words}
        for it in items:
            if not ({it.generic.lower(), (it.brand or "").lower()} & given):
                s.delete(it)
        items = [it for it in items if {it.generic.lower(), (it.brand or "").lower()} & given]
        if not items:
            api.send_sms(vd.phone, "Kemon Achen: kono oshudh mileni. Pathan DISP OK ba DISP <oshudher nam>.", case_id=rx.case_id)
            return
    rx.status = "active"
    audit.log(s, "system", f"dispense confirmed: {', '.join(it.brand or it.generic for it in items)}",
              {"prescription": rx.id}, rx.case_id, actor=vd.name)
    api.send_sms(vd.phone, "Kemon Achen: prescription record holo: " + "; ".join(item_label(it) for it in items), case_id=rx.case_id)
    maybe_start(s, s.get(Patient, rx.patient_id))


def verify_consent(s: Session, p: Patient, code: str) -> None:
    api = client(s)
    consent = s.scalar(select(Consent).where(Consent.patient_id == p.id, Consent.status == "pending")
                       .order_by(Consent.id.desc()))
    own = consent.otp_ref.startswith("own:")
    if not (hmac.compare_digest(consent.otp_ref, _own_ref(code)) if own else api.verify_otp(consent.otp_ref, code)):
        api.send_sms(p.phone, M.say(s, p.phone, "consent_bad"))
        return
    consent.status, p.enrolled = "granted", True
    audit.log(s, "consent", f"{p.name} gave consent by OTP", {"consent": consent.id})
    api.send_sms(p.phone, M.say(s, p.phone, "consent_ok", name=p.name))
    for f in family(s, p):
        enroll(s, f.phone, "kemon_achen")
        api.send_sms(f.phone, M.say(s, f.phone, "family_welcome", name=p.name))
    maybe_start(s, p)


def maybe_start(s: Session, p: Patient) -> None:
    """Reminders start once the patient consented and the village doctor confirmed what was dispensed."""
    rx = active_prescription(s, p)
    if not (p.enrolled and rx) or s.scalar(select(Schedule.id).join(PrescriptionItem)
                                           .where(PrescriptionItem.prescription_id == rx.id)):
        return
    now = clock.now()
    for it in items_of(s, rx):
        hours = DOSE_TIMES.get(int(it.times_per_day), DOSE_TIMES[1])
        due = [datetime.combine(now.date() + timedelta(days=d), time(h)) for d in range(int(it.days) + 1) for h in hours]
        for at in [t for t in due if t > now][: int(it.days * len(hours))]:
            s.add(Schedule(patient_id=p.id, item_id=it.id, due_at=at))
    audit.log(s, "system", f"reminders scheduled for {p.name}", {"prescription": rx.id})


# ---------- reminders and missed doses ----------

def claim(s: Session, sc: Schedule, now: datetime) -> bool:
    """Marks a pending dose as sent, atomically. True for exactly one caller, however many ticks race."""
    done = s.execute(update(Schedule).where(Schedule.id == sc.id, Schedule.status == "pending")
                     .values(status="sent", sent_at=now).execution_options(synchronize_session=False)).rowcount == 1
    if done:
        s.refresh(sc)
    return done


def tick(s: Session) -> None:
    """Send due reminders, mark missed doses, raise alerts, send Friday summaries. Called every minute and on sandbox time jumps."""
    now = clock.now()
    api = client(s)
    followup.tick(s, now)
    from app.review.service import remind_overdue  # review imports the conversation package, which imports this module

    remind_overdue(s)
    due = s.scalars(select(Schedule).where(Schedule.status == "pending", Schedule.due_at <= now)
                    .order_by(Schedule.due_at)).all()
    latest = {}
    for sc in due:
        latest[(sc.patient_id, sc.item_id)] = sc
    for sc in due:
        if latest[(sc.patient_id, sc.item_id)] is not sc:
            sc.status = "skipped"  # the sandbox clock jumped past it: remind only the most recent dose
            continue
        if not claim(s, sc, now):
            continue  # another tick already sent this dose
        p, it = s.get(Patient, sc.patient_id), s.get(PrescriptionItem, sc.item_id)
        if not api.send_sms(p.phone, M.say(s, p.phone, "reminder", dose=item_label(it, dose_only=True)), flash=True):
            sc.status, sc.sent_at = "failed", None
            s.add(Alert(patient_id=p.id, level="AMBER", to_phone="dashboard",
                        text="Reminder SMS unconfirmed. Check delivery before contacting the patient."))

    quiet = not 8 <= now.hour < 22  # a missed night dose is marked (and the family told) at 8 am, not at 3 am
    for sc in [] if quiet else s.scalars(select(Schedule).where(Schedule.status == "sent", Schedule.sent_at <= now - MISSED_AFTER)).all():
        sc.status = "missed"
        s.flush()
        check_missed(s, s.get(Patient, sc.patient_id), now)

    if now.weekday() == 4 and now.hour >= 18:  # Friday evening
        for p in s.scalars(select(Patient).where(Patient.enrolled)).all():
            last = latest_summary(s, p)
            if not last or last.created_at < now - timedelta(days=6):
                send_weekly(s, p)
    s.commit()


def check_missed(s: Session, p: Patient, now: datetime) -> None:
    resolved = select(Schedule).where(Schedule.patient_id == p.id, Schedule.status.in_(["taken", "missed"]))
    recent = s.scalars(resolved.order_by(Schedule.due_at.desc()).limit(2)).all()
    vd = s.get(VillageDoctor, p.village_doctor_id) if p.village_doctor_id else None
    if len(recent) == 2 and all(r.status == "missed" for r in recent):
        older = s.scalars(resolved.order_by(Schedule.due_at.desc()).offset(2).limit(1)).first()
        if not older or older.status != "missed":  # alert once, when the streak reaches two
            alert(s, p, "AMBER", f"Kemon Achen: {p.name} porpor 2 bar oshudher SMS er uttor denni. Ekbar phone korun.",
                  family_only=True, local=("family_missed", {"name": p.name}))
    last_reply = s.scalar(select(Checkin.created_at).where(Checkin.patient_id == p.id).order_by(Checkin.id.desc()))
    since = last_reply or first_reminder(s, p) or now
    if vd and now - since >= timedelta(days=2):
        already = any("2 din" in body for body in s.scalars(select(Alert.text).where(
            Alert.patient_id == p.id, Alert.to_phone == vd.phone, Alert.created_at >= since)))
        if not already:
            alert(s, p, "AMBER", f"Kemon Achen: {p.name} ({p.phone}) 2 din dhore kono uttor denni. Khoj nin.", vd_only=True)


# ---------- replies from patient and family ----------

STOP_WORDS = {"STOP", "BONDHO", "BANDHO", "বন্ধ"}
DELETE_WORDS = {"MUCHUN", "DELETE", "মুছুন"}


def stop(s: Session, p: Patient, by: str) -> None:
    """Patient or their family contact sent STOP: no more reminders, alerts or summaries for this patient."""
    p.enrolled = False
    s.execute(update(Schedule).where(Schedule.patient_id == p.id, Schedule.status == "pending").values(status="skipped"))
    audit.log(s, "system", f"Kemon Achen stopped by {by}", {"patient_id": p.id})


def handle_patient_or_family_sms(s: Session, phone: str, text: str) -> bool:
    p = s.scalar(select(Patient).where(Patient.phone == phone))
    cmd = M.ascii_digits(text.strip()).upper()  # Bengali digits work like English ones: "৩" is "3"
    if cmd in STOP_WORDS:
        stopped = [p] if p else [s.get(Patient, f.patient_id) for f in
                                  s.scalars(select(FamilyContact).where(FamilyContact.phone == phone))]
        stopped = [x for x in stopped if x and x.enrolled]
        for x in stopped:
            stop(s, x, "patient" if x is p else "family")
        if stopped:
            client(s).send_sms(phone, M.say(s, phone, "stopped" if p else "stopped_family"))
            return True
    if p and cmd in DELETE_WORDS:  # only the patient can delete the patient's own record
        from app.privacy import delete_patient

        delete_patient(s, p, by="patient (SMS)")
        client(s).send_sms(phone, M.text(M.lang_of(s, phone), "deleted"))
        return True
    if p:
        audit.log(s, "sms_in", f"from patient {p.name}: {text}", actor=p.name)
        pending = s.scalar(select(Consent.id).where(Consent.patient_id == p.id, Consent.status == "pending"))
        if pending and re.fullmatch(r"\d{4,8}", cmd):  # mock OTPs are 4 digits, Applink's 6
            verify_consent(s, p, cmd)
        elif cmd in M.LANG_WORDS:
            M.set_lang(s, phone, M.LANG_WORDS[cmd])
            client(s).send_sms(p.phone, M.say(s, phone, "lang_set"))
        elif p.enrolled and cmd in {"MENU", "HELP", "মেনু", "সাহায্য"}:
            client(s).send_sms(p.phone, M.say(s, phone, "help"))
        elif p.enrolled and cmd in {"OSHUDH", "OUSHUDH", "OSUDH", "ওষুধ"}:
            client(s).send_sms(p.phone, my_medicines(s, p))
        elif p.enrolled:
            reply = answer(s, p, text, f"sms-{phone}")
            client(s).send_sms(p.phone, reply)
        else:
            return False
        return True
    fam = s.scalars(select(FamilyContact).where(FamilyContact.phone == phone)).all()
    if fam:
        audit.log(s, "sms_in", f"from family {phone}: {text}")
        if cmd in M.LANG_WORDS:
            M.set_lang(s, phone, M.LANG_WORDS[cmd])
            client(s).send_sms(phone, M.say(s, phone, "lang_set"))
        elif cmd.startswith("SUM") or cmd == "সারাংশ":
            for f in fam:
                send_weekly(s, s.get(Patient, f.patient_id))
        else:
            client(s).send_sms(phone, M.say(s, phone, "family_hint"))
        return True
    return False


def menu_text(name: str, lang: str = "banglish") -> str:
    if lang in M.MENU_WORDS:
        question, words = M.MENU_WORDS[lang][name]
        num = (lambda i: str(i).translate(M.BN_NUM)) if lang == "bn" else str
        return question + " " + " ".join(f"{num(i)} {w}" for i, w in enumerate(words, 1))
    question, options = MENUS[name]
    return question + " " + " ".join(f"{i} {words}" for i, (words, _) in enumerate(options, 1))


def condition_of(s: Session, p: Patient) -> str | None:
    rx = active_prescription(s, p)
    generics = {it.generic.lower() for it in items_of(s, rx)} if rx else set()
    return next((c for c, drugs in CONDITION_DRUGS.items() if generics & drugs), None)


def ask(s: Session, p: Patient, state_key: str, menu: str, lang: str | None = None) -> str:
    s.merge(UssdSession(id=state_key, phone=p.phone, state="symptom_menu",
                        data={"menu": menu, "day": clock.now().date().isoformat()}))
    return menu_text(menu, lang or M.lang_of(s, p.phone))


def answer(s: Session, p: Patient, text: str, state_key: str, dose: Schedule | None = None, lang: str | None = None) -> str:
    """One check-in answer (SMS, USSD or web). Returns the text to show the patient.
    `dose`: the reminder the web "Mark taken" button names; SMS and USSD answer the latest reminder.
    `lang`: the web page's language; SMS and USSD use the number's saved language."""
    raw = text.strip()
    t = M.ascii_digits(raw)  # "৩" counts as "3"; the AI still reads the words exactly as sent
    lang = lang or M.lang_of(s, p.phone)
    state = s.get(UssdSession, state_key)
    if state and state.state == "symptom_menu" and state.data.get("day") != clock.now().date().isoformat():
        s.delete(state)  # yesterday's question is not an answer to today's "2"
        state = None
    # A reading sent by SMS ("165/100", "BP 150/95", "sugar 7.5", "oxy 92") is recorded and checked as a reading,
    # not read as an unclear check-in (which used to alert the family with "onno somossa").
    if not state:
        for kind, pattern in READING_PATTERNS:
            if m := re.fullmatch(pattern, t, re.I):
                return record_vital(s, p, kind, *(float(g) for g in m.groups()), lang=lang)
    if state:
        s.delete(state)
        options = MENUS[state.data.get("menu", "unwell")][1]
        category = (options[int(t) - 1][1] if t.isdigit() and 1 <= int(t) <= len(options)
                    else writer.interpret_checkin(raw)[0])
    elif t in {"1", "2", "3"}:
        category = {"1": "fine", "2": "unwell", "3": "taken"}[t]
    else:
        category, source = writer.interpret_checkin(raw)
        audit.log(s, "llm", f"check-in read as {category} via {source}", {"source": source})

    if dose is not None and dose.status == "taken":
        return M.text(lang, "already_taken")  # SMS "3" or another tab already confirmed it: no second check-in
    sc = dose or s.scalar(select(Schedule).where(Schedule.patient_id == p.id, Schedule.status.in_(["sent", "missed"]))
                         .order_by(Schedule.due_at.desc()))
    today = datetime.combine(clock.now().date(), time())
    first_today = category == "taken" and not s.scalar(select(Checkin.id).where(
        Checkin.patient_id == p.id, Checkin.category == "taken", Checkin.created_at >= today))
    s.add(Checkin(patient_id=p.id, schedule_id=sc.id if sc else None, answer=raw[:160], category=category))

    if category == "taken":
        if sc:
            sc.status = "taken"
        condition = first_today and condition_of(s, p)  # one question a day, about this patient's illness
        return M.text(lang, "taken") + (f" {ask(s, p, state_key, condition, lang)}" if condition else "")
    if category == "fine":
        return M.text(lang, "fine")
    if category == "unwell":
        return ask(s, p, state_key, "unwell", lang)
    if category in DANGER:
        facility = nearest(*vd_place(s, p))
        alert(s, p, "RED", f"Ashwas RED: {p.name} jananen {SYMPTOM_WORDS[category]}. Ekhoni hospital e nin: "
                           f"{facility_label(facility)}. Ambulance 999.",
              local=("family_red", {"name": p.name, "what": category, "facility": facility_label(facility)}))
        return M.text(lang, "danger", facility=facility_label(facility))
    alert(s, p, "AMBER", f"Kemon Achen: {p.name} jananen {SYMPTOM_WORDS.get(category, 'kharap lagche')}. "
                         f"Gramer daktar khoj niben.", local=("family_unwell", {"name": p.name, "what": category}))
    return M.text(lang, "unwell_told")


def alert(s: Session, p: Patient, level: str, text: str, family_only: bool = False, vd_only: bool = False,
          local: tuple[str, dict] | None = None) -> None:
    """`text` goes to the village doctor and the dashboard as before; `local` (template, values) gives the family
    the same alert in their own language. A "what" value is a symptom category, worded per language."""
    api = client(s)
    vd = s.get(VillageDoctor, p.village_doctor_id) if p.village_doctor_id else None
    fam = [] if vd_only else [f.phone for f in family(s, p)]
    phones = fam + ([vd.phone] if vd and not family_only else [])
    for ph in phones:
        body = text
        if local and ph in fam:
            lang = M.lang_of(s, ph)
            kw = dict(local[1])
            if "what" in kw:
                kw["what"] = M.SYMPTOM_WORDS.get(lang, SYMPTOM_WORDS).get(kw["what"], SYMPTOM_WORDS.get(kw["what"], kw["what"]))
            body = M.text(lang, local[0], **kw)
        if api.send_sms(ph, body):
            s.add(Alert(patient_id=p.id, level=level, to_phone=ph, text=body))
        else:
            s.add(Alert(patient_id=p.id, level=level, to_phone="dashboard",
                        text="Alert SMS unconfirmed. Contact the recipient directly."))

    if level == "RED":
        s.add(Alert(patient_id=p.id, level="RED", to_phone="dashboard", text=text))
    audit.log(s, "alert", f"{level} for {p.name}: {text}", {"to": phones})


# ---------- USSD: readings, my medicines, check-in ----------

USSD_LANGS = {"1": "bn", "2": "banglish", "3": "en"}


def handle_ussd(s: Session, session_id: str, phone: str, text: str) -> None:
    """One USSD step. Replies go through Applink ussd_send (mt-cont keeps the menu open, mt-fin ends it).
    Menus follow the number's language; the carrier gets the ASCII Banglish version (USSD is ASCII only)."""
    api = client(s)
    p = s.scalar(select(Patient).where(Patient.phone == phone))
    sess = s.get(UssdSession, session_id)
    t = M.ascii_digits(text.strip())
    lang = M.lang_of(s, phone)
    say = lambda key, **kw: M.text(lang, key, **kw)  # noqa: E731
    audit.log(s, "ussd", f"from {phone}: {t}", {"session": session_id})
    if not p or not p.enrolled:
        api.ussd_send(session_id, phone, say("ussd_not_on"), "mt-fin")
        return
    if not sess:
        sess = UssdSession(id=session_id, phone=phone, state="root", data={})
        s.add(sess)
        api.ussd_send(session_id, phone, say("ussd_root"), "mt-cont")
        return

    def cont(state: str, msg: str):
        sess.state = state
        api.ussd_send(session_id, phone, msg, "mt-cont")

    def fin(msg: str):
        sess.state = "done"
        api.ussd_send(session_id, phone, msg, "mt-fin")

    def checkin(reply_text: str):
        reply = answer(s, p, reply_text, f"ussd-{phone}")
        if s.get(UssdSession, f"ussd-{phone}"):  # a follow-up question: ask it in the same session
            cont("symptom", re.sub(r" (?=[0-9০-৯] )", "\n", reply.replace("? ", "?\n")))
        else:
            fin(reply)

    st = sess.state
    if st == "root":
        if t == "1":
            fin(my_medicines(s, p).replace("; ", "\n").replace(": ", ":\n", 1))
        elif t == "2":
            checkin("3")
        elif t == "3":
            cont("checkin", say("ussd_checkin"))
        elif t == "4":
            cont("reading", say("ussd_reading"))
        elif t == "5":
            alert(s, p, "AMBER", f"Ashwas: {p.name} apnar sahajjo chacchen. Ekbar phone korun: {p.phone}", family_only=True,
                  local=("family_help", {"name": p.name, "phone": p.phone}))
            fin(say("help_sent"))
        elif t == "6":
            fin(say("ussd_hospital", facility=facility_label(nearest(*vd_place(s, p)))))
        elif t == "7":
            fin(say("ussd_subscription"))
        elif t == "8":
            cont("lang", say("ussd_lang"))
        elif t == "0":
            fin(say("ussd_bye"))
        else:
            cont("root", say("ussd_root"))
    elif st == "lang":
        if t in USSD_LANGS:
            M.set_lang(s, phone, USSD_LANGS[t])
            fin(M.say(s, phone, "lang_set"))
        else:
            cont("lang", say("ussd_lang"))
    elif st == "reading":
        if t == "1":
            cont("bp", say("ussd_bp"))
        elif t == "2":
            cont("sugar", say("ussd_sugar"))
        else:
            cont("reading", say("ussd_reading"))
    elif st == "bp":
        m = re.fullmatch(r"(\d{2,3})\s*[/*# ]\s*(\d{2,3})", t)
        fin(record_vital(s, p, "bp", float(m.group(1)), float(m.group(2)))) if m else cont("bp", say("ussd_bp_again"))
    elif st == "sugar":
        m = re.fullmatch(r"\d{1,2}(\.\d)?", t)
        fin(record_vital(s, p, "sugar", float(t))) if m else cont("sugar", say("ussd_sugar_again"))
    elif st == "checkin":
        checkin(t)
    elif st == "symptom":
        fin(answer(s, p, t, f"ussd-{phone}"))
    else:
        fin(say("ussd_bye"))


def my_medicines(s: Session, p: Patient) -> str:
    rx = active_prescription(s, p)
    if not rx:
        return M.say(s, p.phone, "no_meds")
    return M.say(s, p.phone, "meds", items="; ".join(item_label(it) for it in items_of(s, rx)))


def reading_label(kind: str, v1: float, v2: float | None = None) -> str:
    return {"bp": f"BP {engine.fmt(v1)}/{engine.fmt(v2)}", "sugar": f"Sugar {engine.fmt(v1)}",
            "spo2": f"Oxygen {engine.fmt(v1)}%", "temp": f"Jor {engine.fmt(v1)}F"}[kind]


def record_vital(s: Session, p: Patient, kind: str, v1: float, v2: float | None = None, lang: str | None = None) -> str:
    now = clock.now()
    lang = lang or M.lang_of(s, p.phone)
    count = 0
    if kind == "bp":
        high = s.scalars(select(Vital).where(Vital.patient_id == p.id, Vital.kind == "bp",
                                             Vital.created_at >= now - timedelta(days=7))).all()
        count = sum(1 for v in high if v.value1 >= 160 or (v.value2 or 0) >= 100) + (v1 >= 160 or v2 >= 100)
    facts = {"bp": {"bp_sys": v1, "bp_dia": v2}, "sugar": {"glucose_mmol": v1}, "spo2": {"spo2": v1},
             "temp": {"temp_f": v1}}[kind]
    result = engine.evaluate_vitals(kind, facts, count)
    label = reading_label(kind, v1, v2)
    rising = result.verdict == "GREEN" and kind in ("bp", "sugar") and followup.trend(s, p, kind, v1)
    s.add(Vital(patient_id=p.id, kind=kind, value1=v1, value2=v2, verdict="AMBER" if rising else result.verdict, created_at=now))
    audit.log(s, "rule", f"{label} for {p.name}: {result.verdict}", {"hits": [h.id for h in result.hits]})
    if result.verdict == "RED":
        facility = nearest(*vd_place(s, p))
        alert(s, p, "RED", f"Ashwas RED: {p.name} er {label}. Ekhoni hospital e nin: {facility_label(facility)}. "
                           f"Ambulance 999.", local=("family_red_reading", {"name": p.name, "reading": label,
                                                                             "facility": facility_label(facility)}))
        return M.text(lang, "reading_red", reading=label, facility=facility_label(facility))
    if result.verdict == "AMBER":
        alert(s, p, "AMBER", f"Kemon Achen: {p.name} er {label} beshi. Gramer daktar dekhben.", vd_only=True)
        return M.text(lang, "reading_high", reading=label)
    if rising:
        alert(s, p, "AMBER", f"Kemon Achen: {p.name} er {kind} trend barche. Review korun.", vd_only=True)
    return M.text(lang, "reading_ok", reading=label)


# ---------- weekly summary ----------

def send_weekly(s: Session, p: Patient) -> str:
    now = clock.now()
    week = now - timedelta(days=7)
    scheduled = s.scalars(select(Schedule).where(Schedule.patient_id == p.id, Schedule.due_at >= week,
                                                 Schedule.due_at <= now, Schedule.status != "skipped")).all()
    taken = sum(1 for sc in scheduled if sc.status == "taken")
    checkins = s.scalars(select(Checkin).where(Checkin.patient_id == p.id, Checkin.created_at >= week)).all()
    unwell = sorted({c.created_at.strftime("%a") for c in checkins if c.category not in ("taken", "fine")})
    vitals = s.scalars(select(Vital).where(Vital.patient_id == p.id, Vital.created_at >= week)).all()
    readings = [reading_label(v.kind, v.value1, v.value2) for v in vitals[-3:]]
    rx = active_prescription(s, p)
    meds = [it.brand or it.generic for it in items_of(s, rx)] if rx else []
    text, source = writer.weekly_summary(p.name, taken, len(scheduled), unwell, readings, meds)
    api = client(s)
    for f in family(s, p):
        api.send_sms(f.phone, text)
        s.add(Alert(patient_id=p.id, level="SUMMARY", to_phone=f.phone, text=text))
    audit.log(s, "llm", f"weekly summary for {p.name} via {source}", {"source": source, "taken": taken,
                                                                       "scheduled": len(scheduled)})
    return text


def latest_summary(s: Session, p: Patient) -> Alert | None:
    return s.scalar(select(Alert).where(Alert.patient_id == p.id, Alert.level == "SUMMARY").order_by(Alert.id.desc()))


# ---------- helpers ----------

def dose_text(i: PlanItem) -> str:
    full = i.text()
    return full.rsplit(f" {engine.fmt(i.times_per_day)} bar", 1)[0] if i.times_per_day else full


def item_label(it: PrescriptionItem, dose_only: bool = False) -> str:
    return it.dose_text if dose_only else f"{it.dose_text} {engine.fmt(it.times_per_day)} bar {engine.fmt(it.days)} din"


def items_of(s: Session, rx: Prescription) -> list[PrescriptionItem]:
    return list(s.scalars(select(PrescriptionItem).where(PrescriptionItem.prescription_id == rx.id)))


def active_prescription(s: Session, p: Patient) -> Prescription | None:
    return s.scalar(select(Prescription).where(Prescription.patient_id == p.id, Prescription.status == "active")
                    .order_by(Prescription.id.desc()))


def family(s: Session, p: Patient) -> list[FamilyContact]:
    return list(s.scalars(select(FamilyContact).where(FamilyContact.patient_id == p.id)))


def vd_place(s: Session, p: Patient) -> tuple[str | None, str | None]:
    vd = s.get(VillageDoctor, p.village_doctor_id) if p.village_doctor_id else None
    return (vd.union, vd.upazila) if vd else (None, None)


def first_reminder(s: Session, p: Patient) -> datetime | None:
    return s.scalar(select(Schedule.sent_at).where(Schedule.patient_id == p.id, Schedule.sent_at.is_not(None))
                    .order_by(Schedule.sent_at))
