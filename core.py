import logging
import os
import secrets
import time
from contextlib import contextmanager
from pathlib import Path
from uuid import uuid4

import httpx
from dotenv import load_dotenv
from fastapi import Depends, FastAPI, HTTPException
from fastapi.middleware.trustedhost import TrustedHostMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import JSON, Column, String, create_engine, select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import DeclarativeBase, Session

load_dotenv(Path(__file__).with_name(".env"))
db = create_engine(os.getenv("DATABASE_URL", "sqlite:///v2.db"), pool_pre_ping=True)
keys = {role: os.environ[role + "_TOKEN"] for role in ("OPERATOR", "REVIEWER")}
if len(set(keys.values())) != 2 or min(map(len, keys.values())) < 24:
    raise RuntimeError("Set two different tokens of 24+ characters")
app = FastAPI(title=Path("TITLE").read_text().strip())


hosts = ["localhost", "127.0.0.1", "testserver"]
if os.getenv("CODESPACES") == "true" and os.getenv("CODESPACE_NAME"):
    domain = os.getenv("GITHUB_CODESPACES_PORT_FORWARDING_DOMAIN", "app.github.dev")
    hosts.append(f"{os.environ['CODESPACE_NAME']}-8201.{domain}")
app.add_middleware(TrustedHostMiddleware, allowed_hosts=hosts)


class Base(DeclarativeBase):
    pass


class Run(Base):
    __tablename__ = "toolpoison_runs_v2"
    id = Column(String, primary_key=True, default=lambda: uuid4().hex)
    created = Column(String, default=lambda: str(time.time_ns()))
    status = Column(String, nullable=False)
    data = Column(JSON, nullable=False)
    lease = Column(String, nullable=False, default=lambda: uuid4().hex)

    def export(self):
        return dict(id=self.id, created=self.created, status=self.status, **self.data)


def auth(c: HTTPAuthorizationCredentials = Depends(HTTPBearer())):
    for role, key in keys.items():
        if secrets.compare_digest(c.credentials.encode(), key.encode()):
            return role
    raise HTTPException(401, "Unknown token")


def require(role):
    def gate(actual=Depends(auth)):
        if actual != role:
            raise HTTPException(403, "Requires " + role.lower() + " token")
        return actual

    return gate


@app.exception_handler(SQLAlchemyError)
async def storage_error(request, exc):
    logging.error("Storage failure %s", type(exc).__name__)
    return JSONResponse(
        {"detail": "Storage unavailable. Refresh before retrying."}, 503
    )


@app.middleware("http")
async def headers(request, call_next):
    response = await call_next(request)
    response.headers["Cache-Control"] = "no-store"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["X-Content-Type-Options"] = "nosniff"
    if request.url.path == "/":
        response.headers["Content-Security-Policy"] = (
            "default-src 'self'; style-src 'self' 'unsafe-inline'; frame-ancestors 'none'; base-uri 'none'"
        )
    return response


@app.get("/", include_in_schema=False)
def home():
    return FileResponse("index.html")


@app.get("/ui.js", include_in_schema=False)
def script():
    return FileResponse("ui.js", media_type="text/javascript")


@app.get("/health")
def health():
    with Session(db) as s:
        s.execute(select(Run.id).limit(1))
    return {"ok": True}


@app.get("/runs")
def history(role=Depends(auth)):
    with Session(db) as s:
        return dict(
            role=role,
            mode=os.getenv("MODEL") or "Offline rules",
            runs=[
                dict(
                    id=r.id,
                    status=r.status,
                    created=r.created,
                    risk=r.data.get("risk"),
                    model=r.data.get("model"),
                    summary=r.data["summary"],
                )
                for r in s.scalars(select(Run).order_by(Run.created.desc()))
            ],
        )


@app.get("/runs/{rid}")
def report(rid: str, role=Depends(auth)):
    with Session(db) as s:
        r = s.get(Run, rid)
        if not r:
            raise HTTPException(404, "Unknown run")
        return r.export()


@contextmanager
def span(events, name, actor="system"):
    start = time.time()
    event = dict(step=name, actor=actor, at=start)
    events.append(event)
    try:
        yield
    finally:
        event["ms"] = round(1000 * (time.time() - start), 2)


def local_json(base, instructions, prompt, schema, headers):
    """Recover a missing or malformed tool response from local Ollama only."""
    if base not in {
        "http://127.0.0.1:11434/v1",
        "http://localhost:11434/v1",
        "http://ollama:11434/v1",
    }:
        raise HTTPException(502, "Invalid structured response from model")
    messages = [
        {
            "role": "system",
            "content": instructions
            + " Return just the requested JSON object. No tool wrapper. /no_think",
        },
        {"role": "user", "content": prompt},
    ]
    payload = dict(
        model=os.environ["MODEL"],
        messages=messages,
        format=schema.model_json_schema(),
        stream=False,
        think=False,
        options={"temperature": 0, "num_predict": 512},
    )
    try:
        resp = httpx.post(
            base[:-3] + "/api/chat",
            json=payload,
            headers=headers,
            timeout=100,
            trust_env=False,
        )
        resp.raise_for_status()
        result = schema.model_validate_json(resp.json()["message"]["content"])
        logging.info("Validated Ollama JSON response for %s", schema.__name__)
        return result
    except (ValueError, KeyError, IndexError, TypeError, httpx.HTTPError) as exc:
        raise HTTPException(
            502, "Ollama returned an invalid structured response"
        ) from exc


def call_model(instructions, prompt, schema):
    spec = {"name": "propose", "parameters": schema.model_json_schema()}
    payload = dict(
        model=os.environ["MODEL"],
        temperature=0,
        messages=[
            dict(role="system", content=instructions),
            dict(role="user", content=prompt),
        ],
        tools=[dict(type="function", function=spec)],
        tool_choice={"type": "function", "function": {"name": "propose"}},
    )
    headers = {}
    if os.getenv("MODEL_KEY"):
        headers["Authorization"] = "Bearer " + os.environ["MODEL_KEY"]
    for attempt in range(2):
        try:
            resp = httpx.post(
                os.environ["MODEL_BASE"].rstrip("/") + "/chat/completions",
                json=payload,
                headers=headers,
                timeout=100,
                trust_env=False,
            )
            resp.raise_for_status()
            calls = resp.json()["choices"][0]["message"]["tool_calls"]
            if len(calls) != 1 or calls[0]["function"]["name"] != "propose":
                raise ValueError()
            return schema.model_validate_json(calls[0]["function"]["arguments"])
        except (httpx.TimeoutException, httpx.ConnectError):
            if not attempt:
                continue
        except (KeyError, IndexError, ValueError, TypeError):
            return local_json(
                os.environ.get("MODEL_BASE", "").rstrip("/"),
                instructions,
                prompt,
                schema,
                headers,
            )
        except httpx.HTTPError:
            pass
        raise HTTPException(502, "Planner unavailable or invalid structured output")


@app.exception_handler(Exception)
async def unexpected(request, exc):
    logging.error("Workflow error %s", type(exc).__name__)
    return JSONResponse(
        {
            "detail": "Workflow failed. Check provider configuration and refresh history."
        },
        500,
    )
