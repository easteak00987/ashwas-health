"""Run sandbox journeys on an isolated database. Use --online for synthetic Gemini calls."""
import os
import re
import sys
import tempfile
from pathlib import Path

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))


def run():
    from fastapi.testclient import TestClient
    from app.main import app
    from app.db.session import engine
    from app.ai import llm
    with TestClient(app) as c:
        data=c.get("/demo/scenarios").json()
        phones={k:v["number"] for k,v in data["phones"].items()}
        print("Configured",llm.available())
        for scenario in data["scenarios"]:
            c.post("/demo/reset").raise_for_status()
            for step in scenario["steps"]:
                if "action" in step:
                    response=c.post("/demo/"+step["action"], json={"hours":step.get("hours",24),"phone":phones["patient"]})
                else:
                    phone=phones[step["who"]]
                    msg=step["sms"]
                    if "{otp}" in msg:
                        otp=next(m for m in reversed(c.get("/demo/outbox").json()) if m["to"]==phone and m["channel"]=="otp")
                        msg=msg.replace("{otp}",re.search(r"\d{4}",otp["text"])[0])
                    response=c.post("/applink/sms/receive",json={"from":phone,"text":msg})
                response.raise_for_status()
            messages=c.get("/demo/outbox").json()
            code=next(m[1] for row in messages if (m:=re.search(r"Ashwas ([A-Z]{5}):",row["text"])))
            trace=c.get("/demo/decision/"+code).json()
            print(scenario["id"],len(messages),trace["provider"],trace["verdict"])
    engine.dispose()


if __name__=="__main__":
    with tempfile.TemporaryDirectory() as directory:
        os.environ.update(APP_ENV="sandbox",APPLINK_MODE="mock",DEMO_TIME_ACCELERATION="true",
                          DATABASE_URL="sqlite:///"+Path(directory,"demo.db").as_posix(),
                          ANTHROPIC_API_KEY="",OPENAI_API_KEY="",LLM_PROVIDER="gemini")
        if "--online" not in sys.argv:
            os.environ["GEMINI_API_KEY"]=""
        run()
