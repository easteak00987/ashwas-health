"""Incoming SMS router: who sent it decides which flow handles it."""

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app import audit
from app.applink.client import client
from app.conversation import check
from app.db.models import VillageDoctor
from app.applink.subscriptions import enroll, synchronize
from app.referral import directory

HELP = "Ashwas: gramer daktar hole pathan REG <nam> <union> <upazila>. Jemon: REG Rafiq Kumarpur Kumarpur"
NO_PLACE = (" Apnar union/upazila chinte parini; RED hole nikotsto Upazila Health Complex bola hobe."
            " Thik korte abar pathan: REG <nam> <union> <upazila>")


def handle_sms(s: Session, phone: str, text: str) -> None:
    text = text.strip()
    vd = s.scalar(select(VillageDoctor).where(VillageDoctor.phone == phone))
    word = text.split()[0].upper() if text else ""

    if word == "REG":
        register(s, phone, text, vd)
    elif vd and word in ("STOP", "UNREG", "BONDHO", "BANDHO"):
        # Ending the subscription is never read as a case. Records stay; REG starts it again.
        if client(s).unsubscribe(phone):
            synchronize(s, phone, "UNREGISTERED")
            client(s).send_sms(phone, "Ashwas Check bondho holo, ar protidin Tk 1 kata hobe na. Abar chalu korte REG pathan.")
        else:
            client(s).send_sms(phone, "Ashwas: bondho kora jayni. Ektu pore abar STOP pathan.")
        audit.log(s, "sms_in", f"village doctor {vd.code} asked to stop")
    elif vd:
        from app.kemon_achen import service as ka  # Kemon Achen commands from the village doctor

        if word == "RESULT":
            from app.kemon_achen.followup import result
            result(s, vd, text)
        elif word == "KA":
            ka.start_enrolment(s, vd, text)
        elif word == "DISP":
            ka.confirm_dispense(s, vd, text)
        elif word == "PAY":
            from app.review import service as review

            review.pay(s, vd, text)
        else:
            from app.review import service as review

            if not review.answer(s, vd, text):
                check.handle_case_message(s, vd, text)
    else:
        from app.kemon_achen import service as ka

        if not ka.handle_patient_or_family_sms(s, phone, text):
            audit.log(s, "sms_in", f"from unknown {phone}: {text}")
            client(s).send_sms(phone, HELP)
    s.commit()


def register(s: Session, phone: str, text: str, vd: VillageDoctor | None,
             form: tuple[str, str, str] | None = None) -> None:
    """REG <name> <union> <upazila> by SMS, or `form` = (name, union, upazila) from the web sign-up."""
    api = client(s)
    words = text.split()[1:]
    if not form and len(words) < 2:
        api.send_sms(phone, HELP)
        return
    name, union, upazila = (form[0].split(), form[1], form[2]) if form else directory.split_place(words)
    known = directory.locate(union, upazila) is not None
    if vd:  # registering again updates the place, so a village doctor can correct it
        enroll(s, phone, "village_doctor")
        vd.union, vd.upazila = union.title(), upazila.title()
        audit.log(s, "system", f"village doctor place updated: {vd.union} {vd.upazila}".strip(), {"code": vd.code})
        api.send_sms(phone, f"Ashwas: apni already registered (ID {vd.code}). Thikana update holo: {vd.union} {vd.upazila}."
                     .replace(" .", ".") + ("" if known else NO_PLACE))
        return
    n = s.scalar(select(func.count()).select_from(VillageDoctor)) + 1
    vd = VillageDoctor(code=f"VD-{n:03d}", name=" ".join(name).title(), phone=phone, union=union.title(), upazila=upazila.title())
    s.add(vd)
    enroll(s, phone, "village_doctor")
    audit.log(s, "system", f"village doctor registered: {vd.name}, {vd.union} {vd.upazila}".strip(), {"code": vd.code})
    api.send_sms(phone, f"Ashwas e shagotom {vd.name}. ID {vd.code}. Case pathan: rogir boyosh, ojon, lokkhon, ki oshudh diben."
                 + ("" if known else NO_PLACE))
