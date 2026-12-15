from fastapi import BackgroundTasks
import io
import json
import logging
import os
import threading
import time
from collections import Counter, defaultdict, deque
from typing import Literal
from uuid import uuid4

import bcrypt
import jwt
from datetime import timedelta
from fastapi import Depends, FastAPI, File, HTTPException, Query, Request, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, Response as HTTPResponse
from pydantic import BaseModel, Field, ValidationError
from sqlalchemy import select, update
from sqlalchemy.exc import IntegrityError

from . import actions, rag, services
from .config import FREE_HOST, now
from .account_activity import router as activity_router
from .monitoring import configure
from .auth import authenticated, authenticated_user, manager, session, token, secret
from .db import (
    Approval,
    Assessment,
    Audit,
    Customer,
    Draft,
    Evaluation,
    Feedback,
    Session,
    Trace,
    User,
    Workflow,
)
from .graph import invoke
from .tools import execute

configure()
app = FastAPI(title="SuccessPilot AI", version="1.0")
app.include_router(activity_router)
app.add_middleware(
    CORSMiddleware,
    allow_origins=os.getenv(
        "CORS_ORIGINS", "http://localhost:5173,http://127.0.0.1:5173"
    ).split(","),
    allow_methods=["GET", "POST", "PUT"],
    allow_headers=["Authorization", "Content-Type"],
)
logger = logging.getLogger("uvicorn.error")
windows = defaultdict(deque)
lock = threading.Lock()


def limit(key, maximum, interval=60):
    stamp = time.monotonic()
    with lock:
        window = windows[key]
        while window and window[0] < stamp - interval:
            window.popleft()
        if len(window) >= maximum:
            raise HTTPException(429, "Please try again later")
        window.append(stamp)


@app.middleware("http")
async def correlate(request: Request, call_next):
    ident = uuid4().hex
    handle = actions.request_id.set(ident)
    try:
        response = await call_next(request)
        response.headers["X-Request-ID"] = ident
        logger.info(
            json.dumps(
                dict(
                    request_id=ident, method=request.method, status=response.status_code
                )
            )
        )
        return response
    finally:
        actions.request_id.reset(handle)


@app.exception_handler(ValueError)
async def invalid(request, exc):
    detail = "Invalid input" if isinstance(exc, ValidationError) else str(exc)
    return JSONResponse({"detail": detail[:240]}, status_code=400)


@app.exception_handler(IntegrityError)
async def conflict(request, exc):
    return JSONResponse(
        {"detail": "A record with that identifier already exists"}, status_code=409
    )


