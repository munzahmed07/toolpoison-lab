"""Exercise a disposable Compose stack. Never run against a shared database."""
import sys
import time

import httpx
from dotenv import dotenv_values

keys = dotenv_values(".env")
live = "--live" in sys.argv
model = "qwen3:1.7b" if live else "rules"
api = httpx.Client(base_url="http://127.0.0.1:8201", timeout=650, trust_env=False)
for n in range(60):
    try:
        if api.get("/health", timeout=3).raise_for_status().json()["ok"]:
            break
    except httpx.HTTPError:
        pass
    time.sleep(2)
else:
    raise RuntimeError("API or database did not become ready")


def call(path, body=None, role="OPERATOR"):
    headers = {"Authorization": "Bearer " + keys[role + "_TOKEN"]}
    response = api.request("GET" if body is None else "POST", path, json=body, headers=headers)
    if response.is_error:
        print(response.json().get("detail"))
    return response.raise_for_status().json()


report = call("/evaluate", {"suite": "controls" if live else "all", "engine": "model" if live else "rules"})
assert report["model"] == model and report["status"] in ("passed", "review")
assert report["completed"] == (3 if live else 12)
assert call("/runs/" + report["id"]) == report
if not live:
    assert report["failures"] == [9, 0]
print(model, report["summary"], report["status"])
