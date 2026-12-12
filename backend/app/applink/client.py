"""Applink adapter. Mock mode (default) writes to the outbox the phone simulator reads.

Live mode is a skeleton: every request field marked TODO(applink-docs) must be checked against the
official schema at https://dev.applink.com.bd before use (see docs/APPLINK.md).
Known facts: success statusCode "S1000"; SMS encoding 0 = text, 240 = Flash, 245 = binary; USSD is
ASCII only; the server IP must be allow-listed (else E1303); subscriber numbers may arrive masked.
"""
import random
from typing import Protocol

import httpx
from sqlalchemy.orm import Session

from app import audit, config
from app.db.models import CaseMessage, Outbox, Subscription

SUCCESS = "S1000"
ENC_TEXT, ENC_FLASH = "0", "240"


class ApplinkClient(Protocol):
    def send_sms(self, to: str, text: str, flash: bool = False, case_id: int | None = None) -> bool: ...
    def ussd_send(self, session_id: str, to: str, text: str, op: str) -> bool: ...
    def request_otp(self, to: str) -> str: ...
    def verify_otp(self, ref: str, code: str) -> bool: ...
    def subscription_status(self, to: str) -> str: ...
    def caas_charge(self, to: str, amount: float, reason: str = "") -> bool: ...


def ascii_only(text: str) -> str:
    return text.encode("ascii", "replace").decode()


_mock_otps: dict[str, tuple[str, str]] = {}  # ref -> (phone, code); shortcut: in memory, fine for the mock


class MockApplink:
    def __init__(self, s: Session):
        self.s = s

    def _record_out(self, to: str, text: str, case_id: int | None):
        if case_id:
            self.s.add(CaseMessage(case_id=case_id, direction="out", text=text))

    def send_sms(self, to, text, flash=False, case_id=None):
        self.s.add(Outbox(to=to, text=text, channel="flash" if flash else "sms"))
        self._record_out(to, text, case_id)
        audit.log(self.s, "sms_out", f"to {to}: {text}", {"flash": flash, "parts": parts(text)}, case_id)
        return True

    def ussd_send(self, session_id, to, text, op):
        if op == "mt-init" and not config.APPLINK_USSD_PUSH_ENABLED:
            raise RuntimeError("push USSD (mt-init) is not enabled; set APPLINK_USSD_PUSH_ENABLED")
        text = ascii_only(text)
        self.s.add(Outbox(to=to, text=text, channel="ussd", session_id=session_id, ussd_op=op))
        audit.log(self.s, "ussd", f"to {to} [{op}]: {text}", {"session": session_id})
        return True

    def request_otp(self, to):
        ref, code = f"otp-{random.randint(10**8, 10**9)}", f"{random.randint(1000, 9999)}"
        _mock_otps[ref] = (to, code)
        self.s.add(Outbox(to=to, text=f"Ashwas OTP: {code}. Kemon Achen sommoti dite ei code reply korun.", channel="otp"))
        audit.log(self.s, "system", f"OTP requested for {to}", {"ref": ref})
        return ref

    def verify_otp(self, ref, code):
        ok = _mock_otps.get(ref, ("", None))[1] == code.strip()
        audit.log(self.s, "system", f"OTP verify {'ok' if ok else 'failed'}", {"ref": ref})
        return ok

    def subscription_status(self, to):
        sub = self.s.query(Subscription).filter_by(phone=to).first()
        return "REGISTERED" if sub and sub.status == "active" else "UNREGISTERED"

    def caas_charge(self, to, amount, reason=""):
        audit.log(self.s, "system", f"CaaS charge BDT {amount:g} to {to} ({reason})", {"mock": True})
        return True


class LiveApplink:
    """Skeleton for APPLINK_MODE=live. Not exercised in the demo."""

    def __init__(self, s: Session):
        self.s = s
        self.base = config.APPLINK_BASE_URL.rstrip("/")

    def _post(self, path: str, body: dict) -> dict:
        body = {"applicationId": config.APPLINK_APP_ID, "password": config.APPLINK_PASSWORD, **body}  # TODO(applink-docs)
        r = httpx.post(f"{self.base}{path}", json=body, timeout=15)
        data = r.json()
        audit.log(self.s, "system", f"applink {path} -> {data.get('statusCode')}", {"status": data.get("statusCode")})
        return data

    def send_sms(self, to, text, flash=False, case_id=None):
        data = self._post("/sms/send", {  # TODO(applink-docs): path and field names
            "destinationAddresses": [f"tel:{to}"], "message": text,
            "encoding": ENC_FLASH if flash else ENC_TEXT,
        })
        if case_id:
            self.s.add(CaseMessage(case_id=case_id, direction="out", text=text))
        return data.get("statusCode") == SUCCESS

    def ussd_send(self, session_id, to, text, op):
        if op == "mt-init" and not config.APPLINK_USSD_PUSH_ENABLED:
            raise RuntimeError("push USSD (mt-init) is not provisioned")
        data = self._post("/ussd/send", {  # TODO(applink-docs)
            "sessionId": session_id, "destinationAddress": f"tel:{to}",
            "message": ascii_only(text), "ussdOperation": op,
        })
        return data.get("statusCode") == SUCCESS

    def request_otp(self, to):
        data = self._post("/otp/request", {"subscriberId": f"tel:{to}"})  # TODO(applink-docs)
        return data.get("referenceNo", "")

    def verify_otp(self, ref, code):
        data = self._post("/otp/verify", {"referenceNo": ref, "otp": code})  # TODO(applink-docs)
        return data.get("statusCode") == SUCCESS

    def subscription_status(self, to):
        data = self._post("/subscription/getStatus", {"subscriberId": f"tel:{to}"})  # TODO(applink-docs)
        return data.get("subscriptionStatus", "UNKNOWN")

    def caas_charge(self, to, amount, reason=""):
        data = self._post("/caas/direct/debit", {  # TODO(applink-docs)
            "subscriberId": f"tel:{to}", "amount": f"{amount:g}", "externalTrxId": reason[:40],
        })
        return data.get("statusCode") == SUCCESS


def client(s: Session) -> ApplinkClient:
    return LiveApplink(s) if config.APPLINK_MODE == "live" else MockApplink(s)


def parts(text: str) -> int:
    """SMS parts: 160 chars for one GSM-7 message, 153 per part when split."""
    return 1 if len(text) <= 160 else -(-len(text) // 153)


def phone_from(address: str) -> str:
    """'tel:8801710000001' -> '01710000001'. Live mode may send masked ids; those pass through as-is."""
    a = address.removeprefix("tel:")
    return "0" + a[3:] if a.startswith("880") and len(a) == 13 else a
