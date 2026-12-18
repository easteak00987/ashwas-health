"""Run after npm run build. Two loopback fixtures and the actual Next standalone server."""
import json
import os
from pathlib import Path
import shutil
import subprocess
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import httpx


class Fixture(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def do_GET(self):
        mode = self.server.mode
        assert self.headers.get("x-ashwas-mode") == mode
        wanted = "ashwas_carrier_session=live-id" if mode == "carrier" else "ashwas_session=demo-id"
        if not self.headers.get("cookie") and self.path == "/status" and mode == "carrier":
            self.send_response(200)
            self.end_headers()
            self.wfile.write(b'{"restricted_testing":true,"applink":"live","database":"ok","database_engine":"postgresql"}')
            return
        assert self.headers.get("cookie") == wanted, self.headers.get("cookie")
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.end_headers()
        self.wfile.write(json.dumps({"mode": mode, "path": self.path}).encode())

    def do_POST(self):
        assert self.rfile.read(int(self.headers["content-length"])) == b"{}"
        self.do_GET()


def run():
    for port, mode in [(8360, "demo"), (8361, "carrier")]:
        server = ThreadingHTTPServer(("127.0.0.1", port), Fixture)
        server.mode = mode
        threading.Thread(target=server.serve_forever, daemon=True).start()
    web = Path(__file__).resolve().parents[2] / "web"
    env = dict(os.environ, PORT="3551", HOSTNAME="127.0.0.1", CARRIER_WEB_URL="http://127.0.0.1:8361")
    process = subprocess.Popen([shutil.which("node"), ".next/standalone/server.js"], cwd=web, env=env)
    try:
        with httpx.Client(base_url="http://127.0.0.1:3551", trust_env=False) as browser:
            for _ in range(50):
                try:
                    browser.get("/", timeout=1)
                    break
                except (httpx.ConnectError, httpx.ConnectTimeout):
                    time.sleep(.1)
            browser.cookies.update({"ashwas_session": "demo-id", "ashwas_carrier_session": "live-id"})
            assert browser.get("/carrier-ready").status_code == 204
            for mode in ["demo", "carrier", "demo"]:
                browser.cookies.set("ashwas_mode", mode)
                browser.headers["X-Ashwas-View"] = mode
                assert ("Back to demo" if mode == "carrier" else "Try live SMS") in browser.get("/vd").text
                for path in ["/status", "/auth/me", "/vd/cases?limit=1"]:
                    response = browser.get("/api" + path)
                    assert response.json() == {"mode": mode, "path": path}, response.text[:100]
                assert browser.post("/api/auth/code", json={}).json()["mode"] == mode
                if mode == "carrier":
                    for path in ["/demo/reset", "/applink/sms/receive"]:
                        assert browser.post("/api" + path, json={}).status_code == 409
                    assert browser.post("/api/auth/code", headers={"X-Ashwas-View": "demo"}, json={}).status_code == 409
                print(mode, "OK")
    finally:
        process.terminate()
        process.wait()


if __name__ == "__main__":
    run()
