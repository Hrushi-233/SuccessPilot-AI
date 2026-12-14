from datetime import date
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import select, update

from .actions import audit
from .auth import manager, session
from .config import today
from .db import Customer, Interaction, Ticket, Usage

router = APIRouter(prefix="/api/customers", tags=["Account activity"])


class Entry(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class Engagement(Entry):
    kind: Literal["engagement"]
    day: date
    note: str = Field(min_length=1, max_length=2000)


class UsageReading(Entry):
    kind: Literal["usage"]
    day: date
    events: int = Field(ge=0, le=2_147_483_647)
    active_users: int = Field(ge=0, le=2_147_483_647)


class SupportIssue(Entry):
    kind: Literal["ticket"]
    title: str = Field(min_length=1, max_length=200)


@router.post("/{cid}/activity")
def record(
    cid: int,
    entry: Annotated[
        Engagement | UsageReading | SupportIssue, Field(discriminator="kind")
    ],
    user=Depends(manager),
    db=Depends(session),
):
    if isinstance(entry, (Engagement, UsageReading)) and entry.day > today():
        raise HTTPException(
            422, "Choose an observation date on or before the workspace reference date."
        )
    # Claim this account for the transaction so same-day usage corrections serialize on both databases.
    claimed = db.execute(
        update(Customer).where(Customer.id == cid).values(name=Customer.name)
    )
    if claimed.rowcount != 1:
        raise HTTPException(404, "Customer unavailable")
    if isinstance(entry, UsageReading):
        reading = db.scalar(
            select(Usage).where(Usage.customer_id == cid, Usage.day == entry.day)
        )
        if reading is None:
            reading = Usage(customer_id=cid, day=entry.day)
            db.add(reading)
        reading.events, reading.active_users = entry.events, entry.active_users
        event = "Usage reading saved"
    elif isinstance(entry, Engagement):
        db.add(Interaction(customer_id=cid, day=entry.day, note=entry.note))
        event = "Customer engagement logged"
    else:
        db.add(Ticket(customer_id=cid, title=entry.title, status="Open"))
        event = "Support ticket opened"
    audit(db, user.id, f"{event} for account #{cid}")
    return {"status": event}


@router.put("/{cid}/tickets/{ticket_id}/resolve")
def resolve(cid: int, ticket_id: int, user=Depends(manager), db=Depends(session)):
    match = (Ticket.id == ticket_id, Ticket.customer_id == cid)
    changed = db.execute(
        update(Ticket)
        .where(*match, Ticket.status != "Resolved")
        .values(status="Resolved")
    )
    if changed.rowcount:
        audit(db, user.id, f"Ticket #{ticket_id} resolved for account #{cid}")
    elif db.scalar(select(Ticket.id).where(*match)) is None:
        raise HTTPException(404, "Ticket unavailable")
    return {"status": "Resolved"}