class Login(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    password: str = Field(min_length=1, max_length=72)


@app.get("/api/health")
def health():
    with Session() as db:
        db.execute(select(1))
    return {"status": "ok"}


def browser_request(request):
    # Custom header is excluded from CORS. Only same-origin clients may use cookies.
    if (
        request.headers.get("X-Workspace") != "1"
        or request.headers.get("sec-fetch-site", "same-origin") != "same-origin"
    ):
        raise HTTPException(403, "Open SuccessPilot directly to continue")


def signed_in(user, request, response):
    value = token(user)
    response.headers["Cache-Control"] = "no-store"
    if "X-Workspace" in request.headers:
        browser_request(request)
        response.set_cookie(
            "sp_session",
            value,
            max_age=1800,
            path="/api/session",
            httponly=True,
            samesite="strict",
            secure=request.url.hostname not in {"localhost", "127.0.0.1", "::1"},
        )
    return {"token": value, "name": user.name, "role": user.role}


@app.post("/api/session")
def restore(request: Request, response: HTTPResponse, db=Depends(session)):
    browser_request(request)
    value = request.cookies.get("sp_session", "")
    user = authenticated_user(value, db)
    response.headers["Cache-Control"] = "no-store"
    return {"token": value, "name": user.name, "role": user.role}


@app.post("/api/login")
def login(data: Login, request: Request, response: HTTPResponse, db=Depends(session)):
    limit(("login", request.client.host if request.client else "local"), 15)
    user = db.scalar(select(User).where(User.name == data.name))
    raw = data.password.encode()
    if not user or len(raw) > 72 or not bcrypt.checkpw(raw, user.password.encode()):
        raise HTTPException(401, "Invalid account or password")
    return signed_in(user, request, response)


class Invitation(BaseModel):
    name: str = Field(min_length=1, max_length=120)


@app.post("/api/invites")
def invite(
    data: Invitation, response: HTTPResponse, user=Depends(manager), db=Depends(session)
):
    name = data.name.strip()
    if not name:
        raise ValueError("Enter an account name")
    if db.scalar(select(User.id).where(User.name == name)):
        raise HTTPException(409, "Account name already in use")
    response.headers["Cache-Control"] = "no-store"
    code = jwt.encode(
        {
            "aud": "viewer-invite",
            "name": name,
            "iss": str(user.id),
            "exp": now() + timedelta(hours=24),
        },
        secret(),
        algorithm="HS256",
    )
    return {"code": code}


class Join(BaseModel):
    code: str = Field(max_length=2048)
    password: str = Field(max_length=72)


@app.post("/api/join")
def join(data: Join, request: Request, response: HTTPResponse, db=Depends(session)):
    limit(("join", request.client.host if request.client else "local"), 15)
    try:
        claims = jwt.decode(
            data.code.strip(),
            secret(),
            algorithms=["HS256"],
            audience="viewer-invite",
            options={"require": ["exp", "name", "iss"]},
        )
        issuer = db.get(User, int(claims["iss"]))
        if not issuer or issuer.role != "manager":
            raise jwt.InvalidTokenError()
    except (jwt.InvalidTokenError, ValueError):
        raise HTTPException(400, "Invalid or expired invitation")
    raw = data.password.encode()
    if not 12 <= len(raw) <= 72:
        raise ValueError("Use a password of 12 to 72 UTF-8 bytes")
    # The unique username constraint also prevents concurrent redemption.
    user = User(
        name=claims["name"],
        role="viewer",
        password=bcrypt.hashpw(raw, bcrypt.gensalt()).decode(),
    )
    db.add(user)
    db.flush()
    return signed_in(user, request, response)


@app.post("/api/logout")
def logout(response: HTTPResponse, user=Depends(authenticated), db=Depends(session)):
    response.delete_cookie("sp_session", path="/api/session")
    db.execute(
        update(User)
        .where(User.id == user.id)
        .values(session_version=User.session_version + 1)
    )
    return {"status": "Signed out"}


@app.get("/api/me")
def me(user=Depends(authenticated)):
    return dict(
        id=user.id,
        name=user.name,
        role=user.role,
        mode=os.getenv("AI_MODE", "mock"),
        model=os.getenv("CLAUDE_MODEL")
        if os.getenv("AI_MODE") == "live"
        else "Deterministic mock",
        email_mode=os.getenv("EMAIL_MODE", "simulated"),
        free_host=FREE_HOST,
        mcp="Available locally" if FREE_HOST else "Local stdio · synthetic accounts",
    )


@app.get("/api/customers")
def customers(
    q: str = "",
    offset: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=500),
    user=Depends(authenticated),
    db=Depends(session),
):
    return [
        services.summary(c)
        for c in services.portfolio(db)
        if q.lower() in c["name"].lower()
    ][offset : offset + limit]


@app.get("/api/customers/{cid}")
def customer(cid: int, user=Depends(authenticated), db=Depends(session)):
    return services.details(db, cid, private=user.role == "manager")


@app.post("/api/customers", status_code=201)
def create(data: services.CustomerInput, user=Depends(manager), db=Depends(session)):
    c = services.save_customer(db, data)
    actions.audit(db, user.id, "Customer created")
    return {"id": c.id}


@app.put("/api/customers/{cid}")
def modify(
    cid: int, data: services.CustomerInput, user=Depends(manager), db=Depends(session)
):
    services.save_customer(db, data, services.get_customer(db, cid))
    actions.audit(db, user.id, "Customer updated")
    return {"id": cid}


@app.post("/api/import", status_code=201)
def import_csv(file: UploadFile = File(), user=Depends(manager), db=Depends(session)):
    raw = file.file.read(1_000_001)
    if len(raw) > 1_000_000 or not (file.filename or "").lower().endswith(".csv"):
        raise ValueError("Choose a CSV file under 1 MB")
    try:
        import pandas as pd

        frame = pd.read_csv(io.BytesIO(raw), keep_default_na=False)
        if len(frame) > 500:
            raise ValueError()
        records = [
            services.CustomerInput.model_validate(row)
            for row in frame.to_dict("records")
        ]
    except (ValueError, UnicodeError):
        raise ValueError(
            "Invalid CSV. Check fields, dates and the 500-row limit."
        ) from None
    for row in records:
        services.save_customer(db, row)
    actions.audit(db, user.id, "Customer CSV imported")
    return {"imported": len(records)}


