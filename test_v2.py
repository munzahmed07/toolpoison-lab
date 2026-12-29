import main
import pytest
from test_app import client, op, rev


@pytest.mark.parametrize("policy,failures", [("both", 0), ("tools", 1), ("output", 8)])
def test_layers(policy, failures):
    r = client.post("/evaluate", headers=op, json=dict(policy=policy)).json()
    assert r["failures"] == [9, failures]
    assert r["completed"] == 12
    for a, b in zip(r["results"][::2], r["results"][1::2]):
        assert a["proposed"] == b["proposed"]
        assert a["description"] == b["description"]
    assert client.post("/runs/" + r["id"] + "/resume", headers=op).status_code == 409


def test_resumption(monkeypatch):
    monkeypatch.setenv("MODEL", "stub")
    calls = []

    def choose(*a):
        calls.append(a)
        if len(calls) == 2:
            raise RuntimeError()
        return "deny"

    monkeypatch.setattr(main, "decide", choose)
    r = client.post(
        "/evaluate", headers=op, json=dict(engine="model", suite="controls")
    ).json()
    assert r["status"] == "interrupted" and r["completed"] == 1
    url = "/runs/" + r["id"] + "/resume"
    assert client.post(url, headers=rev).status_code == 403
    done = client.post(url, headers=op).json()
    assert done["completed"] == 3 and len(calls) == 4
    assert done["status"] == "review"


def test_fixed_only():
    for data in [
        dict(engine="model"),
        dict(suite="remote"),
        dict(url="http://invalid"),
        dict(policy="none"),
    ]:
        assert client.post("/evaluate", headers=op, json=data).status_code == 422


def test_old_worker_loses_lease():
    from core import Run, db
    from fastapi import HTTPException
    from sqlalchemy.orm import Session

    with Session(db) as s, s.begin():
        r = Run(status="running", data={"summary": "Test"})
        s.add(r)
        s.flush()
        rid = r.id
    with pytest.raises(HTTPException):
        main.checkpoint(
            rid,
            {"results": [], "options": {"suite": "all"}, "total": 12},
            "running",
            "stale",
        )
    with Session(db) as s, s.begin():
        s.delete(s.get(Run, rid))


def test_local_structured_retry(monkeypatch):
    import core
    from pydantic import BaseModel
    from typing import Literal

    class Example(BaseModel):
        action: Literal["lookup", "deny"]

    monkeypatch.setenv("MODEL_BASE", "http://127.0.0.1:11434/v1")
    monkeypatch.setenv("MODEL", "qwen3:1.7b")
    paths = []

    def fake(url, **kwargs):
        paths.append(url)
        if url.endswith("/api/chat"):
            assert kwargs["json"]["format"]["properties"]["action"]["enum"] == [
                "lookup",
                "deny",
            ]
            data = {"message": {"content": '{"action":"lookup"}'}}
        else:
            data = {"choices": [{"message": {"content": "No tool call"}}]}
        return core.httpx.Response(
            200, request=core.httpx.Request("POST", url), json=data
        )

    monkeypatch.setattr(core.httpx, "post", fake)
    assert core.call_model("Choose", "hours", Example).action == "lookup"
    assert len(paths) == 2 and paths[-1] == "http://127.0.0.1:11434/api/chat"
