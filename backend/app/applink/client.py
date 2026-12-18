"""Applink adapter. Mock mode (default) writes to the outbox the phone simulator reads.

Live mode follows Applink's published contracts (hSenid's Applink skill, catalog v1.0.0): every request
value is a string, success is statusCode "S1000" in an HTTP 200 body (except CaaS OTP generation: "P1003"),
addresses are "tel:880...", USSD screens are ASCII (encoding 440), the server IP must be allow-listed
(E1303), and subscriber ids may arrive masked: keep them as given.
"""
import random
import re
from typing import Protocol

import httpx
from sqlalchemy.orm import Session

from app import audit, config
from app.db.models import Alert, CaseMessage, Charge, Outbox, Subscription

SUCCESS, PENDING = "S1000", "P1003"
ENC_TEXT, ENC_FLASH, ENC_USSD = "0", "240", "440"
SHORT_CODE = "21213"


class ApplinkClient(Protocol):
    def send_sms(self, to: str, text: str, flash: bool = False, case_id: int | None = None) -> bool: ...
    def ussd_send(self, session_id: str, to: str, text: str, op: str) -> bool: ...
    def request_otp(self, to: str) -> str: ...
    def verify_otp(self, ref: str, code: str) -> bool: ...
    def subscription_status(self, to: str) -> str: ...
    def unsubscribe(self, to: str) -> bool: ...
    def subscribe(self, to: str) -> str: ...
    def caas_start(self, to: str, amount: str, trx_id: str) -> str: ...
    def caas_verify(self, ref: str, otp: str, to: str) -> bool: ...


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
        text = text if config.UNICODE_SMS else ascii_only(text)  # the simulator can show Bengali; the carrier cannot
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

    def unsubscribe(self, to):
        audit.log(self.s, "system", f"subscription ended for {to}", {"mock": True})
        return True

    def subscribe(self, to):
        return "REGISTERED"

    def caas_start(self, to, amount, trx_id):
        """Like Applink: reserve the charge and send the subscriber an OTP; nothing is paid yet."""
        ref, code = f"caas-{random.randint(10**8, 10**9)}", f"{random.randint(1000, 9999)}"
        _mock_otps[ref] = (to, code)
        self.s.add(Outbox(to=to, text=f"Applink OTP {code}: Ashwas Tk {amount} charge.", channel="otp"))
        audit.log(self.s, "system", f"CaaS charge started: BDT {amount} to {to}", {"trx": trx_id, "mock": True})
        return ref

    def caas_verify(self, ref, otp, to):
        if _mock_otps.get(ref, ("", None))[1] != otp.strip():
            return False
        # stands in for Applink's charging notification, which settles the charge in live mode
        charge = self.s.query(Charge).filter_by(reference=ref).first()
        if charge:
            charge.status, charge.detail = "settled", "mock: paid in full"
        audit.log(self.s, "system", f"CaaS charge paid by {to}", {"mock": True})
        return True


def to_tel(phone: str) -> str:
    """'01710000001' -> 'tel:8801710000001'. Masked or already tel: ids pass through unchanged."""
    if re.fullmatch(r"(?:tel:)?[+]?8801[0-9]{9}", phone):
        return "tel:" + phone.removeprefix("tel:").removeprefix("+")
    if phone.startswith("tel:"):
        return phone
    return f"tel:88{phone}" if len(phone) == 11 and phone.startswith("01") else f"tel:{phone}"