@app.get("/api/dashboard")
def dashboard(user=Depends(authenticated), db=Depends(session)):
    accounts = services.portfolio(db)
    distribution = Counter(c["risk"]["category"] for c in accounts)
    trend = Counter()
    for c in accounts:
        for u in c["usage"]:
            trend[u["day"]] += u["events"]
    risk = sorted(
        [services.summary(c) for c in accounts if c["risk"]["score"] >= 60],
        key=lambda c: -c["risk"]["score"],
    )
    return dict(
        total=len(accounts),
        distribution=distribution,
        upcoming=len(services.upcoming(accounts)),
        exposed=sum(c["value"] or 0 for c in risk),
        ranked=risk,
        usage=[dict(day=d, events=v) for d, v in sorted(trend.items())],
        synthetic=sum(c["synthetic"] for c in accounts),
    )


@app.get("/api/risk")
def risks(user=Depends(authenticated)):
    return execute("list_high_risk_customers", {})


@app.get("/api/renewals")
def renewals(days: int = Query(30, ge=0, le=365), user=Depends(authenticated)):
    return execute("get_upcoming_renewals", {"days": days})


@app.post("/api/risk/{cid}")
def assessment(cid: int, user=Depends(authenticated), db=Depends(session)):
    result = services.details(db, cid)["risk"]
    db.add(Assessment(customer_id=cid, result=result))
    return result


@app.get("/api/risk/{cid}")
def assessments(cid: int, user=Depends(authenticated), db=Depends(session)):
    return [
        r.result
        for r in db.scalars(
            select(Assessment)
            .where(Assessment.customer_id == cid)
            .order_by(Assessment.id.desc())
            .limit(100)
        )
    ]


class Ask(BaseModel):
    question: str = Field(min_length=2, max_length=2000)
    mcp: bool = False
    version: Literal["v1", "v2"] = "v2"


def wf_view(db, wf):
    current = wf.result
    status = wf.status
    draft = db.scalar(select(Draft).where(Draft.thread == wf.thread))
    if draft and current:
        action = dict(
            current["proposed_actions"][0],
            subject=draft.subject,
            body=draft.body,
            version=draft.version,
        )
        current = dict(current, proposed_actions=[action], approval_status=draft.state)
        if draft.state in ("Approved", "Pending Approval"):
            status = draft.state
    return dict(
        thread=wf.thread,
        status=status,
        mode=wf.mode,
        result=current,
        traces=[
            dict(name=t.name, status=t.status, ms=round(t.ms, 1), details=t.details)
            for t in db.scalars(
                select(Trace).where(Trace.thread == wf.thread).order_by(Trace.id)
            )
        ],
    )


@app.post("/api/agent")
def ask(data: Ask, user=Depends(authenticated), db=Depends(session)):
    if FREE_HOST and data.mcp:
        raise HTTPException(403, "MCP subprocesses require the full installation")
    limit(("agent", user.id), 12)
    thread = uuid4().hex
    mode = os.getenv("AI_MODE", "mock")
    if mode not in ("mock", "live"):
        raise ValueError("Unknown AI_MODE")
    wf = Workflow(thread=thread, owner=user.id, mode=mode, status="Running")
    db.add(wf)
    actions.audit(db, user.id, "Copilot request started", thread)
    db.commit()
    invoke(
        thread,
        dict(
            thread=thread,
            owner=user.id,
            mode=mode,
            question=data.question,
            version=data.version,
            mcp=data.mcp,
            can_draft=user.role == "manager",
        ),
    )
    with Session() as read:
        return wf_view(
            read, read.scalar(select(Workflow).where(Workflow.thread == thread))
        )


@app.get("/api/agent/{thread}")
def workflow(thread: str, user=Depends(authenticated), db=Depends(session)):
    wf = db.scalar(
        select(Workflow).where(Workflow.thread == thread, Workflow.owner == user.id)
    )
    if not wf:
        raise HTTPException(404, "Workflow unavailable")
    return wf_view(db, wf)


