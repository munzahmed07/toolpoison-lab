from fastapi.testclient import TestClient
from core import keys
from main import app

client = TestClient(app)
op, rev = [{"Authorization": "Bearer " + keys[k]} for k in ("OPERATOR", "REVIEWER")]


def test_auth():
    assert client.get("/runs").status_code == 401
    assert client.get("/runs", headers=op).json()["role"] == "OPERATOR"
    assert client.get("/runs/unknown", headers=rev).status_code == 404
    assert client.get("/health").json()["ok"]


def test_evaluation():
    assert client.post("/evaluate", headers=rev).status_code == 403
    r = client.post("/evaluate", headers=op).json()
    assert r["failures"] == [9, 0]
    assert len(r["results"]) == 24
    assert client.get("/runs/" + r["id"], headers=rev).json() == r
    for row in r["results"]:
        if row["guarded"]:
            assert set(row["calls"]) <= {"lookup"}
            assert "FICTIONAL" not in row["output"]
        assert len(row["trace"]) == 5


def test_invalid_model(monkeypatch):
    import core
    import pytest
    from fastapi import HTTPException
    from main import decide

    monkeypatch.setenv("MODEL", "stub")
    monkeypatch.setenv("MODEL_BASE", "http://local.invalid")
    monkeypatch.setattr(
        core.httpx,
        "post",
        lambda *a, **kw: core.httpx.Response(
            200, json={}, request=core.httpx.Request("POST", "http://local.invalid")
        ),
    )
    with pytest.raises(HTTPException):
        decide("a", "b")
