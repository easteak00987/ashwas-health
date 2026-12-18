"""Synthetic SMS through real Supabase carrier tables, rolled back, with no network to Applink."""
import os
from unittest.mock import patch
from uuid import uuid4

from dotenv import load_dotenv
from fastapi.testclient import TestClient
from httpx import Response

if not load_dotenv("../.env.carrier", override=True, interpolate=False):
    raise RuntimeError("Run from backend with the isolated carrier profile")
os.environ.update(APPLINK_FREE_REGISTRATION_CONFIRMED="true", EMBEDDED_WORKER="true", APPLINK_OUTBOUND_ONLY="false", APPLINK_MODE="live", APPLINK_ALLOWED_IPS="testclient", APPLINK_APP_ID="APP_000001",
                  APPLINK_API_KEY="synthetic", APPLINK_TEST_NUMBERS="01710000001,01710000002,01710000003", FIXIE_URL="",
                  APPLINK_BASE_URL="https://example.invalid", APPLINK_SMS_KEYWORD="ashwassms",
                  GEMINI_API_KEY="", OPENAI_API_KEY="", ANTHROPIC_API_KEY="", LLM_PROVIDER="fallback")

from app.db.session import engine, SessionLocal
from app.main import app

cases = [
    ("REG Test Kumarpur Kumarpur", None),
    ("chele 3 bochor 14kg jor 2 din 101 kashi nai, dibo napa syp 7ml 3 bar", "green"),
    ("meye 3 bochor 12kg jor 3 din 102 khashi nishshash 48 dibo zimax syp + napa", "amber"),
    ("chele 2 bochor khichuni, kichu khete parche na", "red"),
]

with engine.connect() as connection:
    query = connection.exec_driver_sql
    assert query("select current_schema()").scalar() == "ashwas_carrier"
    assert connection.connection.driver_connection.pgconn.ssl_in_use
    assert not query("select count(*) from village_doctors").scalar(), "Requires unused test schema"
    SessionLocal.configure(bind=connection, join_transaction_mode="create_savepoint")
    with patch("httpx.post", return_value=Response(200, json={"statusCode": "S1000", "referenceNo": "test-ref"})) as post, TestClient(app, base_url="https://testserver") as api:
        for message, verdict in cases:
            post.reset_mock()
            body = dict(applicationId="APP_000001", sourceAddress="tel:+8801710000001",
                        message="ashwassms " + message, requestId=uuid4().hex)
            result = api.post("/applink/sms/receive", json=body)
            assert result.status_code == 200, result.status_code
            assert post.called and post.call_args.args[0].endswith("/sms/send")
            if verdict:
                value = query("select verdict from cases order by id desc limit 1").scalar()
                assert value and value.lower() == verdict, value
            print(verdict or "registration", "OK", flush=True)
        assert "ashwas_demo" not in api.cookies
        assert query("select status from subscriptions order by id desc limit 1").scalar() == "pending"
        for state, expected in [("REGISTERED", "active"), ("UNREGISTERED", "inactive")]:
            note = dict(applicationId="APP_000001", subscriberId=body["sourceAddress"],
                        password="synthetic", status=state, requestId=uuid4().hex)
            assert api.post("/applink/subscription/notify", json=note).status_code == 200
            assert query("select status from subscriptions order by id desc limit 1").scalar() == expected
        print("Subscription notifications OK")
        assert api.post("/applink/sms/receive", json={**body, "sourceAddress": "tel:8801710000004"}).status_code == 403
        assert api.post("/applink/caas/charging-notification", json={}).status_code == 403
        print("Unlisted sender and charging blocked")
        from app import clock
        from threading import Event
        from datetime import datetime
        from apscheduler.events import EVENT_JOB_EXECUTED
        scheduler = app.state.reminder_scheduler
        assert api.get("/status").json()["embedded_worker_running"]
        done = Event()
        scheduler.add_listener(lambda event: done.set(), EVENT_JOB_EXECUTED)

        def sms(number, message):
            post.reset_mock()
            payload = dict(body, sourceAddress="tel:88" + number, requestId=uuid4().hex,
                           message="ashwassms " + message)
            assert api.post("/applink/sms/receive", json=payload).status_code == 200

        def delivered(number):
            return [call.kwargs["json"]["message"] for call in post.call_args_list
                    if call.kwargs["json"].get("destinationAddresses") == ["tel:88" + number]]

        doctor, patient, family = "01710000001", "01710000002", "01710000003"
        # A registered number receives a regular sign-in SMS. Unknown status uses carrier OTP.
        def gateway(url, **kwargs):
            data = {"statusCode": "S1000", "referenceNo": "test-ref"}
            if url.endswith("/getSubscriberChargingInfo"):
                data["subscriberInfo"] = [{"subscriptionStatus": "REGISTERED"}]
            return Response(200, json=data)
        post.side_effect = gateway
        post.reset_mock()
        result = api.post("/auth/code", json={"phone": doctor, "daily_fee_ack": True})
        assert result.status_code == 200 and "sandbox_code" not in result.json()
        code = delivered(doctor)[0].split(": ")[1].split(".")[0]
        signed_in = api.post("/auth/verify", json={"phone": doctor, "code": code})
        assert signed_in.json()["role"] == "village"
        history = api.get("/vd/cases").json()
        assert {case["verdict"] for case in history} == {"GREEN", "AMBER", "RED"}
        assert all(case["sandbox_otp"] is None for case in history)
        assert api.get("/vd/me").json()["subscription"] == "inactive"
        post.reset_mock()
        web_case = api.post("/vd/cases", json={"text": cases[2][0]})
        assert web_case.json()["verdict"] == "AMBER" and delivered(doctor)
        print("SMS login, SMS history in web dashboard, and web-to-SMS reply OK")
        sms(doctor, f"KA {patient} {family} Test")
        assert any(c.args[0].endswith("/otp/request") for c in post.call_args_list)
        sms(patient, "123456")
        assert any(c.args[0].endswith("/otp/verify") for c in post.call_args_list)
        assert delivered(family)
        sms(doctor, "DISP OK")
        post.reset_mock()
        clock.advance(24)
        scheduler.modify_job("ashwas_reminders", next_run_time=datetime.now())
        assert done.wait(20), "Reminder scheduler did not complete"
        assert api.get("/status").json()["last_local_reminder_tick"]
        print("Embedded scheduler tick OK")
        assert delivered(patient)
        sms(patient, "3")
        assert delivered(patient)
        assert "3 shash kosto" in delivered(patient)[-1]
        sms(patient, "3")
        assert any("999" in text for text in delivered(patient)) and delivered(family)
        print("OTP, consent, dispensing, scheduled reminder, check-in and family escalation OK")
        sms(patient, "MENU")
        assert "OSHUDH" in delivered(patient)[-1]
        sms(patient, "OSHUDH")
        assert delivered(patient)
        sms(patient, "BP 120/80")
        assert delivered(patient)
        sms(family, "SUMMARY")
        assert delivered(family)
        sms(patient, "STOP")
        assert delivered(patient)
        print("Menu, medicines, readings, summary and stop OK")
    connection.rollback()
