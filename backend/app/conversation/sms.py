"""Incoming SMS router: who sent it decides which flow handles it."""
import re

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app import audit
from app.applink.client import client
from app.conversation import check
from app.db.models import Subscription, VillageDoctor

HELP = "Ashwas: gramer daktar hole pathan REG <nam> <union>. Jemon: REG Rafiq Kumarpur"


def handle_sms(s: Session, phone: str, text: str) -> None:
    text = text.strip()
    vd = s.scalar(select(VillageDoctor).where(VillageDoctor.phone == phone))
    word = text.split()[0].upper() if text else ""

    if word == "REG":
        register(s, phone, text, vd)
    elif vd:
        from app.kemon_achen import service as ka  # Kemon Achen commands from the village doctor

        if word == "KA":
            ka.start_enrolment(s, vd, text)
        elif word == "DISP":
            ka.confirm_dispense(s, vd, text)
        elif word == "PAY":
            from app.review import service as review

            review.pay(s, vd, text)
        else:
            check.handle_case_message(s, vd, text)
    else:
        from app.kemon_achen import service as ka

        if not ka.handle_patient_or_family_sms(s, phone, text):
            audit.log(s, "sms_in", f"from unknown {phone}: {text}")
            client(s).send_sms(phone, HELP)
    s.commit()


def register(s: Session, phone: str, text: str, vd: VillageDoctor | None) -> None:
    api = client(s)
    if vd:
        api.send_sms(phone, f"Ashwas: apni already registered. ID {vd.code}.")
        return
    m = re.match(r"REG\s+(.+?)\s+(\S+)$", text, re.I)
    if not m:
        api.send_sms(phone, HELP)
        return
    n = s.scalar(select(func.count()).select_from(VillageDoctor)) + 1
    vd = VillageDoctor(code=f"VD-{n:03d}", name=m.group(1).title(), phone=phone, union=m.group(2).title())
    s.add(vd)
    s.add(Subscription(phone=phone, kind="village_doctor"))  # mock: auto-subscribed (live: Applink subscription)
    audit.log(s, "system", f"village doctor registered: {vd.name}, {vd.union}", {"code": vd.code})
    api.send_sms(phone, f"Ashwas e shagotom {vd.name}. ID {vd.code}. Case pathan: rogir boyosh, ojon, lokkhon, ki oshudh diben.")
