"""Kemon Achen (filled in at milestone 7)."""
from sqlalchemy.orm import Session

from app.applink.client import client
from app.db.models import VillageDoctor


def start_enrolment(s: Session, vd: VillageDoctor, text: str) -> None:
    client(s).send_sms(vd.phone, "Kemon Achen shiggiri asche.")


def confirm_dispense(s: Session, vd: VillageDoctor, text: str) -> None:
    client(s).send_sms(vd.phone, "Kemon Achen shiggiri asche.")


def handle_patient_or_family_sms(s: Session, phone: str, text: str) -> bool:
    return False
