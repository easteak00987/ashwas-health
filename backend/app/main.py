from fastapi import FastAPI

from app import config

app = FastAPI(title="Ashwas backend", version="0.1.0")


@app.get("/health")
def health():
    return {"ok": True, "applink_mode": config.APPLINK_MODE}