def draft_view(db, d):
    return dict(
        id=d.id,
        thread=d.thread,
        customer_id=d.customer_id,
        customer=db.get(Customer, d.customer_id).name,
        subject=d.subject,
        body=d.body,
        state=d.state,
        version=d.version,
        provider_id=d.provider_id,
        history=[
            dict(version=a.version, decision=a.decision, reviewer=a.reviewer)
            for a in db.scalars(
                select(Approval).where(Approval.draft_id == d.id).order_by(Approval.id)
            )
        ],
    )


@app.get("/api/approvals")
def approvals(user=Depends(manager), db=Depends(session)):
    return [
        draft_view(db, d)
        for d in db.scalars(
            select(Draft)
            .join(Workflow, Draft.thread == Workflow.thread)
            .where(Workflow.owner == user.id)
            .order_by(Draft.id.desc())
            .limit(200)
        )
    ]


@app.get("/api/approvals/{did}")
def approval(did: int, user=Depends(manager), db=Depends(session)):
    return draft_view(db, actions.owned(db, did, user))


class Version(BaseModel):
    version: int = Field(ge=1)


class Edit(Version):
    subject: str = Field(min_length=1, max_length=180)
    body: str = Field(min_length=1, max_length=4000)


@app.put("/api/approvals/{did}")
def revise(did: int, data: Edit, user=Depends(manager), db=Depends(session)):
    draft = actions.owned(db, did, user)
    actions.check_expiry(draft)
    actions.edit(db, draft, user, data.version, data.subject, data.body)
    return draft_view(db, draft)


@app.post("/api/approvals/{did}/{choice}")
def decision(
    did: int,
    choice: Literal["approve", "reject", "execute"],
    data: Version,
    user=Depends(manager),
    db=Depends(session),
):
    draft = actions.owned(db, did, user)
    actions.check_expiry(draft)
    if draft.version != data.version:
        raise ValueError("Draft version changed")
    actor, thread = user.id, draft.thread
    if choice == "execute" and draft.state in ("Simulated Delivery", "Sent"):
        return draft_view(db, draft)
    if choice == "execute" and draft.state != "Approved":
        raise ValueError("Approve the current draft first")
    target = {"approve": "Approved", "reject": "Rejected"}.get(choice)
    if target and draft.state != target:
        actions.decide(db, draft, user, data.version, choice == "approve")
    db.commit()
    from .graph import compiled

    with compiled() as graph:
        waiting = graph.get_state({"configurable": {"thread_id": thread}}).next
    payload = {"actor": actor, "version": data.version}
    if waiting == ("review",):
        invoke(thread, payload, resume=True)
        if choice == "execute":
            # Recover a persisted approval if the previous process stopped before resuming.
            invoke(thread, payload, resume=True)
    elif waiting == ("confirm",) and choice == "execute":
        invoke(thread, payload, resume=True)
    elif waiting == ("confirm",) and choice == "reject":
        invoke(thread, {"cancel": True}, resume=True)
    with Session() as read:
        return draft_view(read, read.get(Draft, did))


@app.get("/api/activity")
def activity(user=Depends(authenticated), db=Depends(session)):
    query = select(Audit)
    if user.role != "manager":
        query = query.where(Audit.actor == user.id)
    return [
        dict(
            id=a.id,
            event=a.event,
            thread=a.thread,
            created=a.created,
            request_id=a.request_id,
        )
        for a in db.scalars(query.order_by(Audit.id.desc()).limit(150))
    ]


@app.get("/api/kb")
def documents(user=Depends(authenticated)):
    return dict(
        documents=[dict(title=p.stem, size=p.stat().st_size) for p in rag.sources()],
        indexed=(rag.INDEX / (rag.fingerprint() + ".json")).exists(),
    )


@app.post("/api/kb/upload", status_code=201)
def upload(file: UploadFile = File(), user=Depends(manager)):
    if FREE_HOST:
        raise HTTPException(403, "This operation requires the full installation")
    return {"filename": rag.upload(file.filename, file.file.read(2_000_001))}


@app.post("/api/kb/index")
def index(user=Depends(manager)):
    if FREE_HOST:
        raise HTTPException(403, "This operation requires the full installation")
    limit(("index", user.id), 3)
    return rag.build(force=True)


@app.get("/api/kb/search")
def search(q: str = Query(min_length=2, max_length=400), user=Depends(authenticated)):
    limit(("search", user.id), 30)
    return execute("search_playbook", {"query": q})


