from fastapi.testclient import TestClient

from app.main import app


def test_status_is_public():
    r = TestClient(app).get("/status")
    assert r.status_code == 200 and r.json()["env"] == "sandbox"
