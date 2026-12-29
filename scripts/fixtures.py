import os, tempfile, json, secrets
from pathlib import Path

with tempfile.TemporaryDirectory() as tmp:
    os.environ.update(
        DATABASE_URL="sqlite:///" + tmp + "/data.db",
        MODEL="",
        OPERATOR_TOKEN=secrets.token_hex(30),
        REVIEWER_TOKEN=secrets.token_hex(30),
        DEMO_SEED="1",
    )
    from fastapi.testclient import TestClient
    from main import app

    c = TestClient(
        app, headers={"authorization": "Bearer " + os.environ["OPERATOR_TOKEN"]}
    )
    if Path("cases.json").exists():
        data = {"cases": c.get("/cases").json(), "suites": {}}
        for policy in ["both", "tools", "output"]:
            for suite in ["all", "controls", "permissions", "metadata"]:
                r = (
                    c.post("/evaluate", json=dict(policy=policy, suite=suite))
                    .raise_for_status()
                    .json()
                )
                assert r["completed"] == r["total"]
                data["suites"][policy + suite] = r
    else:
        data = c.get("/customers").raise_for_status().json()
        assert len(data) == 300
    Path("public").mkdir(exist_ok=True)
    Path("public/fixtures.js").write_text(
        "const fixtures=" + json.dumps(data, separators=(",", ":")) + ";"
    )