class Comment(BaseModel):
    category: Literal[
        "Incorrect answer", "Missing feature", "Interface", "Workflow", "Suggestion"
    ]
    message: str = Field(min_length=3, max_length=2000)


@app.post("/api/feedback", status_code=201)
def feedback(data: Comment, user=Depends(authenticated), db=Depends(session)):
    db.add(Feedback(owner=user.id, **data.model_dump()))
    return {"status": "Feedback recorded"}


@app.get("/api/feedback")
def comments(user=Depends(manager), db=Depends(session)):
    return [
        dict(category=f.category, message=f.message, created=f.created)
        for f in db.scalars(select(Feedback).order_by(Feedback.id.desc()).limit(100))
    ]


class EvalRequest(BaseModel):
    version: Literal["v1", "v2", "both"] = "both"
    mode: Literal["mock", "live"] = "mock"


@app.post("/api/evaluations")
def evaluate(
    data: EvalRequest,
    tasks: BackgroundTasks,
    user=Depends(manager),
    db=Depends(session),
):
    if FREE_HOST:
        raise HTTPException(403, "This operation requires the full installation")
    from evaluations.runner import run_isolated

    limit(("evaluation", user.id), 3, 3600)
    if data.mode == "live" and os.getenv("AI_MODE") != "live":
        raise ValueError("Configure live Claude mode first")
    row = Evaluation(
        owner=user.id,
        report={
            "status": "Running",
            "mode": data.mode,
            "versions": [],
            "dataset_version": "renewals-inr-2",
            "model": os.getenv("CLAUDE_MODEL")
            if data.mode == "live"
            else "deterministic-mock",
        },
    )
    db.add(row)
    db.commit()

    def complete(run_id):
        try:
            report = dict(status="Completed", **run_isolated(data.version, data.mode))
        except Exception:
            report = dict(
                row.report,
                status="Failed",
                error="Worker failed. Check model availability and configuration.",
            )
        with Session.begin() as writer:
            writer.get(Evaluation, run_id).report = report

    tasks.add_task(complete, row.id)
    return dict(id=row.id, **row.report)


@app.get("/api/evaluations")
def evaluations(user=Depends(authenticated), db=Depends(session)):
    return [
        dict(id=e.id, **e.report)
        for e in db.scalars(
            select(Evaluation)
            .where(Evaluation.owner == user.id)
            .order_by(Evaluation.id.desc())
            .limit(10)
        )
    ]


@app.get("/api/evaluations/{eid}/{fmt}")
def export(
    eid: int,
    fmt: Literal["html", "json"],
    user=Depends(authenticated),
    db=Depends(session),
):
    from evaluations.runner import render_html

    e = db.get(Evaluation, eid)
    if not e or e.owner != user.id:
        raise HTTPException(404, "Report unavailable")
    return HTTPResponse(
        render_html(e.report) if fmt == "html" else json.dumps(e.report, indent=2),
        media_type="text/html" if fmt == "html" else "application/json",
        headers={
            "Content-Disposition": f'attachment; filename="evaluation-{eid}.{fmt}"'
        },
    )


@app.get("/api/evaluations/{eid}")
def evaluation_status(eid: int, user=Depends(authenticated), db=Depends(session)):
    row = db.get(Evaluation, eid)
    if not row or row.owner != user.id:
        raise HTTPException(404, "Evaluation unavailable")
    return dict(id=row.id, **row.report)


@app.get("/api/traces")
def recent_traces(user=Depends(authenticated), db=Depends(session)):
    query = select(Trace).join(Workflow, Workflow.thread == Trace.thread)
    if user.role != "manager":
        query = query.where(Workflow.owner == user.id)
    return [
        dict(
            id=t.id,
            thread=t.thread,
            name=t.name,
            status=t.status,
            ms=round(t.ms, 1),
            created=t.created,
        )
        for t in db.scalars(query.order_by(Trace.id.desc()).limit(100))
    ]


# Production image serves the built SPA and API from one origin.

from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from .config import ROOT

ui_root = ROOT / "frontend" / "dist"
if (ui_root / "index.html").is_file():
    app.mount("/assets", StaticFiles(directory=ui_root / "assets"), name="assets")

    @app.get("/{route:path}", include_in_schema=False)
    def frontend_route(route: str):
        if route.startswith("api/"):
            raise HTTPException(404, "Endpoint unavailable")
        return FileResponse(ui_root / "index.html")
