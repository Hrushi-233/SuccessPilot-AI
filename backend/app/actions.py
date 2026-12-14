import os
from contextvars import ContextVar
import httpx
from sqlalchemy import select, update
from .db import Approval, Audit, Customer, Draft, Session, Workflow
from .config import now
from datetime import UTC, timedelta

request_id = ContextVar("request_id", default=None)


def audit(db, actor, event, thread=None):
    db.add(Audit(actor=actor, event=event, thread=thread, request_id=request_id.get()))


def prepare(thread, action):
    with Session.begin() as db:
        existing = db.scalar(select(Draft).where(Draft.thread == thread))
        if existing:
            return existing.id
        draft = Draft(
            thread=thread,
            customer_id=action["customer_id"],
            subject=action["subject"],
            body=action["body"],
            state="Pending Approval",
        )
        db.add(draft)
        db.flush()
        db.add(Approval(draft_id=draft.id, version=1, decision="Pending Approval"))
        wf = db.scalar(select(Workflow).where(Workflow.thread == thread))
        audit(db, wf.owner, "Draft submitted for approval", thread)
        return draft.id


def owned(db, draft_id, user):
    draft = db.get(Draft, draft_id)
    wf = (
        db.scalar(select(Workflow).where(Workflow.thread == draft.thread))
        if draft
        else None
    )
    if not wf or wf.owner != user.id or user.role != "manager":
        raise ValueError("Draft unavailable to this user")
    return draft


def transition(db, draft, expected_version, states, **values):
    updated = db.execute(
        update(Draft)
        .where(
            Draft.id == draft.id,
            Draft.version == expected_version,
            Draft.state.in_(states),
        )
        .values(**values)
    ).rowcount
    if updated != 1:
        raise ValueError("Draft changed or action is unavailable. Refresh to review.")


def decide(db, draft, user, version, approve):
    state = "Approved" if approve else "Rejected"
    transition(db, draft, version, ["Pending Approval"], state=state)
    decision = db.scalar(
        select(Approval).where(
            Approval.draft_id == draft.id, Approval.version == version
        )
    )
    decision.decision, decision.reviewer = state, user.id
    audit(db, user.id, state, draft.thread)


def edit(db, draft, user, version, subject, body):
    transition(
        db,
        draft,
        version,
        ["Pending Approval", "Approved"],
        state="Pending Approval",
        version=version + 1,
        subject=subject,
        body=body,
    )
    db.add(
        Approval(draft_id=draft.id, version=version + 1, decision="Pending Approval")
    )
    audit(db, user.id, "Draft revised; approval required", draft.thread)


def deliver(thread, user_id, version):
    from .db import User

    with Session.begin() as db:
        draft = db.scalar(select(Draft).where(Draft.thread == thread))
        user = db.get(User, user_id)
        owned(db, draft.id, user)
        if draft.state in ("Simulated Delivery", "Sent") and draft.version == version:
            return draft.state
        decision = db.scalar(
            select(Approval).where(
                Approval.draft_id == draft.id, Approval.version == version
            )
        )
        if not decision or decision.decision != "Approved" or not decision.reviewer:
            raise ValueError("Version has no human approval")
        transition(db, draft, version, ["Approved"], state="Executing")
        audit(db, user_id, "Execution started", thread)
        mode = os.getenv("EMAIL_MODE", "simulated")
        if mode == "simulated":
            draft.state = "Simulated Delivery"
            audit(db, user_id, "Simulated delivery recorded", thread)
            return draft.state
        customer = db.get(Customer, draft.customer_id)
        recipient = os.getenv("RESEND_TEST_RECIPIENT", "").strip()
        allowlist = os.getenv("RESEND_ALLOWED_RECIPIENTS", "").split(",")
        if (
            mode != "resend"
            or not recipient
            or recipient not in allowlist
            or recipient.endswith(
                (".invalid", "@example.com", "@example.org", "@example.net")
            )
            or (customer.synthetic and recipient == customer.contact)
            or not os.getenv("RESEND_FROM")
            or not os.getenv("RESEND_API_KEY")
        ):
            raise ValueError("Restricted delivery configuration incomplete")
        payload = dict(to=[recipient], subject=draft.subject, text=draft.body)
        payload["from"] = os.environ["RESEND_FROM"]
    try:
        result = httpx.post(
            "https://api.resend.com/emails",
            json=payload,
            timeout=12,
            headers={
                "Authorization": "Bearer " + os.environ["RESEND_API_KEY"],
                "Idempotency-Key": f"{thread}-{version}",
            },
        )
        result.raise_for_status()
        provider_id = result.json()["id"]
    except (httpx.HTTPError, KeyError, ValueError):
        with Session.begin() as db:
            draft = db.scalar(select(Draft).where(Draft.thread == thread))
            draft.state = "Failed"
            audit(
                db,
                user_id,
                "Provider outcome unconfirmed; reconcile before retry",
                thread,
            )
        return "Failed"
    with Session.begin() as db:
        draft = db.scalar(select(Draft).where(Draft.thread == thread))
        draft.state, draft.provider_id = "Sent", provider_id
        audit(db, user_id, "Provider accepted message", thread)
    return "Sent"


def check_expiry(draft):
    if now() - draft.created.replace(tzinfo=UTC) > timedelta(days=7):
        raise ValueError("Approval workflow expired")