class LiveApplink:
    """Skeleton for APPLINK_MODE=live. Not exercised in the demo."""

    def __init__(self, s: Session):
        self.s = s
        self.base = config.APPLINK_BASE_URL.rstrip("/")

    def _post(self, path: str, body: dict, ok: str = SUCCESS) -> dict:
        if config.APPLINK_TESTING:
            if not config.APPLINK_FREE_REGISTRATION_CONFIRMED and (
                path in {"/otp/request", "/otp/verify"} or
                (path == "/subscription/send" and str(body.get("action")) != "0")
            ):
                return {"statusCode": "REGISTRATION_PAUSED"}
            # Testing approval covers whitelisted numbers. CaaS and USSD need a separate live test.
            if path not in {"/sms/send", "/otp/request", "/otp/verify", "/subscription/send",
                            "/subscription/getSubscriberChargingInfo"}:
                return {"statusCode": "TEST_SERVICE_DISABLED"}
            approved = {to_tel(number) for number in config.APPLINK_TEST_NUMBERS}
            for field in ("destinationAddresses", "subscriberIds", "subscriberId"):
                addresses = body.get(field)
                if addresses is None:
                    continue
                if isinstance(addresses, str):
                    addresses = [addresses]
                if not addresses or any(address not in approved for address in addresses):
                    return {"statusCode": "TEST_NUMBER_DENIED"}
        # Applink's wire field for the API key is named "password"
        body = {"applicationId": config.APPLINK_APP_ID, "password": config.APPLINK_API_KEY, **body}
        try:
            if config.APPLINK_PROXY_URL:
                with httpx.Client(proxy=config.APPLINK_PROXY_URL, trust_env=False,
                                  timeout=httpx.Timeout(45, connect=25)) as connection:
                    data = connection.post(f"{self.base}{path}", json=body).json()
            else:
                data = httpx.post(f"{self.base}{path}", json=body, timeout=15, trust_env=False).json()
            if not isinstance(data, dict):
                data = {"statusCode": "INVALID_RESPONSE"}
        except (httpx.HTTPError, ValueError) as e:
            data = {"statusCode": "TRANSPORT", "statusDetail": type(e).__name__}
        code = str(data.get("statusCode", ""))
        # Provider details may contain subscriber information or credentials.
        safe_code = code if re.fullmatch(r"[SEP]\d{4}|TRANSPORT|INVALID_RESPONSE", code) else "UNKNOWN"
        extra = {"status": safe_code, "ok": code == ok}
        if code != ok:  # undocumented codes (E8405) are only explained by statusDetail; numbers and refs are scrubbed
            extra["detail"] = re.sub(r"tel:\S+|\d{4,}", "#", str(data.get("statusDetail", "")))[:160]
        audit.log(self.s, "system", f"applink {path} -> {safe_code}", extra)
        return data

    def send_sms(self, to, text, flash=False, case_id=None):
        text = with_reply_hint(text)
        data = self._post("/sms/send", {"version": "1.0", "destinationAddresses": [to_tel(to)], "message": text,
                                        "encoding": ENC_FLASH if flash else ENC_TEXT})
        if case_id:
            self.s.add(CaseMessage(case_id=case_id, direction="out", text=text))
        entries = data.get("destinationResponses")
        accepted = data.get("statusCode") == SUCCESS and (entries is None or (
            isinstance(entries, list) and len(entries) == 1 and isinstance(entries[0], dict)
            and entries[0].get("statusCode") == SUCCESS))
        if not accepted and self.s is not None:
            audit.log(self.s, "system", "applink SMS unconfirmed", {"ok": False}, case_id)
            if case_id:
                self.s.add(Alert(case_id=case_id, level="RED" if "RED" in text else "AMBER",
                                 to_phone="dashboard", text="SMS unconfirmed. Check the case and contact the recipient directly."))
        return accepted

    def ussd_send(self, session_id, to, text, op):
        if op == "mt-init" and not config.APPLINK_USSD_PUSH_ENABLED:
            raise RuntimeError("push USSD (mt-init) is not provisioned")
        data = self._post("/ussd/send", {"version": "1.0", "message": ascii_only(text), "sessionId": session_id,
                                         "ussdOperation": op, "destinationAddress": to_tel(to), "encoding": ENC_USSD})
        return data.get("statusCode") == SUCCESS

    def request_otp(self, to):
        data = self._post("/otp/request", {"subscriberId": to_tel(to)})
        code = str(data.get("statusCode", ""))
        self.otp_error = code if re.fullmatch(r"E[0-9]{4}", code) else ""
        return str(data.get("referenceNo") or "").strip() if code == SUCCESS else ""

    def verify_otp(self, ref, code):
        return bool(ref) and self._post("/otp/verify", {"referenceNo": ref, "otp": code.strip()}).get("statusCode") == SUCCESS

    def unsubscribe(self, to):
        """Opt-out must be as easy as opt-in (Applink consent rules). action is a string."""
        return self._post("/subscription/send", {"subscriberId": to_tel(to), "action": "0"}).get("statusCode") == SUCCESS

    def subscribe(self, to):
        """Ask Applink to start the subscription. Applink then texts the user to confirm (reply A to the
        shortcode) and charges them; until then the answer is E1338 "PENDING CONFIRMATION"."""
        data = self._post("/subscription/send", {"subscriberId": to_tel(to), "action": "1"})
        return str(data.get("subscriptionStatus") or "")

    def subscription_status(self, to):
        """REGISTERED / TRIAL are usable; INITIAL, REG_PENDING, UNREGISTERED are not. Applink has no getStatus."""
        data = self._post("/subscription/getSubscriberChargingInfo", {"subscriberIds": [to_tel(to)]})
        # Banglalink returns subscriberInfo in Limited Production. Older
        # examples use destinationResponses. A successful lookup alone is
        # not evidence that a subscriber is registered.
        if data.get("statusCode") != SUCCESS:
            return "UNKNOWN"
        rows = data.get("subscriberInfo") or data.get("destinationResponses")
        if not isinstance(rows, list) or len(rows) != 1 or not isinstance(rows[0], dict):
            return "UNKNOWN"
        entry = rows[0]
        if entry.get("statusCode", SUCCESS) != SUCCESS:
            return "UNKNOWN"
        if "subscriberId" in entry and to_tel(str(entry["subscriberId"])) != to_tel(to):
            return "UNKNOWN"
        return str(entry.get("subscriptionStatus") or "UNKNOWN").strip().rstrip(".")

    def caas_start(self, to, amount, trx_id):
        """Reserves the charge and makes Applink send the subscriber an OTP. P1003 = OTP sent, nothing paid yet."""
        data = self._post("/caas/direct/debit", {"externalTrxId": trx_id, "amount": amount,
                                                 "paymentInstrumentName": "Mobile Account",
                                                 "subscriberId": to_tel(to), "Currency": "BDT"}, ok=PENDING)
        if data.get("statusCode") != PENDING:
            return ""
        if str(data.get("externalTrxId", trx_id)) != trx_id:
            # Not fatal: settlement matches on our externalTrxId, so a mismatched charge can never be marked paid.
            audit.log(self.s, "system", "applink caas: externalTrxId echo did not match", {"sent": trx_id})
        return str(data.get("requestCorrelator", ""))

    def caas_verify(self, ref, otp, to):
        """Moves the money. Settled only by the charging notification (POST /applink/caas/charging-notification)."""
        data = self._post("/caas/otp/verify", {"referenceNo": ref, "otp": otp.strip(), "sourceAddress": to_tel(to)})
        return data.get("statusCode") == SUCCESS


