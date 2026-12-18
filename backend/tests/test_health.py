from fastapi.testclient import TestClient

from app.main import app


def test_status_is_public():
    r = TestClient(app).get("/status")
    assert r.status_code == 200 and r.json()["env"] == "sandbox"


def test_api_sends_security_headers():
    h = TestClient(app).get("/status").headers
    assert h["x-content-type-options"] == "nosniff" and h["x-frame-options"] == "DENY"
    assert h["content-security-policy"] == "frame-ancestors 'none'" and h["referrer-policy"] == "no-referrer"