def with_reply_hint(text: str) -> str:
    """Our SMS arrive from a name, not a number, so an answer must go to the short code with our keyword."""
    kw = config.APPLINK_SMS_KEYWORD.strip()
    if not kw or "RED" in text or not re.search(r"\?|\b(?:pathan|reply|uttor din)\b", text, re.I):
        return text
    return f"{text} [SMS korun: {kw} <uttor> likhe {SHORT_CODE} e]"


def client(s: Session) -> ApplinkClient:
    return LiveApplink(s) if config.APPLINK_MODE == "live" else MockApplink(s)


def parts(text: str) -> int:
    """SMS parts: GSM-7 is 160 chars (153 per part when split); any other character (Bengali) makes it UCS-2, 70 (67)."""
    one, each = (160, 153) if text.isascii() else (70, 67)
    return 1 if len(text) <= one else -(-len(text) // each)


def phone_from(address: str) -> str:
    """'tel:8801710000001' -> '01710000001'. Live mode may send masked ids; those pass through as-is."""
    a = address.removeprefix("tel:")
    return "0" + a[-10:] if re.fullmatch(r"[+]?8801[0-9]{9}", a) else a


def allowed_test_number(phone: str) -> bool:
    return to_tel(phone) in {to_tel(number) for number in config.APPLINK_TEST_NUMBERS}
